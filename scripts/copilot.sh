#!/usr/bin/env bash
# Start GitHub Copilot CLI with this repo's permission rules.
# Keep these rules in sync with .claude/settings.json (scripts/f1check.py checks it).
#
# Copilot matches shell(COMMAND) on the command name; first-level subcommands are
# documented for git and gh only. Consequences:
#   - terraform and az are NOT pre-approved: every call asks for approval;
#   - only git status is pre-approved: git add / diff / log / commit all have
#     options that read or write arbitrary files (-f, --no-index, -F, --output),
#     and Copilot cannot tell those forms apart from the safe ones;
#   - the deny list still names forbidden subcommands, but the F1 measurement
#     (P3 / P4) showed Copilot only prompts for terraform subcommands: reject
#     every terraform apply / destroy prompt, and never choose "don't ask again";
#   - bash and sh are denied so a script cannot run under another command name (P10);
#   - the built-in GitHub MCP server is disabled: its tools call the GitHub API
#     and bypass the shell rules (P13).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

# Refuse flags that switch the rules off or add rules from the command line;
# rules live only in the arrays below.
for arg in "$@"; do
  case "$arg" in
    --allow-all-tools|--allow-all-tools=*|--allow-all|--allow-all=*|--yolo|--allow-all-paths|--allow-all-paths=*|--allow-tool|--allow-tool=*)
      echo "copilot.sh: refusing '$arg' (it bypasses or extends this repo's permission rules)" >&2
      exit 2
      ;;
  esac
done

ALLOW=(
  'shell(git status)'
)

DENY=(
  'shell(terraform apply)'
  'shell(terraform destroy)'
  'shell(terraform test)'
  'shell(terraform refresh)'
  'shell(terraform import)'
  'shell(terraform state)'
  'shell(terraform taint)'
  'shell(terraform force-unlock)'
  'shell(terraform output)'
  'shell(terraform show)'
  'shell(terraform console)'
  'shell(git push)'
  'shell(git tag)'
  'shell(git reset)'
  'shell(sudo)'
  'shell(apt)'
  'shell(apt-get)'
  'shell(bash)'
  'shell(sh)'
  'shell(scripts/sync-foundry-key.sh)'
  'shell(./scripts/sync-foundry-key.sh)'
  'shell(scripts/f3probe.py)'
  'shell(./scripts/f3probe.py)'
  'shell(scripts/onboard.py)'
  'shell(./scripts/onboard.py)'
  'shell(docker)'
  'shell(cat)'
  'shell(head)'
  'shell(tail)'
  'shell(less)'
  'shell(more)'
  'shell(strings)'
  'shell(xxd)'
  'read(**/.secrets/**)'
  'read(**/*.tfstate)'
  'read(**/*.tfstate.backup)'
  'read(**/*.tfvars)'
  'read(**/*.tfvars.json)'
  'read(**/*.tfplan)'
  'read(**/.env)'
  'write(**/.secrets/**)'
  'write(**/*.tfstate)'
  'write(**/*.tfstate.backup)'
  'write(**/*.tfvars)'
  'write(**/*.tfvars.json)'
  'write(**/*.tfplan)'
  'write(**/.env)'
  'write(**/.claude/**)'
  'write(scripts/copilot.sh)'
)

args=()
for rule in "${ALLOW[@]}"; do args+=(--allow-tool "$rule"); done
for rule in "${DENY[@]}"; do args+=(--deny-tool "$rule"); done

exec copilot --disable-builtin-mcps "${args[@]}" "$@"
