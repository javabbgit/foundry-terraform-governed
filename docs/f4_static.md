# F4 check: static (F4 repository)

Run: 2026-12-10 00:52 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | README has the F4 sections |  |
| PASS | README Results block equals the one built from docs/ | 14 rows |
| PASS | every Results row is PASS |  |
| PASS | README links to repository files resolve | 27 links |
| PASS | ADR-001 to 006 present | missing:  |
| PASS | ADR index links to all six | 6 links |
| PASS | every ADR has Status, Context, Decision, Options rejected, Consequences, Evidence |  |
| PASS | every ADR has at least one evidence link and every evidence link resolves |  |
| PASS | every tracked file could be read | 103 files |
| PASS | former employer's name appears in no tracked file or file name | 103 files |
| PASS | no non-reserved IPv4 address in tracked files or their names (samples: RFC 5737 / RFC 1918) |  |
| PASS | onboarding specs pass onboard.validate | 1 spec(s) |
| PASS | onboard.py uses the standard library only |  |
| PASS | onboard.py refuses to run inside a recording (exercised, before any key is read) | exit 2 |
| PASS | onboard.py refuses to run without an interactive terminal (exercised, before any key is read) | exit 2 |
| PASS | onboard.py prints no credential in the synthetic gateway exercise | default, keep, offboard and failed probe; stdout and stderr checked |
| PASS | settings.json pre-approves f4check static / selftest by exact rule only |  |
| PASS | other f4check modes and chained commands are not auto-approved |  |
| PASS | settings.json denies every way of running onboard.py |  |
| PASS | copilot.sh hard-denies onboard.py (both spellings) |  |
| PASS | AGENTS.md hard rules forbid running onboard.py | 11 hard rules |
| PASS | check scripts (f4check.py included) contain no key-fetch commands | 4 file(s) scanned |

Summary: PASS (PASS 22, FAIL 0, WARN 0)
