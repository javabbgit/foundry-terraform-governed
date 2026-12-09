# ADR-006: Cleanup after destroy

## Status

Accepted (phase F2; gateway step added in F3).

## Context

AI Services accounts, key vaults and Log Analytics workspaces are soft-deleted; recreating one with the same name then fails. A budget at resource-group scope disappears with the group. After destroy the gateway still holds a key that no longer works.

## Decision

- Provider `features` purge the account and the vault on destroy and delete the workspace permanently; Key Vault has no purge protection; a check after destroy confirms that the three soft-delete lists are empty [F2-D7].
- Two budget levels: CA$20 on the resource group, created by Terraform and destroyed with it; one subscription budget made once in the portal, outside Terraform, never destroyed [D4].
- After destroy the gateway's `foundry_api_key` secret is emptied in place and only the gateway container is restarted, so the Foundry aliases are unavailable outside a demonstration [F3-D6].

## Options rejected

- Purging by hand after each destroy (sooner or later a step is missed).
- A second, never-destroyed root module for the subscription budget (a standing set of resources that is easy to destroy by mistake).
- Leaving the dead key in the gateway.

## Consequences

- Names can be reused on the next apply, so the gateway configuration never changes.
- Budgets notify only; the hard limit is the subscription's spending limit (a Visual Studio subscription's monthly credit limit, on by default). The operator confirms in the portal that it is still on before each apply (F4 manual 1.5); if it has been removed, there is no hard limit.

## Evidence

- [f4_destroy.md](../f4_destroy.md): resource group, tagged resources and soft-delete lists after destroy
- [f4_budget.md](../f4_budget.md): both budgets while the resources existed
