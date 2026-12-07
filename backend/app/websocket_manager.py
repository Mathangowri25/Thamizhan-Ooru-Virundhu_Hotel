import asyncio
import os
from typing import Dict, Set
from fastapi import WebSocket
import httpx

SIBLING_BACKEND_PORTS = [8001, 8002, 8003, 8004]


class ConnectionManager:
    """Manages real-time WebSocket connections and cross-backend event relay."""

    def __init__(self) -> None:
        self.channels: Dict[str, Set[WebSocket]] = {
            "waiter": set(),
            "chef": set(),
            "customer": set(),
            "admin": set(),
            "public": set(),
        }

    async def connect(self, websocket: WebSocket, channel: str = "public") -> None:
        await websocket.accept()
        if channel not in self.channels:
            self.channels[channel] = set()
        self.channels[channel].add(websocket)

    def disconnect(self, websocket: WebSocket, channel: str = "public") -> None:
        if channel in self.channels and websocket in self.channels[channel]:
            self.channels[channel].discard(websocket)

    async def broadcast_local(self, event_type: str, payload: dict, channels: list[str] | None = None) -> None:
        message = {"event": event_type, "data": payload}
        targets = channels or list(self.channels.keys())
        stale: list[tuple[str, WebSocket]] = []

        for ch in targets:
            for ws in list(self.channels.get(ch, set())):
                try:
                    await ws.send_json(message)
                except Exception:
                    stale.append((ch, ws))

        for ch, ws in stale:
            self.disconnect(ws, ch)

    async def _relay_to_siblings(self, event_type: str, payload: dict, channels: list[str] | None) -> None:
        current_port = os.getenv("PORTAL_BACKEND_PORT", "")
        if not current_port:
            return
        body = {"event": event_type, "data": payload, "channels": channels}
        async with httpx.AsyncClient(timeout=1.5) as client:
            for port in SIBLING_BACKEND_PORTS:
                if str(port) == current_port:
                    continue
                try:
                    await client.post(f"http://127.0.0.1:{port}/internal/broadcast", json=body)
                except Exception:
                    pass

    async def broadcast(self, event_type: str, payload: dict, channels: list[str] | None = None) -> None:
        await self.broadcast_local(event_type, payload, channels)
        if os.getenv("PORTAL_BACKEND_PORT"):
            asyncio.create_task(self._relay_to_siblings(event_type, payload, channels))


ws_manager = ConnectionManager()
