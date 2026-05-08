"""Topology save / load API routes."""
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models import Device, Link, Topology
from app.storage.sqlite import delete_topology, get_topology, list_topologies, save_topology

router = APIRouter(prefix="/api/topologies", tags=["topologies"])


class SaveRequest(BaseModel):
    name: str = "Untitled Topology"
    devices: list[Device]
    links: list[Link]


@router.post("")
async def save(req: SaveRequest):
    topology = Topology(name=req.name, devices=req.devices, links=req.links)
    tid = save_topology(topology)
    return {"id": tid, "name": topology.name}


@router.get("")
async def list_all():
    return list_topologies()


@router.get("/{topology_id}")
async def load(topology_id: str):
    t = get_topology(topology_id)
    if t is None:
        raise HTTPException(status_code=404, detail="topology not found")
    return t


@router.delete("/{topology_id}")
async def remove(topology_id: str):
    ok = delete_topology(topology_id)
    if not ok:
        raise HTTPException(status_code=404, detail="topology not found")
    return {"deleted": topology_id}
