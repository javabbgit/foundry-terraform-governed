# F2 check: after destroy (F2)

Run: 2026-11-26 16:47 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | input carries all six lists (an empty answer must not pass by omission) |  |
| PASS | resource group no longer exists | False |
| PASS | no resource carries the project tag | 0 |
| PASS | no soft-deleted Foundry account left | 0 |
| PASS | no soft-deleted Key Vault left | 0 |
| PASS | no soft-deleted workspace left | 0 |
| PASS | subscription budget is still in place |  |

Summary: PASS (PASS 7, FAIL 0, WARN 0)
