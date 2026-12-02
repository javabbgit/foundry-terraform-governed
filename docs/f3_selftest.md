# F3 check: selftest (reverse tests)

Run: 2026-11-30 21:53 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | scanner finds nothing in f3check.py itself |  |
| PASS | repository key script passes lint and structure |  |
| PASS | key script reverse test: docker exec into the gateway -> flagged |  |
| PASS | key script reverse test: docker inspect -> flagged |  |
| PASS | key script reverse test: another gateway secret written -> flagged |  |
| PASS | key script reverse test: gateway file replaced with mv -> flagged |  |
| PASS | key script reverse test: second key write elsewhere -> flagged |  |
| PASS | key script reverse test: restart of another container -> flagged |  |
| PASS | key script reverse test: curl body to a file -> flagged |  |
| PASS | key script reverse test: restart moved before / without the health wait -> FAIL |  |
| PASS | probe passes its lint |  |
| PASS | probe reverse test: subprocess / file write / content print -> flagged |  |
| PASS | alias checks pass on a synthetic config |  |
| PASS | alias reverse test: api_base ending in /openai/v1 -> FAIL |  |
| PASS | alias reverse test: embedding labelled GLOBAL -> FAIL |  |
| PASS | org reverse test: allow-list without chat-default -> FAIL |  |
| PASS | org reverse test: another team given chat-foundry -> FAIL |  |
| PASS | compose reverse test: secret not mounted -> FAIL |  |
| PASS | gateway permission reverse test: the old drifted style -> FAIL |  |
| PASS | exact gateway rule 'docker compose logs --tail 100 litellm' does not cover a redirect |  |
| PASS | deny 'docker *exec*' covers every spelling of exec |  |
| PASS | egress reverse test: container leaves through another IP -> FAIL |  |
| PASS | smoke checks pass on a good transcript |  |
| PASS | smoke reverse test: Bearer refused -> FAIL |  |
| PASS | routing checks pass on a synthetic run |  |
| PASS | routing reverse test: embedding served by the chat alias -> FAIL |  |
| PASS | matrix checks pass on a synthetic run |  |
| PASS | matrix reverse test: high-sensitivity chat sent to Foundry -> FAIL |  |
| PASS | failcases checks pass on a synthetic run |  |
| PASS | failcases reverse test: Regional rerouted on detector failure (fallback not chosen) -> FAIL |  |
| PASS | allowlist checks pass on a synthetic run |  |
| PASS | allowlist reverse test: marketing reaches chat-foundry -> FAIL |  |
| PASS | allowlist reverse test: direct chat-default rejected (list differs from the manual) -> FAIL |  |
| PASS | advisory checks pass when ranges miss 1.106.12 or a same-line patch covers it |  |
| PASS | advisory reverse test: same advisory on version 1.106.2 (below the 1.106.9 patch) -> FAIL |  |
| PASS | advisory listed as not applicable -> PASS with a 'known, not applicable' row |  |
| PASS | advisory reverse test: the same advisory without a not-applicable entry -> FAIL |  |
| PASS | advisory reverse test: JWT setting in config.yaml / fallbacks in org.toml / a user role -> FAIL |  |
| PASS | canary checks pass on a synthetic run |  |
| PASS | canary reverse test: marker found in a log -> FAIL |  |
| PASS | canary reverse test: empty dump (search not done) -> FAIL |  |

Summary: PASS (PASS 41, FAIL 0, WARN 0)
