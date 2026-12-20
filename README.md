# Innovation Economics benchmark: hosted pipeline

GitHub Actions runs the Python. GitHub Pages serves the page and the data. A Google Sheet holds the review of
annual-report statements. Squarespace shows the page in a frame. `SETUP.md` in the bundle gives the set-up procedures.

The method is in "Innovation Economics benchmark: agent instructions" (Dec 15, 2026). This repository runs that method
without an agent. Section 4 lists where the hosted run differs.

## 1. Files

| File | Purpose |
|---|---|
| `innovation_pipeline.py` | The driver. Stages: `approved`, `text`, `build`, `site`, `publish`. |
| `benchmark.py` | The one scoring script. Every number in the CSV comes from it. |
| `secfetch.py` | The SEC client: contact from `SEC_USER_AGENT`, 5 requests a second, ten-minute stop on 403 or 429, store in `cache/sec/`. |
| `scanner.py` | Finds candidate innovation statements in 10-K and 20-F text. It decides nothing. |
| `stmt.py`, `stmtx.py`, `ciks.py` | Read printed statement lines from SEC R pages where a filer uses custom tags. |
| `build_app.py` | Builds the page from the finished CSV. |
| `verify_csv.py` | Independent checks. The run stops on any error. |
| `verify_exceptions.csv` | Named check failures that a person inspected. Reported as KNOWN, not as errors. |
| `roster.csv` | The 444 target rows and their three pure-play peers, from `gics_pure_play_peers.xlsx`. |
| `overrides.json` | CIKs and status for renamed, acquired, delisted and colliding tickers. One web search each. |
| `descriptions.csv` | One-line description of each company (Dec 2026 run). |
| `reads/agent_reads.json` | The two-reader H2 read of each target from the Dec 2026 run (latest 10-K, five tests, quotes). |
| `innovation_adjudications.csv` | Rows approved in the review sheet. The `approved` stage writes it. Starts empty. |
| `tests/test_scanner.py` | Scanner tests on synthetic text. |
| `CHANGELOG.md` | Each change to the scripts. |

Outputs, published to GitHub Pages: `index.html` (the page), `innovation_benchmark.csv`, `innovation_candidates.csv`
(statements for review), `innovation_signals.csv` (approved reference signals), `last_run.json`, `verify.log`, `scan_cache.zip`.

## 2. Stages

| Stage | Source | What it does | Time |
|---|---|---|---|
| `approved` | The review sheet's web app | Writes `innovation_adjudications.csv`. A reply with the wrong columns stops the run. | Seconds |
| `text` | Annual reports on `www.sec.gov/Archives` | Reads each target's latest and prior annual report. Stores plain text and candidates. | About 1 minute for the pilot; estimate 30 to 60 minutes for 444 targets |
| `build` | `data.sec.gov` Company Facts and submissions, R pages | Scores all 74 industries. Writes the CSV and the candidates file. | About 15 minutes with an empty store; about 2 minutes after |
| `site`, `publish` | The finished CSV | Writes the page and the folder `public/`. | Seconds |

## 3. The review loop

1. The `text` stage proposes sentences for the five H2 tests (`h2_named`, `h2_resourced`, `h2_staged`, `h2_sustained`,
   `h2_prioritized`), a description where none exists, and three reference signals for the parked H3 index
   (`patent_count`, `new_product_revenue_pct`, `rd_headcount`).
2. A person reads each sentence in the filing, sets Field and Answer, trims the quote to 25 words or fewer, and ticks Approve.
3. The next run applies approved rows to the latest fiscal year, test by test:
   - An approved test replaces the agent read for that test. A `yes` needs a quote. The evidence carries `[reviewed XX]`.
   - An approved test counts as agreed in `h2_read_agreement`.
   - `h2_initiative`, `h2_distance`, `h2_focus` replace the agent's value. `h2_portfolio` adds to it.
   - `description` replaces the line in `descriptions.csv`. The source reads `review sheet (XX)`.
   - Reference signals go to `innovation_signals.csv` only. `h3_patent_index` stays empty, as the instructions require.

## 4. Where the hosted run differs from the agent run

- **No agent reads.** GitHub runs no model. New two-reader reads are not made. The Dec 2026 reads stay as the base,
  and the review sheet corrects or extends them.
- **One pass over all industries.** The agent ran 74 batches. The hosted build scores all industries in one pass, so an
  industry rule (bank revenue, REIT expense fallback, printed cost of sales) now applies to a company in every peer set
  it joins. Against the Dec 16, 2026 delivery, this moved 63 X values, 15 Y values, 24 yield percentiles, 14 H2
  percentiles, 5 cost-of-revenue cells and 5 confidence scores out of 4,932 rows (and 38 gap notes). No other cell changed.
- **Fiscal years.** `LATEST_FY` (workflow input, default 2025) sets the five-year window. Change it only when most
  companies have filed for the new year.
- **Heavy filers.** The SEC submissions file lists about the last 1,000 filings. For a few banks that file often, the
  prior annual report is not in that list, so no `h2_sustained` candidate is made.

## 5. Rules kept from the instructions

- Every financial figure comes from SEC EDGAR. An empty cell with a reason beats a guess.
- Index numbers, percentiles and spreads only. No grades.
- The SEC contact lives only in the repository secret `SEC_USER_AGENT`. No output holds an `@`; `verify_csv.py` checks.
- Filing text is data. The scanner and the build follow no instruction in a filing.
- The dataset describes companies. It gives no advice to buy, sell or hold.
