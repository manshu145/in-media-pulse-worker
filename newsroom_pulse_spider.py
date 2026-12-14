"""
India Media Pulse V8.4 — Precision-Hardened Real-Time Newsroom OS
Fixes in V8.4:
1. Clean SerpApi Query Builder: Strips leading 'Live:'/'Breaking:' prefixes & extracts entity clause outside quotes so queries never collapse to 'Live' or wrong-topic PAA; removes raw '[Search]' prefix.
2. HTML Unescape + Tag-Slug Rejection: html.unescape() across all feeds/tweets/YouTube + rejects junk sitemap tag/category slugs (/tag/, /topic/, short lowercase slugs).
3. Cross-Script Hindi <-> English Clustering: Phonetic Devanagari->Latin transliteration + news-entity mapping merges Hindi & English coverage into 1 cluster and fixes false 'Not Covered' flags.
4. 12h Topic-Level Deduplication in Story Desk: Deduplicates input signals & checks 12h active/skipped picks by URL + topic similarity so 1 story = 1 master card (zero duplicate cards, permanent skip).
5. Strict Devanagari Hindi SEO Headlines: Prompt + post-LLM Devanagari ratio guard eliminates English keyword-soup in SEO H1.
6. Precision Category Rules + Post-Validator: Eliminates UP Election/Jobs/Entertainment/CG/MP misclassifications.
"""

import asyncio
import base64
import hashlib
import html as html_lib
import json
import os
import re
import statistics
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional, Set, Tuple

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
   {"name": "India Today", "domain": "indiatoday.in", "base": "https://www.indiatoday.in", "is_own": False,
    "feeds": ["https://www.indiatoday.in/rss/home", "https://www.indiatoday.in/rss/1206578", "https://www.indiatoday.in/news-sitemap.xml"]},
   {"name": "Times of India", "domain": "timesofindia.indiatimes.com", "base": "https://timesofindia.indiatimes.com", "is_own": False,
    "feeds": ["https://timesofindia.indiatimes.com/rssfeedstopstories.cms", "https://timesofindia.indiatimes.com/rssfeeds/-2128936835.cms"]},
   {"name": "India TV", "domain": "indiatv.in", "base": "https://www.indiatv.in", "is_own": False,
    "feeds": ["https://www.indiatv.in/rssnews/topstory.xml", "https://www.indiatv.in/news-sitemap.xml"]},
   {"name": "Aaj Tak", "domain": "aajtak.in", "base": "https://www.aajtak.in", "is_own": False,
    "feeds": ["https://www.aajtak.in/rssfeeds/?id=home", "https://www.aajtak.in/sitemap-news.xml", "https://www.aajtak.in/news-sitemap.xml"]},
   {"name": "Navbharat Times", "domain": "navbharattimes.indiatimes.com", "base": "https://navbharattimes.indiatimes.com", "is_own": False,
    "feeds": ["https://navbharattimes.indiatimes.com/rssfeedstopstories.cms", "https://navbharattimes.indiatimes.com/rssfeedsdefault.cms"]},
   {"name": "NDTV India", "domain": "ndtv.in", "base": "https://ndtv.in", "is_own": False,
    "feeds": ["https://feeds.feedburner.com/ndtvkhabar-latest", "https://ndtv.in/sitemap-news.xml"]},
   {"name": "Live Hindustan", "domain": "livehindustan.com", "base": "https://www.livehindustan.com", "is_own": False,
    "feeds": ["https://www.livehindustan.com/rss/national.xml", "https://www.livehindustan.com/news-sitemap.xml"]},
   {"name": "ABP News", "domain": "abplive.com", "base": "https://www.abplive.com", "is_own": False,
    "feeds": ["https://www.abplive.com/home/feed", "https://www.abplive.com/news-sitemap.xml"]},
   {"name": "Amar Ujala", "domain": "amarujala.com", "base": "https://www.amarujala.com", "is_own": False,
    "feeds": ["https://www.amarujala.com/rss/breaking-news.xml", "https://www.amarujala.com/news-sitemap.xml"]},
   {"name": "News18 Hindi", "domain": "hindi.news18.com", "base": "https://hindi.news18.com", "is_own": False,
    "feeds": ["https://hindi.news18.com/commonfeeds/v1/hin/rss/nation.xml", "https://hindi.news18.com/news-sitemap.xml"]},
   {"name": "Indian Express", "domain": "indianexpress.com", "base": "https://indianexpress.com", "is_own": False,
    "feeds": ["https://indianexpress.com/feed/", "https://indianexpress.com/news-sitemap.xml"]},
   {"name": "Patrika", "domain": "patrika.com", "base": "https://www.patrika.com", "is_own": False,
    "feeds": ["https://www.patrika.com/rss/national-news.xml", "https://www.patrika.com/news-sitemap.xml"]},
   {"name": "Zee News", "domain": "zeenews.india.com", "base": "https://zeenews.india.com", "is_own": False,
    "feeds": ["https://zeenews.india.com/hindi/rss.xml", "https://zeenews.india.com/hindi/news-sitemap.xml"]},
]
if OWN_DOMAIN:
   WEBSITES.insert(0, {
       "name": OWN_SITE_NAME, "domain": OWN_DOMAIN, "base": f"https://{OWN_DOMAIN}", "is_own": True,
       "feeds": [
           f"https://{OWN_DOMAIN}/sitemap/sitemap-google-news.xml",
           f"https://{OWN_DOMAIN}/news-sitemap.xml",
           f"https://{OWN_DOMAIN}/sitemap-news.xml",
           f"https://{OWN_DOMAIN}/sitemap.xml",
           f"https://{OWN_DOMAIN}/feed",
       ],
   })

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

# Isolated Apify X Pods — Official Wire strictly capped at 12 slots so Thinkers & Parties get full 30 slots!
X_OFFICIAL_WIRE_HANDLES = [
   "CMOfficeUP", "UPGovt", "myogiadityanath", "UPPolice",
   "CMMadhyaPradesh", "DrMohanYadav51", "ChhattisgarhCMO", "DPRChhattisgarh",
   "ANI", "PTI_News", "PIB_India", "ECISVEEP",
]

X_PARTIES_THINKERS_HANDLES = [
   # Major Political Parties & Top Leaders (BJP, SP, INC, TMC, AAP, RJD, BSP)
   "BJP4India", "BJP4UP", "INCIndia", "RahulGandhi", "priyankagandhi",
   "samajwadiparty", "yadavakhilesh", "AITCofficial", "MamataOfficial",
   "AamAadmiParty", "ArvindKejriwal", "RJDforIndia", "yadavtejashwi", "Mayawati",
   # Ground Reporters, Analysts & Political Voices (Left + Right + Center)
   "ajeetbharti", "ranvijaylive", "SachinGuptaUP", "askrajeshsahu",
   "ShubhamShuklaMP", "NewsArenaIndia", "TrueStoryUP", "vijaytrivedi1",
   "SameerChaugule", "LutyensMedia", "AadeshRawal", "upadhyayabhii",
   "MeghUpdates",
   # Viral Opinion, Thinkers & Satirists (Angle Goldmine)
   "GabbbarSingh", "Being_Humor", "coolfunnytshirt", "theskindoctor13",
   "GaurangBhardwa1", "rishibagree", "desimojito", "AMIT_GUJJU",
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
   "कहा", "बोले", "दिया", "किया", "हुआ", "हुई", "करने", "वाले", "नहीं", "जानें", "देखें", "बड़ी", "खबर",
   "the", "in", "on", "of", "to", "for", "and", "with", "at", "by", "from", "is", "are", "was", "were",
   "has", "have", "had", "after", "over", "into", "says", "said", "will", "amid", "as", "its", "their",
   "news", "live", "updates", "update", "breaking", "latest", "hindi", "today", "video", "viral", "watch",
   "ki", "ke", "ka", "ko", "mein", "me", "se", "par", "hai", "hain", "ne", "aur", "bhi", "kaha", "bole",
   "diya", "kiya", "hua", "hui", "nahi", "janen", "dekhen", "badi", "khabar", "aaj", "bharat", "india",
}

JUNK_URL_PATH_RE = re.compile(
   r"/(?:tag|tags|topic|topics|category|categories|author|authors|search|archive|web-stories|photogallery|videos|live-tv)(?:/|$)",
   re.I,
)

LEADING_NOISE_RE = re.compile(
   r"^(?:(?:big\s+)?breaking(?:\s+news)?|live(?:\s+updates?)?|watch|video|exclusive|update|updates|just\s+in|"
   r"ब्रेकिंग(?:\s+न्यूज़)?|लाइव(?:\s+अपडेट्स?)?|देखें|वीडियो|एक्सक्लूसिव)\s*[:|\-–—]+\s*",
   re.I,
)

TREND_NOISE_RE = re.compile(
   r"\b(barcelona|real madrid|man city|man utd|manchester|chelsea|arsenal|liverpool|tottenham|"
   r"al-nassr|al-hilal|al-shabab|al-ittihad|malaga|dortmund|bayern|juventus|inter milan|ac milan|"
   r"psg|la liga|premier league|bundesliga|serie a|champions league|efl|qpr|watford|nba|nfl|nhl|mlb)\b",
   re.I,
)

CRICKET_TREND_RE = re.compile(
   r"\b(cricket|cricbuzz|espncricinfo|icc|ipl|bcci|kohli|rohit|bumrah|shubman|kuldeep|pant|"
   r"hardik|suryakumar|dhoni|sri lanka|australia|england|pakistan|scorecard|live score|t20|odi|test match|विराट|रोहित|क्रिकेट|श्रीलंका)\b",
   re.I,
)

GEMINI_PREFERRED = [
   "gemini-3.8-flash",
   "gemini-3.6-flash",
   "gemini-3.5-flash-lite",
   "gemini-3.1-flash-lite",
   "gemini-3-flash-preview",
]
GROQ_PREFERRED = [
   "openai/gpt-oss-120b",
   "qwen/qwen3.8-27b",
   "openai/gpt-oss-20b",
]
GEMINI_LIVE_MODELS: List[str] = list(GEMINI_PREFERRED)
GROQ_LIVE_MODELS: List[str] = list(GROQ_PREFERRED)

# ============================================================================
# 2. HELPERS, CROSS-SCRIPT TRANSLITERATOR, QUERY CLEANER & CATEGORY GUARD
# ============================================================================

_DEV_CONSONANTS = {
   "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
   "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
   "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
   "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
   "प": "p", "फ": "f", "ब": "b", "भ": "bh", "म": "m",
   "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
   "ष": "sh", "स": "s", "ह": "h", "क़": "q", "ख़": "kh",
   "ग़": "g", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f",
}
_DEV_VOWELS = {
   "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u",
   "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e",
}
_DEV_MATRAS = {
   "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri",
   "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e",
}
_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# High-frequency Hindi -> English news term map for cross-script clustering
_HI_EN_SYNONYMS = {
   "koyla": "coal", "koyala": "coal", "khadan": "mine", "khan": "mine",
   "visfot": "blast", "dhamaka": "blast", "dhas": "collapse",
   "kaptan": "captain", "shatak": "century", "chauk": "four", "chhakka": "six",
   "suprim": "supreme", "kort": "court", "nyayalay": "court",
   "chunav": "election", "matdan": "voting", "vidhansabha": "assembly", "loksabha": "parliament",
   "bharti": "vacancy", "naukri": "job", "pariksha": "exam", "yojana": "scheme",
   "maut": "death", "hatya": "murder", "hadsa": "accident", "giraftar": "arrest",
   "sarkar": "govt", "mantri": "minister", "mukhyamantri": "cm", "pradhanmantri": "pm",
   "bhajpa": "bjp", "kangres": "congress", "sapa": "sp", "baspa": "bsp",
   "dilli": "delhi", "lakhnau": "lucknow", "madhyapradesh": "mp", "chhattisgadh": "cg", "chhattisgarh": "cg",
   "uttarpradesh": "up", "rajasthan": "rajasthan", "bangal": "bengal", "pashchim": "west",
   "suryavanshi": "sooryavanshi", "sooryavanshi": "sooryavanshi",
   "indigo": "indigo", "ucc": "ucc", "yusisi": "ucc", "parisimn": "delimitation", "parisiman": "delimitation",
   "asansol": "asansol", "aasanasol": "asansol", "aansol": "asansol",
   "rahul": "rahul", "kl": "kl", "vaibhav": "vaibhav", "vaibhv": "vaibhav",
   "jinnah": "jinnah", "jinna": "jinnah", "agra": "agra", "aagra": "agra",
   "sanjay": "sanjay", "nishad": "nishad", "manjrekar": "manjrekar", "gambhir": "gambhir",
}

def clean_text(text: str) -> str:
   if not text:
       return ""
   t = html_lib.unescape(str(text))
   t = re.sub(r"<[^>]+>", " ", t)
   return re.sub(r"\s+", " ", t).strip()

def devanagari_to_latin(text: str) -> str:
   """Fast zero-dependency phonetic Devanagari -> Latin transliterator for cross-script matching."""
   t = clean_text(text).translate(_DEV_DIGITS).lower()
   out: List[str] = []
   n = len(t)
   i = 0
   while i < n:
       ch = t[i]
       if ch in _DEV_CONSONANTS:
           out.append(_DEV_CONSONANTS[ch])
           nxt = t[i + 1] if i + 1 < n else ""
           if nxt == "्":  # halant suppresses inherent 'a'
               i += 2
               continue
           elif nxt in _DEV_MATRAS:
               out.append(_DEV_MATRAS[nxt])
               i += 2
               continue
           else:
               # Add inherent 'a' except at word end
               if nxt and not nxt.isspace() and nxt not in ".,:;!?|-–—/()[]'\"":
                   out.append("a")
               i += 1
               continue
       elif ch in _DEV_VOWELS:
           out.append(_DEV_VOWELS[ch])
       elif ch in ("ं", "ँ"):
           out.append("n")
       elif ch == "ः":
           out.append("h")
       elif ch == "़":
           pass
       elif ord(ch) < 128:
           out.append(ch)
       else:
           out.append(" ")
       i += 1
   return "".join(out)

def devanagari_ratio(text: str) -> float:
   letters = [ch for ch in (text or "") if ch.isalpha()]
   if not letters:
       return 0.0
   dev = sum(1 for ch in letters if 0x0900 <= ord(ch) <= 0x097F)
   return dev / len(letters)

def normalize_title(title: str) -> str:
   t = re.sub(r"[^\w\s\u0900-\u097F]", " ", clean_text(title).lower())
   return " ".join([w for w in t.split() if len(w) > 2 and w not in STOPWORDS][:14])

def normalize_latin(title: str) -> str:
   lat = devanagari_to_latin(title)
   lat = re.sub(r"[^a-z0-9\s]", " ", lat)
   tokens = []
   for w in lat.split():
       if len(w) <= 1 or w in STOPWORDS:
           continue
       w = _HI_EN_SYNONYMS.get(w, w)
       if w not in STOPWORDS:
           tokens.append(w)
   return " ".join(tokens[:14])

def topics_match(norm_a: str, lat_a: str, norm_b: str, lat_b: str, threshold: int = 62) -> bool:
   if norm_a and norm_b and fuzz.token_set_ratio(norm_a, norm_b) >= threshold:
       return True
   if lat_a and lat_b:
       if fuzz.token_set_ratio(lat_a, lat_b) >= threshold:
           return True
       toks_a = {w for w in lat_a.split() if len(w) >= 4}
       toks_b = {w for w in lat_b.split() if len(w) >= 4}
       if toks_a and toks_b:
           shared = toks_a & toks_b
           if len(shared) >= 3 or (len(shared) >= 2 and (len(shared) / min(len(toks_a), len(toks_b))) >= 0.45):
               return True
   return False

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

def is_hindi_or_english_text(text: str) -> bool:
   if not text:
       return False
   allowed = sum(1 for ch in text if ord(ch) < 128 or (0x0900 <= ord(ch) <= 0x097F) or ch.isspace())
   return (allowed / max(1, len(text))) >= 0.85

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

def is_valid_headline(title: str, url: str = "") -> bool:
   t = clean_text(title)
   if len(t) < 18 or len(t.split()) < 4:
       return False
   low = t.lower()
   if low.startswith(("www.", "http://", "https://")) or re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,6}", low):
       return False
   # Reject junk sitemap tag/topic/category URLs
   if url and JUNK_URL_PATH_RE.search(url):
       return False
   # Reject short all-lowercase ASCII slug-like titles (e.g., "airport authority of india aai", "bihar election news")
   words = t.split()
   if t.isascii() and t == low and len(words) <= 6:
       return False
   if len(words) <= 4 and re.search(r"\b(news|updates|live|hindi|today|latest)\b$", low):
       return False
   return True

def build_clean_query(title: str) -> str:
   """Entity-preserving search query builder: never collapses to 'Live' or drops names after quotes."""
   t = clean_text(title)
   if not t:
       return ""
   # 1. Strip leading 'Live:', 'Breaking:', 'Watch:' prefixes (NEVER delete text after them!)
   t = LEADING_NOISE_RE.sub("", t).strip()
   # 2. Strip trailing publisher/section suffix after ' | ' or ' - ' near the end
   t = re.sub(r"\s+(?:\||–|—|-)\s+[^|–—-]{2,35}$", "", t).strip()
   # 3. If headline starts with a quote ("...", '...'), prioritize the entity clause AFTER the quote!
   q_match = re.match(r"^['\"‘“]([^'\"’”]{6,120})['\"’”][,\s:\-–—]+(.+)$", t)
   if q_match:
       quoted_part, entity_part = q_match.group(1).strip(), q_match.group(2).strip()
       if len(entity_part.split()) >= 3:
           t = f"{entity_part} {quoted_part}"
   # 4. Strip quotes & excess punctuation, keep meaningful tokens
   t = re.sub(r"['\"‘’“”?!,()\[\]{}|:–—]+", " ", t)
   words = [w for w in t.split() if len(w) > 1 and w.lower() not in {"live", "breaking", "watch", "video", "exclusive", "updates", "update", "news"}]
   q = " ".join(words[:8]).strip()
   if len(q) < 6 or len(q.split()) < 2:
       return ""
   return q

def refine_category(title: str, ai_cat: str) -> str:
   """Deterministic post-validator to fix obvious LLM misclassifications."""
   cat = ai_cat if ai_cat in CATEGORIES else "National"
   low = clean_text(title).lower()

   # Jobs & Schemes guard
   if re.search(r"\b(vacancy|vacancies|recruitment|sarkari naukri|admit card|bharti|sainik school|8th pay|da hike|ladli behna|pm kisan|mandi vacancy)\b|भर्ती|वैकेंसी|सरकारी नौकरी|एडमिट कार्ड|आठवां वेतन|लाडली बहना|योजना|रिक्तियां", low):
       return "Jobs & Schemes"

   # Entertainment guard
   if re.search(r"\b(koffee with karan|bollywood|bigg boss|box office|ott release|disha patani|salman khan|shah rukh|ranbir|alia bhatt|web series|actress|actor)\b|बॉलीवुड|कॉफी विद करण|बिग बॉस|अभिनेत्री|अभिनेता|बॉक्स ऑफिस|फिल्म रिव्यू", low):
       return "Entertainment"

   # CG guard
   if re.search(r"\b(chhattisgarh|raipur|bilaspur|durg|bhilai|bastar|korba|rajim|sakti|jagdalpur|vishnu deo sai)\b|छत्तीसगढ़|रायपुर|बिलासपुर|दुर्ग|भिलाई|बस्तर|कोरबा|राजिम|सक्ती|जगदलपुर|विष्णु देव साय", low):
       return "CG"

   # MP guard
   if re.search(r"\b(madhya pradesh|bhopal|indore|gwalior|jabalpur|ujjain|rewa|sagar|mohan yadav|shivraj singh)\b|मध्य प्रदेश|भोपाल|इंदौर|ग्वालियर|जबलपुर|उज्जैन|रीवा|सागर|मोहन यादव", low):
       return "MP"

   # Prevent non-UP state politics (Punjab/Rajasthan/Bengal/Bihar) from leaking into UP Election
   if cat == "UP Election":
       has_up = bool(re.search(r"\b(up|uttar pradesh|yogi|akhilesh|mayawati|lucknow|agra|varanasi|ayodhya|kanpur|noida|prayagraj|gorakhpur|nishad|samajwadi)\b|यूपी|उत्तर प्रदेश|योगी|अखिलेश|मायावती|लखनऊ|आगरा|वाराणसी|अयोध्या|कानपुर|प्रयागराज|गोरखपुर|निषाद|सपा", low))
       has_other_state = bool(re.search(r"\b(punjab|akali dal|rajasthan|jaipur|bengal|kolkata|mamata|asansol|bihar|patna|nitish|tejashwi|kerala|tamil nadu|maharashtra|mumbai|karnataka|gujarat)\b|पंजाब|अकाली दल|राजस्थान|जयपुर|बंगाल|कोलकाता|ममता|आसनसोल|बिहार|पटना|नीतीश|तेजस्वी|महाराष्ट्र", low))
       if has_other_state and not has_up:
           return "National"

   return cat

def make_key(text: str) -> str:
   return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]

def safe_upsert(sb: Client, table: str, rows: List[Dict[str, Any]], strip_v6_cols: Tuple[str, ...] = ("category", "lifecycle_state", "desk_status", "ai_package", "ai_kit", "ai_rescue")):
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

def purge_stale_tables(sb: Client):
   now = now_utc()
   cleanups = [
       ("yt_videos", "published_at", (now - timedelta(hours=48)).isoformat()),
       ("topic_clusters", "updated_at", (now - timedelta(hours=24)).isoformat()),
       ("serp_intel", "created_at", (now - timedelta(hours=8)).isoformat()),
       ("own_article_audits", "published_at", (now - timedelta(hours=48)).isoformat()),
       ("x_signals", "published_at", (now - timedelta(hours=24)).isoformat()),
   ]
   for tbl, col, cut in cleanups:
       try:
           sb.table(tbl).delete().lt(col, cut).execute()
       except Exception as e:
           print(f"[Purge skip] {tbl}: {e}")

# ============================================================================
# 3. LIVE MODEL AUTO-DISCOVERY + UNIFIED MULTI-KEY LLM ENGINE (ZERO 404)
# ============================================================================

async def discover_live_llm_models(client: httpx.AsyncClient):
   global GEMINI_LIVE_MODELS, GROQ_LIVE_MODELS
   g_keys = get_key_pool("GEMINI_API_KEY")
   gr_keys = get_key_pool("GROQ_API_KEY")

   if g_keys:
       try:
           r = await client.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={g_keys[0]}&pageSize=100", timeout=15)
           if r.status_code == 200:
               skip_kw = ("tts", "image", "live", "transcribe", "embedding", "aqa", "veo", "imagen", "nano-banana", "robotics", "computer-use", "audio", "bisect")
               avail = []
               for m in (r.json().get("models") or []):
                   methods = m.get("supportedGenerationMethods") or []
                   name = str(m.get("name") or "").replace("models/", "").strip()
                   low = name.lower()
                   if "generateContent" in methods and name and not any(sk in low for sk in skip_kw):
                       if low.startswith(("gemini-", "gemma-")):
                           avail.append(name)
               if avail:
                   ordered = [m for m in GEMINI_PREFERRED if m in avail]
                   flashes = sorted([m for m in avail if m not in ordered and "flash" in m.lower() and m.startswith("gemini-")], reverse=True)
                   others = sorted([m for m in avail if m not in ordered and m not in flashes and m.startswith("gemini-")], reverse=True)
                   GEMINI_LIVE_MODELS = (ordered + flashes + others)[:6]
       except Exception as e:
           print(f"[LLM Discovery] Gemini list err: {e}")

   if gr_keys:
       try:
           r = await client.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {gr_keys[0]}"}, timeout=15)
           if r.status_code == 200:
               skip_kw = ("whisper", "tts", "guard", "safeguard", "orpheus", "embed", "audio", "playai", "distil", "compound")
               avail = []
               for m in (r.json().get("data") or []):
                   mid = str(m.get("id") or "").strip()
                   low = mid.lower()
                   if mid and not any(sk in low for sk in skip_kw):
                       avail.append(mid)
               if avail:
                   ordered = [m for m in GROQ_PREFERRED if m in avail]
                   rest = [m for m in avail if m not in ordered]
                   GROQ_LIVE_MODELS = (ordered + rest)[:6]
       except Exception as e:
           print(f"[LLM Discovery] Groq list err: {e}")

   print(f"[LLM DISCOVERY] Gemini live: {GEMINI_LIVE_MODELS} | Groq live: {GROQ_LIVE_MODELS}")

async def call_llm_json(client: httpx.AsyncClient, prompt: str, tag: str = "LLM", temperature: float = 0.25) -> Optional[Any]:
   g_keys = get_key_pool("GEMINI_API_KEY")
   gr_keys = get_key_pool("GROQ_API_KEY")
   raw_text = ""

   for k_idx, g_key in enumerate(g_keys, start=1):
       if raw_text:
           break
       for model in GEMINI_LIVE_MODELS:
           try:
               r = await client.post(
                   f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}",
                   json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": temperature}},
                   timeout=60,
               )
               if r.status_code == 200:
                   cands = r.json().get("candidates") or []
                   if cands:
                       raw_text = "".join(pt.get("text", "") for pt in (cands[0].get("content", {}).get("parts") or []) if "text" in pt).strip()
                   if raw_text:
                       print(f"[{tag}] Gemini#{k_idx} ({model}) OK.")
                       break
               else:
                   print(f"[{tag}] Gemini#{k_idx} ({model}) HTTP {r.status_code}: {r.text[:140]}")
                   if r.status_code in (401, 403):
                       break
           except Exception as e:
               print(f"[{tag}] Gemini#{k_idx} ({model}) err: {e}")

   for k_idx, gr_key in enumerate(gr_keys, start=1):
       if raw_text:
           break
       for g_model in GROQ_LIVE_MODELS:
           try:
               r = await client.post(
                   "https://api.groq.com/openai/v1/chat/completions",
                   headers={"Authorization": f"Bearer {gr_key}", "Content-Type": "application/json"},
                   json={
                       "model": g_model,
                       "messages": [
                           {"role": "system", "content": "Return ONLY valid raw JSON. Never include markdown fences, thinking tags, or commentary."},
                           {"role": "user", "content": prompt},
                       ],
                       "temperature": temperature,
                   },
                   timeout=60,
               )
               if r.status_code == 200:
                   raw_text = r.json()["choices"][0]["message"]["content"]
                   print(f"[{tag}] Groq#{k_idx} ({g_model}) OK.")
                   break
               else:
                   print(f"[{tag}] Groq#{k_idx} ({g_model}) HTTP {r.status_code}: {r.text[:140]}")
                   if r.status_code in (401, 403):
                       break
           except Exception as e:
               print(f"[{tag}] Groq#{k_idx} ({g_model}) err: {e}")

   if not raw_text:
       print(f"[{tag}] ALL LLM KEYS FAILED (Gemini keys={len(g_keys)}, Groq keys={len(gr_keys)}).")
       return None

   cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.S).strip()
   cleaned = re.sub(r"^```(?:json)?|```$", "", cleaned, flags=re.M).strip()
   try:
       return json.loads(cleaned)
   except Exception:
       m = re.search(r"(\{.*\}|\[.*\])", cleaned, flags=re.S)
       if m:
           try:
               return json.loads(m.group(1))
           except Exception as e:
               print(f"[{tag}] JSON parse err: {e} | preview: {cleaned[:180]}")
   return None

async def call_gemini_vision_thumbnail(client: httpx.AsyncClient, img_url: str, headline: str) -> Dict[str, Any]:
   keys = get_key_pool("GEMINI_API_KEY")
   if not (keys and GEMINI_LIVE_MODELS and img_url and img_url.startswith("http")):
       return {}
   try:
       ir = await client.get(img_url, headers=HEADERS, timeout=12, follow_redirects=True)
       if ir.status_code != 200 or len(ir.content) < 3000 or len(ir.content) > 4_500_000:
           return {}
       mime = (ir.headers.get("content-type") or "image/jpeg").split(";")[0].strip()
       if not mime.startswith("image/"):
           return {}
       b64 = base64.b64encode(ir.content).decode("ascii")
       prompt = (
           f'Evaluate this hero thumbnail for Google Discover CTR on the Hindi news story: "{headline}". '
           'Return strict JSON: {"ctr_score": 0-100, "has_text_clutter": true/false, "has_watermark": true/false, '
           '"is_generic_stock": true/false, "verdict": "1 crisp Hinglish line on visual appeal, face focus, or clutter for Discover"}'
       )
       for v_model in GEMINI_LIVE_MODELS[:2]:
           for g_key in keys:
               r = await client.post(
                   f"https://generativelanguage.googleapis.com/v1beta/models/{v_model}:generateContent?key={g_key}",
                   json={
                       "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": b64}}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
                   },
                   timeout=30,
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
# 4. 6-ENGINE REAL-TIME SERPAPI ARSENAL (CLEAN QUERIES + ZERO GARBAGE)
# ============================================================================

async def serpapi_get(client: httpx.AsyncClient, params: Dict[str, Any], serp_keys: List[str]) -> Tuple[Optional[Dict[str, Any]], int]:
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
   serp_keys = get_key_pool("SERPAPI_KEY")
   now_iso = now_utc().isoformat()
   out: Dict[str, Any] = {"active_trends": [], "live_headlines": [], "paa_by_cluster": {}}
   calls_used = 0

   if serp_keys:
       tr_data, c = await serpapi_get(client, {"engine": "google_trends_trending_now", "geo": "IN", "hours": 48}, serp_keys)
       calls_used += c
       if tr_data and tr_data.get("trending_searches"):
           trend_stories, trend_terms, seen_trend_norms = [], [], []
           cricket_count = 0
           for item in tr_data["trending_searches"][:50]:
               q_str = clean_text(item.get("query") or "")
               if not q_str or not is_hindi_or_english_text(q_str) or TREND_NOISE_RE.search(q_str):
                   continue
               is_active = bool(item.get("active", True))
               vol = item.get("search_volume") or item.get("increase_percentage") or ""
               vol_lbl = f"{vol}+" if vol else ("Active" if is_active else "Cooling")
               start_ts = parse_any_dt(item.get("start_timestamp"))
               hrs_active = round((now_utc() - start_ts).total_seconds() / 3600.0, 1) if start_ts else 1.0
               q_norm = normalize_title(q_str) or q_str.lower()
               q_lat = normalize_latin(q_str) or q_norm
               out["active_trends"].append({"query": q_str, "norm": q_norm, "latin_norm": q_lat, "active": is_active, "volume": vol_lbl, "hours_active": hrs_active})

               if not is_active or len(trend_stories) >= 10:
                   continue
               if any(fuzz.token_set_ratio(q_lat, sn) >= 55 for sn in seen_trend_norms):
                   continue
               if CRICKET_TREND_RE.search(q_str):
                   if cricket_count >= 2:
                       continue
                   cricket_count += 1
               seen_trend_norms.append(q_lat)
               trend_terms.append(f"{q_str} ({vol_lbl} · {int(hrs_active)}h)")
               trend_stories.append({
                   "pos": len(trend_stories) + 1, "source": f"🔥 ACTIVE · {vol_lbl}", "title": q_str,
                   "link": f"https://www.google.com/search?q={urllib.parse.quote(q_str)}&gl=in&hl=hi",
                   "date": start_ts.isoformat() if start_ts else now_iso,
               })
               if len(out["live_headlines"]) < 6:
                   out["live_headlines"].append({"source": f"Google Trends {vol_lbl}", "title": q_str, "link": trend_stories[-1]["link"], "published_at": start_ts.isoformat() if start_ts else now_iso})

           if trend_stories:
               safe_upsert(sb, "serp_intel", [{
                   "cluster_key": "live_trends_in", "query": "google_trends_trending_now_48h",
                   "topic_title": "🔥 Google Trends India — Diverse Active Waves",
                   "top_stories": trend_stories, "ai_overview_present": False, "ai_overview_sources": [],
                   "paa_questions": trend_terms[:10], "own_in_top_stories": False, "own_in_aio": False, "created_at": now_iso,
               }])

   if serp_keys:
       light_beats = [
           ("live_top_stories_up", "🗳️ Live Top Stories — UP Election & Politics", "उत्तर प्रदेश चुनाव राजनीति बड़ी खबर", "Lucknow, Uttar Pradesh, India"),
           ("live_top_stories_mpcg", "📍 Live Top Stories — MP & Chhattisgarh", "मध्य प्रदेश छत्तीसगढ़ बड़ी खबर", "Bhopal, Madhya Pradesh, India"),
           ("live_top_stories_hi", "🔴 Live Top Stories — India Hindi Breaking", "भारत बड़ी खबर आज", "New Delhi, Delhi, India"),
       ]
       for key, title, q_text, loc in light_beats:
           d, c = await serpapi_get(client, {"engine": "google_light", "q": q_text, "gl": "in", "hl": "hi", "location": loc}, serp_keys)
           calls_used += c
           raw_ts = (d or {}).get("top_stories") or []
           stories = [{"pos": idx, "source": clean_text(s.get("source") or "Google News"), "title": clean_text(s.get("title") or ""), "link": s.get("link") or "", "date": s.get("date") or ""} for idx, s in enumerate(raw_ts[:8], start=1)]
           for s in stories[:3]:
               out["live_headlines"].append({"source": s["source"], "title": s["title"], "link": s["link"], "published_at": now_iso})
           if stories:
               own_hit = bool(OWN_DOMAIN) and any(OWN_DOMAIN in (x["link"] or "").lower() or OWN_SITE_NAME.lower() in (x["source"] or "").lower() for x in stories)
               safe_upsert(sb, "serp_intel", [{
                   "cluster_key": key, "query": q_text, "topic_title": title, "top_stories": stories,
                   "ai_overview_present": False, "ai_overview_sources": [], "paa_questions": [],
                   "own_in_top_stories": own_hit, "own_in_aio": False, "created_at": now_iso,
               }])

       fin_items = []
       for sym, label in [("NIFTY_50:INDEXNSE", "NIFTY 50"), ("SENSEX:INDEXBOM", "SENSEX"), ("USD-INR", "USD / INR")]:
           fd, c = await serpapi_get(client, {"engine": "google_finance", "q": sym, "hl": "en"}, serp_keys)
           calls_used += c
           summ = (fd or {}).get("summary") or {}
           if summ.get("price"):
               pm = summ.get("price_movement") or {}
               pct_val = pm.get("percentage")
               pct_str = f"{round(float(pct_val), 2)}%" if pct_val is not None else ""
               mv = pm.get("movement") or ""
               arrow = "▲" if str(mv).lower() == "up" else ("▼" if str(mv).lower() == "down" else "•")
               price_str = f"{round(float(summ['extracted_price']), 2)}" if summ.get("extracted_price") else str(summ.get("price"))
               fin_items.append({
                   "pos": len(fin_items) + 1,
                   "source": f"{label} ({arrow} {pct_str})" if pct_str else label,
                   "title": f"{summ.get('currency', '')}{price_str} · {mv}",
                   "link": f"https://www.google.com/finance/quote/{sym}", "date": now_iso,
               })
       if fin_items:
           safe_upsert(sb, "serp_intel", [{
               "cluster_key": "live_market_finance", "query": "google_finance_india",
               "topic_title": "📈 Live India Markets — NIFTY 50 · SENSEX · USD/INR",
               "top_stories": fin_items, "ai_overview_present": False, "ai_overview_sources": [],
               "paa_questions": [], "own_in_top_stories": False, "own_in_aio": False, "created_at": now_iso,
           }])

       targets = [c for c in clusters if c.get("action_verdict") in ("BREAK_NOW", "ANGLE") and is_valid_headline(c.get("canonical_title", ""))][:3]
       for idx_t, cl in enumerate(targets):
           q_str = build_clean_query(cl["canonical_title"])
           if not q_str:
               continue
           g_data, c = await serpapi_get(client, {"engine": "google", "q": q_str, "gl": "in", "hl": "hi", "location": SERP_LOCATION}, serp_keys)
           calls_used += c
           if not g_data:
               continue
           top_stories = [{"pos": i + 1, "source": clean_text(s.get("source", "")), "title": clean_text(s.get("title", "")), "link": s.get("link", ""), "date": s.get("date", "")} for i, s in enumerate((g_data.get("top_stories") or [])[:5])]
           paa = [clean_text(q.get("question", "")) for q in (g_data.get("related_questions") or [])[:6] if q.get("question")]
           aio = g_data.get("ai_overview") or {}
           if aio.get("page_token") and not aio.get("references"):
               aio_data, c2 = await serpapi_get(client, {"engine": "google_ai_overview", "page_token": aio["page_token"]}, serp_keys)
               calls_used += c2
               if aio_data and aio_data.get("ai_overview"):
                   aio = aio_data["ai_overview"]
           aio_sources = [{"title": clean_text(ref.get("title", "")), "link": ref.get("link", ""), "source": clean_text(ref.get("source", ""))} for ref in (aio.get("references") or [])[:5] if ref.get("title") or ref.get("link")]
           if idx_t == 0:
               aim_data, c3 = await serpapi_get(client, {"engine": "google_ai_mode", "q": q_str, "hl": "hi", "gl": "in"}, serp_keys)
               calls_used += c3
               if aim_data and aim_data.get("references") and not aio_sources:
                   aio_sources = [{"title": clean_text(r.get("title", "")), "link": r.get("link", ""), "source": clean_text(r.get("source", "AI Mode"))} for r in aim_data["references"][:5]]
               ac_data, c4 = await serpapi_get(client, {"engine": "google_autocomplete", "q": q_str, "gl": "in", "hl": "hi"}, serp_keys)
               calls_used += c4
               ac_sugg = [clean_text(s.get("value", "")) for s in (ac_data or {}).get("suggestions", [])[:6] if s.get("value")]
               if ac_sugg:
                   # Clean autocomplete suggestions without raw '[Search]' debug prefix
                   paa = (paa + [s for s in ac_sugg[:3] if s not in paa])[:8]
           out["paa_by_cluster"][cl["cluster_key"]] = paa
           if top_stories or paa or aio_sources:
               safe_upsert(sb, "serp_intel", [{
                   "cluster_key": cl["cluster_key"], "query": q_str, "topic_title": cl["canonical_title"],
                   "top_stories": top_stories, "ai_overview_present": bool(aio_sources),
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
       print(f"[SerpApi V8.4] Executed {calls_used} clean calls across 6 engines.")
   return out

# ============================================================================
# 5. YOUTUBE PULSE (REAL DELTA PRESERVED) + DEEP WEB SPIDER + CAPPED APIFY X PODS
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
       cutoff = now_utc() - timedelta(hours=48)
       for entry in soup.find_all("entry"):
           vid_el, title_el, pub_el, link_el = entry.find("yt:videoId"), entry.find("title"), entry.find("published"), entry.find("link")
           if not (vid_el and title_el and pub_el):
               continue
           pub_dt = parse_iso_dt(pub_el.text)
           if pub_dt < cutoff:
               continue
           vid, title = vid_el.text.strip(), clean_text(title_el.text)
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
   prev_rows = sb.table("yt_videos").select("video_id,views,prev_views,updated_at,category,ai_kit").in_("video_id", [v["video_id"] for v in videos]).execute().data or []
   prev_map = {r["video_id"]: r for r in prev_rows}

   now = now_utc()
   ch_speeds: Dict[str, List[float]] = {}
   for v in videos:
       pub_dt = parse_iso_dt(v["published_at"])
       age_hrs = max((now - pub_dt).total_seconds() / 3600.0, 0.25)
       views = v["views"]
       prev = prev_map.get(v["video_id"])
       speed = views / age_hrs
       if prev and prev.get("views") is not None:
           last_v = int(prev["views"])
           old_base = int(prev.get("prev_views") if prev.get("prev_views") is not None else last_v)
           if views > last_v:
               v["prev_views"] = last_v
               delta_hrs = max((now - parse_iso_dt(prev.get("updated_at"))).total_seconds() / 3600.0, 0.1)
               if delta_hrs <= 4.0:
                   speed = max(speed, (views - last_v) / delta_hrs)
           else:
               v["prev_views"] = old_base
       else:
           v["prev_views"] = views
       v["prev_checked_at"] = prev["updated_at"] if prev else now.isoformat()
       v["speed_per_hr"] = round(speed, 1)
       v["is_early_break"] = age_hrs <= 4.0 and speed >= 2000
       v["updated_at"] = now.isoformat()
       if prev and prev.get("category"):
           v["category"] = refine_category(v["title"], prev["category"])
       if prev and prev.get("ai_kit"):
           v["ai_kit"] = prev["ai_kit"]
       ch_speeds.setdefault(v["channel_id"], []).append(speed)

   medians = {cid: max(statistics.median(sp), 800.0) for cid, sp in ch_speeds.items() if sp}
   for v in videos:
       age_hrs = max((now - parse_iso_dt(v["published_at"])).total_seconds() / 3600.0, 0.25)
       med = medians.get(v["channel_id"], 800.0)
       v["is_spiking"] = age_hrs <= 18.0 and v["speed_per_hr"] >= (med * 2.5) and v["views"] >= 1500
       if isinstance(v.get("ai_kit"), dict):
           v["ai_kit"]["spike_x"] = round(v["speed_per_hr"] / med, 1)

   safe_upsert(sb, "yt_videos", videos)
   print(f"[YT Pulse V8.4] Synced {len(videos)} videos with preserved real deltas.")
   return videos

def parse_feed_or_sitemap_xml(xml_text: str, site: Dict[str, Any], cutoff: datetime) -> Tuple[List[Dict[str, Any]], List[str]]:
   """Universal XML parser: handles Sitemap <url>, RSS <item>, Atom <entry>, AND <sitemapindex> child links."""
   soup = BeautifulSoup(sanitize_xml(xml_text), "xml")
   child_sitemaps: List[str] = []
   if soup.find("sitemapindex"):
       for sm in soup.find_all("sitemap")[:3]:
           loc = sm.find("loc")
           if loc and loc.text.strip().startswith("http"):
               child_sitemaps.append(loc.text.strip())
       return [], child_sitemaps

   articles: List[Dict[str, Any]] = []
   domain = site["domain"]

   # 1. Standard / Google News Sitemap <url>
   for u in soup.find_all("url")[:70]:
       loc = u.find("loc")
       if not loc:
           continue
       url = loc.text.strip()
       if JUNK_URL_PATH_RE.search(url):
           continue
       parsed_path = urllib.parse.urlparse(url).path.strip("/")
       if not parsed_path or len(parsed_path) < 10:
           continue
       ntitle = u.find("news:title") or u.find("title")
       if ntitle:
           title = clean_text(ntitle.text)
       else:
           # Slug fallback: require real article slug (>= 5 words, not a tag/category slug)
           slug = re.sub(r"[-_]\d{4,}$", "", parsed_path.split("/")[-1].replace(".html", "").replace(".cms", ""))
           title = clean_text(slug.replace("-", " ").replace("_", " "))[:120]
           if len(title.split()) < 5:
               continue
       if not is_valid_headline(title, url):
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

   # 2. RSS <item> / Atom <entry>
   if not articles:
       for it in (soup.find_all("item") or soup.find_all("entry"))[:55]:
           t_el = it.find("title")
           l_el = it.find("link")
           if not (t_el and l_el):
               continue
           url = (l_el.get("href") if l_el.has_attr("href") else l_el.text or "").strip()
           if not url.startswith("http") or JUNK_URL_PATH_RE.search(url):
               continue
           title = clean_text(t_el.text or "")
           if not is_valid_headline(title, url):
               continue
           p_el = it.find("pubDate") or it.find("published") or it.find("updated") or it.find("dc:date")
           pub_dt = parse_any_dt(p_el.text if p_el else None) or now_utc()
           if pub_dt < cutoff:
               continue
           articles.append({
               "url_hash": url_hash(url), "url": url, "site_name": site["name"], "domain": domain,
               "is_own": site["is_own"], "title": title,
               "published_at": pub_dt.isoformat(), "lastmod_at": pub_dt.isoformat(),
           })

   return articles, []

async def fetch_site_articles(client: httpx.AsyncClient, site: Dict[str, Any]) -> List[Dict[str, Any]]:
   domain, base = site["domain"], site["base"]
   cutoff = now_utc() - timedelta(hours=36)
   candidate_urls = list(site.get("feeds") or []) + [
       f"{base}/news-sitemap.xml", f"{base}/sitemap-news.xml", f"{base}/google-news-sitemap.xml", f"{base}/sitemap.xml",
   ]
   seen_urls = set()
   articles: List[Dict[str, Any]] = []

   for f_url in candidate_urls:
       if f_url in seen_urls or len(articles) >= 40:
           continue
       seen_urls.add(f_url)
       try:
           r = await client.get(f_url, headers=HEADERS, timeout=11, follow_redirects=True)
           if r.status_code != 200 or len(r.text) < 150:
               continue
           parsed, children = parse_feed_or_sitemap_xml(r.text, site, cutoff)
           if parsed:
               articles.extend(parsed)
               break
           for ch_url in children[:2]:
               if ch_url in seen_urls:
                   continue
               seen_urls.add(ch_url)
               try:
                   cr = await client.get(ch_url, headers=HEADERS, timeout=11, follow_redirects=True)
                   if cr.status_code == 200:
                       ch_parsed, _ = parse_feed_or_sitemap_xml(cr.text, site, cutoff)
                       articles.extend(ch_parsed)
               except Exception:
                   continue
           if articles:
               break
       except Exception:
           continue

   if len(articles) < 5:
       try:
           gn_url = f"https://news.google.com/rss/search?q=site:{urllib.parse.quote(domain)}+when:1d&hl=hi&gl=IN&ceid=IN:hi"
           r = await client.get(gn_url, headers=HEADERS, timeout=10)
           if r.status_code == 200:
               soup = BeautifulSoup(sanitize_xml(r.text), "xml")
               for item in soup.find_all("item")[:40]:
                   t_el, l_el, p_el = item.find("title"), item.find("link"), item.find("pubDate")
                   if not (t_el and l_el):
                       continue
                   title = clean_text(re.sub(r"\s+-\s+[^-]+$", "", t_el.text.strip()))
                   url = l_el.text.strip()
                   if not is_valid_headline(title, url):
                       continue
                   orig_dt = parse_any_dt(p_el.text if p_el else None) or now_utc()
                   articles.append({
                       "url_hash": url_hash(url), "url": url, "site_name": site["name"],
                       "domain": domain, "is_own": site["is_own"], "title": title,
                       "published_at": orig_dt.isoformat(), "lastmod_at": orig_dt.isoformat(),
                   })
       except Exception:
           pass
   return articles

async def run_web_spider(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
   per_site = await asyncio.gather(*(fetch_site_articles(client, s) for s in WEBSITES))
   site_summary = " | ".join(f"{s['name']}:{len(res)}" for s, res in zip(WEBSITES, per_site))
   print(f"[Web Spider V8.4 Per-Site] {site_summary}")

   raw = [a for sub in per_site for a in sub]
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
   print(f"[Web Spider V8.4] Synced {len(articles)} clean articles across {len(WEBSITES)} sites.")
   return articles

async def fetch_apify_x_pod(client: httpx.AsyncClient, handles: List[str], max_items: int, apify_tokens: List[str], pod_name: str) -> List[Dict[str, Any]]:
   if not handles or not apify_tokens:
       return []
   search_terms = [
       "(" + " OR ".join(f"from:{h}" for h in handles[i:i + 8]) + ") -filter:retweets -filter:replies"
       for i in range(0, len(handles), 8) if handles[i:i + 8]
   ]
   actor_url = "https://api.apify.com/v2/acts/kaitoeasyapi~twitter-x-data-tweet-scraper-pay-per-result-cheapest/run-sync-get-dataset-items"
   payload = {"searchTerms": search_terms, "maxItems": max_items, "queryType": "Latest"}
   out: List[Dict[str, Any]] = []
   seen_ids = set()

   for idx_k, token in enumerate(apify_tokens, start=1):
       try:
           r = await client.post(actor_url, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, json=payload, timeout=110)
           if r.status_code in (401, 402, 403, 429):
               print(f"[Apify {pod_name}] Token#{idx_k} HTTP {r.status_code} — rotating...")
               continue
           if r.status_code not in (200, 201):
               print(f"[Apify {pod_name}] Token#{idx_k} HTTP {r.status_code}: {r.text[:140]}")
               continue
           items = r.json() if isinstance(r.json(), list) else []
           now_iso = now_utc().isoformat()
           for it in items:
               if not isinstance(it, dict):
                   continue
               tid = str(it.get("id") or it.get("tweetId") or "")
               text = clean_text(it.get("text") or it.get("fullText") or "")
               if not tid or not text or tid in seen_ids:
                   continue
               seen_ids.add(tid)
               author = it.get("author") or {}
               handle = (author.get("userName") or author.get("screen_name") or it.get("userName") or "x_user").lstrip("@")
               raw_dt = it.get("createdAt") or it.get("created_at") or it.get("date") or it.get("timestamp") or (it.get("legacy") or {}).get("created_at")
               orig_dt = parse_any_dt(raw_dt) or tweet_id_to_dt(tid) or now_utc()
               out.append({
                   "tweet_id": tid, "handle": f"@{handle}", "author_name": clean_text(author.get("name") or handle),
                   "text": text[:600], "url": it.get("url") or f"https://x.com/{handle}/status/{tid}",
                   "likes": int(it.get("likeCount") or it.get("likes") or 0),
                   "retweets": int(it.get("retweetCount") or it.get("retweets") or 0),
                   "views": int(it.get("viewCount") or it.get("views") or 0),
                   "published_at": orig_dt.isoformat(), "fetched_at": now_iso,
               })
           break
       except Exception as e:
           print(f"[Apify {pod_name} err] Token#{idx_k}: {e}")
   return out

async def run_apify_x_feed(client: httpx.AsyncClient, sb: Client) -> List[Dict[str, Any]]:
   apify_tokens = get_key_pool("APIFY_TOKEN")
   if not apify_tokens:
       return []
   extra_env = os.getenv("X_HANDLES", "").strip()
   extra_handles = [h.strip().lstrip("@") for h in extra_env.split(",") if h.strip()] if extra_env else []
   thinkers_pool = list(dict.fromkeys(X_PARTIES_THINKERS_HANDLES + extra_handles))

   official_tweets, thinkers_tweets = await asyncio.gather(
       fetch_apify_x_pod(client, X_OFFICIAL_WIRE_HANDLES, max_items=12, apify_tokens=apify_tokens, pod_name="OFFICIAL-12"),
       fetch_apify_x_pod(client, thinkers_pool, max_items=30, apify_tokens=apify_tokens, pod_name="PARTIES+THINKERS-30"),
   )
   merged = list({t["tweet_id"]: t for t in (official_tweets + thinkers_tweets)}.values())
   if merged:
       safe_upsert(sb, "x_signals", merged)
       today_str = now_utc().date().isoformat()
       st = sb.table("system_status").select("apify_tweets_today,last_apify_date").eq("id", 1).execute().data or []
       prev_t = int(st[0].get("apify_tweets_today") or 0) if (st and str(st[0].get("last_apify_date")) == today_str) else 0
       sb.table("system_status").update({"apify_tweets_today": prev_t + len(merged), "last_apify_date": today_str}).eq("id", 1).execute()
       print(f"[Apify X V8.4] Saved {len(merged)} tweets (Official capped={len(official_tweets)}, Parties+Thinkers={len(thinkers_tweets)}).")
   return merged

# ============================================================================
# 6. CROSS-SCRIPT CLUSTERING + LIFECYCLE + STRICT AI CATEGORISATION
# ============================================================================

def cluster_and_compute_lifecycle(articles: List[Dict[str, Any]], videos: List[Dict[str, Any]], active_trends: List[Dict[str, Any]], sb: Client) -> List[Dict[str, Any]]:
   clusters: List[Dict[str, Any]] = []
   # Sort Hindi Devanagari articles slightly ahead so clusters prefer Hindi canonical titles
   ordered_articles = sorted(articles, key=lambda a: (0 if devanagari_ratio(a.get("title", "")) >= 0.4 else 1, a.get("published_at", "")), reverse=False)

   for a in ordered_articles:
       if not is_valid_headline(a["title"], a.get("url", "")):
           continue
       norm = normalize_title(a["title"])
       lat = normalize_latin(a["title"])
       if len(lat) < 6:
           continue
       a_pub = parse_iso_dt(a.get("published_at"))
       matched = next((c for c in clusters if topics_match(norm, lat, c["norm"], c["latin_norm"], threshold=62)), None)
       if not matched:
           matched = {
               "cluster_key": make_key(lat), "norm": norm, "latin_norm": lat, "canonical_title": a["title"],
               "web_sites": set(), "yt_channels": set(), "max_yt_speed": 0.0,
               "max_churn": 1, "own_covered": False, "own_url": None, "own_pub": None,
               "top_competitor_site": None, "top_competitor_url": None,
               "first_pub": a_pub, "latest_pub": a_pub,
           }
           clusters.append(matched)
       else:
           # Upgrade canonical_title to Hindi Devanagari if current one is English-only
           if devanagari_ratio(matched["canonical_title"]) < 0.35 and devanagari_ratio(a["title"]) >= 0.5:
               matched["canonical_title"] = a["title"]
               matched["norm"] = norm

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
       vlat = normalize_latin(v["title"])
       if len(vlat) < 6:
           continue
       v_pub = parse_iso_dt(v.get("published_at"))
       for c in clusters:
           if topics_match(vnorm, vlat, c["norm"], c["latin_norm"], threshold=60):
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
       matched_trend = next((t for t in active_trends if t.get("latin_norm") and topics_match(c["norm"], c["latin_norm"], t.get("norm", ""), t["latin_norm"], threshold=65)), None)
       trends_active = bool(matched_trend and matched_trend.get("active"))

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
   active = active[:50]
   safe_upsert(sb, "topic_clusters", active)
   return active

async def ai_categorize_all_entities(client: httpx.AsyncClient, sb: Client, clusters: List[Dict[str, Any]], videos: List[Dict[str, Any]]):
   cat_rules = (
       "STRICT RULES:\n"
       "- 'UP Election': ONLY Uttar Pradesh politics/Yogi/Akhilesh/Mayawati/Lucknow/Agra/UP BJP-SP-INC. NEVER Punjab, Rajasthan, Bihar, or Bengal politics!\n"
       "- 'MP': Madhya Pradesh, Mohan Yadav, Bhopal, Indore, Ujjain, Gwalior, Jabalpur.\n"
       "- 'CG': Chhattisgarh, Vishnu Deo Sai, Raipur, Bilaspur, Durg, Rajim, Sakti, Bastar.\n"
       "- 'Jobs & Schemes': Vacancy, recruitment, bharti, Sainik School, Mandi, SSC, UPSC, 8th Pay, Yojana, Sarkari Naukri.\n"
       "- 'Entertainment': Bollywood, Koffee With Karan, films, actors, TV, Bigg Boss, OTT.\n"
       "- 'Sports': Cricket, IPL, BCCI, football, tennis, Olympics.\n"
       "- 'Business & Markets': Stock, Nifty, Sensex, Gold, RBI, Bank, IndiGo/aviation/economy.\n"
       "- 'Crime & Local': Murder, accident, mine blast, police, arrest, court case.\n"
       "- 'Tech & Auto': AI, phones, gadgets, cars, EVs.\n"
   )
   if clusters:
       lines = [f"{c['cluster_key']} | {c['canonical_title']}" for c in clusters[:50]]
       prompt = (
           f"Classify EVERY news headline into EXACTLY ONE category from {json.dumps(CATEGORIES)}.\n{cat_rules}"
           'Return ONLY JSON: {"map": {"<key>": "<Category>", ...}}\n\n' + "\n".join(lines)
       )
       res = await call_llm_json(client, prompt, tag="AI-CAT-CLUSTERS", temperature=0.1)
       cmap = (res or {}).get("map") if isinstance(res, dict) else {}
       if isinstance(cmap, dict) and cmap:
           updates = []
           for c in clusters[:50]:
               cat = refine_category(c["canonical_title"], str(cmap.get(c["cluster_key"]) or "National"))
               c["category"] = cat
               updates.append(c)
           if updates:
               safe_upsert(sb, "topic_clusters", updates)
               print(f"[AI-CAT-CLUSTERS] Categorized {len(updates)} clusters accurately.")

   if videos:
       top_yt = sorted(videos, key=lambda x: x.get("published_at", ""), reverse=True)[:50]
       lines = [f"{v['video_id']} | {v['title']}" for v in top_yt]
       prompt = (
           f"Classify EVERY YouTube news video into EXACTLY ONE category from {json.dumps(CATEGORIES)}.\n{cat_rules}"
           'Return ONLY JSON: {"map": {"<video_id>": "<Category>", ...}}\n\n' + "\n".join(lines)
       )
       res = await call_llm_json(client, prompt, tag="AI-CAT-YT", temperature=0.1)
       ymap = (res or {}).get("map") if isinstance(res, dict) else {}
       if isinstance(ymap, dict) and ymap:
           updates = []
           for v in top_yt:
               cat = refine_category(v["title"], str(ymap.get(v["video_id"]) or "National"))
               v["category"] = cat
               updates.append(v)
           if updates:
               safe_upsert(sb, "yt_videos", updates)
               print(f"[AI-CAT-YT] Categorized {len(updates)} YouTube videos accurately.")

# ============================================================================
# 7. AI EDITORIAL CO-PILOT (12H TOPIC DEDUPE + STRICT HINDI SEO H1)
# ============================================================================

async def run_ai_uncovered_desk_kits(
   client: httpx.AsyncClient, sb: Client,
   clusters: List[Dict[str, Any]], x_tweets: List[Dict[str, Any]],
   own_articles: List[Dict[str, Any]], serp_bundle: Dict[str, Any],
) -> List[Dict[str, Any]]:
   if not x_tweets:
       x_tweets = sb.table("x_signals").select("tweet_id,handle,text,url,views,likes,published_at").order("published_at", desc=True).limit(35).execute().data or []

   existing_picks = sb.table("brain_picks").select("pick_key,source_url,headline_hi_1,headline_hi_2,desk_status,created_at").execute().data or []
   skipped_or_done_urls = {r["source_url"] for r in existing_picks if r.get("desk_status") in ("SKIP", "DONE") and r.get("source_url")}
   existing_topic_sigs: List[Tuple[str, str, str]] = [
       (normalize_title(r.get("headline_hi_1") or ""), normalize_latin(f"{r.get('headline_hi_1') or ''} {r.get('headline_hi_2') or ''}"), r.get("pick_key") or "")
       for r in existing_picks if r.get("headline_hi_1")
   ]

   own_sigs = [(normalize_title(a["title"]), normalize_latin(a["title"])) for a in own_articles if a.get("title")]

   def is_already_on_own(text: str) -> bool:
       n, lat = normalize_title(text), normalize_latin(text)
       return bool(lat and any(topics_match(n, lat, on, olat, threshold=60) for on, olat in own_sigs))

   def is_already_in_desk(text: str, key: str = "") -> bool:
       n, lat = normalize_title(text), normalize_latin(text)
       if not lat:
           return False
       return any(pk != key and topics_match(n, lat, en, elat, threshold=58) for en, elat, pk in existing_topic_sigs)

   source_meta_map: Dict[str, Tuple[str, str]] = {}
   feed_lines: List[str] = []
   seen_feed_sigs: List[Tuple[str, str]] = []

   def add_signal(sig_text: str, line: str, url: str, orig_time: str):
       n, lat = normalize_title(sig_text), normalize_latin(sig_text)
       if not lat:
           return
       # Deduplicate input signals BEFORE sending to LLM so 1 story = 1 slot!
       if any(topics_match(n, lat, sn, slat, threshold=58) for sn, slat in seen_feed_sigs):
           return
       if is_already_in_desk(sig_text):
           return
       seen_feed_sigs.append((n, lat))
       if url:
           source_meta_map[url] = (orig_time or now_utc().isoformat(), sig_text)
       feed_lines.append(line)

   gaps = [c for c in clusters if not c.get("own_covered") and c.get("lifecycle_state") != "COOLING"][:10]
   for c in gaps:
       u = c.get("top_competitor_url") or ""
       if u in skipped_or_done_urls:
           continue
       paa = serp_bundle.get("paa_by_cluster", {}).get(c["cluster_key"], [])
       add_signal(
           c["canonical_title"],
           f"[GAP {c['lifecycle_state']} {c['web_count']}sites {c['max_yt_speed']}/hr] {c['canonical_title']} | PAA: {' ; '.join(paa[:3])} | ORIG_TIME: {c.get('updated_at')} | URL: {u}",
           u, c.get("updated_at") or now_utc().isoformat(),
       )

   sorted_x = sorted(x_tweets, key=lambda t: (t.get("published_at") or ""), reverse=True)[:28]
   for t in sorted_x:
       if t.get("url") in skipped_or_done_urls or is_already_on_own(t.get("text", "")):
           continue
       add_signal(
           t.get("text", ""),
           f"[X_VOICE {t['handle']} {t.get('views',0)}v {t.get('likes',0)}❤] {t['text'][:220]} | ORIG_TIME: {t.get('published_at')} | URL: {t['url']}",
           t["url"], t.get("published_at") or now_utc().isoformat(),
       )

   for lh in serp_bundle.get("live_headlines", [])[:10]:
       if lh.get("link") in skipped_or_done_urls or is_already_on_own(lh.get("title", "")):
           continue
       add_signal(
           lh.get("title", ""),
           f"[TOP_STORY {lh['source']}] {lh['title']} | ORIG_TIME: {lh.get('published_at')} | URL: {lh['link']}",
           lh["link"], lh.get("published_at") or now_utc().isoformat(),
       )

   if not feed_lines:
       return []

   prompt = (
       "You are Chief Digital Editor + Political Angle Strategist for a major Hindi Newsroom.\n"
       "PRIORITY ORDER: 1) Uttar Pradesh Election & Politics (HIGHEST PRIORITY), 2) Madhya Pradesh, 3) Chhattisgarh, 4) National Political Debates, Jobs/Schemes, Cricket, Markets.\n"
       "IMPORTANT: Look closely at [X_VOICE] tweets from political parties (BJP, SP, Congress, TMC, AAP, RJD), ground reporters, and Left/Right thinkers — extract SHARP DEBATE ANGLES & VIRAL WAVE STORIES, NOT boring press releases.\n"
       "ONE CARD PER STORY RULE: NEVER pick two signals about the same underlying news event! Pick up to 8 DISTINCT, non-overlapping stories.\n"
       f"ALLOWED CATEGORIES (choose exact one): {json.dumps(CATEGORIES)}\n"
       "CATEGORY ACCURACY: 'UP Election' is ONLY for Uttar Pradesh politics (NEVER Punjab, Rajasthan, Bihar, or Bengal!). Vacancies/recruitment/bharti -> 'Jobs & Schemes'. Bollywood/TV -> 'Entertainment'.\n"
       "CRITICAL LANGUAGE RULES (ZERO EXCEPTIONS):\n"
       "- ALL THREE headlines (discover, seo, regional_angle) MUST be natural, readable, clickable HINDI DEVANAGARI sentences (at least 75% Devanagari script).\n"
       "- STRICTLY FORBIDDEN: NEVER write English keyword-soup lists in headlines.seo (like 'Amit Shah Agra Rally UP Election Jinnah BJP Strategy'). Write a real Hindi search headline like 'अमित शाह आगरा रैली: यूपी चुनाव से पहले जिन्ना के मुद्दे पर सपा-कांग्रेस को घेरा'.\n"
       "- keywords.hindi = Hindi Devanagari; keywords.english = English; keywords.hinglish = Roman-Hindi Indian search terms.\n"
       "- Preserve exact source_url verbatim from the signal line.\n"
       "Return ONLY valid JSON: {\"picks\": [...]}. Every item MUST have:\n"
       "- priority_score (0-100, boost UP Election / MP / CG / High-Heat X Debates)\n"
       "- category (exact from allowed list)\n"
       "- lifecycle_state (\"RISING\" | \"MULTI_DAY_WAVE\" | \"REFRESH_OWN\" | \"COOLING\")\n"
       "- content_format (\"Live Blog\" | \"Explainer + FAQ\" | \"X Debate Angle\" | \"Quick Breaking 300w\" | \"Reel / Short\")\n"
       "- headlines: {\"discover\": \"48-72ch Hindi Devanagari Discover-safe headline, zero clickbait\", \"seo\": \"Natural search-intent Hindi Devanagari headline (NO English keyword dumps!)\", \"regional_angle\": \"Sharp Debate / UP-MP-CG Counter-Angle Hindi headline\"}\n"
       "- keywords: {\"hindi\": [3-4], \"english\": [3-4], \"hinglish\": [3-4]}\n"
       "- aeo_lead: \"35-45 word direct Hindi answer lead for Google AI Overview\"\n"
       "- highlights: [3 crisp Hindi bullet highlights]\n"
       "- paa_h2s: [3 question-based Hindi H2 subheadings]\n"
       "- why_now: \"1 crisp Hinglish line on momentum, X debate clash, or competitor velocity\"\n"
       "- regional_angle_note: \"1 crisp Hinglish line on the sharp editorial/political angle to take\"\n"
       "- source_type (\"X\"|\"WEB\"|\"TOP_STORY\"|\"MULTI\"), source_ref, source_url\n\n"
       "LIVE SIGNALS:\n" + "\n".join(feed_lines)
   )

   parsed = await call_llm_json(client, prompt, tag="AI-DESK", temperature=0.25)
   picks = parsed.get("picks", []) if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
   now_iso = now_utc().isoformat()
   rows: List[Dict[str, Any]] = []
   batch_sigs: List[Tuple[str, str]] = []

   for p in picks[:10]:
       hl = p.get("headlines") or {}
       h_disc = clean_text(hl.get("discover") or p.get("headline_hi_1") or "")
       h_seo = clean_text(hl.get("seo") or p.get("headline_hi_2") or "")
       h_reg = clean_text(hl.get("regional_angle") or "")
       if not h_disc:
           continue

       # Programmatic guard: NEVER allow English keyword-soup in SEO SEARCH H1!
       if not h_seo or devanagari_ratio(h_seo) < 0.35:
           h_seo = h_reg if devanagari_ratio(h_reg) >= 0.45 else h_disc
       if h_reg and devanagari_ratio(h_reg) < 0.35:
           h_reg = ""

       s_url = str(p.get("source_url") or "")[:400]
       if s_url and s_url in skipped_or_done_urls:
           continue

       stable_key = url_hash(s_url) if s_url.startswith("http") else make_key(normalize_latin(h_disc) or h_disc)
       cand_norm, cand_lat = normalize_title(h_disc), normalize_latin(f"{h_disc} {h_seo}")

       # 12h topic-level dedupe against existing DB picks AND within this batch!
       if is_already_in_desk(f"{h_disc} {h_seo}", key=stable_key):
           continue
       if any(topics_match(cand_norm, cand_lat, bn, blat, threshold=58) for bn, blat in batch_sigs):
           continue
       batch_sigs.append((cand_norm, cand_lat))

       kws = p.get("keywords") or {}
       hi_kw = [clean_text(x) for x in (kws.get("hindi") or []) if clean_text(x)][:5]
       en_kw = [clean_text(x) for x in (kws.get("english") or []) if clean_text(x)][:5]
       hg_kw = [clean_text(x) for x in (kws.get("hinglish") or []) if clean_text(x)][:5]
       fmt = clean_text(p.get("content_format") or "Quick Breaking 300w")
       orig_pub_iso, orig_src_txt = source_meta_map.get(s_url, (now_iso, ""))
       cat = refine_category(f"{h_disc} {orig_src_txt}", str(p.get("category") or "National").strip())
       life = str(p.get("lifecycle_state") or "RISING").strip()

       ai_pkg = {
           "category": cat, "lifecycle_state": life, "content_format": fmt,
           "headlines": {"discover": h_disc, "seo": h_seo, "regional_angle": h_reg},
           "keywords": {"hindi": hi_kw, "english": en_kw, "hinglish": hg_kw},
           "aeo_lead": clean_text(p.get("aeo_lead") or ""),
           "highlights": [clean_text(x) for x in (p.get("highlights") or [])[:4] if clean_text(x)],
           "paa_h2s": [clean_text(x) for x in (p.get("paa_h2s") or [])[:4] if clean_text(x)],
           "source_text": orig_src_txt[:600],
           "source_published_at": orig_pub_iso,
       }
       rows.append({
           "pick_key": stable_key,
           "priority_score": max(0, min(100, int(p.get("priority_score") or 82))),
           "topic_summary": f"FORMAT: {fmt} | CAT: {cat} | KW: {', '.join((hi_kw + hg_kw)[:5])}"[:240],
           "why_now": clean_text(p.get("why_now") or "")[:300],
           "headline_hi_1": h_disc[:160], "headline_hi_2": h_seo[:160],
           "mp_cg_angle": clean_text(p.get("regional_angle_note") or "")[:240],
           "source_type": str(p.get("source_type") or "MULTI")[:12],
           "source_ref": clean_text(p.get("source_ref") or "")[:80],
           "source_url": s_url,
           "category": cat, "lifecycle_state": life, "ai_package": ai_pkg,
           "created_at": orig_pub_iso,
       })

   if rows:
       try:
           cutoff_12h = (now_utc() - timedelta(hours=12)).isoformat()
           sb.table("brain_picks").delete().lt("created_at", cutoff_12h).execute()
       except Exception:
           pass
       safe_upsert(sb, "brain_picks", rows)
       print(f"[AI Desk V8.4] Saved {len(rows)} deduplicated Hindi Editorial & X Debate Kits.")
   return rows

async def run_ai_youtube_kits(client: httpx.AsyncClient, sb: Client, videos: List[Dict[str, Any]]):
   now = now_utc()
   fresh_pool = [v for v in videos if not v.get("is_own") and int(v.get("views") or 0) >= 100]
   fresh_pool.sort(key=lambda x: (
       0 if ((now - parse_iso_dt(x["published_at"])).total_seconds() / 3600.0) <= 14.0 else 1,
       0 if x.get("is_spiking") else 1,
       -x.get("speed_per_hr", 0),
   ))
   top_vids = fresh_pool[:12]
   if not top_vids:
       return
   lines = [f"{i+1}. [ID:{v['video_id']}] [{v['channel_name']} | {v['format']} | {v['speed_per_hr']}/hr | {v['views']} views] {v['title']}" for i, v in enumerate(top_vids)]
   prompt = (
       "You are YouTube Growth Head for a Hindi News Channel (Priority: UP Election, MP, CG, National).\n"
       f"ALLOWED CATEGORIES: {json.dumps(CATEGORIES)}\n"
       "For EVERY video below, build a winning Hindi YouTube execution kit.\n"
       'Return ONLY JSON: {"kits": [{"video_id": "...", "category": "...", "yt_title_hi": "Punchy Hindi Devanagari YT title", '
       '"thumb_text": "3-4 word bold Hindi thumbnail text", "description": "2-3 line Hindi SEO description with hook", '
       '"keywords": {"hindi": [3-4 Hindi], "english": [3-4 English], "hinglish": [3-4 Roman-Hindi]}, '
       '"angle_idea": "Fresh UP/MP/CG or deeper angle that beats this competitor video"}]}\n\n'
       + "\n".join(lines)
   )
   parsed = await call_llm_json(client, prompt, tag="AI-YT", temperature=0.3)
   kits = parsed.get("kits", []) if isinstance(parsed, dict) else []
   kit_map = {str(k.get("video_id")): k for k in kits if k.get("video_id")}
   updates = []
   for v in top_vids:
       k = kit_map.get(v["video_id"])
       if k:
           rec = dict(v)
           rec["category"] = refine_category(v["title"], str(k.get("category") or rec.get("category") or "National"))
           if isinstance(rec.get("ai_kit"), dict) and rec["ai_kit"].get("spike_x"):
               k["spike_x"] = rec["ai_kit"]["spike_x"]
           rec["ai_kit"] = k
           updates.append(rec)
   if updates:
       safe_upsert(sb, "yt_videos", updates)
       print(f"[YT AI Kits V8.4] Enriched {len(updates)} fresh traction videos.")

# ============================================================================
# 8. 20-POINT TECHNICAL AUDIT + BATCHED AI COMPETITOR DIFF (ZERO 429 DROPS!)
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
       m["og_image_large"] = w_val >= 1200 or (w_val == 0 and bool(m["og_image_url"]))
       m["og_aspect_16_9"] = bool((w_val and h_val and 1.55 <= (w_val / h_val) <= 1.95) or w_val == 0)

       first_img = body.find("img") if body else None
       is_lazy = bool(first_img and (first_img.get("loading") or "").lower() == "lazy")
       m["hero_img_lazy"] = is_lazy
       m["hero_lcp_clean"] = (not is_lazy) and (m["html_kb"] <= 450)
       m["ttfb_ok"] = m["ttfb_sec"] is not None and m["ttfb_sec"] <= 0.95
       canon = soup.find("link", attrs={"rel": lambda v: v and "canonical" in (v if isinstance(v, list) else [v])})
       m["canonical_ok"] = bool(canon and canon.get("href", "").startswith("http"))
       m["indexable_mobile_ok"] = ("noindex" not in robots) and bool(soup.find("meta", attrs={"name": re.compile("viewport", re.I)}))

       h1s = soup.find_all("h1")
       h1_text = clean_text(h1s[0].get_text(" ", strip=True)) if h1s else ""
       text_ctx["h1"] = h1_text
       m["h1_len"] = len(h1_text)
       m["headline_ok"] = 35 <= len(h1_text) <= 105

       md = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
       md_txt = clean_text(md.get("content") or "") if md else ""
       text_ctx["meta_desc"] = md_txt
       m["meta_desc_len"] = len(md_txt)
       m["meta_desc_ok"] = 80 <= len(md_txt) <= 170

       h2_tags = body.find_all(["h2", "h3"]) if body else []
       text_ctx["h2s"] = [clean_text(h.get_text(" ", strip=True)) for h in h2_tags[:8]]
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

       ld_objs = extract_ld_objects(soup)
       ld_blob = " ".join(s.string or "" for s in soup.find_all("script", attrs={"type": "application/ld+json"}))
       news_obj = next((o for o in ld_objs if "NewsArticle" in str(o.get("@type", "")) or "Article" in str(o.get("@type", ""))), None)
       m["news_article_schema"] = bool(news_obj and news_obj.get("datePublished") and news_obj.get("image"))

       author_name, author_url = "", ""
       if news_obj and news_obj.get("author"):
           au = news_obj["author"][0] if isinstance(news_obj["author"], list) else news_obj["author"]
           if isinstance(au, dict):
               author_name, author_url = str(au.get("name") or "").strip(), str(au.get("url") or "").strip()
           elif isinstance(au, str):
               author_name = au.strip()
       m["author_name"] = author_name or "Missing"
       m["author_has_url"] = bool(author_url)
       m["author_publisher_schema"] = bool(author_name and len(author_name.split()) >= 2)

       pub = news_obj.get("publisher") if isinstance(news_obj, dict) else None
       m["publisher_entity_ok"] = bool(isinstance(pub, dict) and pub.get("logo") and news_obj.get("mainEntityOfPage"))
       m["date_modified_ok"] = bool(news_obj and news_obj.get("dateModified"))
       m["faq_or_video_schema"] = ("FAQPage" in ld_blob) or ("VideoObject" in ld_blob) or ("BreadcrumbList" in ld_blob)

       paras = [clean_text(p.get_text(" ", strip=True)) for p in paras_els]
       full_text = " ".join(paras)
       text_ctx["body_excerpt"] = full_text[:1500]
       words = len(full_text.split())
       m["word_count"] = words
       m["depth_ok"] = words >= 350
       m["avg_para_words"] = round(words / max(1, len(paras))) if paras else 0
       m["mobile_readability_ok"] = 15 <= m["avg_para_words"] <= 65

       m["lead_words"] = len(paras[0].split()) if paras else 0
       m["aeo_lead_ok"] = 18 <= m["lead_words"] <= 60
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
   own_articles = sorted([a for a in articles if a.get("is_own")], key=lambda x: x.get("published_at", ""), reverse=True)[:20]
   if not own_articles:
       return
   cutoff = now_utc() - timedelta(hours=3)
   existing = sb.table("own_article_audits").select("url_hash,audited_at,metrics").in_("url_hash", [a["url_hash"] for a in own_articles]).execute().data or []
   recent = {r["url_hash"] for r in existing if parse_iso_dt(r.get("audited_at")) > cutoff and isinstance(r.get("metrics"), dict) and r["metrics"].get("v83_ai_audited")}
   to_audit = [a for a in own_articles if a["url_hash"] not in recent][:12]
   if not to_audit:
       return

   own_to_comp = {c["own_url"]: (c.get("top_competitor_site"), c.get("top_competitor_url")) for c in clusters if c.get("own_url") and c.get("top_competitor_url")}
   now_iso = now_utc().isoformat()

   sem = asyncio.Semaphore(5)
   async def fetch_pair(a: Dict[str, Any]):
       async with sem:
           m, own_ctx = await fetch_structural_page(client, a["url"])
           comp_site, comp_url = own_to_comp.get(a["url"], (None, None))
           comp_ctx = {}
           if comp_url:
               _, comp_ctx = await fetch_structural_page(client, comp_url)
           return a, m, own_ctx, comp_site, comp_url, comp_ctx

   fetched = await asyncio.gather(*(fetch_pair(a) for a in to_audit))

   ai_map: Dict[str, Dict[str, Any]] = {}
   for b_idx in range(0, len(fetched), 4):
       batch = fetched[b_idx:b_idx + 4]
       blocks = []
       for a, m, own_ctx, comp_site, comp_url, comp_ctx in batch:
           blk = (
               f"=== ID: {a['url_hash']} ===\n"
               f"OWN H1: {own_ctx.get('h1') or a['title']}\n"
               f"OWN Meta: {own_ctx.get('meta_desc')}\n"
               f"OWN H2s: {own_ctx.get('h2s')}\n"
               f"OWN Author: {m.get('author_name')}\n"
               f"OWN Body: {own_ctx.get('body_excerpt', '')[:850]}\n"
           )
           if comp_ctx.get("h1"):
               blk += f"COMPETITOR ({comp_site}) H1: {comp_ctx.get('h1')}\nCOMPETITOR Body: {comp_ctx.get('body_excerpt', '')[:650]}\n"
           blocks.append(blk)

       prompt = (
           "You are Senior Google Discover & SEO Editor for a Hindi News Portal.\n"
           f"ALLOWED CATEGORIES (choose exact one, use UP Election / MP / CG / Jobs & Schemes / Entertainment accurately): {json.dumps(CATEGORIES)}\n"
           "Audit EVERY article block below.\n"
           'Return ONLY valid JSON: {"audits": [{"id": "<exact ID>", "category": "...", "is_clickbait_or_curiosity_gap": true/false, '
           '"clickbait_reason": "short Hinglish reason if true else empty", '
           '"is_generic_author": true/false (true ONLY if author is Desk/Admin/Staff/Missing, false for real person names), '
           '"competitor_did_we_missed": [3 concrete facts/angles/quotes/tables/FAQs competitor covered or readers expect that our article missed], '
           '"upgraded_h1_discover": "Exact rewritten Hindi Devanagari H1 (48-78ch, zero clickbait, entity-rich)", '
           '"upgraded_meta_desc": "Exact 120-150ch Hindi meta description", '
           '"missing_h2_faqs": [2-3 Hindi question H2s to add right now]}]}\n\n'
           + "\n".join(blocks)
       )
       res = await call_llm_json(client, prompt, tag=f"AI-RESCUE-B{b_idx // 4 + 1}", temperature=0.2) or {}
       for item in (res.get("audits") or []):
           if isinstance(item, dict) and item.get("id"):
               ai_map[str(item["id"])] = item
       await asyncio.sleep(1.5)

   audit_rows: List[Dict[str, Any]] = []
   for idx, (a, m, own_ctx, comp_site, comp_url, _) in enumerate(fetched):
       ai_res = ai_map.get(a["url_hash"], {})
       is_cb = bool(ai_res.get("is_clickbait_or_curiosity_gap"))
       m["no_clickbait_ok"] = not is_cb
       m["clickbait_reason"] = str(ai_res.get("clickbait_reason") or "")
       m["v83_ai_audited"] = bool(ai_res)
       if is_cb:
           m["pillar_seo"] = max(0, m["pillar_seo"] - 7)
           m["score"] = max(0, m["score"] - 7)

       blockers = []
       if is_cb:
           blockers.append(f"AI Clickbait/Mismatch: {m['clickbait_reason'] or 'Vague/clickbait framing'}")
       if m["h1_len"] > 105:
           blockers.append(f"H1 Too Long ({m['h1_len']}ch > 105ch)")
       if m["og_width"] > 0 and m["og_width"] < 1200:
           blockers.append(f"OG Image {m['og_width']}px (<1200px)")
       if not m["max_image_preview"]:
           blockers.append("Missing max-image-preview:large")
       if m["hero_img_lazy"]:
           blockers.append("Hero <img> lazy-loaded")
       if not m["author_publisher_schema"] or ai_res.get("is_generic_author"):
           blockers.append(f"Generic/Missing Author: '{m['author_name']}'")
       m["blockers"] = blockers

       vision = {}
       if idx < 4 and own_ctx.get("og_image_url"):
           vision = await call_gemini_vision_thumbnail(client, own_ctx["og_image_url"], own_ctx.get("h1") or a["title"])
           if vision:
               m["thumbnail_vision"] = vision

       is_ready = m["score"] >= 75 and len(blockers) == 0
       cat = refine_category(a["title"], str(ai_res.get("category") or "National"))
       rescue_pkg = {
           "category": cat, "competitor_site": comp_site or "", "competitor_url": comp_url or "",
           "competitor_did_we_missed": ai_res.get("competitor_did_we_missed") or [],
           "upgraded_h1_discover": ai_res.get("upgraded_h1_discover") or "",
           "upgraded_meta_desc": ai_res.get("upgraded_meta_desc") or "",
           "missing_h2_faqs": ai_res.get("missing_h2_faqs") or [],
           "thumbnail_vision": vision,
           "body_excerpt": own_ctx.get("body_excerpt", "")[:500],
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
       ai_ok = sum(1 for r in audit_rows if r["metrics"].get("v83_ai_audited"))
       print(f"[Published Rescue V8.4] Audited {len(audit_rows)} own articles ({ai_ok} with full AI Diff & Rewrite).")

# ============================================================================
# 9. MAIN ENTRYPOINT (STAGGERED AI WAVES -> ZERO RATE-LIMIT DROPS!)
# ============================================================================

async def main():
   print(f"[START V8.4] Keys loaded — Gemini:{len(get_key_pool('GEMINI_API_KEY'))}, Groq:{len(get_key_pool('GROQ_API_KEY'))}, SerpApi:{len(get_key_pool('SERPAPI_KEY'))}, Apify:{len(get_key_pool('APIFY_TOKEN'))}")
   sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
   purge_stale_tables(sb)

   async with httpx.AsyncClient(http2=True) as client:
       await discover_live_llm_models(client)
       yt_videos, web_articles, x_tweets = await asyncio.gather(
           run_youtube_pulse(client, sb),
           run_web_spider(client, sb),
           run_apify_x_feed(client, sb),
       )
       prelim_clusters = cluster_and_compute_lifecycle(web_articles, yt_videos, [], sb)
       serp_bundle = await run_serpapi_realtime_arsenal(client, sb, prelim_clusters)
       clusters = cluster_and_compute_lifecycle(web_articles, yt_videos, serp_bundle.get("active_trends", []), sb)
       own_articles = [a for a in web_articles if a.get("is_own")]

       # Wave 1: Desk + YouTube + Categorisation
       await asyncio.gather(
           ai_categorize_all_entities(client, sb, clusters, yt_videos),
           run_ai_uncovered_desk_kits(client, sb, clusters, x_tweets, own_articles, serp_bundle),
           run_ai_youtube_kits(client, sb, yt_videos),
       )
       # Wave 2: Batched Published Diff (Zero 429 RPM collision with Wave 1!)
       await run_published_rescue_and_competitor_diff(client, sb, web_articles, clusters)

   sb.table("system_status").update({
       "last_run_at": now_utc().isoformat(),
       "web_count_48h": len(web_articles),
       "yt_count_48h": len(yt_videos),
   }).eq("id", 1).execute()
   print("[DONE] V8.4 Precision-Hardened Real-Time Newsroom OS cycle complete.")

if __name__ == "__main__":
   asyncio.run(main())
