"""FastAPI entry point.

Run: uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""
import asyncio
import json
import logging
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.export import router as export_router
from app.api.locate import router as locate_router
from app.api.topologies import router as topology_router
from app.config import settings
from app.discovery.engine import run_discovery
from app.discovery.mock_engine import run_mock_discovery
from app.models import DiscoveryRequest
from app.security.creds import delete_credentials, load_credentials, store_credentials
from app.storage.sqlite import init_db
from app.ws.manager import manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger(__name__)

app = FastAPI(title="Network Topology Discovery", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(topology_router)
app.include_router(export_router)
app.include_router(locate_router)

# In-memory job metadata (no credentials stored here)
JOBS: dict[str, DiscoveryRequest] = {}


@app.on_event("startup")
async def startup():
    init_db()
    log.info("DB initialised. Mock mode: %s", settings.mock_discovery)


@app.get("/")
async def root():
    return {"service": "network-topology-discovery", "mock_mode": settings.mock_discovery}


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.post("/api/discovery")
async def start_discovery(req: DiscoveryRequest):
    from uuid import uuid4
    job_id = str(uuid4())
    # Store creds encrypted; keep rest of req without password
    store_credentials(job_id, req.credentials)
    JOBS[job_id] = req
    return JSONResponse({"job_id": job_id})


@app.get("/api/discovery/{job_id}")
async def get_discovery(job_id: str):
    if job_id not in JOBS:
        return JSONResponse({"error": "not found"}, status_code=404)
    req = JOBS[job_id]
    return {"job_id": job_id, "seeds": req.seeds, "depth": req.depth, "protocol": req.protocol}


@app.websocket("/ws/discovery/{job_id}")
async def discovery_ws(websocket: WebSocket, job_id: str):
    await manager.connect(job_id, websocket)
    use_mock = settings.mock_discovery
    req = JOBS.get(job_id)

    if req is None and not use_mock:
        await websocket.send_json({"type": "error", "data": {"reason": "job_not_found"}})
        await websocket.close()
        manager.disconnect(job_id, websocket)
        return

    async def _stream():
        try:
            if use_mock:
                seeds = req.seeds if req else ["10.1.0.1"]
                async for event in run_mock_discovery(seeds):
                    await manager.broadcast(job_id, event)
            else:
                assert req is not None
                creds = load_credentials(job_id)
                assert creds is not None
                async for event in run_discovery(
                    seeds=req.seeds,
                    creds=creds,
                    depth=req.depth,
                    protocol=req.protocol,
                    concurrency=req.concurrency,
                    device_type=req.device_type,
                ):
                    await manager.broadcast(job_id, event)
        except Exception as e:
            log.exception("discovery error job=%s", job_id)
            try:
                await manager.broadcast(job_id, {
                    "type": "error",
                    "data": {"reason": "internal_error", "detail": str(e)},
                })
            except Exception:
                pass
        finally:
            delete_credentials(job_id)
            manager.clear_buffer(job_id)

    # Only start the discovery task once per job (first connection triggers it)
    task_key = f"_task_{job_id}"
    if task_key not in JOBS:
        JOBS[task_key] = True  # type: ignore[assignment]
        asyncio.create_task(_stream())

    try:
        while True:
            await asyncio.wait_for(websocket.receive_text(), timeout=120)
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        manager.disconnect(job_id, websocket)
