"""
India Media Pulse V6.0 — 100% Real-Time Newsroom Execution OS
Architecture Principles:
1. ZERO HARDCODED TEXT-MATCHING RULES: Structural/DOM/velocity math in Python; ALL editorial judgment
   (categorisation, clickbait/curiosity-gap, 3-angle headlines, tri-lingual keywords, competitor semantic diff,
   YouTube scripts/descriptions, and Hero Thumbnail Vision audit) runs on Gemini + Groq multi-key AI.
2. CORE PRIORITY: UP Election (#1) -> MP -> CG -> National Hindi.
3. 100% REAL-TIME EVERY CYCLE (no artificial minute/hour throttle):
   - 14 Websites + 14 YouTube Channels + 16 Official X Handles (UP/MP/CG/National) with EXACT original timestamps
   - 6-Engine SerpApi Arsenal: google_trends_trending_now (48h active/dead), google_light (Top Stories),
     google + google_ai_overview (page_token), google_ai_mode, google_finance (NIFTY/SENSEX/USD-INR), google_autocomplete
4. PURE-MATH LIFECYCLE ENGINE: RISING | MULTI_DAY_WAVE (2-3d active) | REFRESH_OWN | COOLING
5. COMPLETE AI PACKAGES:
   - Uncovered Gaps: 3 distinct angle headlines + Hindi/English/Hinglish keywords + Format + 40w AEO Lead + Highlights + PAA H2s
   - Published Own Stories: Semantic Content Diff vs #1 Competitor + Upgraded H1 + Missing H2s/FAQs + Vision Thumbnail Audit
   - Spiking YouTube Videos: Ready YT Title + Thumbnail Hook + SEO Description + Tri-Lingual Tags + Fresh Angle Idea
"""

import asyncio
import base64
import hashlib
import json
import os
import re
import statistics
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional, Tuple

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

# UP Election (#1) + MP + CG + National Official X Handles
DEFAULT_X_HANDLES = [
    "CMOfficeUP", "UPGovt", "myogiadityanath", "yadavakhilesh", "UPPolice",
    "CMMadhyaPradesh", "DrMohanYadav51", "ChhattisgarhCMO", "DPRChhattisgarh",
    "ANI", "PTI_News", "PIB_India", "ECISVEEP", "IMDWeather", "RailMinIndia", "BCCI",
]

CATEGORIES = [
    "UP Election", "MP", "CG", "National", "Jobs & Schemes",
    "Sports", "Business & Markets", "Crime & Local", "Entertainment", "Tech & Auto",
]

SERP_LOCATION = os.getenv("SERP_LOCATION", "Lucknow, Uttar Pradesh, India").strip()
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

# ============================================================================
# 2. HELPERS, MULTI-KEY ROTATION & EXACT ORIGINAL TIMESTAMP PARSERS
# ============================================================================

def get_key_pool(env_name: str) -> List[str]:
    raw = os.getenv(env_name, "").strip()
    if not raw:
        return []
    return [k.strip() for k in re.split(r"[,\n;]+", raw) if k.strip()]

def now_utc() -> datetime:
    return datetime.now(timezone.utc)

def url_hash(url: str) -> str:
    return hashlib.sha256(url.split("?")[0].rstrip("/").encode("utf-8")).hexdigest()[:24]

def sanitize_xml(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F]", "", text)

def parse_any_dt(val: Any) -> Optional[datetime]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        ts = float(val) / (1000.0 if float(val) > 1e12 else 1.0)
        return datetime.fromtimestamp(ts, tz=timezone.utc) if 1e9 < ts < 4e9 else None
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
    try:
        n = int(str(tid).strip())
        if n > 1000000000000000:
            return datetime.fromtimestamp(((n >> 22) + 1288834974657) / 1000.0, tz=timezone.utc)
    except Exception:
        pass
    return None

def normalize_title(title: str) -> str:
    t = re.sub(r"[^\w\s\u0900-\u097F]", " ", (title or "").lower())
    return " ".join([w for w in t.split() if len(w) > 2 and w not in STOPWORDS][:14])

def is_valid_headline(title: str) -> bool:
    t = (title or "").strip()
    if len(t) < 16 or len(t.split()) < 3:
        return False
    low = t.lower()
    return not (low.startswith(("www.", "http://", "https://")) or re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,6}", low))

def build_clean_query(title: str) -> str:
    cleaned = re.sub(r"[|:–—\-]+.*$", "", title or "").strip()
    words = cleaned.split()
    return " ".join(words[:7]) if len(words) > 7 else cleaned

def make_key(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]

def safe_upsert(sb: Client, table: str, rows: List[Dict[str, Any]], strip_v6_cols: Tuple[str, ...] = ("category", "lifecycle_state", "desk_status", "ai_package", "ai_kit", "ai_rescue")):
    """Upserts rows cleanly; gracefully strips V6 columns if user hasn't run v6_upgrade.sql yet."""
    if not rows:
        return
    try:
        for i in range(0, len(rows), 80):
            sb.table(table).upsert(rows[i:i + 80]).execute()
    except Exception as e:
        if "column" in str(e).lower() or "schema cache" in str(e).lower():
            fallback_rows = [{k: v for k, v in r.items() if k not in strip_v6_cols} for r in rows]
            for i in range(0, len(fallback_rows), 80):
                sb.table(table).upsert(fallback_rows[i:i + 80]).execute()
        else:
            print(f"[DB Upsert err] {table}: {e}")

# ============================================================================
# 3. UNIFIED MULTI-KEY LLM ENGINE (GEMINI + GROQ + GEMINI VISION)
# ============================================================================

async def call_llm_json(client: httpx.AsyncClient, prompt: str, temperature: float = 0.25) -> Optional[Any]:
    """Calls Gemini multi-key pool first, falls back to Groq multi-key pool, parses strict JSON."""
    raw_text = ""
    for k_idx, g_key in enumerate(get_key_pool("GEMINI_API_KEY"), start=1):
        if raw_text:
            break
        for model in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-flash-lite"]:
            try:
                r = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}",
                    json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": temperature}},
                    timeout=45,
                )
                if r.status_code == 200:
                    cands = r.json().get("candidates") or []
                    if cands:
                        raw_text = "".join(pt.get("text", "") for pt in (cands[0].get("content", {}).get("parts") or []) if "text" in pt).strip()
                    if raw_text:
                        break
                elif r.status_code in (401, 403):
                    break
            except Exception as e:
                print(f"[LLM Gemini#{k_idx} {model} err]: {e}")

    for k_idx, gr_key in enumerate(get_key_pool("GROQ_API_KEY"), start=1):
        if raw_text:
            break
        for g_model in ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]:
            try:
                r = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {gr_key}", "Content-Type": "application/json"},
                    json={"model": g_model, "messages": [{"role": "user", "content": prompt}], "temperature": temperature, "response_format": {"type": "json_object"}},
                    timeout=40,
                )
                if r.status_code == 200:
                    raw_text = r.json()["choices"][0]["message"]["content"]
                    break
                elif r.status_code in (401, 403):
                    break
            except Exception as e:
                print(f"[LLM Groq#{k_idx} {g_model} err]: {e}")

    if not raw_text:
        return None
    try:
        cleaned = re.sub(r"^```(?:json)?|```$", "", raw_text.strip(), flags=re.M).strip()
        return json.loads(cleaned)
    except Exception:
        m = re.search(r"(\{.*\}|\[.*\])", raw_text, flags=re.S)
        if m:
            try:
                return json.loads(m.group(1))
            except Exception:
                return None
    return None

async def call_gemini_vision_thumbnail(client: httpx.AsyncClient, img_url: str, headline: str) -> Dict[str, Any]:
    """Audits Hero Thumbnail visual quality for Google Discover CTR via Gemini Vision."""
    keys = get_key_pool("GEMINI_API_KEY")
    if not (keys and img_url and img_url.startswith("http")):
        return {}
    try:
        ir = await client.get(img_url, headers=HEADERS, timeout=10, follow_redirects=True)
        if ir.status_code != 200 or len(ir.content) < 4000 or len(ir.content) > 4_000_000:
            return {}
        mime = (ir.headers.get("content-type") or "image/jpeg").split(";")[0].strip()
        if not mime.startswith("image/"):
            return {}
        b64 = base64.b64encode(ir.content).decode("ascii")
        prompt = (
            f'Evaluate this hero thumbnail for Google Discover CTR on the Hindi news story: "{headline}". '
            'Return strict JSON: {"ctr_score": 0-100, "has_text_clutter": true/false, "has_watermark": true/false, '
            '"is_generic_stock": true/false, "verdict": "1 crisp Hinglish line on what is wrong or how to improve this image for Discover"}'
        )
        for g_key in keys:
            r = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={g_key}",
                json={
                    "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": b64}}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
                },
                timeout=25,
            )
            if r.status_code == 200:
                cands = r.json().get("candidates") or []
                if cands:
                    txt = "".join(pt.get("text", "") for pt in (cands[0].get("content", {}).get("parts") or []) if "text" in pt).strip()
                    return json.loads(re.sub(r"^```(?:json)?|```$", "", txt, flags=re.M).strip())
            elif r.status_code in (401, 403, 429):
                continue
    except Exception as e:
        print(f"[Vision Audit err]: {e}")
    return {}

# ============================================================================
# 4. 6-ENGINE REAL-TIME SERPAPI ARSENAL (MULTI-KEY ROTATION)
# ============================================================================

async def serpapi_get(client: httpx.AsyncClient, params: Dict[str, Any], serp_keys: List[str]) -> Tuple[Optional[Dict[str, Any]], int]:
    """Calls SerpApi with automatic multi-key rotation on 401/403/429 or quota exhaustion."""
    for k_idx, skey in enumerate(serp_keys, start=1):
        try:
            q_params = dict(params)
            q_params["api_key"] = skey
            r = await client.get("https://serpapi.com/search.json", params=q_params, timeout=18)
            data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            err = str(data.get("error") or "").lower()
            if r.status_code in (401, 403, 429) or "run out of searches" in err or "invalid api key" in err:
                print(f"[SerpApi] Key#{k_idx} exhausted/invalid — rotating...")
                continue
            if r.status_code == 200 and not err:
                cached = bool((data.get("search_metadata") or {}).get("cached"))
                return data, (0 if cached else 1)
        except Exception as e:
            print(f"[SerpApi err] Key#{k_idx}: {e}")
    return None, 0

async def run_serpapi_realtime_arsenal(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Runs ALL 6 high-ROI SerpApi engines in real-time (1-hour identical cache is FREE on SerpApi):
    1. google_trends_trending_now (48h, geo=IN, active vs dead status)
    2. google_light (Fast Top Stories for UP Election, MP, CG, National)
    3. google_finance (Live NIFTY 50, SENSEX, USD/INR market ticker)
    4. google + google_ai_overview (page_token) on top breaking/explainer clusters (PAA + AIO)
    5. google_ai_mode on #1 developing story
    6. google_autocomplete on #1 developing story (real Hindi/Hinglish search queries)
    """
    serp_keys = get_key_pool("SERPAPI_KEY")
    now_iso = now_utc().isoformat()
    out: Dict[str, Any] = {
        "active_trends": [],      # list of {"query", "norm", "active", "volume", "hours_active"}
        "live_headlines": [],
        "paa_by_cluster": {},
        "autocomplete_terms": [],
    }
    calls_used = 0

    # --- ENGINE 1: Google Trends Trending Now (48h Active vs Dead!) ---
    if serp_keys:
        tr_data, c = await serpapi_get(client, {"engine": "google_trends_trending_now", "geo": "IN", "hours": 48}, serp_keys)
        calls_used += c
        if tr_data and tr_data.get("trending_searches"):
            trend_stories, trend_terms = [], []
            for idx, item in enumerate(tr_data["trending_searches"][:20], start=1):
                q_str = str(item.get("query") or "").strip()
                if not q_str:
                    continue
                is_active = bool(item.get("active", True))
                vol = item.get("search_volume") or item.get("increase_percentage") or ""
                vol_lbl = f"{vol}+" if vol else ("Active" if is_active else "Cooling")
                start_ts = parse_any_dt(item.get("start_timestamp"))
                hrs_active = round((now_utc() - start_ts).total_seconds() / 3600.0, 1) if start_ts else 1.0
                out["active_trends"].append({
                    "query": q_str, "norm": normalize_title(q_str),
                    "active": is_active, "volume": vol_lbl, "hours_active": hrs_active,
                })
                if is_active and len(trend_stories) < 12:
                    trend_terms.append(f"{q_str} ({vol_lbl} · {int(hrs_active)}h)")
                    trend_stories.append({
                        "pos": len(trend_stories) + 1,
                        "source": f"{'🔥 ACTIVE' if is_active else '🧊 COOLING'} · {vol_lbl}",
                        "title": q_str,
                        "link": f"https://www.google.com/search?q={urllib.parse.quote(q_str)}&gl=in&hl=hi",
                        "date": start_ts.isoformat() if start_ts else now_iso,
                    })
                    if len(out["live_headlines"]) < 6:
                        out["live_headlines"].append({"source": f"Google Trends {vol_lbl}", "title": q_str, "link": trend_stories[-1]["link"]})
            if trend_stories:
                safe_upsert(sb, "serp_intel", [{
                    "cluster_key": "live_trends_in", "query": "google_trends_trending_now_48h",
                    "topic_title": "🔥 Google Trends India (48h Live Active Waves)",
                    "top_stories": trend_stories, "ai_overview_present": False, "ai_overview_sources": [],
                    "paa_questions": trend_terms[:10], "own_in_top_stories": False, "own_in_aio": False, "created_at": now_iso,
                }])

    # Fallback free Trends RSS if no SerpApi key
    if not out["active_trends"]:
        try:
            r = await client.get("https://trends.google.com/trending/rss?geo=IN", headers=HEADERS, timeout=12)
            if r.status_code == 200:
                soup = BeautifulSoup(sanitize_xml(r.text), "xml")
                for item in soup.find_all("item")[:15]:
                    t_el = item.find("title")
                    if t_el:
                        q_str = t_el.text.strip()
                        out["active_trends"].append({"query": q_str, "norm": normalize_title(q_str), "active": True, "volume": "Trending", "hours_active": 2.0})
        except Exception:
            pass

    # --- ENGINE 2: Google Light Top Stories (UP Election #1 + MP + CG + National) ---
    light_beats = [
        ("live_top_stories_up", "🗳️ Live Top Stories — UP Election & Politics", "उत्तर प्रदेश चुनाव राजनीति बड़ी खबर", "Lucknow, Uttar Pradesh, India"),
        ("live_top_stories_mpcg", "📍 Live Top Stories — MP & Chhattisgarh", "मध्य प्रदेश छत्तीसगढ़ बड़ी खबर", "Bhopal, Madhya Pradesh, India"),
        ("live_top_stories_hi", "🔴 Live Top Stories — India Hindi Breaking", "भारत बड़ी खबर आज", "New Delhi, Delhi, India"),
    ]
    if serp_keys:
        for key, title, q_text, loc in light_beats:
            d, c = await serpapi_get(client, {"engine": "google_light", "q": q_text, "gl": "in", "hl": "hi", "location": loc}, serp_keys)
            calls_used += c
            raw_ts = (d or {}).get("top_stories") or []
            stories = []
            for idx, s in enumerate(raw_ts[:8], start=1):
                stories.append({
                    "pos": idx, "source": s.get("source") or "Google News",
                    "title": s.get("title") or "", "link": s.get("link") or "", "date": s.get("date") or "",
                })
                if idx <= 3:
                    out["live_headlines"].append({"source": s.get("source") or "Top Stories", "title": s.get("title") or "", "link": s.get("link") or ""})
            if stories:
                own_hit = bool(OWN_DOMAIN) and any(OWN_DOMAIN in (x["link"] or "").lower() or OWN_SITE_NAME.lower() in (x["source"] or "").lower() for x in stories)
                safe_upsert(sb, "serp_intel", [{
                    "cluster_key": key, "query": q_text, "topic_title": title, "top_stories": stories,
                    "ai_overview_present": False, "ai_overview_sources": [], "paa_questions": [],
                    "own_in_top_stories": own_hit, "own_in_aio": False, "created_at": now_iso,
                }])

    # --- ENGINE 3: Google Finance Live Market Ticker (NIFTY 50, SENSEX, USD/INR) ---
    if serp_keys:
        tickers = [("NIFTY_50:INDEXNSE", "NIFTY 50"), ("SENSEX:INDEXBOM", "SENSEX"), ("USD-INR", "USD / INR")]
        fin_items = []
        for sym, label in tickers:
            fd, c = await serpapi_get(client, {"engine": "google_finance", "q": sym, "hl": "en"}, serp_keys)
            calls_used += c
            summ = (fd or {}).get("summary") or {}
            if summ.get("price"):
                pm = summ.get("price_movement") or {}
                pct = pm.get("percentage")
                mv = pm.get("movement") or ""
                arrow = "▲" if str(mv).lower() == "up" else ("▼" if str(mv).lower() == "down" else "•")
                fin_items.append({
                    "pos": len(fin_items) + 1,
                    "source": f"{label} ({arrow} {pct}%)" if pct is not None else label,
                    "title": f"{summ.get('currency', '')}{summ.get('price')} · {mv}",
                    "link": f"https://www.google.com/finance/quote/{sym}",
                    "date": now_iso,
                })
        if fin_items:
            safe_upsert(sb, "serp_intel", [{
                "cluster_key": "live_market_finance", "query": "google_finance_india",
                "topic_title": "📈 Live India Markets — NIFTY 50 · SENSEX · USD/INR",
                "top_stories": fin_items, "ai_overview_present": False, "ai_overview_sources": [],
                "paa_questions": [], "own_in_top_stories": False, "own_in_aio": False, "created_at": now_iso,
            }])

    # --- ENGINES 4, 5, 6: Google + AI Overview (page_token) + AI Mode + Autocomplete on Top Active Clusters ---
    if serp_keys and clusters:
        targets = [c for c in clusters if c.get("action_verdict") in ("BREAK_NOW", "ANGLE") and is_valid_headline(c.get("canonical_title", ""))][:3]
        for idx_t, cl in enumerate(targets):
            q_str = build_clean_query(cl["canonical_title"])
            g_data, c = await serpapi_get(client, {"engine": "google", "q": q_str, "gl": "in", "hl": "hi", "location": SERP_LOCATION}, serp_keys)
            calls_used += c
            if not g_data:
                continue

            top_stories = [{"pos": i + 1, "source": s.get("source", ""), "title": s.get("title", ""), "link": s.get("link", ""), "date": s.get("date", "")} for i, s in enumerate((g_data.get("top_stories") or [])[:5])]
            paa = [q.get("question", "") for q in (g_data.get("related_questions") or [])[:6] if q.get("question")]

            # Immediate follow-up for Google AI Overview if page_token returned (expires in 1 min!)
            aio = g_data.get("ai_overview") or {}
            if aio.get("page_token") and not aio.get("references"):
                aio_data, c2 = await serpapi_get(client, {"engine": "google_ai_overview", "page_token": aio["page_token"]}, serp_keys)
                calls_used += c2
                if aio_data and aio_data.get("ai_overview"):
                    aio = aio_data["ai_overview"]
            aio_sources = [{"title": ref.get("title", ""), "link": ref.get("link", ""), "source": ref.get("source", "")} for ref in (aio.get("references") or [])[:5]]

            # On #1 top breaking cluster, also pull Google AI Mode + Autocomplete suggestions!
            if idx_t == 0:
                aim_data, c3 = await serpapi_get(client, {"engine": "google_ai_mode", "q": q_str, "hl": "hi", "gl": "in"}, serp_keys)
                calls_used += c3
                if aim_data and aim_data.get("references") and not aio_sources:
                    aio_sources = [{"title": r.get("title", ""), "link": r.get("link", ""), "source": r.get("source", "AI Mode")} for r in aim_data["references"][:5]]
                ac_data, c4 = await serpapi_get(client, {"engine": "google_autocomplete", "q": q_str, "gl": "in", "hl": "hi"}, serp_keys)
                calls_used += c4
                ac_sugg = [s.get("value", "") for s in (ac_data or {}).get("suggestions", [])[:6] if s.get("value")]
                out["autocomplete_terms"] = ac_sugg
                if ac_sugg:
                    paa = (paa + [f"[Search] {s}" for s in ac_sugg[:3]])[:8]

            out["paa_by_cluster"][cl["cluster_key"]] = paa
            if top_stories or paa or aio_sources:
                safe_upsert(sb, "serp_intel", [{
                    "cluster_key": cl["cluster_key"], "query": q_str, "topic_title": cl["canonical_title"],
                    "top_stories": top_stories, "ai_overview_present": bool(aio or aio_sources),
                    "ai_overview_sources": aio_sources, "paa_questions": paa,
                    "own_in_top_stories": bool(OWN_DOMAIN) and any(OWN_DOMAIN in (ts.get("link") or "").lower() for ts in top_stories),
                    "own_in_aio": bool(OWN_DOMAIN) and any(OWN_DOMAIN in (src.get("link") or "").lower() for src in aio_sources),
                    "created_at": now_iso,
                }])

    if calls_used:
        today_str = now_utc().date().isoformat()
        st = sb.table("system_status").select("serp_calls_today,last_serp_date").eq("id", 1).execute().data or []
        prev_c = int(st[0].get("serp_calls_today") or 0) if (st and str(st[0].get("last_serp_date")) == today_str) else 0
        sb.table("system_status").update({"serp_calls_today": prev_c + calls_used, "last_serp_date": today_str}).eq("id", 1).execute()
        print(f"[SerpApi V6] Executed {calls_used} fresh calls across 6 engines.")
    return out

# ============================================================================
# 5. YOUTUBE PULSE + WEB SPIDER + REAL-TIME APIFY X (EXACT ORIGINAL TIMESTAMPS)
# ============================================================================

async def resolve_yt_channels(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    existing = {r["handle"]: r for r in (sb.table("yt_channels").select("*").execute().data or [])}
    resolved = []
    for ch in YOUTUBE_CHANNELS:
        row = existing.get(ch["handle"])
        if row and row.get("channel_id"):
            resolved.append(row)
            continue
        cid = None
        try:
            r = await client.get(f"https://www.youtube.com/{ch['handle']}", headers=HEADERS, timeout=12, follow_redirects=True)
            m = re.search(r'"externalId":"(UC[a-zA-Z0-9_-]{22})"', r.text) or re.search(r'"browseId":"(UC[a-zA-Z0-9_-]{22})"', r.text)
            if m:
                cid = m.group(1)
        except Exception:
            pass
        if cid:
            rec = {"handle": ch["handle"], "name": ch["name"], "channel_id": cid, "is_own": ch["is_own"], "usual_speed": 500}
            sb.table("yt_channels").upsert(rec).execute()
            resolved.append(rec)
    return resolved

async def fetch_yt_rss(client: httpx.AsyncClient, ch: Dict[str, Any]) -> List[Dict[str, Any]]:
    items = []
    try:
        r = await client.get(f"https://www.youtube.com/feeds/videos.xml?channel_id={ch['channel_id']}", headers=HEADERS, timeout=12)
        if r.status_code != 200:
            return []
        soup = BeautifulSoup(sanitize_xml(r.text), "xml")
        cutoff = now_utc() - timedelta(hours=72)  # 72h window for 2-3 day wave tracking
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
                "video_id": vid, "channel_id": ch["channel_id"], "channel_name": ch["name"],
                "is_own": ch["is_own"], "title": title, "url": vurl,
                "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                "published_at": pub_dt.isoformat(), "views": views, "format": fmt, "duration_sec": 0,
            })
    except Exception:
        pass
    return items

async def run_youtube_pulse(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    channels = await resolve_yt_channels(client, sb)
    if not channels:
        return []
    videos = [v for sub in await asyncio.gather(*(fetch_yt_rss(client, ch) for ch in channels)) for v in sub]
    if not videos:
        return []
    prev_rows = sb.table("yt_videos").select("video_id,views,updated_at").in_("video_id", [v["video_id"] for v in videos]).execute().data or []
    prev_map = {r["video_id"]: r for r in prev_rows}

    now = now_utc()
    ch_speeds: Dict[str, List[float]] = {}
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

    medians = {cid: max(statistics.median(sp), 500.0) for cid, sp in ch_speeds.items() if sp}
    for v in videos:
        v["is_spiking"] = v["speed_per_hr"] >= (medians.get(v["channel_id"], 500.0) * 3.0) and v["views"] >= 1000

    safe_upsert(sb, "yt_videos", videos)
    print(f"[YT Pulse] Synced {len(videos)} videos (72h wave window).")
    return videos

async def fetch_site_articles(client: httpx.AsyncClient, site: Dict[str, Any]) -> List[Dict[str, Any]]:
    domain, base = site["domain"], site["base"]
    articles: List[Dict[str, Any]] = []
    cutoff = now_utc() - timedelta(hours=72)  # 72h for 2-3 day trend lifecycle tracking
    for path in ["/news-sitemap.xml", "/sitemap-news.xml", "/sitemap/news.xml", "/google-news-sitemap.xml", "/sitemap.xml"]:
        try:
            r = await client.get(f"{base}{path}", headers=HEADERS, timeout=10, follow_redirects=True)
            if r.status_code != 200 or "<url" not in r.text[:2500]:
                continue
            soup = BeautifulSoup(sanitize_xml(r.text), "xml")
            for u in soup.find_all("url")[:70]:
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
            gn_url = f"https://news.google.com/rss/search?q=site:{urllib.parse.quote(domain)}+when:2d&hl=hi&gl=IN&ceid=IN:hi"
            r = await client.get(gn_url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                soup = BeautifulSoup(sanitize_xml(r.text), "xml")
                for item in soup.find_all("item")[:40]:
                    t_el, l_el, p_el = item.find("title"), item.find("link"), item.find("pubDate")
                    if not (t_el and l_el):
                        continue
                    title = re.sub(r"\s+-\s+[^-]+$", "", t_el.text.strip())
                    if not is_valid_headline(title):
                        continue
                    orig_dt = parse_any_dt(p_el.text if p_el else None) or now_utc()
                    articles.append({
                        "url_hash": url_hash(l_el.text.strip()), "url": l_el.text.strip(), "site_name": site["name"],
                        "domain": domain, "is_own": site["is_own"], "title": title,
                        "published_at": orig_dt.isoformat(), "lastmod_at": orig_dt.isoformat(),
                    })
        except Exception:
            pass
    return articles

async def run_web_spider(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    raw = [a for sub in await asyncio.gather(*(fetch_site_articles(client, s) for s in WEBSITES)) for a in sub]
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

    safe_upsert(sb, "web_articles", articles)
    print(f"[Web Spider] Synced {len(articles)} articles across {len(WEBSITES)} sites.")
    return articles

async def run_apify_x_feed(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
    """100% Real-Time X Feed — runs every cycle with multi-token rotation & exact original tweet timestamps."""
    apify_tokens = get_key_pool("APIFY_TOKEN")
    if not apify_tokens:
        return []
    handles_env = os.getenv("X_HANDLES", "").strip()
    handles = ([h.strip().lstrip("@") for h in handles_env.split(",") if h.strip()] if handles_env else DEFAULT_X_HANDLES)[:16]
    search_terms = ["(" + " OR ".join(f"from:{h}" for h in handles[i:i + 8]) + ") -filter:retweets -filter:replies" for i in range(0, len(handles), 8) if handles[i:i + 8]]

    actor_url = "https://api.apify.com/v2/acts/kaitoeasyapi~twitter-x-data-tweet-scraper-pay-per-result-cheapest/run-sync-get-dataset-items"
    payload = {"searchTerms": search_terms, "maxItems": 12, "queryType": "Latest"}
    saved: List[Dict[str, Any]] = []
    seen_ids = set()

    for idx_k, token in enumerate(apify_tokens, start=1):
        try:
            r = await client.post(actor_url, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, json=payload, timeout=90)
            if r.status_code in (401, 402, 403, 429):
                print(f"[Apify X] Token#{idx_k} HTTP {r.status_code} — rotating...")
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
                raw_dt = it.get("createdAt") or it.get("created_at") or it.get("date") or it.get("timestamp") or (it.get("legacy") or {}).get("created_at")
                orig_dt = parse_any_dt(raw_dt) or tweet_id_to_dt(tid) or now_utc()
                saved.append({
                    "tweet_id": tid, "handle": f"@{handle}", "author_name": author.get("name") or handle,
                    "text": text[:600], "url": it.get("url") or f"https://x.com/{handle}/status/{tid}",
                    "likes": int(it.get("likeCount") or it.get("likes") or 0),
                    "retweets": int(it.get("retweetCount") or it.get("retweets") or 0),
                    "views": int(it.get("viewCount") or it.get("views") or 0),
                    "published_at": orig_dt.isoformat(), "fetched_at": now_iso,
                })
            if saved:
                safe_upsert(sb, "x_signals", saved)
                today_str = now_utc().date().isoformat()
                st = sb.table("system_status").select("apify_tweets_today,last_apify_date").eq("id", 1).execute().data or []
                prev_t = int(st[0].get("apify_tweets_today") or 0) if (st and str(st[0].get("last_apify_date")) == today_str) else 0
                sb.table("system_status").update({"apify_tweets_today": prev_t + len(saved), "last_apify_date": today_str}).eq("id", 1).execute()
                print(f"[Apify X] Token#{idx_k} saved {len(saved)} live tweets with exact original timestamps.")
                break
        except Exception as e:
            print(f"[Apify X err] Token#{idx_k}: {e}")
    return saved

# ============================================================================
# 6. PURE-MATH CLUSTERING & STORY LIFECYCLE STATE MACHINE
# ============================================================================

def cluster_and_compute_lifecycle(articles: List[Dict[str, Any]], videos: List[Dict[str, Any]], active_trends: List[Dict[str, Any]], sb: Client) -> List[Dict[str, Any]]:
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
                "max_churn": 1, "own_covered": False, "own_url": None, "own_pub": None,
                "top_competitor_site": None, "top_competitor_url": None,
                "first_pub": a_pub, "latest_pub": a_pub,
            }
            clusters.append(matched)
        matched["web_sites"].add(a["site_name"])
        matched["max_churn"] = max(matched["max_churn"], int(a.get("update_count") or 1))
        if a_pub < matched["first_pub"]:
            matched["first_pub"] = a_pub
        if a_pub > matched["latest_pub"]:
            matched["latest_pub"] = a_pub
        if a["is_own"]:
            matched["own_covered"], matched["own_url"], matched["own_pub"] = True, a["url"], a_pub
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

    now = now_utc()
    out_rows = []
    for c in clusters:
        web_cnt, yt_cnt = len(c["web_sites"]), len(c["yt_channels"])
        age_since_first_h = max(0.1, (now - c["first_pub"]).total_seconds() / 3600.0)
        hrs_since_latest_h = max(0.0, (now - c["latest_pub"]).total_seconds() / 3600.0)
        matched_trend = next((t for t in active_trends if t["norm"] and fuzz.token_set_ratio(c["norm"], t["norm"]) >= 68), None)
        trends_active = bool(matched_trend and matched_trend.get("active"))

        # Pure-Math Lifecycle State Machine (RISING / MULTI_DAY_WAVE / REFRESH_OWN / COOLING)
        if c["own_covered"] and c["own_pub"] and ((now - c["own_pub"]).total_seconds() / 3600.0) >= 2.5 and (trends_active or c["max_yt_speed"] >= 4000 or hrs_since_latest_h <= 2.0):
            lifecycle = "REFRESH_OWN"
        elif hrs_since_latest_h <= 3.0 and (web_cnt >= 2 or c["max_yt_speed"] >= 4000 or trends_active):
            lifecycle = "RISING" if age_since_first_h <= 10.0 else "MULTI_DAY_WAVE"
        elif age_since_first_h >= 10.0 and (trends_active or c["max_yt_speed"] >= 3000 or c["max_churn"] >= 3) and hrs_since_latest_h <= 8.0:
            lifecycle = "MULTI_DAY_WAVE"
        else:
            lifecycle = "COOLING"

        if web_cnt >= 3 or (web_cnt >= 2 and (yt_cnt >= 1 or c["max_yt_speed"] >= 4000 or trends_active or c["max_churn"] >= 4)) or c["max_yt_speed"] >= 15000:
            verdict = "BREAK_NOW"
        elif web_cnt >= 2 or c["max_churn"] >= 3 or c["max_yt_speed"] >= 2500 or trends_active:
            verdict = "ANGLE"
        else:
            verdict = "SKIP"

        out_rows.append({
            "cluster_key": c["cluster_key"], "canonical_title": c["canonical_title"],
            "action_verdict": verdict, "web_count": web_cnt, "yt_count": yt_cnt,
            "max_yt_speed": round(c["max_yt_speed"], 1), "max_churn": c["max_churn"],
            "trends_heat": trends_active, "own_covered": c["own_covered"], "own_url": c["own_url"],
            "top_competitor_site": c["top_competitor_site"], "top_competitor_url": c["top_competitor_url"],
            "lifecycle_state": lifecycle, "updated_at": c["latest_pub"].isoformat(),
        })

    active = [r for r in out_rows if r["action_verdict"] != "SKIP"]
    life_rank = {"RISING": 0, "REFRESH_OWN": 1, "MULTI_DAY_WAVE": 2, "COOLING": 3}
    active.sort(key=lambda x: (life_rank.get(x["lifecycle_state"], 3), 0 if x["action_verdict"] == "BREAK_NOW" else 1, -x["web_count"], -x["max_yt_speed"]))
    active = active[:80]
    safe_upsert(sb, "topic_clusters", active)
    print(f"[Clusters V6] {len(active)} active ({sum(1 for x in active if x['lifecycle_state']=='RISING')} RISING, {sum(1 for x in active if x['lifecycle_state']=='MULTI_DAY_WAVE')} MULTI-DAY, {sum(1 for x in active if x['lifecycle_state']=='COOLING')} COOLING).")
    return active

# ============================================================================
# 7. AI EDITORIAL CO-PILOT (UNCOVERED 3-ANGLE KITS + YOUTUBE KITS + CATEGORY)
# ============================================================================

async def run_ai_uncovered_desk_kits(
    client: httpx.AsyncClient, sb: Client,
    clusters: List[Dict[str, Any]], x_tweets: List[Dict[str, Any]],
    yt_videos: List[Dict[str, Any]], serp_bundle: Dict[str, Any],
) -> List[Dict[str, Any]]:
    if not x_tweets:
        x_tweets = sb.table("x_signals").select("tweet_id,handle,text,url,views,published_at").order("published_at", desc=True).limit(15).execute().data or []

    gaps = [c for c in clusters if not c.get("own_covered") and c.get("lifecycle_state") != "COOLING"][:12]
    feed_lines = []
    for c in gaps:
        paa = serp_bundle.get("paa_by_cluster", {}).get(c["cluster_key"], [])
        feed_lines.append(
            f"[GAP {c['lifecycle_state']} {c['web_count']}sites {c['max_yt_speed']}/hr] {c['canonical_title']} "
            f"| PAA: {' ; '.join(paa[:3])} | URL: {c.get('top_competitor_url') or ''}"
        )
    for t in x_tweets[:12]:
        feed_lines.append(f"[X {t['handle']} {t.get('views',0)}v] {t['text'][:180]} | URL: {t['url']}")
    for lh in serp_bundle.get("live_headlines", [])[:10]:
        feed_lines.append(f"[TOP_STORY {lh['source']}] {lh['title']} | URL: {lh['link']}")

    if not feed_lines:
        return []

    prompt = (
        "You are Chief Digital Editor + Growth Strategist for a major Hindi Newsroom.\n"
        "PRIORITY ORDER: 1) Uttar Pradesh Election & Politics (HIGHEST PRIORITY), 2) Madhya Pradesh, 3) Chhattisgarh, 4) National Hindi, Jobs/Schemes, Cricket, Markets.\n"
        "IGNORE irrelevant foreign sports or non-Hindi regional clutter.\n"
        f"ALLOWED CATEGORIES (choose exact one): {json.dumps(CATEGORIES)}\n"
        "Select the TOP 8 HIGHEST-IMPACT UNCOVERED STORIES from the signals below.\n"
        "For EACH story return strict JSON inside {\"picks\": [...]}. Every item MUST have:\n"
        "- priority_score (0-100, boost UP Election / MP / CG)\n"
        "- category (exact from allowed list)\n"
        "- lifecycle_state (\"RISING\" | \"MULTI_DAY_WAVE\" | \"REFRESH_OWN\" | \"COOLING\")\n"
        "- content_format (\"Live Blog\" | \"Explainer + FAQ\" | \"Quick Breaking 300w\" | \"Reel / Short\" | \"Web Story\")\n"
        "- headlines: {\"discover\": \"48-72ch Hindi Discover-safe headline, zero clickbait\", \"seo\": \"Search-intent Hindi headline\", \"regional_angle\": \"UP/MP/CG impact or Explainer Hindi headline\"}\n"
        "- keywords: {\"hindi\": [3-4 Hindi kws], \"english\": [3-4 English kws], \"hinglish\": [3-4 Hinglish kws]}\n"
        "- aeo_lead: \"35-45 word direct Hindi answer lead for Google AI Overview\"\n"
        "- highlights: [3 crisp Hindi bullet highlights]\n"
        "- paa_h2s: [3 question-based Hindi H2 subheadings]\n"
        "- why_now: \"1 crisp Hinglish line on momentum/velocity\"\n"
        "- regional_angle_note: \"1 crisp Hinglish line on UP Election / MP / CG local angle\"\n"
        "- source_type (\"X\"|\"WEB\"|\"TOP_STORY\"|\"MULTI\"), source_ref, source_url\n\n"
        "LIVE SIGNALS:\n" + "\n".join(feed_lines)
    )

    parsed = await call_llm_json(client, prompt, temperature=0.25)
    picks = parsed.get("picks", []) if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
    now_iso = now_utc().isoformat()
    rows: List[Dict[str, Any]] = []

    for p in picks[:8]:
        hl = p.get("headlines") or {}
        h_disc = str(hl.get("discover") or p.get("headline_hi_1") or "").strip()
        h_seo = str(hl.get("seo") or p.get("headline_hi_2") or "").strip()
        h_reg = str(hl.get("regional_angle") or "").strip()
        if not h_disc:
            continue
        kws = p.get("keywords") or {}
        hi_kw = [str(x).strip() for x in (kws.get("hindi") or []) if str(x).strip()][:5]
        en_kw = [str(x).strip() for x in (kws.get("english") or []) if str(x).strip()][:5]
        hg_kw = [str(x).strip() for x in (kws.get("hinglish") or []) if str(x).strip()][:5]
        fmt = str(p.get("content_format") or "Quick Breaking 300w").strip()
        cat = str(p.get("category") or "National").strip()
        life = str(p.get("lifecycle_state") or "RISING").strip()

        ai_pkg = {
            "category": cat, "lifecycle_state": life, "content_format": fmt,
            "headlines": {"discover": h_disc, "seo": h_seo, "regional_angle": h_reg},
            "keywords": {"hindi": hi_kw, "english": en_kw, "hinglish": hg_kw},
            "aeo_lead": str(p.get("aeo_lead") or "").strip(),
            "highlights": [str(x).strip() for x in (p.get("highlights") or [])[:4]],
            "paa_h2s": [str(x).strip() for x in (p.get("paa_h2s") or [])[:4]],
        }
        rows.append({
            "pick_key": make_key(normalize_title(h_disc) or h_disc),
            "priority_score": max(0, min(100, int(p.get("priority_score") or 82))),
            "topic_summary": f"FORMAT: {fmt} | CAT: {cat} | KW: {', '.join((hi_kw + hg_kw)[:5])}"[:240],
            "why_now": str(p.get("why_now") or "")[:300],
            "headline_hi_1": h_disc[:160], "headline_hi_2": h_seo[:160],
            "mp_cg_angle": str(p.get("regional_angle_note") or "")[:240],
            "source_type": str(p.get("source_type") or "MULTI")[:12],
            "source_ref": str(p.get("source_ref") or "")[:80],
            "source_url": str(p.get("source_url") or "")[:400],
            "category": cat, "lifecycle_state": life, "ai_package": ai_pkg,
            "created_at": now_iso,
        })

    if rows:
        safe_upsert(sb, "brain_picks", rows)
        print(f"[AI Desk V6] Generated {len(rows)} complete 3-angle + tri-lingual Editorial Kits.")
    return rows

async def run_ai_youtube_kits(client: httpx.AsyncClient, sb: Client, videos: List[Dict[str, Any]]):
    """Generates Ready YT Title, Thumbnail Hook, SEO Description, Tri-Lingual Tags & Fresh Angle for top spiking videos."""
    top_vids = sorted([v for v in videos if not v.get("is_own")], key=lambda x: (0 if x.get("is_spiking") else 1, -x.get("speed_per_hr", 0)))[:8]
    if not top_vids:
        return
    lines = [f"{i+1}. [ID:{v['video_id']}] [{v['channel_name']} | {v['format']} | {v['speed_per_hr']}/hr | {v['views']} views] {v['title']}" for i, v in enumerate(top_vids)]
    prompt = (
        "You are YouTube Growth Head for a Hindi News Channel (Priority: UP Election, MP, CG, National).\n"
        f"ALLOWED CATEGORIES: {json.dumps(CATEGORIES)}\n"
        "For each high-velocity competitor video below, build a winning YouTube execution kit so our channel beats them.\n"
        'Return strict JSON: {"kits": [{"video_id": "...", "category": "...", "yt_title_hi": "Punchy Hindi YT title", '
        '"thumb_text": "3-4 word bold thumbnail text", "description": "2-3 line Hindi SEO description with hook", '
        '"keywords": {"hindi": [3-4], "english": [3-4], "hinglish": [3-4]}, '
        '"angle_idea": "Fresh UP/MP/CG or deeper angle that beats this competitor video"}]}\n\n'
        + "\n".join(lines)
    )
    parsed = await call_llm_json(client, prompt, temperature=0.3)
    kits = parsed.get("kits", []) if isinstance(parsed, dict) else []
    kit_map = {str(k.get("video_id")): k for k in kits if k.get("video_id")}
    updates = []
    for v in top_vids:
        k = kit_map.get(v["video_id"])
        if k:
            rec = dict(v)
            rec["category"] = str(k.get("category") or "National")
            rec["ai_kit"] = k
            updates.append(rec)
    if updates:
        safe_upsert(sb, "yt_videos", updates)
        print(f"[YT AI Kits] Enriched {len(updates)} spiking videos with descriptions, tri-lingual tags & angle ideas.")

# ============================================================================
# 8. PURE-STRUCTURAL AUDIT + AI SEMANTIC COMPETITOR DIFF + VISION THUMBNAIL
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

async def fetch_structural_page(client: httpx.AsyncClient, url: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Pure structural/DOM/HTTP audit — ZERO hardcoded language/clickbait phrase lists."""
    m: Dict[str, Any] = {
        "max_image_preview": False, "og_image_url": "", "og_image_large": False, "og_width": 0, "og_height": 0,
        "og_aspect_16_9": False, "hero_lcp_clean": False, "hero_img_lazy": False, "html_kb": 0,
        "ttfb_sec": None, "ttfb_ok": False, "canonical_ok": False, "indexable_mobile_ok": False,
        "headline_ok": False, "h1_len": 0, "meta_desc_ok": False, "meta_desc_len": 0,
        "heading_hierarchy_ok": False, "h2_count": 0, "internal_links_ok": False, "internal_links_count": 0,
        "img_alt_ok": False, "img_alt_pct": 0, "news_article_schema": False,
        "author_publisher_schema": False, "author_name": "", "author_has_url": False,
        "publisher_entity_ok": False, "date_modified_ok": False, "faq_or_video_schema": False,
        "depth_ok": False, "word_count": 0, "mobile_readability_ok": False, "avg_para_words": 0,
        "aeo_lead_ok": False, "lead_words": 0, "has_highlights_or_table": False,
        "has_official_citation": False, "question_h2_ok": False, "faq_section_ok": False,
        "pillar_tech": 0, "pillar_seo": 0, "pillar_semantic": 0, "pillar_geo": 0,
        "score": 0, "blockers": [], "fix_chips": [],
    }
    text_ctx: Dict[str, Any] = {"h1": "", "meta_desc": "", "h2s": [], "body_excerpt": "", "og_image_url": ""}
    try:
        t0 = time.monotonic()
        r = await client.get(url, headers=HEADERS, timeout=12, follow_redirects=True)
        m["ttfb_sec"] = round(time.monotonic() - t0, 2)
        if r.status_code != 200:
            return m, text_ctx
        html = r.text
        m["html_kb"] = round(len(html.encode("utf-8")) / 1024)
        soup = BeautifulSoup(html, "lxml")
        parsed_host = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
        body = soup.find("article") or soup.find("main") or soup.body

        # Pillar 1: Pure Technical & Discover DOM Signals
        robots = " ".join(mt.get("content", "").lower() for mt in soup.find_all("meta", attrs={"name": re.compile("robots", re.I)}))
        m["max_image_preview"] = "max-image-preview:large" in robots
        og_img = soup.find("meta", attrs={"property": "og:image"})
        m["og_image_url"] = (og_img.get("content") or "").strip() if og_img else ""
        text_ctx["og_image_url"] = m["og_image_url"]

        og_w = soup.find("meta", attrs={"property": "og:image:width"})
        og_h = soup.find("meta", attrs={"property": "og:image:height"})
        w_val = int(og_w["content"]) if (og_w and og_w.get("content", "").isdigit()) else 0
        h_val = int(og_h["content"]) if (og_h and og_h.get("content", "").isdigit()) else 0
        m["og_width"], m["og_height"] = w_val, h_val
        m["og_image_large"] = w_val >= 1200
        m["og_aspect_16_9"] = bool(w_val and h_val and 1.55 <= (w_val / h_val) <= 1.95)

        first_img = body.find("img") if body else None
        is_lazy = bool(first_img and (first_img.get("loading") or "").lower() == "lazy")
        m["hero_img_lazy"] = is_lazy
        m["hero_lcp_clean"] = (not is_lazy) and (m["html_kb"] <= 420)
        m["ttfb_ok"] = m["ttfb_sec"] is not None and m["ttfb_sec"] <= 0.85
        canon = soup.find("link", attrs={"rel": lambda v: v and "canonical" in (v if isinstance(v, list) else [v])})
        m["canonical_ok"] = bool(canon and canon.get("href", "").startswith("http"))
        m["indexable_mobile_ok"] = ("noindex" not in robots) and bool(soup.find("meta", attrs={"name": re.compile("viewport", re.I)}))

        # Pillar 2: Pure Structural On-Page Signals
        h1s = soup.find_all("h1")
        h1_text = h1s[0].get_text(" ", strip=True) if h1s else ""
        text_ctx["h1"] = h1_text
        m["h1_len"] = len(h1_text)
        m["headline_ok"] = 35 <= len(h1_text) <= 82

        md = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        md_txt = (md.get("content") or "").strip() if md else ""
        text_ctx["meta_desc"] = md_txt
        m["meta_desc_len"] = len(md_txt)
        m["meta_desc_ok"] = 85 <= len(md_txt) <= 165

        h2_tags = body.find_all(["h2", "h3"]) if body else []
        text_ctx["h2s"] = [h.get_text(" ", strip=True) for h in h2_tags[:8]]
        m["h2_count"] = len(h2_tags)
        m["heading_hierarchy_ok"] = (len(h1s) == 1) and (m["h2_count"] >= 2)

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
        m["internal_links_count"] = ctx_int_links
        m["internal_links_ok"] = ctx_int_links >= 2

        imgs = body.find_all("img") if body else []
        m["img_alt_pct"] = round((len([im for im in imgs if len((im.get("alt") or "").strip()) >= 8]) / len(imgs)) * 100) if imgs else 100
        m["img_alt_ok"] = m["img_alt_pct"] >= 70

        # Pillar 3: Pure Schema & Readability Math
        ld_objs = extract_ld_objects(soup)
        ld_blob = " ".join(s.string or "" for s in soup.find_all("script", attrs={"type": "application/ld+json"}))
        news_obj = next((o for o in ld_objs if "NewsArticle" in str(o.get("@type", "")) or "Article" in str(o.get("@type", ""))), None)
        m["news_article_schema"] = bool(news_obj and news_obj.get("datePublished") and news_obj.get("image"))

        author_name, author_url, author_is_person = "", "", False
        if news_obj and news_obj.get("author"):
            au = news_obj["author"][0] if isinstance(news_obj["author"], list) else news_obj["author"]
            if isinstance(au, dict):
                author_name, author_url = str(au.get("name") or "").strip(), str(au.get("url") or "").strip()
                author_is_person = str(au.get("@type") or "").lower() == "person"
            elif isinstance(au, str):
                author_name = au.strip()
        m["author_name"] = author_name or "Missing"
        m["author_has_url"] = bool(author_url)
        m["author_publisher_schema"] = author_is_person and bool(author_url) and len(author_name.split()) >= 2

        pub = news_obj.get("publisher") if isinstance(news_obj, dict) else None
        m["publisher_entity_ok"] = bool(isinstance(pub, dict) and pub.get("logo") and news_obj.get("mainEntityOfPage"))
        m["date_modified_ok"] = bool(news_obj and news_obj.get("dateModified"))
        m["faq_or_video_schema"] = ("FAQPage" in ld_blob) or ("VideoObject" in ld_blob) or ("BreadcrumbList" in ld_blob)

        paras = [p.get_text(" ", strip=True) for p in paras_els]
        full_text = " ".join(paras)
        text_ctx["body_excerpt"] = full_text[:1800]
        words = len(full_text.split())
        m["word_count"] = words
        m["depth_ok"] = words >= 400
        m["avg_para_words"] = round(words / max(1, len(paras))) if paras else 0
        m["mobile_readability_ok"] = 18 <= m["avg_para_words"] <= 58

        # Pillar 4: Pure Structural AEO/GEO Signals
        m["lead_words"] = len(paras[0].split()) if paras else 0
        m["aeo_lead_ok"] = 20 <= m["lead_words"] <= 55
        m["has_highlights_or_table"] = bool(body and (body.find("table") or len(body.find_all("li")) >= 3))
        m["has_official_citation"] = bool(body and body.find("blockquote")) or len(ext_links) >= 1
        m["question_h2_ok"] = any("?" in h for h in text_ctx["h2s"])
        m["faq_section_ok"] = ("FAQPage" in ld_blob) or (sum(1 for h in text_ctx["h2s"] if "?" in h) >= 2)

        def calc_p(keys: List[str]) -> int:
            return round((sum(1 for k in keys if m[k]) / len(keys)) * 25)

        m["pillar_tech"] = calc_p(["max_image_preview", "og_image_large", "og_aspect_16_9", "hero_lcp_clean", "ttfb_ok", "canonical_ok", "indexable_mobile_ok"])
        m["pillar_seo"] = calc_p(["headline_ok", "meta_desc_ok", "heading_hierarchy_ok", "internal_links_ok", "img_alt_ok"])
        m["pillar_semantic"] = calc_p(["news_article_schema", "author_publisher_schema", "publisher_entity_ok", "date_modified_ok", "faq_or_video_schema", "depth_ok", "mobile_readability_ok"])
        m["pillar_geo"] = calc_p(["aeo_lead_ok", "has_highlights_or_table", "has_official_citation", "question_h2_ok", "faq_section_ok"])
        m["score"] = m["pillar_tech"] + m["pillar_seo"] + m["pillar_semantic"] + m["pillar_geo"]
    except Exception as e:
        print(f"[Struct Audit err] {url}: {e}")
    return m, text_ctx

async def run_published_rescue_and_competitor_diff(client: httpx.AsyncClient, sb: Client, articles: List[Dict[str, Any]], clusters: List[Dict[str, Any]]):
    """
    For Own Published Articles:
    1. Pure structural DOM audit
    2. Match against top competitor article on the same topic (if covered by competitors)
    3. AI Semantic Audit: Categorisation + Clickbait/Curiosity-Gap judgment + What Competitor Did That We Missed + Upgraded H1 + Missing H2s/FAQs
    4. Gemini Vision Hero Thumbnail Audit on blocked/low-score articles
    """
    own_articles = [a for a in articles if a.get("is_own")][:18]
    if not own_articles:
        return
    cutoff = now_utc() - timedelta(hours=2)
    existing = sb.table("own_article_audits").select("url_hash,audited_at,metrics").in_("url_hash", [a["url_hash"] for a in own_articles]).execute().data or []
    recent = {r["url_hash"] for r in existing if parse_iso_dt(r.get("audited_at")) > cutoff and isinstance(r.get("metrics"), dict) and r["metrics"].get("v6_ai_audited")}
    to_audit = [a for a in own_articles if a["url_hash"] not in recent][:6]
    if not to_audit:
        return

    # Map own article URL -> matched competitor URL from clusters
    own_to_comp = {c["own_url"]: (c.get("top_competitor_site"), c.get("top_competitor_url")) for c in clusters if c.get("own_url") and c.get("top_competitor_url")}

    now_iso = now_utc().isoformat()
    audit_rows = []
    for a in to_audit:
        m, own_ctx = await fetch_structural_page(client, a["url"])
        comp_site, comp_url = own_to_comp.get(a["url"], (None, None))
        comp_ctx = {}
        if comp_url:
            _, comp_ctx = await fetch_structural_page(client, comp_url)

        ai_prompt = (
            "You are Senior Google Discover & SEO Editor for a Hindi News Portal.\n"
            f"ALLOWED CATEGORIES: {json.dumps(CATEGORIES)}\n"
            f"OWN PUBLISHED ARTICLE:\nH1: {own_ctx.get('h1')}\nMeta: {own_ctx.get('meta_desc')}\nH2s: {own_ctx.get('h2s')}\nBody: {own_ctx.get('body_excerpt')[:1200]}\n"
            + (f"\nTOP COMPETITOR ({comp_site}) ON SAME TOPIC:\nH1: {comp_ctx.get('h1')}\nH2s: {comp_ctx.get('h2s')}\nBody: {comp_ctx.get('body_excerpt')[:1200]}\n" if comp_ctx.get("h1") else "")
            + '\nReturn STRICT JSON: {"category": "...", "is_clickbait_or_curiosity_gap": true/false, '
            '"clickbait_reason": "short Hinglish reason if true else empty", '
            '"is_generic_author": true/false, '
            '"competitor_did_we_missed": [3-4 concrete facts/angles/quotes/tables/FAQs competitor covered or readers expect that our article missed], '
            '"upgraded_h1_discover": "Exact rewritten Hindi H1 (48-72ch, zero clickbait, entity-rich)", '
            '"upgraded_meta_desc": "Exact 120-150ch Hindi meta description", '
            '"missing_h2_faqs": [2-3 Hindi question H2s to add right now to refresh & push into Discover]}'
        )
        ai_res = await call_llm_json(client, ai_prompt, temperature=0.2) or {}
        is_cb = bool(ai_res.get("is_clickbait_or_curiosity_gap"))
        m["no_clickbait_ok"] = not is_cb
        m["clickbait_reason"] = str(ai_res.get("clickbait_reason") or "")
        m["v6_ai_audited"] = True
        if is_cb:
            m["pillar_seo"] = max(0, m["pillar_seo"] - 8)
            m["score"] = max(0, m["score"] - 8)

        blockers = []
        if is_cb:
            blockers.append(f"AI Clickbait/Curiosity-Gap Flag: {m['clickbait_reason'] or 'Vague/clickbait framing'}")
        if not m["headline_ok"]:
            blockers.append(f"H1 {m['h1_len']}ch (Mobile Discover cuts >82ch)")
        if not m["og_image_large"]:
            blockers.append(f"OG Image width {m['og_width']}px (<1200px)")
        if not m["max_image_preview"]:
            blockers.append("Missing max-image-preview:large")
        if m["hero_img_lazy"]:
            blockers.append("Hero <img> lazy-loaded (hurts LCP)")
        if not m["author_publisher_schema"] or ai_res.get("is_generic_author"):
            blockers.append(f"Weak E-E-A-T Author: '{m['author_name']}' (need Named Person + URL)")
        m["blockers"] = blockers

        # Gemini Vision Hero Thumbnail Audit on blocked articles
        vision = {}
        if blockers and own_ctx.get("og_image_url"):
            vision = await call_gemini_vision_thumbnail(client, own_ctx["og_image_url"], own_ctx.get("h1") or a["title"])
            if vision:
                m["thumbnail_vision"] = vision

        is_ready = m["score"] >= 80 and len(blockers) == 0
        cat = str(ai_res.get("category") or "National")
        rescue_pkg = {
            "category": cat,
            "competitor_site": comp_site or "",
            "competitor_url": comp_url or "",
            "competitor_did_we_missed": ai_res.get("competitor_did_we_missed") or [],
            "upgraded_h1_discover": ai_res.get("upgraded_h1_discover") or "",
            "upgraded_meta_desc": ai_res.get("upgraded_meta_desc") or "",
            "missing_h2_faqs": ai_res.get("missing_h2_faqs") or [],
            "thumbnail_vision": vision,
        }
        m["ai_rescue"] = rescue_pkg
        audit_rows.append({
            "url_hash": a["url_hash"], "url": a["url"], "title": a["title"], "published_at": a["published_at"],
            "total_score": m["score"], "discover_ready": is_ready,
            "metrics": m, "fix_chips": (ai_res.get("competitor_did_we_missed") or blockers)[:6],
            "category": cat, "ai_rescue": rescue_pkg, "audited_at": now_iso,
        })

    if audit_rows:
        safe_upsert(sb, "own_article_audits", audit_rows)
        print(f"[Published Rescue V6] Audited {len(audit_rows)} own articles with AI Competitor Diff + Vision Thumbnail Audit.")

async def run_xray_on_top_clusters(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]]):
    targets = [c for c in clusters if c["action_verdict"] == "BREAK_NOW" and c.get("top_competitor_url")][:3]
    if not targets:
        return
    cutoff = now_utc() - timedelta(hours=2)
    recent = sb.table("xray_reports").select("cluster_key,created_at").in_("cluster_key", [c["cluster_key"] for c in targets]).execute().data or []
    skip_keys = {r["cluster_key"] for r in recent if parse_iso_dt(r.get("created_at")) > cutoff}
    for c in targets:
        if c["cluster_key"] in skip_keys:
            continue
        comp_m, _ = await fetch_structural_page(client, c["top_competitor_url"])
        own_m, _ = (await fetch_structural_page(client, c["own_url"])) if c.get("own_url") else ({"score": 0, "blockers": [f"Not published on {OWN_SITE_NAME} yet"]}, {})
        sb.table("xray_reports").insert({
            "cluster_key": c["cluster_key"], "topic_title": c["canonical_title"],
            "competitor_site": c["top_competitor_site"] or "Competitor",
            "competitor_url": c["top_competitor_url"], "own_url": c.get("own_url"),
            "comp_score": comp_m["score"], "own_score": own_m["score"],
            "comp_metrics": comp_m, "own_metrics": own_m, "gaps": own_m.get("blockers", []),
        }).execute()

# ============================================================================
# 9. MAIN ENTRYPOINT (100% REAL-TIME EVERY CYCLE)
# ============================================================================

async def main():
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])

    async with httpx.AsyncClient(http2=True) as client:
        # Phase 1: Parallel Live Signal Ingestion
        yt_videos, web_articles, x_tweets = await asyncio.gather(
            run_youtube_pulse(client, sb),
            run_web_spider(client, sb),
            run_apify_x_feed(client, sb),
        )
        # Phase 2: Initial Cluster + 6-Engine SerpApi Arsenal (Trends 48h feeds Lifecycle!)
        prelim_clusters = cluster_and_compute_lifecycle(web_articles, yt_videos, [], sb)
        serp_bundle = await run_serpapi_realtime_arsenal(client, sb, prelim_clusters)
        # Re-score lifecycle with live 48h Active/Cooling Google Trends data
        clusters = cluster_and_compute_lifecycle(web_articles, yt_videos, serp_bundle.get("active_trends", []), sb)

        # Phase 3: Parallel AI Co-Pilot Engines (Uncovered 3-Angle Kits + YT Kits + Published Competitor Diff + X-Ray)
        await asyncio.gather(
            run_ai_uncovered_desk_kits(client, sb, clusters, x_tweets, yt_videos, serp_bundle),
            run_ai_youtube_kits(client, sb, yt_videos),
            run_published_rescue_and_competitor_diff(client, sb, web_articles, clusters),
            run_xray_on_top_clusters(client, sb, clusters),
        )

    sb.table("system_status").update({
        "last_run_at": now_utc().isoformat(),
        "web_count_48h": len(web_articles),
        "yt_count_48h": len(yt_videos),
    }).eq("id", 1).execute()

    print("[DONE] V6.0 Real-Time Newsroom Execution OS cycle complete.")

if __name__ == "__main__":
    asyncio.run(main())