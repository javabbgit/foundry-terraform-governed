# F2 check: plan (F2)

Run: 2026-12-09 20:53 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | plan creates exactly 11 resources | create=11 |
| PASS | resource types and counts as expected |  |
| PASS | account: name pattern, AIServices S0, subdomain = name, projects on | ais-ftg-1980bd |
| PASS | account firewall: Deny + 1 IP rule | 1 IP rule(s) |
| PASS | account IP rule is marked sensitive in the plan |  |
| PASS | project name | proj-ftg |
| PASS | deployment chat: gpt-oss-120b 4, GlobalStandard x 50, no auto-upgrade | gpt-oss-120b / 4 / GlobalStandard / 50 |
| PASS | deployment embed: text-embedding-3-small 1, Standard x 20, no auto-upgrade | text-embedding-3-small / 1 / Standard / 20 |
| PASS | vault: name pattern, RBAC, no purge protection, 7 days | kv-ftg-1980bd |
| PASS | vault firewall: Deny + 1 IP rule | 1 IP rule(s) |
| PASS | vault IP rule is marked sensitive in the plan |  |
| PASS | role assignment is Key Vault Secrets Officer | Key Vault Secrets Officer |
| PASS | workspace name, PerGB2018, 30 days | log-foundry-terraform-governed |
| PASS | every taggable resource carries the 4 project tags |  |
| PASS | nothing outside the project resource group | 11 resource(s) |

Summary: PASS (PASS 15, FAIL 0, WARN 0)
Saved plan SHA-256: f7267a2c387b8306c915840cddd1ab6ab55c168bed550f255cc31bc9e766886e
Verified ARM context SHA-256: 05ab1df1db6ca3a7621cf6b5cdee178a68e50be32ff0e211db1ceff2bf629fab
