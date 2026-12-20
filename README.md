# Language AI Resource Explorer

A static, policy-facing explorer of where languages, and the countries and regions that speak them, lack the digital text data AI systems need. It brings together existing research data (Glottolog, FineWeb2/BYOL, EQUATE, OPUS, URIEL+, Joshi et al. 2020, NLLB/Meta resource levels and UN census language tables). It is not a readiness index or a ranking.

- Design: [`docs/superpowers/specs/2026-12-19-language-ai-explorer-design.md`](docs/superpowers/specs/2026-12-19-language-ai-explorer-design.md)
- Pipeline plan: [`docs/superpowers/plans/2026-12-19-pipeline.md`](docs/superpowers/plans/2026-12-19-pipeline.md)

## Repository layout

```
pipeline/            Python package lae_pipeline (CLI: lae) and its tests
data/raw/            fetched source snapshots (gitignored, except the frozen UN census table)
data/manual/         sources that cannot be fetched by script (EQUATE), committed with provenance
data/reference/      reviewed reference files (NLLB 2022 Table 1, census language crosswalk)
scripts/one_time/    one-off extraction and scraping scripts behind the reference files
docs/                spec and plans
```

## Data pipeline

Requires Python 3.11 and [uv](https://docs.astral.sh/uv/).

```bash
cd pipeline
uv sync
uv run pytest            # offline; uses slices of the real source files in tests/fixtures
uv run lae fetch         # download pinned sources into data/raw (OPUS takes ~15 minutes)
uv run lae build         # curated Parquet tables in build/curated/<release_id>/
uv run lae export        # static bundle in dist/data/
uv run lae validate --expect-mode production
uv run lae all           # all four steps
```

`--release-id` names the data release (default: today). `--snapshot-date` selects the snapshot of the date-pinned sources (World Bank, ISO 639-3, OPUS). `lae fetch --only opus` refetches a single source; existing files are reused only if they match their recorded checksum.

### What the bundle contains

`dist/data/` holds:
- `manifest.json`: release, mode, schema version, sources and per-file sha256
- `languages.json`: one row per in-scope language
- `countries.json`, including the census indicator where usable
- `regions.json`, `sources.json` and `qa-summary.json`
- `lang/<glottocode>.json`: per-language detail
- `NOTICE.md`: attribution for every source

`lae validate` fails closed on checksum mismatches, unlisted files, invalid identifiers or tiers, published values from a non-redistributable source, a mode mismatch, and (in production) suspiciously small outputs.

### Definitions

- **Language universe:** Glottolog v5.4 language-level entries, excluding sign languages, unclassifiable entries, artificial languages, bookkeeping entries and extinct languages. That leaves 6,801 languages.
- **Resource tier:** BYOL thresholds applied to FineWeb2 word counts. Very low ≤ 5M words; low ≤ 2B; medium ≤ 100B; high > 100B. Unknown means no measurement, which is not the same as very low.
- **Population indicator:** the share of a country's population whose census language is very low or low resource. It uses UN Demographic Yearbook table 27, and only census tabulations where each person is counted once. Coverage, census year and footnotes are always reported alongside the share.

### Caveats and open TODOs

- **UN census data is a frozen 2026-12-19 snapshot.** UNdata's CSV download and paging endpoints returned HTTP 404, so the table was scraped once (`scripts/one_time/scrape_undata_table27.py`). `lae fetch` does not refresh it: `sources/undata.fetch_undata_population` raises `NotImplementedError` until UNdata's programmatic access works again.
- **EQUATE is a manual download** (the site rejects scripted requests). To refresh it, download the CSV, place it in `data/manual/equate/` and update its `_fetch.json`. Only the AI Resources sub-index and its measures are used.
- **OPUS counts are raw and overlapping**, not unique sentence pairs. Swahili is filed under the macrolanguage code `sw` in OPUS, so the individual language `swh` shows no OPUS count. It is reported in the QA summary, not merged.
- **Related languages are candidates for investigation**, not validated transfer recommendations.
- **Posit Connect deploy not yet run for real:** it needs a server, a content GUID and the API key in a Databricks secret.

## Web app

```bash
cd web
yarn install          # the corporate firewall blocks the default npm registry; yarn's works
yarn dev              # needs a bundle in web/public/data (copy dist/data there)
yarn test             # unit tests
yarn e2e              # builds the fixture bundle and site, serves it at /content/test-guid/, runs Playwright
```

`lae site --web-dist web/dist` assembles the deployable site (web build plus validated bundle) in `dist/site`.

## Deployment

The Databricks job and the Posit Connect publishing steps are described in [`deploy/databricks/README.md`](deploy/databricks/README.md). `lae publish-posit` is a dry run unless `--publish-mode deploy` is given, and refuses fixture or invalid bundles.

## Licences

Data sources keep their own licences; see `dist/data/NOTICE.md` after an export. URIEL+, EQUATE and the NLLB paper are CC BY-SA 4.0, so data derived from them is shared under the same terms.
