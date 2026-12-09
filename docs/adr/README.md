# Architecture decision records

Each record states the context, the decision, the options rejected and the evidence (result files in `docs/`). Decision IDs in brackets are the ones used in the project's planning log (D1–D8 for the overall plan, F1-Dn to F4-Dn for each phase).

| ADR | Decision | Merges |
| --- | --- | --- |
| [001](001-data-residency-and-deployment-types.md) | Regional (Standard) embedding may take highly sensitive text; the Global chat deployment is treated like any cloud model | D2, D6, F1-D6, F3-D1 |
| [002](002-human-runs-apply-and-destroy.md) | Only a human runs apply and destroy; agents get fmt, validate and plan inside a sandbox | F1-D3, F1-D4, F1-D7, F4-D5 |
| [003](003-api-keys-key-vault-compose-secrets.md) | Phase 1 uses API keys: Key Vault is the key of record, the gateway reads a Compose secret; one allowed IPv4 | D7, F2-D3, F2-D4, F2-D8, F3-D3, F3-D6 |
| [004](004-local-state.md) | Local Terraform state; state and plan files are treated as secrets | phase-1 scope, F4-D5 |
| [005](005-model-choice-and-lifecycle.md) | gpt-oss-120b (gpt-5-mini until F3) and text-embedding-3-small, versions pinned as variables, no automatic upgrade | D2, F2-D2, F3-D2, F3-D5, F4-D11 |
| [006](006-cleanup-after-destroy.md) | Destroy purges soft-deleted resources; two budget levels; the gateway key is emptied after destroy | D4, F2-D7, F3-D6 |
