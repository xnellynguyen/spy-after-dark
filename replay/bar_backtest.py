"""Five-night historical SPY/ES experiment using trade bars, not executable fills."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from pathlib import Path
from statistics import mean

# Place this file in replay/ alongside the existing desk replay.
from desk_replay import ET, MINUTE, MULTIPLIER, Market, read_vendor

SIGNAL_BP = 5.0
HOLD = 5
ENTRY_WAIT = 3
COSTS = (0.0, 0.5, 1.0, 2.0)
FIRST_NIGHT = date(2026, 12, 6)
NIGHTS = 5


@dataclass(frozen=True)
class RoundTrip:
    signal: datetime
    entry: datetime
    exit: datetime
    shares: int
    es_contracts: int
    spy_pnl: float
    es_pnl: float
    turnover: float

    @property
    def gross(self):
        return self.spy_pnl + self.es_pnl

    def net(self, bp):
        return self.gross - bp / 10_000 * self.turnover


def simulate(spy: dict[datetime, Market], es: dict[datetime, Market],
             start: datetime, end: datetime, delay: int = 1):
    """Walk the clock. Read marks only at their availability time."""
    if not 1 <= delay <= ENTRY_WAIT:
        raise ValueError("Entry delay must fall in the entry window")
    if start.tzinfo is None or end < start:
        raise ValueError("Invalid replay window")
    stats = Counter()
    trips: list[RoundTrip] = []
    anchor = pending = position = None
    # Stop entering early enough to allow a nominal exit before the close.
    last_signal = end - (ENTRY_WAIT + HOLD + 2) * MINUTE
    t = start
    while t <= end:
        common = t in spy and t in es
        if common:
            stats["common"] += 1
            s, e = spy[t].mark, es[t].mark
        if pending is not None:
            signal_t, side = pending
            age = (t - signal_t) / MINUTE
            if age > ENTRY_WAIT:
                stats["expired"] += 1
                pending = None
            elif common and age >= delay:
                shares = side * round(MULTIPLIER * e / s)
                position = signal_t, t, shares, -side, s, e
                stats["entered"] += 1
                pending = None
        if position is not None:
            signal_t, entry_t, q, c, s0, e0 = position
            if common and t >= entry_t + HOLD * MINUTE:
                trips.append(RoundTrip(
                    signal_t, entry_t, t, q, c,
                    q * (s - s0), c * MULTIPLIER * (e - e0),
                    abs(q) * (s0 + s) + abs(c) * MULTIPLIER * (e0 + e),
                ))
                position = None
            # Do not re-enter or send a new signal on the exit minute.
        elif pending is None and common:
            if anchor is None:
                anchor = s, e
            elif t <= last_signal:
                proxy = anchor[0] * e / anchor[1]
                gap = 10_000 * (s / proxy - 1)
                if abs(gap) >= SIGNAL_BP:
                    pending = t, (-1 if gap > 0 else 1)
                    stats["signals"] += 1
        t += MINUTE
    stats["unclosed"] = int(position is not None)
    stats["pending"] = int(pending is not None)
    return trips, stats


def dollar(n):
    return f"${n:,.2f}" if n >= 0 else f"-${abs(n):,.2f}"


def report(results, hashes):
    lines = ["# Historical bar backtest: does the SPY–ES gap survive costs?", "",
             "Five launch-week nights. **Trade-bar marks, not executable fills.**", "",
             "| Evening (ET) | Common minutes | Signals | Expired entries | Closed round trips | Unclosed positions | Gross P&L | Net at 1 bp |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    all_trips = []
    for day, trips, stats, _, _ in results:
        all_trips.extend(trips)
        lines.append(f"| {day} | {stats['common']} | {stats['signals']} | {stats['expired']} | "
                     f"{len(trips)} | {stats['unclosed']} | {dollar(sum(t.gross for t in trips))} | "
                     f"{dollar(sum(t.net(1) for t in trips))} |")
    gross, turnover = sum(t.gross for t in all_trips), sum(t.turnover for t in all_trips)
    lines += ["", f"Base run: **{len(all_trips)} completed trades**, **{dollar(gross)} gross P&L**. "
              f"Modeled turnover across both legs, entry and exit: {dollar(turnover)}."]
    if all_trips:
        lines.append(f"Average gross per trade: {dollar(mean(t.gross for t in all_trips))}. "
                     f"Mean time from signal to entry: {mean((t.entry-t.signal)/MINUTE for t in all_trips):.2f} min.")
        if gross > 0:
            lines.append(f"Break-even modeled friction: **{10_000*gross/turnover:.3f} bp** per dollar traded.")
        else:
            lines.append("There is no positive break-even cost: the run lost money before costs.")
    lines += ["", "## Cost and delay sensitivity", "",
              "Cost = basis points per dollar of absolute notional traded, on each leg and "
              "on entry and exit. These are scenarios, not measured costs.", "",
              "| Entry delay | Completed | Unclosed | " + " | ".join(f"{b:g} bp" for b in COSTS) + " |",
              "|---|---:|---:|" + "---:|" * len(COSTS)]
    for delay in (1, 2):
        selected = [t for _, base, _, alt, _ in results for t in (base if delay == 1 else alt)]
        open_count = sum((s if delay == 1 else alt_s)["unclosed"] for _, _, s, _, alt_s in results)
        lines.append(f"| At least {delay} min | {len(selected)} | {open_count} | "
                     + " | ".join(dollar(sum(t.net(bp) for t in selected)) for bp in COSTS) + " |")
    lines += ["", "Unclosed positions are excluded from P&L and disclosed above; an unclosed "
              "trade makes that run's closed-trade P&L incomplete.", "", "## Run and interpret", "",
              "```bash",
              "python replay/bar_backtest.py --spy-zip data/spy.zip --es-zip data/es.zip",
              "python -m unittest discover -s replay -v",
              "```", "",
              "1. Reset at each 9 p.m.–4 a.m. ET session. Anchor the fair-value proxy at the"
              " first common completed bar; update it by the ES return since that anchor.",
              "2. At a later common completion, fade a gap of at least 5 bp with one opposing"
              " ES contract and round SPY shares to the same entry notional.",
              "3. Enter at the first common bar close at least one minute after the signal"
              " (two in sensitivity), expiring the idea after three minutes. Positions do not overlap."
              " Close at the first common bar completion at least five minutes after entry."
              " Do not manufacture a close if that bar is missing.",
              "4. Mark both legs and subtract modeled friction from total traded notional.",
              "", "No order book, prevailing spread, sizing depth, legging risk, borrow, or"
              " actual commission data. Separate closing prints in one minute are not guaranteed"
              " simultaneous or fillable. The threshold and hold are illustrative; this is a five-night"
              " feasibility check, not independent validation, and is not the quote-based replay."
              " No raw vendor data are redistributed.", "",
              "Source ZIP fingerprints (SHA-256; originals required after sample rotation):"]
    lines += [f"- {symbol}: `{hashval}`" for symbol, hashval in hashes.items()]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--spy-zip", type=Path, default=Path("data/spy.zip"))
    p.add_argument("--es-zip", type=Path, default=Path("data/es.zip"))
    args = p.parse_args()
    windows = []
    for i in range(NIGHTS):
        day = FIRST_NIGHT + timedelta(days=i)
        windows.append((day, datetime.combine(day, time(21, 1), ET),
                        datetime.combine(day + timedelta(days=1), time(4), ET)))
    spy = read_vendor(args.spy_zip, "SPY_1min_sample.csv", windows[0][1], windows[-1][2])
    es = read_vendor(args.es_zip, "ES_Z26_1min_sample.csv", windows[0][1], windows[-1][2])
    results = []
    for day, start, end in windows:
        base = simulate(spy, es, start, end)
        slow = simulate(spy, es, start, end, delay=2)
        if not base[1]["common"]:
            p.error(f"No common marks on {day}; check the vendor archive")
        results.append((day, *base, *slow))
    print(report(results, {s: sha256(f.read_bytes()).hexdigest()
                           for s, f in (("SPY", args.spy_zip), ("ES", args.es_zip))}), end="")


if __name__ == "__main__":
    main()
