"""Background scheduler: periodically fetch + analyze + geocode intel."""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from . import store
from .analyzer import analyze_article, geocode
from .fetcher import fetch_all_rss, fetch_gdelt, fetch_usgs
from .ws import ws_manager

logger = logging.getLogger(__name__)

# Tunables
FETCH_INTERVAL_SEC = 90
ANALYSIS_BATCH = 8
GEOCODE_BATCH = 5
ANALYSIS_CONCURRENCY = 3
GEOCODE_DELAY = 1.1  # seconds between Nominatim calls
IDLE_SLEEP = 8

_state = {"last_fetch": None, "last_new": 0, "running": False}


def get_state() -> dict:
    return dict(_state)


async def _ingest_batch(db: AsyncIOMotorDatabase, articles) -> int:
    new_count = 0
    for a in articles:
        ok = await store.insert_article(db, a)
        if ok:
            new_count += 1
            # Broadcast newly-ingested items that already have coords (USGS) instantly
            if a.is_geocoded and a.lat is not None:
                await ws_manager.broadcast({
                    "type": "new",
                    "article": a.model_dump(),
                })
    return new_count


async def fetch_cycle(db: AsyncIOMotorDatabase) -> int:
    logger.info("[intel] starting fetch cycle")
    rss, gdelt, usgs = await asyncio.gather(
        fetch_all_rss(), fetch_gdelt(), fetch_usgs(), return_exceptions=False
    )
    total_new = 0
    total_new += await _ingest_batch(db, rss)
    total_new += await _ingest_batch(db, gdelt)
    total_new += await _ingest_batch(db, usgs)
    _state["last_fetch"] = datetime.utcnow().isoformat()
    _state["last_new"] = total_new
    logger.info(f"[intel] fetch done, {total_new} new articles")
    return total_new


async def analyze_pending(db: AsyncIOMotorDatabase) -> int:
    pending = await store.get_pending_analysis(db, limit=ANALYSIS_BATCH)
    if not pending:
        return 0
    sem = asyncio.Semaphore(ANALYSIS_CONCURRENCY)

    async def _one(doc):
        async with sem:
            out = await analyze_article(doc["title"], doc.get("original_summary", ""), doc["id"])
            update = {"is_analyzed": True}
            if out:
                # Only overwrite category if relevant
                if not out.get("is_intel_relevant", True):
                    update.update({"is_intel_relevant": False})
                update.update({
                    "summary": out.get("summary") or doc.get("original_summary", "")[:280],
                    "category": out.get("category", doc.get("category", "general")),
                    "threat_level": out.get("threat_level", "low"),
                    "confidence_level": out.get("confidence_level", "developing"),
                    "actor_type": out.get("actor_type", "unknown"),
                    "place": out.get("place"),
                    "country": out.get("country") or "",
                    "region": out.get("region") or "Global",
                    "tags": out.get("tags", []),
                })
            else:
                # fallback: keep at low/general
                update.update({
                    "summary": doc.get("original_summary", "")[:280],
                })
            await store.update_article(db, doc["id"], update)
            return True

    results = await asyncio.gather(*[_one(d) for d in pending], return_exceptions=True)
    return sum(1 for r in results if r is True)


async def geocode_pending(db: AsyncIOMotorDatabase) -> int:
    pending = await store.get_pending_geocoding(db, limit=GEOCODE_BATCH)
    if not pending:
        return 0
    done = 0
    for doc in pending:
        coords = await geocode(doc.get("place"), doc.get("country"))
        if coords:
            update = {
                "lat": coords["lat"],
                "lon": coords["lon"],
                "is_geocoded": True,
            }
            await store.update_article(db, doc["id"], update)
            # Broadcast
            merged = {**doc, **update}
            await ws_manager.broadcast({"type": "new", "article": merged})
            done += 1
        else:
            # Mark geocoded=True with null lat so we don't retry forever
            await store.update_article(db, doc["id"], {"is_geocoded": True})
        # rate limit Nominatim
        await asyncio.sleep(GEOCODE_DELAY)
    return done


async def worker_loop(db: AsyncIOMotorDatabase) -> None:
    """Continuous loop: fetch -> analyze -> geocode -> repeat."""
    _state["running"] = True
    # Initial run
    try:
        await fetch_cycle(db)
    except Exception as e:
        logger.exception(f"initial fetch failed: {e}")

    while True:
        try:
            # Run analyze + geocode more often than fetch
            analyzed = await analyze_pending(db)
            geoc = await geocode_pending(db)
            if analyzed or geoc:
                logger.info(f"[intel] analyzed={analyzed} geocoded={geoc}")
        except Exception as e:
            logger.exception(f"analyze/geocode error: {e}")

        # Every fetch interval, fetch again
        now = datetime.utcnow()
        last = _state.get("last_fetch")
        need_fetch = True
        if last:
            try:
                last_dt = datetime.fromisoformat(last)
                if (now - last_dt).total_seconds() < FETCH_INTERVAL_SEC:
                    need_fetch = False
            except Exception:
                pass
        if need_fetch:
            try:
                await fetch_cycle(db)
            except Exception as e:
                logger.exception(f"fetch_cycle error: {e}")

        await asyncio.sleep(IDLE_SLEEP)
