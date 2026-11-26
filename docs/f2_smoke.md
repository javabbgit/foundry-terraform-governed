# F2 check: key sync and smoke test

Run: 2026-11-26 15:20 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | key read from the account |  |
| PASS | key written to Key Vault and read back equal |  |
| PASS | chat deployment answers (200, gpt-5-mini) | chat http=200 model=gpt-5-mini-2025-08-07 total_tokens=23 |
| PASS | embedding deployment answers (200, 1536 dims) | embed http=200 model=text-embedding-3-small dims=1536 |
| PASS | script finished |  |
| PASS | output carries no key-like string |  |

Summary: PASS (PASS 6, FAIL 0, WARN 0)
