# F1 check: resource group (after apply)

Run: 2026-11-25 15:28 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | name | rg-foundry-terraform-governed |
| PASS | location | canadaeast |
| PASS | provisioning state |  |
| PASS | tags match | 4 tags |

Summary: PASS (PASS 4, FAIL 0, WARN 0)
# F1 check: resource-group budget (after apply)

Run: 2026-11-25 15:28 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | exactly one project budget on the resource group | 1 budget(s) total |
| PASS | RG budget amount | 20.0 |
| PASS | RG budget time grain Monthly | Monthly |
| PASS | RG budget starts on the 1st |  |
| PASS | RG budget thresholds | 80.0% Actual, 100.0% Actual, 100.0% Forecasted |
| PASS | RG budget notifications enabled |  |
| PASS | RG budget every notification has an e-mail recipient | 1 recipient address(es) per notification |
| PASS | RG budget also notifies the Owner role |  |

Summary: PASS (PASS 8, FAIL 0, WARN 0)
# F1 check: subscription budget (portal, manual)

Run: 2026-11-25 15:28 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | subscription budget 'budget-sub-vs-enterprise' exists | 2 budget(s) total |
| PASS | subscription budget amount | 210.0 |
| PASS | subscription budget time grain Monthly | Monthly |
| PASS | subscription budget starts on the 1st |  |
| PASS | subscription budget thresholds | 50.0% Actual, 80.0% Actual, 100.0% Actual |
| PASS | subscription budget notifications enabled |  |
| PASS | subscription budget every notification has an e-mail recipient | 1 recipient address(es) per notification |

Summary: PASS (PASS 7, FAIL 0, WARN 0)
