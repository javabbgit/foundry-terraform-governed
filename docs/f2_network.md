# F2 check: network rules (D7)

Run: 2026-11-26 15:51 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | HP without key reaches Foundry and is refused by auth (401) | 401 |
| PASS | HP lists vault secret names (az exit code 0) | 0 |
| PASS | second egress (Cloud Shell) is stopped by the Foundry firewall (403) | 403 |
| PASS | second egress is stopped by the vault firewall (ForbiddenByFirewall) | ForbiddenByFirewall |

Summary: PASS (PASS 4, FAIL 0, WARN 0)
Note: remote_foundry was measured with an Entra token. Foundry checks the key before the firewall, so a request without a key gets 401 from any network; hp_foundry=401 only shows the endpoint is reachable, and the 7.3 smoke test (two HTTP 200) shows HP passes the firewall.
Note: during the 2026-11-26 run the remote 403 response body was checked by hand and contained "Virtual Network/Firewall rules"; a 403 alone does not prove a firewall block, because an authorization failure can also return 403.
