# ADR-002: Only a human runs apply and destroy

## Status

Accepted (phase F1; destroy changed to a planned destroy in F4).

## Context

`apply` and `destroy` create or delete billed resources, and state and plan files contain plaintext keys. Coding agents (GitHub Copilot CLI, Claude Code) help when a check fails. Tests in phase F1 showed that in Claude Code a deny rule always wins over an allow rule, that rules written against command text can be bypassed by an interpreter, and that only the sandbox stops such reads; Copilot CLI matches shell rules by command name only.

## Decision

- Agents may run `terraform fmt`, `validate`, `plan -out=plan.tfplan`, `providers` and `version`; `apply`, `destroy`, `state`, `output`, `show` and similar are denied [F1-D3].
- Claude Code: allow list plus exact deny rules, everything else prompts; bypass and auto modes disabled; the sandbox is required, hides credential files and variables, and only a few exact read-only commands run outside it [F1-D7].
- Copilot CLI: only `git status` runs without a prompt; the key script, the probe and the onboarding script are denied by name; built-in MCP servers are disabled [F1-D4].
- The saved plan is the change record. Destroy is also planned first (`plan -destroy -out=destroy.tfplan`) and then applied, so the change can be read before it happens and no confirmation prompt is hidden by a pipe; every plan file is deleted after use [F4-D5].

## Options rejected

- Denying all `az` or `terraform` and allowing exceptions (deny wins, so the exceptions never apply).
- Relying on deny rules without the sandbox.
- Allowing `apply` with a confirmation prompt (one wrong click spends money or deletes resources).

## Consequences

- Some harmless commands are blocked too (for example anything containing `.env` or `onboard.py`).
- Each tool upgrade means re-running a small permission test set.

## Evidence

- [f4_permissions.md](../f4_permissions.md): permission re-test for this phase
- [f4_plan.md](../f4_plan.md): plan gate on the saved plan
- [f4_apply.md](../f4_apply.md): apply, second plan without changes, planned destroy
