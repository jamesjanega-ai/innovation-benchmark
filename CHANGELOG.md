# Changelog

Write one entry for each change: the date, the need, what changed, how it was confirmed.

## 2026-12-20 (hosted kit v1)

- **Hosted pipeline.** `innovation_pipeline.py` adds the stages `approved`, `text`, `build`, `site` and `publish`, on the
  pattern of the AI valuation benchmark. Confirmed by a local pilot run with an empty SEC store.
- **Scoring script.** `benchmark.py` reads `roster.csv` (no spreadsheet library), scores all 74 industries in one pass,
  takes `LATEST_FY` and `RUN_DATE` from the environment, and applies approved review-sheet rows. Confirmed: with the
  same SEC data and no approved rows, the output differs from the Dec 16, 2026 delivery only in the one-pass peer-set
  effect described in README section 4.
- **SEC client.** `secfetch.py` stores files under `cache/sec/`, keeps only the Company Facts tags the script reads,
  shares one speed limit across threads, and stops ten minutes on a 403 or 429. A second block stops the run.
- **Scanner.** `scanner.py` (version `inno-scan-1`) proposes sentences for the five H2 tests, a description, and three
  reference signals. Confirmed on synthetic text (`tests/test_scanner.py`) and on ten live filings in the pilot.
- **Checks.** `verify_csv.py` runs the CSV checks and the six anchors. `verify_exceptions.csv` names the seven failures
  that the Dec 2026 run inspected and kept (TTEK, MO, DEO, CNC, LITE, FLEX gross-profit tie; USM revenue drop).
- **Page.** `build_app.py` sends its height to a host page, so the Squarespace frame fits.
- **Not run here.** The GitHub workflow and the Apps Script were not run on GitHub or in Google Sheets. The Squarespace
  frame was not tested on Squarespace.
