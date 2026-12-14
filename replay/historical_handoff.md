# Overnight desk replay (historical)

- Evaluated 420 minutes, 2026-12-10T21:01-05:00 to 2026-12-11T04:00-05:00.
- No orders or fills; inventory is fixed throughout.
- Carried inventory: +500 SPY shares, -1 ES.
- Final held marks: net notional proxy USD -687.50; mark-to-mark P&L USD +65.00.
- Final decision: PASS (TRADE_PRINTS_ONLY).
- Review next: verify both live quotes and reconcile any carried inventory before acting; investigate stale marks if present.

## Decision counts

- `STALE_SPY`: 15
- `TRADE_PRINTS_ONLY`: 405

Largest apparent stale-mark gap: +3.96 bp at 2026-12-10T22:15-05:00. SPY age 5 min, ES age 0 min. No executable edge estimated.

Source ZIP SHA-256 (vendor files not redistributed):
- SPY: `1d0b42fe63961e9320b9ea5daf7bd0cc9e253573e38d07e8886f23d5c3f0c2da`
- ES: `316bce66ee37c1acce40bf3f74b3f15447eed943e47ba293c5e113dd7577eec9`
