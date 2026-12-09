# F4 check: request guard through the running gateway (GHSA-mr5r-2ffj-28wp)

Run: 2026-12-09 19:58 UTC

| Result | Case | Expected | HTTP | request_guard in body |
|---|---|---|---|---|
| PASS | agents-create | 403, refused by request_guard | 403 | yes |
| PASS | agents-list | 403, refused by request_guard | 403 | yes |
| PASS | agents-versions | 403, refused by request_guard | 403 | yes |
| PASS | chat-template | 403, refused by request_guard | 403 | yes |
| PASS | chat-api-base | refused (not 200) | 401 | no |
| PASS | chat-control | 200 | 200 | no |

Summary: PASS (PASS 6, FAIL 0, WARN 0)
