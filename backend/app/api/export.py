"""Export API routes: Visio, draw.io XML, JSON."""
import json

from fastapi import APIRouter
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from app.export.drawio_export import topology_to_drawio
from app.export.vsdx_export import topology_to_vsdx
from app.models import Device, Link

router = APIRouter(prefix="/api/export", tags=["export"])


class ExportPayload(BaseModel):
    devices: list[Device]
    links: list[Link]
    name: str = "topology"


@router.post("/vsdx")
async def export_vsdx(payload: ExportPayload):
    data = topology_to_vsdx(payload.devices, payload.links)
    return Response(
        content=data,
        media_type="application/vnd.visio",
        headers={"Content-Disposition": f'attachment; filename="{payload.name}.vsdx"'},
    )


@router.post("/drawio")
async def export_drawio(payload: ExportPayload):
    xml = topology_to_drawio(payload.devices, payload.links)
    return Response(
        content=xml,
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="{payload.name}.drawio"'},
    )


@router.post("/json")
async def export_json(payload: ExportPayload):
    out = {"devices": [d.model_dump(mode="json") for d in payload.devices],
           "links":   [l.model_dump(mode="json") for l in payload.links]}
    return Response(
        content=json.dumps(out, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{payload.name}.json"'},
    )
