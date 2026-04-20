"""Real-time OSINT intel sources.
Free, publicly available RSS feeds + open APIs (GDELT, USGS, ReliefWeb).
"""
from typing import List, Dict

# RSS feeds organized by category
RSS_SOURCES: List[Dict[str, str]] = [
    # Top-tier wire services / world news
    {"name": "Reuters World", "url": "https://feeds.reuters.com/Reuters/worldNews", "credibility": "high", "category": "general"},
    {"name": "BBC World", "url": "http://feeds.bbci.co.uk/news/world/rss.xml", "credibility": "high", "category": "general"},
    {"name": "Al Jazeera", "url": "https://www.aljazeera.com/xml/rss/all.xml", "credibility": "high", "category": "general"},
    {"name": "AP Top News", "url": "https://rsshub.app/apnews/topics/apf-topnews", "credibility": "high", "category": "general"},
    {"name": "CNN World", "url": "http://rss.cnn.com/rss/edition_world.rss", "credibility": "medium", "category": "general"},
    {"name": "The Guardian World", "url": "https://www.theguardian.com/world/rss", "credibility": "high", "category": "general"},
    {"name": "NYT World", "url": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "credibility": "high", "category": "general"},
    {"name": "Deutsche Welle", "url": "https://rss.dw.com/rdf/rss-en-world", "credibility": "high", "category": "general"},
    {"name": "France24", "url": "https://www.france24.com/en/rss", "credibility": "high", "category": "general"},
    {"name": "NHK World", "url": "https://www3.nhk.or.jp/nhkworld/en/news/feeds/", "credibility": "high", "category": "general"},

    # Conflict / Military / Defense
    {"name": "Defense News", "url": "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml", "credibility": "high", "category": "conflict"},
    {"name": "The War Zone", "url": "https://www.twz.com/feed", "credibility": "medium", "category": "conflict"},
    {"name": "Jerusalem Post", "url": "https://www.jpost.com/rss/rssfeedsheadlines.aspx", "credibility": "medium", "category": "conflict"},
    {"name": "Times of Israel", "url": "https://www.timesofisrael.com/feed/", "credibility": "medium", "category": "conflict"},
    {"name": "Kyiv Independent", "url": "https://kyivindependent.com/rss/", "credibility": "high", "category": "conflict"},

    # Cyber / Tech
    {"name": "Bleeping Computer", "url": "https://www.bleepingcomputer.com/feed/", "credibility": "high", "category": "cyber"},
    {"name": "The Hacker News", "url": "https://feeds.feedburner.com/TheHackersNews", "credibility": "high", "category": "cyber"},
    {"name": "Krebs on Security", "url": "https://krebsonsecurity.com/feed/", "credibility": "high", "category": "cyber"},

    # Humanitarian
    {"name": "ReliefWeb Updates", "url": "https://reliefweb.int/updates/rss.xml", "credibility": "high", "category": "humanitarian"},

    # Europe / regional
    {"name": "Euronews", "url": "https://www.euronews.com/rss?format=mrss&level=theme&name=news", "credibility": "high", "category": "general"},

    # Asia
    {"name": "South China Morning Post", "url": "https://www.scmp.com/rss/91/feed", "credibility": "high", "category": "general"},

    # Africa
    {"name": "AllAfrica", "url": "https://allafrica.com/tools/headlines/rdf/latest/headlines.rdf", "credibility": "medium", "category": "general"},
]

# Open data APIs (real-time disasters / events)
USGS_EARTHQUAKE_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_hour.geojson"
USGS_EARTHQUAKE_DAY_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"

# GDELT 2.0 DOC API (15-min updated global event database)
GDELT_DOC_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
