# -*- coding: utf-8 -*-
"""SMARTEDTV — VAST client for Kodi (Clickadilla, Spot #1508180).

Python twin of smartedtv/js/vast.js. Fetches the VAST tag over TLS
(minimum TLS 1.2, verified) with Chrome/Android-compatible headers,
parses the XML and fires tracking beacons.

Guarantees (same contract as the web client):
- No-fill (empty XML, minimal <VAST> without <Ad>, <VAST><Error>)
  resolves as {"nofill": True} — never raises, never blocks playback.
- Network failure / timeout resolves as {"error": ...} so the caller
  falls back immediately to the main channel/VOD (no black screen).

Playback itself is done by the caller with xbmc.Player; this module
only fetches, parses and tracks. Exact VOD resume (save position
before the pre-roll, seek back after) is the caller's job — see
default.py and docs/HANDOFF.md.
"""
import ssl
import urllib.request
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET

VAST_TAG = "https://vast.yomeno.xyz/vast?spot_id=1508180"
AD_CODE_ID = "474056"
AD_CODE_NAME = "SMARTED"
DEFAULT_TIMEOUT = 8
MAX_WRAPPERS = 5

# Chrome for Android (Pixel 7) — avoids handshake/EOF blocks on
# ad servers that reject non-browser user agents.
CHROME_UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7 Build/TQ3A.230805.001) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 "
    "Mobile Safari/537.36"
)

HEADERS = {
    "User-Agent": CHROME_UA,
    "Accept": "application/xml,text/xml,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    "Accept-Encoding": "identity",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}


def _tls_context():
    """Verified TLS context with minimum TLS 1.2."""
    ctx = ssl.create_default_context()
    try:
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    except AttributeError:
        ctx.options |= ssl.OP_NO_TLSv1 | ssl.OP_NO_TLSv1_1
    return ctx


def fetch_vast(tag_url=VAST_TAG, timeout=DEFAULT_TIMEOUT):
    """Fetch the VAST XML. Returns text, or raises on network error."""
    req = urllib.request.Request(tag_url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=_tls_context()) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _parse_clock(text):
    """'HH:MM:SS.mmm' | 'MM:SS' | 'SS' -> float seconds or None."""
    if not text:
        return None
    parts = text.strip().split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        if len(parts) == 1:
            return float(parts[0])
    except ValueError:
        return None
    return None


def _parse_offset(text):
    """VAST skipoffset: '00:00:05' -> {'type':'time','seconds':5};
    '25%' -> {'type':'percent','value':25}; else None."""
    if not text:
        return None
    text = text.strip()
    if text.endswith("%"):
        try:
            return {"type": "percent", "value": float(text[:-1])}
        except ValueError:
            return None
    sec = _parse_clock(text)
    return {"type": "time", "seconds": sec} if sec is not None else None


def _text(el, tag):
    child = el.find(".//" + tag) if el is not None else None
    return (child.text or "").strip() if child is not None and child.text else ""


def _integer(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def choose_media_file(files):
    """Prefer progressive MP4, highest width first; else first file."""
    if not files:
        return None
    mp4 = [f for f in files if "mp4" in (f.get("type") or "").lower()
           or (f.get("url") or "").split("?")[0].endswith(".mp4")]
    pool = mp4 or files
    return sorted(pool, key=lambda f: f.get("width") or 0, reverse=True)[0]


def parse_vast(xml_text):
    """Parse VAST XML text.

    Returns {"ads": [...], "nofill": bool, "reason": str|None,
    "error_code": str|None}. NEVER raises on no-fill / empty /
    malformed input — those resolve as nofill so the caller can
    fall back cleanly to the main content.
    """
    empty = {"ads": [], "nofill": True, "reason": "empty", "error_code": None}
    if not xml_text or not xml_text.strip():
        return empty
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return {"ads": [], "nofill": True, "reason": "malformed", "error_code": None}

    ad_els = root.findall(".//Ad")
    err = root.find(".//Error")
    if not ad_els and err is not None:
        return {"ads": [], "nofill": True, "reason": "vast-error",
                "error_code": err.get("code") or (err.text or "").strip() or None}

    if not ad_els:
        return {"ads": [], "nofill": True, "reason": "no-ad", "error_code": None}

    ads = []
    for ad_el in ad_els:
        tracking = {}
        for tr in ad_el.findall(".//Tracking"):
            ev, url = tr.get("event"), (tr.text or "").strip()
            if ev and url:
                tracking.setdefault(ev, []).append(url)
        tracking["error"] = tracking.get("error", []) + [
            (el.text or "").strip() for el in ad_el.findall(".//Error")
            if (el.text or "").strip()]
        media_files = []
        for mf in ad_el.findall(".//MediaFile"):
            media_files.append({
                "url": (mf.text or "").strip(),
                "type": mf.get("type") or "",
                "delivery": mf.get("delivery") or "",
                "width": _integer(mf.get("width")),
                "height": _integer(mf.get("height")),
                "bitrate": _integer(mf.get("bitrate")),
            })
        linear = ad_el.find(".//Linear")
        ads.append({
            "id": ad_el.get("id") or "",
            "ad_system": _text(ad_el, "AdSystem"),
            "ad_title": _text(ad_el, "AdTitle"),
            "duration": _parse_clock(_text(ad_el, "Duration")),
            "skip_offset": _parse_offset(linear.get("skipoffset")) if linear is not None else None,
            "media_files": media_files,
            "media_file": choose_media_file(media_files),
            "click_through": _text(ad_el, "ClickThrough"),
            "wrapper_url": _text(ad_el, "VASTAdTagURI"),
            "impressions": [(i.text or "").strip() for i in ad_el.findall(".//Impression") if (i.text or "").strip()],
            "tracking": tracking,
        })
    return {"ads": ads, "nofill": False, "reason": None, "error_code": None}


def fire(url, error_code=None):
    """Fire-and-forget tracking beacon. Never raises."""
    if not url:
        return
    if error_code is not None:
        url = url.replace("[ERRORCODE]", str(error_code))
    import random
    import datetime
    cachebuster = str(random.randint(10000000, 99999999))
    url = url.replace("[CACHEBUSTER]", cachebuster).replace("[CACHEBUSTING]", cachebuster)
    url = url.replace("[TIMESTAMP]", urllib.parse.quote(
        datetime.datetime.now(datetime.timezone.utc).isoformat()))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": CHROME_UA})
        urllib.request.urlopen(req, timeout=5, context=_tls_context()).close()
    except Exception:
        pass  # tracking must never break playback


def fire_all(urls, error_code=None):
    import threading

    def send():
        for url in urls or []:
            fire(url, error_code=error_code)

    threading.Thread(target=send, daemon=True).start()


def play_preroll_or_fallback(tag_url=VAST_TAG, timeout=DEFAULT_TIMEOUT, on_event=None):
    """Fetch + parse + select the first ad (no playback beacons yet).

    Returns {"outcome": "ad"|"nofill"|"error", "ad": ad|None, ...}.
    NEVER raises: any failure resolves as nofill/error so the caller
    can fall back immediately to the main channel/VOD.
    """
    impressions, tracking, seen = [], {}, set()
    url = tag_url
    for depth in range(MAX_WRAPPERS + 1):
        if urllib.parse.urlparse(url).scheme not in ("http", "https") or url in seen:
            return {"outcome": "error", "reason": "invalid-or-cyclic-wrapper", "ad": None}
        seen.add(url)
        try:
            parsed = parse_vast(fetch_vast(url, timeout=timeout))
        except Exception as exc:
            return {"outcome": "error", "reason": str(exc), "ad": None}
        if not parsed["ads"]:
            return {"outcome": "nofill", "reason": parsed["reason"],
                    "error_code": parsed["error_code"], "ad": None}
        ad = parsed["ads"][0]
        impressions.extend(ad["impressions"])
        for event, urls in ad["tracking"].items():
            tracking.setdefault(event, []).extend(urls)
        if ad["wrapper_url"]:
            if depth == MAX_WRAPPERS:
                return {"outcome": "error", "reason": "wrapper-limit", "ad": None}
            url = urllib.parse.urljoin(url, ad["wrapper_url"])
            continue
        if not ad["media_file"] or not ad["media_file"]["url"]:
            return {"outcome": "nofill", "reason": "no-mediafile", "ad": None}
        ad["impressions"], ad["tracking"] = impressions, tracking
        return {"outcome": "ad", "ad": ad}
    return {"outcome": "error", "reason": "wrapper-limit", "ad": None}
