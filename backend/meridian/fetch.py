"""
Polite, cached HTTP for all external data.

- Identifies the project in the User-Agent.
- Caches every response on disk with a TTL, so repeated runs do not re-download.
- On failure, falls back to the last cached copy and reports it as stale.
- Records every request in FETCH_LOG, published on /sources for transparency.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx

from meridian.paths import HTTP_CACHE_DIR

USER_AGENT = (
    "Mozilla/5.0 (compatible; MeridianResearchBot/0.1; "
    "+https://github.com/JakubKopczynskii/france-political-intelligence)"
)
# Some official sites (e.g. the Bank of England database) reject unknown agents.
BROWSER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

OFFLINE = False                # when True, serve only from the disk cache (any age)
_MIN_INTERVAL_S = 1.0          # at most one request per host per second
_last_hit: dict[str, float] = {}


@dataclass
class FetchRecord:
    host: str
    url: str
    ok: bool
    from_cache: bool
    stale: bool
    status: int | None
    fetched_at: str
    error: str | None = None


FETCH_LOG: list[FetchRecord] = []


class FetchError(RuntimeError):
    pass


def _cache_paths(url: str):
    key = hashlib.sha256(url.encode()).hexdigest()[:32]
    return HTTP_CACHE_DIR / f"{key}.bin", HTTP_CACHE_DIR / f"{key}.json"


def _throttle(host: str) -> None:
    wait = _MIN_INTERVAL_S - (time.monotonic() - _last_hit.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    _last_hit[host] = time.monotonic()


def get(url: str, ttl_hours: float = 12, browser_agent: bool = False, timeout: float = 60) -> bytes:
    """Return the body of `url`, using the disk cache when fresh enough.

    Raises FetchError only when the network fails AND no cached copy exists.
    """
    HTTP_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    body_path, meta_path = _cache_paths(url)
    host = urlparse(url).netloc
    now = datetime.now(timezone.utc)

    if body_path.exists() and meta_path.exists():
        meta = json.loads(meta_path.read_text())
        age_h = (now - datetime.fromisoformat(meta["fetched_at"])).total_seconds() / 3600
        if age_h < ttl_hours or OFFLINE:
            FETCH_LOG.append(FetchRecord(host, url, True, True, False, meta.get("status"), meta["fetched_at"]))
            return body_path.read_bytes()

    if OFFLINE:
        FETCH_LOG.append(FetchRecord(host, url, False, False, False, None, now.isoformat(), "offline: not cached"))
        raise FetchError(f"{url}: offline mode and no cached copy")
    _throttle(host)
    headers = {"User-Agent": BROWSER_AGENT if browser_agent else USER_AGENT, "Accept": "*/*"}
    try:
        with httpx.Client(follow_redirects=True, timeout=timeout, headers=headers) as client:
            resp = client.get(url)
            resp.raise_for_status()
            body = resp.content
            if not body:
                raise FetchError("empty response body")
        body_path.write_bytes(body)
        meta_path.write_text(json.dumps({"url": url, "fetched_at": now.isoformat(), "status": resp.status_code}))
        FETCH_LOG.append(FetchRecord(host, url, True, False, False, resp.status_code, now.isoformat()))
        return body
    except Exception as exc:  # network, HTTP status, TLS
        err = f"{type(exc).__name__}: {str(exc)[:200]}"
        if body_path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text())
            FETCH_LOG.append(FetchRecord(host, url, False, True, True, meta.get("status"), meta["fetched_at"], err))
            return body_path.read_bytes()
        FETCH_LOG.append(FetchRecord(host, url, False, False, False, None, now.isoformat(), err))
        raise FetchError(f"{url}: {err}") from exc


def fetch_log_summary() -> list[dict]:
    """One row per host: requests, failures, whether any data came from a stale cache."""
    by_host: dict[str, dict] = {}
    for r in FETCH_LOG:
        h = by_host.setdefault(r.host, {"host": r.host, "requests": 0, "failures": 0, "stale_fallbacks": 0,
                                        "last_success": None, "last_error": None})
        h["requests"] += 1
        if r.ok and not r.stale:
            h["last_success"] = max(h["last_success"] or "", r.fetched_at)
        if not r.ok:
            h["failures"] += 1
            h["last_error"] = r.error
        if r.stale:
            h["stale_fallbacks"] += 1
    return sorted(by_host.values(), key=lambda x: x["host"])


def as_dicts() -> list[dict]:
    return [asdict(r) for r in FETCH_LOG]
