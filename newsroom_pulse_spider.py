"""
India Media Pulse V3.5 — 100% Free Real-Time Newsroom Engine (₹0/Month, Zero Brand Exposure)
Modules:
1. 14-Site News Sitemap + Google News RSS + lastmod Churn Tracker
2. 14-Channel YouTube Pulse (Zero API Key — Native Atom XML Live Views + Speed)
3. Authentic X (Twitter) Feed via Apify Free Tier (kaitoeasyapi queryType=Latest, 2 compact batches, always runs on manual trigger)
4. Real-Time Google Top Stories (4 Beats) + Google Trends India Breakout (Unlimited, Every 5 Min, ₹0) — fed directly into AI Brain
5. AI Story-Picker Brain (Gemini 2.5-flash -> 2.0-flash -> 2.5-flash-lite + Groq llama-3.3-70b-versatile fallback)
6. 20-Parameter 4-Pillar Discover & Ranking Auditor (Technical + SEO + Semantic/Schema + GEO/AEO = 100 pts) + Deduped Competitor X-Ray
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

SERP_DAILY_CAP = 8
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

# ============================================================================
# 2. HELPERS
# ============================================================================

def now_utc() -> datetime:
    return datetime.now(timezone.utc)

def now_ist() -> datetime:
    return now_utc() + timedelta(hours=5, minutes=30)

def url_hash(url: str) -> str:
    clean = url.split("?")[0].rstrip("/")
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:24]

def sanitize_xml(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F]", "", text)

def parse_iso_dt(dt_str: Optional[str]) -> datetime:
    if not dt_str:
        return now_utc()
    try:
        dt_str = dt_str.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(dt_str)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return now_utc()

def normalize_title(title: str) -> str:
    t = re.sub(r"[^\w\s\u0900-\u097F]", " ", title.lower())
    tokens = [w for w in t.split() if len(w) > 2 and w not in STOPWORDS]
    return " ".join(tokens[:14])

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
            vid_el = entry.find("yt:videoId")
            title_el = entry.find("title")
            pub_el = entry.find("published")
            link_el = entry.find("link")
            if not (vid_el and title_el and pub_el):
                continue
            pub_dt = parse_iso_dt(pub_el.text)
            if pub_dt < cutoff:
                continue
            vid = vid_el.text.strip()
            title = title_el.text.strip()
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
# 4. 14-SITE WEB SPIDER (SITEMAP + GOOGLE NEWS RSS + LASTMOD CHURN)
# ============================================================================

async def fetch_site_articles(client: httpx.AsyncClient, site: Dict[str, Any]) -> List[Dict[str, Any]]:
    domain = site["domain"]
    base = site["base"]
    articles: List[Dict[str, Any]] = []
    cutoff = now_utc() - timedelta(hours=36)

    for path in ["/news-sitemap.xml", "/sitemap-news.xml", "/sitemap/news.xml", "/google-news-sitemap.xml", "/sitemap.xml"]:
        try:
            r = await client.get(f"{base}{path}", headers=HEADERS, timeout=10, follow_redirects=True)
            if r.status_code != 200 or "<url" not in r.text[:2500]:
                continue
            soup = BeautifulSoup(sanitize_xml(r.text), "xml")
            for u in soup.find_all("url")[:60]:
                loc = u.find("loc")
                if not loc:
                    continue
                url = loc.text.strip()
                ntitle = u.find("news:title") or u.find("title")
                title = ntitle.text.strip() if ntitle else url.rstrip("/").split("/")[-1].replace("-", " ")[:120]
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
                    t_el, l_el = item.find("title"), item.find("link")
                    if not (t_el and l_el):
                        continue
                    url = l_el.text.strip()
                    title = re.sub(r"\s+-\s+[^-]+$", "", t_el.text.strip())
                    articles.append({
                        "url_hash": url_hash(url), "url": url, "site_name": site["name"], "domain": domain,
                        "is_own": site["is_own"], "title": title,
                        "published_at": now_utc().isoformat(), "lastmod_at": now_utc().isoformat(),
                    })
        except Exception as e:
            print(f"[GN Fallback err] {domain}: {e}")
    return articles

async def run_web_spider(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    lists = await asyncio.gather(*(fetch_site_articles(client, s) for s in WEBSITES))
    raw = [a for sub in lists for a in sub]
    if not raw:
        return []
    dedup = {a["url_hash"]: a for a in raw}
    articles = list(dedup.values())

    prev_rows = sb.table("web_articles").select("url_hash,lastmod_at,title,update_count,title_changes").in_("url_hash", [a["url_hash"] for a in articles]).execute().data or []
    prev_map = {r["url_hash"]: r for r in prev_rows}

    now_iso = now_utc().isoformat()
    for a in articles:
        prev = prev_map.get(a["url_hash"])
        if prev:
            churn = int(prev.get("update_count") or 1)
            tchg = int(prev.get("title_changes") or 0)
            if prev.get("lastmod_at") != a["lastmod_at"]:
                churn += 1
            if prev.get("title") != a["title"]:
                tchg += 1
            a["update_count"] = churn
            a["title_changes"] = tchg
        else:
            a["update_count"] = 1
            a["title_changes"] = 0
        a["updated_at"] = now_iso

    for i in range(0, len(articles), 100):
        sb.table("web_articles").upsert(articles[i:i + 100]).execute()
    print(f"[Web Spider] Synced {len(articles)} articles across {len(WEBSITES)} sites.")
    return articles

# ============================================================================
# 5. AUTHENTIC X (TWITTER) FEED VIA APIFY FREE TIER
# ============================================================================

async def run_apify_x_feed(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    apify_token = os.getenv("APIFY_TOKEN", "").strip()
    if not apify_token:
        print("[Apify X] APIFY_TOKEN secret is empty — skipping.")
        return []

    is_manual = os.getenv("GITHUB_EVENT_NAME", "") == "workflow_dispatch"
    ist_now = now_ist()

    if not is_manual and (ist_now.hour < 7 or ist_now.hour >= 23):
        print("[Apify X] Night sleep window (11 PM–7 AM IST) — saving free credits.")
        return []

    if not is_manual and (ist_now.minute % 10 >= 5):
        print(f"[Apify X] Skipping odd 5-min tick (IST :{ist_now.minute:02d}) to preserve $5 free credit.")
        return []

    today_str = now_utc().date().isoformat()
    status_rows = sb.table("system_status").select("apify_tweets_today,last_apify_date").eq("id", 1).execute().data or []
    tweets_today = 0
    if status_rows and str(status_rows[0].get("last_apify_date")) == today_str:
        tweets_today = int(status_rows[0].get("apify_tweets_today") or 0)

    if tweets_today >= APIFY_DAILY_TWEET_CAP:
        print(f"[Apify X] Daily cap reached ({tweets_today}/{APIFY_DAILY_TWEET_CAP}).")
        return []

    handles_env = os.getenv("X_HANDLES", "").strip()
    handles = [h.strip().lstrip("@") for h in handles_env.split(",") if h.strip()] if handles_env else DEFAULT_X_HANDLES
    handles = handles[:16]

    search_terms = []
    for i in range(0, len(handles), 8):
        chunk = handles[i:i + 8]
        if chunk:
            q = "(" + " OR ".join(f"from:{h}" for h in chunk) + ") -filter:retweets -filter:replies"
            search_terms.append(q)

    remaining = max(5, APIFY_DAILY_TWEET_CAP - tweets_today)
    per_term_max = min(15, max(5, remaining // max(1, len(search_terms))))

    actor_url = "https://api.apify.com/v2/acts/kaitoeasyapi~twitter-x-data-tweet-scraper-pay-per-result-cheapest/run-sync-get-dataset-items"
    payload = {
        "searchTerms": search_terms,
        "maxItems": per_term_max,
        "queryType": "Latest",
    }

    saved: List[Dict[str, Any]] = []
    seen_ids = set()
    try:
        print(f"[Apify X] Calling kaitoeasyapi with {len(search_terms)} queries (maxItems={per_term_max}/query)...")
        r = await client.post(
            actor_url,
            headers={"Authorization": f"Bearer {apify_token}", "Content-Type": "application/json"},
            json=payload,
            timeout=90,
        )
        if r.status_code not in (200, 201):
            print(f"[Apify X] HTTP {r.status_code}: {r.text[:350]}")
            return []
        raw_items = r.json()
        items = raw_items if isinstance(raw_items, list) else []
        print(f"[Apify X] Raw items returned by Apify: {len(items)}")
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
            saved.append({
                "tweet_id": tid,
                "handle": f"@{handle}",
                "author_name": author.get("name") or handle,
                "text": text[:600],
                "url": it.get("url") or f"https://x.com/{handle}/status/{tid}",
                "likes": int(it.get("likeCount") or it.get("likes") or 0),
                "retweets": int(it.get("retweetCount") or it.get("retweets") or 0),
                "views": int(it.get("viewCount") or it.get("views") or 0),
                "published_at": now_iso,
                "fetched_at": now_iso,
            })
        if saved:
            sb.table("x_signals").upsert(saved).execute()
            sb.table("system_status").update({
                "apify_tweets_today": tweets_today + len(saved),
                "last_apify_date": today_str,
            }).eq("id", 1).execute()
            print(f"[Apify X] Saved {len(saved)} authentic tweets (Today: {tweets_today + len(saved)}/{APIFY_DAILY_TWEET_CAP}).")
        else:
            print("[Apify X] 0 valid tweets parsed from Apify response.")
    except Exception as e:
        print(f"[Apify X err]: {e}")
    return saved

# ============================================================================
# 6. REAL-TIME GOOGLE TOP STORIES (4 BEATS) + GOOGLE TRENDS BREAKOUT (₹0, EVERY 5 MIN)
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
                t_el, l_el, s_el = item.find("title"), item.find("link"), item.find("source")
                if not (t_el and l_el):
                    continue
                raw_t = t_el.text.strip()
                src = s_el.text.strip() if s_el else ""
                clean_t = re.sub(r"\s+-\s+[^-]+$", "", raw_t)
                stories.append({"pos": idx, "source": src or "Google News", "title": clean_t, "link": l_el.text.strip(), "date": "Live"})
                if idx <= 3:
                    live_headlines.append({"source": src or "Google News", "title": clean_t, "link": l_el.text.strip()})
            if stories:
                own_hit = bool(OWN_DOMAIN) and any(
                    OWN_SITE_NAME.lower() in (s["source"] or "").lower() or OWN_DOMAIN in (s["link"] or "").lower()
                    for s in stories
                )
                sb.table("serp_intel").upsert({
                    "cluster_key": key,
                    "query": key,
                    "topic_title": title,
                    "top_stories": stories,
                    "ai_overview_present": False,
                    "ai_overview_sources": [],
                    "paa_questions": [],
                    "own_in_top_stories": own_hit,
                    "own_in_aio": False,
                    "created_at": now_iso,
                }).execute()
        except Exception as e:
            print(f"[Live Top Stories err] {key}: {e}")

    try:
        r = await client.get("https://trends.google.com/trending/rss?geo=IN", headers=HEADERS, timeout=12)
        if r.status_code == 200:
            soup = BeautifulSoup(sanitize_xml(r.text), "xml")
            trend_stories = []
            trend_terms = []
            for idx, item in enumerate(soup.find_all("item")[:10], start=1):
                t_el = item.find("title")
                tr_el = item.find("ht:approx_traffic") or item.find("approx_traffic")
                ni_el = item.find("ht:news_item") or item.find("news_item")
                if not t_el:
                    continue
                term = t_el.text.strip()
                trends_norm.append(normalize_title(term))
                traffic = tr_el.text.strip() if tr_el else "Trending"
                trend_terms.append(f"{term} ({traffic})")
                n_title = term
                n_link = f"https://www.google.com/search?q={urllib.parse.quote(term)}"
                n_src = traffic
                if ni_el:
                    nt = ni_el.find("ht:news_item_title") or ni_el.find("news_item_title")
                    nu = ni_el.find("ht:news_item_url") or ni_el.find("news_item_url")
                    ns = ni_el.find("ht:news_item_source") or ni_el.find("news_item_source")
                    if nt and nt.text:
                        n_title = f"{term} — {nt.text.strip()}"
                    if nu and nu.text:
                        n_link = nu.text.strip()
                    if ns and ns.text:
                        n_src = f"{traffic} · {ns.text.strip()}"
                trend_stories.append({"pos": idx, "source": n_src, "title": n_title, "link": n_link, "date": "Live"})
                if idx <= 4:
                    live_headlines.append({"source": f"Google Trends {traffic}", "title": n_title, "link": n_link})
            if trend_stories:
                sb.table("serp_intel").upsert({
                    "cluster_key": "live_trends_in",
                    "query": "live_trends_in",
                    "topic_title": "🔥 Google Trends India — Real-Time Breakout Searches",
                    "top_stories": trend_stories,
                    "ai_overview_present": False,
                    "ai_overview_sources": [],
                    "paa_questions": trend_terms[:8],
                    "own_in_top_stories": False,
                    "own_in_aio": False,
                    "created_at": now_iso,
                }).execute()
                print(f"[Live Trends] Updated {len(trend_stories)} real-time India breakout trends.")
    except Exception as e:
        print(f"[Live Trends err]: {e}")

    return {"trends_norm": [t for t in trends_norm if t], "live_headlines": live_headlines}

# ============================================================================
# 7. CLUSTERING ENGINE (BREAK_NOW vs ANGLE vs SKIP)
# ============================================================================

def cluster_and_score(
    articles: List[Dict[str, Any]],
    videos: List[Dict[str, Any]],
    trends_norm: List[str],
    sb: Client,
) -> List[Dict[str, Any]]:
    clusters: List[Dict[str, Any]] = []
    for a in articles:
        norm = normalize_title(a["title"])
        if len(norm) < 6:
            continue
        matched = None
        for c in clusters:
            if fuzz.token_set_ratio(norm, c["norm"]) >= 68:
                matched = c
                break
        if not matched:
            matched = {
                "cluster_key": make_key(norm), "norm": norm, "canonical_title": a["title"],
                "web_sites": set(), "yt_channels": set(), "max_yt_speed": 0.0,
                "max_churn": 1, "own_covered": False, "own_url": None,
                "top_competitor_site": None, "top_competitor_url": None,
            }
            clusters.append(matched)
        matched["web_sites"].add(a["site_name"])
        matched["max_churn"] = max(matched["max_churn"], int(a.get("update_count") or 1))
        if a["is_own"]:
            matched["own_covered"] = True
            matched["own_url"] = a["url"]
        elif not matched["top_competitor_url"]:
            matched["top_competitor_site"] = a["site_name"]
            matched["top_competitor_url"] = a["url"]

    for v in videos:
        vnorm = normalize_title(v["title"])
        if len(vnorm) < 6:
            continue
        for c in clusters:
            if fuzz.token_set_ratio(vnorm, c["norm"]) >= 64:
                c["yt_channels"].add(v["channel_name"])
                c["max_yt_speed"] = max(c["max_yt_speed"], float(v.get("speed_per_hr") or 0))
                if v["is_own"]:
                    c["own_covered"] = True
                break

    now_iso = now_utc().isoformat()
    out_rows = []
    for c in clusters:
        web_cnt = len(c["web_sites"])
        yt_cnt = len(c["yt_channels"])
        trends_hit = any(fuzz.token_set_ratio(c["norm"], t) >= 70 for t in trends_norm)
        if (web_cnt >= 3 and (yt_cnt >= 1 or c["max_yt_speed"] >= 3000 or trends_hit)) or (web_cnt >= 2 and c["max_yt_speed"] >= 8000):
            verdict = "BREAK_NOW"
        elif web_cnt >= 2 or c["max_churn"] >= 3 or c["max_yt_speed"] >= 3000 or trends_hit:
            verdict = "ANGLE"
        else:
            verdict = "SKIP"
        out_rows.append({
            "cluster_key": c["cluster_key"], "canonical_title": c["canonical_title"],
            "action_verdict": verdict, "web_count": web_cnt, "yt_count": yt_cnt,
            "max_yt_speed": round(c["max_yt_speed"], 1), "max_churn": c["max_churn"],
            "trends_heat": trends_hit, "own_covered": c["own_covered"], "own_url": c["own_url"],
            "top_competitor_site": c["top_competitor_site"], "top_competitor_url": c["top_competitor_url"],
            "updated_at": now_iso,
        })

    active = [r for r in out_rows if r["action_verdict"] != "SKIP"]
    active.sort(key=lambda x: (0 if x["action_verdict"] == "BREAK_NOW" else 1, -x["web_count"], -x["max_yt_speed"]))
    active = active[:80]
    if active:
        sb.table("topic_clusters").upsert(active).execute()
    print(f"[Clusters] {len([r for r in active if r['action_verdict'] == 'BREAK_NOW'])} BREAK_NOW, {len(active)} total active.")
    return active

# ============================================================================
# 8. AI NEWSROOM STORY-PICKER BRAIN (GEMINI MULTI-MODEL + GROQ FALLBACK)
# ============================================================================

async def run_ai_newsroom_brain(
    client: httpx.AsyncClient,
    sb: Client,
    clusters: List[Dict[str, Any]],
    x_tweets: List[Dict[str, Any]],
    yt_videos: List[Dict[str, Any]],
    live_headlines: List[Dict[str, str]],
) -> List[Dict[str, Any]]:
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not gemini_key and not groq_key:
        print("[AI Brain] Neither GEMINI_API_KEY nor GROQ_API_KEY is set — skipping.")
        return []

    if not x_tweets:
        x_tweets = sb.table("x_signals").select("handle,text,url,likes,retweets").order("fetched_at", desc=True).limit(15).execute().data or []

    feed_lines = []
    for t in x_tweets[:12]:
        feed_lines.append(f"[X {t['handle']}] {t['text'][:180]} | URL: {t['url']}")
    for c in clusters[:12]:
        status = "GAP_NOT_COVERED" if not c["own_covered"] else "COVERED"
        best_url = c.get("top_competitor_url") or c.get("own_url") or ""
        feed_lines.append(f"[WEB {c['action_verdict']} {status} {c['web_count']}sites {c['max_yt_speed']}/hr] {c['canonical_title']} | URL: {best_url}")
    for v in sorted(yt_videos, key=lambda x: x.get("speed_per_hr", 0), reverse=True)[:8]:
        feed_lines.append(f"[YT {v['channel_name']} {v['speed_per_hr']}/hr] {v['title']} | URL: {v['url']}")
    for lh in live_headlines[:10]:
        feed_lines.append(f"[TOP_STORY {lh['source']}] {lh['title']} | URL: {lh['link']}")

    if not feed_lines:
        print("[AI Brain] No live signals to analyze.")
        return []

    prompt = (
        "You are Chief Digital Newsroom Editor for a leading Hindi news website covering Madhya Pradesh, Chhattisgarh, and National India.\n"
        "Analyze these live incoming X (Twitter), Web, YouTube, and Google Top Stories/Trends signals. Merge Hindi+English duplicates, IGNORE PR/fluff/birthday wishes, "
        "and pick ONLY the TOP 5 highest-impact Breaking or Google Discover viral stories.\n"
        "Return STRICT JSON array (no markdown fences) with exact keys:\n"
        '[{"priority_score": 92, "topic_summary": "short topic", "why_now": "1 crisp Hinglish line why desk must publish NOW", '
        '"headline_hi_1": "Ready Hindi Discover headline (45-70 chars, entity-rich, high CTR, zero clickbait)", '
        '"headline_hi_2": "Alternative Hindi headline", '
        '"mp_cg_angle": "1 crisp line on local MP/CG or Hindi-belt angle", '
        '"source_type": "X|WEB|YT|MULTI", "source_ref": "@handle or site", "source_url": "best URL from input"}]\n\n'
        "LIVE SIGNALS:\n" + "\n".join(feed_lines)
    )

    raw_text = ""
    if gemini_key:
        for model in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-flash-lite"]:
            try:
                r = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}",
                    json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}},
                    timeout=35,
                )
                if r.status_code == 200:
                    cands = r.json().get("candidates") or []
                    if cands:
                        parts = cands[0].get("content", {}).get("parts") or []
                        raw_text = "".join(pt.get("text", "") for pt in parts if "text" in pt).strip()
                    if raw_text:
                        print(f"[AI Brain] Gemini succeeded via {model} ({len(raw_text)} chars).")
                        break
                    else:
                        print(f"[AI Brain] {model} empty candidates: {r.text[:250]}")
                else:
                    print(f"[AI Brain] {model} HTTP {r.status_code}: {r.text[:250]}")
            except Exception as e:
                print(f"[AI Brain] {model} exception: {e}")

    if not raw_text and groq_key:
        for g_model in ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]:
            try:
                r = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                    json={"model": g_model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2},
                    timeout=30,
                )
                if r.status_code == 200:
                    raw_text = r.json()["choices"][0]["message"]["content"]
                    print(f"[AI Brain] Groq succeeded via {g_model} ({len(raw_text)} chars).")
                    break
                else:
                    print(f"[AI Brain] Groq {g_model} HTTP {r.status_code}: {r.text[:250]}")
            except Exception as e:
                print(f"[AI Brain] Groq {g_model} exception: {e}")

    if not raw_text:
        print("[AI Brain] All AI providers failed or returned empty response.")
        return []

    try:
        cleaned = re.sub(r"^```(?:json)?|```$", "", raw_text.strip(), flags=re.M).strip()
        parsed = json.loads(cleaned)
        picks = parsed if isinstance(parsed, list) else (parsed.get("picks") or parsed.get("stories") or [])
        if not isinstance(picks, list):
            print(f"[AI Brain] Unexpected JSON structure: {str(parsed)[:200]}")
            return []
        now_iso = now_utc().isoformat()
        rows = []
        for p in picks[:5]:
            summary = str(p.get("topic_summary") or "").strip()
            if not summary:
                continue
            rows.append({
                "pick_key": make_key(normalize_title(summary) or summary),
                "priority_score": max(0, min(100, int(p.get("priority_score") or 75))),
                "topic_summary": summary[:220],
                "why_now": str(p.get("why_now") or "")[:300],
                "headline_hi_1": str(p.get("headline_hi_1") or "")[:160],
                "headline_hi_2": str(p.get("headline_hi_2") or "")[:160],
                "mp_cg_angle": str(p.get("mp_cg_angle") or "")[:240],
                "source_type": str(p.get("source_type") or "MULTI")[:12],
                "source_ref": str(p.get("source_ref") or "")[:80],
                "source_url": str(p.get("source_url") or "")[:400],
                "created_at": now_iso,
            })
        if rows:
            sb.table("brain_picks").upsert(rows).execute()
            print(f"[AI Brain] Saved {len(rows)} top desk story picks to Supabase.")
        return rows
    except Exception as e:
        print(f"[AI Brain JSON parse err]: {e} | Raw: {raw_text[:250]}")
        return []

# ============================================================================
# 9. 20-PARAMETER 4-PILLAR DISCOVER & RANKING AUDITOR (TECH + SEO + SEMANTIC + GEO)
# ============================================================================

async def audit_article_20pt(client: httpx.AsyncClient, url: str) -> Dict[str, Any]:
    res = {
        "max_image_preview": False, "og_image_large": False, "ttfb_sec": None, "ttfb_ok": False,
        "canonical_ok": False, "indexable_mobile_ok": False,
        "headline_ok": False, "h1_len": 0, "meta_desc_ok": False, "meta_desc_len": 0,
        "heading_hierarchy_ok": False, "h2_count": 0, "internal_links_ok": False,
        "internal_links_count": 0, "img_alt_ok": False,
        "news_article_schema": False, "author_publisher_schema": False, "date_modified_ok": False,
        "faq_or_video_schema": False, "depth_ok": False, "word_count": 0,
        "aeo_lead_ok": False, "has_highlights_or_table": False, "has_official_citation": False,
        "entities_data_ok": False, "question_h2_ok": False,
        "pillar_tech": 0, "pillar_seo": 0, "pillar_semantic": 0, "pillar_geo": 0,
        "score": 0, "fix_chips": [],
    }
    try:
        t0 = time.monotonic()
        r = await client.get(url, headers=HEADERS, timeout=12, follow_redirects=True)
        res["ttfb_sec"] = round(time.monotonic() - t0, 2)
        if r.status_code != 200:
            return res
        soup = BeautifulSoup(r.text, "lxml")
        parsed_host = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")

        # --- PILLAR 1: TECHNICAL & DISCOVER ---
        robots = " ".join(m.get("content", "").lower() for m in soup.find_all("meta", attrs={"name": re.compile("robots", re.I)}))
        res["max_image_preview"] = "max-image-preview:large" in robots

        og_w = soup.find("meta", attrs={"property": "og:image:width"})
        og_img = soup.find("meta", attrs={"property": "og:image"})
        tw_card = soup.find("meta", attrs={"name": re.compile("^twitter:card$", re.I)})
        if og_w and og_w.get("content", "").isdigit():
            res["og_image_large"] = int(og_w["content"]) >= 1200
        elif og_img and og_img.get("content") and tw_card and "summary_large_image" in (tw_card.get("content") or "").lower():
            res["og_image_large"] = True

        res["ttfb_ok"] = res["ttfb_sec"] is not None and res["ttfb_sec"] <= 0.9

        canon = soup.find("link", attrs={"rel": lambda v: v and "canonical" in (v if isinstance(v, list) else [v])})
        res["canonical_ok"] = bool(canon and canon.get("href", "").startswith("http"))

        viewport = soup.find("meta", attrs={"name": re.compile("viewport", re.I)})
        res["indexable_mobile_ok"] = ("noindex" not in robots) and bool(viewport)

        # --- PILLAR 2: SEO & ON-PAGE ---
        h1s = soup.find_all("h1")
        h1_len = len(h1s[0].get_text(" ", strip=True)) if h1s else 0
        res["h1_len"] = h1_len
        res["headline_ok"] = 30 <= h1_len <= 95

        md = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        md_len = len((md.get("content") or "").strip()) if md else 0
        res["meta_desc_len"] = md_len
        res["meta_desc_ok"] = 70 <= md_len <= 180

        body = soup.find("article") or soup.find("main") or soup.body
        h2_tags = body.find_all(["h2", "h3"]) if body else []
        res["h2_count"] = len(h2_tags)
        res["heading_hierarchy_ok"] = (len(h1s) == 1) and (res["h2_count"] >= 2)

        int_links = 0
        ext_links = []
        if body:
            for a in body.find_all("a", href=True):
                href = (a.get("href") or "").strip().lower()
                if href.startswith("/") or (parsed_host and parsed_host in href):
                    int_links += 1
                elif href.startswith("http"):
                    ext_links.append(href)
        res["internal_links_count"] = int_links
        res["internal_links_ok"] = int_links >= 3

        imgs = body.find_all("img") if body else []
        imgs_with_alt = [im for im in imgs if len((im.get("alt") or "").strip()) >= 5]
        res["img_alt_ok"] = (len(imgs) == 0) or (len(imgs_with_alt) >= max(1, len(imgs) // 2))

        # --- PILLAR 3: SEMANTIC, SCHEMA & E-E-A-T ---
        ld_blob = " ".join(s.string or "" for s in soup.find_all("script", attrs={"type": "application/ld+json"}))
        res["news_article_schema"] = ("NewsArticle" in ld_blob) and ("datePublished" in ld_blob)
        res["author_publisher_schema"] = ('"author"' in ld_blob) and ('"publisher"' in ld_blob)
        res["date_modified_ok"] = "dateModified" in ld_blob
        res["faq_or_video_schema"] = ("FAQPage" in ld_blob) or ("VideoObject" in ld_blob) or ("BreadcrumbList" in ld_blob)

        paras = [p.get_text(" ", strip=True) for p in body.find_all("p") if len(p.get_text(strip=True)) > 25] if body else []
        full_text = " ".join(paras)
        words = len(full_text.split())
        res["word_count"] = words
        res["depth_ok"] = words >= 350

        # --- PILLAR 4: GEO / AI OVERVIEWS & AEO ---
        if paras:
            lead_words = len(paras[0].split())
            res["aeo_lead_ok"] = 20 <= lead_words <= 65

        res["has_highlights_or_table"] = bool(body and (body.find("table") or len(body.find_all("li")) >= 3))
        res["has_official_citation"] = any(any(d in lk for d in OFFICIAL_DOMAINS) for lk in ext_links) or bool(body and body.find("blockquote"))

        data_hits = re.findall(r"(\d+%|\d+\s*(?:करोड़|लाख|हजार|रुपये|साल|दिन|बजे|km|cr|lakh)|₹\s*\d+|\b202[4-9]\b)", full_text, re.I)
        res["entities_data_ok"] = len(data_hits) >= 3

        q_words = ("?", "क्या", "कैसे", "कब", "कौन", "क्यों", "कितना", "कहां", "what", "how", "when", "why", "who")
        res["question_h2_ok"] = any(any(qw in h.get_text(" ", strip=True).lower() for qw in q_words) for h in h2_tags)

        # --- SCORE AGGREGATION (5 pts x 20 checks = 100 pts) ---
        p_tech = sum(5 for k in ["max_image_preview", "og_image_large", "ttfb_ok", "canonical_ok", "indexable_mobile_ok"] if res[k])
        p_seo = sum(5 for k in ["headline_ok", "meta_desc_ok", "heading_hierarchy_ok", "internal_links_ok", "img_alt_ok"] if res[k])
        p_sem = sum(5 for k in ["news_article_schema", "author_publisher_schema", "date_modified_ok", "faq_or_video_schema", "depth_ok"] if res[k])
        p_geo = sum(5 for k in ["aeo_lead_ok", "has_highlights_or_table", "has_official_citation", "entities_data_ok", "question_h2_ok"] if res[k])

        res["pillar_tech"] = p_tech
        res["pillar_seo"] = p_seo
        res["pillar_semantic"] = p_sem
        res["pillar_geo"] = p_geo
        res["score"] = p_tech + p_seo + p_sem + p_geo

        fix_map = [
            ("max_image_preview", "Add max-image-preview:large"),
            ("og_image_large", "OG Image < 1200px or missing summary_large_image"),
            ("news_article_schema", "Missing NewsArticle JSON-LD"),
            ("canonical_ok", "Missing Canonical URL"),
            ("headline_ok", f"H1 length ({h1_len}ch) off-target"),
            ("meta_desc_ok", f"Meta Desc ({md_len}ch) missing/short"),
            ("ttfb_ok", f"Slow TTFB ({res['ttfb_sec']}s)"),
            ("depth_ok", f"Thin article ({words}w < 350w)"),
            ("aeo_lead_ok", "Fix 40w Direct AEO Lead"),
            ("question_h2_ok", "Add Question H2 for PAA/AIO"),
            ("has_highlights_or_table", "Add Highlights / Table"),
            ("has_official_citation", "Add Official Source / Quote"),
            ("internal_links_ok", f"Low Internal Links ({int_links} < 3)"),
            ("author_publisher_schema", "Missing Author/Publisher LD"),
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
        if parse_iso_dt(r.get("audited_at")) > cutoff and isinstance(r.get("metrics"), dict) and "pillar_geo" in r["metrics"]
    }

    to_audit = [a for a in own_articles if a["url_hash"] not in recent_hashes][:12]
    if not to_audit:
        return

    results = await asyncio.gather(*(audit_article_20pt(client, a["url"]) for a in to_audit))
    now_iso = now_utc().isoformat()
    rows = []
    for a, m in zip(to_audit, results):
        rows.append({
            "url_hash": a["url_hash"],
            "url": a["url"],
            "title": a["title"],
            "published_at": a["published_at"],
            "total_score": m["score"],
            "discover_ready": m["score"] >= 75 and m["max_image_preview"] and m["og_image_large"],
            "metrics": m,
            "fix_chips": m["fix_chips"],
            "audited_at": now_iso,
        })
    if rows:
        sb.table("own_article_audits").upsert(rows).execute()
        print(f"[Discover Auditor] Scored {len(rows)} own-site articles on 20-Param 4-Pillar Matrix.")

async def run_xray_on_top_clusters(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]]):
    targets = [c for c in clusters if c["action_verdict"] == "BREAK_NOW" and c.get("top_competitor_url")][:4]
    if not targets:
        return
    # Prevent duplicate xray_reports bloat for same cluster_key within 2 hours
    cutoff = now_utc() - timedelta(hours=2)
    recent = sb.table("xray_reports").select("cluster_key,created_at").in_("cluster_key", [c["cluster_key"] for c in targets]).execute().data or []
    skip_keys = {r["cluster_key"] for r in recent if parse_iso_dt(r.get("created_at")) > cutoff}

    for c in targets:
        if c["cluster_key"] in skip_keys:
            continue
        comp_m = await audit_article_20pt(client, c["top_competitor_url"])
        own_m = await audit_article_20pt(client, c["own_url"]) if c.get("own_url") else {"score": 0, "fix_chips": [f"Story NOT published on {OWN_SITE_NAME} yet!"]}
        sb.table("xray_reports").insert({
            "cluster_key": c["cluster_key"], "topic_title": c["canonical_title"],
            "competitor_site": c["top_competitor_site"] or "Competitor",
            "competitor_url": c["top_competitor_url"], "own_url": c.get("own_url"),
            "comp_score": comp_m["score"], "own_score": own_m["score"],
            "comp_metrics": comp_m, "own_metrics": own_m,
            "gaps": own_m.get("fix_chips", []),
        }).execute()

# ============================================================================
# 10. TRIGGER-BASED SERPAPI P1 PAA/AIO (8/DAY) + TELEGRAM ALERTS
# ============================================================================

async def run_serp_intel(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    serp_key = os.getenv("SERPAPI_KEY", "").strip()
    if not serp_key:
        return {}
    today_str = now_utc().date().isoformat()
    status_rows = sb.table("system_status").select("serp_calls_today,last_serp_date").eq("id", 1).execute().data or []
    calls_today = int(status_rows[0].get("serp_calls_today") or 0) if (status_rows and str(status_rows[0].get("last_serp_date")) == today_str) else 0
    if calls_today >= SERP_DAILY_CAP:
        return {}

    p1 = [c for c in clusters if c["action_verdict"] == "BREAK_NOW"]
    if not p1:
        return {}
    existing = {r["cluster_key"] for r in (sb.table("serp_intel").select("cluster_key").in_("cluster_key", [c["cluster_key"] for c in p1]).execute().data or [])}
    out_map = {}
    for c in [x for x in p1 if x["cluster_key"] not in existing][: min(2, SERP_DAILY_CAP - calls_today)]:
        query = build_clean_serp_query(c["canonical_title"])
        try:
            r = await client.get("https://serpapi.com/search.json", params={"engine": "google", "q": query, "gl": "in", "hl": "hi", "location": SERP_LOCATION, "api_key": serp_key}, timeout=15)
            if r.status_code != 200:
                continue
            data = r.json()
            calls_today += 1
            top_stories = [{"pos": i + 1, "source": s.get("source", ""), "title": s.get("title", ""), "link": s.get("link", ""), "date": s.get("date", "")} for i, s in enumerate((data.get("top_stories") or [])[:5])]
            aio = data.get("ai_overview") or {}
            aio_sources = [{"title": ref.get("title", ""), "link": ref.get("link", ""), "source": ref.get("source", "")} for ref in (aio.get("references") or [])[:5]]
            paa = [q.get("question", "") for q in (data.get("related_questions") or [])[:5] if q.get("question")]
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
        except Exception as e:
            print(f"[SerpApi err]: {e}")
    sb.table("system_status").update({"serp_calls_today": calls_today, "last_serp_date": today_str}).eq("id", 1).execute()
    return out_map

async def send_telegram_alerts(client: httpx.AsyncClient, sb: Client, brain_picks: List[Dict[str, Any]]):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat_id):
        return
    for p in [x for x in brain_picks if x.get("priority_score", 0) >= 82][:2]:
        msg = (
            f"🧠 <b>AI BRAIN BREAK ({p['priority_score']}/100)</b>\n\n"
            f"📰 <b>{p['headline_hi_1']}</b>\n"
            f"⚡ {p['why_now']}\n"
            f"📍 <b>MP/CG Angle:</b> {p['mp_cg_angle']}\n"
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
        trends_norm = live_bundle.get("trends_norm", [])
        live_headlines = live_bundle.get("live_headlines", [])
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

    print("[DONE] V3.5 Media Pulse cycle complete.")

if __name__ == "__main__":
    asyncio.run(main())