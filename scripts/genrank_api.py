"""GenRank.com API v2 reader for the 챙김 build.

Only the Python standard library is used. The API key is read from the
GENRANK_API_KEY environment variable and is never written to disk or to the
built site. Responses are cached per week so a rebuild for the same edition
costs no API calls.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE_URL = "https://www.genrank.com/api/v2"
USER_AGENT = "chaenggim-site-builder/0.1 (GenRank contest entry; static site)"


class GenRankError(Exception):
    def __init__(self, message, status=None, code=None):
        super().__init__(message)
        self.status = status
        self.code = code


def _slug_for(path, params):
    raw = path + "?" + urllib.parse.urlencode(sorted((params or {}).items()))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


class GenRankClient:
    def __init__(self, api_key=None, cache_dir="data/cache", min_interval=None,
                 max_requests=None, timeout=40, verbose=True):
        self.api_key = (api_key or os.environ.get("GENRANK_API_KEY", "")).strip()
        if not self.api_key:
            raise GenRankError(
                "GENRANK_API_KEY is empty. Put the key in the environment (never in the repo).")
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.min_interval = float(
            min_interval if min_interval is not None
            else os.environ.get("GENRANK_MIN_INTERVAL", "2.2"))
        self.max_requests = int(max_requests or os.environ.get("GENRANK_MAX_REQUESTS", "900"))
        self.timeout = timeout
        self.verbose = verbose
        self.requests_made = 0
        self._last_call = 0.0
        self.limits = {}
        # When set (GENRANK_CACHE_ONLY=1), cached responses are used without any network call.
        # A missing cache entry raises GenRankError instead of hitting the API.
        self.cache_only = os.environ.get("GENRANK_CACHE_ONLY", "").strip() in ("1", "true", "yes")

    # ---- network -------------------------------------------------------
    def _wait_turn(self):
        gap = time.monotonic() - self._last_call
        if gap < self.min_interval:
            time.sleep(self.min_interval - gap)
        self._last_call = time.monotonic()

    def _request(self, path, params):
        if self.requests_made >= self.max_requests:
            raise GenRankError(f"request budget reached ({self.max_requests}); stopping to protect the daily quota")
        url = BASE_URL + path + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + self.api_key,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        })
        self._wait_turn()
        self.requests_made += 1
        if self.verbose:
            print(f"[genrank] GET {urllib.parse.unquote(url.replace(BASE_URL, ''))}", file=sys.stderr)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, dict(resp.headers), json.loads(body)
        except urllib.error.HTTPError as e:
            headers = dict(e.headers or {})
            try:
                body = json.loads(e.read().decode("utf-8"))
            except Exception:
                body = {}
            return e.code, headers, body

    # ---- cached get ----------------------------------------------------
    def get(self, path, params=None, week="shared", refresh=True):
        """Return the JSON body for a GET route.

        week: sub directory for the cache so each weekly edition keeps its own
              saved responses ("shared" for runs/models/categories lists).
        refresh: when False a cached copy from any week is returned without a
                 network call (used inside iterative discovery steps).
        """
        params = dict(params or {})
        params.setdefault("language", "ko") if path not in ("/methodology",) else None
        params = {k: v for k, v in params.items() if v is not None}
        cache_file = self.cache_dir / week / (_slug_for(path, params) + ".json")
        cached = None
        if cache_file.exists():
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
            except Exception:
                cached = None
        if cached is not None and (not refresh or self.cache_only):
            return cached["data"]
        if self.cache_only:
            raise GenRankError(f"cache_only mode: no cached response for {path}")

        attempt = 0
        while True:
            attempt += 1
            status, headers, body = self._request(path, params)
            self._remember_limits(headers)
            if status == 304 and cached is not None:
                cached["fetched_at"] = _now()
                cache_file.write_text(json.dumps(cached, ensure_ascii=False), encoding="utf-8")
                return cached["data"]
            if status == 200:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                payload = {"path": path, "params": params, "fetched_at": _now(),
                           "etag": headers.get("ETag"), "data": body}
                cache_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                return body
            if status == 304 and cached is None:
                # nothing stored yet; request again without conditional headers (none sent)
                raise GenRankError("304 without a cached copy", status=304)
            if status in (429, 503, 500, 502, 504) and attempt <= 3:
                wait = _retry_after(headers, body, default=5 if status != 429 else 20)
                if self.verbose:
                    print(f"[genrank] {status} — waiting {wait:.0f}s (attempt {attempt})", file=sys.stderr)
                time.sleep(min(wait, 95))
                continue
            code = body.get("code") if isinstance(body, dict) else None
            msg = body.get("error") if isinstance(body, dict) else None
            raise GenRankError(f"{status} {code or ''} {msg or ''} on {path}", status=status, code=code)

    def _remember_limits(self, headers):
        keys = ("X-RateLimit-Limit", "X-RateLimit-Remaining", "X-Quota-Limit",
                "X-Quota-Remaining", "X-Quota-Month-Limit", "X-Quota-Month-Remaining",
                "X-GenRank-Stale")
        for k in keys:
            if k in headers:
                self.limits[k] = headers[k]
        try:
            (self.cache_dir / "_limits.json").write_text(
                json.dumps(self.limits, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    # ---- common helpers ------------------------------------------------
    def latest_completed_week(self):
        """Read /runs and return the newest completed national ko week."""
        data = self.get("/runs", {"language": "ko", "scope": "national", "weeks": 4})
        runs = [r for r in data.get("runs", []) if r.get("status") == "completed"]
        if not runs:
            raise GenRankError("no completed weekly run reported by /runs")
        runs.sort(key=lambda r: r.get("week_start", ""), reverse=True)
        return runs[0]

    def models(self):
        return self.get("/models", {"language": "ko"})

    def categories(self, q=None, limit=1000):
        return self.get("/categories", {"language": "ko", "q": q, "limit": limit})

    def category_questions(self, key, limit=200):
        return self.get(f"/categories/{key}/questions", {"language": "ko", "limit": limit})

    def category_rankings(self, key, week=None, limit=10):
        return self.get(f"/categories/{key}/rankings",
                        {"language": "ko", "week": week, "limit": limit})

    def question_results(self, slug, week=None):
        return self.get(f"/questions/{slug}/results", {"language": "ko", "week": week})

    def entity_overview(self, entity_id, refresh=True):
        return self.get(f"/entities/{entity_id}/overview", {"language": "ko"}, refresh=refresh)


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _retry_after(headers, body, default=10):
    for k in ("Retry-After", "retry-after"):
        if headers.get(k):
            try:
                return float(headers[k])
            except ValueError:
                pass
    if isinstance(body, dict):
        v = body.get("retry_after_seconds")
        if isinstance(v, (int, float)):
            return float(v)
    return float(default)
