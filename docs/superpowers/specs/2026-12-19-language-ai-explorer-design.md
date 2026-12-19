# Language AI Resource Explorer — MVP design

Date: 2026-12-19
Status: draft for approval

## 1. Intent

A static, policy-facing web explorer that helps World Bank economists and public sector specialists see **which languages — and therefore which countries and regions — have little digital text data for AI**, and where related languages might share technical approaches. It integrates existing research data (BYOL, FineWeb2, Glottolog, OPUS, EQUATE). It is not a readiness index, a ranking, or a new data repository.

Inputs: `Language_AI_Resource_Explorer_Wireframe.html` (navigation and information hierarchy reference; its numbers are fake) and `Language_AI_Resource_Explorer_Claude_Code_Prompt.md` (requirements reference; this document supersedes it where they differ).

## 2. Goals, non-goals, anti-goals

**Goals**
- Overview, country/region profiles and language profiles with search, filters, a BYOL-style scatterplot, tier distribution, sortable tables, CSV export and stable deep links.
- A reproducible Python pipeline that pulls pinned source releases, harmonises identifiers on Glottocode, classifies languages, validates, and emits a versioned static publication bundle plus curated tables.
- Deployable as a static site on Posit Connect at a content subpath; Databricks job wrapper for scheduled runs in MEGA.
- Production-grade code with end-to-end and integration tests as the primary safety net.

**Non-goals (MVP)**
- Country-level "population affected" values (no open, mutually exclusive first-language counts exist — see §4.6).
- Benchmark-based capability evidence (translation / retrieval / interaction). The UI section exists with an honest empty state.
- URIEL+ / WALS / Grambank similarity, Hugging Face / ATLAS catalogue counts, NLLB resource levels, Joshi 2020 classes (see §4.7 for why each is deferred).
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
| EQUATE | **Manual**: CSV downloaded by the user from equate-index.ai into `data/manual/equate/` (site returns 503 to scripts) | To be confirmed by user before publication | file checksum + user-supplied version | AI Resources sub-index and its underlying measures only |

**Key verified fact:** BYOL `corpus_size` equals FineWeb2 words (sum over all non-`_removed` subsets and both splits, across scripts) exactly for all 1,502 overlapping languages; BYOL adds English (FineWeb, not FineWeb2). FineWeb2 also covers ~310 languages BYOL omits (e.g. Hausa). BYOL's cluster labels are k-means and do not match the published thresholds exactly (e.g. Latgalian at 5.31M words is in cluster 0).

### 4.2 Canonical identifiers

- `language_key` = Glottocode of a Glottolog `level=language` languoid.
- ISO 639-3 → Glottocode via Glottolog `ISO639P3code`. FineWeb2 and BYOL codes are ISO 639-3.
- Unmatched codes, ISO codes that map to Glottolog dialects or families, and ISO macrolanguage codes (e.g. `swa`, `msa`, `ara`) are **not** silently merged; they are written to the QA report with the reason. Individual-language codes (e.g. `swh`) match normally.
- FineWeb2 multi-script languages: language-level word count = sum across script subsets (different documents); per-script breakdown kept in the language detail file.
- Countries: ISO2 from Glottolog joined to World Bank ISO2. Glottolog countries absent from the WB list (e.g. territories) go to the QA report; the languages remain in the global universe.

### 4.3 Language universe (scope)

Default universe = Glottolog `level=language` languoids, excluding (a) AES status `extinct`, (b) Glottolog pseudo-families "Sign Language", "Unclassifiable", "Artificial Language", "Bookkeeping" — each exclusion counted and stated in the methodology panel. Approx. 7,000+ languages, of which ~1,800 have a corpus measurement. The large Unknown share is a finding, not a defect, and is shown explicitly.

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
3. **Population affected** — card present, value "Not available", with the reason (§4.6).
4. **Speakers** (scatter x-axis, profile) — BYOL global speaker estimate, labelled "global estimate compiled by BYOL; original source not specified; not a country count". Never summed across countries or languages.
5. **Parallel data with English** — OPUS raw alignment pairs summed across latest-version corpora, labelled "raw, overlapping, not unique sentence pairs"; per-corpus breakdown in details.
6. **EQUATE AI Resources** — sub-index and underlying measures at whatever level the CSV provides (country or language, to be confirmed on receipt); no overall EQUATE score.
7. **Related languages** — languages sharing the deepest Glottolog classification node, with their tiers; labelled "candidates for investigation, not validated transfer recommendations".
8. **AI capability evidence** — three plain-language rows (translation both directions; finding information in local-language documents; interacting in the language), each "No evaluation evidence in this release".

Regional and multi-country aggregates count **distinct** languages.

### 4.6 Why population affected is unavailable

No openly licensed, programmatically accessible dataset provides mutually exclusive first-language counts by country with matched denominators. Glottolog country associations do not imply speaker numbers; BYOL speakers are global. Census-based sources can be added later per country as a separate adapter; the card and data model already support it.

### 4.7 Deferred sources and why

| Source | Blocker |
|---|---|
| Joshi et al. 2020 | Only a name-keyed text file (`lang2tax.txt`) with no stated licence; name matching is unreliable |
| Hugging Face / ATLAS | No count endpoint; would require paginating the full catalogue; counts are availability proxies of limited policy value |
| URIEL+ / lang2vec | Feasible later; MVP uses sourced Glottolog genealogy for related languages |
| NLLB resource levels | Requires per-language bitext statistics comparable to the paper's; not published per language in usable form |
| Country L1 population | §4.6 |

### 4.8 Curated tables

Written as Parquet locally; as Delta tables in Unity Catalog when run on Databricks (`--catalog`, `--schema` parameters).

- `source_registry(source_id, name, url, licence, redistributable, release_version, retrieved_at, sha256)`
- `languages(language_key, glottocode, iso639_3, name, family_key, family_name, classification_path, macroarea, aes_status, in_scope, scope_exclusion_reason)`
- `countries(country_key=iso3, iso2, name, wb_region_code, wb_region_name, region_version)`
- `country_languages(country_key, language_key, association_type='glottolog', source_id)`
- `indicator_observations(language_key, indicator_id, value, unit, observed_at, source_id, release_id, missing_reason, method_version)` — long format for all language-level indicators (fineweb2_words, byol_speakers, byol_cluster, opus_en_pairs_raw, …).
- `language_classification(language_key, tier, basis_indicator, method_version, release_id)`
- `country_aggregates` / `region_aggregates(…, languages_total, languages_known, languages_low_or_very_low, languages_unknown, release_id)`
- `qa_issues(release_id, source_id, identifier, issue_type, detail)`
- `publication_releases(release_id, built_at, mode, source_versions, schema_version, checksums, publish_status)`

### 4.9 Publication bundle (`dist/data/`)

- `manifest.json` — release_id, built_at, mode (`production` | `fixture`), schema_version, sources with versions/licences, per-file sha256.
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
6. `lae publish` — `rsconnect deploy html` (or Connect API) to a configured content GUID; `--dry-run` default locally; archives the bundle under `releases/<release_id>/`; post-deploy check fetches `manifest.json` from the content URL and compares release_id.

Validation (fail closed): required columns and types per source; row-count floors per source (e.g. Glottolog languages > 8,000); duplicate keys; tier recomputation check; no non-redistributable source in bundle; manifest checksums.

Fixture mode: tests use **small committed slices of the real raw files** (e.g. ~40 languages across several countries/regions, chosen to cover edge cases: macrolanguage, multi-script, missing speakers, unmatched ISO, a WB-absent territory). Bundles built from fixtures have `mode=fixture`; the UI shows a banner and `lae publish` refuses them.

## 7. Frontend design

Visual language: restrained editorial. Navy header, white surfaces on a cool grey page, one teal accent, four muted tier colours plus neutral grey for Unknown (colour-blind-checked; tier always also shown as text). System font stack. No emoji, no icons except chevrons/sort/close where functional.

Routes (hash): `#/` overview, `#/countries`, `#/country/:iso3`, `#/region/:code`, `#/languages`, `#/language/:glottocode`, `#/methodology`. Filters (region, country, tier, family) serialised to the query string so filtered views are shareable.

**Overview**: title + one-line purpose; global search (combobox, ARIA 1.2 pattern, keyboard nav; matches names, ISO codes, Glottocodes, countries, regions); filter bar with clear-all; three KPI cards with denominators; scatterplot (log speakers × log words, tier bands, WebGL, hover tooltip, click → profile, note listing counts not plotted and why) beside a tier distribution; table section with Countries / Regions / Languages tabs, search-in-table, sort, pagination, CSV export of the current view; data freshness line ("Data release R, sources dated …").

**Country / region profile**: breadcrumb; KPI cards scoped to the geography; scatter and distribution filtered; languages table; EQUATE AI Resources panel if country-level data exists; short evidence-derived notes only (e.g. "N of M associated languages have no corpus measurement").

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
- `scripts/publish` uses `rsconnect deploy html --server $CONNECT_SERVER --api-key $CONNECT_API_KEY --app-id $CONNECT_CONTENT_GUID dist/`. Last known-good stays live if deploy fails.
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
- Related languages from Glottolog genealogy, not URIEL+.
- Joshi, HF/ATLAS, NLLB, URIEL+ deferred (§4.7).

## 12. Open items requiring the user

1. The EQUATE CSV file and confirmation that its terms permit redistribution in an internal Posit app. Until confirmed, the adapter runs but `redistributable=false` keeps EQUATE out of the bundle.
2. MEGA catalog/schema/volume names and the Posit content GUID — needed only at deploy time; all are parameters.
