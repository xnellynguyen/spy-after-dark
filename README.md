# SPY After Dark

**Does an apparent overnight SPY–E-mini (ES) price gap survive a freshness check and trading costs?** This study looks at the first five nights of U.S. exchange overnight trading in December 2026. It separates real trade prints, synthetic quote scenarios, and modeled fills.

| Start here | What it shows |
| --- | --- |
| [Trade-or-pass replay](replay/) | Reject stale marks, compare both sides of a hypothetical SPY/ES trade, and check inventory limits. |
| [Historical backtest](replay/backtest_results.md) | Fade a fixed pricing gap, enter on a later bar, and stress-test entry delay and trading costs. |
| [Executed research notebook](analysis.ipynb) | Measure SPY trading activity by hour and compare unhedged with hedged P&L. |

## What happened

- **Market activity:** SPY recorded a trade in **64.2% of overnight minutes**, versus **100% during regular hours** in the sample. Overnight coverage fell from 88% in the first hour to 48% at 2–3 a.m. ET.
- **Trade decision:** The one-night historical replay identified **15 of 420 minutes** with stale SPY marks. Historical trade prints did not establish executable quotes. In the separate synthetic demo, an apparent 20 bp gap is rejected when SPY is six minutes stale.
- **Backtest:** The fixed rule generated **eight round trips across two of five nights**. At trade-bar marks it made **$6.56 gross**, then lost **$558.59** under a modeled 0.5 bp cost per dollar traded across both legs, entry and exit. That does not support a tradable edge.

## Run it

From the repo root with Python 3.10+ (on Windows, install `tzdata` if needed):

```bash
python replay/desk_replay.py --output results/synthetic
python -m unittest discover -s replay -v
```

The synthetic replay and tests need no market data. To rerun the historical analysis, use the matching December 2026 sample archives as `data/spy.zip` and `data/es.zip`; see the [replay instructions](replay/) and [backtest fingerprints](replay/backtest_results.md). For the notebook, install `requirements.txt` and open `analysis.ipynb` from the repo root. The vendor rotates its sample files; the committed notebook and report retain the executed results.

## What this does not show

An ES-anchored price is a proxy, not a valuation of the SPY basket. A common one-minute bar is not an executable spread. Five launch-week nights cannot establish causality or validate a strategy. Time-aligned firm quotes and size, a better fair-value model, and more out-of-sample nights would be needed to test this idea further.

Sources: [FirstRate SPY](https://firstratedata.com/i/etf/SPY), [FirstRate ES](https://firstratedata.com/i/futures/ES), [State Street SPY NAV](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy), [CME E-mini specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.html), and the [Nasdaq launch announcement](https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2026-76). No raw vendor data redistributed. Built with AI assistance.
