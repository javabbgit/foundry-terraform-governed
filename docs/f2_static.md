# F2 check: static (F2 additions)

Run: 2026-11-26 14:51 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | F2 files present (5) |  |
| PASS | sync-foundry-key.sh is executable |  |
| PASS | provider purges account, vault and workspace on destroy |  |
| PASS | Foundry account: AIServices, S0, subdomain, projects on, key auth on | exactly one account |
| PASS | Foundry firewall: default Deny, only var.allowed_ip (D7) |  |
| PASS | Key Vault firewall: default Deny, only var.allowed_ip (D7) |  |
| PASS | Key Vault: RBAC on, purge protection off, 7-day soft delete |  |
| PASS | one role assignment: Key Vault Secrets Officer on the vault, signed-in user | 1 found |
| PASS | no secret / key resource and no output with key material |  |
| PASS | no output carries a resource ID (subscription ID inside) |  |
| PASS | deployments: project, then chat, then embed; no auto-upgrade | 2 deployment(s) |
| PASS | deployment defaults match D2 / F1 measurements |  |
| PASS | allowed_ip is sensitive, has no default, is validated |  |
| PASS | diagnostic logs from account and vault to the one workspace | 2 setting(s) |
| PASS | workspace: PerGB2018, 30 days, daily cap <= 1 GB |  |
| PASS | no http data source, azapi or random provider |  |
| PASS | every taggable resource uses local.tags |  |
| PASS | sync-foundry-key.sh: key only via pipes, no files, no xtrace, F2 scope | clean |
| PASS | README covers F2 setup and keeps the required sections |  |
| PASS | settings.json pre-approves f2check static / selftest by exact rule only | 2 samples |
| PASS | stdin modes and chained commands are not auto-approved | 6 samples |
| PASS | settings.json denies every F2 must-block sample | 23 samples |
| PASS | sandbox hides the 4 credential paths and the home IP / e-mail variables | 4 paths, 6 variables |
| PASS | F2 adds no unsandboxed command | 6 excluded commands |
| PASS | copilot.sh auto-approves no F2 sample | 29 samples |
| PASS | copilot.sh hard-denies the key script by both spellings |  |
| PASS | check scripts (f2check.py included) contain no key-fetch commands | 2 file(s) scanned |

Summary: PASS (PASS 27, FAIL 0, WARN 0)
