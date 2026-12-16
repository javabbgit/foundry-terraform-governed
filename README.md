# foundry-terraform-governed

Azure AI Foundry provisioned with Terraform and placed behind a governed LLM gateway. Every request still goes through the same access control, budgets, PII routing and audit as the local models, and message content the gateway classifies as highly sensitive only reaches a deployment that processes it inside Canada, or a local model (the gateway scans message text, not the `tools` field; see [Limitations](#limitations)).

## What this shows

- **Infrastructure as code for an AI platform.** One Terraform root module creates the Foundry account and project, two model deployments, Key Vault, Log Analytics with diagnostics, network rules and a budget, all in Canada East and all removed again by a planned destroy.
- **Governance carried over, not rebuilt.** The deployments become two backends of an existing gateway ([llm-gateway-governance](https://github.com/javabbgit/llm-gateway-governance), `foundry-integration` branch), so the gateway's team allow-lists, budgets, PII detection and audit apply unchanged.
- **Claims that are checked.** Each claim below has a check script and a result file from one release run; the table is generated from those files, not typed.

Related: the gateway itself, and a governed RAG and agent assistant built on it ([rag-agent-governed](https://github.com/javabbgit/rag-agent-governed)).

## Demo

Video walkthrough: [English narration](https://www.youtube.com/watch?v=6t8HsoLcY4s) · [Chinese narration](https://www.youtube.com/watch?v=dtAc2L6ntmg)

Recorded on the v1.0 code with the Foundry resources already destroyed: the gateway shots are live, the Azure results come from the release run's files, and every pass count and the cost in the narration come from result files in this repository. The narration is a synthetic voice.

![The gateway detects a synthetic social insurance number in a message and reroutes it from the global deployment to the local model](docs/media/s01.png)

![The routing table: where each request may go by what the gateway's checks report and by deployment](docs/media/s03.png)

![Short labels for the checks with each PASS count read from the Results table, printed in the terminal](docs/media/s10.png)

## Architecture

```mermaid
flowchart LR
    app["Client application<br/>(virtual key)"] --> gw["LLM gateway on the local host<br/>allow-lists, budgets, PII detection, audit"]
    gw -->|"no PII, or redacted"| chat["chat-foundry<br/>gpt-oss-120b, GlobalStandard"]
    gw -->|"any level, incl. high"| embed["embed-foundry-ca<br/>text-embedding-3-small, Standard (Canada)"]
    gw -->|"high, detector down, non-English"| local["chat-default<br/>local model"]
    subgraph azure["Azure, Canada East (Terraform)"]
        chat
        embed
        kv["Key Vault<br/>key of record"]
        law["Log Analytics<br/>diagnostics"]
    end
    fw["Network rules: deny by default,<br/>one allowed IPv4"] -.-> chat
    fw -.-> embed
```

How the gateway treats each request (decision D6; `GLOBAL` is the same row as the existing Anthropic backend, `CA` is treated like a local model):

| Target | Jurisdiction | No PII | General PII | High PII | Detector down | Non-English |
| --- | --- | --- | --- | --- | --- | --- |
| Local model | local | pass | pass | pass | pass | pass |
| `embed-foundry-ca` (Standard, Canada) | CA | pass | pass | pass | pass | pass |
| `chat-foundry` (GlobalStandard) | GLOBAL | pass | redact, then pass | reroute to local | reroute to local | reroute to local |

Data residency, stated as Microsoft documents it: a Standard (Regional) deployment processes and stores data inside the Canada geography, possibly across regions within it, not only in Canada East. A GlobalStandard deployment may run inference outside Canada while data at rest stays in the Canada geography. Flagged samples may be reviewed by Microsoft staff; see [ADR-001](docs/adr/001-data-residency-and-deployment-types.md).

## Results

One release run on a single day: one `terraform apply`, every check below, then a planned destroy. Each row links the result file it comes from (assertions and counts only; result files are in Chinese, these summaries in English).

<!-- results:begin -->

| Claim | How it is checked | Result | Evidence |
| --- | --- | --- | --- |
| Infrastructure is code | Plan gate on the saved plan; apply; a second plan shows no changes; resource group and tags | PASS 22/22 | [f4_plan.md](docs/f4_plan.md), [f4_apply.md](docs/f4_apply.md), [f4_rg.md](docs/f4_rg.md) |
| Deployment type backs the residency claim | Actual SKUs: embedding Standard (Canada), chat GlobalStandard | PASS 16/16 | [f4_deployments.md](docs/f4_deployments.md), [f4_account.md](docs/f4_account.md) |
| Keys stay in the secrets path | Key read from the account, written to Key Vault, read back, smoke-tested, written in place to the gateway | PASS 16/16 | [f4_smoke.md](docs/f4_smoke.md), [f4_keyvault.md](docs/f4_keyvault.md) |
| Least privilege | Every role assignment compared with the expected list (names and counts only) | PASS 4/4 | [f4_rbac.md](docs/f4_rbac.md) |
| Network open to one address only | 200 with a key from the allowed address; 403 firewall from a second egress | PASS 4/4 | [f4_network.md](docs/f4_network.md) |
| Telemetry arrives | Diagnostic logs from both resources found in Log Analytics after the calls | PASS 2/2 | [f4_telemetry.md](docs/f4_telemetry.md) |
| Cost has alerts | Resource-group budget and the portal-made subscription budget, amounts and thresholds | PASS 15/15 | [f4_budget.md](docs/f4_budget.md) |
| Usable through the gateway | Both aliases answer; the audit row names the deployment; client sampling parameters are tolerated | PASS 7/7 | [f4_routing.md](docs/f4_routing.md) |
| Routing by data residency | Synthetic PII at three levels against both deployments; audit rows match the matrix | PASS 7/7 | [f4_matrix.md](docs/f4_matrix.md) |
| Detector failure and non-English | Presidio stopped, then French text: Global reroutes to local, Regional passes | PASS 4/4 | [f4_failcases.md](docs/f4_failcases.md) |
| Team isolation | Teams without the aliases are refused; the Foundry team cannot reach other cloud models | PASS 8/8 | [f4_allowlist.md](docs/f4_allowlist.md) |
| No prompt storage | A random marker sent three ways is absent from the whole database dump and every container log | PASS 6/6 | [f4_canary.md](docs/f4_canary.md) |
| One-command onboarding | A new team from a spec file: created, both aliases answer, other models refused, then removed | PASS 10/10 | [f4_onboard.md](docs/f4_onboard.md) |
| Nothing left after destroy | Resource group, tagged resources and the three soft-delete lists are empty; subscription budget kept | PASS 7/7 | [f4_destroy.md](docs/f4_destroy.md) |

<!-- results:end -->

Earlier phase results stay in [`docs/`](docs/progress.md) as history: `f1_*` (skeleton, budgets), `f2_*` (Foundry resources), `f3_*` (gateway integration).

## Cost

- One full run of the earlier phase F3 (same resources and checks, with gpt-5-mini as the chat model then) cost the amount reconciled in [`docs/f3_cost.md`](docs/f3_cost.md), from Azure Cost Management 72 hours after apply. The release run (F4, gpt-oss-120b) cost the amount reconciled in [`docs/f4_cost.md`](docs/f4_cost.md), also from Cost Management 72 hours after apply.
- A resource-group budget of CA$20 is created and destroyed with the resources; a subscription budget made once in the portal stays. Budgets only notify; they do not stop spending.
- Model capacity (TPM) is set small on purpose; reasoning tokens of gpt-oss-120b count against it and are billed. The gateway prices the chat alias at Azure's list price for gpt-oss-120b Global Standard (USD 0.15 input / 0.60 output per million tokens).

## Quick start

Requires Linux or WSL2, Terraform 1.17+, Azure CLI 2.93+, Python 3.11+, `jq`, an Azure subscription with quota for gpt-oss-120b (GlobalStandard) and text-embedding-3-small (Standard) in Canada East, and, for the gateway steps, a running [llm-gateway-governance](https://github.com/javabbgit/llm-gateway-governance) on the `foundry-integration` branch whose Compose secret file exists empty with mode 600 (once, from the gateway checkout's root: `[ -e .secrets/foundry_api_key ] || install -m 600 /dev/null .secrets/foundry_api_key`, which leaves an existing key file alone; step 6 refuses to run without it and only ever rewrites it in place).

Run every step from the root of your clone (`cd foundry-terraform-governed`); the command blocks below check this and stop if they are started elsewhere.

1. Sign in with the tenant named explicitly (a personal Microsoft account otherwise lands in a tenant with no subscriptions): `az login --use-device-code --tenant <your tenant ID>`.
2. Put `export ARM_SUBSCRIPTION_ID=…`, `export ARM_TENANT_ID=…` and `export TF_VAR_budget_contact_email=…` in `~/.bashrc` (with `export`; [`env.example`](env.example) lists them); never in code or tfvars. Then run `source ~/.bashrc` in the current shell.
3. Register the resource providers once (the provider is set to register none itself): `Microsoft.CognitiveServices`, `Microsoft.KeyVault`, `Microsoft.OperationalInsights`, `Microsoft.Insights`.
4. In the shell where you loaded `~/.bashrc`, look up and export your current public IPv4 address with `unset TF_VAR_allowed_ip; IP=$(curl -4 -fsS https://ifconfig.me) && [[ $IP =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] && export TF_VAR_allowed_ip=$IP || echo "IP lookup failed or returned an unexpected value" >&2` (the old value is cleared first, so a failed lookup leaves nothing that step 5 would accept). If the lookup fails, run `source ~/.bashrc` and repeat step 4 in this terminal before continuing.
5. In the same shell as step 4, initialize Terraform, then create, check and apply one saved plan. The plan and Terraform output stay in a private directory for the duration of the command. The terminal shows the checked summaries and redacted error lines.

   ```bash
   (
     set -e -o pipefail
     umask 077
     # This repository's own checkers mark the FTG checkout; another Terraform project lacks them.
     [[ -f infra/main.tf && -f scripts/f1check.py && -f scripts/f2check.py ]] ||
       { echo "Run this block from the root of your foundry-terraform-governed clone (cd into it first)." >&2; exit 2; }
     export ARM_SUBSCRIPTION_ID ARM_TENANT_ID TF_VAR_budget_contact_email   # set in ~/.bashrc (step 2)
     for v in ARM_SUBSCRIPTION_ID ARM_TENANT_ID TF_VAR_budget_contact_email; do
       [[ -n "${!v:-}" ]] || { echo "$v is not set. Add 'export $v=...' to ~/.bashrc, then run 'source ~/.bashrc' and repeat step 4 in this terminal before retrying step 5." >&2; exit 2; }
     done
     [[ -n "${TF_VAR_allowed_ip:-}" ]] || {
       echo "TF_VAR_allowed_ip is not set. Run 'source ~/.bashrc' and repeat step 4 in this terminal before retrying step 5." >&2
       exit 2
     }
     plan_dir=$(mktemp -d)
     trap 'rm -rf -- "$plan_dir"' EXIT
     trap 'exit 129' HUP
     trap 'exit 130' INT
     trap 'exit 143' TERM
     out="$plan_dir/stdout"
     err="$plan_dir/stderr"
     tf() {
       local rc
       terraform -chdir=infra "$@" >"$out" 2>"$err" || {
         rc=$?
         sed -n '/Error:/p' "$out" "$err" | python3 scripts/redact.py >&2
         return "$rc"
       }
     }
     tf init -input=false -no-color
     tf plan -input=false -no-color -out="$plan_dir/plan.tfplan"
     tf show -no-color "$plan_dir/plan.tfplan"
     summary=$(grep '^Plan:' "$out")
     [[ "$summary" == "Plan: 11 to add, 0 to change, 0 to destroy." ]]
     printf '%s\n' "$summary"
     tf apply -input=false -no-color "$plan_dir/plan.tfplan"
     summary=$(grep '^Apply complete!' "$out")
     [[ "$summary" == "Apply complete! Resources: 11 added, 0 changed, 0 destroyed." ]]
     printf '%s\n' "$summary"
     rm -rf -- "$plan_dir"
     [[ ! -e "$plan_dir" ]]
     echo "PASS: checked plan applied and removed"
   )
   ```
   If apply fails or is interrupted, skip steps 6 and 7 and go directly to step 8. The same destroy procedure handles a partial apply and a partial destroy. After an interrupted provider operation, also check the resource group and resources tagged `project=foundry-terraform-governed` in the Azure portal for anything Terraform did not record. Resolve any such resources before considering the cleanup complete.

6. In a separate terminal that is not recorded, from the root of your clone, run [`scripts/sync-foundry-key.sh`](scripts/sync-foundry-key.sh): it reads the key from the account, writes it to Key Vault, smoke-tests both deployments, writes it in place to the gateway's Compose secret and restarts only the gateway container.
7. From the root of your clone, check the gateway path with `scripts/f3probe.py routing` (it reads the gateway's virtual keys and prints metadata only).
8. If you are using a different terminal from step 5, run `source ~/.bashrc` and `cd` into the root of your clone in that terminal first. Read the current state and print the number of managed resources remaining. If there are any, create a fresh private destroy plan and apply it only if its deletes match the state addresses exactly and it makes no other changes. If the initial count is zero, confirm the resource group is absent in Azure. The command reads state again before removing the local state backup. If destroy fails or is interrupted, rerun this block from the same checkout and Azure context to inspect the new count and plan the remaining deletions.

   ```bash
   (
     set -e -o pipefail
     umask 077
     # This repository's own checkers mark the FTG checkout; another Terraform project lacks them.
     [[ -f infra/main.tf && -f scripts/f1check.py && -f scripts/f2check.py ]] ||
       { echo "Run this block from the root of your foundry-terraform-governed clone (cd into it first)." >&2; exit 2; }
     # Destroy needs no firewall address; a documentation-range placeholder lets a fresh shell plan the deletes.
     export TF_VAR_allowed_ip=${TF_VAR_allowed_ip:-203.0.113.7}
     export ARM_SUBSCRIPTION_ID ARM_TENANT_ID TF_VAR_budget_contact_email   # set in ~/.bashrc (step 2)
     for v in ARM_SUBSCRIPTION_ID ARM_TENANT_ID TF_VAR_budget_contact_email; do
       [[ -n "${!v:-}" ]] || { echo "$v is not set. Add 'export $v=...' to ~/.bashrc, run 'source ~/.bashrc' in this terminal, and retry step 8." >&2; exit 2; }
     done
     plan_dir=$(mktemp -d)
     trap 'rm -rf -- "$plan_dir"' EXIT
     trap 'exit 129' HUP
     trap 'exit 130' INT
     trap 'exit 143' TERM
     out="$plan_dir/stdout"
     err="$plan_dir/stderr"
     capture_tf() { terraform -chdir=infra "$@" >"$out" 2>"$err"; }
     show_errors() { sed -n '/Error:/p' "$out" "$err" | python3 scripts/redact.py >&2; }
     tf() {
       local rc
       capture_tf "$@" || { rc=$?; show_errors; return "$rc"; }
     }
     managed_addresses() {
       if capture_tf state list; then
         sed '/^data\./d; /^$/d' "$out" | sort
       elif [[ -s "$out" ]] || ! grep -Fq 'No state file was found' "$err"; then
         show_errors
         echo "Could not verify the current state." >&2
         return 1
       fi
     }
     addresses=$(managed_addresses)
     count=0
     if [[ -n "$addresses" ]]; then count=$(printf '%s\n' "$addresses" | wc -l); fi
     echo "Managed resources to destroy: $count"
     if (( count > 0 )); then
       tf plan -destroy -input=false -no-color -out="$plan_dir/destroy.tfplan"
       tf show -json "$plan_dir/destroy.tfplan"
       deletes=$(jq -r '(.resource_changes // [])[] | select(.change.actions == ["delete"]) | .address' "$out" | sed '/^data\./d' | sort)
       other=$(jq '[(.resource_changes // [])[] | select(.change.actions != ["delete"] and .change.actions != ["no-op"] and .change.actions != ["read"])] | length' "$out")
       gone=$(jq -r '.resource_drift[]? | select(.mode == "managed" and .change.actions == ["delete"]) | .address' "$out")
       covered=$(printf '%s\n%s\n' "$deletes" "$gone" | sed '/^$/d' | sort -u)
       [[ "$covered" == "$addresses" && "$other" == 0 ]]
       tf apply -input=false -no-color "$plan_dir/destroy.tfplan"
     else
       if ! group_exists=$(az group exists -n rg-foundry-terraform-governed --subscription "$ARM_SUBSCRIPTION_ID" -o tsv 2>/dev/null); then
         echo "Azure resource group existence check failed." >&2
         exit 2
       elif [[ "$group_exists" == true ]]; then
         echo "The resource group still exists in Azure, but this checkout has no state for it. Run step 8 from the checkout where step 5 ran." >&2
         exit 2
       elif [[ "$group_exists" != false ]]; then
         echo "Azure resource group existence check returned an unexpected result." >&2
         exit 2
       fi
     fi
     remaining=$(managed_addresses)
     [[ -z "$remaining" ]]
     backup=infra/terraform.tfstate.backup
     if [[ -e "$backup" || -L "$backup" ]]; then
       [[ -f "$backup" && ! -L "$backup" ]]
       shred -u -- "$backup"
     fi
     [[ ! -e "$backup" && ! -L "$backup" ]]
     rm -rf -- "$plan_dir"
     [[ ! -e "$plan_dir" ]]
     echo "PASS: managed state empty, state backup and temporary files removed"
   )
   ```

   If step 6 wrote the Foundry key to the gateway, empty it in place and restart the gateway so the old key leaves its environment. Set `GW_DIR` to the checkout's absolute path if it is installed elsewhere:

   ```bash
   (
     set -e
     gateway=${GW_DIR:-"$HOME/projects/llm-gateway-governance"}
     [[ "$gateway" == /* ]]
     cd -- "$gateway"
     top=$(git rev-parse --show-toplevel)
     [[ "$(pwd -P)" == "$gateway" && "$top" == "$gateway" ]]
     secret="$gateway/.secrets/foundry_api_key"
     [[ ! -L "$gateway/.secrets" && -f "$secret" && ! -L "$secret" &&
        "$(stat -c '%a %u %h' -- "$secret")" == "600 $(id -u) 1" ]]
     : > "$secret"
     docker compose restart litellm
     echo "PASS: Foundry key emptied and gateway restarted"
   )
   ```

   Wait until `docker compose ps litellm` in the gateway checkout shows it healthy.

Coding agents working in this repository run under [`AGENTS.md`](AGENTS.md) and two permission files (Claude Code sandbox, Copilot CLI). The Claude Code sandbox is required and Claude Code refuses to start without it; on Linux and WSL2 install it with `sudo apt-get install bubblewrap socat`. In the user-level `~/.claude/settings.json` set `sandbox.network.strictAllowlist` to `true` once per machine.

## Onboard a new team

One command gives a team access to the Foundry backends through the gateway:

```bash
python3 scripts/onboard.py onboarding/analytics.toml
```

The spec ([`onboarding/analytics.toml`](onboarding/analytics.toml)) names the team, the aliases it may use (`chat-foundry`, `embed-foundry-ca`, and `chat-default`, which must be there because it is the reroute target), a budget and a rate limit. [`scripts/onboard.py`](scripts/onboard.py) validates it, creates the team and a key through the gateway's admin API, calls both aliases with the new key, checks that a model outside the spec is refused, and by default removes the team again (`--keep` keeps it). It reads the gateway master key, so only a human runs it. The measured run is in [`docs/f4_onboard.md`](docs/f4_onboard.md).

## Decisions

Design decisions are grouped into six architecture decision records in [`docs/adr/`](docs/adr/README.md): data residency and deployment types; only a human runs apply and destroy; API keys with Key Vault and Compose secrets in phase 1; local state; model choice and lifecycle; cleanup after destroy.

## Repository layout

| Path | Contents |
| --- | --- |
| `infra/` | Terraform root module (azurerm 5.x, lock file committed) |
| `scripts/f1check.py` … `f4check.py` | Phase checks: static checks, reverse tests, and modes that judge live data piped in by a human |
| `scripts/f3probe.py` | Gateway probe: synthetic requests, metadata-only output |
| `scripts/sync-foundry-key.sh` | Key flow from the account to Key Vault and the gateway (human only) |
| `scripts/onboard.py`, `onboarding/` | One-command team onboarding and its specs |
| `scripts/redact.py` | Masks IDs, addresses, e-mail addresses and key-like strings in raw output |
| `docs/` | Result files, ADRs and the progress log |
| `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, `scripts/copilot.sh` | Rules and permissions for the coding agents |

## How it is built

Each phase is designed in a written manual that is reviewed until no issue is left; code is written and tested in a sandbox during planning; then a human runs every step on the target machine, and coding agents (GitHub Copilot CLI first, Claude Code as backup) step in only when a check fails. Agents may run `fmt`, `validate` and `plan`, never `apply` or `destroy`; they cannot read state, plan files or secrets, and the Claude Code sandbox blocks interpreters from reading them. Each phase ends with a git tag; every gap between plan and reality is logged in [`docs/progress.md`](docs/progress.md).

## Limitations

- Results hold for the listed models and dates. gpt-oss-120b version 4 and text-embedding-3-small version 1 have retirement dates; a newer version means changing a variable and applying again.
- Model quota and subscription eligibility are outside this repository's control. Phases F2 and F3 ran gpt-5-mini; in December 2026 the subscription was moved to Azure's Free Tier, every gpt-5 quota in Canada East read 0 and quota requests were refused, so the chat deployment moved to gpt-oss-120b ([ADR-005](docs/adr/005-model-choice-and-lifecycle.md)). The F2 and F3 result files describe the earlier model.
- Only embedding is processed inside the Canada geography; this subscription has no Regional chat quota. High-sensitivity documents and queries can be embedded in Canada; high-sensitivity chat goes to the local model.
- Both deployments, embedding included, are treated as subject to abuse monitoring: monitoring data is stored in the Canada geography, automated review comes first, flagged samples may be reviewed by Microsoft staff, retention is not published, and this subscription cannot turn it off. The result files assert only that abuse-monitoring storage is not disabled.
- API-key authentication and local Terraform state. The endpoints are public and limited by an IP allow-list, which is not an identity control.
- Budgets notify but do not cap; the alerts were not triggered in a test.
- Reasoning tokens are billed and count against TPM; the small GlobalStandard capacity can return 429. A client can raise `reasoning_effort` above the gateway's default `minimal`; what bounds it is the team budget, which the gateway enforces after the fact (requests are refused once tracked spend passes the budget), so a single request can overshoot it.
- The Foundry team's allow-list includes `chat-default` because it is the reroute target, so a direct call to it also passes (a local model, no residency risk).
- On the gateway, the LiteLLM upgrade to v1.106.12 was covered by regression runs and the end-to-end tests here, not by re-running the gateway's own phase P2–P5 suites.
- LiteLLM v1.106.12 is affected by [GHSA-mr5r-2ffj-28wp](https://github.com/BerriAI/litellm/security/advisories/GHSA-mr5r-2ffj-28wp) (published December 2026; fixed in 1.108.25, with no fix on the 1.106 line): through the Gemini managed-agents routes, any virtual key could make the gateway call a host the caller picks. The gateway's governance hook refuses those routes, and any request that carries `api_base` or `base_url`, before LiteLLM sends anything; the refusal was checked through the running gateway ([docs/f4_guard.md](docs/f4_guard.md)). Moving the gateway to 1.108.25 or later is the actual fix.
- Onboarded teams are created through the gateway's admin API from this repository, not from the gateway's `org.toml`.
- Inherited from the gateway: the `tools` field is not scanned for PII; one address recognizer has a known false positive; refusals at the budget, permission and authentication layers are not written to the PII audit table.
- Single subscription, single environment.

## Provenance & originality

- **Synthetic data only.** All prompts, PII samples and test cases are synthetic. Identifiers such as SINs, card numbers, phone numbers, addresses and IP addresses are fabricated test values (IP samples use documentation or private ranges), and Demo Mortgage Co. is a fictional company; any resemblance to a real organization is coincidental.
- **Public rules and common business logic.** The design uses publicly documented concepts and standard enterprise practice: infrastructure as code with plans reviewed before apply, least-privilege roles, a key vault as the key of record, deny-by-default network rules, budgets and alerts, data-residency routing by sensitivity, and an audit trail that stores no prompt text. These follow public cloud, privacy and technology-risk guidance; none is drawn from a particular organization's internal policies or systems.
- **Built independently.** Designed and built on personal hardware and a personal Azure subscription with Terraform, the azurerm provider, Azure AI Foundry, Azure Key Vault and Log Analytics, on top of the author's own open-source gateway. The repository contains no code, data, documents, configurations, screenshots or system designs from any employer, client or other third party.
- **Verifiable history.** The commit history, tags, ADRs ([`docs/adr`](docs/adr/README.md)) and progress log ([`docs/progress.md`](docs/progress.md)) record how the project was assembled from scratch, phase by phase. Code was written and sandbox-tested in planning sessions with Claude (Anthropic) and run by a human; coding agents (GitHub Copilot CLI first, Claude Code as backup) stepped in only when a check failed. The history was rewritten once, in December 2026, before the repository was made public, to replace two IP address samples in a self-test with private-range addresses; contents, authors, dates and tag messages are otherwise unchanged.

---

Lawrence Luo · [LinkedIn](https://www.linkedin.com/in/lawrence-luo-02446269/)
