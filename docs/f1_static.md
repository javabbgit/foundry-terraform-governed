# F1 check: static (repository)

Run: 2026-11-25 22:50 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | required files present (17) |  |
| PASS | CLAUDE.md is exactly '@AGENTS.md' |  |
| PASS | AGENTS.md states the hard rules | 9 phrases |
| PASS | .gitignore has required patterns | 12 patterns |
| PASS | secret-bearing sample paths are ignored | 11 paths |
| PASS | sandbox placeholder dotfiles are ignored | 11 paths |
| PASS | files that must be committed are not ignored | 5 paths |
| PASS | no state, plan, tfvars, .env or .secrets tracked | 0 tracked files checked |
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
| PASS | sandbox hides credential files and environment variables | 4 paths, 5 variables |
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
| PASS | check scripts (f1check.py included) contain no key-fetch commands | 1 file(s) scanned |
| PASS | azurerm pinned to one 5.x minor | ~> 5.15.0 |
| PASS | provider registers no resource providers automatically |  |
| PASS | lock file pins azurerm inside the constraint | locked 5.15.0 |
| PASS | lock file carries hashes for several platforms | 15 hashes |
| PASS | state stays local (no remote backend) | backends: none (default local) |
| PASS | no subscription or tenant ID written in Terraform code |  |
| PASS | Terraform code never touches dzusgroup |  |

Summary: PASS (PASS 39, FAIL 0, WARN 1)

Reverse test: a planted key-fetch command in scripts/f9check.py made the static check FAIL (exit 1); file removed.
