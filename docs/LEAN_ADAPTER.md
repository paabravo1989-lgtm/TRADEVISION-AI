# LEAN adapter (isolated backtesting only)

The first LEAN adapter is intentionally a small process boundary. It does not embed
LEAN/.NET assemblies into the TRADEVISION Python process and does not configure a
brokerage, submit orders, or enable live trading.

## Prerequisites

1. Install and configure QuantConnect LEAN CLI independently, following the official
   documentation: https://www.quantconnect.com/docs/v2/lean-cli
2. Create a LEAN local project in a dedicated workspace, for example
   `lean init` followed by `lean create-project "SampleStrategy"`.
3. Configure the project and its data locally. TRADEVISION does not download or
   redistribute QuantConnect datasets.
5. Keep brokerage credentials out of this workflow.

## Invocation from TRADEVISION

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

result = adapter.backtest("SampleStrategy")
if result.returncode != 0:
    raise RuntimeError(result.stderr or result.stdout)
print(result.stdout)
```

The adapter invokes the argument vector `lean backtest SampleStrategy` with
`shell=False`, a fixed working directory, a project-directory containment check,
and a timeout. It captures stdout/stderr and the exit code.

## Current limitations

- This is a process launcher, not yet a result parser.
- It does not yet create LEAN projects or map TRADEVISION EngineRunRequest into
  LEAN config, symbols, date range, cash, fees, slippage, or brokerage models.
- It does not yet parse LEAN statistics/trades into EngineRunResult.
- It has not been run against an installed LEAN CLI in this environment.
- Automated tests mock the subprocess boundary; they validate command construction
  and safety checks, not LEAN's own backtest correctness.
- The CLI command syntax and workspace layout must be smoke-tested against the
  pinned LEAN CLI version before declaring the adapter operational.

## Safety

Backtest only. No live deployment or brokerage configuration is supported by this
adapter. Do not add API keys or switch to a live command.

## Official CLI references

- Local command syntax and workspace workflow: https://www.quantconnect.com/docs/v2/lean-cli/key-concepts/getting-started
- `lean backtest` API reference: https://www.quantconnect.com/docs/v2/lean-cli/api-reference/lean-backtest

The official CLI runs local backtests in Docker and writes result files under the
project's backtests directory by default. Confirm current organization/account
requirements and Docker prerequisites in the official documentation before setup.
