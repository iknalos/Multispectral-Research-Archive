"""Merge hand-researched lab and evidence files (research/*.json) into data/ for the site build."""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def key(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def pi_keys(lab):
    import unicodedata
    out = set()
    for p in lab.get("pis", []):
        s = unicodedata.normalize("NFKD", p).encode("ascii", "ignore").decode().lower()
        parts = re.sub(r"\(.*?\)", " ", s).replace(".", " ").split()
        if len(parts) >= 2:
            out.add(parts[0][0] + " " + parts[-1])
    return out


def merge_into(a, b):
    """Merge lab b into a (same group found by two researchers)."""
    for k in ("areas", "hardware"):
        a[k] = list(dict.fromkeys((a.get(k) or []) + (b.get(k) or [])))
    seen = {w.get("evidence_url") for w in a.get("current_work") or []}
    a["current_work"] = (a.get("current_work") or []) + [w for w in b.get("current_work") or [] if w.get("evidence_url") not in seen]
    a["pis"] = list(dict.fromkeys((a.get("pis") or []) + (b.get("pis") or [])))
    a["close_range"] = bool(a.get("close_range") or b.get("close_range"))
    if len(b.get("focus") or "") > len(a.get("focus") or ""):
        a["focus"] = b["focus"]


def main():
    labs = []
    for p in sorted(glob.glob(os.path.join(ROOT, "research", "labs_*.json"))):
        for lab in json.load(open(p, encoding="utf8")):
            if not lab.get("url") or not lab.get("url_checked"):
                continue
            lab.pop("url_checked", None)
            pk = pi_keys(lab)
            hit = None
            for other in labs:
                same_name = key(other.get("name")) == key(lab.get("name")) and key(other.get("institution")) == key(lab.get("institution"))
                if same_name or (pk & pi_keys(other)):
                    hit = other
                    break
            if hit:
                merge_into(hit, lab)
            else:
                labs.append(lab)
    for lab in labs:
        lab["current_work"] = sorted(lab.get("current_work") or [], key=lambda w: -(w.get("year") or 0))[:5]
    labs.sort(key=lambda l: (l.get("country_name") or "", l.get("institution") or ""))
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    json.dump(labs, open(os.path.join(ROOT, "data", "labs_curated.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    ev = []
    p = os.path.join(ROOT, "research", "evidence_rgb_vs_spectral.json")
    if os.path.exists(p):
        for e in json.load(open(p, encoding="utf8")):
            if e.get("url_checked") and e.get("quote"):
                e.pop("url_checked", None)
                ev.append(e)
    json.dump(ev, open(os.path.join(ROOT, "data", "evidence_curated.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(len(labs), "labs,", len(ev), "evidence items")


if __name__ == "__main__":
    main()
