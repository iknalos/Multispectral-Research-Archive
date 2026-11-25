"""DB -> static JSON for the GitHub Pages site (docs/data)."""
import collections
import datetime as dt
import json
import os
import re
import shutil
import unicodedata

import taxonomy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "data")
AREA_IDX = taxonomy.AREA_INDEX
PL_CODE = {"sat": "s", "air": "a", "uav": "u", "close": "c", "micro": "m", "phone": "p"}
K_CODE = {"ms": "m", "hs": "h", "rgbt": "t"}
SR_CODE = {"uv": "u", "vis": "v", "nir": "n", "swir": "s", "thermal": "t"}


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def authors_short(r):
    au = r.get("au") or []
    if not au:
        return ""
    na = r.get("na") or len(au)
    if na <= 3:
        return ", ".join(au)
    last = None
    ax = r.get("ax") or []
    if ax and na > 5:
        last = ax[-1].split("|")[2] if len(ax[-1].split("|")) > 2 else None
    s = ", ".join(au[:3])
    if last and last not in au[:3]:
        return s + f" … {last} ({na})"
    return s + f" et al. ({na})"


def row(r, snippet=False):
    o = {"i": r["id"], "t": r.get("t"), "d": r.get("d") or "", "v": r.get("v") or "", "a": authors_short(r),
         "c": r.get("c") or 0, "u": r.get("u") or ""}
    if r.get("pdf"):
        o["p"] = r["pdf"]
    A = [AREA_IDX[a] for a in r.get("A", []) if a in AREA_IDX]
    if A:
        o["A"] = A
    pl = "".join(PL_CODE[p] for p in r.get("pl", []) if p in PL_CODE)
    if pl:
        o["pl"] = pl
    k = "".join(K_CODE[x] for x in r.get("k", []) if x in K_CODE)
    if k:
        o["k"] = k
    if r.get("nm"):
        o["nm"] = r["nm"][:6]
    sr = "".join(SR_CODE[x] for x in r.get("sr", []) if x in SR_CODE)
    if sr:
        o["sr"] = sr
    if r.get("cam"):
        o["cam"] = r["cam"]
    if r.get("ev"):
        o["e"] = 1
    if r.get("oa"):
        o["o"] = r["oa"]
    if r.get("cc"):
        o["cc"] = ",".join(r["cc"][:8])
    if r.get("ty") == "preprint":
        o["pre"] = 1
    if r.get("ty") == "review":
        o["rev"] = 1
    if r.get("rf"):  # white reference: f = reference-free, i = light handled automatically, u = uses one
        o["rf"] = r["rf"]
        if r.get("rfs"):
            o["rs"] = r["rfs"]
    if snippet and r.get("s"):
        o["s"] = r["s"]
    return o


def norm_name(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]+", " ", s)
    return " ".join(s.split())


def name_variants(full):
    n = norm_name(full).split()
    if not n:
        return set()
    out = {" ".join(n)}
    if len(n) >= 2:
        out.add(n[0] + " " + n[-1])
        out.add(n[0][0] + " " + n[-1])
    return out


def news_date(r, launch, today):
    d = (r.get("d") or "")[:10]
    fs = r.get("fs") or ""
    if fs and fs > launch:
        # added after launch: new if its publication date is not ancient
        return fs if d >= (dt.date.fromisoformat(today) - dt.timedelta(days=365)).isoformat() else None
    return d if d <= today else today


def build(db, health=None, launch="2026-11-25", geo=None):
    today = dt.date.today().isoformat()
    recs = list(db.recs.values())
    recs.sort(key=lambda r: (r.get("d") or ""), reverse=True)
    d30 = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    d7 = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    d2y = (dt.date.today() - dt.timedelta(days=730)).isoformat()
    geo = geo or {}

    if os.path.isdir(os.path.join(OUT, "area")):
        shutil.rmtree(os.path.join(OUT, "area"))
    if os.path.isdir(os.path.join(OUT, "inst")):
        shutil.rmtree(os.path.join(OUT, "inst"))

    # ---- news flags
    news = {}
    for r in recs:
        nd = news_date(r, launch, today)
        if nd and nd >= d30:
            news[r["id"]] = nd

    # ---- areas
    by_area = collections.defaultdict(list)
    for r in recs:
        for a in r.get("A", []):
            by_area[a].append(r)
    areas_meta = []
    for slug, g, name, desc, _, _ in taxonomy.AREAS:
        rows = by_area.get(slug, [])
        years = collections.Counter(r.get("y") for r in rows if r.get("y"))
        cams = collections.Counter(c for r in rows for c in r.get("cam", []))
        areas_meta.append({
            "slug": slug, "g": g, "name": name, "desc": desc, "n": len(rows),
            "new30": sum(1 for r in rows if r["id"] in news),
            "y": {str(y): n for y, n in sorted(years.items()) if y >= 1990},
            "close": sum(1 for r in rows if set(r.get("pl", [])) & {"close", "micro", "phone"}),
            "rgb": sum(1 for r in rows if r.get("ev")),
            "rff": sum(1 for r in rows if r.get("rf") == "f"),
            "rfi": sum(1 for r in rows if r.get("rf") == "i"),
            "cams": cams.most_common(5),
        })
        dump(os.path.join(OUT, "area", f"{slug}.json"), [row(r) for r in rows])

    # ---- news / recent
    recent = sorted((r for r in recs if r["id"] in news), key=lambda r: news[r["id"]], reverse=True)
    rec_rows = []
    for r in recent[:4000]:
        o = row(r, snippet=True)
        o["nd"] = news[r["id"]]
        rec_rows.append(o)
    dump(os.path.join(OUT, "recent.json"), rec_rows)

    # ---- global search index
    # [id, title, date, areas, url, venue, cites, authors, platform, kind, countries, rgb-flag, openalex-id,
    #  white-reference code, white-reference sentence]
    def trow(r):
        o = row(r)
        t = [o["i"], o["t"], o["d"][:7], o.get("A", []), o["u"], o["v"], o["c"], o["a"], o.get("pl", ""),
             o.get("k", ""), o.get("cc", ""), o.get("e", 0), o.get("o", "")]
        if o.get("rf"):
            t += [o["rf"], o.get("rs", "")]
        return t
    dump(os.path.join(OUT, "titles.json"), [trow(r) for r in recs])

    # ---- white reference (reference-free / light handled automatically / uses a reference), with the deciding sentence
    dump(os.path.join(OUT, "reference.json"), [row(r) for r in recs if r.get("rf")])

    # ---- RGB vs spectral evidence (auto)
    ev_rows = []
    for r in recs:
        if r.get("ev"):
            o = row(r)
            o["ev"] = r["ev"]
            ev_rows.append(o)
    curated_ev = []
    p = os.path.join(ROOT, "data", "evidence_curated.json")
    if os.path.exists(p):
        curated_ev = json.load(open(p, encoding="utf8"))
    dump(os.path.join(OUT, "evidence.json"), {"curated": curated_ev, "auto": ev_rows})

    # ---- instruments
    inst_meta = []
    by_inst = collections.defaultdict(list)
    for r in recs:
        for c in r.get("cam", []):
            by_inst[c].append(r)
    for key, disp, cat, _ in taxonomy.INSTRUMENTS:
        rows = by_inst.get(key, [])
        years = collections.Counter(r.get("y") for r in rows if r.get("y"))
        ac = collections.Counter(a for r in rows for a in r.get("A", []))
        inst_meta.append({"key": key, "name": disp, "cat": cat, "n": len(rows),
                          "n2y": sum(1 for r in rows if (r.get("d") or "") >= d2y),
                          "y": {str(y): n for y, n in sorted(years.items()) if y >= 2000},
                          "areas": ac.most_common(4)})
        if rows:
            dump(os.path.join(OUT, "inst", f"{key}.json"), [row(r) for r in rows])

    # ---- institutions + researchers (auto, last 24 months)
    inst_cnt = collections.Counter()
    inst_all = collections.Counter()
    inst_areas = collections.defaultdict(collections.Counter)
    inst_recent = collections.defaultdict(list)
    inst_auth = collections.defaultdict(collections.Counter)
    auth_cnt = collections.Counter()
    auth_name = {}
    auth_inst = collections.defaultdict(collections.Counter)
    auth_areas = collections.defaultdict(collections.Counter)
    auth_recent = {}
    country_cnt = collections.Counter()
    name_to_auth = collections.defaultdict(set)
    for r in recs:
        recent2y = (r.get("d") or "") >= d2y
        for i in r.get("in", []):
            inst_all[i] += 1
            if recent2y:
                inst_cnt[i] += 1
                for a in r.get("A", []):
                    inst_areas[i][a] += 1
                if len(inst_recent[i]) < 4:
                    inst_recent[i].append({"t": r.get("t"), "u": r.get("u"), "d": r.get("d")})
        if recent2y:
            for c in r.get("cc", []):
                country_cnt[c] += 1
        for x in r.get("ax", []):
            parts = x.split("|")
            aid = parts[0]
            nm = parts[2] if len(parts) > 2 else ""
            if nm:
                auth_name.setdefault(aid, nm)
                for v in name_variants(nm):
                    name_to_auth[v].add(aid)
            if recent2y:
                auth_cnt[aid] += 1
                if parts[1]:
                    auth_inst[aid][parts[1]] += 1
                    inst_auth[parts[1]][aid] += 1
                for a in r.get("A", []):
                    auth_areas[aid][a] += 1
                if aid not in auth_recent:
                    auth_recent[aid] = {"t": r.get("t"), "u": r.get("u"), "d": r.get("d")}
    institutions = []
    for i, n in inst_cnt.most_common(1500):
        g = geo.get(i) or {}
        institutions.append({
            "id": i, "name": g.get("name") or db.inst_names.get(i) or i, "cc": g.get("cc"), "city": g.get("city"),
            "lat": g.get("lat"), "lng": g.get("lng"), "type": g.get("type"), "home": g.get("home"),
            "n2y": n, "n": inst_all[i], "areas": inst_areas[i].most_common(4), "recent": inst_recent[i],
            "people": [auth_name.get(a, a) for a, _ in inst_auth[i].most_common(5)],
        })
    researchers = []
    for aid, n in auth_cnt.most_common(800):
        ii = auth_inst[aid].most_common(1)
        iid = ii[0][0] if ii else None
        g = geo.get(iid) or {}
        researchers.append({
            "id": aid, "name": auth_name.get(aid, aid), "inst": g.get("name") or db.inst_names.get(iid) or "",
            "cc": g.get("cc"), "n2y": n, "areas": auth_areas[aid].most_common(3), "recent": auth_recent.get(aid),
        })

    # ---- curated labs -> latest archive papers of their PIs
    curated = []
    p = os.path.join(ROOT, "data", "labs_curated.json")
    if os.path.exists(p):
        curated = json.load(open(p, encoding="utf8"))
    by_author = collections.defaultdict(list)
    wanted = set()
    for lab in curated:
        for pi in lab.get("pis", []):
            for v in name_variants(pi):
                wanted |= name_to_auth.get(v, set())
    if wanted:
        for r in recs:
            for x in r.get("ax", []):
                aid = x.split("|")[0]
                if aid in wanted and len(by_author[aid]) < 8:
                    by_author[aid].append(r)
    for lab in curated:
        inst_words = set(norm_name(lab.get("institution", "")).split()) - {"of", "the", "university", "and", "de", "institute", "for"}
        hits = {}
        for pi in lab.get("pis", []):
            cands = set()
            for v in name_variants(pi):
                cands |= name_to_auth.get(v, set())
            best = []
            for aid in cands:
                inst_ids = [k for k, _ in auth_inst[aid].most_common(3)]
                inst_names = " ".join(norm_name((geo.get(k) or {}).get("name") or db.inst_names.get(k) or "") for k in inst_ids)
                overlap = len(inst_words & set(inst_names.split()))
                if overlap or len(cands) == 1:
                    best.append((overlap, auth_cnt[aid], aid))
            best.sort(reverse=True)
            for _, _, aid in best[:2]:
                for r in by_author.get(aid, []):
                    hits[r["id"]] = r
        papers = sorted(hits.values(), key=lambda r: r.get("d") or "", reverse=True)[:5]
        lab["archive_papers"] = [{"t": r.get("t"), "u": r.get("u"), "d": r.get("d"), "v": r.get("v")} for r in papers]

    dump(os.path.join(OUT, "labs.json"), {"curated": curated, "institutions": institutions, "researchers": researchers,
                                          "countries": country_cnt.most_common()})

    # ---- manifest
    src_cnt = collections.Counter(s for r in recs for s in r.get("src", []))
    manifest = {
        "updated": dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z", "today": today, "launch": launch,
        "total": len(recs), "new7": sum(1 for v in news.values() if v >= d7), "new30": len(news),
        "close": sum(1 for r in recs if set(r.get("pl", [])) & {"close", "micro", "phone"}),
        "rgb": len(ev_rows), "groups": taxonomy.GROUPS, "areas": areas_meta,
        "ref": {c: sum(1 for r in recs if r.get("rf") == c) for c in "fiu"},
        "instruments": inst_meta, "sources": dict(src_cnt),
        "years": {str(y): n for y, n in sorted(collections.Counter(r.get("y") for r in recs if r.get("y")).items()) if y >= 1990},
        "labs": len(curated), "institutions": len(inst_cnt), "health": health or {},
    }
    dump(os.path.join(OUT, "manifest.json"), manifest)
    return manifest
