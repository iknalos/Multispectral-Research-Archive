# Multispectral Research Archive

A browsable, daily-updated archive of multispectral and hyperspectral imaging research.

**Live site:** https://iknalos.github.io/Multispectral-Research-Archive/

- **Areas**: about 45 application and method areas (crop disease, fruit quality, food fraud, surgery, skin, forensics, camouflage, recycling, snapshot cameras, spectral reconstruction from RGB, and more). Click an area to get its full paper list, and click a paper to open it.
- **What's new**: papers published or added in the last 30 days.
- **RGB vs spectral**: curated head-to-head comparisons with the paper's own numbers, honest counter-examples, and every abstract that compares an RGB camera with a spectral one.
- **Reference-free**: studies where nobody had to capture a reference (no white, grey or dark reference, panel, Spectralon, PTFE, paraffin, separate sunlight measurement or ambient-light frame; onboard light sensors are fine). Every list also has a "White reference" filter. The tag is read from the abstract and the deciding sentence is shown, so most papers are "not stated".
- **Labs**: hand-researched groups worldwide (what they work on now, which cameras they use, an idea to try), plus rankings of the most active institutions and researchers rebuilt daily from the archive, and a map.
- **Cameras**: how often each camera, spectrometer or satellite is named, by year and area.
- **My test list**: save papers to reproduce, set your camera's wavelength range, and filter for papers that fit it. This is stored only in your browser.

## How it works

```
pipeline/update.py      daily job: fetch -> merge -> classify -> data/db/*.jsonl -> docs/data/*.json
pipeline/openalex.py    OpenAlex (keyword filter = cheap, text search = gap fill)
pipeline/sources.py     arXiv, Europe PMC, Crossref
pipeline/taxonomy.py    areas, platforms, wavelengths, camera names, RGB-comparison sentences
pipeline/reference.py   white-reference status (reference-free / light handled automatically / uses a reference)
pipeline/retag_reference.py  one-off: re-read that status for the whole DB from full abstracts
pipeline/build_site.py  static JSON for the site
pipeline/merge_curated.py  research/*.json (hand-researched labs + evidence) -> data/
docs/                   the GitHub Pages site (plain HTML/CSS/JS, no build step)
.github/workflows/daily.yml  runs every day at ~05:37 UTC
```

The pipeline uses only the Python standard library.

### Optional: OpenAlex API key

Without a key OpenAlex allows $0.10 of requests per day per IP address, which is enough for the daily update. A free key ($1/day) makes the slow full-text gap-fill pass finish in one day instead of several. Create one at https://openalex.org/settings/api, then add it as the repository secret `OPENALEX_API_KEY` (Settings → Secrets and variables → Actions).

### Run locally

```
python pipeline/update.py            # fetch + rebuild
python pipeline/update.py --no-fetch # rebuild site data only
cd docs && python -m http.server 8000
```

Areas are tagged automatically and can be wrong. Read the paper before relying on a tag.
