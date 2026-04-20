"""MongoDB persistence layer for intel articles."""
from __future__ import annotations
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from .models import IntelArticle

logger = logging.getLogger(__name__)

COLLECTION = "intel_articles"


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    coll = db[COLLECTION]
    await coll.create_index("content_hash", unique=True)
    await coll.create_index([("published_at", -1)])
    await coll.create_index("category")
    await coll.create_index("threat_level")
    await coll.create_index("source")
    await coll.create_index("is_analyzed")
    await coll.create_index("is_geocoded")


async def exists_hash(db: AsyncIOMotorDatabase, content_hash: str) -> bool:
    doc = await db[COLLECTION].find_one({"content_hash": content_hash}, {"_id": 1})
    return doc is not None


async def insert_article(db: AsyncIOMotorDatabase, article: IntelArticle) -> bool:
    try:
        doc = article.model_dump()
        await db[COLLECTION].insert_one(doc)
        return True
    except Exception as e:
        # duplicate key
        if "duplicate key" in str(e).lower():
            return False
        logger.warning(f"insert_article error: {e}")
        return False


async def update_article(db: AsyncIOMotorDatabase, article_id: str, update: Dict[str, Any]) -> None:
    await db[COLLECTION].update_one({"id": article_id}, {"$set": update})


async def list_articles(
    db: AsyncIOMotorDatabase,
    limit: int = 100,
    category: Optional[str] = None,
    threat_level: Optional[str] = None,
    source: Optional[str] = None,
    since_hours: Optional[int] = None,
    geocoded_only: bool = False,
    search: Optional[str] = None,
    relevant_only: bool = True,
    analyzed_only: bool = False,
) -> List[Dict[str, Any]]:
    query: Dict[str, Any] = {}
    if relevant_only:
        query["is_intel_relevant"] = True
    if analyzed_only:
        query["is_analyzed"] = True
    if category:
        query["category"] = category
    if threat_level:
        query["threat_level"] = threat_level
    if source:
        query["source"] = source
    if since_hours:
        query["published_at"] = {"$gte": datetime.utcnow() - timedelta(hours=since_hours)}
    if geocoded_only:
        query["is_geocoded"] = True
        query["lat"] = {"$ne": None}
    if search:
        query["$or"] = [
            {"title": {"$regex": search, "$options": "i"}},
            {"summary": {"$regex": search, "$options": "i"}},
            {"tags": {"$regex": search, "$options": "i"}},
        ]
    cursor = db[COLLECTION].find(query, {"_id": 0}).sort("published_at", -1).limit(limit)
    return await cursor.to_list(length=limit)
    if source:
        query["source"] = source
    if since_hours:
        query["published_at"] = {"$gte": datetime.utcnow() - timedelta(hours=since_hours)}
    if geocoded_only:
        query["is_geocoded"] = True
        query["lat"] = {"$ne": None}
    if search:
        query["$or"] = [
            {"title": {"$regex": search, "$options": "i"}},
            {"summary": {"$regex": search, "$options": "i"}},
            {"tags": {"$regex": search, "$options": "i"}},
        ]
    cursor = db[COLLECTION].find(query, {"_id": 0}).sort("published_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


async def get_pending_analysis(db: AsyncIOMotorDatabase, limit: int = 20) -> List[Dict[str, Any]]:
    cursor = db[COLLECTION].find({"is_analyzed": False}, {"_id": 0}).sort("published_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


async def get_pending_geocoding(db: AsyncIOMotorDatabase, limit: int = 10) -> List[Dict[str, Any]]:
    cursor = db[COLLECTION].find(
        {"is_analyzed": True, "is_geocoded": False, "place": {"$ne": None}}, {"_id": 0}
    ).sort("published_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


async def stats(db: AsyncIOMotorDatabase) -> Dict[str, Any]:
    total = await db[COLLECTION].count_documents({})
    last_24h = await db[COLLECTION].count_documents(
        {"published_at": {"$gte": datetime.utcnow() - timedelta(hours=24)}}
    )
    last_1h = await db[COLLECTION].count_documents(
        {"published_at": {"$gte": datetime.utcnow() - timedelta(hours=1)}}
    )
    critical = await db[COLLECTION].count_documents(
        {"threat_level": "critical", "published_at": {"$gte": datetime.utcnow() - timedelta(hours=24)}}
    )
    geocoded = await db[COLLECTION].count_documents({"is_geocoded": True})
    by_category = {}
    pipeline = [
        {"$match": {"published_at": {"$gte": datetime.utcnow() - timedelta(hours=24)}}},
        {"$group": {"_id": "$category", "count": {"$sum": 1}}},
    ]
    async for row in db[COLLECTION].aggregate(pipeline):
        by_category[row["_id"]] = row["count"]
    return {
        "total": total,
        "last_24h": last_24h,
        "last_1h": last_1h,
        "critical_24h": critical,
        "geocoded": geocoded,
        "by_category": by_category,
    }


async def prune_old(db: AsyncIOMotorDatabase, days: int = 14) -> int:
    res = await db[COLLECTION].delete_many(
        {"published_at": {"$lt": datetime.utcnow() - timedelta(days=days)}}
    )
    return res.deleted_count or 0
