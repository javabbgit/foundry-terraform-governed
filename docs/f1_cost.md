# F2 check: cost (Cost Management, resource group)

Run: 2026-11-30 00:31 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | cost column present | Cost, Currency; 0 row(s) |
| PASS | cost below 1.00 per run | 0.00  |
| WARN | no cost rows: either the cost is 0 or the data is not available yet | treat as 0 only when the window ended more than 72 hours ago |

Summary: PASS (PASS 2, FAIL 0, WARN 1)
