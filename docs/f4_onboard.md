# F4 check: one-command onboarding

Run: 2026-12-09 21:25 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | spec is valid |  |
| PASS | onboard.py reported success: its own checks passed and the gateway holds the requested team settings | checks_passed True, config_matches True |
| PASS | team and key created through the admin API |  |
| PASS | new key written to the gateway secrets for the scan |  |
| PASS | every answered call has its own non-empty call ID | 2 IDs |
| PASS | chat-foundry answers the new key at once (200, R4, audit row) | status 200, rule R4, served chat-foundry |
| PASS | embed-foundry-ca answers the new key at once (200, R1, audit row) | status 200, rule R1, served embed-foundry-ca |
| PASS | a model outside the spec is refused (chat-cloud) | status 403 |
| PASS | offboarded: team gone and the old key gets 401 (a kept team is not release evidence) | after-offboard status 401, retried a reached model: True |
| PASS | seconds from team creation to the first 200 (finite, 0 to 300) | 0.4 |

Summary: PASS (PASS 10, FAIL 0, WARN 0)
