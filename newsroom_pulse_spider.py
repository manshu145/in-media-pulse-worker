    """
    India Media Pulse & 10-Point X-Ray Spider v2.1 (100% Free, ZERO Google Cloud / ZERO YT API Key Needed!)
    Runs on GitHub Actions every 15 minutes -> Writes to Supabase -> Optional Telegram & SerpApi.

    Key Upgrades:
    - ZERO YouTube API Key required: Extracts live view counts directly from YouTube's official Atom XML
    (<media:statistics views="..."/>) + resolves @handles directly from YouTube channel HTML.
    - ZERO Brand Exposure: Loads OWN_SITE_NAME, OWN_SITE_DOMAIN, OWN_YT_HANDLE from GitHub Secrets.
    - Optional SerpApi (hard-capped at 8 calls/day) & Optional Telegram Alerts.
    """

    import asyncio
    import hashlib
    import os
    import re
    import statistics
    import urllib.parse
    from datetime import datetime, timedelta, timezone
    from typing import Any, Dict, List, Optional

    import httpx
    from bs4 import BeautifulSoup
    from rapidfuzz import fuzz
    from supabase import Client, create_client

    # ============================================================================
    # 1. CONFIGURATION — OWN BRAND LOADED PRIVATELY FROM SECRETS + 13 PUBLIC SITES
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

    SERP_DAILY_CAP = 8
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
        "eci.gov.in", "rbi.org.in", "twitter.com", "x.com",
    )

    # ============================================================================
    # 2. HELPERS
    # ============================================================================

    def now_utc() -> datetime:
        return datetime.now(timezone.utc)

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

    def parse_yt_duration(iso_dur: str) -> int:
        if not iso_dur:
            return 0
        m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_dur)
        if not m:
            return 0
        h, mins, s = (int(x) if x else 0 for x in m.groups())
        return h * 3600 + mins * 60 + s

    def normalize_title(title: str) -> str:
        t = re.sub(r"[^\w\s\u0900-\u097F]", " ", title.lower())
        tokens = [w for w in t.split() if len(w) > 2 and w not in STOPWORDS]
        return " ".join(tokens[:14])

    def build_clean_serp_query(title: str) -> str:
        cleaned = re.sub(r"[|:–—\-]+.*$", "", title).strip()
        words = cleaned.split()
        return " ".join(words[:7]) if len(words) > 7 else cleaned

    def make_cluster_key(norm_title: str) -> str:
        return hashlib.md5(norm_title.encode("utf-8")).hexdigest()[:12]

    # ============================================================================
    # 3. ZERO-API-KEY YOUTUBE PULSE ENGINE (NATIVE RSS LIVE VIEWS + SPEED)
    # ============================================================================

    async def resolve_yt_channels(client: httpx.AsyncClient, sb: Client, yt_key: str) -> List[Dict[str, Any]]:
        existing = {r["handle"]: r for r in (sb.table("yt_channels").select("*").execute().data or [])}
        resolved = []

        for ch in YOUTUBE_CHANNELS:
            handle = ch["handle"]
            row = existing.get(handle)
            if row and row.get("channel_id"):
                resolved.append(row)
                continue

            cid = None
            # Method 1: Direct YouTube Channel HTML (ZERO API KEY NEEDED!)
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
                print(f"[YT Resolve HTML err] {handle}: {e}")

            # Method 2: Optional YouTube API fallback if user ever adds a key
            if not cid and yt_key:
                try:
                    r = await client.get(
                        "https://www.googleapis.com/youtube/v3/channels",
                        params={"part": "id", "forHandle": handle.lstrip("@"), "key": yt_key},
                        timeout=12,
                    )
                    items = r.json().get("items", [])
                    if items:
                        cid = items[0]["id"]
                except Exception:
                    pass

            record = {
                "handle": handle,
                "name": ch["name"],
                "channel_id": cid,
                "is_own": ch["is_own"],
                "usual_speed": row.get("usual_speed", 500) if row else 500,
                "updated_at": now_utc().isoformat(),
            }
            sb.table("yt_channels").upsert(record).execute()
            if cid:
                resolved.append(record)
            else:
                print(f"[YT WARN] Could not resolve {handle}")
        return resolved

    async def fetch_yt_rss(client: httpx.AsyncClient, ch: Dict[str, Any]) -> List[Dict[str, Any]]:
        cid = ch["channel_id"]
        url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
        try:
            r = await client.get(url, headers=HEADERS, timeout=12)
            if r.status_code != 200:
                return []
            soup = BeautifulSoup(sanitize_xml(r.text), "xml")
            cutoff = now_utc() - timedelta(hours=48)
            vids = []
            for entry in soup.find_all("entry")[:15]:
                vid_tag = entry.find("yt:videoId") or entry.find("videoId")
                if not vid_tag:
                    continue
                vid_id = vid_tag.text.strip()
                pub_dt = parse_iso_dt(entry.find("published").text if entry.find("published") else None)
                if pub_dt < cutoff:
                    continue
                title = entry.find("title").text.strip() if entry.find("title") else ""
                # Extract live view count directly from YouTube Atom XML (<media:statistics views="..."/>)
                stats_tag = entry.find("media:statistics") or entry.find("statistics")
                rss_views = int(stats_tag.get("views", 0)) if (stats_tag and str(stats_tag.get("views", "")).isdigit()) else 0

                # Smart format guess without API key (refined if API key is present)
                tl = title.lower()
                if "live" in tl or "लाइव" in tl:
                    fmt = "Live"
                elif "#shorts" in tl or "#short" in tl or "short" in tl:
                    fmt = "Short"
                else:
                    fmt = "Long"

                vids.append({
                    "video_id": vid_id,
                    "channel_id": cid,
                    "channel_name": ch["name"],
                    "is_own": ch["is_own"],
                    "title": title,
                    "url": f"https://www.youtube.com/watch?v={vid_id}",
                    "thumbnail": f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg",
                    "published_at": pub_dt.isoformat(),
                    "rss_views": rss_views,
                    "rss_format": fmt,
                })
            return vids
        except Exception as e:
            print(f"[YT RSS err] {ch['name']}: {e}")
            return []

    async def run_youtube_pulse(client: httpx.AsyncClient, sb: Client, yt_key: str) -> List[Dict[str, Any]]:
        channels = await resolve_yt_channels(client, sb, yt_key)
        rss_lists = await asyncio.gather(*(fetch_yt_rss(client, ch) for ch in channels))
        all_vids = {v["video_id"]: v for lst in rss_lists for v in lst}
        if not all_vids:
            return []

        existing_rows = (
            sb.table("yt_videos")
            .select("video_id,views,updated_at")
            .in_("video_id", list(all_vids.keys()))
            .execute()
            .data or []
        )
        prev_map = {r["video_id"]: r for r in existing_rows}

        # Optional enrichment if user ever adds YOUTUBE_API_KEY; otherwise 100% RSS live views!
        stats_map: Dict[str, Dict[str, Any]] = {}
        if yt_key:
            vid_ids = list(all_vids.keys())
            for i in range(0, len(vid_ids), 50):
                batch = vid_ids[i : i + 50]
                try:
                    r = await client.get(
                        "https://www.googleapis.com/youtube/v3/videos",
                        params={
                            "part": "statistics,contentDetails,liveStreamingDetails,snippet",
                            "id": ",".join(batch),
                            "key": yt_key,
                        },
                        timeout=15,
                    )
                    for item in r.json().get("items", []):
                        stats_map[item["id"]] = item
                except Exception as e:
                    print(f"[YT Batch err]: {e}")

        now = now_utc()
        channel_speeds: Dict[str, List[float]] = {}
        enriched = []

        for vid_id, v in all_vids.items():
            st = stats_map.get(vid_id)
            if st:
                views = int(st.get("statistics", {}).get("viewCount", 0) or 0)
                dur_sec = parse_yt_duration(st.get("contentDetails", {}).get("duration", ""))
                live_broadcast = st.get("snippet", {}).get("liveBroadcastContent", "none")
                has_live_details = bool(st.get("liveStreamingDetails"))
                if live_broadcast == "live" or (has_live_details and dur_sec == 0):
                    fmt = "Live"
                elif 0 < dur_sec <= 180:
                    fmt = "Short"
                else:
                    fmt = "Long"
            else:
                views = v["rss_views"]
                dur_sec = 0
                fmt = v["rss_format"]

            pub_dt = parse_iso_dt(v["published_at"])
            age_hrs = max((now - pub_dt).total_seconds() / 3600.0, 0.25)

            prev = prev_map.get(vid_id)
            if prev and prev.get("updated_at"):
                prev_dt = parse_iso_dt(prev["updated_at"])
                delta_hrs = (now - prev_dt).total_seconds() / 3600.0
                delta_views = max(views - int(prev.get("views", 0)), 0)
                speed = round(delta_views / delta_hrs, 1) if delta_hrs >= 0.20 else round(views / age_hrs, 1)
            else:
                speed = round(views / age_hrs, 1)

            channel_speeds.setdefault(v["channel_name"], []).append(speed)
            row_out = {
                "video_id": v["video_id"],
                "channel_id": v["channel_id"],
                "channel_name": v["channel_name"],
                "is_own": v["is_own"],
                "title": v["title"],
                "url": v["url"],
                "thumbnail": v["thumbnail"],
                "published_at": v["published_at"],
                "duration_sec": dur_sec,
                "format": fmt,
                "views": views,
                "prev_views": int(prev.get("views", 0)) if prev else views,
                "prev_checked_at": prev.get("updated_at") if prev else now.isoformat(),
                "speed_per_hr": speed,
                "is_early_break": age_hrs <= 2.0 and speed >= 1000,
                "updated_at": now.isoformat(),
            }
            enriched.append(row_out)

        usual_map = {
            cname: max(statistics.median([x for x in sp_list if x > 0] or [300.0]), 200.0)
            for cname, sp_list in channel_speeds.items()
        }
        for v in enriched:
            v["is_spiking"] = v["speed_per_hr"] >= (3.0 * usual_map.get(v["channel_name"], 300.0)) and v["speed_per_hr"] >= 600

        for i in range(0, len(enriched), 100):
            sb.table("yt_videos").upsert(enriched[i : i + 100]).execute()

        print(f"[YT Pulse] Updated {len(enriched)} videos across {len(channels)} channels (API key: {'YES' if yt_key else 'NO - RSS Mode'}).")
        return enriched

    # ============================================================================
    # 4. WEB SPIDER + LASTMOD CHURN + GOOGLE TRENDS
    # ============================================================================

    async def discover_news_sitemap(client: httpx.AsyncClient, base: str) -> Optional[str]:
        try:
            r = await client.get(f"{base}/robots.txt", headers=HEADERS, timeout=10)
            if r.status_code == 200:
                candidates = []
                for line in r.text.splitlines():
                    if line.lower().startswith("sitemap:"):
                        sm = line.split(":", 1)[1].strip()
                        if any(k in sm.lower() for k in ("news", "today", "latest", "google-news")):
                            candidates.insert(0, sm)
                        else:
                            candidates.append(sm)
                if candidates:
                    return candidates[0]
        except Exception:
            pass
        return f"{base}/news-sitemap.xml"

    async def fetch_site_articles(client: httpx.AsyncClient, site: Dict[str, Any]) -> List[Dict[str, Any]]:
        articles: List[Dict[str, Any]] = []
        cutoff = now_utc() - timedelta(hours=24)

        sm_url = await discover_news_sitemap(client, site["base"])
        if sm_url:
            try:
                r = await client.get(sm_url, headers=HEADERS, timeout=12, follow_redirects=True)
                if r.status_code == 200 and "<url>" in r.text:
                    soup = BeautifulSoup(sanitize_xml(r.text), "xml")
                    for url_node in soup.find_all("url")[:40]:
                        loc = url_node.find("loc")
                        if not loc or not loc.text:
                            continue
                        link = loc.text.strip()
                        title_node = url_node.find("news:title") or url_node.find("title")
                        pub_node = url_node.find("news:publication_date") or url_node.find("lastmod")
                        mod_node = url_node.find("lastmod") or pub_node
                        title = title_node.text.strip() if title_node else ""
                        if not title:
                            continue
                        pub_dt = parse_iso_dt(pub_node.text if pub_node else None)
                        mod_dt = parse_iso_dt(mod_node.text if mod_node else None)
                        if pub_dt < cutoff and mod_dt < cutoff:
                            continue
                        articles.append({
                            "url_hash": url_hash(link),
                            "url": link,
                            "site_name": site["name"],
                            "domain": site["domain"],
                            "is_own": site["is_own"],
                            "title": title,
                            "published_at": pub_dt.isoformat(),
                            "lastmod_at": mod_dt.isoformat(),
                        })
            except Exception:
                pass

        if len(articles) < 5:
            q = urllib.parse.quote(f"site:{site['domain']} when:1d")
            gn_url = f"https://news.google.com/rss/search?q={q}&hl=hi&gl=IN&ceid=IN:hi"
            try:
                r = await client.get(gn_url, headers=HEADERS, timeout=12)
                if r.status_code == 200:
                    soup = BeautifulSoup(sanitize_xml(r.text), "xml")
                    for item in soup.find_all("item")[:25]:
                        title = item.find("title").text.strip() if item.find("title") else ""
                        link = item.find("link").text.strip() if item.find("link") else ""
                        if not title or not link:
                            continue
                        title = re.sub(r"\s+-\s+[^-]+$", "", title).strip()
                        articles.append({
                            "url_hash": url_hash(link),
                            "url": link,
                            "site_name": site["name"],
                            "domain": site["domain"],
                            "is_own": site["is_own"],
                            "title": title,
                            "published_at": now_utc().isoformat(),
                            "lastmod_at": now_utc().isoformat(),
                        })
            except Exception as e:
                print(f"[GNews RSS err] {site['name']}: {e}")

        return articles

    async def fetch_google_trends_india(client: httpx.AsyncClient) -> List[str]:
        try:
            r = await client.get("https://trends.google.com/trending/rss?geo=IN", headers=HEADERS, timeout=12)
            if r.status_code == 200:
                soup = BeautifulSoup(sanitize_xml(r.text), "xml")
                return [normalize_title(item.find("title").text) for item in soup.find_all("item") if item.find("title")]
        except Exception:
            pass
        return []

    async def run_web_spider(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
        results = await asyncio.gather(*(fetch_site_articles(client, s) for s in WEBSITES))
        flat = {a["url_hash"]: a for lst in results for a in lst}
        if not flat:
            return []

        existing = (
            sb.table("web_articles")
            .select("url_hash,title,lastmod_at,update_count,title_changes")
            .in_("url_hash", list(flat.keys()))
            .execute()
            .data or []
        )
        prev_map = {r["url_hash"]: r for r in existing}
        now_iso = now_utc().isoformat()

        records = []
        for h, art in flat.items():
            prev = prev_map.get(h)
            upd_cnt = prev["update_count"] if prev else 1
            title_chg = prev["title_changes"] if prev else 0
            if prev:
                if prev.get("lastmod_at") != art["lastmod_at"]:
                    upd_cnt += 1
                if prev.get("title") != art["title"]:
                    title_chg += 1
                    upd_cnt += 1
            art["update_count"] = upd_cnt
            art["title_changes"] = title_chg
            art["updated_at"] = now_iso
            records.append(art)

        for i in range(0, len(records), 100):
            sb.table("web_articles").upsert(records[i : i + 100]).execute()

        print(f"[Web Spider] Processed {len(records)} articles across {len(WEBSITES)} sites.")
        return records

    # ============================================================================
    # 5. ZERO-TOKEN TOPIC CLUSTERING
    # ============================================================================

    def cluster_and_score(
        web_articles: List[Dict[str, Any]],
        yt_videos: List[Dict[str, Any]],
        trends_norm: List[str],
        sb: Client,
    ) -> List[Dict[str, Any]]:
        clusters: List[Dict[str, Any]] = []

        def match_or_create(title: str, item_type: str, obj: Dict[str, Any]):
            norm = normalize_title(title)
            if len(norm) < 6:
                return
            best_c, best_score = None, 0
            for c in clusters:
                sc = fuzz.token_set_ratio(norm, c["norm"])
                if sc > best_score:
                    best_score, best_c = sc, c
            if best_c and best_score >= 62:
                c = best_c
            else:
                c = {
                    "cluster_key": make_cluster_key(norm),
                    "norm": norm,
                    "canonical_title": title,
                    "web_sites": set(),
                    "yt_channels": set(),
                    "max_yt_speed": 0.0,
                    "max_churn": 1,
                    "own_covered": False,
                    "own_url": None,
                    "top_competitor_site": None,
                    "top_competitor_url": None,
                    "yt_spiking": False,
                }
                clusters.append(c)

            if item_type == "web":
                if obj["is_own"]:
                    c["own_covered"] = True
                    c["own_url"] = obj["url"]
                else:
                    c["web_sites"].add(obj["site_name"])
                    if not c["top_competitor_url"] or obj.get("update_count", 1) > c["max_churn"]:
                        c["top_competitor_site"] = obj["site_name"]
                        c["top_competitor_url"] = obj["url"]
                    c["max_churn"] = max(c["max_churn"], obj.get("update_count", 1))
            else:
                if obj["is_own"]:
                    c["own_covered"] = True
                else:
                    c["yt_channels"].add(obj["channel_name"])
                    if obj.get("speed_per_hr", 0) > c["max_yt_speed"]:
                        c["max_yt_speed"] = obj["speed_per_hr"]
                        if not c["top_competitor_url"]:
                            c["top_competitor_site"] = obj["channel_name"]
                            c["top_competitor_url"] = obj["url"]
                    if obj.get("is_spiking"):
                        c["yt_spiking"] = True

        for a in web_articles:
            match_or_create(a["title"], "web", a)
        for v in yt_videos:
            match_or_create(v["title"], "yt", v)

        now_iso = now_utc().isoformat()
        db_rows = []
        for c in clusters:
            w_cnt, y_cnt = len(c["web_sites"]), len(c["yt_channels"])
            in_trends = any(fuzz.token_set_ratio(c["norm"], t) >= 65 for t in trends_norm)

            if (w_cnt >= 3) or (w_cnt >= 2 and (c["yt_spiking"] or in_trends)) or (y_cnt >= 2 and c["yt_spiking"]):
                verdict = "BREAK_NOW"
            elif (w_cnt >= 2) or (c["max_churn"] >= 2) or (in_trends and (w_cnt >= 1 or y_cnt >= 1)):
                verdict = "ANGLE"
            else:
                verdict = "SKIP"

            if verdict == "SKIP" and (w_cnt + y_cnt) < 1:
                continue

            db_rows.append({
                "cluster_key": c["cluster_key"],
                "canonical_title": c["canonical_title"],
                "action_verdict": verdict,
                "web_count": w_cnt,
                "yt_count": y_cnt,
                "max_yt_speed": round(c["max_yt_speed"], 1),
                "max_churn": c["max_churn"],
                "trends_heat": in_trends,
                "own_covered": c["own_covered"],
                "own_url": c["own_url"],
                "top_competitor_site": c["top_competitor_site"],
                "top_competitor_url": c["top_competitor_url"],
                "updated_at": now_iso,
            })

        db_rows.sort(key=lambda x: (x["action_verdict"] == "BREAK_NOW", x["web_count"] + x["yt_count"], x["max_yt_speed"]), reverse=True)
        top_rows = db_rows[:80]
        if top_rows:
            sb.table("topic_clusters").upsert(top_rows).execute()
        print(f"[Clusters] Saved {len(top_rows)} clusters.")
        return top_rows

    # ============================================================================
    # 6. OPTIONAL TRIGGER-BASED SERPAPI INTEL (HARD-CAPPED AT 8 CALLS/DAY)
    # ============================================================================

    async def run_serp_intel(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        serp_key = os.getenv("SERPAPI_KEY", "").strip()
        if not serp_key:
            return {}

        status_row = sb.table("system_status").select("*").eq("id", 1).execute().data[0]
        today_str = now_utc().date().isoformat()
        used_today = status_row.get("serp_calls_today", 0) if status_row.get("last_serp_date") == today_str else 0
        if used_today >= SERP_DAILY_CAP:
            return {}

        p1_candidates = [c for c in clusters if c["action_verdict"] == "BREAK_NOW"]
        if not p1_candidates:
            return {}

        existing_keys = {
            r["cluster_key"]
            for r in (
                sb.table("serp_intel")
                .select("cluster_key")
                .in_("cluster_key", [c["cluster_key"] for c in p1_candidates])
                .execute()
                .data or []
            )
        }

        intel_map: Dict[str, Dict[str, Any]] = {}
        for c in p1_candidates:
            if used_today >= SERP_DAILY_CAP:
                break
            if c["cluster_key"] in existing_keys:
                continue

            query = build_clean_serp_query(c["canonical_title"])
            try:
                r = await client.get(
                    "https://serpapi.com/search.json",
                    params={"engine": "google", "q": query, "gl": "in", "hl": "hi", "location": SERP_LOCATION, "api_key": serp_key},
                    timeout=18,
                )
                if r.status_code != 200:
                    continue
                data = r.json()
                used_today += 1

                top_stories = [
                    {"pos": idx, "source": ts.get("source", ""), "title": ts.get("title", ""), "link": ts.get("link", ""), "date": ts.get("date", "")}
                    for idx, ts in enumerate((data.get("top_stories") or [])[:5], 1)
                ]
                own_in_ts = bool(OWN_DOMAIN) and any(OWN_DOMAIN in (ts.get("link", "")).lower() for ts in top_stories)
                aio = data.get("ai_overview") or {}
                aio_sources = [
                    {"title": ref.get("title", ""), "link": ref.get("link", ""), "source": ref.get("source", "")}
                    for ref in (aio.get("references") or [])[:6]
                ]
                own_in_aio = bool(OWN_DOMAIN) and any(OWN_DOMAIN in (s.get("link", "")).lower() for s in aio_sources)
                paa_qs = [q.get("question", "") for q in (data.get("related_questions") or [])[:4] if q.get("question")]

                record = {
                    "cluster_key": c["cluster_key"],
                    "query": query,
                    "topic_title": c["canonical_title"],
                    "top_stories": top_stories,
                    "ai_overview_present": bool(aio),
                    "ai_overview_sources": aio_sources,
                    "paa_questions": paa_qs,
                    "own_in_top_stories": own_in_ts,
                    "own_in_aio": own_in_aio,
                    "created_at": now_utc().isoformat(),
                }
                sb.table("serp_intel").upsert(record).execute()
                intel_map[c["cluster_key"]] = record
            except Exception as e:
                print(f"[SerpApi err] {query}: {e}")

        sb.table("system_status").update({"serp_calls_today": used_today, "last_serp_date": today_str}).eq("id", 1).execute()
        return intel_map

    # ============================================================================
    # 7. 10-POINT CODE + TECHNICAL + CONTENT X-RAY ENGINE
    # ============================================================================

    async def xray_single_url(client: httpx.AsyncClient, url: str, psi_key: str = "") -> Dict[str, Any]:
        metrics = {
            "max_image_preview": False,
            "og_image_large": False,
            "news_article_schema": False,
            "faq_or_video_schema": False,
            "lcp_sec": None,
            "word_count": 0,
            "h2_count": 0,
            "aeo_lead_ok": False,
            "has_highlights_or_table": False,
            "has_official_citation": False,
            "score": 0,
        }
        if not url or "news.google.com" in url or "youtube.com" in url:
            return metrics

        try:
            r = await client.get(url, headers=HEADERS, timeout=12, follow_redirects=True)
            if r.status_code != 200:
                return metrics
            soup = BeautifulSoup(r.text, "lxml")

            robots_meta = " ".join(m.get("content", "") for m in soup.find_all("meta", attrs={"name": re.compile("robots", re.I)}))
            metrics["max_image_preview"] = "max-image-preview:large" in robots_meta.lower()

            og_img = soup.find("meta", property="og:image")
            og_w = soup.find("meta", property="og:image:width")
            if og_img and og_img.get("content"):
                w_val = int(og_w["content"]) if (og_w and og_w.get("content", "").isdigit()) else 1200
                metrics["og_image_large"] = w_val >= 1200

            joined_ld = " ".join(s.string or "" for s in soup.find_all("script", type="application/ld+json"))
            metrics["news_article_schema"] = "NewsArticle" in joined_ld and "datePublished" in joined_ld
            metrics["faq_or_video_schema"] = ("FAQPage" in joined_ld) or ("VideoObject" in joined_ld)

            article_body = soup.find("article") or soup.find("main") or soup.body
            if article_body:
                paras = [p.get_text(" ", strip=True) for p in article_body.find_all("p") if len(p.get_text(strip=True)) > 25]
                metrics["word_count"] = len(" ".join(paras).split())
                metrics["h2_count"] = len(article_body.find_all(["h2", "h3"]))
                if paras:
                    metrics["aeo_lead_ok"] = 25 <= len(paras[0].split()) <= 75
                metrics["has_highlights_or_table"] = bool(article_body.find("table")) or len(article_body.find_all("li")) >= 3
                links = [a.get("href", "") for a in article_body.find_all("a", href=True)]
                metrics["has_official_citation"] = any(any(od in lk for od in OFFICIAL_DOMAINS) for lk in links)

            if psi_key:
                try:
                    pr = await client.get(
                        "https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
                        params={"url": url, "strategy": "mobile", "category": "performance", "key": psi_key},
                        timeout=20,
                    )
                    lcp_ms = pr.json().get("lighthouseResult", {}).get("audits", {}).get("largest-contentful-paint", {}).get("numericValue")
                    if lcp_ms:
                        metrics["lcp_sec"] = round(lcp_ms / 1000.0, 2)
                except Exception:
                    pass

            metrics["score"] = (
                (12 if metrics["max_image_preview"] else 0)
                + (12 if metrics["og_image_large"] else 0)
                + (12 if metrics["news_article_schema"] else 0)
                + (8 if metrics["faq_or_video_schema"] else 0)
                + (10 if (metrics["lcp_sec"] is None or metrics["lcp_sec"] <= 2.5) else 0)
                + (12 if metrics["word_count"] >= 350 else (6 if metrics["word_count"] >= 200 else 0))
                + (10 if metrics["h2_count"] >= 2 else 0)
                + (8 if metrics["aeo_lead_ok"] else 0)
                + (8 if metrics["has_highlights_or_table"] else 0)
                + (8 if metrics["has_official_citation"] else 0)
            )
        except Exception as e:
            print(f"[X-Ray err] {url}: {e}")
        return metrics

    async def run_xray_on_top_clusters(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]], psi_key: str):
        targets = [c for c in clusters if c["action_verdict"] in ("BREAK_NOW", "ANGLE") and c.get("top_competitor_url")][:5]
        for c in targets:
            comp_m = await xray_single_url(client, c["top_competitor_url"], psi_key)
            own_m = await xray_single_url(client, c["own_url"], psi_key) if c.get("own_url") else {}

            gaps = []
            if not c.get("own_url"):
                gaps.append(f"MISSING STORY: {c['top_competitor_site']} ne cover kar liya hai, {OWN_SITE_NAME} par abhi nahi hai.")
            else:
                if comp_m["max_image_preview"] and not own_m.get("max_image_preview"):
                    gaps.append("CODE GAP: max-image-preview:large meta tag missing hai.")
                if comp_m["news_article_schema"] and not own_m.get("news_article_schema"):
                    gaps.append("SCHEMA GAP: Valid NewsArticle JSON-LD missing hai.")
                if comp_m["faq_or_video_schema"] and not own_m.get("faq_or_video_schema"):
                    gaps.append("AEO/VIDEO GAP: Competitor ke paas FAQPage/VideoObject schema hai.")
                if comp_m["word_count"] > own_m.get("word_count", 0) + 120:
                    gaps.append(f"DEPTH GAP: Competitor {comp_m['word_count']} words vs Own {own_m.get('word_count', 0)} words.")
                if comp_m["h2_count"] > own_m.get("h2_count", 0):
                    gaps.append(f"STRUCTURE GAP: Competitor mein {comp_m['h2_count']} H2/H3 headings hain vs Own {own_m.get('h2_count', 0)}.")
                if comp_m["has_highlights_or_table"] and not own_m.get("has_highlights_or_table"):
                    gaps.append("AEO GAP: Bullet Highlights ya HTML Table add karein.")
                if own_m.get("lcp_sec") and own_m["lcp_sec"] > 2.5:
                    gaps.append(f"SPEED GAP: Mobile LCP {own_m['lcp_sec']}s (> 2.5s threshold).")

            sb.table("xray_reports").insert({
                "cluster_key": c["cluster_key"],
                "topic_title": c["canonical_title"],
                "competitor_site": c["top_competitor_site"] or "Competitor",
                "competitor_url": c["top_competitor_url"],
                "own_url": c.get("own_url"),
                "comp_score": comp_m["score"],
                "own_score": own_m.get("score", 0),
                "comp_metrics": comp_m,
                "own_metrics": own_m,
                "gaps": gaps,
            }).execute()

    # ============================================================================
    # 8. OPTIONAL TELEGRAM P1 ALERTS
    # ============================================================================

    async def send_telegram_p1_alerts(
        client: httpx.AsyncClient,
        sb: Client,
        clusters: List[Dict[str, Any]],
        serp_map: Dict[str, Dict[str, Any]],
    ):
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        if not token or not chat_id:
            return

        status_row = sb.table("system_status").select("*").eq("id", 1).execute().data[0]
        today_str = now_utc().date().isoformat()
        sent_today = status_row["alerts_sent_today"] if status_row.get("last_alert_date") == today_str else 0
        if sent_today >= 10:
            return

        existing_alerted = {
            r["cluster_key"]: r.get("alerted_at")
            for r in (
                sb.table("topic_clusters")
                .select("cluster_key,alerted_at")
                .in_("cluster_key", [c["cluster_key"] for c in clusters])
                .execute()
                .data or []
            )
        }

        for c in clusters:
            if sent_today >= 10:
                break
            if c["action_verdict"] != "BREAK_NOW" or c["own_covered"]:
                continue
            if existing_alerted.get(c["cluster_key"]):
                continue

            serp = serp_map.get(c["cluster_key"])
            serp_block = ""
            if serp:
                ts1 = serp["top_stories"][0]["source"] if serp.get("top_stories") else "None"
                paa_lines = "\n".join(f"• {q}" for q in (serp.get("paa_questions") or [])[:2])
                serp_block = f"\n🏆 <b>Google Top Story #1:</b> {ts1}"
                if paa_lines:
                    serp_block += f"\n❓ <b>Add these FAQs (PAA):</b>\n{paa_lines}"

            wa_text = urllib.parse.quote(f"🔥 BREAKING GAP: {c['canonical_title']}\nRef: {c['top_competitor_url'] or ''}")
            msg = (
                f"🚨 <b>P1 BREAKING GAP (NOT ON {OWN_SITE_NAME.upper()})</b>\n\n"
                f"<b>{c['canonical_title']}</b>\n\n"
                f"🌐 Competitors Web: <b>{c['web_count']} sites</b> | 🔁 Churn: <b>{c['max_churn']}x</b>\n"
                f"▶️ YouTube: <b>{c['yt_count']} ch</b> | ⚡ Speed: <b>{int(c['max_yt_speed'])}/hr</b>\n"
                f"📈 Google Trends: <b>{'YES' if c['trends_heat'] else 'No'}</b>"
                f"{serp_block}\n\n"
                f"🔗 <a href=\"{c['top_competitor_url']}\">Competitor Reference ({c['top_competitor_site']})</a>\n"
                f"📲 <a href=\"https://wa.me/?text={wa_text}\">1-Click Forward to WhatsApp</a>"
            )
            try:
                r = await client.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": msg, "parse_mode": "HTML", "disable_web_page_preview": True},
                    timeout=10,
                )
                if r.status_code == 200:
                    sent_today += 1
                    sb.table("topic_clusters").update({"alerted_at": now_utc().isoformat()}).eq("cluster_key", c["cluster_key"]).execute()
            except Exception as e:
                print(f"[Telegram err]: {e}")

        sb.table("system_status").update({
            "last_run_at": now_utc().isoformat(),
            "alerts_sent_today": sent_today,
            "last_alert_date": today_str,
        }).eq("id", 1).execute()

    # ============================================================================
    # 9. MAIN ENTRYPOINT
    # ============================================================================

    async def main():
        sb_url = os.environ["SUPABASE_URL"]
        sb_key = os.environ["SUPABASE_SERVICE_KEY"]
        yt_key = os.getenv("YOUTUBE_API_KEY", "").strip()
        psi_key = os.getenv("PSI_API_KEY", "").strip()

        sb = create_client(sb_url, sb_key)

        async with httpx.AsyncClient(http2=True) as client:
            yt_videos, web_articles, trends_norm = await asyncio.gather(
                run_youtube_pulse(client, sb, yt_key),
                run_web_spider(client, sb),
                fetch_google_trends_india(client),
            )
            clusters = cluster_and_score(web_articles, yt_videos, trends_norm, sb)
            serp_map = await run_serp_intel(client, sb, clusters)
            await run_xray_on_top_clusters(client, sb, clusters, psi_key)
            await send_telegram_p1_alerts(client, sb, clusters, serp_map)

        sb.table("system_status").update({
            "last_run_at": now_utc().isoformat(),
            "web_count_48h": len(web_articles),
            "yt_count_48h": len(yt_videos),
        }).eq("id", 1).execute()

        if now_utc().hour == 18 and now_utc().minute < 20:
            try:
                sb.rpc("cleanup_old_data").execute()
                print("[Cleanup] 14-day auto-prune complete.")
            except Exception as e:
                print(f"[Cleanup warn]: {e}")

        print("[DONE] Media Pulse cycle complete.")

    if __name__ == "__main__":
        asyncio.run(main())
