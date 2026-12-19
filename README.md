# BIST Fundamental Scoring

[![Tests](https://github.com/Actew/bist-fundamental-scoring/actions/workflows/tests.yml/badge.svg)](https://github.com/Actew/bist-fundamental-scoring/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A point-in-time research pipeline for Borsa Istanbul stocks. It reads company
filings and market data, computes financial ratios, ranks companies within their
sector, picks five stocks each month and simulates the resulting portfolio.

**Research only.** Results are simulations, not investment advice, and the
backtest is not fully validated (`fully_validated_backtest=false`).

## What it does

1. **Collects evidence:** financial statements from KAP (the public disclosure
   platform), prices and valuations from Borsa Istanbul DataStore, cross-checks
   from ForInvest. Every source file is pinned by its SHA-256 hash.
2. **Computes 13 ratios** per company and month (ROE, ROA, P/E, P/B, debt/equity,
   dividend yield, …) using only filings published before each cutoff, with
   inflation-accounting (TMS 29) and unit checks per filing.
3. **Scores companies against sector peers** (banks, holdings, non-financials)
   with configurable weights and filters, and selects the top five each month.
4. **Simulates a portfolio** from the next session's open, with net and gross
   dividend scenarios, optional costs and lot sizes.
5. **Writes an offline report** (`report.html`) that compares strategies and the
   XU100 index on the same sessions.

## Quick start

Requires Python 3.14. The commands need the licensed data under `data/`, which
is not in this repository (see [Limitations](#limitations)); without it, run the
tests only.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

With the local data archive:

```powershell
# BIST 30: three strategies + XU100
.\.venv\Scripts\python.exe -m scripts.compare_strategies --benchmark data/benchmark_xu100/responses --output outputs/new_bist30
# BIST 50
.\.venv\Scripts\python.exe -m scripts.compare_strategies --run-settings config/run_settings_bist50_full.toml --benchmark data/benchmark_xu100/responses --output outputs/new_bist50
```

Each command needs a new output folder and writes `report.html`, `report.json`
and `workflow.json` (inputs and output hashes).

## Sample results

23 Oct 2025 – 23 Oct 2026, 252 sessions, 1,000,000 TRY, no costs, net dividends.

| Run | Return | Max drawdown |
|---|---:|---:|
| BIST 30, balanced (main strategy) | −5.0% | −36.5% |
| BIST 30, quality-focused | +6.9% | −32.0% |
| BIST 30, stricter filters | −0.7% | −34.2% |
| BIST 50, balanced | +0.9% | −23.6% |
| XU100 price index | +4.8% | −26.5% |

![BIST 30 balanced strategy vs XU100 in report.html (labels in Turkish)](docs/images/report_bist30.png)

*`report.html` for BIST 30, balanced strategy: net and gross dividend
portfolios against XU100 scaled to the same starting value.*

The value of the project is the data discipline, not these returns: one year is
too short to judge a strategy.

## Design choices

- **Point in time:** a filing is used only after its publication time; later
  restatements never leak into earlier months.
- **Fail closed:** missing or unproven inputs stay missing. The engine stops on
  unreviewed corporate actions or dividends instead of guessing.
- **Evidence files:** `config/*_reviews.*` hold one machine-generated record per
  filing or event (source URL, page, hashes). They are long by design.
- **Stable engine:** the BIST 50 extension added data and wrappers only; BIST 30
  outputs stayed byte-identical.

## Limitations

- **Data is not included.** DataStore and ForInvest data are licensed, so others
  can run the tests but not reproduce the results.
- **Publication times:** DataStore valuations carry no publication date, so some
  months may use figures that were not yet public.
- **Single-company sensitivity:** TSKB, a development bank compared with
  commercial banks, is picked every month in BIST 50. Without it the BIST 50
  return would be +13.2%; the strategy was not changed after seeing this.
- **Data gaps:** VAKBN, BRSAN and KUYAS are often unscored because their
  inflation-accounting basis could not be proven from the filings. MAVI has a
  February–January fiscal year, which the TTM calculation does not support yet.
- **Reading returns:** fills at the next open are an assumption; costs are zero
  unless set; XU100 excludes dividends while the portfolio receives them. Small
  capital with large lots leaves cash idle (100k TRY, lot 100: ~43% average
  cash), and the momentum variant can hold empty slots in cash.

## More documentation

- [Methodology: ratios and the balanced strategy](docs/en/methodology.md)
- [Documentation index (Turkish)](docs/README.md)
- [Detailed usage (Turkish)](docs/ayrintili_kullanim.md)
- [Command guide (Turkish)](scripts/README.md)
- [XU100 benchmark](docs/benchmark.md)

## Data sources and affiliation

This project is not affiliated with, endorsed by or sponsored by ForInvest or
Borsa Istanbul. Market data and valuations were obtained under the author's own
personal subscriptions for private research and are not included in this
repository. KAP disclosures are public. BIST, BIST 30, BIST 50 and XU100 are
Borsa Istanbul names, used here only to describe the data.

## Acknowledgements

Prototype price downloads use [borsapy](https://github.com/saidsurucu/borsapy),
which is not an official Borsa Istanbul source.

## License

[MIT](LICENSE)
