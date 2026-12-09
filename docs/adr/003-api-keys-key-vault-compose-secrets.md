# ADR-003: API keys, Key Vault and Compose secrets in phase 1

## Status

Accepted (phase F2 and F3).

## Context

The gateway runs on a local host, outside Azure, so it cannot use a managed identity. Each apply creates a new Foundry account and therefore a new key. The key must reach the gateway without appearing in command lines, files in the repository, terminal recordings or logs.

## Decision

- Authentication with the account's API key in phase 1.
- Terraform creates Key Vault and one role assignment (Key Vault Secrets Officer for the operator, vault scope) but no secret; a human-run script reads the key from the account, writes it to Key Vault (the key of record), reads it back, smoke-tests both deployments, checks that the v1 endpoint accepts it as a bearer token, writes it in place into the gateway's Compose secret file and restarts only the gateway container [F2-D4, F2-D8, F3-D6].
- The key moves through shell variables and pipes only; the script refuses to run inside a terminal recording.
- The gateway's entrypoint reads the secret into an environment variable inside the container and unsets it when empty [F3-D3].
- Network rules on Foundry and Key Vault deny by default and allow one IPv4 address, passed as `TF_VAR_allowed_ip` and never written to a tracked file [D7, F2-D3]. Terraform does record it, marked sensitive, in the plan and state files, which are handled as secrets (ADR-004).

## Options rejected

- A service principal with Entra authentication (moves the problem to a client secret on the same host).
- Letting Terraform write the secret (role and firewall changes take minutes to apply, so the write fails with 403 in the same run; the value would also sit in state).
- Putting the key in the Compose `environment` (visible through `docker inspect`).
- Private endpoints (phase 2, with the gateway on Azure).

## Consequences

- The key is still in Terraform state and plan files, which are treated as secrets (ADR-004).
- An IP allow-list is not an identity control; if the home address changes, the network rules are re-applied before anything else.

## Evidence

- [f4_smoke.md](../f4_smoke.md): key flow and smoke test
- [f4_keyvault.md](../f4_keyvault.md): vault settings
- [f4_rbac.md](../f4_rbac.md): role assignments against the expected list
- [f4_network.md](../f4_network.md): allowed address versus a second egress
