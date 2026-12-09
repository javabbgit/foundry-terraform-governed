# F2 check: network rules (D7)

Run: 2026-12-09 21:14 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | HP without key reaches Foundry and is refused by auth (401) | 401 |
| PASS | HP lists vault secret names (az exit code 0) | 0 |
| PASS | second egress (Cloud Shell) is stopped by the Foundry firewall (403) | 403 |
| PASS | second egress is stopped by the vault firewall (ForbiddenByFirewall) | ForbiddenByFirewall |

Summary: PASS (PASS 4, FAIL 0, WARN 0)
