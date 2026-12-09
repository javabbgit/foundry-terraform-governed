# F3 check: LiteLLM 1.106.12 against published advisories

Run: 2026-12-09 20:01 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | advisory list read (54 package entries) |  |
| PASS | no applicable published advisory covers litellm 1.106.12 (same-line patches count as fixed) |  |
| PASS | known, not applicable to this gateway: 5 advisory(ies) still list 1.106.12 | GHSA-2364-6whj-g7vx (needs an internal_user account; the gateway has a proxy admin and team virtual keys only); GHSA-fjxr-j47c-4x2x (needs an internal_user or internal_user_viewer account; proxy admin and team keys only); GHSA-wpm4-hgr2-xjwr (needs team or key router_settings fallbacks saved by a team admin; none exist); GHSA-w5h5-479w-p5hx (JWT / SSO email fallback; the gateway has no JWT or SSO sign-in); GHSA-mpqq-3cc5-fgh2 (range data '>= 1.86.0' is open-ended but patches are 1.84.4 / 1.85.3 / 1.86.3; 1.106.x strips 'Bearer ' before hashing logged keys (checked in source)) |
| PASS | known, applies to 1.106.12 and mitigated in the gateway: 1 advisory(ies) | GHSA-mr5r-2ffj-28wp (SSRF through the Gemini managed-agents routes; the gateway's governance hook refuses those call types and any request carrying api_base / base_url (request_guard.py)) |
| PASS | request guard refuses the 5 managed-agents call types (GHSA-mr5r) | 5 of 5 |
| PASS | request guard refuses api_base / base_url in the body and in litellm_params_template | api_base, base_url |
| PASS | request guard passes ordinary chat and embedding calls |  |
| PASS | governance hook asks the guard first and answers 403, before the policy check |  |

Summary: PASS (PASS 8, FAIL 0, WARN 0)
