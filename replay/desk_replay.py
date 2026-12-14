"""Minute-by-minute SPY/ES decision replay. No orders, fills, or live connection."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
import hashlib
from io import TextIOWrapper
from math import isfinite
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
MINUTE = timedelta(minutes=1)
MULTIPLIER = 50


@dataclass(frozen=True)
class Market:
    mark: float
    bid: float | None = None
    ask: float | None = None

    def __post_init__(self):
        prices = (self.mark, self.bid, self.ask)
        if any(p is not None and (not isfinite(p) or p <= 0) for p in prices):
            raise ValueError("Marks and quotes must be finite and positive")
        if (self.bid is None) != (self.ask is None) or (
                self.bid is not None and self.bid > self.ask):
            raise ValueError("Quotes must be two-sided and not crossed")


@dataclass(frozen=True)
class Limits:
    shares: int = 0
    contracts: int = 0
    max_spy_shares: int = 650
    max_es_contracts: int = 2
    max_net_usd: float = 25_000
    max_age_min: int = 2
    entry_friction_bps: float = 0.75  # extra modeled fees/slippage beyond both half-spreads
    min_edge_bps: float = 1.0         # required residual, not an empirically fitted threshold


@dataclass(frozen=True)
class Tick:
    time_et: str
    action: str
    reason: str
    spy_age_min: int | None = None
    es_age_min: int | None = None
    basis_bps: float | None = None
    edge_bps: float | None = None
    candidate: str = ""
    order_spy_shares: int | None = None
    order_es_contracts: int | None = None
    projected_net_usd: float | None = None
    held_net_usd: float | None = None
    held_pnl_usd: float | None = None


def run(spy: dict[datetime, Market], es: dict[datetime, Market],
        start: datetime, end: datetime, limits: Limits) -> list[Tick]:
    """Replay the closed interval; data keyed by availability time, never bar start."""
    if start.tzinfo is None or end.tzinfo is None or end < start:
        raise ValueError("Use an ordered window with timezone-aware timestamps")
    if not all(isfinite(v) and v >= 0 for v in (
            limits.max_spy_shares, limits.max_es_contracts, limits.max_net_usd,
            limits.max_age_min, limits.entry_friction_bps, limits.min_edge_bps)):
        raise ValueError("Limits and friction must be finite and nonnegative")
    latest_spy = latest_es = anchor = None
    history: list[Tick] = []
    t = start
    while t <= end:
        if t in spy:
            latest_spy = (t, spy[t])
        if t in es:
            latest_es = (t, es[t])
        if anchor is None and t in spy and t in es:
            anchor = (spy[t].mark, es[t].mark)
        current = t
        t += MINUTE
        stamp = current.astimezone(ET).isoformat(timespec="minutes")
        if anchor is None:
            history.append(Tick(stamp, "PASS", "AWAIT_COMMON_ANCHOR"))
            continue
        spy_t, s = latest_spy
        es_t, e = latest_es
        sa = int((current - spy_t) / MINUTE)
        ea = int((current - es_t) / MINUTE)
        ages = dict(spy_age_min=sa, es_age_min=ea)
        spy0, es0 = anchor
        proxy = spy0 * e.mark / es0
        basis = 10_000 * (s.mark / proxy - 1)
        if max(sa, ea) > limits.max_age_min:
            # Keep the apparent gap for diagnosis, but never treat it as an edge.
            reason = ("STALE_BOTH" if min(sa, ea) > limits.max_age_min else
                      "STALE_SPY" if sa > limits.max_age_min else "STALE_ES")
            history.append(Tick(stamp, "PASS", reason, **ages, basis_bps=basis))
            continue

        held_net = s.mark * limits.shares + e.mark * MULTIPLIER * limits.contracts
        held_pnl = ((s.mark - spy0) * limits.shares
                    + (e.mark - es0) * MULTIPLIER * limits.contracts)
        observed = dict(**ages, basis_bps=basis, held_net_usd=held_net,
                        held_pnl_usd=held_pnl)
        if s.bid is None or e.bid is None:
            history.append(Tick(stamp, "PASS", "TRADE_PRINTS_ONLY", **observed))
            continue
        if sa != 0 or ea != 0:
            history.append(Tick(stamp, "PASS", "NO_CURRENT_TWO_LEG_QUOTES", **observed))
            continue

        # Buying SPY costs the ask; shorting ES earns its bid, and vice versa.
        # ES crosses are mapped into SPY units with the same anchored ratio.
        # This is an entry mark comparison, not realized P&L or a round-trip model.
        buy_edge = (spy0 * e.bid / es0 - s.ask) / proxy * 10_000
        sell_edge = (s.bid - spy0 * e.ask / es0) / proxy * 10_000
        sign = 1 if buy_edge >= sell_edge else -1
        edge = max(buy_edge, sell_edge) - limits.entry_friction_bps
        direction = "BUY_SPY_SELL_ES" if sign == 1 else "SELL_SPY_BUY_ES"
        # One-futures-lot proposal; share count uses contemporaneous crossed prices.
        spy_cross, es_cross = (s.ask, e.bid) if sign == 1 else (s.bid, e.ask)
        dq = sign * max(1, round(MULTIPLIER * es_cross / spy_cross))
        dc = -sign
        next_spy, next_es = limits.shares + dq, limits.contracts + dc
        projected = next_spy * s.mark + next_es * MULTIPLIER * e.mark
        idea = dict(**observed, edge_bps=edge, candidate=direction,
                    order_spy_shares=dq, order_es_contracts=dc,
                    projected_net_usd=projected)
        if edge < limits.min_edge_bps:
            history.append(Tick(stamp, "PASS", "EDGE_AFTER_COSTS_TOO_SMALL", **idea))
        elif (abs(next_spy) > limits.max_spy_shares
              or abs(next_es) > limits.max_es_contracts
              or abs(projected) > limits.max_net_usd):
            history.append(Tick(stamp, "PASS", "PROJECTED_LIMIT_BREACH", **idea))
        else:
            history.append(Tick(stamp, "PAPER_CANDIDATE", "CLEARS_SCREEN_NOT_A_FILL", **idea))
    return history


def fixture(start: datetime) -> tuple[dict[datetime, Market], dict[datetime, Market]]:
    stamp = lambda n: start + n * MINUTE
    # One positive candidate in each direction, a friction reject and a stale gap.
    # Price levels, spreads and timing are invented for these specific examples.
    spy = {stamp(i): Market(*values) for i, values in {
        0: (700, 699.99, 700.01), 1: (700.01, 700.00, 700.02),
        8: (701.38, 701.36, 701.40), 9: (700.70, 700.68, 700.72),
        10: (702.00, 701.98, 702.02), 11: (702.00, 701.98, 702.02),
    }.items()}
    es = {stamp(i): Market(v, v - .25, v + .25) for i, v in enumerate(
        (7000, 7001, 7002, 7004, 7008, 7010, 7012, 7014, 7014, 7014, 7014))}
    return spy, es


def read_vendor(path: Path, member: str, start: datetime, end: datetime) -> dict[datetime, Market]:
    bars = {}
    previous = None
    # FirstRate timestamps are New York bar starts; a close is observable at +1 min.
    with ZipFile(path) as archive, TextIOWrapper(archive.open(member), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            raw = datetime.fromisoformat(row["timestamp"])
            if raw.tzinfo is not None or raw.second or raw.microsecond:
                raise ValueError(f"{member}: expected a naive minute timestamp")
            if previous is not None and raw <= previous:
                raise ValueError(f"{member}: duplicate or out-of-order timestamp")
            previous = raw
            ts = (raw + MINUTE).replace(tzinfo=ET)
            if start <= ts <= end:
                if ts.replace(fold=0).utcoffset() != ts.replace(fold=1).utcoffset():
                    raise ValueError(f"{member}: ambiguous/nonexistent local minute in replay")
                volume = float(row["volume"])
                if not isfinite(volume) or volume < 0:
                    raise ValueError(f"{member}: invalid volume")
                if volume:
                    bars[ts] = Market(float(row["close"]))
    if not bars:
        raise ValueError(f"{member}: no positive-volume bars in window; check sample vintage")
    return bars


def summary(rows: list[Tick], limits: Limits, mode: str) -> str:
    from collections import Counter

    def fmt(val):
        return "unavailable" if val is None else f"{val:+,.2f}"

    end = rows[-1]
    cases = Counter(t.reason for t in rows)
    lines = [f"# Overnight desk replay ({mode})", "",
             f"- Evaluated {len(rows)} minutes, {rows[0].time_et} to {end.time_et}.",
             "- No orders or fills; inventory is fixed throughout.",
             f"- Carried inventory: {limits.shares:+d} SPY shares, {limits.contracts:+d} ES.",
             f"- Final held marks: net notional proxy USD {fmt(end.held_net_usd)}; "
             f"mark-to-mark P&L USD {fmt(end.held_pnl_usd)}.",
             f"- Final decision: {end.action} ({end.reason}).",
             "- Review next: verify both live quotes and reconcile any carried inventory "
             "before acting; investigate stale marks if present.", "",
             "## Decision counts", ""]
    lines.extend(f"- `{reason}`: {n}" for reason, n in sorted(cases.items()))
    stale = [t for t in rows if t.reason.startswith("STALE") and t.basis_bps is not None]
    if stale:
        worst = max(stale, key=lambda t: abs(t.basis_bps))
        lines += ["", f"Largest apparent stale-mark gap: {worst.basis_bps:+.2f} bp "
                  f"at {worst.time_et}. SPY age {worst.spy_age_min} min, "
                  f"ES age {worst.es_age_min} min. No executable edge estimated."]
    ideas = [t for t in rows if t.action == "PAPER_CANDIDATE"]
    if ideas:
        lines += ["", "## Paper candidates (independent snapshots; not executed)", ""]
        lines.extend(f"- {t.time_et}: {t.candidate}, {t.order_spy_shares:+d} SPY / "
                     f"{t.order_es_contracts:+d} ES; modeled entry edge {t.edge_bps:+.2f} bp."
                     for t in ideas)
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=["synthetic", "historical"], default="synthetic")
    p.add_argument("--night", type=date.fromisoformat, default=date(2026, 12, 10),
                   help="Evening date, New York time; historical mode")
    p.add_argument("--spy-zip", type=Path, default=Path("data/spy.zip"))
    p.add_argument("--es-zip", type=Path, default=Path("data/es.zip"))
    p.add_argument("--output", type=Path, default=Path("results"))
    p.add_argument("--shares", type=int)
    p.add_argument("--contracts", type=int)
    p.add_argument("--max-spy-shares", type=int, default=650)
    p.add_argument("--max-net-usd", type=float, default=25_000)
    args = p.parse_args(argv)
    historical = args.mode == "historical"
    n = args.night if historical else date(2000, 1, 3)  # unmistakably a fictional scenario
    start = datetime.combine(n, time(21, 1) if historical else time(21), ET)
    end = (datetime.combine(n + timedelta(days=1), time(4), ET) if historical
           else start + 11 * MINUTE)
    if historical:
        spy = read_vendor(args.spy_zip, "SPY_1min_sample.csv", start, end)
        es = read_vendor(args.es_zip, "ES_Z26_1min_sample.csv", start, end)
    else:
        spy, es = fixture(start)
    limits = Limits(shares=(args.shares if args.shares is not None else 0),
                    contracts=(args.contracts if args.contracts is not None else 0),
                    max_spy_shares=args.max_spy_shares, max_net_usd=args.max_net_usd)
    rows = run(spy, es, start, end, limits)
    if all(t.reason == "AWAIT_COMMON_ANCHOR" for t in rows):
        p.error("no common completed minute exists in this session")
    report = summary(rows, limits, args.mode)
    if historical:
        report += "\nSource ZIP SHA-256 (vendor files not redistributed):\n"
        for symbol, path in [("SPY", args.spy_zip), ("ES", args.es_zip)]:
            report += f"- {symbol}: `{hashlib.sha256(path.read_bytes()).hexdigest()}`\n"
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "decisions.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(rows[0])))
        writer.writeheader()
        writer.writerows(asdict(t) for t in rows)
    (args.output / "handoff.md").write_text(report, encoding="utf-8")
    print(report, end="")


if __name__ == "__main__":
    main()
