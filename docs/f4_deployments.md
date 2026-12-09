# F2 check: deployments (after apply)

Run: 2026-12-09 21:04 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | exactly 2 deployments | 2 |
| PASS | chat: model gpt-oss-120b 4 | gpt-oss-120b 4 |
| PASS | chat: SKU GlobalStandard, capacity 50 (residency claim rests on this) | GlobalStandard x 50 |
| PASS | chat: provisioned, no auto-upgrade | Succeeded / NoAutoUpgrade |
| PASS | embed: model text-embedding-3-small 1 | text-embedding-3-small 1 |
| PASS | embed: SKU Standard, capacity 20 (residency claim rests on this) | Standard x 20 |
| PASS | embed: provisioned, no auto-upgrade | Succeeded / NoAutoUpgrade |

Summary: PASS (PASS 7, FAIL 0, WARN 0)
