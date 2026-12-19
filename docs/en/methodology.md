# Methodology: ratios and the balanced strategy

English summary of [ratio_methodology.md](../ratio_methodology.md) (ratio
catalog 1.3.0) and [research_balanced_strategy.md](../research_balanced_strategy.md)
(`balanced_quality_value_research_v1`, 1.0.0). The Turkish documents remain the
reference; this page describes the same rules without the historical run logs.

## Principles

- **Point in time.** A filing or market value is used only after it was
  published. Later restatements never move into earlier months.
- **One scope per company.** Consolidated statements when they exist, otherwise
  solo. Growth is never computed across the two.
- **TTM and balances.** Income-statement and cash-flow items are trailing twelve
  months (TTM); balance-sheet items are the balance on the date. ROE and ROA use
  the average of the current balance and the balance twelve months earlier.
- **Missing stays missing.** Missing data, a zero or invalid denominator, or an
  economically meaningless result gives `NULL`, never zero.
- **No rounding.** Ratios are stored as exact decimals (`0.25` = 25%).
  Winsorizing and ranking happen only in the scoring layer.
- **Inflation accounting (TMS 29 / IAS 29).** Each filing's measurement basis
  (restated or nominal, and the restatement date) must be proven from the
  filing itself before figures from different filings are combined.

## The 13 ratios

| Code | Ratio | Formula | Better when |
|---|---|---|---|
| `RETURN_ON_EQUITY` | ROE | TTM net income / average equity | higher |
| `RETURN_ON_ASSETS` | ROA | TTM net income / average assets | higher |
| `NET_PROFIT_MARGIN` | Net margin | TTM net income / TTM revenue | higher |
| `REVENUE_GROWTH_YOY` | Revenue growth | current YTD / prior-year YTD − 1, same filing | higher |
| `NET_INCOME_GROWTH_YOY` | Net income growth | current YTD / prior-year YTD − 1, same filing | higher |
| `CURRENT_RATIO` | Current ratio | current assets / current liabilities | higher, capped |
| `DEBT_TO_EQUITY` | Financial debt / equity | interest-bearing debt / equity | lower |
| `NET_DEBT_TO_EBITDA` | Net debt / EBITDA | net debt / TTM EBITDA (approximation) | lower |
| `CFO_TO_NET_INCOME` | Cash conversion | TTM operating cash flow / TTM net income | higher, capped |
| `PRICE_TO_EARNINGS` | P/E | market cap / TTM net income | lower |
| `PRICE_TO_BOOK` | P/B | market cap / equity | lower (with positive ROE) |
| `EV_TO_EBITDA` | EV/EBITDA | enterprise value / TTM EBITDA | lower |
| `DIVIDEND_YIELD` | Net dividend yield | net cash dividends / market cap, same snapshot | higher |

Growth ratios compare the same cumulative period (Q1/Q1, H1/H1, 9M/9M, FY/FY)
from the comparative columns of one filing; they are not TTM growth.

EBITDA is approximated as operating profit plus depreciation and amortization.
For companies with several share classes (ISCTR), market cap is the sum of each
class's own close and share count from the same session.

## Sector rules

Ratios are ranked only within a sector group, because sectors differ in
structure.

- **Banks:** current ratio, debt/equity, net debt/EBITDA, cash conversion, net
  margin and EV/EBITDA are not used: debt and liquidity are part of the business
  model. ROE, ROA, P/E and P/B are compared with bank peers only.
- **Non-bank financials** (factoring): the same industrial ratios are excluded.
- **Insurance:** industrial debt, liquidity and cash-conversion ratios are not
  used.
- **Real estate investment trusts:** EV/EBITDA is excluded; P/E and margin can
  include fair-value gains.
- **Holdings:** without solo statements, debt/equity, net debt/EBITDA and
  EV/EBITDA are disabled.
- **Airlines:** standard net debt/EBITDA and EV/EBITDA are disabled because of
  lease liabilities.

## Invalid results

- Zero or negative net income: P/E and cash conversion are `NULL`.
- Zero or negative equity: ROE, debt/equity and P/B are `NULL`.
- Zero or negative EBITDA: net debt/EBITDA and EV/EBITDA are `NULL`.
- Zero or negative prior-period revenue or income: no growth percentage; a
  return to profit is flagged `TURNAROUND`.

Every result keeps an audit trail: cutoff, report period and publication time,
scope, raw inputs and currency, KAP report IDs, market source, sector profile,
status and warning flags.

| Status | Meaning |
|---|---|
| `OK` | All checks passed. |
| `NOT_APPLICABLE` | Ratio does not apply to the sector profile. |
| `MISSING_INPUT` | A required input is missing; not replaced by zero. |
| `INVALID_DENOMINATOR` | Denominator or validity condition fails. |
| `STALE_DATA` | Report or market data is too old. |
| `CURRENCY_MISMATCH` | Inputs would mix currencies. |
| `SCOPE_MISMATCH` | Sector or consolidation scope does not fit the profile. |

## Balanced strategy

The strategy combines quality and reasonable valuation. Weights and thresholds
were set before looking at returns; they were not optimized.

| Group | Ratio | Weight |
|---|---|---:|
| Profitability / quality | ROE | 15% |
| | ROA | 10% |
| | Net margin | 10% |
| Growth | Revenue growth | 8% |
| | Net income growth | 7% |
| Balance sheet / cash | Current ratio | 5% |
| | Financial debt / equity | 5% |
| | Net debt / EBITDA | 5% |
| | Cash conversion | 10% |
| Valuation / dividends | P/E | 10% |
| | P/B | 8% |
| | EV/EBITDA | 4% |
| | Net dividend yield | 3% |

Group totals: 35% quality, 15% growth, 25% balance sheet and cash, 25%
valuation. Dividends get a low weight so that growth companies are not punished
only for not paying out.

### Filters

1. ROE must be numeric `OK` and positive; P/E and P/B must be positive. A low
   P/B therefore never rewards losses.
2. At least 75% of the sector-applicable weight must be scorable, with at least
   two financial-quality ratios.
3. Where available: financial debt/equity between 0 and 2, net debt/EBITDA at
   most 4. Missing data does not pass the filter silently.
4. The valuation snapshot must not be in the future and at most 62 days old.
   Each ratio needs at least three valid peers in the same sector group.

### Scoring

Each ratio becomes a 0–100 percentile rank within its sector group on the same
date (ties get the average rank). Current ratio is capped at 3, cash conversion
at 2, and net debt/EBITDA is floored at 0 for scoring only.

```
available_score = weighted points / scored weight
coverage        = scored weight / sector-applicable weight
final_score     = available_score × coverage
```

Missing ratios are not filled with zero; the coverage factor is a visible
confidence penalty. Companies that pass the filters are ranked by final score
(ties broken by company code) and the top five are selected. If fewer than five
pass, the remaining slots stay empty.

## Timing and status

Selections are made at the end of the last trading day of each month and
executed at the next session's open. DataStore month-end valuations carry no
publication time, so every selection is marked `RESEARCH_ELIGIBLE` and every
report `research_only=true`: the results are research, not a fully validated
backtest.

## Sources

- [CFA Institute: Financial Analysis Techniques](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/financial-analysis-techniques)
- [IFRS Foundation: IAS 7 Statement of Cash Flows](https://www.ifrs.org/issued-standards/list-of-standards/ias-7-statement-of-cash-flows/)
- [Aswath Damodaran: Financial Measures and Ratios](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/definitions.html)
- [BIS: Bank Valuation and Price-to-Book Ratios](https://www.bis.org/publications/bank-valuation-and-price-to-book-ratios-pbrs)
- [MSCI quality indexes](https://www.msci.com/indexes/group/quality-indexes) and
  [S&P quality indices](https://www.spglobal.com/spdji/en/index-family/dividends-factors/single-factor/quality/)
  (general background only; this strategy does not copy them)
