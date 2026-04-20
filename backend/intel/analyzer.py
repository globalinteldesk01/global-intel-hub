"""LLM-based article analysis + Nominatim geocoding."""
from __future__ import annotations
import asyncio
import json
import logging
import os
import re
from typing import Optional, Dict, Any

import httpx
from emergentintegrations.llm.chat import LlmChat, UserMessage

logger = logging.getLogger(__name__)

LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")
LLM_PROVIDER = "gemini"
LLM_MODEL = "gemini-2.5-flash"

# Region lookup from country
_REGION_MAP = {
    # Europe
    **{c: "Europe" for c in ["Ukraine", "Russia", "Germany", "France", "United Kingdom", "UK", "Spain", "Italy", "Poland", "Romania", "Netherlands", "Belgium", "Sweden", "Norway", "Finland", "Denmark", "Austria", "Switzerland", "Greece", "Portugal", "Ireland", "Czech Republic", "Slovakia", "Hungary", "Bulgaria", "Serbia", "Croatia", "Bosnia and Herzegovina", "Albania", "Estonia", "Latvia", "Lithuania", "Belarus", "Moldova", "Kosovo", "Montenegro", "North Macedonia", "Iceland", "Luxembourg", "Malta"]},
    # Middle East
    **{c: "Middle East" for c in ["Israel", "Palestine", "Gaza", "West Bank", "Lebanon", "Syria", "Iraq", "Iran", "Saudi Arabia", "Yemen", "UAE", "United Arab Emirates", "Qatar", "Bahrain", "Oman", "Kuwait", "Jordan", "Turkey"]},
    # Africa
    **{c: "Africa" for c in ["Egypt", "Libya", "Tunisia", "Algeria", "Morocco", "Sudan", "South Sudan", "Ethiopia", "Somalia", "Kenya", "Uganda", "Tanzania", "Rwanda", "Burundi", "DR Congo", "Congo", "Nigeria", "Ghana", "Ivory Coast", "Senegal", "Mali", "Burkina Faso", "Niger", "Chad", "Cameroon", "South Africa", "Zimbabwe", "Zambia", "Mozambique", "Angola", "Madagascar", "Eritrea", "Djibouti", "Central African Republic"]},
    # Asia
    **{c: "Asia" for c in ["China", "Japan", "South Korea", "North Korea", "Taiwan", "Hong Kong", "Vietnam", "Thailand", "Philippines", "Indonesia", "Malaysia", "Singapore", "Myanmar", "Cambodia", "Laos", "India", "Pakistan", "Bangladesh", "Sri Lanka", "Nepal", "Bhutan", "Maldives", "Afghanistan", "Kazakhstan", "Uzbekistan", "Turkmenistan", "Kyrgyzstan", "Tajikistan", "Mongolia"]},
    # North America
    **{c: "North America" for c in ["United States", "USA", "US", "Canada", "Mexico", "Cuba", "Haiti", "Dominican Republic", "Jamaica", "Panama", "Costa Rica", "Honduras", "Guatemala", "El Salvador", "Nicaragua", "Belize", "Puerto Rico"]},
    # South America
    **{c: "South America" for c in ["Brazil", "Argentina", "Chile", "Colombia", "Venezuela", "Peru", "Ecuador", "Bolivia", "Paraguay", "Uruguay", "Guyana", "Suriname"]},
    # Oceania
    **{c: "Oceania" for c in ["Australia", "New Zealand", "Papua New Guinea", "Fiji", "Solomon Islands", "Vanuatu", "Samoa", "Tonga"]},
}


def infer_region(country: Optional[str]) -> str:
    if not country:
        return "Global"
    return _REGION_MAP.get(country.strip(), "Global")


ANALYZE_SYSTEM = (
    "You are an OSINT intelligence analyst. Analyze a news headline and summary and output a STRICT JSON object "
    "with this exact schema and nothing else:\n"
    "{\n"
    '  "is_intel_relevant": bool,          // true if relevant to geopolitical, security, conflict, humanitarian, cyber, economic, disaster intelligence. false if entertainment, sports, celebrity, opinion columns, ads.\n'
    '  "brief": str,                       // 2-sentence factual brief (<=280 chars).\n'
    '  "category": str,                    // one of: security, diplomacy, economy, conflict, humanitarian, technology, cyber, military, natural_disaster, general.\n'
    '  "threat_level": str,                // one of: critical, high, elevated, low.\n'
    '  "confidence_level": str,            // one of: verified, developing, breaking.\n'
    '  "actor_type": str,                  // one of: state, non-state, organization, unknown.\n'
    '  "place": str|null,                  // most specific location (city, region, landmark) if known, else null.\n'
    '  "country": str|null,                // country name in English, or null if not location-bound.\n'
    '  "tags": [str]                       // 3-8 short lowercase keywords.\n'
    "}\n"
    "Rules: respond with ONLY the JSON, no markdown, no prose. Be concise and accurate. If no location is involved, set place/country null."
)


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    # strip code fences
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    # find first { and last }
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


async def analyze_article(title: str, summary: str, article_id: str) -> Optional[Dict[str, Any]]:
    """Call Gemini to classify + locate an article. Returns a normalized dict or None."""
    if not LLM_KEY:
        logger.warning("EMERGENT_LLM_KEY not set; skipping analysis")
        return None
    try:
        chat = LlmChat(
            api_key=LLM_KEY,
            session_id=f"intel-{article_id}",
            system_message=ANALYZE_SYSTEM,
        ).with_model(LLM_PROVIDER, LLM_MODEL)
        prompt = f"HEADLINE: {title}\n\nSUMMARY: {summary[:600]}\n\nReturn JSON only."
        resp = await chat.send_message(UserMessage(text=prompt))
        data = _extract_json(resp if isinstance(resp, str) else str(resp))
        if not data:
            return None
        # validate/normalize
        cat = (data.get("category") or "general").lower()
        tl = (data.get("threat_level") or "low").lower()
        cl = (data.get("confidence_level") or "developing").lower()
        at = (data.get("actor_type") or "unknown").lower()
        if cat not in {"security", "diplomacy", "economy", "conflict", "humanitarian", "technology", "cyber", "military", "natural_disaster", "general"}:
            cat = "general"
        if tl not in {"critical", "high", "elevated", "low"}:
            tl = "low"
        if cl not in {"verified", "developing", "breaking"}:
            cl = "developing"
        if at not in {"state", "non-state", "organization", "unknown"}:
            at = "unknown"
        country = data.get("country") or None
        return {
            "is_intel_relevant": bool(data.get("is_intel_relevant", True)),
            "summary": (data.get("brief") or "")[:320],
            "category": cat,
            "threat_level": tl,
            "confidence_level": cl,
            "actor_type": at,
            "place": (data.get("place") or None),
            "country": country,
            "region": infer_region(country),
            "tags": [str(t).lower()[:30] for t in (data.get("tags") or [])][:8],
        }
    except Exception as e:
        logger.info(f"LLM analyze error: {e}")
        return None


# ---- Nominatim geocoding (free, respect 1 req/sec) ----
_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
_GEO_CACHE: Dict[str, Dict[str, float]] = {}


async def geocode(place: Optional[str], country: Optional[str] = None) -> Optional[Dict[str, float]]:
    if not place and not country:
        return None
    q = ", ".join([p for p in [place, country] if p])
    key = q.lower()
    if key in _GEO_CACHE:
        return _GEO_CACHE[key]
    try:
        params = {"q": q, "format": "json", "limit": "1"}
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                _NOMINATIM_URL,
                params=params,
                headers={"User-Agent": "IntelDashboard/1.0 (osint-monitor)"},
                timeout=10,
            )
            if resp.status_code != 200:
                return None
            arr = resp.json()
            if not arr:
                return None
            r = arr[0]
            out = {"lat": float(r.get("lat")), "lon": float(r.get("lon"))}
            _GEO_CACHE[key] = out
            return out
    except Exception as e:
        logger.info(f"Geocode failed {q}: {e}")
        return None
