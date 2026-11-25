"""Daily update: fetch new papers from OpenAlex, arXiv, Europe PMC and Crossref, merge, rebuild site data.

python pipeline/update.py                 # normal daily run (GitHub Action)
python pipeline/update.py --import-cache _cache/openalex_kw   # one-off: load a local backfill cache
python pipeline/update.py --no-fetch      # rebuild docs/data from the DB only
Env: OPENALEX_API_KEY (optional; free key = $1/day budget instead of $0.10 shared per IP).
"""
import argparse
import datetime as dt
import glob
import gzip
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_site  # noqa: E402
import openalex as oa  # noqa: E402
import sources  # noqa: E402
from records import DB, from_openalex  # noqa: E402

ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
STATE = os.path.join(DATA, "state")
LAUNCH = "2026-11-25"


def load_json(p, default):
    try:
        return json.load(open(p, encoding="utf8"))
    except (OSError, ValueError):
        return default


def save_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def run_source(health, name, fn):
    t0 = time.time()
    try:
        n, new = fn()
        health[name] = {"ok": True, "fetched": n, "new": new, "secs": round(time.time() - t0)}
    except Exception as e:  # keep going: one broken source must not stop the others
        traceback.print_exc()
        health[name] = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}", "secs": round(time.time() - t0)}
    print(name, health[name], flush=True)


def ingest(db, raws, fs=None):
    new = 0
    for raw in raws:
        if fs:
            raw["_fs"] = fs
        if db.upsert(raw) == "new":
            new += 1
    return new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--import-cache", action="append", default=[])
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--budget", type=float, default=None, help="OpenAlex USD to spend this run")
    a = ap.parse_args()

    t0 = time.time()
    db = DB(DATA).load()
    print("loaded", len(db.recs), "records", flush=True)
    health = {}
    if a.no_fetch:  # keep the last run's source status on the About page
        health = {k: v for k, v in load_json(os.path.join(ROOT, "docs", "data", "manifest.json"), {}).get("health", {}).items()
                  if not k.startswith("_history")}

    for cdir in a.import_cache:
        files = sorted(glob.glob(os.path.join(cdir, "*.json.gz")))
        new = 0
        for f in files:
            with gzip.open(f, "rt", encoding="utf8") as fh:
                for w in json.load(fh):
                    raw = from_openalex(w)
                    raw["_fs"] = LAUNCH
                    if db.upsert(raw) == "new":
                        new += 1
        print("imported", cdir, len(files), "pages", new, "new", flush=True)

    geo_p = os.path.join(DATA, "db", "inst_geo.json")
    geo = load_json(geo_p, {})

    if not a.no_fetch:
        key = oa.openalex_key()
        budget = a.budget if a.budget is not None else (0.9 if key else 0.085)
        meter = oa.Meter(budget)
        today = dt.date.today()

        def oa_recent():
            # keyword filter (cheap) over the last 60 days of publication dates
            frm = (today - dt.timedelta(days=60)).isoformat()
            n = new = 0
            for page, res, meta in oa.iter_paged(f"{oa.KW_FILTER},from_publication_date:{frm}", meter, 0.0001):
                n += len(res)
                new += ingest(db, [from_openalex(w) for w in res])
            return n, new

        def oa_search_recent():
            # text search catches papers OpenAlex did not tag with a spectral keyword (costs 10x more)
            frm = (today - dt.timedelta(days=21)).isoformat()
            n = new = 0
            for page, res, meta in oa.iter_paged(f"{oa.SEARCH_FILTER},from_publication_date:{frm}", meter, 0.001):
                n += len(res)
                new += ingest(db, [from_openalex(w) for w in res])
                if page >= 15:
                    break
            return n, new

        def oa_gapfill():
            # progressive all-time text-search pass, a little each day, resumable
            sp = os.path.join(STATE, "gapfill.json")
            st = load_json(sp, {})
            if st.get("complete"):
                return 0, 0
            reserve = 0.012
            gm = oa.Meter(max(0.0, budget - meter.spent - reserve))
            gm.remaining = meter.remaining
            if "slices" not in st:
                # planning = ~40 count queries at $0.001 each
                if gm.budget < 0.05 or (gm.remaining is not None and gm.remaining < 0.05):
                    return 0, 0
                st["slices"] = [{"from": x, "to": y, "n": c, "next": 1, "done": c == 0}
                                for x, y, c in oa.plan_slices(oa.SEARCH_FILTER, gm, 0.001,
                                                              hi=(today - dt.timedelta(days=22)).isoformat())]
                save_json(sp, st)
            n = new = 0
            for s in st["slices"]:
                if s["done"]:
                    continue
                f = f"{oa.SEARCH_FILTER},from_publication_date:{s['from']},to_publication_date:{s['to']}"
                for page, res, meta in oa.iter_paged(f, gm, 0.001, start_page=s["next"]):
                    n += len(res)
                    new += ingest(db, [from_openalex(w) for w in res], fs=LAUNCH)
                    s["next"] = page + 1
                    if len(res) < 200 or page * 200 >= s["n"]:
                        s["done"] = True
                if not s["done"]:
                    break
            st["complete"] = all(s["done"] for s in st["slices"])
            st["progress"] = round(sum(min(s["n"], (s["next"] - 1) * 200) if not s["done"] else s["n"] for s in st["slices"]) /
                                   max(1, sum(s["n"] for s in st["slices"])), 3)
            save_json(sp, st)
            meter.spent += gm.spent
            meter.remaining = gm.remaining
            return n, new

        def arxiv():
            raws = sources.arxiv_recent(max_results=600, stop_before=(today - dt.timedelta(days=10)).isoformat())
            return len(raws), ingest(db, raws)

        def epmc():
            raws = sources.epmc_range((today - dt.timedelta(days=14)).isoformat(), today.isoformat(), max_records=5000)
            return len(raws), ingest(db, raws)

        def crossref():
            raws = sources.crossref_recent(days=4)
            return len(raws), ingest(db, raws)

        run_source(health, "openalex", oa_recent)
        run_source(health, "openalex_search", oa_search_recent)
        run_source(health, "arxiv", arxiv)
        run_source(health, "europepmc", epmc)
        run_source(health, "crossref", crossref)
        run_source(health, "openalex_gapfill", oa_gapfill)

        def geo_fill():
            import collections
            d2y = (today - dt.timedelta(days=730)).isoformat()
            cnt = collections.Counter(i for r in db.recs.values() if (r.get("d") or "") >= d2y for i in r.get("in", []))
            missing = [i for i, _ in cnt.most_common(2000) if i not in geo][:1500]
            got = oa.institutions_geo(missing, meter)
            geo.update(got)
            save_json(geo_p, geo)
            return len(missing), len(got)

        run_source(health, "institutions", geo_fill)
        health["_openalex_spent_usd"] = round(meter.spent, 4)
        health["_openalex_remaining_usd"] = meter.remaining
        health["_gapfill_progress"] = load_json(os.path.join(STATE, "gapfill.json"), {}).get("progress")

    health["_added_this_run"] = len(db.added)
    health["_run_secs"] = round(time.time() - t0)
    db.save(all_years=bool(a.import_cache))
    if not os.path.exists(geo_p):
        save_json(geo_p, geo)

    hist_p = os.path.join(STATE, "history.json")
    hist = load_json(hist_p, [])
    if not a.no_fetch:
        hist.append({"date": dt.date.today().isoformat(), "added": len(db.added), "total": len(db.recs),
                     **{k: (v.get("new") if isinstance(v, dict) else v) for k, v in health.items()}})
        save_json(hist_p, hist[-120:])
    health["_history"] = hist[-30:]
    m = build_site.build(db, health=health, launch=LAUNCH, geo=geo)
    print("site built:", m["total"], "papers,", m["new30"], "new in 30 days,", len(db.added), "added this run", flush=True)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf8") as f:
            f.write(f"### Multispectral archive update\n\nTotal **{m['total']}** papers, **{len(db.added)}** added this run.\n\n")
            f.write("| source | ok | fetched | new | note |\n|---|---|---|---|---|\n")
            for k, v in health.items():
                if isinstance(v, dict):
                    f.write(f"| {k} | {v.get('ok')} | {v.get('fetched', '')} | {v.get('new', '')} | {v.get('error', '')} |\n")
            f.write(f"\nOpenAlex spent ${health.get('_openalex_spent_usd')} (remaining {health.get('_openalex_remaining_usd')}), "
                    f"gap-fill progress {health.get('_gapfill_progress')}\n")
    bad = [k for k, v in health.items() if isinstance(v, dict) and not v.get("ok")]
    if bad:
        print("::warning::sources failed: " + ", ".join(bad))


if __name__ == "__main__":
    main()
