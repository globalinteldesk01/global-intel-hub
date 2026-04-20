"""Pydantic models for intel articles."""
from __future__ import annotations
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
import uuid


class IntelArticle(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content_hash: str  # dedup key (sha1 of title+url)
    title: str
    summary: str = ""
    original_summary: str = ""
    url: str
    source: str
    source_credibility: str = "medium"  # high|medium|low
    published_at: datetime = Field(default_factory=datetime.utcnow)
    fetched_at: datetime = Field(default_factory=datetime.utcnow)

    # Geographic
    lat: Optional[float] = None
    lon: Optional[float] = None
    place: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None  # continent-ish

    # Classification
    category: str = "general"  # security|diplomacy|economy|conflict|humanitarian|technology|cyber|military|natural_disaster|general
    threat_level: str = "low"  # critical|high|elevated|low
    confidence_level: str = "developing"  # verified|developing|breaking
    actor_type: str = "unknown"  # state|non-state|organization|unknown
    tags: List[str] = Field(default_factory=list)

    # Meta
    is_analyzed: bool = False
    is_geocoded: bool = False
    is_intel_relevant: bool = True
    magnitude: Optional[float] = None  # for earthquakes etc.
    raw_type: str = "rss"  # rss|gdelt|usgs|reliefweb

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class IntelArticleOut(IntelArticle):
    pass
