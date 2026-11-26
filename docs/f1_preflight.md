# F1 check: models (Canada East lifecycle)

Run: 2026-11-25 15:16 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | gpt-5-mini: 2 version(s) listed |  |
| PASS | gpt-5-mini: GlobalStandard version usable past 2027-03-01 | version 2025-08-07, GenerallyAvailable, deprecation 2027-07-13 |
| PASS | text-embedding-3-small: 2 version(s) listed |  |
| PASS | text-embedding-3-small: Standard version usable past 2027-03-01 | version 1, GenerallyAvailable, deprecation 2028-02-09 |

Summary: PASS (PASS 4, FAIL 0, WARN 0)
# F1 check: subscription budget (portal, manual)

Run: 2026-11-25 15:16 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | subscription budget 'budget-sub-vs-enterprise' exists | 1 budget(s) total |
| PASS | subscription budget amount | 210.0 |
| PASS | subscription budget time grain Monthly | Monthly |
| PASS | subscription budget starts on the 1st |  |
| PASS | subscription budget thresholds | 50.0% Actual, 80.0% Actual, 100.0% Actual |
| PASS | subscription budget notifications enabled |  |
| PASS | subscription budget every notification has an e-mail recipient | 1 recipient address(es) per notification |

Summary: PASS (PASS 7, FAIL 0, WARN 0)
