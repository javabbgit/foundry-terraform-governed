#!/usr/bin/env bash
# Copy the Foundry API key into Key Vault and into the gateway, then prove it works.
#
# Run by a human, in the secrets terminal only, after every terraform apply (each
# apply creates a new account and so a new key). Coding agents must never run it:
# both permission files deny it.
#
# Phase F2: Foundry account -> Key Vault -> smoke test.
# Phase F3: -> gateway .secrets/foundry_api_key (rewritten in place) -> restart the
# gateway container -> wait until it is healthy.
#
# The key never touches a command line, and the only file it is written to is the
# gateway's Compose secret file, which already exists, is git-ignored and is mode 600.
# It moves through a shell variable and pipes otherwise (Key Vault reads it from stdin,
# curl reads the header from a config on stdin). Output is names, HTTP codes and
# counts, never the key.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

if [[ -n "${ASCIINEMA_REC:-}" ]]; then
  echo "sync-foundry-key.sh: refusing to run inside a recording" >&2
  exit 2
fi
for tool in az jq curl terraform docker stat; do
  command -v "$tool" >/dev/null || { echo "sync-foundry-key.sh: $tool not found" >&2; exit 2; }
done

GW="${GW_DIR:-$HOME/projects/llm-gateway-governance}"
GW_CONTAINER="llm-gateway-governance-litellm-1"
gw_secret="$GW/.secrets/foundry_api_key"

# The gateway side must be prepared before anything is read (F3 manual step 3.5):
# the file exists (Compose refuses to start without it), is a regular file, mode 600,
# owned by this user and ignored by git. It is rewritten in place below: Compose
# bind-mounts the file, so replacing it (new inode) would leave the container on the old key.
[[ -f "$gw_secret" && ! -L "$gw_secret" ]] || { echo "gw-precheck=FAIL (no regular file .secrets/foundry_api_key in $GW)" >&2; exit 1; }
[[ "$(stat -c %a "$gw_secret")" == 600 && "$(stat -c %u "$gw_secret")" == "$(id -u)" ]] || { echo "gw-precheck=FAIL (mode or owner)" >&2; exit 1; }
git -C "$GW" check-ignore -q .secrets/foundry_api_key || { echo "gw-precheck=FAIL (not git-ignored)" >&2; exit 1; }
echo "gw-precheck=ok"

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
# The gateway's config.yaml names the account; a different name means the gateway would call the wrong host.
grep -qF "https://$account.openai.azure.com" "$GW/litellm/config.yaml" || { echo "gw-config=FAIL (config.yaml does not point at $account)" >&2; exit 1; }
echo "gw-config=ok"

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

# 5. The gateway sends the key the way the OpenAI client does (Authorization: Bearer),
#    not as an api-key header. Prove the v1 surface accepts that before relying on it.
#    Listing models costs nothing.
resp="$(printf 'header = "Authorization: Bearer %s"\n' "$FOUNDRY_KEY" | curl -sS --ipv4 --max-time 30 --config - \
         -o /dev/null -w '%{http_code}' "$base/models")" || true
echo "bearer http=$resp"
[[ $resp == 200 ]] || { echo "bearer=FAIL" >&2; exit 1; }

# 6. Write it into the gateway's Compose secret, in place (same inode), and compare.
inode_before="$(stat -c %i "$gw_secret")"
printf '%s' "$FOUNDRY_KEY" > "$gw_secret"
[[ "$(stat -c %i "$gw_secret")" == "$inode_before" && "$(stat -c %a "$gw_secret")" == 600 ]] || { echo "gw-write=FAIL (inode or mode changed)" >&2; exit 1; }
if [[ "$(< "$gw_secret")" == "$FOUNDRY_KEY" ]]; then
  echo "gw-write=ok inode=kept mode=600"
else
  echo "gw-write=FAIL (read-back differs)" >&2; exit 1
fi

# 7. Restart only the gateway container (its entrypoint re-reads the secret) and wait
#    until Docker reports it healthy and the liveness endpoint answers.
docker restart "$GW_CONTAINER" >/dev/null
echo "gw-restart=ok container=$GW_CONTAINER"
healthy=no
for attempt in $(seq 1 60); do
  status="$(docker ps --filter "name=^${GW_CONTAINER}\$" --format '{{.Status}}')"
  if [[ $status == *"(healthy)"* ]] && [[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:4000/health/liveliness)" == 200 ]]; then
    healthy=yes; break
  fi
  sleep 3
done
[[ $healthy == yes ]] || { echo "gw-health=FAIL (not healthy after 180 s)" >&2; exit 1; }
echo "gw-health=healthy"
echo "sync-foundry-key: done"
