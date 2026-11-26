# F2 check: role assignments (after apply)

Run: 2026-11-26 15:23 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | no role assignment directly on the project resource group | 0 |
| PASS | inside the group: exactly one, Key Vault Secrets Officer on the vault | Key Vault Secrets Officer@vault |
| PASS | the vault role is held by a user, not a service principal |  |
| PASS | information: subscription-level roles (not managed here) | Foundry User x1, Owner x1 |

Summary: PASS (PASS 4, FAIL 0, WARN 0)
