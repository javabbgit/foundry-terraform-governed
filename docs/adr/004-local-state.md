# ADR-004: Local Terraform state

## Status

Accepted for phase 1; a remote backend is phase-2 work.

## Context

Phase 1 has one operator, one machine and one environment, and every demonstration ends with a destroy. A remote backend needs a storage account that outlives the project resources, which conflicts with keeping every Terraform-managed resource in the project resource group.

## Decision

- Local state in `infra/`, never committed; `.gitignore` covers state, backups, plan files, tfvars, `.env` and `.secrets/`, and a static check asserts that none is tracked.
- State and plan files are handled like secrets: plan files have fixed names under `infra/` and are deleted right after use, including the destroy plan [F4-D5].
- Raw command output that would carry IDs goes through `scripts/redact.py` before it enters `docs/`.

## Options rejected

- An Azure Storage backend now (a second, never-destroyed set of resources).
- Terraform Cloud (state with keys stored with a third party).

## Consequences

- Terraform's local backend locks the state file on this machine only; nothing coordinates across machines, so only one person on one machine runs this at a time.
- Losing the machine during a run means cleaning up by resource group, which the destroy checks would catch.

## Evidence

- [f4_regression.md](../f4_regression.md): static checks, including "no state, plan, tfvars, .env or .secrets tracked" and "state stays local"
