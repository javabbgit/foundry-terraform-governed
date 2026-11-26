# foundry-terraform-governed

Terraform for Azure AI Foundry (Canada East), placed behind a governed LLM gateway
so that access control, budgets, PII routing and audit apply to the cloud
deployments too. Demo organization: Demo Mortgage Co. (fictional).

> Status: phase F1 (repository skeleton, resource group, resource-group budget).
> No Foundry resources yet. Results below are added only when they have been
> measured, and each number links to the file in `docs/` it comes from.

## Setup

1. Azure CLI and Terraform installed; sign in with
   `az login --use-device-code --tenant "$ARM_TENANT_ID"`. A personal Microsoft
   account that skips `--tenant` lands in an empty home tenant and reports
   "No subscriptions found".
2. Set `ARM_TENANT_ID`, `ARM_SUBSCRIPTION_ID` and `TF_VAR_budget_contact_email`
   in `~/.bashrc` (see `env.example`).
3. Coding agents: Claude Code runs shell commands in its sandbox, which needs
   `sudo apt-get install bubblewrap socat` (Linux / WSL2); without them Claude Code
   refuses to start in this repo. Also set `"sandbox": {"network": {"strictAllowlist": true}}`
   in your user settings (`~/.claude/settings.json`): Claude Code ignores that key in a
   project file, and without it a sandboxed command that reaches for the network asks
   for approval instead of being refused. Start GitHub Copilot CLI with
   `scripts/copilot.sh`, and keep every MCP server disabled while working in this repo.
4. `terraform -chdir=infra init`, then `terraform -chdir=infra plan -out=plan.tfplan`.
   `apply` and `destroy` are run by a human only.

### Foundry resources (phase F2)

1. Register the resource providers once (Terraform registers none itself): `Microsoft.CognitiveServices`, `Microsoft.KeyVault`, `Microsoft.OperationalInsights`, `Microsoft.Insights`, each with `az provider register -n <namespace> --wait`.
2. Allow only your own public IPv4 address: `export TF_VAR_allowed_ip=$(curl -4 -s https://ifconfig.me)`. The Foundry account and the Key Vault deny every other source. When your address changes, run plan and apply again.
3. After every `terraform apply`, a human runs `scripts/sync-foundry-key.sh` in a separate terminal that is not being recorded. It copies the Foundry API key into Key Vault and smoke-tests both deployments. Coding agents are not allowed to run it.
4. Every demo ends with `terraform destroy`. The provider purges the soft-deleted account, vault and workspace, so the next apply can reuse the names.
5. Export `TF_VAR_allowed_ip` and `TF_VAR_budget_contact_email` before you start a coding agent in this repository: neither variable has a default, so `terraform plan` would otherwise stop and wait for input.

## Results

Added in phase F4.

## Limitations

To be completed in phase F4 with measured results. Known so far:

- Budgets notify; they do not cap spending.
- Local Terraform state; state and plan files contain secrets and are never committed.
- Agent permission rules are guard rails, not a security boundary
  (measured in `docs/f1_permissions.md`):
  - Claude Code: deny rules beat allow rules; reads by an interpreter
    (`python3 -c ...`) slip past the command-text rules and are stopped only by the
    sandbox; the few commands that need the network (`terraform plan`, read-only `az`)
    run outside the sandbox and are pre-approved by exact text only. Read-only
    commands such as `grep` run without a prompt on any file no rule protects, so
    secret-bearing paths rely on the Read deny rules, the command-text rules and
    the sandbox, not on prompts.
  - GitHub Copilot CLI matches shell rules on the command name, so
    `terraform apply` and `destroy` reach an approval prompt instead of being
    refused. Every such prompt must be rejected, and "don't ask again" must never be
    chosen: it pre-approves the whole `terraform` command in this repository.
  - MCP server tools call their services directly and bypass the shell rules;
    `scripts/copilot.sh` disables the built-in GitHub MCP server.
  - The Foundry API key is stored in Key Vault, but it also sits in the local Terraform state and plan files, which are treated as secrets and never committed.
  - Foundry and Key Vault stay on public endpoints restricted to one IPv4 address; an IP allow-list is not an identity control.
  - Network rules are verified from a second egress with an Entra token: Foundry checks credentials before the firewall, so a request without a key gets 401 from any network.

## Provenance & originality

- **Synthetic data.** Every organization, person and record in this repo is
  fictional (Demo Mortgage Co.).
- **Public rules and common business logic.** Data-residency and PII handling
  follow public Microsoft documentation and common lending-industry practice;
  no employer documents or code were used.
- **Built independently.** Written from scratch on personal equipment and a
  personal Azure subscription. Components: Terraform, the `azurerm` provider,
  Azure AI Foundry. Code was generated with coding agents (GitHub Copilot CLI and
  Claude Code) under human review; the human ran every `apply` and `destroy`.
- **Verifiable history.** Each phase ends with a tag; result files in `docs/`
  record what was measured and when.
