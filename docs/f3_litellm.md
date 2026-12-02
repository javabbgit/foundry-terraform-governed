# F3 check: LiteLLM 1.106.12 against published advisories

Run: 2026-11-30 21:53 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | advisory list read (51 package entries) |  |
| PASS | no applicable published advisory covers litellm 1.106.12 (same-line patches count as fixed) |  |
| PASS | known, not applicable to this gateway: 5 advisory(ies) still list 1.106.12 | GHSA-2364-6whj-g7vx (needs an internal_user account; the gateway has a proxy admin and team virtual keys only); GHSA-fjxr-j47c-4x2x (needs an internal_user or internal_user_viewer account; proxy admin and team keys only); GHSA-wpm4-hgr2-xjwr (needs team or key router_settings fallbacks saved by a team admin; none exist); GHSA-w5h5-479w-p5hx (JWT / SSO email fallback; the gateway has no JWT or SSO sign-in); GHSA-mpqq-3cc5-fgh2 (range data '>= 1.86.0' is open-ended but patches are 1.84.4 / 1.85.3 / 1.86.3; 1.106.x strips 'Bearer ' before hashing logged keys (checked in source)) |

Summary: PASS (PASS 3, FAIL 0, WARN 0)
# F3 check: advisory preconditions held in the LiteLLM database (counts only)

Run: 2026-12-02 03:31 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | database query returned all counts |  |
| PASS | no internal_user / internal_user_viewer accounts in the user table (GHSA-2364, GHSA-fjxr) | proxy_admin=2 |
| PASS | no SSO-linked users (GHSA-w5h5) | 0 |
| PASS | no saved router_settings on teams or keys (GHSA-wpm4) | teams 0, keys 0 |
| PASS | no fallbacks in team or key metadata (GHSA-wpm4) | teams 0, keys 0 |

Summary: PASS (PASS 5, FAIL 0, WARN 0)
