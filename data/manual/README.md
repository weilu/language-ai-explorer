# Manual data drops

Sources that cannot be fetched by script live here. Each subdirectory has a
`_fetch.json` recording provenance, licence and citation.

## `equate/`

Download the EQUATE AI Resources data from https://www.equate-index.ai/en/pages/download
(the site returns intermittent 503s to automated fetches, so this is a manual,
one-off-per-release download) and place the CSV here unmodified. Commit it alongside an updated
`_fetch.json` (file name, sha256, row count, date). EQUATE is CC BY-SA 4.0:
the citation in `_fetch.json` must stay intact, because the export step copies
it into the bundle's `NOTICE.md`.
