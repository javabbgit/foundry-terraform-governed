# F3 check: static (F3 additions, this repository)

Run: 2026-11-30 21:53 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | F3 files present (3) |  |
| PASS | sync-foundry-key.sh and f3probe.py are executable |  |
| PASS | sync-foundry-key.sh passes the key lint (f2check.lint_sync, F3 forms) | clean |
| PASS | key script: gateway pre-check, key read, vault, Bearer check, in-place write, restart, health, in that order | 15 31 46 74 78 79 80 86 97 |
| PASS | key script: the gateway file is checked as regular, mode 600, owned, git-ignored before the key is read |  |
| PASS | key script: the gateway config must name the F2 account before anything is written |  |
| PASS | key script: restarts exactly llm-gateway-governance-litellm-1 and nothing else |  |
| PASS | f3probe.py: stdlib HTTP only, writes no file, prints no content or key |  |
| PASS | README covers F3 and keeps the required sections |  |
| PASS | settings.json pre-approves f3check static / selftest by exact rule only | 2 samples |
| PASS | other f3check modes, gateway commands and chained commands are not auto-approved | 7 samples |
| PASS | settings.json denies every F3 must-block sample | 11 samples |
| PASS | F3 adds no unsandboxed command | 6 excluded commands |
| PASS | copilot.sh auto-approves no F3 sample | 18 samples |
| PASS | copilot.sh hard-denies f3probe.py (both spellings) and the key script |  |
| PASS | check scripts (f3check.py included) contain no key-fetch commands | 3 file(s) scanned |

Summary: PASS (PASS 16, FAIL 0, WARN 0)
