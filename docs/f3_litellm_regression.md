# F3 check: chat-cloud redaction, plain and streamed, on LiteLLM 1.106.12

Run: 2026-12-02 03:34 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | cloud-redact-plain: 200, redact R5 on chat-cloud | 200 redact R5 chat-cloud |
| PASS | cloud-redact-plain: answer has the name restored and no placeholder left | restored True, placeholder False, chunks None |
| PASS | cloud-redact-plain: audit row redact R5, redacted > 0, served by chat-cloud, F3 policy | redact R5 redacted=1 served=chat-cloud stream=False |
| PASS | cloud-redact-stream: 200, redact R5 on chat-cloud | 200 redact R5 chat-cloud |
| PASS | cloud-redact-stream: answer has the name restored and no placeholder left | restored True, placeholder False, chunks 43 |
| PASS | cloud-redact-stream: audit row redact R5, redacted > 0, served by chat-cloud, F3 policy, stream = true | redact R5 redacted=1 served=chat-cloud stream=True |

Summary: PASS (PASS 6, FAIL 0, WARN 0)

Online demo (scripts/demo.sh), 2026-12-02 UTC, gateway on foundry-integration, LiteLLM v1.106.12: 9 scenes, PASS 9, FAIL 0, SKIP 0; audit trail PASS (17/17). Scene 8: chat-cloud redaction R5, the app received the restored name.
rag-agent-governed smoke, 2026-12-02 UTC, gateway mode through the same gateway: make smoke pass=7 fail=0 (chat-cloud, rag-embed, PII probe blocked); make ask answered with 3 citations through chat-cloud after the local reranker had finished loading (the first ask, sent right after the reranker container started, returned degraded / reranker_unavailable).
