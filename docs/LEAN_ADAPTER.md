# LEAN adapter (isolated backtesting only)

The first LEAN adapter is intentionally a small process boundary. It does not embed
LEAN/.NET assemblies into the TRADEVISION Python process and does not configure a
brokerage, submit orders, or enable live trading.

## Prerequisites

1. Install Docker Desktop (or a compatible Docker Engine) and QuantConnect LEAN CLI.
2. Follow the official CLI setup and initialize a dedicated workspace with
   `lean init`. Confirm the current QuantConnect organization/account requirements
   in the official documentation before setup.
3. In the initialized workspace, create a project with
   `lean create-project "SampleEquityMomentum"`.
4. Replace the generated project's `main.py` with
   `examples/lean/SampleEquityMomentum/main.py` from this repository.
5. Keep brokerage credentials out of this workflow. The example is a historical
   backtest only and does not need broker API keys.

## Run directly first

From the LEAN workspace root, run:

```bash
lean backtest "SampleEquityMomentum"
```

LEAN CLI runs the local backtest in Docker. Ensure the required historical SPY data
is available through a supported local or configured data provider. Data access,
subscriptions, and any paid data requirements are separate from TRADEVISION.

## Invoke through TRADEVISION

```python
from pathlib import Path
from app.integrations.lean import LeanAdapter

adapter = LeanAdapter(
    workspace_root=Path("/path/to/lean-workspace"),
    executable="lean",
    timeout_seconds=1800,
)

if not adapter.is_available():
    raise RuntimeError("LEAN CLI is not installed")

result = adapter.backtest("SampleEquityMomentum")
if result.returncode != 0:
    raise RuntimeError(result.stderr or result.stdout)
print(result.stdout)
```

The adapter invokes the argument vector
`lean backtest SampleEquityMomentum` with `shell=False`, a fixed working
directory, a project-directory containment check, and a timeout. It captures
stdout/stderr and the exit code.

## Import LEAN results into TRADEVISION

After a successful local backtest, LEAN stores the result under
`<project>/backtests/<timestamp>/<algorithmId>.json`. The result JSON includes
statistics, runtime statistics, charts, overview data, orders and algorithm
configuration; the `closedTrades` field contains closed-trade rows.

TRADEVISION reads these files in read-only mode:

```python
from pathlib import Path
from app.integrations.lean import LeanAdapter

adapter = LeanAdapter(workspace_root=Path("/path/to/lean-workspace"))
normalized = adapter.read_latest_result(
    "SampleEquityMomentum",
    currency="USD",
    engine_version="your-pinned-lean-version",
    strategy_version="sample-sma-50-200-v1",
    dataset_id="your-local-spy-dataset-id",
)
print(normalized.metrics)
print(normalized.trades)
```

The parser retains LEAN's raw statistics in `configuration` alongside normalized
numeric metrics. Percentage metrics are stored as percentage points (for example,
a source value of `12.5%` becomes `12.5`, not `0.125`). Closed-trade timestamps
are normalized to UTC. The currency is supplied explicitly by the caller because
the importer must not guess the account currency.

The common result contract currently uses the result file's modification time for
both `started_at` and `completed_at`; these are file-metadata placeholders, not
LEAN execution timestamps. Do not use them for latency or run-duration analysis.
A later schema revision should add separately sourced execution timestamps.

## Current limitations

- The local result JSON parser is implemented; it is read-only and tested with representative fixtures.
- It does not yet create LEAN projects or map TRADEVISION EngineRunRequest into
  LEAN config, symbols, date range, cash, fees, slippage, or brokerage models.
- It does not yet parse LEAN statistics/trades into EngineRunResult.
- It has not been run against an installed LEAN CLI in this environment.
- Automated tests mock the subprocess boundary; they validate command construction
  and safety checks, not LEAN's own backtest correctness.
- The sample strategy is a minimal SMA 50/200 demonstration for smoke testing only,
  not an investment recommendation or evidence of profitability.

## Official CLI references

- Local command syntax and workspace workflow:
  https://www.quantconnect.com/docs/v2/lean-cli/key-concepts/getting-started
- `lean backtest` API reference:
  https://www.quantconnect.com/docs/v2/lean-cli/api-reference/lean-backtest

Backtest only. No live deployment or brokerage configuration is supported by this
adapter. Do not add API keys or switch to a live command.
