from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EngineId(str, Enum):
    LEAN = "lean"
    JESSE = "jesse"
    FREQTRADE = "freqtrade"
    HUMMINGBOT = "hummingbot"
    TENSORTRADE = "tensortrade"
    FINRL = "finrl"
    FINRL_X = "finrl_x"


class EngineStatus(str, Enum):
    PLANNED = "planned"
    NOT_INSTALLED = "not_installed"
    AVAILABLE = "available"
    DISABLED = "disabled"


class AssetClass(str, Enum):
    EQUITY = "equity"
    ETF = "etf"
    CRYPTO = "crypto"
    FUTURE = "future"


class EngineDescriptor(BaseModel):
    model_config = ConfigDict(frozen=True)

    engine_id: EngineId
    display_name: str
    upstream_url: str
    status: EngineStatus = EngineStatus.PLANNED
    integration_mode: str
    notes: str = ""


class EngineRunRequest(BaseModel):
    """Portable request contract; adapters translate it to engine-specific inputs."""

    run_id: str = Field(min_length=1)
    strategy_id: str = Field(min_length=1)
    asset_class: AssetClass
    symbols: list[str] = Field(min_length=1)
    timeframe: str = Field(min_length=1)
    start: datetime
    end: datetime
    initial_cash: float = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    fee_rate: float = Field(ge=0, le=1)
    slippage_rate: float = Field(ge=0, le=1)
    parameters: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def validate_window(cls, values: dict[str, Any]) -> dict[str, Any]:
        if values.get("start") and values.get("end") and values["start"] >= values["end"]:
            raise ValueError("start must be earlier than end")
        return values


class NormalizedTrade(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str = Field(min_length=1)
    side: str = Field(pattern="^(LONG|SHORT|BUY|SELL)$")
    quantity: float = Field(gt=0)
    entry_time: datetime
    entry_price: float = Field(gt=0)
    exit_time: datetime | None = None
    exit_price: float | None = Field(default=None, gt=0)
    gross_pnl: float | None = None
    fees: float = Field(default=0, ge=0)
    slippage: float = Field(default=0, ge=0)
    funding: float = 0
    currency: str = Field(min_length=3, max_length=3)


class EngineRunResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: str
    engine_id: EngineId
    engine_version: str
    strategy_id: str
    strategy_version: str
    dataset_id: str
    started_at: datetime
    completed_at: datetime
    trades: list[NormalizedTrade] = Field(default_factory=list)
    metrics: dict[str, float] = Field(default_factory=dict)
    configuration: dict[str, Any] = Field(default_factory=dict)
    source_commit: str | None = None
