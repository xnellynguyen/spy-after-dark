# SPY After Dark: The First Week of 23/5

How active was SPY after U.S. exchanges added overnight trading, and how much P&L movement remained after a simple futures hedge?

[Executed notebook and charts](analysis.ipynb) · [Downloadable findings page](findings.html)

## What the sample shows

| Measure | Result |
| --- | --- |
| Minutes with a recorded SPY trade, Dec 7–11, 2026 | 64.2% overnight vs. 100% during regular hours |
| Overnight minutes with a recorded trade by hour | 88% at 9–10 p.m. ET vs. 48% at 2–3 a.m. ET |
| Five-night P&L RMS, SPY only vs. short one ES contract | $899 vs. $64 at baseline marks; $487 vs. $51 using 10 p.m.–3 a.m. ET |
| Median absolute prior close-to-open gap, four matched weekdays | 52 bp before launch vs. 26 bp after, descriptive only |

The analysis pairs SPY and a single December E-mini contract at common completed one-minute bars. Hedge size is set using entry marks only. The largest residual illustrates why a trade print is not the same as a live, executable quote. FirstRate expanded overnight coverage at the launch; the data do not identify the causal impact of the rollout, and the simulation excludes execution costs.

## Reproduce

1. Install dependencies: `python -m pip install -r requirements.txt`.
2. Open `analysis.ipynb` with JupyterLab or VS Code and run it from the repository root.
3. The notebook downloads the sponsor NAV history and the public vendor samples to `data/` if needed. The vendor rotates its starter samples; an exact rerun after rotation requires the original Dec 2026 sample ZIPs, kept privately as `data/spy.zip` and `data/es.zip`. Executed charts and results remain viewable in the committed notebook.

Sources: [FirstRate SPY](https://firstratedata.com/i/etf/SPY), [FirstRate ES](https://firstratedata.com/i/futures/ES), [State Street SPY NAV](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy), [CME E-mini specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.html), and the [Nasdaq launch announcement](https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2026-76). Raw vendor data are not redistributed. Analysis developed with AI assistance.
