#!/usr/bin/env bash
# Copy the Foundry API key into Key Vault, then prove both deployments answer.
#
# Run by a human, in the secrets terminal only, after every terraform apply (each
# apply creates a new account and so a new key). Coding agents must never run it:
# both permission files deny it.
#
# Phase F2 scope: Foundry account -> Key Vault -> smoke test. Writing the key into
# the gateway's .secrets/ and restarting the gateway are added in F3.
#
# The key never touches the disk or a command line: it moves through a shell
# variable and pipes only (Key Vault reads it from stdin, curl reads the header
# from a config on stdin). Output is names, HTTP codes and counts, never the key.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

if [[ -n "${ASCIINEMA_REC:-}" ]]; then
  echo "sync-foundry-key.sh: refusing to run inside a recording" >&2
  exit 2
fi
for tool in az jq curl terraform; do
  command -v "$tool" >/dev/null || { echo "sync-foundry-key.sh: $tool not found" >&2; exit 2; }
done

FOUNDRY_KEY=""
trap 'FOUNDRY_KEY=""; unset FOUNDRY_KEY' EXIT

out="$(terraform -chdir=infra output -json)"
rg="$(jq -r '.resource_group_name.value' <<<"$out")"
account="$(jq -r '.ai_account_name.value' <<<"$out")"
kv="$(jq -r '.key_vault_name.value' <<<"$out")"
base="$(jq -r '.openai_base_url.value' <<<"$out")"
chat="$(jq -r '.deployment_names.value.chat' <<<"$out")"
embed="$(jq -r '.deployment_names.value.embed' <<<"$out")"
for v in rg account kv base chat embed; do
  [[ -n "${!v}" && "${!v}" != "null" ]] || { echo "sync-foundry-key.sh: terraform output '$v' missing (apply first)" >&2; exit 1; }
done
echo "account=$account kv=$kv chat=$chat embed=$embed"

# 1. Read the key from the account (key1).
FOUNDRY_KEY="$(az cognitiveservices account keys list -g "$rg" -n "$account" --query key1 -o tsv)"
[[ ${#FOUNDRY_KEY} -ge 32 ]] || { echo "key-read=FAIL (empty or short)" >&2; exit 1; }
echo "key-read=ok length=${#FOUNDRY_KEY}"

# 2. Write it to Key Vault. Right after apply the role assignment and the firewall
#    rule can take a few minutes to apply, so retry on failure.
written=no
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  if printf '%s' "$FOUNDRY_KEY" | az keyvault secret set --vault-name "$kv" --name foundry-api-key \
       --file /dev/stdin --encoding utf-8 --content-type text/plain --output none 2>/dev/null; then
    written=yes; break
  fi
  echo "kv-write attempt $attempt failed, retrying in 30 s" >&2
  sleep 30
done
[[ $written == yes ]] || { echo "kv-write=FAIL" >&2; exit 1; }
echo "kv-write=ok"

# 3. Read it back and compare without printing it.
if [[ "$(az keyvault secret show --vault-name "$kv" --name foundry-api-key --query value -o tsv)" == "$FOUNDRY_KEY" ]]; then
  echo "kv-match=yes"
else
  echo "kv-match=no" >&2; exit 1
fi

# 4. Smoke test both deployments through the OpenAI-compatible v1 endpoint.
call() {  # $1 = path, $2 = JSON body; prints "<http code> <body>"
  local resp
  resp="$(printf 'header = "api-key: %s"\n' "$FOUNDRY_KEY" | curl -sS --ipv4 --max-time 60 --config - \
           -H 'Content-Type: application/json' --data "$2" -w '\n%{http_code}' "$base/$1")" || true
  printf '%s %s' "${resp##*$'\n'}" "${resp%$'\n'*}"
}
smoke() {  # $1 = label, $2 = path, $3 = body, $4 = jq summary filter
  local resp code body attempt
  for attempt in 1 2 3 4 5 6; do
    resp="$(call "$2" "$3")"
    code="${resp%% *}"; body="${resp#* }"
    [[ $code == 200 ]] && break
    echo "$1 attempt $attempt: http=$code, retrying in 20 s" >&2
    sleep 20
  done
  echo "$1 http=$code $(jq -r "$4" <<<"$body" 2>/dev/null || echo 'unparsed')"
  [[ $code == 200 ]]
}
smoke chat chat/completions \
  "{\"model\":\"$chat\",\"messages\":[{\"role\":\"user\",\"content\":\"Reply with the single word: ok\"}],\"max_completion_tokens\":512}" \
  '"model=\(.model) total_tokens=\(.usage.total_tokens)"'
smoke embed embeddings \
  "{\"model\":\"$embed\",\"input\":\"Demo Mortgage Co. synthetic smoke test\"}" \
  '"model=\(.model) dims=\(.data[0].embedding | length)"'
echo "sync-foundry-key: done"
