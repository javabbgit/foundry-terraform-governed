# F1 check: plan

Run: 2026-11-25 15:23 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | plan has exactly 2 resources to create | create=2 |
| PASS | resource group name | rg-foundry-terraform-governed |
| PASS | resource group location | canadaeast |
| PASS | resource group tags | 4 tags |
| PASS | budget name | budget-rg-foundry-terraform-governed |
| PASS | budget amount | 20 |
| PASS | budget time grain | Monthly |
| PASS | budget starts on the 1st | 2026-11-01 |
| PASS | budget has 3 notifications | 3 |
| PASS | no resource outside the project resource group |  |

Summary: PASS (PASS 10, FAIL 0, WARN 0)

Second plan after apply: no changes (terraform plan -detailed-exitcode returned 0).
