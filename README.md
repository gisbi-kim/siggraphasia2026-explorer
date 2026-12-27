# SIGGRAPH Asia 2026 Technical Papers Explorer

Browse **339 unique technical papers** scheduled across **55 topical sessions** at the [Kuala Lumpur Convention Centre](https://asia.siggraph.org/2026/plan-to-attend/general-information/), December 1–4, 2026. Snapshot checked December 27, 2026.

| Publication | Scheduled titles |
|---|---:|
| SIGGRAPH Asia conference proceedings | 220 |
| ACM Transactions on Graphics | 107 |
| SIGGRAPH conference proceedings | 12 |

The count measures presentations of distinct works in Kuala Lumpur. It includes journal and previously deferred papers, so it cannot be used to calculate an acceptance rate.

## Sources and counting

- The [official schedule](https://sa2026.conference-schedule.org/) provides titles, ordered authors, room, time, topical session and session keywords. The official presentation pages supply paper-specific affiliations. Each distinct affiliation label counts once per paper. Name and institution variants may persist. Times are local to Kuala Lumpur (UTC+8).
- The [official awards list](https://asia.siggraph.org/2026/program/award-winners/) identifies five Best Papers and five Honorable Mentions. Four Best Papers appeared both in a topical session and in the Best Paper session. Each is listed once under its topical session. The corresponding source link can show the award slot. The fifth winner, *Dynamic GPU Voxel Grids and Voxel-sequential Processing in NanoVDB*, was deferred to SIGGRAPH 2027 according to [Jiong Chen’s paper directory](https://jiongchen.github.io/siggraph-asia-2026-technical-papers/) and has no entry in this schedule. All five Honorable Mentions are included.
- DOI links were matched to the directory by normalized title and checked against the topical session. At collection time, [OpenAlex](https://openalex.org/) supplied bibliographic metadata for 337 DOIs and [Crossref](https://www.crossref.org/) for the other two. Three published titles differed in wording. The author lists confirmed those matches. The explorer retains programme titles.
- The index excludes Technical Communications, Art Papers, posters, other tracks, award replays, and discussion blocks. Only public bibliographic and schedule metadata are stored. The site contains no abstracts, full papers or supplementary files.

## Rebuild and verify

Use Python 3.10 or newer. A fresh build reads the schedule, DOI directory and 339 public presentation pages. The optional cache saves title, author and affiliation fields outside the site. Omit it to refresh all detail pages.

```sh
python -m pip install requests beautifulsoup4 lxml
python build.py --check
python build.py --cache ../siggraphasia-metadata
python -m http.server 8000
```

The first check validates the existing snapshot offline. The builder checks counts, titles, sessions, awards, dates, DOI formats and programme links before writing `data.json`. If the schedule changes, review those checks and independently confirm any new publication or award mappings. Preview the site at [localhost:8000](http://localhost:8000/).

## Using the explorer

[Open the explorer](https://gisbi-kim.github.io/siggraphasia2026-explorer/) · [All conferences](https://gisbi-kim.github.io/conference-explorers/) · [Trends](https://gisbi-kim.github.io/siggraphasia2026-explorer/#trends)

Use the search box to match every entered word across the public metadata. Choose a filter or select a name, session or chart bar to narrow the list. Copy link preserves the view and filters. Bookmarks are kept in this browser only. CSV exports all matching rows across pages.

The charts count distinct records per exact label. Names can have variants or refer to different people. Title terms are lowercased words with a common-word exclusion list. Counts reflect the indexed snapshot. They do not estimate acceptance rates.

The static frontend uses `index.html`, `style.css`, `app.js`, the APRL theme and mascot, and `data.json`. GitHub Pages serves the root of `main`. To verify a refresh, compare the total and session filters with the source, test search and bookmarks, and check that the row count of a filtered CSV matches the displayed total.
