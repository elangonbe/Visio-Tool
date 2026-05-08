"""WebSocket connection manager with per-job event buffering."""
import asyncio
import logging
from collections import defaultdict

from fastapi import WebSocket

log = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, list[WebSocket]] = defaultdict(list)
        self._buffers: dict[str, list[dict]] = defaultdict(list)

    async def connect(self, job_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self._connections[job_id].append(ws)
        # Replay any buffered events so late joiners get the full picture
        for event in self._buffers[job_id]:
            try:
                await ws.send_json(event)
            except Exception:
                pass

    def disconnect(self, job_id: str, ws: WebSocket) -> None:
        conns = self._connections.get(job_id, [])
        if ws in conns:
            conns.remove(ws)

    async def broadcast(self, job_id: str, event: dict) -> None:
        self._buffers[job_id].append(event)
        dead: list[WebSocket] = []
        for ws in list(self._connections.get(job_id, [])):
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(job_id, ws)

    def clear_buffer(self, job_id: str) -> None:
        self._buffers.pop(job_id, None)
        self._connections.pop(job_id, None)


manager = ConnectionManager()
