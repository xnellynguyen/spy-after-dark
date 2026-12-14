from datetime import datetime
import unittest

from bar_backtest import simulate
from desk_replay import ET, MINUTE, Market


class BacktestTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 12, 6, 21, 1, tzinfo=ET)

    def mark(self, n):
        return self.start + n * MINUTE

    def cases(self, vals, delay=1):
        spy = {self.mark(n): Market(p) for n, p in vals.items()}
        es = {t: Market(7000) for t in spy}
        return simulate(spy, es, self.start, self.mark(20), delay)

    def test_entry_is_later_and_hold_uses_elapsed_time(self):
        trips, stats = self.cases({0: 700, 1: 699, 2: 699.5, 8: 700})
        self.assertEqual((stats["entered"], stats["unclosed"]), (1, 0))
        t, = trips
        self.assertEqual((t.signal, t.entry, t.exit), tuple(map(self.mark, (1, 2, 8))))
        self.assertEqual((t.shares, t.es_contracts), (500, -1))
        self.assertAlmostEqual(t.gross, 250)
        self.assertAlmostEqual(t.net(1), 250 - 139.975)

    def test_fade_rich_spy(self):
        trips, _ = self.cases({0: 700, 1: 701, 2: 700.5, 7: 700})
        t, = trips
        self.assertEqual(t.es_contracts, 1)
        self.assertLess(t.shares, 0)
        self.assertGreater(t.gross, 0)

    def test_expired_signal_does_not_use_late_bar(self):
        trips, stats = self.cases({0: 700, 1: 699, 5: 700, 10: 700})
        self.assertEqual(trips, [])
        self.assertEqual(stats["expired"], 1)

    def test_unclosed_trade_disclosed_without_imputed_exit(self):
        trips, stats = self.cases({0: 700, 1: 699, 2: 699})
        self.assertEqual(trips, [])
        self.assertEqual(stats["entered"], 1)
        self.assertEqual(stats["unclosed"], 1)

    def test_no_stale_signal_or_same_bar_entry(self):
        spy = {self.mark(0): Market(700), self.mark(1): Market(699)}
        es = {self.mark(0): Market(7000), self.mark(2): Market(7000)}
        _, stats = simulate(spy, es, self.start, self.mark(20))
        self.assertEqual(stats["signals"], 0)

    def test_delay_and_no_duplicate_position(self):
        trips, stats = self.cases({0: 700, 1: 699, 2: 699.2, 3: 699.4, 4: 699.5,
                                   5: 699.5, 8: 699.6}, delay=2)
        t, = trips
        self.assertEqual(t.entry, self.mark(3))
        self.assertEqual(stats["entered"], 1)


if __name__ == "__main__":
    unittest.main()
