# AGENTS.md — foundry-terraform-governed

Instructions for coding agents (GitHub Copilot CLI first, Claude Code as backup).
A human plans, reviews and runs everything that costs money or touches secrets.
You only step in when a check reports FAIL.

## What this repo is

Terraform code that provisions Azure AI Foundry resources (Canada East) for a
governed LLM gateway that runs on a local machine. Demo organization:
Demo Mortgage Co. (fictional). All data is synthetic.

## Layout

| Path | Purpose |
|---|---|
| `infra/` | Terraform root module. Run Terraform with `-chdir=infra` from the repo root. |
| `scripts/f*check.py` | Phase checks. Print PASS / FAIL lines; never print secrets. |
| `scripts/redact.py` | Masks GUIDs, IP addresses, e-mail addresses and key-like strings in raw output. |
| `scripts/copilot.sh` | Starts Copilot CLI with this repo's permission rules. |
| `.claude/settings.json` | Claude Code permission rules. Same rules as `scripts/copilot.sh`. |
| `docs/` | Result files (assertions, counts, PASS / FAIL only) and `progress.md`. |

## Hard rules

1. Never read, print, copy or log secrets. Off limits: `.secrets/`, `*.tfstate`,
   `*.tfstate.backup`, `*.tfvars`, `*.tfvars.json`, `*.tfplan`, `.env`.
   State and plan files contain plaintext keys.
2. Terraform: you may run only `fmt`, `validate`, `plan -out=plan.tfplan`,
   `providers` and `version`. Never run `apply`, `destroy`, `test`, `refresh`,
   `import`, `state`, `taint`, `force-unlock`, `output`, `show` or `console`.
   `init` is run by the human. Never set `TF_LOG`.
3. Azure CLI: only `az account show`, `az cognitiveservices usage list` and
   `az cognitiveservices model list`. Nothing else.
4. Git: `status`, `diff` and `log` run without a prompt. Stage only with
   `git add -A` or `git add -- <paths>`. `git commit` asks the human for approval.
   Never `push`, `tag` or `reset`. Never force-add ignored files (`git add -f`) and
   never use `git diff --no-index`. Never use git options that read or write other
   files (`-F`, `--file`, `-t`, `--template`, `--output`, `--pathspec-from-file`),
   in full, abbreviated or combined form.
5. Never run `scripts/sync-foundry-key.sh`. Never run `sudo` or `apt`.
- Never run `scripts/f3probe.py`: it reads the gateway's virtual keys; only a human runs it.
6. Never edit `governance/policy.toml` in the gateway repo.
7. Write files with the edit tool, not with heredocs or shell redirection.
8. Follow the prompt's order for edits and commits exactly. Do not commit before
   the edits the prompt lists are done.
9. If the same error survives two fix attempts, stop and report.
10. Result files in `docs/` contain assertions, counts and PASS / FAIL only.
    Raw output goes through `python3 scripts/redact.py` first.
    No subscription IDs, tenant IDs, principal IDs, IP addresses or e-mail addresses.
11. Never run `scripts/onboard.py`: it reads the gateway master key. Onboarding a team is run by the human.

## Conventions

- Resource group: `rg-foundry-terraform-governed`. Region: `canadaeast`.
- Every resource carries the tags `project`, `managed-by`, `environment`, `repo`.
- Inputs that identify a person or a network come from `TF_VAR_*` environment
  variables, never from files in the repo.
- Plan file name is fixed: `infra/plan.tfplan`.
- External text (README, ADRs, commit messages) is in English.
- The permission rules match on substrings. Keep commit messages free of the
  strings `TF_LOG`, `sync-foundry-key.sh`, `.tfstate`, `.tfvars`, `.env`, ` -t `,
  `-F`, `--file`, `--template`, `--output` and key-fetch command names, and do not
  pipe output into `head` or `tail`; such commands are blocked and count as a
  failed attempt.
