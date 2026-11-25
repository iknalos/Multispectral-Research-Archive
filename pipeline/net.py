"""Small HTTP helpers shared by all sources (stdlib only, so the GitHub Action needs no installs)."""
import gzip
import json
import os
import time
import urllib.error
import urllib.request

UA = "multispectral-research-archive/1.0 (+https://github.com/iknalos/Multispectral-Research-Archive)"


class BudgetExceeded(Exception):
    """OpenAlex daily budget for this IP/key is used up."""


def fetch(url, headers=None, timeout=90, tries=4, accept_json=True):
    h = {"User-Agent": UA}
    if accept_json:
        h["Accept"] = "application/json"
    if headers:
        h.update(headers)
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return data, r.headers
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429 and "openalex" in url:
                body = e.read()[:400].decode("utf8", "replace")
                if "budget" in body.lower() or "credits" in body.lower() or "insufficient" in body.lower():
                    raise BudgetExceeded(body)
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(4 * (attempt + 1) ** 2)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
            time.sleep(4 * (attempt + 1) ** 2)
    raise last


def fetch_json(url, **kw):
    data, headers = fetch(url, **kw)
    return json.loads(data), headers


def openalex_key():
    return os.environ.get("OPENALEX_API_KEY", "").strip()
