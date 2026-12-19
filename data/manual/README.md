# Manual data drops

Files in these subdirectories are not committed (see `.gitignore`); each
subdirectory exists so the pipeline has a stable path to read from.

## `equate/`

Download the EQUATE AI Resources data from https://www.equate-index.ai/en/pages/download
(the site returns intermittent 503s to automated fetches, so this is a manual,
one-off-per-release download) and place the CSV here unmodified. Record the
file's licence as shown on the download page and its version/date — the
pipeline's `source_registry` entry for EQUATE needs both before the adapter
will mark it `redistributable` and let it into the publication bundle.

Until that file is present, `lae fetch` for EQUATE is skipped and the
pipeline proceeds without it (EQUATE indicators show "Not available").
