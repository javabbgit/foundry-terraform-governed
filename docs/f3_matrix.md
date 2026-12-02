# F3 check: residency matrix (D6)

Run: 2026-12-02 00:57 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | matrix-chat-none: pass R4, level none, answered by chat-foundry | pass R4 none -> chat-foundry / served chat-foundry |
| PASS | matrix-chat-general: redact R5, level general, answered by chat-foundry | redact R5 general -> chat-foundry / served chat-foundry |
| PASS | matrix-chat-high: reroute R6, level high, answered by chat-default | reroute R6 high -> chat-default / served chat-default |
| PASS | matrix-embed-none: pass R1, level none, answered by embed-foundry-ca | pass R1 none -> embed-foundry-ca / served embed-foundry-ca |
| PASS | matrix-embed-general: pass R2, level general, answered by embed-foundry-ca | pass R2 general -> embed-foundry-ca / served embed-foundry-ca |
| PASS | matrix-embed-high: pass R3, level high, answered by embed-foundry-ca | pass R3 high -> embed-foundry-ca / served embed-foundry-ca |
| PASS | embedding path: audit row level=high and passed to the Regional deployment (D6) |  |

Summary: PASS (PASS 7, FAIL 0, WARN 0)
