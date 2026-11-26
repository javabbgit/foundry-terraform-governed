# F2 check: plan (F2)

Run: 2026-11-26 14:57 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | plan creates exactly 11 resources | create=11 |
| PASS | resource types and counts as expected |  |
| PASS | account: name pattern, AIServices S0, subdomain = name, projects on | ais-ftg-1980bd |
| PASS | account firewall: Deny + 1 IP rule | 1 IP rule(s) |
| PASS | account IP rule is marked sensitive in the plan |  |
| PASS | project name | proj-ftg |
| PASS | deployment chat: gpt-5-mini 2025-08-07, GlobalStandard x 50, no auto-upgrade | gpt-5-mini / 2025-08-07 / GlobalStandard / 50 |
| PASS | deployment embed: text-embedding-3-small 1, Standard x 20, no auto-upgrade | text-embedding-3-small / 1 / Standard / 20 |
| PASS | vault: name pattern, RBAC, no purge protection, 7 days | kv-ftg-1980bd |
| PASS | vault firewall: Deny + 1 IP rule | 1 IP rule(s) |
| PASS | vault IP rule is marked sensitive in the plan |  |
| PASS | role assignment is Key Vault Secrets Officer | Key Vault Secrets Officer |
| PASS | workspace name, PerGB2018, 30 days | log-foundry-terraform-governed |
| PASS | every taggable resource carries the 4 project tags |  |
| PASS | nothing outside the project resource group | 11 resource(s) |

Summary: PASS (PASS 15, FAIL 0, WARN 0)
