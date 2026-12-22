# Language AI Resource Explorer — MVP design

Date: 2026-12-19
Status: approved by user 2026-12-19; implementation in progress

## 1. Intent

A static, policy-facing web explorer that helps World Bank economists and public sector specialists see **which languages — and therefore which countries and regions — have little digital text data for AI**, and where related languages might share technical approaches. It integrates existing research data (BYOL, FineWeb2, Glottolog, OPUS, EQUATE, Joshi et al. 2020, NLLB / Meta OMT resource levels, URIEL+, UN census language tables). It is not a readiness index, a ranking, or a new data repository.

Inputs: `Language_AI_Resource_Explorer_Wireframe.html` (navigation and information hierarchy reference; its numbers are fake) and `Language_AI_Resource_Explorer_Claude_Code_Prompt.md` (requirements reference; this document supersedes it where they differ).

## 2. Goals, non-goals, anti-goals

**Goals**
- Overview, country/region profiles and language profiles with search, filters, a BYOL-style scatterplot, tier distribution, sortable tables, CSV export and stable deep links.
- A reproducible Python pipeline that pulls pinned source releases, harmonises identifiers on Glottocode, classifies languages, validates, and emits a versioned static publication bundle plus curated tables.
- Deployable as a static site on Posit Connect at a content subpath; Databricks job wrapper for scheduled runs in MEGA.
- Production-grade code with end-to-end and integration tests as the primary safety net.

**Non-goals (MVP)**
- Benchmark-based capability evidence (translation / retrieval / interaction). The UI section exists with an honest empty state.
- WALS / Grambank feature browsing, Hugging Face / ATLAS catalogue counts (see §4.7).
- Historical time series. The bundle and tables carry release metadata so history can accumulate from now on.

**Anti-goals** — the product fails if it:
- Presents a composite score, ranking, or implies a country is "failing".
- Shows fabricated, imputed or silently defaulted values; conflates missing with zero or with "very low".
- Sums overlapping quantities (global speakers across countries, OPUS corpora as unique pairs).
- Looks like a vibe-coded dashboard: emoji, decorative badges, gradients, filler copy.

## 3. Constraints

- Static SPA only: no app server, no runtime calls to Databricks/UC or any third-party host. All assets (fonts, Plotly) bundled.
- Must work at an arbitrary Posit Connect subpath and from a plain local static server → relative base, hash routing.
- Only redistributable data is published. Every source has a `redistributable` flag in the source registry; export fails closed if a non-redistributable field would be published.
- Secrets (Posit API key) only via environment / Databricks secret scope. Tests need no secrets and no network.
- MEGA catalog/schema names, cluster policies and Posit content GUID are parameters, never assumed.

## 4. Data

### 4.1 Verified sources (checked programmatically on 2026-12-19)

| Source | Access | Licence | Pinned release | Used for |
|---|---|---|---|---|
| Glottolog CLDF | GitHub release `glottolog/glottolog-cldf` (`cldf/languages.csv`, `cldf/values.csv`) | CC BY 4.0 | v5.4 (2026-11-10) | Language universe, Glottocode↔ISO 639-3, family, classification path, country associations (ISO2), endangerment (AES) |
| FineWeb2 language distribution | `huggingface/fineweb-2/fineweb2-language-distribution.csv` (raw GitHub, pinned commit) | ODC-By 1.0 | commit SHA recorded at fetch | Monolingual word counts per language × script subset |
| BYOL language digital presence | `microsoft/byol/data/language_digital_presence.csv` (pinned commit) | MIT | commit SHA recorded at fetch | Global speaker estimates, English corpus size, BYOL k-means cluster (reference only) |
| World Bank country API | `api.worldbank.org/v2/country?format=json` | CC BY 4.0 | retrieval date = region version | Country names, ISO2/ISO3, WB region |
| OPUS API | `opus.nlpl.eu/opusapi/?source=xx&target=en&version=latest` (one request per language) | Metadata freely available; corpora licences vary (we publish counts only) | retrieval date | English-paired raw alignment pairs per corpus |
| EQUATE | **Manual**: CSV downloaded by the user from equate-index.ai into `data/manual/equate/` (site returns 503 to scripts and to fetchers) | CC BY-SA 4.0 (per the paper, arXiv 2602.12018). User confirmed 2026-12-19 that it may be published in this internal tool with proper attribution; raw CSV committed under `data/manual/equate/` | file checksum + user-supplied version | AI Resources sub-index and its underlying measures only (language-level per the paper) |
| Joshi et al. 2020 taxonomy | `lang2tax.txt` (name,class 0–5; 2,485 rows). Pinned copy in `microsoft/Vibhasha` (MIT); original at microsoft.github.io/linguisticdiversity | MIT (copy); cite ACL 2020 paper | commit SHA | Historical class, reference only |
| NLLB 2022 resource level | Table 1 of arXiv 2207.04672 (PDF only; no LaTeX source). One-time extraction script (`pdftotext -layout`) → committed CSV `data/reference/nllb_2022_table1.csv` with provenance; verified 204 rows (54 High / 150 Low) | Paper CC BY-SA 4.0 (facts from published table) | arXiv v3 PDF sha256 | High/Low (<1M parallel sentences) |
| Meta OMT resource level | `facebookresearch/bouquet` `src/bouquet_eval/metaeval/resource_levels.py` (`LANG2RESOURCELEVEL`, 617 language_script codes, 5 levels on primary parallel-sentence counts: zero <1k, very low <40k, low <1M, mid <50M, high ≥50M) | MIT | commit SHA | Current parallel-data level, successor to NLLB definition |
| URIEL+ | PyPI `urielplus` 1.3.3 / `LeeLanguageLab/URIELPlus` (bundled feature databases + `uriel_glottocode_map.csv`) | CC BY-SA 4.0 | package version | Typological / genetic / geographic distances, feature coverage |
| Glottolog alternate names | Glottolog CLDF `cldf/names.csv` | CC BY 4.0 | v5.4 | Name matching for Joshi and UN census language labels |
| UN Demographic Yearbook, table 27 "Population by language, sex and urban/rural residence" | UNdata `data.un.org` POP datamart, 43,861 records. **The site's own CSV download handler (`Handlers/DownloadHandler.ashx`) and paging handler (`Handlers/DataHandler.ashx`) both return HTTP 404** — broken on the UN's side, not fixable from the client. **One-time exception for this MVP only:** fetched by paging the public `Data.aspx?d=POP&f=tableCode:27&v=N` HTML table (878 pages × 50 rows, ~1 req/sec, with footnotes), done once on 2026-12-19 and committed as a frozen raw snapshot with full provenance. See §4.1.1. | UNdata terms: free to copy and redistribute with citation | one-time scrape date + UNdata "source year" per record | Census counts of population by language per country and year |

#### 4.1.1 UN census data: one-time scrape, TODO programmatic pipeline

Decision (user-approved 2026-12-19): scrape table 27 once now, by paging the public HTML table, rather than wait on the UN or build scraping into the recurring pipeline.

- `scripts/one_time/scrape_undata_table27.py` — a standalone, clearly-labelled one-off script, **not** part of `lae fetch`. It pages `Data.aspx?d=POP&f=tableCode:27&v=N` for N = 1..878 at ~1 request/second with a descriptive User-Agent, parses rows and per-row footnote markers, resolves footnote text, and asserts the final row count equals the site-reported total (43,861).
- Output committed as a frozen raw snapshot: `data/raw/undata_pop_language/2026-12-19/population_by_language.csv` + `_fetch.json` (url pattern, page count, scrape timestamps, row count, a note that this bypassed the normal fetch adapter and why, tool version).
- `lae_pipeline`'s `fetch` step for this source is a stub that raises `NotImplementedError("TODO: UNdata table 27 CSV/paging API is broken (404) as of 2026-12-19; re-check and wire up a programmatic fetch — see data/raw/undata_pop_language/2026-12-19/_fetch.json for the one-time scrape this currently depends on")`. The `build` step reads the frozen 2026-12-19 snapshot directly from `data/raw/` until that TODO is resolved.
- Tracked as a TODO comment at the stub and in `README.md`'s caveats section so it is visible without reading the spec. When UNdata's download or paging handler starts working again, replace the stub with a real adapter and re-point `build` at its output; the frozen snapshot stays as the historical 2026-12-19 release unless a newer one is fetched.

**Key verified fact:** BYOL `corpus_size` equals FineWeb2 words (sum over all non-`_removed` subsets and both splits, across scripts) exactly for all 1,502 overlapping languages; BYOL adds English (FineWeb, not FineWeb2). FineWeb2 also covers ~310 languages BYOL omits (e.g. Hausa). BYOL's cluster labels are k-means and do not match the published thresholds exactly (e.g. Latgalian at 5.31M words is in cluster 0).

### 4.2 Canonical identifiers

- `language_key` = Glottocode of a Glottolog `level=language` languoid.
- ISO 639-3 → Glottocode via Glottolog `ISO639P3code`. FineWeb2 and BYOL codes are ISO 639-3.
- Unmatched codes, ISO codes that map to Glottolog dialects or families, and ISO macrolanguage codes (e.g. `swa`, `msa`, `ara`) are **not** silently merged; they are written to the QA report with the reason. Individual-language codes (e.g. `swh`) match normally.
- FineWeb2 multi-script languages: language-level word count = sum across script subsets (different documents); per-script breakdown kept in the language detail file.
- Glottolog `Countries` is `;`-delimited ISO2. World Bank API returns 296 rows of which 79 have region `Aggregates` (excluded) → 217 countries; region names are `.strip()`ped (API has trailing spaces).
- Countries: ISO2 from Glottolog joined to World Bank ISO2. Glottolog countries absent from the WB list (e.g. territories) go to the QA report; the languages remain in the global universe.

### 4.3 Language universe (scope)

Default universe = Glottolog `level=language` languoids, excluding (a) AES `extinct` (`values.csv` Parameter_ID `aes`, Value `6`), (b) `values.csv` Parameter_ID `category` in {`Sign_Language`, `Unclassifiable`, `Artificial_Language`, `Bookkeeping`} — each exclusion counted and stated in the methodology panel. Pidgin, Mixed_Language, Speech_Register, Unattested and Spoken_L1_Language stay in scope. Verified on v5.4 (complete `values.csv`, 23.4 MB): 8,623 language-level rows; 763 excluded by category, 1,226 by AES (167 overlap) → 1,822 excluded, **6,801 in scope**, 6,489 with an ISO 639-3 code (no ISO code is shared by two in-scope languages), **1,743 with a FineWeb2/BYOL word count** (71 FineWeb2 and 31 BYOL codes match no in-scope language → QA); 105 isolates (no Family_ID → family shown as "Isolate"). The large Unknown share is a finding, not a defect, and is shown explicitly.

### 4.4 Classification

BYOL thresholds applied to FineWeb2 words (English: BYOL `corpus_size`):

| Tier | Words |
|---|---|
| Very low | ≤ 5,000,000 |
| Low | > 5,000,000 and ≤ 2,000,000,000 |
| Medium | > 2,000,000,000 and ≤ 100,000,000,000 |
| High | > 100,000,000,000 |
| Unknown | no observation |

- Measured zero is "Very low" with value 0, never plotted on a log axis; listed with the reason.
- Classification carries `method_version = "byol-thresholds-v1/fineweb2"`; a threshold or source-method change bumps it.
- BYOL cluster stored as a separate source-reported field, shown in technical details only.

### 4.5 Indicators shown

1. **Languages in scope** — count, with Unknown count.
2. **Low-resource share** — (Very low + Low) / languages with a known tier; denominator and Unknown count always visible.
3. **Population whose census language is low-resource** — per country, from UN DYB table 27 (§4.6). Shown only where the country's tabulation passes the mutual-exclusivity check; reported with census year, coverage of matched population, and "as reported by the national census; language definitions vary by country". Never summed across countries with different years into a "global" figure; regional value shown only as "N of M countries have usable census data" plus the per-country list.
4. **Speakers** (scatter x-axis, profile) — BYOL global speaker estimate, labelled "global estimate compiled by BYOL; original source not specified; not a country count". Never summed into a count of people. The one aggregate is a **speaker share** headline (decided 2026-12-20): BYOL speakers of Very low + Low languages ÷ BYOL speakers of all measured languages in view, languages without an estimate left out. The figure note stays one sentence; the Methodology page explains that it is "not a share of people" because multilingual people count once per language. It fills the third headline figure wherever no usable census share applies.
5. **Parallel data with English** — OPUS raw alignment pairs summed across latest-version corpora, labelled "raw, overlapping, not unique sentence pairs"; per-corpus breakdown in details.
6. **EQUATE AI Resources** — sub-index and underlying measures at whatever level the CSV provides (country or language, to be confirmed on receipt); no overall EQUATE score.
7. **Related languages** — top candidates by URIEL+ distance (genetic, syntactic, phonological, featural, geographic shown separately, with feature coverage), plus Glottolog genealogy (shared deepest classification node). Each with its tier. Labelled "candidates for investigation, not validated transfer recommendations". Pairwise data is precomputed as top-k per language (k=10 per metric) in the per-language detail file; no full matrix is shipped.
9. **Historical and parallel-data reference classes** — Joshi 2020 class (0–5), NLLB 2022 High/Low, Meta OMT level; shown side by side in technical details with explicit "different methods and dates; not comparable to BYOL tiers". Available as optional filters in advanced controls.
8. **AI capability evidence** — three plain-language rows (translation both directions; finding information in local-language documents; interacting in the language), each "No evaluation evidence in this release".

Regional and multi-country aggregates count **distinct** languages.

### 4.6 Population indicator (UN census language tables)

UN DYB table 27 reports national census counts by language (e.g. Cambodia 2019: Total 15,552,211; Khmer 14,890,322; Chaam 275,217; "Not stated" 2,937; "Other" 7,413). Method:

1. Take, per country, the most recent census year with a "Both Sexes / Total area" tabulation.
2. **Mutual-exclusivity check:** sum of language categories (incl. Not stated / Other) must be ≤ 1.01 × Total. Sums above that indicate multiple responses per person (e.g. Canada 2021 = 1.19, Hungary 2022 = 1.42) and are excluded with reason `not_mutually_exclusive`. Sums below Total (e.g. India 2001 = 0.97) mean unlisted categories; the shortfall is treated as unmatched population and lowers coverage. Verified on the 2026-12-19 snapshot: 92 countries with a Total row in the latest census year, 66 pass a strict ±1% test; the ≤ 1.01 rule additionally admits the under-summing ones.
3. Map census language labels to Glottocodes using Glottolog names + alternate names, scoped to languages Glottolog associates with that country; ambiguous or unmatched labels go to the QA report; a committed, reviewed override file `data/reference/census_language_crosswalk.csv` resolves recurring labels (e.g. local spellings like "Chaaraay" → Jarai). Aggregate labels ("Other", "Not stated", "Chinese" when a macrolanguage) remain unmatched.
4. Indicator = population whose census language is Very low or Low ÷ (Total − Not stated). Report alongside: matched-population coverage (% of Total mapped to a classified language), Unknown-tier population, unmatched population, census year, and the national definition when UNdata provides it.
5. If coverage < 80% the value is shown as "partial" with the coverage figure; it is never presented as definitive national prevalence.

Limitations stated in the UI: census language concepts vary (mother tongue, home language, ethnicity-linked language); years vary (often 10+ years old); not all countries tabulate language.

### 4.7 Deferred sources and why

| Source | Blocker |
|---|---|
| Hugging Face / ATLAS | No count endpoint; would require paginating the full catalogue; counts are availability proxies of limited policy value |
| WALS / Grambank direct | Covered indirectly through URIEL+ (which integrates Grambank); direct feature browsing is not an MVP need |
| LDC and ELRA catalogues (the "labeled data" sources behind Joshi et al. 2020) | Investigated 2026-12-20 and not ingested. LDC's catalogue was in maintenance and offers no API or metadata download. ELRA's catalogue has no API, and its robots.txt asks crawlers to wait 60 s per request, so the whole catalogue would take hours to days and its terms are unreviewed. The aggregators that index both by ISO 639-3 sit behind bot protection: OLAC (now hosted at Cologne; OAI-PMH and per-language pages), its Penn Libraries mirror (now a redirect to OLAC) and CLARIN VLO (Anubis proof-of-work). We do not circumvent operator bot protection. No usable dumps exist on GitHub or Hugging Face, and Wayback snapshots are sparse. Joshi's classes already encode these counts as of 2020, and EQUATE's `datasets_n` / `archival_gb` give current "resources exist" proxies. Follow-up: request a metadata export or a harvester allowlist from OLAC or LDC. |

### 4.8 Curated tables

Written as Parquet locally; as Delta tables in Unity Catalog when run on Databricks (`--catalog`, `--schema` parameters).

- `source_registry(source_id, name, url, licence, redistributable, release_version, retrieved_at, sha256)`
- `languages(language_key, glottocode, iso639_3, name, family_key, family_name, classification_path, macroarea, aes_status, in_scope, scope_exclusion_reason)`
- `countries(country_key=iso3, iso2, name, wb_region_code, wb_region_name, region_version)`
- `country_languages(country_key, language_key, association_type='glottolog', source_id)`
- `indicator_observations(language_key, indicator_id, value, unit, observed_at, source_id, release_id, missing_reason, method_version)` — long format for all language-level indicators (fineweb2_words, byol_speakers, byol_cluster, opus_en_pairs_raw, joshi_class, nllb2022_level, omt_level, equate_*, …).
- `census_language_population(country_key, census_year, census_label, language_key [nullable], population, match_method, source_id)` and `country_population_indicator(country_key, census_year, total, not_stated, low_or_very_low, unknown_tier, unmatched, coverage, status, release_id)`
- `language_similarity(source_key, target_key, metric, distance, feature_coverage, source_id)` — top-k per metric only.
- `language_classification(language_key, tier, basis_indicator, method_version, release_id)`
- `country_aggregates` / `region_aggregates(…, languages_total, languages_known, languages_low_or_very_low, languages_unknown, release_id)`
- `qa_issues(release_id, source_id, identifier, issue_type, detail)`
- `publication_releases(release_id, built_at, mode, source_versions, schema_version, checksums, publish_status)`

### 4.9 Publication bundle (`dist/data/`)

- `release.json` (named so Posit Connect, which drops any `manifest.json` from a bundle, keeps it) — release_id, built_at, mode (`production` | `fixture`), schema_version, sources with versions/licences, per-file sha256.
- `languages.json` — compact array of in-scope languages: key, name, iso, family, tier, words, speakers, opus pairs, country ISO3 list (~1 MB raw, ~200 KB gzipped).
- `countries.json`, `regions.json`, `sources.json`.
- `lang/<glottocode>.json` — per-language detail (script breakdown, OPUS per-corpus, related languages, EQUATE if language-level, source notes), loaded on demand.
- `qa-summary.json` — counts of unmatched/ambiguous identifiers for the methodology panel.

The client computes filtered aggregates from `languages.json`; the pipeline computes the same aggregates for UC. An e2e test asserts they agree for sample countries and regions.

## 5. Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| A | Plain Python pipeline (pandas/pyarrow), runnable locally; thin Databricks Asset Bundle wrapper writes Delta to UC; rsconnect deploy script | Testable everywhere; same code runs in MEGA; data is ~30k rows so Spark is unnecessary | **Chosen by user** |
| B | PySpark-native pipeline targeting UC from day one | Matches the prompt literally but is hard to test locally and over-engineered for the data size | Rejected |

Frontend: React + TypeScript + Vite (per prompt). Plotly.js custom partial bundle (core + `scattergl` + `bar`) for the scatterplot; TanStack Table for sortable, paginated tables (three table types × sort × pagination × export justify it). Hash routing. No component library — a small set of hand-written accessible components and CSS custom properties.

## 6. Pipeline design

Package `lae_pipeline` (Python 3.11, uv-managed), CLI `lae`:

1. `lae fetch` — download each source to `data/raw/<source_id>/<release>/` with a `_fetch.json` (url, retrieved_at, sha256, http status). Idempotent; skips if the pinned release is present. OPUS: polite rate-limited requests, cached per language.
2. `lae build` — load raw → harmonise → classify → aggregate → validate → write curated tables (Parquet or UC) and `qa_issues`.
3. `lae export` — from one validated release, write the publication bundle; enforce `redistributable` and schema; write manifest with checksums.
4. `lae web` — `npm ci && npm run build` with the bundle copied in; or, with `--prebuilt <dist.tar.gz>`, unpack a versioned prebuilt frontend and inject data (for Databricks compute without Node).
5. `lae validate` — schema checks on bundle, manifest checksums, fixture-mode guard, licence guard; fails closed.
6. `lae publish-posit` — Connect API (upload bundle, activate, poll the task tolerating load-balancer lookup misses) to a configured content GUID; dry run by default; post-deploy check fetches `data/release.json` from the content URL and compares release_id. (Revised 2026-12-22: `rsconnect deploy html` hung on datanalytics-int and drops files named `manifest.json`.)

Validation (fail closed): required columns and types per source; row-count floors per source (e.g. Glottolog languages > 8,000); duplicate keys; tier recomputation check; no non-redistributable source in bundle; manifest checksums.

Fixture mode: tests use **small committed slices of the real raw files** (e.g. ~40 languages across several countries/regions, chosen to cover edge cases: macrolanguage, multi-script, missing speakers, unmatched ISO, a WB-absent territory). Bundles built from fixtures have `mode=fixture`; the UI shows a banner and `lae publish` refuses them.

## 7. Frontend design

Visual language: restrained editorial. Navy header, white surfaces on a cool grey page, one teal accent, four muted tier colours plus neutral grey for Unknown (colour-blind-checked; tier always also shown as text). System font stack. No emoji, no icons except chevrons/sort/close where functional.

Routes (hash): `#/` overview, `#/languages`, `#/language/:glottocode`, `#/methodology`. Region and country are selections on the overview (`#/?region=SSF`, `#/?country=KHM`); the former `#/countries`, `#/country/:iso3` and `#/region/:code` routes redirect there (revised 2026-12-21). Filters (region, country on the overview; also tier and family on the Languages page) are serialised to the query string so views are shareable.

**Overview** (revised 2026-12-21 as a narrative): a sticky Region/Country selection bar (level and family filters live on the Languages page); full-width opening text after BYOL's introduction (Zamir et al., 2026): concentration of web text, the language barrier where people live in local languages (BYOL's Malawi example, or the selected country's census figure), and that effort also depends on linguistic features, script and transfer from related languages, illustrated by an example language in view with a better-resourced relative (skipping languages that share a written standard: same ISO macrolanguage with a better-resourced member, a hand-kept list of vernaculars, or a co-territorial high-resource relative). Then a three-bar flow (all languages by measurement; measured languages by level; speaker estimates by level, joined by ribbons) with BYOL's four levels as the key beneath it. Then a full-width exploratory scatterplot oriented as BYOL Figure 3 (x: words of web text, y: speakers; level bands and colour strip along x), labelling the most-spoken languages per level and the one with most text per speaker (at least 100k speakers), with a cue that dots open language pages. Then a table one level below the selection: Regions (none selected) or Countries (region selected), plus Languages; a selected country shows only its languages. Picking a region or country in the table narrows the selection.

**Country / region selection** (revised 2026-12-21, replacing separate profile pages): the overview scoped to the selection; a selected country adds the census panel. Geography tables count languages, measured, low-resource and extreme-low (the last two as shares of measured) on the flow chart's basis.

**Language profile**: name, ISO/Glottocode, family, tier with word count and source; speakers (labelled global estimate); AI capability evidence rows (empty state); related languages with tiers; countries of association; collapsed "Technical details": FineWeb2 per-script words, BYOL cluster, OPUS per-corpus pairs, EQUATE measures, Glottolog classification path, source versions.

**Methodology page**: definitions, thresholds, scope exclusions with counts, caveats, source registry with licences and versions, QA summary.

Accessibility: WCAG 2.1 AA contrast; keyboard-operable everything; chart has an accessible table alternative ("View as table") and summary text; focus management on route change; reduced-motion respected. Responsive down to 360 px.

Empty and error states: no matches for filters (with clear-filters action); language without measurement; failed data load (retry, with manifest release shown).

## 8. Testing strategy

Favour end-to-end and integration tests; no tests of configuration or constants.

- **Pipeline integration** (pytest): run `fetch` against local fixture raw files (HTTP layer pointed at a file server / recorded responses), then `build` and `export`; assert on outputs: Glottocode mapping incl. macrolanguage/unmatched to QA, multi-script summation, tier boundaries at exactly 5M / 2B / 100B, zero vs missing, distinct language counts for a multi-country language in region aggregates, no speaker summation, fail-closed on schema break / non-redistributable field / tampered checksum, fixture guard on publish.
- **Frontend e2e** (Playwright, Chromium): build the app with the fixture bundle under a non-root base path, serve statically, then: deep link to each route type; search by name, ISO code and country via keyboard; filter changes update KPIs, chart and table consistently; reset; table sort/pagination/export (CSV contents checked); chart point click opens profile; mobile viewport layout; axe accessibility scan per page; assert zero network requests outside the origin; KPI parity with pipeline aggregates.
- A handful of unit tests only where logic is dense and pure (client-side aggregation, CSV escaping).
- CI-ready scripts: `make test` runs both suites offline.

## 9. Deployment

- `databricks/databricks.yml` — Asset Bundle with one job, tasks `fetch → build → export → web → validate → publish`, parameters for catalog, schema, volume path, Connect server URL, content GUID, secret scope. Writes Delta via `spark.createDataFrame` when `--catalog` is given.
- Publishing uses Connect's API with `CONNECT_API_KEY` from the environment and the content GUID fixed at deploy time. Last known-good stays live if activation fails.
- README states plainly what was tested locally and what has not been exercised in MEGA/Posit.

## 10. Repository layout

```
language-ai-explorer/
  pipeline/            Python package lae_pipeline + tests
  web/                 Vite React app + Playwright tests
  databricks/          Asset bundle + entrypoints
  data/manual/equate/  user-supplied EQUATE CSV (gitignored contents, README kept)
  data/raw/            fetched sources (gitignored)
  docs/                methodology, specs, plans
  Makefile, README.md, LICENSES/THIRD_PARTY notices
```

## 11. Decisions made by the builder (for review)

- FineWeb2 (not BYOL) is the tier basis; BYOL supplies speakers and English.
- Default universe excludes extinct languages and Glottolog pseudo-families; counts disclosed.
- Macrolanguage ISO codes are reported, not mapped to an individual language.
- OPUS restricted to English-paired counts for MVP.
- Related languages: URIEL+ distances (per metric, with coverage) plus Glottolog genealogy; top-10 per metric precomputed.
- NLLB: both the 2022 paper's High/Low (extracted once from the PDF into a committed reference CSV) and Meta's current OMT 5-level classification (machine-readable, MIT).
- Joshi: name-matched against Glottolog names; ambiguous names (same name, several Glottocodes) left unmatched rather than guessed.
- Population indicator: UN DYB census tables with the mutual-exclusivity check and coverage threshold (§4.6).
- HF/ATLAS deferred (§4.7).

## 12. Open items requiring the user

1. ~~EQUATE licence~~ — resolved 2026-12-19: publish with attribution (CC BY-SA 4.0); citation in `data/manual/equate/_fetch.json` and the bundle's `NOTICE.md`.
2. ~~The UN DYB table 27 CSV~~ — resolved: UNdata's CSV download is broken (404) regardless of browser or script, so this was scraped once from the public HTML table on 2026-12-19 instead (§4.1.1) and committed as a frozen snapshot. **TODO carried forward:** re-check UNdata's download/paging handlers periodically and replace the scrape with a real `fetch` adapter once they work; the pipeline stub raises `NotImplementedError` to keep this visible.
3. Share-alike: URIEL+, EQUATE and the NLLB paper are CC BY-SA 4.0; derived data published from them carries CC BY-SA attribution in the bundle's notices.
4. MEGA catalog/schema/volume names and the Posit content GUID — needed only at deploy time; all are parameters.
