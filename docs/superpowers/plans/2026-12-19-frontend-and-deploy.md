# Frontend and Deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A static React SPA that explores the publication bundle produced by `lae export`, plus the Databricks job and Posit Connect publishing that turn a pipeline run into a live, private site.

**Architecture:** `web/` is a Vite + React + TypeScript app.
- It loads `data/manifest.json`, `languages.json`, `countries.json`, `regions.json`, `sources.json` and `qa-summary.json` at start, then `data/lang/<glottocode>.json` on demand.
- All filtering and aggregation happens client-side on `languages.json`.
- Routing is hash-based, and assets use a relative base, so the site works at any Posit Connect subpath.
- A new `lae site` step assembles `site/` from a web build (fresh or prebuilt) and the data bundle.
- New `lae publish-uc` and `lae publish-posit` steps push curated tables to Unity Catalog and the site to Posit Connect; Posit publishing defaults to a dry run.
- A Databricks Asset Bundle chains the steps as job tasks.

**Tech Stack:**
- **App:** React 18, TypeScript (strict), Vite, react-router-dom (HashRouter), plotly.js-cartesian-dist-min, @tanstack/react-table v8.
- **Tests:** Vitest; Playwright with @axe-core/playwright.
- **Deployment:** databricks CLI bundles, rsconnect-python.
- **Packages:** yarn 1 against registry.yarnpkg.com; the corporate firewall blocks the default npm registry.

**Spec:** `docs/superpowers/specs/2026-12-19-language-ai-explorer-design.md` (sections 7 and 9 especially). Bundle contract: `pipeline/src/lae_pipeline/export.py` and `validate.py` on `main`.

## Global Constraints

- No runtime network calls outside the site's own origin: no CDN fonts or scripts, no telemetry. Plotly is bundled.
- Data URLs are relative (`./data/...`), and `vite.config.ts` sets `base: "./"`. Routes are hash routes: `#/`, `#/countries`, `#/country/:iso3`, `#/region/:code`, `#/languages`, `#/language/:glottocode`, `#/methodology`. Filters live in the hash query string (`?region=EAS&tier=low&family=...`).
- **Visual language** (spec §7):
  - Tokens: navy header (`--navy: #19374c`), white surfaces on `--paper: #f5f7f8`, a single teal accent (`--accent: #176b78`).
  - Tier colours: very low `#b96c55`, low `#c39544`, medium `#64a4a5`, high `#31816d`, unknown `#a6adb2`. Tier is always shown as text as well.
  - System font stack. No emoji, no decorative icons, no gradients.
- **Copy rules:**
  - Plain language.
  - "Unknown" means "no measurement", never "very low".
  - The population indicator always shows the census year, coverage, status and the footnote universe.
  - Related languages are labelled "candidates for investigation, not validated transfer recommendations".
  - OPUS counts are labelled "raw, overlapping sentence pairs".
- **Accessibility:** WCAG 2.1 AA contrast; everything keyboard-operable; the search box is an ARIA 1.2 combobox; focus moves to `<h1>` on route change; `prefers-reduced-motion` is honoured; the chart has a "View as table" alternative. Pages work from 360 px wide.
- **Mode banner:** a bundle with `manifest.mode == "fixture"` shows a persistent banner reading "Test data — not for publication". `lae publish-posit` refuses fixture bundles.
- Secrets (`CONNECT_API_KEY`) only come from the environment or a Databricks secret scope, never from the repo or logs. Tests need no secrets and no network beyond localhost.
- TypeScript strict; ESLint with `@typescript-eslint/recommended`; no `any` in `src/data/`.
- Comments explain why, never what. No tests of constants or configuration.

## Review Focus

1. **Filters that empty the view** (e.g. region = MNA plus tier = high) → KPI cards read "0 languages", the chart shows an empty state with a "Clear filters" action, tables show "No languages match these filters". Nothing crashes, and no `NaN%` appears. Test owned by Task 3.
2. **A language with `plottable = false`** (zero words, no speakers, unknown) → it is listed under the chart's "Not plotted" summary with its reason, and its profile still opens. Test owned by Task 3.
3. **Deep link to an unknown Glottocode or ISO3** (`#/language/zzzz9999`) → a "Language not found" page with a link back. A detail-file fetch error shows a retry action plus the release ID. Test owned by Task 4.
4. **The site served at a nested subpath** (`/content/<guid>/`) and reloaded on a deep link → the same view renders; no request leaves the origin. Test owned by Task 2.
5. **Country with `population.status` other than available or partial** → the card says why the share isn't shown (each status mapped to a sentence), never a number. Test owned by Task 4.

---

## File Structure

```
web/
  package.json  yarn.lock  vite.config.ts  tsconfig.json  eslint.config.js  index.html
  src/
    main.tsx  App.tsx  styles.css               # tokens, layout, components
    data/
      types.ts                                  # Manifest, Language, Country, Region, Source, LanguageDetail
      load.ts                                   # useBundle(), useLanguageDetail(key)
      filters.ts                                # Filters type, parse/serialise to URLSearchParams, applyFilters()
      aggregate.ts                              # summarise(languages): KPI + tier counts (mirrors pipeline aggregate)
      format.ts                                 # number/percent formatting, tier labels, status sentences
      csv.ts                                    # toCsv(rows, columns)
    components/
      Layout.tsx  SearchBox.tsx  FilterBar.tsx  KpiCards.tsx  TierBadge.tsx
      ScatterChart.tsx  TierDistribution.tsx  DataTable.tsx  EmptyState.tsx  FixtureBanner.tsx
    pages/
      Overview.tsx  Countries.tsx  Geography.tsx  Languages.tsx  LanguageProfile.tsx  Methodology.tsx  NotFound.tsx
  e2e/
    fixture.ts                                  # builds + serves the fixture site at /content/test-guid/
    overview.spec.ts  geography.spec.ts  language.spec.ts  methodology.spec.ts  a11y.spec.ts  offline.spec.ts
  playwright.config.ts
pipeline/src/lae_pipeline/
  site.py  publish_uc.py  publish_posit.py      # + cli subcommands site, publish-uc, publish-posit
deploy/databricks/databricks.yml  deploy/databricks/README.md
.github/workflows/web.yml
```

**E2E data:** `web/e2e/fixture.ts` runs, once per test session:
1. `uv run --project ../pipeline lae all --skip-fetch --mode fixture` with the pipeline fixture paths, writing into `web/e2e/.out`;
2. `yarn build`;
3. `lae site --web-dist dist --out e2e/.out/site`;
4. serves `e2e/.out/site` under `/content/test-guid/` with a tiny static server.

The fixture bundle is generated, never committed. The pipeline's fixture world gives real values for 24 languages and the KHM/CAN/IND census cases.

## PR Grouping

Each PR stays under ~1,000 changed lines (lockfile excluded). Copilot reviews each one, and merges use merge commits.

| PR | Tasks |
|---|---|
| F1 | 1 + 2 |
| F2 | 3 |
| F3 | 4 + 5 |
| F4 | 6 + 7 |
| refactor | Structural DRY pass over `web/src` and the new pipeline modules |

---

### Task 1: Web scaffold, data types and loading

**Files:** `web/{package.json,vite.config.ts,tsconfig.json,eslint.config.js,index.html}`, `src/{main.tsx,App.tsx,styles.css}`, `src/data/{types.ts,load.ts,format.ts}`, `components/{Layout,FixtureBanner,EmptyState}.tsx`, `pages/NotFound.tsx`, `.github/workflows/web.yml` (Node 22, `yarn install --frozen-lockfile`, lint, typecheck, vitest, then Playwright after Task 2)

**Interfaces:**
- **Types:** `types.ts` mirrors the bundle exactly, with field names copied from `export.py`:
  - `Language {key, name, iso, family, tier: Tier, words, speakers, opus_pairs, plottable, unplotted_reason, countries: string[], joshi_class, nllb2022_level, omt_level, equate_ai_resources, missing?: Record<string,string>}`
  - `Country {key, iso2, name, region_code, region_name, languages_total, low_share, population: Population | null}`
  - `Region {key, name, countries, languages_total, low_share}`
  - `Manifest {release_id, built_at, mode, schema_version, withheld, default_missing_reason, sources: Source[], files}`
  - `LanguageDetail`, per `_write_language_details`
- **Loading:**
  - `useBundle(): {status: "loading"} | {status: "error", error: string} | {status: "ready", bundle: Bundle}`
  - It fetches the six top-level files in parallel and rejects if `schema_version !== "1"`.
- **Formatting:** `format.ts` exports:
  - `formatCount(n | null)` → compact, e.g. "1.2M", "—" for null
  - `formatShare(x | null)` → "64%", "—"
  - `TIER_LABEL`
  - `POPULATION_STATUS_TEXT: Record<Status, string>`, one plain sentence per status from `population.py`

- [ ] **Step 1:** Vitest: `formatShare(null) === "—"`, `formatShare(0.635) === "64%"`, `formatCount(1_472_000) === "1.5M"`, and every pipeline status (`available, partial, not_mutually_exclusive, combined_categories, not_person_count, subgroup_only, inconsistent_counts`) has text. Run, see it fail, implement, see it pass.
- [ ] **Step 2:** Implement the layout (header, nav, footer showing the release ID and "Data sources" link), the hash router with all routes stubbed, `FixtureBanner` and `NotFound`. Typecheck and lint must be clean.
- [ ] **Step 3:** Commit.

### Task 2: E2E harness, search, subpath and offline guarantees

**Files:** `playwright.config.ts`, `e2e/fixture.ts`, `e2e/offline.spec.ts`, `components/SearchBox.tsx`, `pipeline/src/lae_pipeline/site.py` + `lae site` subcommand + `pipeline/tests/test_site.py`

**Interfaces:**
- `site.assemble_site(web_dist: Path, dist_data: Path, out: Path) -> Path`. It copies the web build, places `data/` inside, and copies `NOTICE.md` to the site root. It refuses if `validate_bundle(dist_data)` reports errors. `--web-dist` also accepts a `.tar.gz` prebuilt archive.
- `SearchBox` is an ARIA 1.2 combobox over languages (name, ISO, Glottocode), countries (name, ISO2/ISO3) and regions. It returns at most 12 results, grouped, with arrow keys, Enter to navigate, Escape to close, and a match count announced via `aria-live`.

- [ ] **Step 1: pytest `test_site.py`:**
  - assembled `site/index.html`, `site/data/manifest.json` and `site/NOTICE.md` exist
  - a tampered bundle is refused
  - the archive input works
- [ ] **Step 2: Playwright `offline.spec.ts`** (Review Focus 4):
  - open `/content/test-guid/#/language/cent1989` directly and reload → the h1 reads "Central Khmer"
  - every request URL starts with the server origin (`page.on("request")`)
  - the fixture banner is visible
- [ ] **Step 3: Playwright search:**
  - typing "khm" offers Central Khmer
  - "KHM" offers Cambodia
  - ArrowDown + Enter navigates
  - Escape closes the list
- [ ] **Step 4:** Implement until green. Wire Playwright into `web.yml`; the CI job runs `uv sync` in `pipeline/` first.
- [ ] **Step 5:** Commit.

### Task 3: Overview — filters, KPIs, chart, distribution, tables, CSV

**Files:** `data/{filters,aggregate,csv}.ts` (+ unit tests), `components/{FilterBar,KpiCards,TierBadge,ScatterChart,TierDistribution,DataTable}.tsx`, `pages/Overview.tsx`, `e2e/overview.spec.ts`

**Interfaces:**
- `Filters {region?: string; country?: string; tier?: Tier; family?: string}`, plus `parseFilters(params)` and `toParams(filters)`.
- `applyFilters(bundle, filters) -> Language[]`: country and region filters use `Language.countries` and region membership.
- `summarise(languages) -> {total, known, lowOrVeryLow, unknown, lowShare: number | null, tierCounts}`. It is the same rule as the pipeline's `aggregate._summarise`: the denominator is known-tier languages only, and the share is null when known = 0.
- `ScatterChart({languages})`:
  - Plotly `scatter` with log x (speakers) and log y (words), one trace per tier (so the legend doubles as a tier key), and tier bands as shapes at 5e6, 2e9 and 1e11.
  - Hover shows name, family, tier, words, speakers and the source date. Click navigates to the profile.
  - Below the chart: "N languages not plotted", broken down by `unplotted_reason`.
  - A "View as table" toggle.
  - **Ruling:** SVG `scatter`, not `scattergl`. There are 1,472 plottable points in production, so WebGL isn't needed and the SVG version is accessible to screen readers.
- `DataTable<T>({rows, columns, initialSort, pageSize = 25, exportName})`: TanStack Table with column sort, a global search box, pagination, and "Download CSV" of the current filtered rows.
- `toCsv(rows, columns)`: RFC 4180 quoting.

- [ ] **Step 1: Vitest:**
  - `summarise` on a hand-made array with 2 low, 1 high and 1 unknown → `lowShare === 2/3` and `unknown === 1`; an all-unknown input → `lowShare === null`
  - `toCsv` quotes commas, quotes and newlines
  - `parseFilters(toParams(f))` round-trips
- [ ] **Step 2: Playwright `overview.spec.ts`:**
  - **KPIs:** the KPI "Languages in view" equals the fixture `languages.json` length; the low-resource share card shows its denominator and unknown count.
  - **Filter consistency:** selecting region "Sub-Saharan Africa" updates the KPIs, chart point count and table row count consistently with `applyFilters` computed in the test from the same JSON; the URL gains `?region=SSF`; reloading keeps the filter.
  - **Parity with the pipeline:** with the country filter set to KHM, the low-resource share KPI equals `countries.json` KHM `low_share`, formatted.
  - **Empty view** (Review Focus 1): region plus tier = high → "0" KPIs, the chart empty state, and "Clear filters" restores everything.
  - **Not plotted** (Review Focus 2): the summary lists Hausa's reason, "no speaker estimate".
  - **CSV:** download from the countries table and parse it; the header row and the row count match the visible filtered rows.
  - **Chart click:** clicking the Vietnamese point opens `#/language/viet1252` (locate the point via Plotly's DOM `.point` paths plus hover text).
- [ ] **Step 3:** Implement. The overview layout follows spec §7: title plus one-line purpose; search; filter bar; three KPI cards; chart (2/3 width) beside the tier distribution (1/3); then a tabbed table section (Countries / Regions / Languages); then the release and source dates line.
- [ ] **Step 4:** Green, then commit.

### Task 4: Country, region and language profiles

**Files:** `pages/{Countries,Geography,Languages,LanguageProfile}.tsx`, `data/load.ts` (detail hook), `e2e/{geography,language}.spec.ts`

**Interfaces:**
- `useLanguageDetail(key) -> {status, detail?, error?, retry()}`.
- **Geography** (one component for `#/country/:iso3` and `#/region/:code`):
  - breadcrumb, then KPIs scoped to the geography (re-using `summarise`), the chart, the distribution and the languages table
  - the population card, country only: share, coverage, census year, status sentence and footnotes as "Population universe"
  - an evidence-derived note: "N of M associated languages have no corpus measurement"
- **LanguageProfile:**
  - header: name, ISO and Glottocode, family path, tier with words and source
  - speakers, labelled "global estimate compiled by BYOL; not a country count"
  - "What can existing AI do?": three rows reading "No evaluation evidence in this release"
  - related languages: genealogical relatives, plus URIEL+ nearest per metric, in a metric selector with distance and shared/total features, carrying the "candidates…" label
  - countries of association
  - collapsed "Technical details": FineWeb2 words per script, BYOL cluster, OPUS corpora table, EQUATE measures (honouring `equate_missing` and the default missing reason), Joshi / NLLB / OMT levels with "different methods and dates; not comparable to BYOL tiers", census rows
  - a source line linking to Methodology

- [ ] **Step 1: Playwright:**
  - `#/country/KHM` shows a share with coverage "97%"-style text and census year 2019
  - `#/country/CAN` shows the `not_mutually_exclusive` sentence and no percentage (Review Focus 5)
  - region page counts distinct languages, so English is counted once
  - `#/language/viet1252` lists Muong under relatives and shows the metric selector
  - `#/language/zzzz9999` → "Language not found" (Review Focus 3)
  - blocking the detail request via `page.route(... abort)` shows the retry button, and retry succeeds after unblocking
- [ ] **Step 2:** Implement until green, then commit.

### Task 5: Methodology page and accessibility pass

**Files:** `pages/Methodology.tsx`, `e2e/{methodology,a11y}.spec.ts`

**Methodology content:**
- the language universe definition with exclusion counts (derived from `qa-summary.json` and the bundle)
- tier thresholds
- the population method and its statuses
- OPUS and URIEL+ caveats
- the source table from `sources.json` (name, licence, version, retrieved, citation)
- `manifest.withheld`, if non-empty
- QA summary counts
- a link to `NOTICE.md`

- [ ] **Step 1: Playwright:**
  - the methodology page lists every `sources.json` entry with its licence
  - the EQUATE row contains "arXiv:2602.12018"
  - axe (`@axe-core/playwright`) reports zero serious or critical violations on overview, country, language and methodology pages
  - keyboard-only flow: Tab to search, type, Enter, then the profile h1 is focused
  - at 360×740 there is no horizontal scroll on overview or profile
- [ ] **Step 2:** Fix violations until green, then commit.

### Task 6: Unity Catalog and Posit publishing steps

**Files:** `pipeline/src/lae_pipeline/{publish_uc,publish_posit}.py`, CLI subcommands, `pipeline/tests/test_publish.py`

**Interfaces:**
- `publish_uc.write_tables(build: BuildResult, catalog: str, schema: str, spark=None) -> list[str]`:
  - writes each curated Parquet table to `<catalog>.<schema>.<table>` as Delta, `mode("append")` partitioned by `release_id` where the column exists, and `publication_releases`
  - when `spark` is None it imports `pyspark.sql.SparkSession.getActiveSession()` lazily; this is the one inline import, because pyspark is only present on Databricks
  - returns the table names
- `publish_posit.publish(site: Path, *, server: str, content_guid: str, api_key: str | None, dry_run: bool = True, runner=subprocess.run) -> PublishResult(command: list[str], deployed: bool, live_release: str | None)`:
  - refuses if the site manifest mode isn't `production`, or if validation fails
  - the command is `rsconnect deploy html --server <server> --api-key <redacted in logs> --app-id <guid> <site>`
  - after a real deploy it fetches `<server>/content/<guid>/data/manifest.json` with the key header and requires `release_id` to match
  - `dry_run` prints the command with the key redacted

- [ ] **Step 1: pytest:**
  - `write_tables` with a fake Spark recording `saveAsTable` calls → 16 tables, partitioned where `release_id` exists
  - `publish(dry_run=True)` returns a command without the key
  - a fixture-mode site → `PublishRefused`
  - a fake runner plus `responses`-mocked manifest with a mismatched `release_id` → `PublishVerificationError`
  - the key never appears in captured stdout or stderr (`capsys`)
- [ ] **Step 2:** Implement until green, then commit.

### Task 7: Databricks Asset Bundle and deployment docs

**Files:** `deploy/databricks/{databricks.yml,README.md}`, README deployment section

**`databricks.yml`:**
- One job, `language_ai_explorer_release`, with variables `catalog`, `schema`, `volume_path`, `connect_server`, `connect_content_guid`, `secret_scope`, `web_dist_archive`.
- Tasks, all `python_wheel_task` on the `lae` entry point: `fetch` → `build` → `export` → `validate` → `site` (using `--web-dist ${var.web_dist_archive}`, a prebuilt archive from CI uploaded to the volume) → `publish_uc` → `publish_posit` (`CONNECT_API_KEY` from `{{secrets/${var.secret_scope}/connect_api_key}}`, `--no-dry-run`).
- Raw, curated and dist paths point into `${var.volume_path}`.
- **Ruling:** the frontend is built in GitHub Actions (`web.yml` uploads `web-dist-<sha>.tar.gz` as an artifact) and not on the cluster, since Node isn't assumed on MEGA compute. The README also documents the alternative of building with Node on the cluster.

**README:**
- what to set: catalog, schema, volume, Connect GUID, secret scope, and the egress allowlist (the email draft's domains)
- `databricks bundle validate` / `deploy -t dev` / `run`
- that nothing here has run in MEGA or on Posit yet

- [ ] **Step 1:** Write the bundle, then run `databricks bundle validate` locally against a dummy profile (the CLI is installed at `/opt/homebrew/bin/databricks`). The expected result is schema-valid output, or an auth-only error that still shows the YAML parsed. Record which in the commit message.
- [ ] **Step 2:** End-to-end dry run locally:
  ```
  lae all
  lae site --web-dist web/dist
  lae publish-posit --dry-run --server https://connect.example --content-guid 00000000-0000-0000-0000-000000000000
  ```
  This prints a redacted command.
- [ ] **Step 3:** Commit.
