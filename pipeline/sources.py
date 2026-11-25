"""arXiv, Europe PMC and Crossref sources. Each returns a list of normalised raw records:
{"src", "oa", "arxiv", "pmid", "doi", "title", "abstract", "date", "year", "venue", "type",
 "authors": [names], "ax": ["A..|I.."], "inst": [ids], "inst_names": {id: name}, "cc": [codes],
 "cites", "url", "pdf", "kw": [(name, score)]}
"""
import datetime as dt
import html
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET

from net import fetch, fetch_json

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def clean(s):
    if not s:
        return ""
    s = html.unescape(TAG_RE.sub(" ", s))
    return WS_RE.sub(" ", s).strip()


def norm_doi(d):
    if not d:
        return None
    d = d.strip().lower()
    for p in ("https://doi.org/", "http://doi.org/", "http://dx.doi.org/", "https://dx.doi.org/", "doi:"):
        if d.startswith(p):
            d = d[len(p):]
    return d or None


# ---------------------------------------------------------------- arXiv
ARXIV_Q = ('(abs:multispectral OR abs:hyperspectral OR ti:multispectral OR ti:hyperspectral OR abs:"spectral imaging" '
           'OR abs:"multi-spectral" OR abs:"imaging spectroscopy" OR ti:"spectral imaging")')
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def arxiv_recent(max_results=400, stop_before=None):
    out = []
    start = 0
    while start < max_results:
        n = min(200, max_results - start)
        url = ("http://export.arxiv.org/api/query?" + urllib.parse.urlencode({
            "search_query": ARXIV_Q, "start": start, "max_results": n,
            "sortBy": "submittedDate", "sortOrder": "descending"}))
        data, _ = fetch(url, accept_json=False, timeout=120)
        root = ET.fromstring(data)
        entries = root.findall("a:entry", NS)
        if not entries:
            break
        oldest = None
        for e in entries:
            aid = e.findtext("a:id", "", NS).rsplit("/abs/", 1)[-1]
            aid = re.sub(r"v\d+$", "", aid)
            pub = e.findtext("a:published", "", NS)[:10]
            oldest = pub
            doi = e.findtext("arxiv:doi", None, NS)
            jref = e.findtext("arxiv:journal_ref", None, NS)
            cat = e.find("arxiv:primary_category", NS)
            authors = [clean(a.findtext("a:name", "", NS)) for a in e.findall("a:author", NS)]
            out.append({
                "src": "arxiv", "arxiv": aid, "doi": norm_doi(doi) or f"10.48550/arxiv.{aid}".lower(),
                "title": clean(e.findtext("a:title", "", NS)), "abstract": clean(e.findtext("a:summary", "", NS)),
                "date": pub, "year": int(pub[:4]) if pub else None,
                "venue": clean(jref) if jref else "arXiv" + (f" ({cat.get('term')})" if cat is not None else ""),
                "type": "preprint", "authors": authors, "ax": [], "inst": [], "inst_names": {}, "cc": [],
                "cites": 0, "url": f"https://arxiv.org/abs/{aid}", "pdf": f"https://arxiv.org/pdf/{aid}", "kw": [],
            })
        start += n
        if stop_before and oldest and oldest < stop_before:
            break
        time.sleep(3.2)
    return out


# ---------------------------------------------------------------- Europe PMC
EPMC_Q = ('(TITLE:multispectral OR ABSTRACT:multispectral OR TITLE:hyperspectral OR ABSTRACT:hyperspectral '
          'OR TITLE:"multi-spectral" OR ABSTRACT:"multi-spectral" OR TITLE:"spectral imaging" OR ABSTRACT:"spectral imaging")')


def epmc_range(date_from, date_to, max_records=20000):
    out = []
    cursor = "*"
    q = f"{EPMC_Q} AND FIRST_PDATE:[{date_from} TO {date_to}]"
    while cursor and len(out) < max_records:
        url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({
            "query": q, "format": "json", "pageSize": 1000, "resultType": "core", "cursorMark": cursor}))
        d, _ = fetch_json(url, timeout=120)
        res = d.get("resultList", {}).get("result", [])
        for r in res:
            authors, cc = [], []
            for a in (r.get("authorList") or {}).get("author", [])[:40]:
                nm = a.get("fullName") or " ".join(x for x in [a.get("firstName"), a.get("lastName")] if x)
                if nm:
                    authors.append(nm)
            pdate = r.get("firstPublicationDate") or (str(r.get("pubYear")) + "-01-01" if r.get("pubYear") else None)
            ji = (r.get("journalInfo") or {}).get("journal") or {}
            venue = ji.get("title") or ((r.get("bookOrReportDetails") or {}).get("publisher")) or (
                "Preprint" if r.get("source") == "PPR" else "")
            pdf = None
            for u in (r.get("fullTextUrlList") or {}).get("fullTextUrl", []):
                if u.get("documentStyle") == "pdf" and u.get("availabilityCode") in ("OA", "F"):
                    pdf = u.get("url")
                    break
            pmid = r.get("pmid")
            doi = norm_doi(r.get("doi"))
            src_id = pmid or r.get("id")
            url_ = (f"https://doi.org/{doi}" if doi else
                    f"https://europepmc.org/article/{r.get('source')}/{r.get('id')}")
            kws = [(k.lower(), 1.0) for k in (r.get("keywordList") or {}).get("keyword", [])[:10]]
            out.append({
                "src": "epmc", "pmid": f"{r.get('source')}:{src_id}", "doi": doi,
                "title": clean(r.get("title")), "abstract": clean(r.get("abstractText")),
                "date": pdate, "year": int(pdate[:4]) if pdate else None, "venue": clean(venue),
                "type": "preprint" if r.get("source") == "PPR" else ("review" if "review" in str(r.get("pubTypeList", "")).lower() else "article"),
                "authors": authors, "ax": [], "inst": [], "inst_names": {}, "cc": cc,
                "cites": r.get("citedByCount") or 0, "url": url_, "pdf": pdf, "kw": kws,
            })
        nxt = d.get("nextCursorMark")
        if not res or nxt == cursor:
            break
        cursor = nxt
        time.sleep(0.5)
    return out


# ---------------------------------------------------------------- Crossref
def crossref_recent(days=4, queries=("multispectral", "hyperspectral", "spectral imaging"), rows=1000):
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    out = []
    for qq in queries:
        url = ("https://api.crossref.org/works?" + urllib.parse.urlencode({
            "query.bibliographic": qq, "filter": f"from-created-date:{since}", "rows": rows,
            "select": "DOI,title,container-title,published,issued,created,author,abstract,is-referenced-by-count,URL,link,type,subject"}))
        try:
            d, _ = fetch_json(url, timeout=120)
        except Exception as e:  # noqa
            print("crossref fail", qq, e)
            continue
        for it in d.get("message", {}).get("items", []):
            title = clean((it.get("title") or [""])[0])
            if not title:
                continue
            dp = ((it.get("published") or it.get("issued") or it.get("created") or {}).get("date-parts") or [[None]])[0]
            if not dp or dp[0] is None:
                continue
            date = "%04d-%02d-%02d" % (dp[0], dp[1] if len(dp) > 1 else 1, dp[2] if len(dp) > 2 else 1)
            authors = []
            for a in (it.get("author") or [])[:40]:
                nm = " ".join(x for x in [a.get("given"), a.get("family")] if x) or a.get("name")
                if nm:
                    authors.append(nm)
            pdf = None
            for l in it.get("link") or []:
                if "pdf" in (l.get("content-type") or ""):
                    pdf = l.get("URL")
                    break
            t = it.get("type") or "article"
            out.append({
                "src": "crossref", "doi": norm_doi(it.get("DOI")), "title": title,
                "abstract": clean(it.get("abstract")), "date": date, "year": dp[0],
                "venue": clean((it.get("container-title") or [""])[0]),
                "type": {"journal-article": "article", "proceedings-article": "article", "posted-content": "preprint",
                         "book-chapter": "book-chapter"}.get(t, t),
                "authors": authors, "ax": [], "inst": [], "inst_names": {}, "cc": [],
                "cites": it.get("is-referenced-by-count") or 0, "url": "https://doi.org/" + it.get("DOI"), "pdf": None,
                "kw": [(s.lower(), 0.6) for s in (it.get("subject") or [])[:6]],
            })
        time.sleep(1)
    return out
