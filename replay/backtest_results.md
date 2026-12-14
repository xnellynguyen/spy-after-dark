# Historical bar backtest: does the SPY–ES gap survive costs?

Five launch-week nights. **Trade-bar marks, not executable fills.**

| Evening (ET) | Common minutes | Signals | Expired entries | Closed round trips | Unclosed positions | Gross P&L | Net at 1 bp |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-06 | 257 | 0 | 0 | 0 | 0 | $0.00 | $0.00 |
| 2026-12-07 | 251 | 0 | 0 | 0 | 0 | $0.00 | $0.00 |
| 2026-12-08 | 250 | 0 | 0 | 0 | 0 | $0.00 | $0.00 |
| 2026-12-09 | 282 | 2 | 0 | 2 | 0 | $20.34 | -$267.69 |
| 2026-12-10 | 309 | 6 | 0 | 6 | 0 | -$13.78 | -$856.04 |

Base run: **8 completed trades**, **$6.56 gross P&L**. Modeled turnover across both legs, entry and exit: $11,302,904.90.
Average gross per trade: $0.82. Mean time from signal to entry: 1.00 min.
Break-even modeled friction: **0.006 bp** per dollar traded.

## Cost and delay sensitivity

Cost = basis points per dollar of absolute notional traded, on each leg and on entry and exit. These are scenarios, not measured costs.

| Entry delay | Completed | Unclosed | 0 bp | 0.5 bp | 1 bp | 2 bp |
|---|---:|---:|---:|---:|---:|---:|
| At least 1 min | 8 | 0 | $6.56 | -$558.59 | -$1,123.73 | -$2,254.02 |
| At least 2 min | 8 | 0 | $134.74 | -$430.46 | -$995.67 | -$2,126.08 |

Unclosed positions are excluded from P&L and disclosed above; an unclosed trade makes that run's closed-trade P&L incomplete.

## Run and interpret

```bash
python replay/bar_backtest.py --spy-zip data/spy.zip --es-zip data/es.zip
python -m unittest discover -s replay -v
```

1. Reset at each 9 p.m.–4 a.m. ET session. Anchor the fair-value proxy at the first common completed bar; update it by the ES return since that anchor.
2. At a later common completion, fade a gap of at least 5 bp with one opposing ES contract and round SPY shares to the same entry notional.
3. Enter at the first common bar close at least one minute after the signal (two in sensitivity), expiring the idea after three minutes. Positions do not overlap. Close at the first common bar completion at least five minutes after entry. Do not manufacture a close if that bar is missing.
4. Mark both legs and subtract modeled friction from total traded notional.

No order book, prevailing spread, sizing depth, legging risk, borrow, or actual commission data. Separate closing prints in one minute are not guaranteed simultaneous or fillable. The threshold and hold are illustrative; this is a five-night feasibility check, not independent validation, and is not the quote-based replay. No raw vendor data are redistributed.

Source ZIP fingerprints (SHA-256; originals required after sample rotation):
- SPY: `1d0b42fe63961e9320b9ea5daf7bd0cc9e253573e38d07e8886f23d5c3f0c2da`
- ES: `316bce66ee37c1acce40bf3f74b3f15447eed943e47ba293c5e113dd7577eec9`
