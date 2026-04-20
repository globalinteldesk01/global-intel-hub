"""WebSocket manager for broadcasting new articles to connected clients."""
from __future__ import annotations
import asyncio
import json
import logging
from typing import Set, Any, Dict

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WSManager:
    def __init__(self) -> None:
        self._clients: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        if not self._clients:
            return
        data = json.dumps(message, default=str)
        dead: list[WebSocket] = []
        async with self._lock:
            clients = list(self._clients)
        for c in clients:
            try:
                await c.send_text(data)
            except Exception:
                dead.append(c)
        if dead:
            async with self._lock:
                for d in dead:
                    self._clients.discard(d)

    @property
    def size(self) -> int:
        return len(self._clients)


ws_manager = WSManager()
