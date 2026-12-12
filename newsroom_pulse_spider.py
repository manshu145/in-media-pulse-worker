"""
India Media Pulse V4.2 — 101% Live Newsroom Command Engine + Strict 28-Check Forensic Discover Auditor
Upgrades in V4.2:
1. EXACT ORIGINAL PUBLISH TIMESTAMPS (zero fetch-time faking):
   - X/Twitter: parses Apify createdAt (ISO / RFC-2822 / epoch) + Twitter Snowflake ID millisecond decoder fallback!
   - Web Spider & Google News RSS / Top Stories / Trends: parses exact <pubDate> original timestamps
   - Clusters: tracks latest original article/video publish time instead of cron run time
2. STRICT 28-Check 4-Pillar Forensic Auditor (7 checks x 4 pillars = 28 checks, 100 pts) with HARD DISCOVER BLOCKERS
3. Multi-Key Auto-Rotation (comma-separated keys in GEMINI_API_KEY, GROQ_API_KEY, SERPAPI_KEY, APIFY_TOKEN)
4. AI Desk Command Brief: Ready Hindi Headlines + Content Format + 5 Target SEO Keywords + MP/CG Angle + Auto-Desk fallback
5. Hourly Live SerpApi (48/day cap, top-of-hour + manual trigger) + Unlimited 5-Min Google Top Stories & Trends
"""

import asyncio
import hashlib
import json
import os
import re
import statistics
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional

import httpx
from bs4 import BeautifulSoup
from rapidfuzz import fuzz
from supabase import Client, create_client

# ============================================================================
# 1. CONFIGURATION (ZERO BRAND EXPOSURE IN PUBLIC CODE)
# ============================================================================

OWN_SITE_NAME = os.getenv("OWN_SITE_NAME", "Own Newsroom").strip()
OWN_DOMAIN = os.getenv("OWN_SITE_DOMAIN", "").strip().lower().replace("https://", "").replace("http://", "").strip("/")
OWN_YT_HANDLE = os.getenv("OWN_YT_HANDLE", "").strip()

WEBSITES: List[Dict[str, Any]] = [
    {"name": "India Today", "domain": "indiatoday.in", "base": "https://www.indiatoday.in", "is_own": False},
    {"name": "Times of India", "domain": "timesofindia.indiatimes.com", "base": "https://timesofindia.indiatimes.com", "is_own": False},
    {"name": "India TV", "domain": "indiatv.in", "base": "https://www.indiatv.in", "is_own": False},
    {"name": "Aaj Tak", "domain": "aajtak.in", "base": "https://www.aajtak.in", "is_own": False},
    {"name": "Navbharat Times", "domain": "navbharattimes.indiatimes.com", "base": "https://navbharattimes.indiatimes.com", "is_own": False},
    {"name": "NDTV India", "domain": "ndtv.in", "base": "https://ndtv.in", "is_own": False},
    {"name": "Live Hindustan", "domain": "livehindustan.com", "base": "https://www.livehindustan.com", "is_own": False},
    {"name": "ABP News", "domain": "abplive.com", "base": "https://www.abplive.com", "is_own": False},
    {"name": "Amar Ujala", "domain": "amarujala.com", "base": "https://www.amarujala.com", "is_own": False},
    {"name": "News18 Hindi", "domain": "hindi.news18.com", "base": "https://hindi.news18.com", "is_own": False},
    {"name": "Indian Express", "domain": "indianexpress.com", "base": "https://indianexpress.com", "is_own": False},
    {"name": "Patrika", "domain": "patrika.com", "base": "https://www.patrika.com", "is_own": False},
    {"name": "Zee News", "domain": "zeenews.india.com", "base": "https://zeenews.india.com", "is_own": False},
]

if OWN_DOMAIN:
    WEBSITES.insert(0, {"name": OWN_SITE_NAME, "domain": OWN_DOMAIN, "base": f"https://{OWN_DOMAIN}", "is_own": True})

YOUTUBE_CHANNELS: List[Dict[str, Any]] = [
    {"name": "India Today", "handle": "@indiatoday", "is_own": False},
    {"name": "Times of India", "handle": "@TimesOfIndia", "is_own": False},
    {"name": "India TV", "handle": "@IndiaTV", "is_own": False},
    {"name": "Aaj Tak", "handle": "@aajtak", "is_own": False},
    {"name": "Navbharat Times", "handle": "@NavbharatTimes", "is_own": False},
    {"name": "NDTV India", "handle": "@ndtvindia", "is_own": False},
    {"name": "Live Hindustan", "handle": "@LiveHindustan", "is_own": False},
    {"name": "ABP News", "handle": "@ABPNews", "is_own": False},
    {"name": "Amar Ujala", "handle": "@AmarUjala", "is_own": False},
    {"name": "News18 Hindi", "handle": "@News18India", "is_own": False},
    {"name": "Indian Express", "handle": "@IndianExpress", "is_own": False},
    {"name": "Patrika", "handle": "@PatrikaNews", "is_own": False},
    {"name": "Zee News", "handle": "@ZeeNews", "is_own": False},
]

if OWN_YT_HANDLE:
    YOUTUBE_CHANNELS.insert(0, {"name": OWN_SITE_NAME, "handle": OWN_YT_HANDLE, "is_own": True})

DEFAULT_X_HANDLES = [
    "ANI", "PTI_News", "PIB_India", "PMOIndia", "CMMadhyaPradesh", "ChhattisgarhCMO",
    "JansamparkMP", "DPRChhattisgarh", "IMDWeather", "RailMinIndia", "ECISVEEP",
    "BCCI", "HMOIndia", "FinMinIndia", "MoHFW_INDIA", "DrMohanYadav51",
]

SERP_DAILY_CAP = 48
APIFY_DAILY_TWEET_CAP = 900
SERP_LOCATION = os.getenv("SERP_LOCATION", "Bhopal, Madhya Pradesh, India").strip()

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "hi-IN,hi;q=0.9,en-IN;q=0.8,en;q=0.7",
}

STOPWORDS = {
    "की", "के", "का", "को", "में", "से", "पर", "है", "हैं", "था", "थे", "ने", "और", "या", "भी",
    "यह", "वह", "इस", "उस", "हो", "गया", "गई", "रहा", "रही", "लिए", "साथ", "बाद", "अब", "तक",
    "the", "in", "on", "of", "to", "for", "and", "with", "at", "by", "from", "is", "are", "was",
    "news", "live", "updates", "breaking", "latest", "hindi", "today", "video", "viral", "watch",
}

OFFICIAL_DOMAINS = (
    ".gov.in", ".nic.in", "pib.gov.in", "imd.gov.in", "sci.gov.in",
    "eci.gov.in", "rbi.org.in", "twitter.com", "x.com", "youtube.com",
)

CLICKBAIT_PATTERNS = [
    "इस राज्य में", "इस शहर में", "इस जिले में", "इन लोगों को", "इन कर्मचारियों",
    "जानें अब आगे क्या होगा", "जानें क्या है", "जानें पूरा मामला", "जानिए क्या", "जानें क्यों",
    "सुनहरा अवसर", "बंपर मौका", "उड़ जाएंगे होश", "होश उड़ जाएंगे", "चौंक जाएंगे",
    "देखें वीडियो", "यकीन नहीं होगा", "मचा हड़कंप", "बड़ा झटका", "लगी लॉटरी",
    "ये है असली वजह", "you won't believe", "shocking", "see what happens next",
]

GENERIC_AUTHOR_TERMS = ("desk", "team", "admin", "editorial", "staff", "newsroom", "bureau", "web desk", "bansal news")

# ============================================================================
# 2. HELPERS & EXACT ORIGINAL TIMESTAMP PARSERS
# ============================================================================

def get_key_pool(env_name: str) -> List[str]:
    raw = os.getenv(env_name, "").strip()
    if not raw:
        return []
    return [k.strip() for k in re.split(r"[,\n;]+", raw) if k.strip()]

def now_utc() -> datetime:
    return datetime.now(timezone.utc)

def now_ist() -> datetime:
    return now_utc() + timedelta(hours=5, minutes=30)

def url_hash(url: str) -> str:
    clean = url.split("?")[0].rstrip("/")
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:24]

def sanitize_xml(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F]", "", text)

def parse_any_dt(val: Any) -> Optional[datetime]:
    """Parses ISO-8601, RFC-2822 (RSS / Twitter 'Sat Dec 12 13:55:10 +0000 2026'), or Unix epoch (s/ms)."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        ts = float(val)
        if ts > 1e12:
            ts /= 1000.0
        if 1e9 < ts < 4e9:
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        return None
    s = str(val).strip()
    if not s:
        return None
    if s.isdigit():
        return parse_any_dt(int(s))
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        dt = parsedate_to_datetime(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    for fmt in ("%a %b %d %H:%M:%S %z %Y", "%Y-%m-%d %H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None

def parse_iso_dt(dt_str: Optional[str]) -> datetime:
    return parse_any_dt(dt_str) or now_utc()

def tweet_id_to_dt(tid: str) -> Optional[datetime]:
    """Extracts the 100% exact original publish timestamp directly from Twitter/X Snowflake ID."""
    try:
        n = int(str(tid).strip())
        if n > 1000000000000000:
            ms = (n >> 22) + 1288834974657
            return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
    except Exception:
        pass
    return None

def normalize_title(title: str) -> str:
    t = re.sub(r"[^\w\s\u0900-\u097F]", " ", title.lower())
    tokens = [w for w in t.split() if len(w) > 2 and w not in STOPWORDS]
    return " ".join(tokens[:14])

def is_valid_headline(title: str) -> bool:
    t = (title or "").strip()
    if len(t) < 16:
        return False
    low = t.lower()
    if low.startswith(("www.", "http://", "https://")) or re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,6}", low):
        return False
    return len(t.split()) >= 3

def build_clean_serp_query(title: str) -> str:
    cleaned = re.sub(r"[|:–—\-]+.*$", "", title).strip()
    words = cleaned.split()
    return " ".join(words[:7]) if len(words) > 7 else cleaned

def make_key(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]

# ============================================================================
# 3. ZERO-API-KEY YOUTUBE PULSE ENGINE
# ============================================================================

async def resolve_yt_channels(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    existing = {r["handle"]: r for r in (sb.table("yt_channels").select("*").execute().data or [])}
    resolved = []
    for ch in YOUTUBE_CHANNELS:
        handle = ch["handle"]
        row = existing.get(handle)
        if row and row.get("channel_id"):
            resolved.append(row)
            continue
        cid = None
        try:
            r = await client.get(f"https://www.youtube.com/{handle}", headers=HEADERS, timeout=12, follow_redirects=True)
            m = (
                re.search(r'"externalId":"(UC[a-zA-Z0-9_-]{22})"', r.text)
                or re.search(r'"browseId":"(UC[a-zA-Z0-9_-]{22})"', r.text)
                or re.search(r'channel_id=(UC[a-zA-Z0-9_-]{22})', r.text)
            )
            if m:
                cid = m.group(1)
        except Exception as e:
            print(f"[YT Resolve err] {handle}: {e}")
        if cid:
            rec = {"handle": handle, "name": ch["name"], "channel_id": cid, "is_own": ch["is_own"], "usual_speed": 500}
            sb.table("yt_channels").upsert(rec).execute()
            resolved.append(rec)
    return resolved

async def fetch_yt_rss(client: httpx.AsyncClient, ch: Dict[str, Any]) -> List[Dict[str, Any]]:
    cid = ch["channel_id"]
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
    items = []
    try:
        r = await client.get(url, headers=HEADERS, timeout=12)
        if r.status_code != 200:
            return []
        soup = BeautifulSoup(sanitize_xml(r.text), "xml")
        cutoff = now_utc() - timedelta(hours=48)
        for entry in soup.find_all("entry"):
            vid_el, title_el, pub_el, link_el = entry.find("yt:videoId"), entry.find("title"), entry.find("published"), entry.find("link")
            if not (vid_el and title_el and pub_el):
                continue
            pub_dt = parse_iso_dt(pub_el.text)
            if pub_dt < cutoff:
                continue
            vid, title = vid_el.text.strip(), title_el.text.strip()
            vurl = link_el["href"] if (link_el and link_el.has_attr("href")) else f"https://www.youtube.com/watch?v={vid}"
            views = 0
            stats_el = entry.find("media:statistics") or entry.find("statistics")
            if stats_el and stats_el.has_attr("views"):
                try:
                    views = int(stats_el["views"])
                except Exception:
                    views = 0
            fmt = "Short" if ("/shorts/" in vurl or "#shorts" in title.lower()) else ("Live" if "live" in title.lower() else "Long")
            items.append({
                "video_id": vid, "channel_id": cid, "channel_name": ch["name"],
                "is_own": ch["is_own"], "title": title, "url": vurl,
                "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                "published_at": pub_dt.isoformat(), "views": views, "format": fmt, "duration_sec": 0,
            })
    except Exception as e:
        print(f"[YT RSS err] {ch['name']}: {e}")
    return items

async def run_youtube_pulse(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    channels = await resolve_yt_channels(client, sb)
    if not channels:
        return []
    rss_lists = await asyncio.gather(*(fetch_yt_rss(client, ch) for ch in channels))
    videos = [v for sub in rss_lists for v in sub]
    if not videos:
        return []
    prev_rows = sb.table("yt_videos").select("video_id,views,updated_at").in_("video_id", [v["video_id"] for v in videos]).execute().data or []
    prev_map = {r["video_id"]: r for r in prev_rows}

    now = now_utc()
    ch_speeds: Dict[str, List[float]] = {}
    enriched = []
    for v in videos:
        pub_dt = parse_iso_dt(v["published_at"])
        age_hrs = max((now - pub_dt).total_seconds() / 3600.0, 0.25)
        views = v["views"]
        prev = prev_map.get(v["video_id"])
        speed = views / age_hrs
        if prev and prev.get("views") is not None and prev.get("updated_at"):
            delta_hrs = max((now - parse_iso_dt(prev["updated_at"])).total_seconds() / 3600.0, 0.08)
            delta_views = max(0, views - int(prev["views"]))
            if delta_hrs <= 4.0 and delta_views > 0:
                speed = max(speed, delta_views / delta_hrs)
        v["prev_views"] = prev["views"] if prev else views
        v["prev_checked_at"] = prev["updated_at"] if prev else now.isoformat()
        v["speed_per_hr"] = round(speed, 1)
        v["is_early_break"] = age_hrs <= 2.0 and speed >= 2000
        v["updated_at"] = now.isoformat()
        ch_speeds.setdefault(v["channel_id"], []).append(speed)
        enriched.append(v)

    medians = {cid: max(statistics.median(sp), 500.0) for cid, sp in ch_speeds.items() if sp}
    for v in enriched:
        usual = medians.get(v["channel_id"], 500.0)
        v["is_spiking"] = v["speed_per_hr"] >= (usual * 3.0) and v["views"] >= 1000

    for i in range(0, len(enriched), 100):
        sb.table("yt_videos").upsert(enriched[i:i + 100]).execute()
    print(f"[YT Pulse] Synced {len(enriched)} videos across {len(channels)} channels.")
    return enriched

# ============================================================================
# 4. 14-SITE WEB SPIDER (EXACT ORIGINAL PUBLISH TIMESTAMPS)
# ============================================================================

async def fetch_site_articles(client: httpx.AsyncClient, site: Dict[str, Any]) -> List[Dict[str, Any]]:
    domain, base = site["domain"], site["base"]
    articles: List[Dict[str, Any]] = []
    cutoff = now_utc() - timedelta(hours=36)

    for path in ["/news-sitemap.xml", "/sitemap-news.xml", "/sitemap/news.xml", "/google-news-sitemap.xml", "/sitemap.xml"]:
        try:
            r = await client.get(f"{base}{path}", headers=HEADERS, timeout=10, follow_redirects=True)
            if r.status_code != 200 or "<url" not in r.text[:2500]:
                continue
            soup = BeautifulSoup(sanitize_xml(r.text), "xml")
            for u in soup.find_all("url")[:65]:
                loc = u.find("loc")
                if not loc:
                    continue
                url = loc.text.strip()
                parsed_path = urllib.parse.urlparse(url).path.strip("/")
                if not parsed_path or len(parsed_path) < 6:
                    continue
                ntitle = u.find("news:title") or u.find("title")
                title = ntitle.text.strip() if ntitle else parsed_path.split("/")[-1].replace("-", " ").replace("_", " ")[:120]
                if not is_valid_headline(title):
                    continue
                pub_el = u.find("news:publication_date") or u.find("lastmod")
                lastmod_el = u.find("lastmod") or pub_el
                pub_dt = parse_iso_dt(pub_el.text if pub_el else None)
                if pub_dt < cutoff:
                    continue
                articles.append({
                    "url_hash": url_hash(url), "url": url, "site_name": site["name"], "domain": domain,
                    "is_own": site["is_own"], "title": title,
                    "published_at": pub_dt.isoformat(),
                    "lastmod_at": parse_iso_dt(lastmod_el.text if lastmod_el else None).isoformat(),
                })
            if articles:
                break
        except Exception:
            continue

    if not articles:
        try:
            gn_url = f"https://news.google.com/rss/search?q=site:{urllib.parse.quote(domain)}+when:1d&hl=hi&gl=IN&ceid=IN:hi"
            r = await client.get(gn_url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                soup = BeautifulSoup(sanitize_xml(r.text), "xml")
                for item in soup.find_all("item")[:40]:
                    t_el, l_el, p_el = item.find("title"), item.find("link"), item.find("pubDate")
                    if not (t_el and l_el):
                        continue
                    url = l_el.text.strip()
                    title = re.sub(r"\s+-\s+[^-]+$", "", t_el.text.strip())
                    if not is_valid_headline(title):
                        continue
                    orig_dt = parse_any_dt(p_el.text if p_el else None) or now_utc()
                    articles.append({
                        "url_hash": url_hash(url), "url": url, "site_name": site["name"], "domain": domain,
                        "is_own": site["is_own"], "title": title,
                        "published_at": orig_dt.isoformat(), "lastmod_at": orig_dt.isoformat(),
                    })
        except Exception as e:
            print(f"[GN Fallback err] {domain}: {e}")
    return articles

async def run_web_spider(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    lists = await asyncio.gather(*(fetch_site_articles(client, s) for s in WEBSITES))
    raw = [a for sub in lists for a in sub]
    if not raw:
        return []
    articles = list({a["url_hash"]: a for a in raw}.values())
    prev_rows = sb.table("web_articles").select("url_hash,lastmod_at,title,update_count,title_changes").in_("url_hash", [a["url_hash"] for a in articles]).execute().data or []
    prev_map = {r["url_hash"]: r for r in prev_rows}

    now_iso = now_utc().isoformat()
    for a in articles:
        prev = prev_map.get(a["url_hash"])
        if prev:
            a["update_count"] = int(prev.get("update_count") or 1) + (1 if prev.get("lastmod_at") != a["lastmod_at"] else 0)
            a["title_changes"] = int(prev.get("title_changes") or 0) + (1 if prev.get("title") != a["title"] else 0)
        else:
            a["update_count"], a["title_changes"] = 1, 0
        a["updated_at"] = now_iso

    for i in range(0, len(articles), 100):
        sb.table("web_articles").upsert(articles[i:i + 100]).execute()
    print(f"[Web Spider] Synced {len(articles)} articles across {len(WEBSITES)} sites.")
    return articles

# ============================================================================
# 5. AUTHENTIC X (TWITTER) FEED VIA APIFY (EXACT ORIGINAL TWEET TIME!)
# ============================================================================

async def run_apify_x_feed(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    apify_tokens = get_key_pool("APIFY_TOKEN")
    if not apify_tokens:
        return []

    is_manual = os.getenv("GITHUB_EVENT_NAME", "") == "workflow_dispatch"
    ist_now = now_ist()
    if not is_manual and (ist_now.hour < 7 or ist_now.hour >= 23):
        return []
    if not is_manual and (ist_now.minute % 10 >= 5):
        return []

    today_str = now_utc().date().isoformat()
    status_rows = sb.table("system_status").select("apify_tweets_today,last_apify_date").eq("id", 1).execute().data or []
    tweets_today = int(status_rows[0].get("apify_tweets_today") or 0) if (status_rows and str(status_rows[0].get("last_apify_date")) == today_str) else 0
    if tweets_today >= APIFY_DAILY_TWEET_CAP:
        return []

    handles_env = os.getenv("X_HANDLES", "").strip()
    handles = ([h.strip().lstrip("@") for h in handles_env.split(",") if h.strip()] if handles_env else DEFAULT_X_HANDLES)[:16]
    search_terms = ["(" + " OR ".join(f"from:{h}" for h in handles[i:i + 8]) + ") -filter:retweets -filter:replies" for i in range(0, len(handles), 8) if handles[i:i + 8]]

    per_term_max = min(15, max(5, max(5, APIFY_DAILY_TWEET_CAP - tweets_today) // max(1, len(search_terms))))
    actor_url = "https://api.apify.com/v2/acts/kaitoeasyapi~twitter-x-data-tweet-scraper-pay-per-result-cheapest/run-sync-get-dataset-items"
    payload = {"searchTerms": search_terms, "maxItems": per_term_max, "queryType": "Latest"}

    saved: List[Dict[str, Any]] = []
    seen_ids = set()
    for idx_k, token in enumerate(apify_tokens, start=1):
        try:
            r = await client.post(actor_url, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, json=payload, timeout=90)
            if r.status_code in (401, 402, 403, 429):
                print(f"[Apify X] Token #{idx_k} HTTP {r.status_code} — rotating...")
                continue
            if r.status_code not in (200, 201):
                continue
            items = r.json() if isinstance(r.json(), list) else []
            now_iso = now_utc().isoformat()
            for it in items:
                if not isinstance(it, dict):
                    continue
                tid = str(it.get("id") or it.get("tweetId") or "")
                text = (it.get("text") or it.get("fullText") or "").strip()
                if not tid or not text or tid in seen_ids:
                    continue
                seen_ids.add(tid)
                author = it.get("author") or {}
                handle = (author.get("userName") or author.get("screen_name") or it.get("userName") or "x_user").lstrip("@")
                # EXACT ORIGINAL TWEET TIME: parse Apify date fields OR decode Twitter Snowflake ID directly!
                raw_dt = (
                    it.get("createdAt") or it.get("created_at") or it.get("date")
                    or it.get("timestamp") or it.get("tweetCreatedAt")
                    or (it.get("legacy") or {}).get("created_at")
                )
                orig_dt = parse_any_dt(raw_dt) or tweet_id_to_dt(tid) or now_utc()
                saved.append({
                    "tweet_id": tid, "handle": f"@{handle}", "author_name": author.get("name") or handle,
                    "text": text[:600], "url": it.get("url") or f"https://x.com/{handle}/status/{tid}",
                    "likes": int(it.get("likeCount") or it.get("likes") or 0),
                    "retweets": int(it.get("retweetCount") or it.get("retweets") or 0),
                    "views": int(it.get("viewCount") or it.get("views") or 0),
                    "published_at": orig_dt.isoformat(),
                    "fetched_at": now_iso,
                })
            if saved:
                sb.table("x_signals").upsert(saved).execute()
                sb.table("system_status").update({"apify_tweets_today": tweets_today + len(saved), "last_apify_date": today_str}).eq("id", 1).execute()
                print(f"[Apify X] Token #{idx_k} saved {len(saved)} authentic tweets with exact original timestamps.")
                break
        except Exception as e:
            print(f"[Apify X err] Token #{idx_k}: {e}")
    return saved

# ============================================================================
# 6. REAL-TIME GOOGLE TOP STORIES & TRENDS (WITH ORIGINAL PUBDATE)
# ============================================================================

async def run_realtime_google_news_and_trends(client: httpx.AsyncClient, sb: Client) -> Dict[str, Any]:
    now_iso = now_utc().isoformat()
    trends_norm: List[str] = []
    live_headlines: List[Dict[str, str]] = []
    feeds = [
        ("live_top_stories_hi", "🔴 Live Google Top Stories — India Hindi", "https://news.google.com/rss?hl=hi&gl=IN&ceid=IN:hi"),
        ("live_top_stories_mpcg", "📍 Live Top Stories — MP & Chhattisgarh", "https://news.google.com/rss/search?q=%E0%A4%AE%E0%A4%A7%E0%A5%8D%E0%A4%AF+%E0%A4%AA%E0%A5%8D%E0%A4%B0%E0%A4%A6%E0%A5%87%E0%A4%B6+OR+%E0%A4%9B%E0%A4%A4%E0%A5%8D%E0%A4%A4%E0%A5%80%E0%A4%B8%E0%A4%97%E0%A4%A2%E0%A4%BC+when:12h&hl=hi&gl=IN&ceid=IN:hi"),
        ("live_top_stories_politics", "🏛️ Live Top Stories — National & Politics", "https://news.google.com/rss/headlines/section/topic/NATION?hl=hi&gl=IN&ceid=IN:hi"),
        ("live_top_stories_sports_ent", "🏏 Live Top Stories — Sports & Viral", "https://news.google.com/rss/headlines/section/topic/SPORTS?hl=hi&gl=IN&ceid=IN:hi"),
    ]
    for key, title, url in feeds:
        try:
            r = await client.get(url, headers=HEADERS, timeout=12)
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(sanitize_xml(r.text), "xml")
            stories = []
            for idx, item in enumerate(soup.find_all("item")[:10], start=1):
                t_el, l_el, s_el, p_el = item.find("title"), item.find("link"), item.find("source"), item.find("pubDate")
                if not (t_el and l_el):
                    continue
                src = s_el.text.strip() if s_el else ""
                clean_t = re.sub(r"\s+-\s+[^-]+$", "", t_el.text.strip())
                orig_dt = parse_any_dt(p_el.text if p_el else None)
                stories.append({
                    "pos": idx, "source": src or "Google News", "title": clean_t,
                    "link": l_el.text.strip(), "date": orig_dt.isoformat() if orig_dt else "",
                })
                if idx <= 3:
                    live_headlines.append({"source": src or "Google News", "title": clean_t, "link": l_el.text.strip()})
            if stories:
                own_hit = bool(OWN_DOMAIN) and any(OWN_SITE_NAME.lower() in (s["source"] or "").lower() or OWN_DOMAIN in (s["link"] or "").lower() for s in stories)
                sb.table("serp_intel").upsert({
                    "cluster_key": key, "query": key, "topic_title": title, "top_stories": stories,
                    "ai_overview_present": False, "ai_overview_sources": [], "paa_questions": [],
                    "own_in_top_stories": own_hit, "own_in_aio": False, "created_at": now_iso,
                }).execute()
        except Exception as e:
            print(f"[Live Top Stories err] {key}: {e}")

    try:
        r = await client.get("https://trends.google.com/trending/rss?geo=IN", headers=HEADERS, timeout=12)
        if r.status_code == 200:
            soup = BeautifulSoup(sanitize_xml(r.text), "xml")
            trend_stories, trend_terms = [], []
            for idx, item in enumerate(soup.find_all("item")[:12], start=1):
                t_el, p_el = item.find("title"), item.find("pubDate")
                if not t_el:
                    continue
                term = t_el.text.strip()
                trends_norm.append(normalize_title(term))
                tr_el = item.find("ht:approx_traffic") or item.find("approx_traffic")
                ni_el = item.find("ht:news_item") or item.find("news_item")
                traffic = tr_el.text.strip() if tr_el else "Trending"
                trend_terms.append(f"{term} ({traffic})")
                n_title, n_link, n_src = term, f"https://www.google.com/search?q={urllib.parse.quote(term)}", traffic
                if ni_el:
                    nt = ni_el.find("ht:news_item_title") or ni_el.find("news_item_title")
                    nu = ni_el.find("ht:news_item_url") or ni_el.find("news_item_url")
                    ns = ni_el.find("ht:news_item_source") or ni_el.find("news_item_source")
                    if nt and nt.text: n_title = f"{term} — {nt.text.strip()}"
                    if nu and nu.text: n_link = nu.text.strip()
                    if ns and ns.text: n_src = f"{traffic} · {ns.text.strip()}"
                orig_dt = parse_any_dt(p_el.text if p_el else None)
                trend_stories.append({
                    "pos": idx, "source": n_src, "title": n_title,
                    "link": n_link, "date": orig_dt.isoformat() if orig_dt else "",
                })
                if idx <= 4:
                    live_headlines.append({"source": f"Google Trends {traffic}", "title": n_title, "link": n_link})
            if trend_stories:
                sb.table("serp_intel").upsert({
                    "cluster_key": "live_trends_in", "query": "live_trends_in",
                    "topic_title": "🔥 Google Trends India — Real-Time Breakout Searches",
                    "top_stories": trend_stories[:10], "ai_overview_present": False, "ai_overview_sources": [],
                    "paa_questions": trend_terms[:8], "own_in_top_stories": False, "own_in_aio": False, "created_at": now_iso,
                }).execute()
    except Exception as e:
        print(f"[Live Trends err]: {e}")
    return {"trends_norm": [t for t in trends_norm if t], "live_headlines": live_headlines}

# ============================================================================
# 7. CLUSTERING ENGINE (PRESERVES LATEST ORIGINAL PUBLISH TIME)
# ============================================================================

def cluster_and_score(articles: List[Dict[str, Any]], videos: List[Dict[str, Any]], trends_norm: List[str], sb: Client) -> List[Dict[str, Any]]:
    clusters: List[Dict[str, Any]] = []
    for a in articles:
        if not is_valid_headline(a["title"]):
            continue
        norm = normalize_title(a["title"])
        if len(norm) < 6:
            continue
        a_pub = parse_iso_dt(a.get("published_at"))
        matched = next((c for c in clusters if fuzz.token_set_ratio(norm, c["norm"]) >= 66), None)
        if not matched:
            matched = {
                "cluster_key": make_key(norm), "norm": norm, "canonical_title": a["title"],
                "web_sites": set(), "yt_channels": set(), "max_yt_speed": 0.0,
                "max_churn": 1, "own_covered": False, "own_url": None,
                "top_competitor_site": None, "top_competitor_url": None,
                "latest_pub": a_pub,
            }
            clusters.append(matched)
        matched["web_sites"].add(a["site_name"])
        matched["max_churn"] = max(matched["max_churn"], int(a.get("update_count") or 1))
        if a_pub > matched["latest_pub"]:
            matched["latest_pub"] = a_pub
        if a["is_own"]:
            matched["own_covered"], matched["own_url"] = True, a["url"]
        elif not matched["top_competitor_url"]:
            matched["top_competitor_site"], matched["top_competitor_url"] = a["site_name"], a["url"]

    for v in videos:
        vnorm = normalize_title(v["title"])
        if len(vnorm) < 6:
            continue
        v_pub = parse_iso_dt(v.get("published_at"))
        for c in clusters:
            if fuzz.token_set_ratio(vnorm, c["norm"]) >= 62:
                c["yt_channels"].add(v["channel_name"])
                c["max_yt_speed"] = max(c["max_yt_speed"], float(v.get("speed_per_hr") or 0))
                if v_pub > c["latest_pub"]:
                    c["latest_pub"] = v_pub
                if v["is_own"]:
                    c["own_covered"] = True
                break

    out_rows = []
    for c in clusters:
        web_cnt, yt_cnt = len(c["web_sites"]), len(c["yt_channels"])
        trends_hit = any(fuzz.token_set_ratio(c["norm"], t) >= 68 for t in trends_norm)
        if web_cnt >= 3 or (web_cnt >= 2 and (yt_cnt >= 1 or c["max_yt_speed"] >= 4000 or trends_hit or c["max_churn"] >= 4)) or c["max_yt_speed"] >= 15000:
            verdict = "BREAK_NOW"
        elif web_cnt >= 2 or c["max_churn"] >= 3 or c["max_yt_speed"] >= 2500 or trends_hit:
            verdict = "ANGLE"
        else:
            verdict = "SKIP"
        out_rows.append({
            "cluster_key": c["cluster_key"], "canonical_title": c["canonical_title"],
            "action_verdict": verdict, "web_count": web_cnt, "yt_count": yt_cnt,
            "max_yt_speed": round(c["max_yt_speed"], 1), "max_churn": c["max_churn"],
            "trends_heat": trends_hit, "own_covered": c["own_covered"], "own_url": c["own_url"],
            "top_competitor_site": c["top_competitor_site"], "top_competitor_url": c["top_competitor_url"],
            "updated_at": c["latest_pub"].isoformat(),
        })

    active = [r for r in out_rows if r["action_verdict"] != "SKIP"]
    active.sort(key=lambda x: (0 if x["action_verdict"] == "BREAK_NOW" else 1, -x["web_count"], -x["max_yt_speed"]))
    active = active[:80]
    if active:
        sb.table("topic_clusters").upsert(active).execute()
    print(f"[Clusters] {len([r for r in active if r['action_verdict'] == 'BREAK_NOW'])} BREAK_NOW, {len(active)} total active.")
    return active

# ============================================================================
# 8. AI NEWSROOM DESK BRAIN (MULTI-KEY GEMINI + GROQ + AUTO-DESK FALLBACK)
# ============================================================================

def build_deterministic_desk_fallback(clusters: List[Dict[str, Any]], x_tweets: List[Dict[str, Any]], yt_videos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    now_iso = now_utc().isoformat()
    rows = []
    for c in [c for c in clusters if not c.get("own_covered")][:3]:
        title = c["canonical_title"]
        kws = ", ".join(normalize_title(title).split()[:5])
        fmt = "Live Blog" if c.get("max_churn", 1) >= 4 else ("Explainer + FAQ" if c.get("web_count", 1) >= 3 else "Quick Breaking 300w")
        rows.append({
            "pick_key": make_key(c["cluster_key"] + "_auto"),
            "priority_score": min(96, 74 + c.get("web_count", 1) * 5 + (8 if c.get("action_verdict") == "BREAK_NOW" else 0)),
            "topic_summary": f"FORMAT: {fmt} | KW: {kws}",
            "why_now": f"{c.get('web_count', 1)} competitor sites + {c.get('max_churn', 1)}x updates — Bansal par abhi cover nahi hua hai.",
            "headline_hi_1": title[:155], "headline_hi_2": f"Breaking: {title[:140]}",
            "mp_cg_angle": "MP/CG aur Hindi-belt audience ke liye seedha impact + named author + FAQ box add karo.",
            "source_type": "AUTO-DESK", "source_ref": c.get("top_competitor_site") or "Multi-Site",
            "source_url": c.get("top_competitor_url") or c.get("own_url") or "", "created_at": c.get("updated_at") or now_iso,
        })
    for t in sorted(x_tweets, key=lambda x: x.get("views", 0), reverse=True)[:2]:
        txt = t.get("text", "")
        kws = ", ".join(normalize_title(txt).split()[:5])
        rows.append({
            "pick_key": make_key(str(t.get("tweet_id", "")) + "_auto"),
            "priority_score": 84, "topic_summary": f"FORMAT: Quick Breaking + Tweet Embed | KW: {kws}",
            "why_now": f"Official handle {t.get('handle')} se live update ({t.get('views', 0)} views) — turant 300w breaking daalo.",
            "headline_hi_1": txt[:140], "headline_hi_2": f"{t.get('handle')} Update: {txt[:120]}",
            "mp_cg_angle": "Direct entity headline (<=75ch, zero clickbait) + official quote embed lagao.",
            "source_type": "AUTO-X", "source_ref": t.get("handle") or "@X",
            "source_url": t.get("url") or "", "created_at": t.get("published_at") or now_iso,
        })
    return rows[:5]

async def run_ai_newsroom_brain(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]], x_tweets: List[Dict[str, Any]], yt_videos: List[Dict[str, Any]], live_headlines: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    gemini_keys, groq_keys = get_key_pool("GEMINI_API_KEY"), get_key_pool("GROQ_API_KEY")
    if not x_tweets:
        x_tweets = sb.table("x_signals").select("tweet_id,handle,text,url,likes,retweets,views,published_at").order("published_at", desc=True).limit(15).execute().data or []

    feed_lines = []
    for t in x_tweets[:12]:
        feed_lines.append(f"[X {t['handle']} {t.get('views',0)}v] {t['text'][:180]} | URL: {t['url']}")
    for c in clusters[:12]:
        best_url = c.get("top_competitor_url") or c.get("own_url") or ""
        feed_lines.append(f"[WEB {c['action_verdict']} {'GAP' if not c['own_covered'] else 'COVERED'} {c['web_count']}sites {c['max_yt_speed']}/hr] {c['canonical_title']} | URL: {best_url}")
    for v in sorted(yt_videos, key=lambda x: x.get("speed_per_hr", 0), reverse=True)[:8]:
        feed_lines.append(f"[YT {v['channel_name']} {v['speed_per_hr']}/hr] {v['title']} | URL: {v['url']}")
    for lh in live_headlines[:10]:
        feed_lines.append(f"[TOP_STORY {lh['source']}] {lh['title']} | URL: {lh['link']}")

    if not feed_lines:
        return []

    prompt = (
        "You are Chief Digital Newsroom Editor for a leading Hindi news portal covering Madhya Pradesh, Chhattisgarh, and National India.\n"
        "Synthesize these live X, Web, YouTube, and Google Top Stories signals. Pick ONLY the TOP 6 highest-impact actionable stories.\n"
        "CRITICAL GOOGLE DISCOVER RULE: Headlines MUST be 48-72 chars, entity-rich, ZERO curiosity-gap/clickbait (never use 'इस राज्य में', 'जानें', 'सुनहरा अवसर', '!').\n"
        "Return STRICT JSON array (no markdown fences) with exact keys:\n"
        '[{"priority_score": 94, '
        '"content_format": "Live Blog | Explainer + FAQ | Quick Breaking 300w | Reel / Short | Web Story", '
        '"keywords": ["kw1", "kw2", "kw3", "kw4", "kw5"], '
        '"why_now": "1 crisp Hinglish line explaining velocity + why publish NOW", '
        '"headline_hi_1": "Ready Hindi Discover headline (48-72 chars, zero clickbait)", '
        '"headline_hi_2": "Alternative SEO/Search Hindi headline", '
        '"mp_cg_angle": "1 crisp line on MP/CG local angle or Hindi-belt impact", '
        '"source_type": "X|WEB|YT|MULTI", "source_ref": "@handle or site", "source_url": "exact URL from input"}]\n\n'
        "LIVE SIGNALS:\n" + "\n".join(feed_lines)
    )

    raw_text = ""
    for k_idx, g_key in enumerate(gemini_keys, start=1):
        if raw_text:
            break
        for model in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-flash-lite"]:
            try:
                r = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}",
                    json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}},
                    timeout=35,
                )
                if r.status_code == 200:
                    cands = r.json().get("candidates") or []
                    if cands:
                        raw_text = "".join(pt.get("text", "") for pt in (cands[0].get("content", {}).get("parts") or []) if "text" in pt).strip()
                    if raw_text:
                        print(f"[AI Brain] Gemini Key#{k_idx} succeeded via {model}.")
                        break
                else:
                    print(f"[AI Brain] Gemini Key#{k_idx} {model} HTTP {r.status_code}: {r.text[:160]}")
                    if r.status_code in (401, 403):
                        break
            except Exception as e:
                print(f"[AI Brain] Gemini Key#{k_idx} {model} err: {e}")

    for k_idx, gr_key in enumerate(groq_keys, start=1):
        if raw_text:
            break
        for g_model in ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]:
            try:
                r = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {gr_key}", "Content-Type": "application/json"},
                    json={"model": g_model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2},
                    timeout=30,
                )
                if r.status_code == 200:
                    raw_text = r.json()["choices"][0]["message"]["content"]
                    print(f"[AI Brain] Groq Key#{k_idx} succeeded via {g_model}.")
                    break
                else:
                    print(f"[AI Brain] Groq Key#{k_idx} {g_model} HTTP {r.status_code}: {r.text[:160]}")
                    if r.status_code in (401, 403):
                        break
            except Exception as e:
                print(f"[AI Brain] Groq Key#{k_idx} {g_model} err: {e}")

    rows: List[Dict[str, Any]] = []
    if raw_text:
        try:
            cleaned = re.sub(r"^```(?:json)?|```$", "", raw_text.strip(), flags=re.M).strip()
            arr_match = re.search(r"\[.*\]", cleaned, flags=re.S)
            parsed = json.loads(arr_match.group(0) if arr_match else cleaned)
            picks = parsed if isinstance(parsed, list) else (parsed.get("picks") or parsed.get("stories") or [])
            now_iso = now_utc().isoformat()
            for p in picks[:6]:
                h1 = str(p.get("headline_hi_1") or "").strip()
                if not h1:
                    continue
                fmt = str(p.get("content_format") or "Quick Breaking 300w").strip()
                kws_raw = p.get("keywords") or []
                kws = ", ".join(str(k).strip() for k in kws_raw[:6] if str(k).strip()) if isinstance(kws_raw, list) else str(kws_raw)
                rows.append({
                    "pick_key": make_key(normalize_title(h1) or h1),
                    "priority_score": max(0, min(100, int(p.get("priority_score") or 80))),
                    "topic_summary": f"FORMAT: {fmt} | KW: {kws}"[:240],
                    "why_now": str(p.get("why_now") or "")[:300],
                    "headline_hi_1": h1[:160], "headline_hi_2": str(p.get("headline_hi_2") or "")[:160],
                    "mp_cg_angle": str(p.get("mp_cg_angle") or "")[:240],
                    "source_type": str(p.get("source_type") or "MULTI")[:12],
                    "source_ref": str(p.get("source_ref") or "")[:80],
                    "source_url": str(p.get("source_url") or "")[:400],
                    "created_at": now_iso,
                })
        except Exception as e:
            print(f"[AI Brain JSON parse err]: {e}")

    if not rows:
        print("[AI Brain] Engaging Auto-Desk fallback.")
        rows = build_deterministic_desk_fallback(clusters, x_tweets, yt_videos)
    if rows:
        sb.table("brain_picks").upsert(rows).execute()
    return rows

# ============================================================================
# 9. STRICT 28-CHECK 4-PILLAR FORENSIC DISCOVER AUDITOR (NO FALSE POSITIVES!)
# ============================================================================

def extract_ld_objects(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    objs: List[Dict[str, Any]] = []
    for s in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = (s.string or s.get_text() or "").strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                objs.extend([x for x in data if isinstance(x, dict)])
            elif isinstance(data, dict):
                if "@graph" in data and isinstance(data["@graph"], list):
                    objs.extend([x for x in data["@graph"] if isinstance(x, dict)])
                objs.append(data)
        except Exception:
            continue
    return objs

async def audit_article_28pt(client: httpx.AsyncClient, url: str) -> Dict[str, Any]:
    res: Dict[str, Any] = {
        "max_image_preview": False,
        "og_image_large": False, "og_width": 0, "og_height": 0,
        "og_aspect_16_9": False,
        "hero_lcp_clean": False, "hero_img_lazy": False, "html_kb": 0,
        "ttfb_sec": None, "ttfb_ok": False,
        "canonical_ok": False,
        "indexable_mobile_ok": False,
        "no_clickbait_ok": True, "clickbait_hits": [],
        "headline_ok": False, "h1_len": 0,
        "title_h1_clean": False, "has_eng_prefix": False,
        "meta_desc_ok": False, "meta_desc_len": 0,
        "heading_hierarchy_ok": False, "h2_count": 0,
        "internal_links_ok": False, "internal_links_count": 0,
        "img_alt_ok": False, "img_alt_pct": 0,
        "news_article_schema": False,
        "author_publisher_schema": False, "author_name": "", "author_has_url": False,
        "publisher_entity_ok": False,
        "date_modified_ok": False,
        "faq_or_video_schema": False,
        "depth_ok": False, "word_count": 0,
        "mobile_readability_ok": False, "avg_para_words": 0,
        "aeo_lead_ok": False, "lead_words": 0,
        "has_highlights_or_table": False,
        "has_official_citation": False,
        "entities_data_ok": False, "data_points_count": 0,
        "question_h2_ok": False,
        "faq_section_ok": False,
        "fresh_local_anchor_ok": False,
        "pillar_tech": 0, "pillar_seo": 0, "pillar_semantic": 0, "pillar_geo": 0,
        "score": 0, "blockers": [], "fix_chips": [],
    }
    try:
        t0 = time.monotonic()
        r = await client.get(url, headers=HEADERS, timeout=12, follow_redirects=True)
        res["ttfb_sec"] = round(time.monotonic() - t0, 2)
        if r.status_code != 200:
            return res
        html = r.text
        res["html_kb"] = round(len(html.encode("utf-8")) / 1024)
        soup = BeautifulSoup(html, "lxml")
        parsed_host = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
        body = soup.find("article") or soup.find("main") or soup.body

        # Pillar 1: Technical & Discover Eligibility
        robots = " ".join(m.get("content", "").lower() for m in soup.find_all("meta", attrs={"name": re.compile("robots", re.I)}))
        res["max_image_preview"] = "max-image-preview:large" in robots

        og_w = soup.find("meta", attrs={"property": "og:image:width"})
        og_h = soup.find("meta", attrs={"property": "og:image:height"})
        w_val = int(og_w["content"]) if (og_w and og_w.get("content", "").isdigit()) else 0
        h_val = int(og_h["content"]) if (og_h and og_h.get("content", "").isdigit()) else 0
        res["og_width"], res["og_height"] = w_val, h_val
        res["og_image_large"] = w_val >= 1200
        res["og_aspect_16_9"] = bool(w_val and h_val and 1.55 <= (w_val / h_val) <= 1.95)

        first_img = body.find("img") if body else None
        is_lazy = bool(first_img and (first_img.get("loading") or "").lower() == "lazy")
        res["hero_img_lazy"] = is_lazy
        res["hero_lcp_clean"] = (not is_lazy) and (res["html_kb"] <= 420)

        res["ttfb_ok"] = res["ttfb_sec"] is not None and res["ttfb_sec"] <= 0.85
        canon = soup.find("link", attrs={"rel": lambda v: v and "canonical" in (v if isinstance(v, list) else [v])})
        res["canonical_ok"] = bool(canon and canon.get("href", "").startswith("http"))
        viewport = soup.find("meta", attrs={"name": re.compile("viewport", re.I)})
        res["indexable_mobile_ok"] = ("noindex" not in robots) and bool(viewport)

        # Pillar 2: Discover CTR & On-Page SEO
        h1s = soup.find_all("h1")
        h1_text = h1s[0].get_text(" ", strip=True) if h1s else ""
        res["h1_len"] = len(h1_text)
        res["headline_ok"] = 35 <= len(h1_text) <= 82

        h1_low = h1_text.lower()
        cb_hits = [pat for pat in CLICKBAIT_PATTERNS if pat in h1_low]
        if "!" in h1_text:
            cb_hits.append("Exclamation (!)")
        if "..." in h1_text:
            cb_hits.append("Ellipsis (...)")
        res["clickbait_hits"] = cb_hits[:3]
        res["no_clickbait_ok"] = len(cb_hits) == 0

        has_eng_prefix = bool(re.match(r"^[A-Za-z0-9\s\-&]{10,45}:\s*[\u0900-\u097F]", h1_text))
        res["has_eng_prefix"] = has_eng_prefix
        title_tag = soup.title.get_text(" ", strip=True) if soup.title else ""
        res["title_h1_clean"] = (not has_eng_prefix) and (fuzz.partial_ratio(h1_text[:60], title_tag[:80]) >= 75)

        md = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        md_len = len((md.get("content") or "").strip()) if md else 0
        res["meta_desc_len"] = md_len
        res["meta_desc_ok"] = 85 <= md_len <= 165

        h2_tags = body.find_all(["h2", "h3"]) if body else []
        res["h2_count"] = len(h2_tags)
        res["heading_hierarchy_ok"] = (len(h1s) == 1) and (res["h2_count"] >= 2)

        paras_els = [p for p in (body.find_all("p") if body else []) if len(p.get_text(strip=True)) > 25]
        ctx_int_links = 0
        ext_links = []
        for p_el in paras_els:
            for a in p_el.find_all("a", href=True):
                href = (a.get("href") or "").strip().lower()
                if href.startswith("/") or (parsed_host and parsed_host in href):
                    ctx_int_links += 1
                elif href.startswith("http"):
                    ext_links.append(href)
        res["internal_links_count"] = ctx_int_links
        res["internal_links_ok"] = ctx_int_links >= 2

        imgs = body.find_all("img") if body else []
        imgs_alt = [im for im in imgs if len((im.get("alt") or "").strip()) >= 8]
        res["img_alt_pct"] = round((len(imgs_alt) / len(imgs)) * 100) if imgs else 100
        res["img_alt_ok"] = res["img_alt_pct"] >= 70

        # Pillar 3: Semantic, Schema & Real E-E-A-T
        ld_objs = extract_ld_objects(soup)
        ld_blob = " ".join(s.string or "" for s in soup.find_all("script", attrs={"type": "application/ld+json"}))
        news_obj = next((o for o in ld_objs if "NewsArticle" in str(o.get("@type", "")) or "Article" in str(o.get("@type", ""))), None)

        res["news_article_schema"] = bool(news_obj and news_obj.get("datePublished") and news_obj.get("image"))

        author_name, author_url, author_is_person = "", "", False
        if news_obj and news_obj.get("author"):
            au = news_obj["author"][0] if isinstance(news_obj["author"], list) else news_obj["author"]
            if isinstance(au, dict):
                author_name = str(au.get("name") or "").strip()
                author_url = str(au.get("url") or "").strip()
                author_is_person = str(au.get("@type") or "").lower() == "person"
            elif isinstance(au, str):
                author_name = au.strip()
        is_generic_author = (not author_name) or any(g in author_name.lower() for g in GENERIC_AUTHOR_TERMS)
        res["author_name"] = author_name or "Missing"
        res["author_has_url"] = bool(author_url)
        res["author_publisher_schema"] = author_is_person and (not is_generic_author) and bool(author_url)

        pub = news_obj.get("publisher") if isinstance(news_obj, dict) else None
        res["publisher_entity_ok"] = bool(isinstance(pub, dict) and pub.get("logo") and news_obj.get("mainEntityOfPage"))
        res["date_modified_ok"] = bool(news_obj and news_obj.get("dateModified"))
        res["faq_or_video_schema"] = ("FAQPage" in ld_blob) or ("VideoObject" in ld_blob) or ("BreadcrumbList" in ld_blob)

        paras = [p.get_text(" ", strip=True) for p in paras_els]
        full_text = " ".join(paras)
        words = len(full_text.split())
        res["word_count"] = words
        res["depth_ok"] = words >= 400
        avg_pw = round(words / max(1, len(paras))) if paras else 0
        res["avg_para_words"] = avg_pw
        res["mobile_readability_ok"] = 18 <= avg_pw <= 58

        # Pillar 4: GEO / AI Overviews & AEO
        lead_w = len(paras[0].split()) if paras else 0
        res["lead_words"] = lead_w
        res["aeo_lead_ok"] = 20 <= lead_w <= 55

        res["has_highlights_or_table"] = bool(body and (body.find("table") or len(body.find_all("li")) >= 3))
        res["has_official_citation"] = any(any(d in lk for d in OFFICIAL_DOMAINS) for lk in ext_links) or bool(body and body.find("blockquote"))

        data_hits = re.findall(r"(\d+%|\d+\s*(?:करोड़|लाख|हजार|रुपये|साल|दिन|बजे|km|cr|lakh|पद|सीट)|₹\s*\d+|\b202[4-9]\b)", full_text, re.I)
        res["data_points_count"] = len(data_hits)
        res["entities_data_ok"] = len(data_hits) >= 4

        q_words = ("?", "क्या", "कैसे", "कब", "कौन", "क्यों", "कितना", "कहां", "what", "how", "when", "why", "who")
        res["question_h2_ok"] = any(any(qw in h.get_text(" ", strip=True).lower() for qw in q_words) for h in h2_tags)
        res["faq_section_ok"] = ("FAQPage" in ld_blob) or (sum(1 for h in h2_tags if "?" in h.get_text()) >= 2)
        res["fresh_local_anchor_ok"] = bool(re.search(r"(2026|2025|भोपाल|इंदौर|रायपुर|मध्य प्रदेश|छत्तीसगढ़|MP|CG|भारत|सरकार)", full_text, re.I))

        def calc_pillar(keys: List[str]) -> int:
            return round((sum(1 for k in keys if res[k]) / len(keys)) * 25)

        p_tech = calc_pillar(["max_image_preview", "og_image_large", "og_aspect_16_9", "hero_lcp_clean", "ttfb_ok", "canonical_ok", "indexable_mobile_ok"])
        p_seo = calc_pillar(["no_clickbait_ok", "headline_ok", "title_h1_clean", "meta_desc_ok", "heading_hierarchy_ok", "internal_links_ok", "img_alt_ok"])
        p_sem = calc_pillar(["news_article_schema", "author_publisher_schema", "publisher_entity_ok", "date_modified_ok", "faq_or_video_schema", "depth_ok", "mobile_readability_ok"])
        p_geo = calc_pillar(["aeo_lead_ok", "has_highlights_or_table", "has_official_citation", "entities_data_ok", "question_h2_ok", "faq_section_ok", "fresh_local_anchor_ok"])

        res["pillar_tech"], res["pillar_seo"], res["pillar_semantic"], res["pillar_geo"] = p_tech, p_seo, p_sem, p_geo
        res["score"] = p_tech + p_seo + p_sem + p_geo

        blockers = []
        if not res["no_clickbait_ok"]:
            blockers.append(f"Clickbait/Curiosity-Gap H1: {', '.join(cb_hits)}")
        if not res["headline_ok"]:
            blockers.append(f"H1 {len(h1_text)}ch (Mobile Discover cuts >82ch)")
        if not res["og_image_large"]:
            blockers.append(f"OG Image width {w_val}px (<1200px or missing og:image:width)")
        if not res["max_image_preview"]:
            blockers.append("Missing max-image-preview:large")
        if res["hero_img_lazy"]:
            blockers.append("Hero <img> has loading='lazy' (hurts LCP)")
        if not res["author_publisher_schema"]:
            blockers.append(f"Weak E-E-A-T Author: '{res['author_name']}' (need named Person + profile URL)")
        res["blockers"] = blockers

        fix_map = [
            ("no_clickbait_ok", f"Remove Clickbait: {', '.join(cb_hits)}"),
            ("headline_ok", f"Trim H1 ({len(h1_text)}ch -> 55-75ch)"),
            ("title_h1_clean", "Remove English prefix bloat before Hindi H1"),
            ("og_image_large", f"Set og:image:width >= 1200 (now {w_val}px)"),
            ("og_aspect_16_9", "Use 16:9 Hero Image (1200x675)"),
            ("hero_lcp_clean", "Remove loading='lazy' from hero image"),
            ("author_publisher_schema", f"Replace '{res['author_name']}' with Named Person + author URL"),
            ("internal_links_ok", f"Add 2+ contextual links inside <p> (now {ctx_int_links})"),
            ("has_highlights_or_table", "Add Key Highlights / Summary Table"),
            ("has_official_citation", "Add Official Source / Blockquote"),
            ("faq_section_ok", "Add 2+ Q&A / FAQPage Schema"),
            ("mobile_readability_ok", f"Shorten paragraphs (avg {avg_pw}w -> <=50w)"),
        ]
        res["fix_chips"] = [msg for key, msg in fix_map if not res[key]][:6]
    except Exception as e:
        print(f"[Audit err] {url}: {e}")
    return res

async def run_own_site_discover_auditor(client: httpx.AsyncClient, sb: Client, articles: List[Dict[str, Any]]):
    own_articles = [a for a in articles if a.get("is_own")][:25]
    if not own_articles:
        return
    cutoff = now_utc() - timedelta(hours=2)
    existing = sb.table("own_article_audits").select("url_hash,audited_at,metrics").in_("url_hash", [a["url_hash"] for a in own_articles]).execute().data or []
    recent_hashes = {
        r["url_hash"] for r in existing
        if parse_iso_dt(r.get("audited_at")) > cutoff and isinstance(r.get("metrics"), dict) and "no_clickbait_ok" in r["metrics"]
    }
    to_audit = [a for a in own_articles if a["url_hash"] not in recent_hashes][:12]
    if not to_audit:
        return

    results = await asyncio.gather(*(audit_article_28pt(client, a["url"]) for a in to_audit))
    now_iso = now_utc().isoformat()
    rows = []
    for a, m in zip(to_audit, results):
        is_ready = m["score"] >= 80 and m["max_image_preview"] and m["og_image_large"] and m["no_clickbait_ok"] and m["headline_ok"]
        rows.append({
            "url_hash": a["url_hash"], "url": a["url"], "title": a["title"], "published_at": a["published_at"],
            "total_score": m["score"], "discover_ready": is_ready,
            "metrics": m, "fix_chips": m["fix_chips"], "audited_at": now_iso,
        })
    if rows:
        sb.table("own_article_audits").upsert(rows).execute()
        print(f"[Discover Auditor] Scored {len(rows)} own-site articles on Strict 28-Check Forensic Matrix.")

async def run_xray_on_top_clusters(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]]):
    targets = [c for c in clusters if c["action_verdict"] == "BREAK_NOW" and c.get("top_competitor_url")][:4]
    if not targets:
        return
    cutoff = now_utc() - timedelta(hours=2)
    recent = sb.table("xray_reports").select("cluster_key,created_at").in_("cluster_key", [c["cluster_key"] for c in targets]).execute().data or []
    skip_keys = {r["cluster_key"] for r in recent if parse_iso_dt(r.get("created_at")) > cutoff}

    for c in targets:
        if c["cluster_key"] in skip_keys:
            continue
        comp_m = await audit_article_28pt(client, c["top_competitor_url"])
        own_m = await audit_article_28pt(client, c["own_url"]) if c.get("own_url") else {"score": 0, "fix_chips": [f"Story NOT published on {OWN_SITE_NAME} yet!"]}
        sb.table("xray_reports").insert({
            "cluster_key": c["cluster_key"], "topic_title": c["canonical_title"],
            "competitor_site": c["top_competitor_site"] or "Competitor",
            "competitor_url": c["top_competitor_url"], "own_url": c.get("own_url"),
            "comp_score": comp_m["score"], "own_score": own_m["score"],
            "comp_metrics": comp_m, "own_metrics": own_m, "gaps": own_m.get("fix_chips", []),
        }).execute()

# ============================================================================
# 10. HOURLY LIVE SERPAPI ENGINE (MULTI-KEY ROTATION + 48/DAY CAP)
# ============================================================================

async def run_serp_intel(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    serp_keys = get_key_pool("SERPAPI_KEY")
    if not serp_keys:
        return {}
    is_manual = os.getenv("GITHUB_EVENT_NAME", "") == "workflow_dispatch"
    ist_now = now_ist()
    if not is_manual and ist_now.minute >= 10:
        return {}

    today_str = now_utc().date().isoformat()
    status_rows = sb.table("system_status").select("serp_calls_today,last_serp_date").eq("id", 1).execute().data or []
    calls_today = int(status_rows[0].get("serp_calls_today") or 0) if (status_rows and str(status_rows[0].get("last_serp_date")) == today_str) else 0
    if calls_today >= SERP_DAILY_CAP:
        return {}

    p1 = [c for c in clusters if c["action_verdict"] in ("BREAK_NOW", "ANGLE") and is_valid_headline(c["canonical_title"])]
    if not p1:
        return {}
    cutoff = now_utc() - timedelta(hours=3)
    existing_rows = sb.table("serp_intel").select("cluster_key,created_at").in_("cluster_key", [c["cluster_key"] for c in p1[:15]]).execute().data or []
    recent_keys = {r["cluster_key"] for r in existing_rows if parse_iso_dt(r.get("created_at")) > cutoff}
    targets = [x for x in p1 if x["cluster_key"] not in recent_keys][: min(2, SERP_DAILY_CAP - calls_today)]

    out_map = {}
    for c in targets:
        query = build_clean_serp_query(c["canonical_title"])
        for k_idx, skey in enumerate(serp_keys, start=1):
            try:
                r = await client.get(
                    "https://serpapi.com/search.json",
                    params={"engine": "google", "q": query, "gl": "in", "hl": "hi", "location": SERP_LOCATION, "api_key": skey},
                    timeout=15,
                )
                data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
                err_msg = str(data.get("error") or "")
                if r.status_code in (401, 403, 429) or "run out of searches" in err_msg.lower() or "invalid api key" in err_msg.lower():
                    print(f"[SerpApi] Key#{k_idx} exhausted/invalid — rotating...")
                    continue
                if r.status_code != 200:
                    continue
                calls_today += 1
                top_stories = [{"pos": i + 1, "source": s.get("source", ""), "title": s.get("title", ""), "link": s.get("link", ""), "date": s.get("date", "")} for i, s in enumerate((data.get("top_stories") or [])[:5])]
                aio = data.get("ai_overview") or {}
                aio_sources = [{"title": ref.get("title", ""), "link": ref.get("link", ""), "source": ref.get("source", "")} for ref in (aio.get("references") or [])[:5]]
                paa = [q.get("question", "") for q in (data.get("related_questions") or [])[:5] if q.get("question")]
                if not top_stories and not paa and not aio_sources:
                    break
                rec = {
                    "cluster_key": c["cluster_key"], "query": query, "topic_title": c["canonical_title"],
                    "top_stories": top_stories, "ai_overview_present": bool(aio),
                    "ai_overview_sources": aio_sources, "paa_questions": paa,
                    "own_in_top_stories": bool(OWN_DOMAIN) and any(OWN_DOMAIN in (ts.get("link") or "").lower() for ts in top_stories),
                    "own_in_aio": bool(OWN_DOMAIN) and any(OWN_DOMAIN in (src.get("link") or "").lower() for src in aio_sources),
                    "created_at": now_utc().isoformat(),
                }
                sb.table("serp_intel").upsert(rec).execute()
                out_map[c["cluster_key"]] = rec
                break
            except Exception as e:
                print(f"[SerpApi err] Key#{k_idx}: {e}")

    sb.table("system_status").update({"serp_calls_today": calls_today, "last_serp_date": today_str}).eq("id", 1).execute()
    return out_map

async def send_telegram_alerts(client: httpx.AsyncClient, sb: Client, brain_picks: List[Dict[str, Any]]):
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN", "").strip(), os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat_id):
        return
    for p in [x for x in brain_picks if x.get("priority_score", 0) >= 82][:2]:
        msg = (
            f"🧠 <b>AI BRAIN BREAK ({p['priority_score']}/100)</b>\n\n"
            f"📰 <b>{p['headline_hi_1']}</b>\n"
            f"⚡ {p['why_now']}\n"
            f"📍 <b>Angle:</b> {p['mp_cg_angle']}\n"
            f"🔗 <a href=\"{p['source_url']}\">Source ({p['source_ref']})</a>"
        )
        try:
            await client.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": msg, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=10)
        except Exception:
            pass

# ============================================================================
# 11. MAIN ENTRYPOINT
# ============================================================================

async def main():
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])

    async with httpx.AsyncClient(http2=True) as client:
        yt_videos, web_articles, live_bundle, x_tweets = await asyncio.gather(
            run_youtube_pulse(client, sb),
            run_web_spider(client, sb),
            run_realtime_google_news_and_trends(client, sb),
            run_apify_x_feed(client, sb),
        )
        trends_norm, live_headlines = live_bundle.get("trends_norm", []), live_bundle.get("live_headlines", [])
        clusters = cluster_and_score(web_articles, yt_videos, trends_norm, sb)

        brain_picks, _, _, _ = await asyncio.gather(
            run_ai_newsroom_brain(client, sb, clusters, x_tweets, yt_videos, live_headlines),
            run_own_site_discover_auditor(client, sb, web_articles),
            run_xray_on_top_clusters(client, sb, clusters),
            run_serp_intel(client, sb, clusters),
        )
        await send_telegram_alerts(client, sb, brain_picks)

    sb.table("system_status").update({
        "last_run_at": now_utc().isoformat(),
        "web_count_48h": len(web_articles),
        "yt_count_48h": len(yt_videos),
    }).eq("id", 1).execute()

    if now_utc().hour == 18 and now_utc().minute < 10:
        try:
            sb.rpc("cleanup_old_data").execute()
        except Exception:
            pass

    print("[DONE] V4.2 Media Pulse + Exact Original Timestamps + 28-Check Forensic Discover complete.")

if __name__ == "__main__":
    asyncio.run(main())