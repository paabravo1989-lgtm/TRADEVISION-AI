import os
from dataclasses import dataclass
@dataclass(frozen=True)
class Config:
 exchange_id:str=os.getenv("TV_CRYPTO_EXCHANGE","binance")
 quote:str=os.getenv("TV_CRYPTO_QUOTE","USDT")
 universe_size:int=int(os.getenv("TV_CRYPTO_UNIVERSE_SIZE","100"))
 scan_seconds:int=int(os.getenv("TV_CRYPTO_SCAN_SECONDS","60"))
 min_quote_volume:float=float(os.getenv("TV_CRYPTO_MIN_VOLUME","5000000"))
 paper_equity:float=float(os.getenv("TV_PAPER_EQUITY","1000"))
 risk_per_trade:float=.02
 max_aggregate_risk:float=.03
 max_daily_loss:float=.05
 max_positions:int=2
