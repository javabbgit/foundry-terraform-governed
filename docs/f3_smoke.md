# F3 check: key sync, smoke test and gateway restart

Run: 2026-12-02 00:54 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | key read from the account |  |
| PASS | key written to Key Vault and read back equal |  |
| PASS | chat deployment answers (200, gpt-5-mini) | chat http=200 model=gpt-5-mini-2025-08-07 total_tokens=23 |
| PASS | embedding deployment answers (200, 1536 dims) | embed http=200 model=text-embedding-3-small dims=1536 |
| PASS | script finished |  |
| PASS | output carries no key-like string |  |
| PASS | gateway file and config pre-checks passed |  |
| PASS | the v1 surface accepts the key as a Bearer token (the way LiteLLM sends it) |  |
| PASS | key written to the gateway secret in place (same inode, mode 600) and read back equal |  |
| PASS | gateway container restarted and healthy |  |

Summary: PASS (PASS 10, FAIL 0, WARN 0)
