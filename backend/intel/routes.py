"""FastAPI routes for intel monitor."""
from __future__ import annotations
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from . import store, scheduler
from .sources import RSS_SOURCES
from .ws import ws_manager

logger = logging.getLogger(__name__)


def build_router(db: AsyncIOMotorDatabase) -> APIRouter:
    router = APIRouter(prefix="/intel", tags=["intel"])

    @router.get("/live")
    async def live(
        limit: int = Query(100, ge=1, le=500),
        category: Optional[str] = None,
        threat_level: Optional[str] = None,
        source: Optional[str] = None,
        since_hours: Optional[int] = Query(24, ge=1, le=168),
        geocoded_only: bool = False,
        search: Optional[str] = None,
        relevant_only: bool = True,
        analyzed_only: bool = True,
    ):
        items = await store.list_articles(
            db,
            limit=limit,
            category=category,
            threat_level=threat_level,
            source=source,
            since_hours=since_hours,
            geocoded_only=geocoded_only,
            search=search,
            relevant_only=relevant_only,
            analyzed_only=analyzed_only,
        )
        return {"count": len(items), "items": items}

    @router.get("/stats")
    async def stats():
        s = await store.stats(db)
        s["scheduler"] = scheduler.get_state()
        s["ws_clients"] = ws_manager.size
        return s

    @router.get("/sources")
    async def sources():
        return {"count": len(RSS_SOURCES) + 2, "rss": RSS_SOURCES, "extra": ["GDELT 2.0", "USGS Earthquakes"]}

    @router.post("/refresh")
    async def refresh():
        new = await scheduler.fetch_cycle(db)
        return {"ok": True, "new": new}

    @router.websocket("/stream")
    async def stream(ws: WebSocket):
        await ws_manager.connect(ws)
        try:
            # Send hello
            await ws.send_json({"type": "hello", "clients": ws_manager.size})
            while True:
                # keep alive; ignore incoming messages
                msg = await ws.receive_text()
                if msg == "ping":
                    await ws.send_text("pong")
        except WebSocketDisconnect:
            pass
        except Exception as e:
            logger.info(f"ws error: {e}")
        finally:
            await ws_manager.disconnect(ws)

    return router
