from enum import Enum
from pydantic import BaseModel, Field

class SignalSide(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    WAIT = "WAIT"

class Signal(BaseModel):
    symbol: str
    timeframe: str
    side: SignalSide
    confidence: float = Field(ge=0, le=1)
    reasons: list[str] = []
    features: dict[str, float] = {}
