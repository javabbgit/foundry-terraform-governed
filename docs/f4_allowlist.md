# F3 check: team allow-lists

Run: 2026-12-09 21:20 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | allow-marketing-chat-foundry rejected (401 / 403) | 403 |
| PASS | allow-underwriting-embed-foundry rejected (401 / 403) | 403 |
| PASS | allow-ftg-chat-cloud rejected (401 / 403) | 403 |
| PASS | allow-ftg-chat-deepseek rejected (401 / 403) | 403 |
| PASS | known, by design: allow-ftg-chat-default-direct answered 200 by the local model (chat-default is on the list only as the reroute target; direct calls pass too, no residency risk) | 200 chat-default |
| PASS | probe found a virtual key for every team |  |

Summary: PASS (PASS 6, FAIL 0, WARN 0)
# F4 check: positive controls for team isolation

Run: 2026-12-09 21:20 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | mkt-copywriter answers 200 on chat-cloud (the key is valid, so its refusals mean isolation) | status 200 |
| PASS | uw-loan-assistant answers 200 on chat-default (the key is valid, so its refusals mean isolation) | status 200 |

Summary: PASS (PASS 2, FAIL 0, WARN 0)
