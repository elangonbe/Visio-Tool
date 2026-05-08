"""MAC/IP endpoint locator API.

POST /api/locate       — create a locate job, returns job_id
WS   /ws/locate/{id}  — stream hop-by-hop events until found/not_found
"""
import asyncio
import logging
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.config import settings
from app.discovery.locator import run_mock_locate
from app.ws.manager import manager

log = logging.getLogger(__name__)
router = APIRouter()

LOCATE_JOBS: dict[str, object] = {}


class GatewayDevice(BaseModel):
    ip: str
    label: str = ""
    vendor: str = "auto"  # auto | cisco_ios | cisco_xe | cisco_nxos | cisco_asa |
                           # aruba_os | aruba_cx | hp_procurve | juniper_junos | fortinet


class LocateRequest(BaseModel):
    query: str                       # IP or MAC address to find
    gateways: list[GatewayDevice] = []  # L3 gateway devices per site
    username: str = ""
    password: str = ""
    enable_secret: str = ""
    neighbor_protocol: str = "both"  # cdp | lldp | both


@router.post("/api/locate")
async def start_locate(req: LocateRequest):
    job_id = str(uuid4())
    LOCATE_JOBS[job_id] = {
        "query": req.query.strip(),
        "gateways": [g.model_dump() for g in req.gateways],
        "username": req.username,
        "password": req.password,
        "enable_secret": req.enable_secret,
        "neighbor_protocol": req.neighbor_protocol,
    }
    return {"job_id": job_id}


@router.websocket("/ws/locate/{job_id}")
async def locate_ws(websocket: WebSocket, job_id: str):
    await manager.connect(job_id, websocket)
    job = LOCATE_JOBS.get(job_id)

    if not isinstance(job, dict):
        await websocket.send_json({"type": "error", "data": {"reason": "job_not_found"}})
        await websocket.close()
        manager.disconnect(job_id, websocket)
        return

    async def _stream():
        try:
            use_mock = settings.mock_discovery or not job["gateways"] or not job["username"]

            if use_mock:
                log.info("locator job=%s running in MOCK mode", job_id)
                async for event in run_mock_locate(job["query"]):
                    await manager.broadcast(job_id, event)
            else:
                log.info("locator job=%s running REAL SSH mode, gateways=%s",
                         job_id, [g["ip"] for g in job["gateways"]])
                from app.discovery.locator_engine import run_real_locate
                async for event in run_real_locate(
                    query=job["query"],
                    gateways=job["gateways"],
                    username=job["username"],
                    password=job["password"],
                    enable_secret=job["enable_secret"],
                    neighbor_protocol=job["neighbor_protocol"],
                ):
                    await manager.broadcast(job_id, event)

        except Exception as e:
            log.exception("locator error job=%s", job_id)
            try:
                await manager.broadcast(
                    job_id,
                    {"type": "error", "data": {"reason": "internal_error", "detail": str(e)}},
                )
            except Exception:
                pass
        finally:
            manager.clear_buffer(job_id)

    task_key = f"_locate_task_{job_id}"
    if task_key not in LOCATE_JOBS:
        LOCATE_JOBS[task_key] = True
        asyncio.create_task(_stream())

    try:
        while True:
            await asyncio.wait_for(websocket.receive_text(), timeout=180)
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        manager.disconnect(job_id, websocket)
