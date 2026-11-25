"""Re-read the white-reference status of every paper in the DB from its full abstract.

The DB keeps only a 320-character snippet, so full abstracts come from the local OpenAlex cache
(_cache/openalex_kw) and, for papers not in it, from OpenAlex (50 ids per request) and arXiv.
Papers with no reachable abstract are judged on title + snippet.

python pipeline/retag_reference.py [--cache _cache/openalex_kw] [--no-fetch]
"""
import argparse
import glob
import gzip
import json
import os
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import openalex as oa  # noqa: E402
import reference  # noqa: E402
from net import fetch, fetch_json  # noqa: E402
from records import DB  # noqa: E402

ROOT = os.path.dirname(HERE)


def short(u):
    return (u or "").rsplit("/", 1)[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.path.join(ROOT, "_cache", "openalex_kw"))
    ap.add_argument("--no-fetch", action="store_true")
    a = ap.parse_args()

    db = DB(os.path.join(ROOT, "data")).load()
    print("loaded", len(db.recs), flush=True)
    by_oa = {r["oa"]: r for r in db.recs.values() if r.get("oa")}

    abstracts = {}  # record id -> abstract
    for f in sorted(glob.glob(os.path.join(a.cache, "*.json.gz"))):
        with gzip.open(f, "rt", encoding="utf8") as fh:
            for w in json.load(fh):
                r = by_oa.get(short(w.get("id")))
                if r is not None and r["id"] not in abstracts:
                    abstracts[r["id"]] = oa.abstract_from_index(w.get("abstract_inverted_index"))
    print("abstracts from cache:", len(abstracts), flush=True)

    if not a.no_fetch:
        missing = [r for r in db.recs.values() if r["id"] not in abstracts]
        ids = [r["oa"] for r in missing if r.get("oa")]
        meter = oa.Meter(0.02)
        for i in range(0, len(ids), 50):
            if not meter.can_spend(0.0001):
                print("budget stop", flush=True)
                break
            q = {"filter": "ids.openalex:" + "|".join(ids[i:i + 50]), "per-page": 50, "select": "id,abstract_inverted_index"}
            key = oa.openalex_key()
            if key:
                q["api_key"] = key
            data, headers = fetch_json(oa.BASE + "?" + urllib.parse.urlencode(q, safe=":|,"))
            meter.note(headers)
            for w in data.get("results", []):
                r = by_oa.get(short(w.get("id")))
                if r is not None:
                    abstracts[r["id"]] = oa.abstract_from_index(w.get("abstract_inverted_index"))
        print("after OpenAlex fetch:", len(abstracts), "spent", round(meter.spent, 4), flush=True)

        ax = [r for r in missing if r.get("arxiv") and r["id"] not in abstracts]
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for i in range(0, len(ax), 100):
            chunk = ax[i:i + 100]
            url = "http://export.arxiv.org/api/query?" + urllib.parse.urlencode(
                {"id_list": ",".join(r["arxiv"] for r in chunk), "max_results": 100})
            body, _ = fetch(url, accept_json=False)
            root = ET.fromstring(body)
            got = {}
            for e in root.findall("a:entry", ns):
                aid = (e.findtext("a:id", "", ns) or "").rsplit("/abs/", 1)[-1].split("v")[0]
                got[aid] = " ".join((e.findtext("a:summary", "", ns) or "").split())
            for r in chunk:
                s = got.get(r["arxiv"].split("v")[0])
                if s:
                    abstracts[r["id"]] = s
            time.sleep(3)
        print("after arXiv fetch:", len(abstracts), flush=True)

    cnt = {"f": 0, "i": 0, "u": 0, None: 0}
    changed = 0
    for r in db.recs.values():
        ab = abstracts.get(r["id"]) or r.get("s") or ""
        code, _, sent = reference.ref_status(r.get("t") or "", ab, r.get("k") or [])
        cnt[code] += 1
        new = (code, sent[:400] if sent else None)
        if (r.get("rf"), r.get("rfs")) != new:
            changed += 1
            r.pop("rf", None)
            r.pop("rfs", None)
            if code:
                r["rf"], r["rfs"] = new
    print("reference-free", cnt["f"], "light handled automatically", cnt["i"], "uses reference", cnt["u"], "not stated", cnt[None],
          "| changed", changed, "| no full abstract", len(db.recs) - len(abstracts), flush=True)
    db.save(all_years=True)


if __name__ == "__main__":
    main()
