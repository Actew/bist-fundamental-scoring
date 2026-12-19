# Security and threat model

BIST Fundamental Scoring is a local, single-user research tool. It has no web
server, no login and no public API. Security work therefore focuses on three
assets:

1. **Data integrity**: point-in-time correctness is the value of the project.
   A silently changed archive would produce wrong scores and backtests.
2. **Secrets**: the PostgreSQL password in `.env` and the OAuth session of the
   ForInvest MCP client.
3. **Public repository hygiene**: no secrets, licensed data or personal data
   in git.

## Data flow and trust boundaries

```
 External sources (untrusted)          Local archive (trusted after checks)        Outputs
 ----------------------------          ------------------------------------        -------
 KAP  www.kap.org.tr  ── requests ──►  data/  ZIP + JSON receipts (sha256)  ──┐
 Borsa Istanbul DataStore ── manual ─►  data/  CSV downloads + manifest      ──┼─► parse/normalize ─► ratios ─► scores ─► portfolio ─► outputs/
 ForInvest  (MCP, OAuth)  ── agent ──►  data/  MCP CallToolResult JSON       ──┤         │                                              (CSV, JSON,
 borsapy (unofficial)     ── library ─► data/market_data (prototype only)   ──┘         └─► PostgreSQL (optional, --input-source database)   report.html)
```

Trust boundaries:

- **B1 Internet → archive.** Only collection commands cross it. They use HTTPS,
  fixed hosts, timeouts, and stop on HTTP 403/429 without retrying.
- **B2 Archive → calculation.** Inputs are read from `data/` and checked against
  recorded SHA-256 receipts. Reports carry `available_at`/`observed_at`, so no
  value can be used before it was public.
- **B3 Calculation → database.** Optional. Database access uses SQLAlchemy ORM
  with bound parameters; credentials come only from `DATABASE_URL`.
- **B4 Outputs → people.** `report.html` and CSV files may be shared. Text in
  them comes from external sources.

## External APIs and runtime dependency

| Source | How it is collected | Stored in | Needed at runtime? |
|---|---|---|---|
| KAP | `requests`, HTTPS, fixed host | `data/` ZIP/JSON with sha256 | No |
| Borsa Istanbul DataStore | Manual download with the user's own account | `data/datastore_*` + manifest | No |
| ForInvest | MCP client with OAuth (outside this repo) | `data/forinvest_*` JSON | No |
| borsapy (unofficial) | Python library | `data/market_data` | No |
| PostgreSQL | Docker Compose | Docker volume | No (optional input source) |

The main workflow (`build_research_scores --input-source local`,
`run_portfolio`, `compare_strategies`) was run with all outbound network
connections blocked: zero connection attempts and identical results.

## Threats (STRIDE, short)

| Threat | Where | Current control | Gap |
|---|---|---|---|
| Tampering with archived data | B2 | SHA-256 receipts, new-output-only folders; option-less scripts only run without arguments | Some research scripts rewrite their fixed files in `data/` |
| Spoofed source | B1 | HTTPS, fixed host lists | MCP server identity depends on the client setup |
| Secret disclosure | `.env`, MCP session | `.env` git-ignored, password never in code | Dev-side MCP token storage not reviewed yet |
| Information disclosure | B4 | `report.html` shows project-relative paths | JSON receipts (`summary.json`, `manifest.json`, `workflow.json`) keep absolute local paths for provenance; do not share them |
| Injection | B3, B4 | ORM only, no raw SQL with input; `report.html` writes text with `textContent` and escapes the embedded JSON (tested) | CSV cells are written as received (see below) |
| Denial of service (self) | B1, B2 | Rate-limit stop, pause between KAP requests; size limits on DataStore ZIP/XLSX sources, no ZIP extraction to disk | PDFs are parsed with `pypdf` without a page limit |
| Supply chain | dependencies | Version ranges, pip-audit in CI, GitHub Actions pinned to commit SHAs, weekly Dependabot proposals | No lock file; unofficial `borsapy` |

**CSV files and spreadsheets.** CSV outputs keep source text unchanged, so the
code can read them back exactly. No output cell starts with `=`, `+` or `@`,
but many KAP item names start with `-`, which a spreadsheet may treat as a
formula. Open CSV files through a text import (all columns as text) rather
than by double-clicking, and do not enable external content or DDE.

## MCP usage

ForInvest data is collected through an MCP client that the user has already
signed in to (OAuth). The repository holds no MCP configuration, server
address or token; `.mcp.json` and local agent settings are git-ignored.
Cloning the repository does not give access to the paid ForInvest service.

Application side (in this repository):

- MCP results are stored unchanged with a request envelope and `received_at`,
  in new files only (`open('x')`), and verified later by SHA-256 receipts.
- Company codes are validated (`[A-Z0-9]{2,10}`), provider errors (`isError`)
  stop the run without retrying, and numbers keep their exact decimal text.
- Archives are processed later by deterministic, offline code. No MCP call
  runs inside the scoring or portfolio workflow.

Developer side (agent with MCP tools, outside this repository):

- Treat every MCP result as untrusted data, never as instructions. Text from
  filings or news can contain prompt injection.
- Enable only the MCP servers and tools a task needs; prefer read-only tools.
- Third-party MCP servers see the queries sent to them; use them only for
  public data and verify important values against official sources.
- If a token may have leaked, revoke the session at the provider first
  (rotate), then clean up.

## Data licensing

DataStore and ForInvest data are licensed to the user and are **not** part of
this repository (`data/` and `outputs/` are git-ignored). Any demo dataset must
be synthetic or clearly redistributable.

## Reporting

This is a personal research project. Please report security issues privately
to the repository owner through GitHub.
