# F3 check: gateway container egress (D7)

Run: 2026-11-30 21:55 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | two public-IP services agree on the host's IPv4 | True |
| PASS | host IPv4 is not CGNAT | False |
| PASS | gateway container leaves through the same public IPv4 as the host (D7 allows one IP) | True |

Summary: PASS (PASS 3, FAIL 0, WARN 0)
