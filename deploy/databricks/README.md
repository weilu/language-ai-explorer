# Databricks release job

`databricks.yml` defines one job, `language_ai_explorer_release`, with these tasks:

```
build → export → validate → site → publish_posit
                          └→ publish_uc
```

Every task runs the `lae` CLI from the pipeline wheel, which the bundle builds with `uv build`.

## What the job reads and writes

All paths sit under `/Volumes/<catalog>/<schema>/<volume>/language_ai_explorer/` (default `prd_mega.slangu252.vlangu252`):

| Path | Contents | Who writes it |
|---|---|---|
| `raw/` | Source snapshots in the layout `lae fetch` produces | `lae fetch` (once the egress allowlist exists), or uploaded from a local `data/raw` |
| `manual/`, `reference/` | EQUATE CSV, NLLB table, census crosswalk | Copied from the repo's `data/manual` and `data/reference` |
| `web/web-dist.tar.gz` | Prebuilt frontend | GitHub Actions `web` workflow artifact, uploaded here |
| `curated/<release>/` | Curated Parquet tables | `build` |
| `dist/data`, `dist/site` | Publication bundle and assembled site | `export`, `site` |

`publish_uc` also writes every curated table to `<catalog>.<schema>.<table>` as Delta. Tables are partitioned by `release_id`, and a re-run replaces only that release's partition.

## Secrets

The Posit Connect API key is read from the secret `{{secrets/<secret_scope>/<secret_key>}}` (defaults `connect` / `connect_api_key`). Only the `publish` job cluster sees it, as `CONNECT_API_KEY`. It never appears in the repo, in job parameters or in logs: `rsconnect` reads it from the environment.

## Running

```bash
cd deploy/databricks
databricks -p <profile> bundle validate
databricks -p <profile> bundle deploy -t dev

# Data tasks only (no Posit step), e.g. before the secret exists:
databricks -p <profile> bundle run -t dev release --only build,export,validate,site,publish_uc

# The Connect host and content GUID are set when deploying (the API key is sent to
# that host, so a run can't redirect it). Then dry-run, then publish for real:
databricks -p <profile> bundle deploy -t dev \
  --var connect_server=https://<connect-host> --var connect_content_guid=<guid>
databricks -p <profile> bundle run -t dev release
databricks -p <profile> bundle run -t dev release --params publish_mode=deploy
```

## Staging data before the egress allowlist exists

Until outbound access to the source hosts is approved, fetch locally and copy the snapshots into the volume:

```bash
uv run --project pipeline lae fetch
databricks fs cp -r data/raw/<source> dbfs:/Volumes/prd_mega/slangu252/vlangu252/language_ai_explorer/raw/<source>
```

The UN census table is a frozen one-time snapshot; upload only its `population_by_language.csv` and `_fetch.json`.

## Frontend build

Node isn't assumed on the cluster. The GitHub Actions `web` workflow uploads `web-dist.tar.gz` as an artifact; copy it to `web/` in the volume.

Alternatively, on compute that has Node, run `yarn install --frozen-lockfile && yarn build` in `web/` and pass `--web-dist web/dist` to `lae site`.

## Requirements and caveats

- **Python dependencies:** the wheel's dependencies (pandas, pyarrow, numpy, requests, urielplus), plus `rsconnect-python` on the publish task, are installed from PyPI when the cluster starts. That needs PyPI access or a workspace PyPI mirror.
- **Compute:** job compute uses the `Job Compute` policy (Standard_E4ds_v5, Photon, 1–4 workers). The pipeline itself is single-node pandas; Spark is used only by `publish_uc`.
- **Tested 2026-12-20 on MEGA (`dev` target):** `build`, `export`, `validate`, `site` and `publish_uc` succeeded on `Job Compute` clusters; the 16 Delta tables landed in `prd_mega.slangu252`.
- **Not yet exercised:** the real Posit Connect deploy, which needs a Connect server, a content GUID and the stored key.
- **Known slowness:** `export` (~12 min) and `site` (~26 min) are dominated by writing and copying ~6,800 small per-language JSON files through the `/Volumes` mount. A follow-up could stage `dist/` on local disk and copy a single archive to the volume.
