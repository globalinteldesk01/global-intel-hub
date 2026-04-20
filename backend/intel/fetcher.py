"""Fetchers for various real-time news sources.
- RSS feeds via feedparser
- GDELT 2.0 DOC API
- USGS earthquake GeoJSON
"""
from __future__ import annotations
import asyncio
import hashlib
import logging
import re
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

import httpx
import feedparser

from .models import IntelArticle
from .sources import RSS_SOURCES, USGS_EARTHQUAKE_DAY_URL, GDELT_DOC_URL

logger = logging.getLogger(__name__)

USER_AGENT = "IntelDashboard/1.0 (OSINT monitor; contact: admin@intel.local)"


def _hash(*parts: str) -> str:
    return hashlib.sha1("||".join(p or "" for p in parts).encode("utf-8")).hexdigest()


def _strip_html(s: str) -> str:
    if not s:
        return ""
    # remove tags
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _parse_time(entry) -> datetime:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        t = getattr(entry, key, None) or (entry.get(key) if isinstance(entry, dict) else None)
        if t:
            try:
                return datetime(*t[:6], tzinfo=timezone.utc).replace(tzinfo=None)
            except Exception:
                pass
    return datetime.utcnow()


async def fetch_rss_source(client: httpx.AsyncClient, src: Dict[str, str]) -> List[IntelArticle]:
    """Fetch and parse a single RSS feed."""
    try:
        resp = await client.get(src["url"], timeout=15, headers={"User-Agent": USER_AGENT})
        if resp.status_code != 200:
            logger.info(f"RSS {src['name']} -> HTTP {resp.status_code}")
            return []
        # feedparser is sync; run in thread
        parsed = await asyncio.to_thread(feedparser.parse, resp.content)
    except Exception as e:
        logger.info(f"RSS fetch failed {src['name']}: {e}")
        return []

    articles: List[IntelArticle] = []
    for entry in parsed.entries[:40]:  # cap per source
        title = _strip_html(getattr(entry, "title", "") or "")
        url = getattr(entry, "link", "") or ""
        if not title or not url:
            continue
        summary = _strip_html(getattr(entry, "summary", "") or getattr(entry, "description", "") or "")
        # trim summary
        if len(summary) > 800:
            summary = summary[:800] + "\u2026"
        published_at = _parse_time(entry)
        ch = _hash(title, url)
        articles.append(
            IntelArticle(
                content_hash=ch,
                title=title,
                summary="",
                original_summary=summary,
                url=url,
                source=src["name"],
                source_credibility=src.get("credibility", "medium"),
                published_at=published_at,
                category=src.get("category", "general"),
                raw_type="rss",
            )
        )
    return articles


async def fetch_all_rss() -> List[IntelArticle]:
    async with httpx.AsyncClient(follow_redirects=True) as client:
        tasks = [fetch_rss_source(client, s) for s in RSS_SOURCES]
        results = await asyncio.gather(*tasks, return_exceptions=True)
    out: List[IntelArticle] = []
    for r in results:
        if isinstance(r, list):
            out.extend(r)
    return out


# ----- USGS earthquake -----
def _mag_to_threat(mag: float) -> str:
    if mag >= 7.0:
        return "critical"
    if mag >= 6.0:
        return "high"
    if mag >= 5.0:
        return "elevated"
    return "low"


async def fetch_usgs() -> List[IntelArticle]:
    url = USGS_EARTHQUAKE_DAY_URL
    try:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            resp = await client.get(url, timeout=15, headers={"User-Agent": USER_AGENT})
            if resp.status_code != 200:
                return []
            data = resp.json()
    except Exception as e:
        logger.info(f"USGS fetch failed: {e}")
        return []

    articles: List[IntelArticle] = []
    for feat in data.get("features", []):
        props = feat.get("properties", {})
        geom = feat.get("geometry", {}) or {}
        coords = geom.get("coordinates") or []  # [lon, lat, depth]
        if len(coords) < 2:
            continue
        lon, lat = coords[0], coords[1]
        mag = props.get("mag") or 0.0
        place = props.get("place") or "Unknown location"
        title = f"M{mag:.1f} earthquake - {place}"
        url = props.get("url", "") or f"https://earthquake.usgs.gov/earthquakes/eventpage/{feat.get('id','')}"
        ts = props.get("time")
        published_at = datetime.utcfromtimestamp(ts / 1000.0) if ts else datetime.utcnow()
        ch = _hash("usgs", feat.get("id", ""))
        articles.append(
            IntelArticle(
                content_hash=ch,
                title=title,
                summary=f"Magnitude {mag:.1f} earthquake reported {place}. Source: USGS.",
                original_summary=f"{props.get('title','')}",
                url=url,
                source="USGS Earthquakes",
                source_credibility="high",
                published_at=published_at,
                lat=float(lat),
                lon=float(lon),
                place=place,
                country="",
                region="",
                category="natural_disaster",
                threat_level=_mag_to_threat(float(mag)),
                confidence_level="verified",
                actor_type="non-state",
                tags=["earthquake", "disaster", "usgs"],
                magnitude=float(mag),
                is_analyzed=True,  # no LLM needed
                is_geocoded=True,
                raw_type="usgs",
            )
        )
    return articles


# ----- GDELT DOC -----
async def fetch_gdelt(query: str = "sourcelang:eng", max_records: int = 50) -> List[IntelArticle]:
    """GDELT 2.0 DOC API - recent articles globally."""
    params = {
        "query": query,
        "mode": "ArtList",
        "format": "json",
        "maxrecords": str(max_records),
        "sort": "DateDesc",
        "timespan": "1h",
    }
    try:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            resp = await client.get(GDELT_DOC_URL, params=params, timeout=20, headers={"User-Agent": USER_AGENT})
            if resp.status_code != 200:
                return []
            # GDELT occasionally returns non-JSON error text
            try:
                data = resp.json()
            except Exception:
                return []
    except Exception as e:
        logger.info(f"GDELT fetch failed: {e}")
        return []

    out: List[IntelArticle] = []
    for item in data.get("articles", [])[:max_records]:
        title = _strip_html(item.get("title", ""))
        url = item.get("url", "")
        if not title or not url:
            continue
        domain = item.get("domain", "GDELT")
        seendate = item.get("seendate", "")  # YYYYMMDDTHHMMSSZ
        try:
            published_at = datetime.strptime(seendate, "%Y%m%dT%H%M%SZ")
        except Exception:
            published_at = datetime.utcnow()
        ch = _hash("gdelt", url)
        out.append(
            IntelArticle(
                content_hash=ch,
                title=title,
                summary="",
                original_summary="",
                url=url,
                source=f"GDELT ({domain})",
                source_credibility="medium",
                published_at=published_at,
                category="general",
                raw_type="gdelt",
            )
        )
    return out
