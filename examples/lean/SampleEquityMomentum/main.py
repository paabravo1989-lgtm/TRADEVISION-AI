from AlgorithmImports import *


class TradeVisionSmaBenchmark(QCAlgorithm):
    """Minimal LEAN sample for adapter smoke tests; not an investment strategy."""

    def initialize(self):
        self.set_start_date(2020, 1, 1)
        self.set_end_date(2024, 12, 31)
        self.set_cash(100_000)
        self.set_benchmark("SPY")

        self.symbol = self.add_equity("SPY", Resolution.DAILY).symbol
        self.fast = self.sma(self.symbol, 50, Resolution.DAILY)
        self.slow = self.sma(self.symbol, 200, Resolution.DAILY)
        self.set_warm_up(200, Resolution.DAILY)

    def on_data(self, data: Slice):
        if self.is_warming_up or not data.contains_key(self.symbol):
            return
        if not self.fast.is_ready or not self.slow.is_ready:
            return

        if self.fast.current.value > self.slow.current.value:
            if not self.portfolio[self.symbol].invested:
                self.set_holdings(self.symbol, 0.95)
        elif self.portfolio[self.symbol].invested:
            self.liquidate(self.symbol)
