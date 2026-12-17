# BIST 100 benchmark

Compares a finished `run_portfolio` output with the BIST 100 index (XU100) on
the same trading sessions.

## Data flow

```
ForInvest MCP historicalData ──► data/benchmark_xu100/responses/*.json ──► compare_benchmark ──► outputs/<new>/
 (one call per month)             (unchanged envelopes, new files only)    (offline, no SQL)      benchmark_*.csv/json
```

1. **Collect** (needs your ForInvest MCP session). Request one month per call,
   from the portfolio start to its end date, for example October 2025:

   ```json
   {"codes": ["XU100"], "period": "1440", "from": "20251023000000", "to": "20251031235959"}
   ```

   Save each result unchanged with `src.services.benchmark.fetch_daily_price_archive`
   (it writes `{"request", "response", "received_at"}` to a new file):

   ```python
   await fetch_daily_price_archive(client, code='XU100', start=date(2025, 10, 23),
                                   end=date(2025, 10, 31),
                                   output_path='data/benchmark_xu100/responses/xu100_2025-10.json')
   ```

2. **Compare** (offline):

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.compare_benchmark --portfolio outputs/<portfolio_run> --benchmark data/benchmark_xu100/responses --output outputs/<new_folder>
   ```

3. **In the combined report** (optional): pass the same archive to
   `compare_strategies`. Each strategy gets a `benchmark/` folder, and
   `report.html` shows the index as a dashed line scaled to the same start
   value, plus index return, excess return, months above the index, beta and
   monthly index returns:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.compare_strategies --benchmark data/benchmark_xu100/responses --output outputs/<new_folder>
   ```

   The report uses a benchmark folder only if it was made from the exact
   `daily_nav.csv` files of that strategy; otherwise no report is written.
   Without `--benchmark` the report is unchanged and makes no index claim.

## Outputs

| File | Content |
|---|---|
| `benchmark_daily_{net,gross}.csv` | Portfolio NAV, index close, index normalized to the same start NAV, cumulative and excess return |
| `benchmark_monthly_{net,gross}.csv` | Monthly portfolio and index return, excess return |
| `benchmark_summary.json` | Total and excess return, max drawdowns, beta, correlation, annual tracking error, input SHA-256 |

## Rules and limits

- Every portfolio session needs an index close. A missing day stops the run;
  nothing is filled, carried forward or fetched again.
- Conflicting closes for the same day across files stop the run.
- XU100 is a **price index**: dividends are not included, while the portfolio
  receives them. The summary marks this as `PRICE_INDEX_DIVIDENDS_EXCLUDED`.
  If you archive a total-return index instead, pass `--total-return-index`.
- The index is held from the first session; the portfolio stays in cash until
  its first rebalance. Results are research only.
