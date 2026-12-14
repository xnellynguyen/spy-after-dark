from datetime import date, datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from desk_replay import ET, MINUTE, Limits, Market, fixture, read_vendor, run


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime.combine(date(2000, 1, 3), time(21), ET)
        self.spy, self.es = fixture(self.start)

    def replay(self, limits=Limits(), minutes=11):
        return run(self.spy, self.es, self.start, self.start + minutes * MINUTE, limits)

    def test_both_sides_and_crossed_quotes(self):
        rows = self.replay()
        buy, sell = rows[9:11]
        self.assertEqual((buy.action, buy.candidate, buy.order_spy_shares, buy.order_es_contracts),
                         ("PAPER_CANDIDATE", "BUY_SPY_SELL_ES", 500, -1))
        self.assertEqual((sell.action, sell.candidate, sell.order_spy_shares, sell.order_es_contracts),
                         ("PAPER_CANDIDATE", "SELL_SPY_BUY_ES", -500, 1))
        self.assertAlmostEqual(buy.edge_bps, (701.375 - 700.72) / 701.4 * 10_000 - .75)
        self.assertAlmostEqual(sell.edge_bps, (701.98 - 701.425) / 701.4 * 10_000 - .75)

    def test_crossing_costs_reject_even_with_nonzero_gap(self):
        self.assertEqual(self.replay()[1].reason, "EDGE_AFTER_COSTS_TOO_SMALL")
        self.assertNotEqual(self.replay()[1].basis_bps, 0)

    def test_observed_price_gap_is_not_actionable_when_stale(self):
        row = self.replay()[7]
        self.assertEqual((row.action, row.reason, row.spy_age_min, row.es_age_min),
                         ("PASS", "STALE_SPY", 6, 0))
        self.assertGreater(abs(row.basis_bps), 19)
        self.assertIsNone(row.edge_bps)
        self.assertIsNone(row.held_pnl_usd)
        self.assertEqual(self.replay()[11].reason, "NO_CURRENT_TWO_LEG_QUOTES")

    def test_limit_gate_takes_priority_over_attractive_edge(self):
        row = self.replay(Limits(max_spy_shares=450))[9]
        self.assertEqual((row.action, row.reason), ("PASS", "PROJECTED_LIMIT_BREACH"))
        self.assertAlmostEqual(row.edge_bps, self.replay()[9].edge_bps)
        self.assertEqual(self.replay(Limits(shares=500, max_net_usd=10))[9].reason,
                         "PROJECTED_LIMIT_BREACH")
        self.assertEqual(self.replay(Limits(max_es_contracts=0))[9].reason,
                         "PROJECTED_LIMIT_BREACH")

    def test_replay_has_no_lookahead(self):
        full = self.replay()
        self.assertEqual(self.replay(minutes=7), full[:8])
        del self.es[self.start]
        self.assertEqual(self.replay()[0].reason, "AWAIT_COMMON_ANCHOR")

    def test_paper_ideas_never_change_inventory(self):
        rows = self.replay(Limits(shares=500, contracts=-1))
        row = rows[10]
        self.assertAlmostEqual(row.held_pnl_usd, 500 * (702 - 700) - 50 * (7014 - 7000))
        self.assertAlmostEqual(row.held_net_usd, 500 * 702 - 50 * 7014)

    def test_historical_bars_become_available_at_minute_end(self):
        with TemporaryDirectory() as temp:
            z = Path(temp) / "sample.zip"
            with ZipFile(z, "w") as archive:
                archive.writestr("minute.csv", "timestamp,close,volume\n"
                                 "2000-01-03 21:00:00,700,1\n2000-01-03 21:01:00,701,0\n")
            bars = read_vendor(z, "minute.csv", self.start, self.start + 2 * MINUTE)
        self.assertEqual(bars, {self.start + MINUTE: Market(700)})
        row = run(bars, bars, self.start, self.start + MINUTE, Limits())[-1]
        self.assertEqual(row.reason, "TRADE_PRINTS_ONLY")
        self.assertIsNone(row.edge_bps)

    def test_bad_quote_is_not_a_valid_market(self):
        for kwargs in ({"mark": float("nan")}, {"mark": 700, "ask": 700},
                       {"mark": 700, "bid": 701, "ask": 700}):
            with self.assertRaises(ValueError):
                Market(**kwargs)


if __name__ == "__main__":
    unittest.main()
