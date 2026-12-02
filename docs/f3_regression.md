# F1 check: static (repository)

Run: 2026-11-30 21:53 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | required files present (17) |  |
| PASS | CLAUDE.md is exactly '@AGENTS.md' |  |
| PASS | AGENTS.md states the hard rules | 9 phrases |
| PASS | .gitignore has required patterns | 12 patterns |
| PASS | secret-bearing sample paths are ignored | 11 paths |
| PASS | sandbox placeholder dotfiles are ignored | 11 paths |
| PASS | files that must be committed are not ignored | 5 paths |
| PASS | no state, plan, tfvars, .env or .secrets tracked | 45 tracked files checked |
| PASS | env.example carries names only | 3 names |
| PASS | README has Limitations and Provenance & originality |  |
| PASS | settings.json denies every must-block sample | 85 samples |
| PASS | settings.json pre-approves the safe set and no deny swallows it | 23 samples |
| PASS | abbreviated / combined git options are denied or prompt, never auto-approved | 8 samples |
| PASS | no broad allow for git add / git commit |  |
| PASS | settings.json denies Read and Edit on secret paths | 7 globs x 2 |
| PASS | settings.json denies editing the permission files | **/.claude/**, scripts/copilot.sh |
| PASS | bypass-permissions mode is disabled |  |
| PASS | auto mode is disabled |  |
| PASS | sandbox enabled, required, prompts, no unsandboxed retry |  |
| PASS | sandbox pre-allows no network domain |  |
| PASS | unsandboxed commands are exact allow rules, no interpreter or shell | 6 commands |
| PASS | sandbox hides credential files and environment variables | 4 paths, 6 variables |
| PASS | copilot.sh hard-denies the core set | 16 samples |
| PASS | copilot.sh auto-approves no must-block sample | 93 samples |
| WARN | Copilot only prompts (cannot deny) for 60 must-block samples | terraform -chdir=infra apply; terraform -chdir=infra apply -help; terraform -chdir=infra destroy; terraform -chdir=infra test; terraform -chdir=infra refresh; terraform -chdir=infra import a b ... |
| PASS | copilot.sh pre-approves no ambiguous command |  |
| PASS | copilot.sh pre-approves nothing that settings.json does not | 1 rules |
| PASS | copilot.sh denies read and write on secret paths | 7 globs x 2 |
| PASS | copilot.sh denies writing the permission files | **/.claude/**, scripts/copilot.sh |
| PASS | copilot.sh refuses rule-bypass and rule-adding flags | 5 flags |
| PASS | copilot.sh disables the built-in GitHub MCP server |  |
| PASS | sync-foundry-key.sh is denied in both permission files |  |
| PASS | check scripts (f1check.py included) contain no key-fetch commands | 3 file(s) scanned |
| PASS | azurerm pinned to one 5.x minor | ~> 5.15.0 |
| PASS | provider registers no resource providers automatically |  |
| PASS | lock file pins azurerm inside the constraint | locked 5.15.0 |
| PASS | lock file carries hashes for several platforms | 15 hashes |
| PASS | state stays local (no remote backend) | backends: none (default local) |
| PASS | no subscription or tenant ID written in Terraform code |  |
| PASS | Terraform code never touches dzusgroup |  |

Summary: PASS (PASS 39, FAIL 0, WARN 1)
# F2 check: static (F2 additions)

Run: 2026-11-30 21:53 UTC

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
| PASS | check scripts (f2check.py included) contain no key-fetch commands | 3 file(s) scanned |

Summary: PASS (PASS 27, FAIL 0, WARN 0)
# F2 check: selftest (reverse tests)

Run: 2026-11-30 21:53 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | scanner finds nothing in f2check.py itself |  |
| PASS | repository Terraform passes every HCL assertion |  |
| PASS | HCL reverse test: Foundry default Allow -> FAIL |  |
| PASS | HCL reverse test: Foundry open IP rule -> FAIL |  |
| PASS | HCL reverse test: vault default Allow -> FAIL |  |
| PASS | HCL reverse test: purge protection on -> FAIL |  |
| PASS | HCL reverse test: planted azurerm_key_vault_secret -> FAIL |  |
| PASS | HCL reverse test: embed not serialised -> FAIL |  |
| PASS | HCL reverse test: output with a resource ID -> FAIL |  |
| PASS | HCL reverse test: account purge switched off -> FAIL |  |
| PASS | key script passes its lint |  |
| PASS | key script reverse test: echo of the key -> flagged |  |
| PASS | key script reverse test: key on a command line -> flagged |  |
| PASS | key script reverse test: write to a file -> flagged |  |
| PASS | key script reverse test: xtrace -> flagged |  |
| PASS | key script reverse test: gateway file replaced by install -> flagged |  |
| PASS | key script reverse test: redirect to a double-quoted path -> flagged |  |
| PASS | key script reverse test: redirect to a single-quoted path -> flagged |  |
| PASS | key script reverse test: key fetched straight into a file -> flagged |  |
| PASS | key script reverse test: curl -o -> flagged |  |
| PASS | key script reverse test: cp from stdin -> flagged |  |
| PASS | key script reverse test: declare -p -> flagged |  |
| PASS | exact allow 'python3 scripts/f2check.py static' does not cover a chained command |  |
| PASS | removing 'az * backup*' lets 'az keyvault secret backup --vault-name v -n s -f out.bin' through (reverse test) |  |
| PASS | schema reverse test: missing fields and resources -> FAIL |  |
| PASS | plan checks pass on a synthetic good plan |  |
| PASS | plan reverse test: embedding on GlobalStandard -> FAIL |  |
| PASS | plan reverse test: vault IP rule not sensitive -> FAIL |  |
| PASS | account checks pass on a synthetic account |  |
| PASS | account reverse test: ContentLogging=false -> FAIL |  |
| PASS | rbac checks pass on the expected set |  |
| PASS | rbac reverse test: extra Contributor on the group -> FAIL |  |
| PASS | network reverse test: Cloud Shell gets 401 (firewall open) -> FAIL |  |
| PASS | smoke checks pass on a good transcript |  |
| PASS | smoke reverse test: a key-like string in the output -> FAIL |  |
| PASS | gone reverse test: soft-deleted vault left -> FAIL |  |
| PASS | gone reverse test: a list missing from the input -> FAIL |  |
| PASS | cost reverse test: 1.50 CAD -> FAIL |  |

Summary: PASS (PASS 38, FAIL 0, WARN 0)
