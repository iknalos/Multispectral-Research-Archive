"""Normalise source records, de-duplicate, classify and store them.

DB = data/db/<year>.jsonl, one compact JSON record per line, sorted by id (small daily git diffs).
"""
import datetime as dt
import glob
import json
import os
import re

import taxonomy
from openalex import abstract_from_index
from sources import clean, norm_doi

TODAY = dt.date.today().isoformat()
SKIP_TYPES = {"erratum", "paratext", "retraction", "editorial", "peer-review", "supplementary-materials", "grant", "libguides"}
TITLE_KEY_RE = re.compile(r"[^a-z0-9]+")


def title_key(t):
    k = TITLE_KEY_RE.sub("", (t or "").lower())
    return k[:140] if len(k) >= 25 else None


def short(i):
    return i.rsplit("/", 1)[-1] if i else i


def from_openalex(w):
    """OpenAlex work -> raw record."""
    pl = w.get("primary_location") or {}
    src = pl.get("source") or {}
    best = w.get("best_oa_location") or {}
    oa = w.get("open_access") or {}
    authors, ax, inst, inst_names, cc = [], [], [], {}, []
    auths = w.get("authorships") or []
    for j, a in enumerate(auths):
        au = a.get("author") or {}
        nm = au.get("display_name")
        if nm and j < 40:
            authors.append(nm)
        first_inst = None
        for ins in a.get("institutions") or []:
            iid = short(ins.get("id"))
            if not iid:
                continue
            first_inst = first_inst or iid
            if iid not in inst:
                inst.append(iid)
                inst_names[iid] = ins.get("display_name")
            c = ins.get("country_code")
            if c and c not in cc:
                cc.append(c)
        for c in a.get("countries") or []:
            if c and c not in cc:
                cc.append(c)
        if au.get("id") and (j < 5 or j == len(auths) - 1):
            ax.append(short(au["id"]) + "|" + (first_inst or "") + "|" + (nm or "").replace("|", " "))
    doi = norm_doi(w.get("doi"))
    url = ("https://doi.org/" + doi) if doi else (pl.get("landing_page_url") or w.get("id"))
    pdf = best.get("pdf_url") or None
    if not pdf and oa.get("oa_url") and oa.get("oa_url") != url:
        pdf = oa.get("oa_url")
    kw = [(k.get("display_name", "").lower(), k.get("score") or 0) for k in (w.get("keywords") or [])]
    pt = (w.get("primary_topic") or {}).get("display_name")
    arx = None
    if doi and doi.startswith("10.48550/arxiv."):
        arx = doi.split("arxiv.", 1)[1]
    return {
        "src": "openalex", "oa": short(w.get("id")), "arxiv": arx, "doi": doi,
        "title": clean(w.get("title")), "abstract": abstract_from_index(w.get("abstract_inverted_index")),
        "date": w.get("publication_date"), "year": w.get("publication_year"),
        "venue": clean(src.get("display_name")) or ("arXiv" if arx else ""), "type": w.get("type") or "article",
        "authors": authors, "ax": ax[:6], "inst": inst[:20], "inst_names": inst_names, "cc": cc[:12],
        "cites": w.get("cited_by_count") or 0, "url": url, "pdf": pdf, "kw": kw, "topic": pt,
        "lang": w.get("language"),
    }


def make_record(raw):
    """raw -> stored record (with classification). Returns None if not spectral imaging."""
    if (raw.get("type") or "") in SKIP_TYPES:
        return None
    title = raw.get("title") or ""
    if not title or len(title) < 12:
        return None
    ab = raw.get("abstract") or ""
    kws = [k for k, _ in raw.get("kw") or []]
    if raw.get("topic"):
        kws.append(raw["topic"].lower())
    if not taxonomy.is_spectral(title, ab, kws, raw.get("kw") or []):
        return None
    c = taxonomy.classify(title, ab, kws)
    if raw.get("oa"):
        rid = raw["oa"]
    elif raw.get("arxiv"):
        rid = "arXiv:" + raw["arxiv"]
    elif raw.get("pmid"):
        rid = raw["pmid"]
    else:
        rid = "doi:" + (raw.get("doi") or title_key(title) or title[:60])
    date = raw.get("date") or (f"{raw['year']}-01-01" if raw.get("year") else None)
    rec = {
        "id": rid, "oa": raw.get("oa"), "arxiv": raw.get("arxiv"), "pmid": raw.get("pmid"), "doi": raw.get("doi"),
        "t": title[:400], "d": date, "y": raw.get("year") or (int(date[:4]) if date else None),
        "v": (raw.get("venue") or "")[:140], "ty": raw.get("type"),
        "au": raw.get("authors", [])[:8], "na": len(raw.get("authors", [])),
        "ax": raw.get("ax", []), "in": raw.get("inst", []), "cc": raw.get("cc", []),
        "c": raw.get("cites") or 0, "u": raw.get("url"), "pdf": raw.get("pdf"),
        "src": [raw["src"]], "kw": kws[:6],
        "s": ab[:320], "fs": raw.get("_fs", TODAY),
    }
    rec.update(c)
    return {k: v for k, v in rec.items() if v not in (None, [], "")}


class DB:
    def __init__(self, root):
        self.root = root
        self.recs = {}
        self.by_doi, self.by_oa, self.by_arxiv, self.by_title, self.by_pmid = {}, {}, {}, {}, {}
        self.inst_names = {}
        self.dirty_years = set()
        self.added = []

    def load(self):
        for p in sorted(glob.glob(os.path.join(self.root, "db", "*.jsonl"))):
            with open(p, encoding="utf8") as f:
                for line in f:
                    if line.strip():
                        r = json.loads(line)
                        self._index(r)
        p = os.path.join(self.root, "db", "institutions.json")
        if os.path.exists(p):
            self.inst_names = json.load(open(p, encoding="utf8"))
        return self

    def _index(self, r):
        self.recs[r["id"]] = r
        if r.get("doi"):
            self.by_doi[r["doi"]] = r["id"]
        if r.get("oa"):
            self.by_oa[r["oa"]] = r["id"]
        if r.get("arxiv"):
            self.by_arxiv[r["arxiv"]] = r["id"]
        if r.get("pmid"):
            self.by_pmid[r["pmid"]] = r["id"]
        tk = title_key(r.get("t"))
        if tk:
            self.by_title.setdefault((tk, r.get("y")), r["id"])

    def find(self, rec):
        for key, idx in (("oa", self.by_oa), ("doi", self.by_doi), ("arxiv", self.by_arxiv), ("pmid", self.by_pmid)):
            v = rec.get(key)
            if v and v in idx:
                return idx[v]
        tk = title_key(rec.get("t"))
        if tk:
            for y in (rec.get("y"), (rec.get("y") or 0) - 1, (rec.get("y") or 0) + 1):
                if (tk, y) in self.by_title:
                    return self.by_title[(tk, y)]
        return None

    def upsert(self, raw):
        for iid, nm in (raw.get("inst_names") or {}).items():
            if nm:
                self.inst_names.setdefault(iid, nm)
        rec = make_record(raw)
        if not rec:
            return None
        hit = self.find(rec)
        if not hit:
            self._index(rec)
            self.dirty_years.add(rec.get("y"))
            self.added.append(rec["id"])
            return "new"
        old = self.recs[hit]
        changed = False
        # richer source wins for metadata; id and first-seen never change
        prefer_new = raw["src"] == "openalex" and "openalex" not in old.get("src", [])
        for k in ("oa", "doi", "arxiv", "pmid", "pdf"):
            if rec.get(k) and not old.get(k):
                old[k] = rec[k]
                changed = True
        if prefer_new:
            for k in ("au", "na", "ax", "in", "cc", "v", "kw", "A", "pl", "k", "nm", "sr", "cam"):
                if rec.get(k):
                    old[k] = rec[k]
            # a journal version replaces the preprint date / link
            if old.get("ty") == "preprint" and rec.get("ty") != "preprint":
                old["ty"], old["u"], old["d"], old["y"] = rec.get("ty"), rec.get("u"), rec.get("d"), rec.get("y")
            changed = True
        if rec.get("c", 0) > old.get("c", 0):
            old["c"] = rec["c"]
            changed = True
        if rec.get("ev") and not old.get("ev"):
            old["ev"] = rec["ev"]
            changed = True
        # white-reference status: a statement from the fuller abstract wins
        if rec.get("rf") and (not old.get("rf") or (prefer_new and rec["rf"] != old["rf"])):
            old["rf"], old["rfs"] = rec["rf"], rec.get("rfs")
            changed = True
        if rec.get("s") and len(rec["s"]) > len(old.get("s", "")):
            old["s"] = rec["s"]
            changed = True
        for s in rec["src"]:
            if s not in old.setdefault("src", []):
                old["src"].append(s)
                changed = True
        if changed:
            self._index(old)
            self.dirty_years.add(old.get("y"))
            return "updated"
        return "same"

    def save(self, all_years=False):
        os.makedirs(os.path.join(self.root, "db"), exist_ok=True)
        def fname(y):
            return "unknown" if not y else (str(y) if y >= 1990 else "pre1990")

        by_file = {}
        for r in self.recs.values():
            by_file.setdefault(fname(r.get("y")), []).append(r)
        dirty = {fname(y) for y in self.dirty_years}
        for name, rows in by_file.items():
            if not all_years and name not in dirty:
                continue
            rows.sort(key=lambda r: r["id"])
            with open(os.path.join(self.root, "db", f"{name}.jsonl"), "w", encoding="utf8", newline="\n") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
        with open(os.path.join(self.root, "db", "institutions.json"), "w", encoding="utf8") as f:
            json.dump(self.inst_names, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        self.dirty_years = set()
