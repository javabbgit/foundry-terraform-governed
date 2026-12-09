# F3 check: gateway repository (llm-gateway-governance)

Run: 2026-12-09 20:01 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | gateway is on phase-f3 or foundry-integration | foundry-integration |
| PASS | branch starts from 968ca53 (D5) |  |
| PASS | only approved files differ from 968ca53 | 13 file(s) changed |
| PASS | tag v1.0 untouched | d375030 |
| PASS | .secrets/foundry_api_key is git-ignored |  |
| PASS | sandbox placeholder dotfiles are ignored |  |
| PASS | no .secrets / .env file tracked |  |
| PASS | chat-foundry: azure/gpt-oss-120b on the F2 account (v1 surface), base_model, jurisdiction GLOBAL | azure/gpt-oss-120b / v1 / None / GLOBAL |
| PASS | chat-foundry: api_base is the account root, without /openai/v1 (LiteLLM appends it) | https://ais-ftg-1980bd.openai.azure.com |
| PASS | embed-foundry-ca: azure/text-embedding-3-small on the F2 account (v1 surface), base_model, jurisdiction CA | azure/text-embedding-3-small / v1 / azure/text-embedding-3-small / CA |
| PASS | embed-foundry-ca: api_base is the account root, without /openai/v1 (LiteLLM appends it) | https://ais-ftg-1980bd.openai.azure.com |
| PASS | chat-foundry drops unsupported sampling params, passes the minimal reasoning default through and carries its own prices |  |
| PASS | embed-foundry-ca is declared as an embedding model |  |
| PASS | only the two Foundry aliases use the Foundry key | chat-foundry, embed-foundry-ca |
| PASS | policy version 2026-11-f3, enforcement full | 2026-11-f3 / full |
| PASS | jurisdictions: GLOBAL = approved, CA = local; existing ones unchanged |  |
| PASS | D6 matrix: 2 Foundry rows x 5 columns decided as specified (gateway's own decide()) | 10 cells |
| PASS | without chat-default on the allow-list a high-sensitivity chat-foundry request is blocked (R10) | block R10 |
| PASS | team foundry-terraform-governed exists |  |
| PASS | team allow-list = chat-foundry, embed-foundry-ca, chat-default (reroute target) | chat-foundry, embed-foundry-ca, chat-default |
| PASS | team has a budget, a duration and a rate limit | $1.0 / 30d / 30 RPM |
| PASS | team has the key ftg-demo, inheriting the team allow-list | ftg-demo |
| PASS | no other team is given a Foundry alias |  |
| PASS | advisory preconditions: no JWT or SSO sign-in in config.yaml (GHSA-w5h5) |  |
| PASS | advisory preconditions: no team or key router_settings / fallbacks in org.toml (GHSA-wpm4) |  |
| PASS | advisory preconditions: org.toml defines no user accounts or roles (GHSA-2364, GHSA-fjxr) |  |
| PASS | advisory preconditions: the litellm service sets no JWT / SSO / OAuth variable and loads no env_file (GHSA-w5h5) |  |
| PASS | request guard refuses the 5 managed-agents call types (GHSA-mr5r) | 5 of 5 |
| PASS | request guard refuses api_base / base_url in the body and in litellm_params_template | api_base, base_url |
| PASS | request guard passes ordinary chat and embedding calls |  |
| PASS | governance hook asks the guard first and answers 403, before the policy check |  |
| PASS | litellm mounts the foundry_api_key secret (and keeps the four existing ones) | litellm_master_key, litellm_salt_key, postgres_password, anthropic_api_key, foundry_api_key |
| PASS | top-level secret foundry_api_key reads ./.secrets/foundry_api_key |  |
| PASS | no Foundry key in the litellm environment block |  |
| PASS | entrypoint exports FOUNDRY_API_KEY from the secret, unset when empty |  |
| PASS | gateway settings.json denies every must-block sample (docker exec etc., no exception) | 50 samples |
| PASS | gateway settings.json pre-approves the read-only set and no deny swallows it | 11 samples |
| PASS | formerly auto-approved commands now prompt or are denied | 16 samples |
| PASS | no broad allow rule (git add / commit, curl, jq, restart, up, logs *) |  |
| PASS | gateway settings.json denies Read and Edit on secret paths |  |
| PASS | gateway settings.json denies editing the permission files |  |
| PASS | gateway: bypass and auto mode disabled |  |
| PASS | gateway sandbox enabled, required, prompts, no unsandboxed retry |  |
| PASS | gateway sandbox pre-allows no network domain |  |
| PASS | gateway unsandboxed commands: exact read-only docker rules only | 6 commands |
| PASS | gateway sandbox hides 4 credential paths and 7 variables |  |
| PASS | gateway copilot.sh hard-denies the core set (docker as a whole) |  |
| PASS | gateway copilot.sh auto-approves nothing but git status | git status |
| PASS | gateway copilot.sh denies read / write on secret paths and writing the permission files |  |
| PASS | gateway copilot.sh refuses rule-bypass flags and disables built-in MCP |  |
| PASS | gateway README has Limitations, Provenance & originality and the Foundry section |  |
| PASS | gateway AGENTS.md states the new docker and key-script rules |  |

Summary: PASS (PASS 52, FAIL 0, WARN 0)
