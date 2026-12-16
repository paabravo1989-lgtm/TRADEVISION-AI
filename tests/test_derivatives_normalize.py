import unittest
from tradevision_derivatives.normalize import normalize

class NormalizeTests(unittest.TestCase):
    def test_missing_fields_are_none(self):
        rows=normalize({'data':[{'exchange':{'name':'Demo'},'market_pair':'BTC-USDT'}]},'BTC')
        self.assertEqual(len(rows),1)
        self.assertIsNone(rows[0]['funding_rate'])
        self.assertIsNone(rows[0]['open_interest_usd'])
    def test_empty(self):
        self.assertEqual(normalize({'data':[]},'ETH'),[])

if __name__=='__main__': unittest.main()
