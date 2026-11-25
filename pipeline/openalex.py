"""OpenAlex source.

Costs (Nov 2026): list request with a plain filter = $0.0001, with a text search = $0.001,
single-work lookup = free. No key = $0.10/day shared per IP; free key = $1/day.
The keyword filter below covers ~90% of what a title/abstract search finds, at 1/10 the cost,
so bulk/backfill uses keywords and the daily run adds a cheap search over recent dates.
"""
import gzip
import json
import os
import sys
import time
import urllib.parse

from net import BudgetExceeded, fetch_json, openalex_key

BASE = "https://api.openalex.org/works"
SELECT = ",".join([
    "id", "doi", "title", "publication_year", "publication_date", "type", "language",
    "primary_location", "open_access", "best_oa_location", "authorships", "cited_by_count",
    "abstract_inverted_index", "keywords", "primary_topic",
])
HERE = os.path.dirname(os.path.abspath(__file__))
KEYWORDS = json.load(open(os.path.join(HERE, "openalex_keywords.json")))
KW_FILTER = "keywords.id:" + "|".join(KEYWORDS)
SEARCH_FILTER = "title_and_abstract.search:multispectral|hyperspectral|multi-spectral|hyper-spectral"


class Meter:
    def __init__(self, budget_usd):
        self.budget = budget_usd
        self.spent = 0.0
        self.remaining = None
        self.requests = 0

    def note(self, headers):
        self.requests += 1
        try:
            self.spent += float(headers.get("X-RateLimit-Cost-USD") or 0)
        except ValueError:
            pass
        r = headers.get("X-RateLimit-Remaining-USD")
        if r is not None:
            try:
                self.remaining = float(r)
            except ValueError:
                pass

    def can_spend(self, cost):
        if self.spent + cost > self.budget:
            return False
        if self.remaining is not None and self.remaining < cost + 0.0005:
            return False
        return True


def iter_pages(filt, meter, cost_per_page, cursor="*", per_page=200, sort=None):
    """Yield (results, next_cursor, meta) pages until done or budget is reached."""
    key = openalex_key()
    while cursor:
        if not meter.can_spend(cost_per_page):
            return
        q = {"filter": filt, "per-page": per_page, "cursor": cursor, "select": SELECT}
        if sort:
            q["sort"] = sort
        if key:
            q["api_key"] = key
        url = BASE + "?" + urllib.parse.urlencode(q, safe=":|,*")
        try:
            data, headers = fetch_json(url)
        except BudgetExceeded as e:
            print("OpenAlex budget exhausted:", str(e)[:200], file=sys.stderr)
            return
        meter.note(headers)
        res = data.get("results") or []
        nxt = data.get("meta", {}).get("next_cursor")
        yield res, nxt, data.get("meta", {})
        if not res:
            return
        cursor = nxt
        time.sleep(0.15)


def abstract_from_index(inv):
    if not inv:
        return ""
    pos = []
    for word, idxs in inv.items():
        for i in idxs:
            pos.append((i, word))
    pos.sort()
    return " ".join(w for _, w in pos)


def institutions_geo(inst_ids, meter):
    """Look up lat/lng/country/type for institution ids (plain filter, 100 per request)."""
    out = {}
    key = openalex_key()
    ids = [i.split("/")[-1] for i in inst_ids]
    for k in range(0, len(ids), 100):
        chunk = ids[k:k + 100]
        if not meter.can_spend(0.0001):
            break
        q = {"filter": "openalex_id:" + "|".join(chunk), "per-page": 100,
             "select": "id,display_name,country_code,type,geo,homepage_url,ror"}
        if key:
            q["api_key"] = key
        url = "https://api.openalex.org/institutions?" + urllib.parse.urlencode(q, safe=":|,")
        try:
            data, headers = fetch_json(url)
        except BudgetExceeded:
            break
        meter.note(headers)
        for r in data.get("results", []):
            g = r.get("geo") or {}
            out[r["id"].split("/")[-1]] = {
                "name": r.get("display_name"), "cc": r.get("country_code"), "type": r.get("type"),
                "city": g.get("city"), "lat": g.get("latitude"), "lng": g.get("longitude"),
                "home": r.get("homepage_url"),
            }
        time.sleep(0.15)
    return out


def count(filt, meter):
    key = openalex_key()
    q = {"filter": filt, "per-page": 1, "select": "id"}
    if key:
        q["api_key"] = key
    data, headers = fetch_json(BASE + "?" + urllib.parse.urlencode(q, safe=":|,*"))
    meter.note(headers)
    return data["meta"]["count"]


def iter_paged(filt, meter, cost_per_page, start_page=1, per_page=200):
    """page= paging (works without a key, up to 10,000 results per filter)."""
    key = openalex_key()
    page = start_page
    while page <= 50:
        if not meter.can_spend(cost_per_page):
            return
        q = {"filter": filt, "per-page": per_page, "page": page, "select": SELECT}
        if key:
            q["api_key"] = key
        url = BASE + "?" + urllib.parse.urlencode(q, safe=":|,*")
        try:
            data, headers = fetch_json(url)
        except BudgetExceeded as e:
            print("OpenAlex budget exhausted:", str(e)[:200], file=sys.stderr)
            return
        meter.note(headers)
        res = data.get("results") or []
        yield page, res, data.get("meta", {})
        if len(res) < per_page:
            return
        page += 1
        time.sleep(0.12)


def plan_slices(base_filt, meter, cost, lo="1960-01-01", hi=None, limit=9800):
    """Split publication-date range until each slice has <= limit works."""
    import datetime as dt
    hi = hi or dt.date.today().isoformat()
    out = []
    stack = [(lo, hi)]
    while stack:
        a, b = stack.pop()
        n = count(f"{base_filt},from_publication_date:{a},to_publication_date:{b}", meter)
        if n <= limit or a == b:
            out.append((a, b, n))
            continue
        da, db = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
        mid = da + (db - da) / 2
        stack.append((a, mid.isoformat()))
        stack.append(((mid + dt.timedelta(days=1)).isoformat(), b))
    return sorted(out)


def backfill_to_cache(cache_dir, filt, cost, budget, lo="1960-01-01", hi=None):
    """Resumable slice harvest; each page saved gzipped so it is never paid for twice."""
    os.makedirs(cache_dir, exist_ok=True)
    state_p = os.path.join(cache_dir, "state.json")
    meter = Meter(budget)
    state = json.load(open(state_p)) if os.path.exists(state_p) else {}
    if "slices" not in state:
        state = {"slices": [{"from": a, "to": b, "n": n, "next": 1, "done": n == 0}
                            for a, b, n in plan_slices(filt, meter, 0.0001, lo, hi)]}
        json.dump(state, open(state_p, "w"), indent=0)
        print("planned", len(state["slices"]), "slices", sum(s["n"] for s in state["slices"]), "works", flush=True)
    t0 = time.time()
    pages = 0
    for s in state["slices"]:
        if s["done"]:
            continue
        f = f"{filt},from_publication_date:{s['from']},to_publication_date:{s['to']}"
        for page, res, meta in iter_paged(f, meter, cost, start_page=s["next"]):
            with gzip.open(os.path.join(cache_dir, f"{s['from']}_{s['to']}_p{page:02d}.json.gz"), "wt", encoding="utf8") as fh:
                json.dump(res, fh)
            s["next"] = page + 1
            if len(res) < 200 or page * 200 >= s["n"]:
                s["done"] = True
            json.dump(state, open(state_p, "w"), indent=0)
            pages += 1
            if pages % 20 == 0:
                left = sum(1 for x in state["slices"] if not x["done"])
                print(f"{pages} pages, slices left {left}, spent ${meter.spent:.4f}, remaining ${meter.remaining}, {time.time() - t0:.0f}s", flush=True)
        if not s["done"]:
            break
    left = [x for x in state["slices"] if not x["done"]]
    print("stopped; slices left", len(left), "spent", round(meter.spent, 4), "remaining", meter.remaining, flush=True)
    return state


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--mode", choices=["kw", "search"], default="kw")
    ap.add_argument("--extra", default="", help="extra filter, e.g. ,from_publication_date:2026-01-01")
    ap.add_argument("--budget", type=float, default=0.07)
    a = ap.parse_args()
    filt = (KW_FILTER if a.mode == "kw" else SEARCH_FILTER) + a.extra
    backfill_to_cache(a.cache, filt, 0.0001 if a.mode == "kw" else 0.001, a.budget)
