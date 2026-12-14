# Would you trade that SPY gap?

An overnight **trade / pass** replay for a one-lot SPY–E-mini hedge. Read the latest available marks, decide whether the apparent gap could survive crossing both markets, then check projected inventory. This is a paper decision tool, not a backtest or an order router.

## What the replay showed

| Input | Moment (New York) | Desk decision |
|---|---|---|
| **Historical**, Dec 10–11, 2026 | 10:15 p.m. | **Pass.** SPY appeared 3.96 bp rich versus the futures-based proxy, but its last completed trade bar was five minutes old. No live quotes were available. |
| **Synthetic**, stress case | 9:07 p.m. | **Pass.** The gap looked almost 20 bp cheap. SPY was six minutes stale even though ES was current. |
| **Synthetic**, fresh quotes | 9:09 p.m. | **Paper candidate:** buy 500 SPY, short one ES. The modeled entry edge was +8.59 bp after both crosses and an additional friction allowance. |
| **Same synthetic quotes**, tighter cap | 9:09 p.m. | **Pass.** A 450-share position cap vetoes the same 500-share candidate. |

On the full historical night, **15 of 420** minutes triggered the stale-SPY gate. The remaining 405 had recent trade prints but still no two-sided quotes, so none were scored as candidates. The carried +500 SPY / −1 ES paper position marked **+$65** from its opening common marks to its closing marks. That is not a strategy return or an estimated fill.

Read the [historical handoff](historical_handoff.md) and [synthetic decision log](synthetic_decisions.csv).

## Run it

From the repo root, with Python 3.10+ (standard library only; an IANA timezone database is required, so install `tzdata` on Windows if needed):

```bash
python replay/desk_replay.py --output results/synthetic
python replay/desk_replay.py --max-spy-shares 450 --output results/tight-limit
python -m unittest discover -s replay -v
```

For the historical replay, place the matching December 2026 [SPY](https://firstratedata.com/i/etf/SPY) and [ES](https://firstratedata.com/i/futures/ES) sample ZIPs at `data/spy.zip` and `data/es.zip` (or pass explicit paths). The provider rotates the samples. This run uses the December 2026 ES contract, not a rolled series. Raw inputs are not redistributed; the handoff records the ZIP fingerprints.

```bash
python replay/desk_replay.py --mode historical --night 2026-12-10 --shares 500 --contracts -1 --output results/historical
```

Both modes write `decisions.csv` and a Markdown handoff. Synthetic quotes are invented to exercise each branch; they are not estimates of actual overnight spreads. Flags are decisions about hypothetical entry snapshots, never executions. There is no quote size, queue model, or exit/round-trip cost model.

## Decision logic

1. A trade bar becomes known at minute end. Use the first common completed minute to anchor the overnight proxy, `SPY₀ × ESₜ / ES₀`. This assumes proportional tracking and does not model the ETF basket, dividends, futures carry, or overnight basis moves.
2. If either mark is more than two minutes old, keep the apparent gap visible for diagnosis but suppress P&L and executable-edge estimates. Historical bars are trade prints only. Even in the synthetic mode, both quote snapshots must be current.
3. Compare **SPY ask vs. the proxy at the ES bid** for a buy, or **SPY bid vs. the proxy at the ES ask** for a sell. Debit an illustrative extra 0.75 bp and require 1 bp residual. The [CME $50 multiplier](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.contractSpecs.html) sizes the one-contract hedge in SPY shares. Thresholds are examples, not fitted strategy parameters.
4. Apply hypothetical post-order caps on SPY shares, ES contracts, and absolute net notional. Every candidate is evaluated against the same starting inventory; the replay does not accumulate theoretical fills.

**What I’d need before trading a real signal:** time-aligned firm quotes and size on both legs, depth and achievable executions, a better fair-value model, and out-of-sample testing across many overnight sessions.

Built with AI assistance using public sample data and synthetic test cases.
