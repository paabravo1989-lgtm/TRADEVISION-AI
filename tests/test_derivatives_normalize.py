import unittest

from tradevision_derivatives.normalize import normalize


class NormalizeTests(unittest.TestCase):
    def test_missing_fields_are_none(self):
        rows = normalize(
            {"data": [{"exchange": {"name": "Demo"}, "market_pair": "BTC-USDT"}]},
            "BTC",
        )
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["funding_rate"])
        self.assertIsNone(rows[0]["open_interest_usd"])

    def test_cmc_v5_derivatives_shape(self):
        payload = {
            "data": {
                "crypto_id": 1,
                "symbol": "BTC",
                "market_pairs": [{
                    "market_pair_symbol": "BTC/USDT",
                    "category": "perpetual",
                    "exchange": {
                        "exchange_id": 270,
                        "exchange_name": "Binance",
                        "exchange_slug": "binance",
                    },
                    "exchange_reported_quotes": [{
                        "price": 42962.3,
                        "volume_24h_quote": 15057078206.05,
                        "open_interest": 4984379671.3452,
                        "funding_rate": 7.116e-05,
                        "last_updated": "2026-12-16T17:15:16.000Z",
                    }],
                    "quotes": [{
                        "price": 42916.08993929,
                        "volume_24h": 15040545549.826704,
                        "open_interest": 4984379671.3452,
                        "last_updated": "2026-12-16T17:15:16.000Z",
                    }],
                }],
            }
        }
        rows = normalize(payload, "BTC")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["exchange"], "Binance")
        self.assertEqual(row["market_pair"], "BTC/USDT")
        self.assertEqual(row["price"], 42916.08993929)
        self.assertEqual(row["volume_24h_usd"], 15040545549.826704)
        self.assertEqual(row["open_interest_usd"], 4984379671.3452)
        self.assertEqual(row["funding_rate"], 7.116e-05)
        self.assertEqual(row["source_updated_at"], "2026-12-16T17:15:16.000Z")
        self.assertIn("exchange_reported_quotes", row["raw"])

    def test_empty(self):
        self.assertEqual(normalize({"data": []}, "ETH"), [])


if __name__ == "__main__":
    unittest.main()
