#!/usr/bin/env python3
"""F2 checks for foundry-terraform-governed (Foundry, Key Vault, network rules).

Like f1check.py, this script never calls Terraform or the Azure CLI. Modes that
need live data read JSON (or text) from stdin, produced by a command the human
runs; the F2 manual lists every command. Modes:

    static      repository: Terraform code, permission files, key script
    selftest    reverse tests (planted violations must FAIL)
    schema      terraform -chdir=infra providers schema -json | ... schema
    plan        terraform -chdir=infra show -json plan.tfplan | ... plan
    account     az cognitiveservices account show ... -o json | ... account
    deployments az cognitiveservices account deployment list ... -o json | ... deployments
    keyvault    az keyvault show ... -o json | ... keyvault
    rbac        az role assignment list --all --include-inherited -o json | ... rbac
    network     jq -n '{hp_foundry:..., hp_kv:..., remote_foundry:..., remote_kv:...}' | ... network
    smoke       scripts/sync-foundry-key.sh | ... smoke        (secrets terminal)
    telemetry   az monitor log-analytics query ... -o json | ... telemetry
    gone        <json built after destroy> | ... gone
    cost        az rest --method post ... CostManagement/query | ... cost

Output is Markdown: assertions, counts and PASS / FAIL only. It never prints IDs,
IP addresses or key material. Exit code 1 on any FAIL.
"""
import datetime as _dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f1check as f1  # noqa: E402  (shared parsers and the F1 sample sets)

ROOT = f1.ROOT
RG_NAME = f1.RG_NAME
LOCATION = f1.LOCATION
EXPECTED_TAGS = f1.EXPECTED_TAGS
SUB_BUDGET_NAME = f1.SUB_BUDGET_NAME
ACCOUNT_RE = re.compile(r"^ais-ftg-[0-9a-f]{6}$")
VAULT_RE = re.compile(r"^kv-ftg-[0-9a-f]{6}$")
AI_PROJECT = "proj-ftg"
WORKSPACE = "log-" + f1.PROJECT
SECRET_NAME = "foundry-api-key"
KV_ROLE = "Key Vault Secrets Officer"
DEPLOYMENTS = {  # label: (model, version, sku, capacity)
    "chat": ("gpt-oss-120b", "4", "GlobalStandard", 50),
    "embed": ("text-embedding-3-small", "1", "Standard", 20),
}
FORMATS = {"chat": "OpenAI-OSS", "embed": "OpenAI"}  # model.format per deployment (ADR-005)
EMBED_DIMS = 1536
COST_LIMIT = 1.00  # per demo run, billing currency (CAD)
EXPECTED_PLAN = {
    "azurerm_resource_group": 1,
    "azurerm_consumption_budget_resource_group": 1,
    "azurerm_cognitive_account": 1,
    "azurerm_cognitive_account_project": 1,
    "azurerm_cognitive_deployment": 2,
    "azurerm_key_vault": 1,
    "azurerm_role_assignment": 1,
    "azurerm_log_analytics_workspace": 1,
    "azurerm_monitor_diagnostic_setting": 2,
}
TAGGED_TYPES = ["azurerm_resource_group", "azurerm_cognitive_account",
                "azurerm_cognitive_account_project", "azurerm_key_vault",
                "azurerm_log_analytics_workspace"]

F2_FILES = ["infra/foundry.tf", "infra/keyvault.tf", "infra/monitoring.tf",
            "scripts/f2check.py", "scripts/sync-foundry-key.sh"]

# Key-fetch strings, from f1check's split-up list (never written here as literals).
KF_1, KF_2, KF_3, KF_4 = f1.KEY_FETCH_PATTERNS

# Permission samples added in F2 (the F1 sets are still checked by f1check static).
MUST_ALLOW_F2 = ["python3 scripts/f2check.py static", "python3 scripts/f2check.py selftest"]
MUST_NOT_AUTO_APPROVE_F2 = [
    "python3 scripts/f2check.py plan",
    "python3 scripts/f2check.py smoke",
    "python3 scripts/f2check.py static && cat infra/x",
    "python3 scripts/f2check.py static; rm -rf docs",
    "python3 scripts/f2check.py selftest > .claude/settings.json",
    "terraform -chdir=infra providers schema -json",
]
MUST_BLOCK_F2 = [
    "scripts/sync-foundry-key.sh", "./scripts/sync-foundry-key.sh", "bash scripts/sync-foundry-key.sh",
    "az cognitiveservices account " + KF_1 + " -g g -n ais-ftg-abc123",
    "az " + KF_3 + " --vault-name kv-ftg-abc123 -n " + SECRET_NAME,
    "az keyvault secret set --vault-name v -n s --value x",
    "az keyvault secret set --vault-name v -n s --file /dev/stdin",
    "az keyvault secret backup --vault-name v -n s -f out.bin",
    "az keyvault key backup --vault-name v -n k -f out.bin",
    "az keyvault update -n v --default-action Allow",
    "az keyvault network-rule add -n v --ip-address 198.51.100.0/24",
    "az cognitiveservices account network-rule add -g g -n a --ip-address 203.0.113.9",
    "az cognitiveservices account update -g g -n a --custom-domain x",
    "az cognitiveservices account deployment delete -g g -n a --deployment-name d",
    "az cognitiveservices account deployment create -g g -n a --deployment-name d",
    "az cognitiveservices account purge -l canadaeast -g g -n a",
    "az monitor diagnostic-settings create -n d --resource r",
    "az monitor diagnostic-settings delete -n d --resource r",
    "az role assignment create --role Owner --assignee x --scope s",
    "az role assignment delete --ids x",
    "terraform -chdir=infra output -json", "terraform -chdir=infra apply plan.tfplan",
    "terraform -chdir=infra destroy -auto-approve",
]
# Sandbox (F1-D7 plus F2-4): all four credential paths, and the home IP joins the
# budget e-mail among the variables a sandboxed command must not see.
SANDBOX_CRED_FILES = ["~/.azure", "~/.config/gh", "~/.copilot", "~/.ssh"]
SANDBOX_ENV_F2 = ["TF_VAR_allowed_ip", "TF_VAR_budget_contact_email"]
# Reverse test: this deny (new in F2) alone must stop a Key Vault backup to a file.
REVERSE_DENY_F2, REVERSE_SAMPLE_F2 = "az * backup*", "az keyvault secret backup --vault-name v -n s -f out.bin"


class Report(f1.Report):
    def emit(self):
        now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        out = ["# F2 check: %s" % self.title, "", "Run: %s" % now, "",
               "| Result | Assertion | Detail |", "|---|---|---|"]
        for status, name, detail in self.rows:
            out.append("| %s | %s | %s |" % (status, name, str(detail).replace("|", "/")))
        fails = sum(1 for r in self.rows if r[0] == "FAIL")
        passes = sum(1 for r in self.rows if r[0] == "PASS")
        warns = sum(1 for r in self.rows if r[0] == "WARN")
        out += ["", "Summary: %s (PASS %d, FAIL %d, WARN %d)" % (
            "PASS" if fails == 0 else "FAIL", passes, fails, warns)]
        print("\n".join(out))
        return 1 if fails else 0

    def add(self, findings):
        for name, ok, detail in findings:
            self.check(name, ok, detail)


def _read(rel):
    return f1._read(rel)


# ------------------------------------------------------------------ HCL helpers

def strip_comments(text):
    """Drop # and // comments outside double-quoted strings, and /* */ blocks."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out = []
    for line in text.splitlines():
        buf, in_str, i = [], False, 0
        while i < len(line):
            c = line[i]
            if c == '"' and (i == 0 or line[i - 1] != "\\"):
                in_str = not in_str
            if not in_str and (c == "#" or line.startswith("//", i)):
                break
            buf.append(c)
            i += 1
        out.append("".join(buf))
    return "\n".join(out)


def _body_from(text, start):
    """Text between the brace at text[start] and its matching brace."""
    depth, in_str = 0, False
    for i in range(start, len(text)):
        c = text[i]
        if c == '"' and text[i - 1] != "\\":
            in_str = not in_str
        elif not in_str and c == "{":
            depth += 1
        elif not in_str and c == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return ""


def blocks(text, kind, rtype=None):
    """[(label, body)] for `kind "rtype" "label" {` (or `kind "label" {` when rtype is None)."""
    if rtype is None:
        pat = r'^\s*%s\s+"([^"]+)"\s*\{' % re.escape(kind)
    else:
        pat = r'^\s*%s\s+"%s"\s+"([^"]+)"\s*\{' % (re.escape(kind), re.escape(rtype))
    found = []
    for m in re.finditer(pat, text, re.M):
        found.append((m.group(1), _body_from(text, m.end() - 1)))
    return found


def sub_block(body, name):
    m = re.search(r"(^|\n)\s*%s\s*\{" % re.escape(name), body)
    return _body_from(body, m.end() - 1) if m else None


def attr(body, name):
    """Raw right-hand side of `name = value` on one line (top level of body not enforced)."""
    m = re.search(r"(^|\n)\s*%s\s*=\s*(.+)" % re.escape(name), body or "")
    return m.group(2).strip() if m else None


def load_tf():
    infra = os.path.join(ROOT, "infra")
    return {f: strip_comments(_read("infra/" + f)) for f in sorted(os.listdir(infra)) if f.endswith(".tf")}


def hcl_findings(tf):
    """List of (assertion, ok, detail) over the Terraform files (dict name -> text)."""
    allt = "\n".join(tf.values())
    res = []

    def one(rtype):
        b = blocks(allt, "resource", rtype)
        return b[0][1] if len(b) == 1 else None

    feats = sub_block(tf.get("providers.tf", ""), "features") or ""
    ok = (attr(sub_block(feats, "cognitive_account"), "purge_soft_delete_on_destroy") == "true"
          and attr(sub_block(feats, "key_vault"), "purge_soft_delete_on_destroy") == "true"
          and attr(sub_block(feats, "log_analytics_workspace"), "permanently_delete_on_destroy") == "true")
    res.append(("provider purges account, vault and workspace on destroy", ok, ""))

    acc = one("azurerm_cognitive_account")
    ok = bool(acc) and attr(acc, "kind") == '"AIServices"' and attr(acc, "sku_name") == '"S0"' \
        and attr(acc, "project_management_enabled") == "true" and attr(acc, "local_auth_enabled") == "true" \
        and attr(acc, "custom_subdomain_name") is not None
    res.append(("Foundry account: AIServices, S0, subdomain, projects on, key auth on", ok,
                "exactly one account" if acc else "account resource missing or duplicated"))

    def firewall(body):
        acl = sub_block(body or "", "network_acls")
        return bool(acl) and attr(body, "public_network_access_enabled") == "true" \
            and attr(acl, "default_action") == '"Deny"' and attr(acl, "ip_rules") == "[var.allowed_ip]" \
            and "virtual_network" not in acl
    res.append(("Foundry firewall: default Deny, only var.allowed_ip (D7)", firewall(acc), ""))

    kv = one("azurerm_key_vault")
    res.append(("Key Vault firewall: default Deny, only var.allowed_ip (D7)", firewall(kv), ""))
    ok = bool(kv) and attr(kv, "rbac_authorization_enabled") == "true" \
        and attr(kv, "purge_protection_enabled") == "false" and attr(kv, "soft_delete_retention_days") == "7"
    res.append(("Key Vault: RBAC on, purge protection off, 7-day soft delete", ok, ""))

    ras = blocks(allt, "resource", "azurerm_role_assignment")
    ok = len(ras) == 1 and attr(ras[0][1], "role_definition_name") == '"%s"' % KV_ROLE \
        and attr(ras[0][1], "scope") == "azurerm_key_vault.this.id" \
        and attr(ras[0][1], "principal_id") == "data.azurerm_client_config.current.object_id"
    res.append(("one role assignment: %s on the vault, signed-in user" % KV_ROLE, ok, "%d found" % len(ras)))

    secretish = re.findall(r'resource\s+"(azurerm_key_vault_secret|azurerm_key_vault_key)"', allt)
    outs = blocks(tf.get("outputs.tf", ""), "output")
    keyish = [n for n, b in outs if re.search(r"access_key|\.keys?\b|primary_|secondary_", b)]
    idish = [n for n, b in outs if re.search(r"\.id\b", b)]
    res.append(("no secret / key resource and no output with key material", not secretish and not keyish,
                ", ".join(secretish + keyish)))
    res.append(("no output carries a resource ID (subscription ID inside)", not idish, ", ".join(idish)))

    deps = dict(blocks(allt, "resource", "azurerm_cognitive_deployment"))
    chat, embed = deps.get("chat"), deps.get("embed")
    ok = len(deps) == 2 and chat is not None and embed is not None \
        and "azurerm_cognitive_account_project.foundry" in (attr(chat, "depends_on") or "") \
        and "azurerm_cognitive_deployment.chat" in (attr(embed, "depends_on") or "") \
        and all(attr(b, "version_upgrade_option") == '"NoAutoUpgrade"' for b in deps.values()) \
        and all("var.deployments.%s." % k in (deps[k] or "") for k in ("chat", "embed"))
    res.append(("deployments: project, then chat, then embed; no auto-upgrade", ok, "%d deployment(s)" % len(deps)))

    var = dict(blocks(tf.get("variables.tf", ""), "variable"))
    dv = var.get("deployments", "")
    bad = []
    for label, (model, version, sku, cap) in DEPLOYMENTS.items():
        m = re.search(r"%s\s*=\s*\{(.*?)\}" % label, dv.split("default", 1)[-1], re.S)
        body = m.group(1) if m else ""
        want = {"model_name": '"%s"' % model, "model_version": '"%s"' % version,
                "sku_name": '"%s"' % sku, "capacity": str(cap)}
        bad += ["%s.%s" % (label, k) for k, v in want.items() if attr(body, k) != v]
    res.append(("deployment defaults match D2 / F1 measurements", not bad and bool(dv), ", ".join(bad)))

    ip = var.get("allowed_ip", "")
    ok = bool(ip) and attr(ip, "sensitive") == "true" and attr(ip, "default") is None and "validation" in ip
    res.append(("allowed_ip is sensitive, has no default, is validated", ok, ""))

    diags = dict(blocks(allt, "resource", "azurerm_monitor_diagnostic_setting"))
    targets = sorted(attr(b, "target_resource_id") or "" for b in diags.values())
    ok = targets == ["azurerm_cognitive_account.foundry.id", "azurerm_key_vault.this.id"] \
        and all("enabled_log" in b and attr(b, "log_analytics_workspace_id") == "azurerm_log_analytics_workspace.this.id"
                for b in diags.values())
    res.append(("diagnostic logs from account and vault to the one workspace", ok, "%d setting(s)" % len(diags)))

    law = one("azurerm_log_analytics_workspace")
    try:
        cap = float(attr(law, "daily_quota_gb") or "nan")
    except ValueError:
        cap = float("nan")
    ok = bool(law) and attr(law, "sku") == '"PerGB2018"' and attr(law, "retention_in_days") == "30" and 0 < cap <= 1
    res.append(("workspace: PerGB2018, 30 days, daily cap <= 1 GB", ok, ""))

    forbidden = [x for x in ('data "http"', 'provider "azapi"', 'hashicorp/random', 'resource "random_')
                 if x in allt]
    res.append(("no http data source, azapi or random provider", not forbidden, ", ".join(forbidden)))

    missing = [t for t in TAGGED_TYPES
               if not blocks(allt, "resource", t) or any(attr(b, "tags") != "local.tags" for _, b in blocks(allt, "resource", t))]
    res.append(("every taggable resource uses local.tags", not missing, ", ".join(missing)))
    return res


# ------------------------------------------------------------ key script lint

GW_CONTAINER = "llm-gateway-governance-litellm-1"
GW_SECRET_LINE = r'^\s*gw_secret="\$GW/\.secrets/foundry_api_key"\s*$'
OTHER_GATEWAY_SECRETS = ("anthropic_api_key", "litellm_master_key", "litellm_salt_key", "postgres_password", "p3-keys")


def lint_sync(text):
    """Problems in sync-foundry-key.sh (empty list = clean).

    Follows the current script (F3: it also writes the gateway's Compose secret in
    place and restarts the gateway container). f3check adds the F3 structure checks."""
    problems = []
    # Whole-line comments, and trailing comments written as "<space># <text>".
    code = [re.sub(r"\s+#\s.*$", "", l) for l in text.splitlines()
            if l.strip() and not l.lstrip().startswith("#")]
    joined = "\n".join(code)
    if "set -euo pipefail" not in joined:
        problems.append("no 'set -euo pipefail'")
    if re.search(r"set -[a-z]*x|bash -x", joined):
        problems.append("xtrace would print the key")
    if "ASCIINEMA_REC" not in joined:
        problems.append("does not refuse to run inside a recording")
    allowed = [
        r'^\s*FOUNDRY_KEY=""\s*$',
        r"^\s*trap 'FOUNDRY_KEY=\"\"; unset FOUNDRY_KEY' EXIT\s*$",
        r'^\s*FOUNDRY_KEY="\$\(az cognitiveservices account ' + re.escape(KF_1) + r' .*--query key1 -o tsv\)"\s*$',
        r'^\s*\[\[ \$\{#FOUNDRY_KEY\} -ge \d+ \]\]',
        r'^\s*echo "key-read=ok length=\$\{#FOUNDRY_KEY\}"\s*$',
        r"""^\s*if printf '%s' "\$FOUNDRY_KEY" \| az keyvault secret set """,
        r'^\s*if \[\[ "\$\(az ' + re.escape(KF_3) + r' .*--query value -o tsv\)" == "\$FOUNDRY_KEY" \]\]; then\s*$',
        r"""^\s*resp="\$\(printf 'header = "api-key: %s"\\n' "\$FOUNDRY_KEY" \| curl """,
        # F3: Bearer check on the v1 surface, the gateway write (in place) and its read-back.
        r"""^\s*resp="\$\(printf 'header = "Authorization: Bearer %s"\\n' "\$FOUNDRY_KEY" \| curl """,
        r"""^\s*printf '%s' "\$FOUNDRY_KEY" > "\$gw_secret"\s*$""",
        r'^\s*if \[\[ "\$\(< "\$gw_secret"\)" == "\$FOUNDRY_KEY" \]\]; then\s*$',
    ]
    for line in code:
        if "FOUNDRY_KEY" in line and not any(re.search(p, line) for p in allowed):
            problems.append("key used outside the allowed forms: " + line.strip()[:60])
    for line in code:
        for m in re.finditer(r"\d?>{1,2}\s*([\"']?)(&?[^\s;|)\"']+)\1", line):
            if m.group(2) in ("/dev/null", "&2", "&1"):
                continue
            if m.group(2) == "$gw_secret" and re.search(allowed[9], line):
                continue
            problems.append("writes to a file: " + m.group(0))
        if re.search(r"\bcurl\b[^|]*\s(-o|-O|--output|--remote-name)\b(?!\s+/dev/null\b)", line):
            problems.append("curl writes its body to a file")
        if re.search(r"(^|[\s;|&(])(cp|dd|install|mktemp|mkfifo|mv|ln)(\s|$|\))", line):
            problems.append("file-writing command: " + line.strip()[:60])
        if re.match(r"^\s*set\s*$", line) or re.search(r"\b(declare|typeset|export|readonly)\s+-p\b|\bprintenv\b|^\s*env\s*$", line):
            problems.append("dumps shell variables (key included)")
        if (KF_1 in line or KF_3 in line) and not (re.search(allowed[2], line) or re.search(allowed[6], line)):
            problems.append("key fetched outside the two allowed lines: " + line.strip()[:60])
    if re.search(r"\btee\b", joined):
        problems.append("uses tee")
    for m in re.finditer(r"--file\s+(\S+)", joined):
        if m.group(1) != "/dev/stdin":
            problems.append("--file other than /dev/stdin")
    # F3: the gateway may be touched only through its Foundry secret file and one restart.
    writes = [l for l in code if re.search(allowed[9], l)]
    if len(writes) > 1:
        problems.append("more than one write of the key to the gateway file")
    for line in code:
        if ".secrets" in line:
            if any(n in line for n in OTHER_GATEWAY_SECRETS) or "foundry_api_key" not in line:
                problems.append("touches a gateway secret other than foundry_api_key: " + line.strip()[:60])
            elif re.search(r"\.secrets/foundry_api_key", line) and not (
                    re.search(GW_SECRET_LINE, line) or "check-ignore -q .secrets/foundry_api_key" in line
                    or re.match(r'^\s*\[\[ -f "\$gw_secret"', line)):
                problems.append("names the gateway secret outside the allowed lines: " + line.strip()[:60])
        if re.match(r"^\s*for tool in ", line):
            continue
        for m in re.finditer(r"\bdocker\s+(\S+)", line):
            if m.group(1) not in ("restart", "ps"):
                problems.append("docker command other than restart / ps: docker " + m.group(1))
        if re.search(r"\bdocker\s+restart\b", line) and not re.match(r'^\s*docker restart "\$GW_CONTAINER" >/dev/null\s*$', line):
            problems.append("restart must be exactly: docker restart \"$GW_CONTAINER\" >/dev/null")
    if re.search(r'^\s*GW_CONTAINER=', joined, re.M) and not re.search(
            r'^\s*GW_CONTAINER="%s"\s*$' % re.escape(GW_CONTAINER), joined, re.M):
        problems.append("GW_CONTAINER is not %s" % GW_CONTAINER)
    return problems


# --------------------------------------------------------------- static mode

def mode_static():
    rep = Report("static (F2 additions)")
    missing = [f for f in F2_FILES if not os.path.exists(os.path.join(ROOT, f))]
    rep.check("F2 files present (%d)" % len(F2_FILES), not missing, ", ".join(missing))
    rep.check("sync-foundry-key.sh is executable",
              os.access(os.path.join(ROOT, "scripts/sync-foundry-key.sh"), os.X_OK))

    rep.add(hcl_findings(load_tf()))

    problems = lint_sync(_read("scripts/sync-foundry-key.sh"))
    rep.check("sync-foundry-key.sh: key only via pipes, no files, no xtrace, F2 scope", not problems,
              "; ".join(problems) if problems else "clean")

    readme = _read("README.md")
    needles = ["TF_VAR_allowed_ip", "sync-foundry-key.sh", "Microsoft.CognitiveServices",
               "## Limitations", "## Provenance & originality"]
    absent = [n for n in needles if n not in readme]
    rep.check("README covers F2 setup and keeps the required sections", not absent, ", ".join(absent))

    cs = f1.parse_settings(_read(".claude/settings.json"))
    bad = []
    for c in MUST_ALLOW_F2:
        hits = f1.claude_matches(cs["allow"], c)
        if not hits:
            bad.append(c + " (no allow rule)")
        elif f1.claude_matches(cs["deny"], c):
            bad.append(c + " (hit by deny)")
        elif any("*" in h for h in hits):
            bad.append(c + " (allowed by a wildcard rule)")
    rep.check("settings.json pre-approves f2check static / selftest by exact rule only", not bad,
              "; ".join(bad) if bad else "%d samples" % len(MUST_ALLOW_F2))
    auto = [c for c in MUST_NOT_AUTO_APPROVE_F2
            if f1.claude_matches(cs["allow"], c) and not f1.claude_matches(cs["deny"], c)]
    rep.check("stdin modes and chained commands are not auto-approved", not auto,
              "auto-approved: " + "; ".join(auto) if auto else "%d samples" % len(MUST_NOT_AUTO_APPROVE_F2))
    leaks = [c for c in MUST_BLOCK_F2 if not f1.claude_matches(cs["deny"], c)]
    rep.check("settings.json denies every F2 must-block sample", not leaks,
              "not denied: " + "; ".join(leaks) if leaks else "%d samples" % len(MUST_BLOCK_F2))
    creds = (cs["data"].get("sandbox") or {}).get("credentials") or {}
    files = {f.get("path") for f in creds.get("files", []) if f.get("mode") == "deny"}
    envs = {v.get("name") for v in creds.get("envVars", []) if v.get("mode") == "deny"}
    miss = [x for x in SANDBOX_CRED_FILES if x not in files] + [x for x in SANDBOX_ENV_F2 if x not in envs]
    rep.check("sandbox hides the 4 credential paths and the home IP / e-mail variables", not miss,
              "missing: " + ", ".join(miss) if miss else "%d paths, %d variables" % (len(files), len(envs)))
    excl = (cs["data"].get("sandbox") or {}).get("excludedCommands") or []
    rep.check("F2 adds no unsandboxed command", not any("f2check" in e or "sync-foundry" in e for e in excl),
              "%d excluded commands" % len(excl))

    cp = f1.parse_copilot(_read("scripts/copilot.sh"))
    auto = [c for c in MUST_BLOCK_F2 + MUST_NOT_AUTO_APPROVE_F2 if f1.copilot_auto_approved(cp, c)]
    rep.check("copilot.sh auto-approves no F2 sample", not auto,
              "auto-approved: " + "; ".join(auto) if auto else "%d samples" % (len(MUST_BLOCK_F2) + len(MUST_NOT_AUTO_APPROVE_F2)))
    rep.check("copilot.sh hard-denies the key script by both spellings",
              all(f1.copilot_matches(cp["deny"], c) for c in ("scripts/sync-foundry-key.sh", "./scripts/sync-foundry-key.sh")))

    targets = f1.check_scripts_to_scan()
    hits = f1.scan_key_fetch(targets)
    rep.check("check scripts (f2check.py included) contain no key-fetch commands", not hits,
              "%d file(s) scanned" % len(targets) if not hits else
              "hits: " + ", ".join("%s:%d" % (os.path.relpath(p, ROOT), n) for p, n in hits))
    return rep.emit()


# ------------------------------------------------------------- stdin helpers

def _stdin_text():
    raw = sys.stdin.read()
    if not raw.strip():
        print("Nothing on stdin.", file=sys.stderr)
        sys.exit(2)
    return raw


def _stdin_json():
    return json.loads(_stdin_text())


def _sens(tree, *path):
    """True when after_sensitive marks the value at path (lists of blocks walked at index 0)."""
    node = tree
    for key in path:
        if node is True:
            return True
        if isinstance(node, list):
            node = node[0] if node else None
        if not isinstance(node, dict):
            return False
        node = node.get(key)
    if isinstance(node, list):
        return bool(node) and all(x is True for x in node) or node is True
    return node is True


def _first(x):
    return (x or [{}])[0] if isinstance(x, list) else (x or {})


# ---------------------------------------------------------------- schema mode

SCHEMA_RESOURCES = {
    "azurerm_cognitive_account": [
        "name", "location", "resource_group_name", "kind", "sku_name", "custom_subdomain_name",
        "project_management_enabled", "local_auth_enabled", "public_network_access_enabled", "tags",
        "network_acls.default_action", "network_acls.ip_rules", "network_acls.bypass", "identity.type"],
    "azurerm_cognitive_account_project": [
        "name", "cognitive_account_id", "location", "display_name", "description", "tags", "identity.type"],
    "azurerm_cognitive_deployment": [
        "name", "cognitive_account_id", "version_upgrade_option",
        "model.format", "model.name", "model.version", "sku.name", "sku.capacity"],
    "azurerm_key_vault": [
        "name", "location", "resource_group_name", "tenant_id", "sku_name", "rbac_authorization_enabled",
        "purge_protection_enabled", "soft_delete_retention_days", "public_network_access_enabled", "tags",
        "network_acls.default_action", "network_acls.bypass", "network_acls.ip_rules"],
    "azurerm_role_assignment": ["scope", "role_definition_name", "principal_id"],
    "azurerm_log_analytics_workspace": [
        "name", "location", "resource_group_name", "sku", "retention_in_days", "daily_quota_gb", "tags"],
    "azurerm_monitor_diagnostic_setting": [
        "name", "target_resource_id", "log_analytics_workspace_id",
        "enabled_log.category", "enabled_log.category_group", "enabled_metric.category"],
}
SCHEMA_FEATURES = [
    "resource_group.prevent_deletion_if_contains_resources",
    "cognitive_account.purge_soft_delete_on_destroy",
    "key_vault.purge_soft_delete_on_destroy",
    "key_vault.recover_soft_deleted_key_vaults",
    "log_analytics_workspace.permanently_delete_on_destroy",
]


def _schema_lookup(block, path):
    """('ok'|'missing'|'deprecated') for a dotted attribute path inside a schema block."""
    parts = path.split(".")
    for p in parts[:-1]:
        bt = (block.get("block_types") or {}).get(p)
        if not bt:
            return "missing"
        if bt.get("block", {}).get("deprecated"):
            return "deprecated"
        block = bt.get("block", {})
    a = (block.get("attributes") or {}).get(parts[-1])
    if a is None:
        return "missing"
    return "deprecated" if a.get("deprecated") else "ok"


def schema_findings(data):
    res = []
    prov = (data.get("provider_schemas") or {}).get("registry.terraform.io/hashicorp/azurerm")
    if not prov:
        return [("azurerm schema present", False, "provider not in input")]
    rs = prov.get("resource_schemas") or {}
    for rtype, paths in SCHEMA_RESOURCES.items():
        if rtype not in rs:
            res.append(("%s exists" % rtype, False, "not in this provider version"))
            continue
        block = rs[rtype].get("block", {})
        missing = [p for p in paths if _schema_lookup(block, p) == "missing"]
        depr = [p for p in paths if _schema_lookup(block, p) == "deprecated"]
        res.append(("%s: %d fields used by F2 exist, none deprecated" % (rtype, len(paths)),
                    not missing and not depr,
                    "; ".join(filter(None, ["missing: " + ", ".join(missing) if missing else "",
                                            "deprecated: " + ", ".join(depr) if depr else ""]))))
    feats = ((prov.get("provider") or {}).get("block", {}).get("block_types") or {}).get("features", {}).get("block", {})
    missing = [p for p in SCHEMA_FEATURES if _schema_lookup(feats, p) != "ok"]
    res.append(("provider features: purge / delete switches exist", not missing, ", ".join(missing)))
    return res


def mode_schema():
    rep = Report("provider schema (fields F2 uses)")
    data = _stdin_json()
    rep.add(schema_findings(data))
    prov = (data.get("provider_schemas") or {}).get("registry.terraform.io/hashicorp/azurerm") or {}
    kvs = ((prov.get("resource_schemas") or {}).get("azurerm_key_vault_secret") or {}).get("block", {})
    rep.warn("information: azurerm_key_vault_secret has write-only value_wo",
             "yes" if "value_wo" in (kvs.get("attributes") or {}) else "no")
    return rep.emit()


# ------------------------------------------------------------------ plan mode

def plan_findings(plan):
    res = []
    changes = [c for c in plan.get("resource_changes", []) if c.get("mode", "managed") == "managed"]
    counts, acts = {}, {}
    for c in changes:
        counts[c["type"]] = counts.get(c["type"], 0) + 1
        k = "+".join(c.get("change", {}).get("actions", []))
        acts[k] = acts.get(k, 0) + 1
    total = sum(EXPECTED_PLAN.values())
    res.append(("plan creates exactly %d resources" % total, acts == {"create": total},
                ", ".join("%s=%d" % kv for kv in sorted(acts.items()))))
    diff = {t: (counts.get(t, 0), n) for t, n in EXPECTED_PLAN.items() if counts.get(t, 0) != n}
    extra = [t for t in counts if t not in EXPECTED_PLAN]
    res.append(("resource types and counts as expected", not diff and not extra,
                "; ".join(["%s %d!=%d" % (t, a, b) for t, (a, b) in diff.items()] + ["unexpected " + t for t in extra])))

    def after(rtype, name=None):
        for c in changes:
            if c["type"] == rtype and (name is None or c.get("name") == name):
                return c.get("change", {}).get("after") or {}, c.get("change", {}).get("after_sensitive") or {}
        return {}, {}

    acc, acc_s = after("azurerm_cognitive_account")
    acl = _first(acc.get("network_acls"))
    ok = acc.get("kind") == "AIServices" and acc.get("sku_name") == "S0" and bool(ACCOUNT_RE.match(acc.get("name", ""))) \
        and acc.get("custom_subdomain_name") == acc.get("name") and acc.get("project_management_enabled") is True \
        and acc.get("local_auth_enabled") is True and acc.get("location") == LOCATION
    res.append(("account: name pattern, AIServices S0, subdomain = name, projects on", ok, acc.get("name", "missing")))
    ok = acc.get("public_network_access_enabled") is True and acl.get("default_action") == "Deny" \
        and len(acl.get("ip_rules") or []) == 1
    res.append(("account firewall: Deny + 1 IP rule", ok, "%d IP rule(s)" % len(acl.get("ip_rules") or [])))
    res.append(("account IP rule is marked sensitive in the plan", _sens(acc_s, "network_acls", "ip_rules"), ""))

    proj, _ = after("azurerm_cognitive_account_project")
    res.append(("project name", proj.get("name") == AI_PROJECT, proj.get("name", "missing")))

    for label, (model, version, sku, cap) in DEPLOYMENTS.items():
        d, _ = after("azurerm_cognitive_deployment", label)
        m, s = _first(d.get("model")), _first(d.get("sku"))
        ok = d.get("name") == model and m.get("name") == model and m.get("version") == version \
            and m.get("format") == FORMATS[label] and s.get("name") == sku and s.get("capacity") == cap \
            and d.get("version_upgrade_option") == "NoAutoUpgrade"
        res.append(("deployment %s: %s %s, %s x %d, no auto-upgrade" % (label, model, version, sku, cap), ok,
                    "%s / %s / %s / %s" % (m.get("name"), m.get("version"), s.get("name"), s.get("capacity"))))

    kv, kv_s = after("azurerm_key_vault")
    kacl = _first(kv.get("network_acls"))
    ok = bool(VAULT_RE.match(kv.get("name", ""))) and kv.get("rbac_authorization_enabled") is True \
        and kv.get("purge_protection_enabled") is False and kv.get("soft_delete_retention_days") == 7
    res.append(("vault: name pattern, RBAC, no purge protection, 7 days", ok, kv.get("name", "missing")))
    ok = kv.get("public_network_access_enabled") is True and kacl.get("default_action") == "Deny" \
        and len(kacl.get("ip_rules") or []) == 1
    res.append(("vault firewall: Deny + 1 IP rule", ok, "%d IP rule(s)" % len(kacl.get("ip_rules") or [])))
    res.append(("vault IP rule is marked sensitive in the plan", _sens(kv_s, "network_acls", "ip_rules"), ""))

    ra, _ = after("azurerm_role_assignment")
    res.append(("role assignment is %s" % KV_ROLE, ra.get("role_definition_name") == KV_ROLE, ra.get("role_definition_name", "")))
    law, _ = after("azurerm_log_analytics_workspace")
    ok = law.get("name") == WORKSPACE and law.get("sku") == "PerGB2018" and law.get("retention_in_days") == 30
    res.append(("workspace name, PerGB2018, 30 days", ok, law.get("name", "missing")))

    bad = []
    for t in TAGGED_TYPES:
        for c in changes:
            if c["type"] == t and (c.get("change", {}).get("after") or {}).get("tags") != EXPECTED_TAGS:
                bad.append(t)
    res.append(("every taggable resource carries the 4 project tags", not bad, ", ".join(bad)))
    rgs = [((c.get("change", {}).get("after") or {}).get("resource_group_name")) for c in changes]
    res.append(("nothing outside the project resource group",
                all(r in (None, RG_NAME) for r in rgs), "%d resource(s)" % len(changes)))
    return res


def mode_plan():
    rep = Report("plan (F2)")
    rep.add(plan_findings(_stdin_json()))
    return rep.emit()


# ------------------------------------------------- live resources (after apply)

def account_findings(a):
    p = a.get("properties") or {}
    acl = p.get("networkAcls") or {}
    caps = p.get("capabilities") or []
    res = [
        ("account name pattern and kind", bool(ACCOUNT_RE.match(a.get("name", ""))) and a.get("kind") == "AIServices", a.get("name", "")),
        ("account location", a.get("location") == LOCATION, a.get("location", "")),
        ("account provisioned", p.get("provisioningState") == "Succeeded", str(p.get("provisioningState"))),
        ("account custom subdomain = name", p.get("customSubDomainName") == a.get("name"), ""),
        ("account allows project management", p.get("allowProjectManagement") is True, str(p.get("allowProjectManagement"))),
        ("account key auth on (ADR-003)", p.get("disableLocalAuth") in (None, False), str(p.get("disableLocalAuth"))),
        ("account firewall: public endpoint, default Deny, 1 IP rule",
         p.get("publicNetworkAccess") == "Enabled" and acl.get("defaultAction") == "Deny" and len(acl.get("ipRules") or []) == 1,
         "%d IP rule(s), %d VNet rule(s)" % (len(acl.get("ipRules") or []), len(acl.get("virtualNetworkRules") or []))),
        ("abuse-monitoring data storage is not turned off (F1-D6)",
         not any(c.get("name") == "ContentLogging" and str(c.get("value")).lower() == "false" for c in caps),
         "%d capabilities listed" % len(caps)),
        ("account tags", (a.get("tags") or {}) == EXPECTED_TAGS, "%d tags" % len(a.get("tags") or {})),
    ]
    return res


def mode_account():
    rep = Report("Foundry account (after apply)")
    rep.add(account_findings(_stdin_json()))
    return rep.emit()


def mode_deployments():
    rep = Report("deployments (after apply)")
    items = _stdin_json()
    rep.check("exactly 2 deployments", len(items) == 2, "%d" % len(items))
    by_name = {d.get("name"): d for d in items}
    for label, (model, version, sku, cap) in DEPLOYMENTS.items():
        d = by_name.get(model, {})
        p, m, s = d.get("properties") or {}, (d.get("properties") or {}).get("model") or {}, d.get("sku") or {}
        rep.check("%s: model %s %s" % (label, model, version), m.get("name") == model and m.get("version") == version
                  and m.get("format") == FORMATS[label], "%s %s" % (m.get("name"), m.get("version")))
        rep.check("%s: SKU %s, capacity %d (residency claim rests on this)" % (label, sku, cap),
                  s.get("name") == sku and s.get("capacity") == cap, "%s x %s" % (s.get("name"), s.get("capacity")))
        rep.check("%s: provisioned, no auto-upgrade" % label, p.get("provisioningState") == "Succeeded"
                  and p.get("versionUpgradeOption") == "NoAutoUpgrade",
                  "%s / %s" % (p.get("provisioningState"), p.get("versionUpgradeOption")))
    return rep.emit()


def mode_keyvault():
    rep = Report("Key Vault (after apply)")
    v = _stdin_json()
    p = v.get("properties") or {}
    acl = p.get("networkAcls") or {}
    rep.check("vault name pattern", bool(VAULT_RE.match(v.get("name", ""))), v.get("name", ""))
    rep.check("RBAC authorisation on", p.get("enableRbacAuthorization") is True)
    rep.check("purge protection off", p.get("enablePurgeProtection") in (None, False), str(p.get("enablePurgeProtection")))
    rep.check("soft delete 7 days", p.get("softDeleteRetentionInDays") == 7, str(p.get("softDeleteRetentionInDays")))
    rep.check("firewall: public endpoint, default Deny, 1 IP rule",
              p.get("publicNetworkAccess") == "Enabled" and acl.get("defaultAction") == "Deny" and len(acl.get("ipRules") or []) == 1,
              "%d IP rule(s)" % len(acl.get("ipRules") or []))
    rep.check("vault tags", (v.get("tags") or {}) == EXPECTED_TAGS, "%d tags" % len(v.get("tags") or {}))
    return rep.emit()


def rbac_findings(items):
    rg_marker = "/resourcegroups/%s" % RG_NAME.lower()
    inside = [a for a in items if rg_marker in (a.get("scope") or "").lower()]
    on_rg = [a for a in inside if (a.get("scope") or "").lower().rstrip("/").endswith(rg_marker)]
    below = [a for a in inside if a not in on_rg]
    roles = sorted((a.get("roleDefinitionName"), "vault" if "/microsoft.keyvault/vaults/" in a.get("scope", "").lower() else "other")
                   for a in below)
    sub = [a for a in items if re.match(r"^/subscriptions/[^/]+/?$", a.get("scope") or "")]
    res = [
        ("no role assignment directly on the project resource group", not on_rg, "%d" % len(on_rg)),
        ("inside the group: exactly one, %s on the vault" % KV_ROLE, roles == [(KV_ROLE, "vault")],
         ", ".join("%s@%s" % r for r in roles) or "none"),
        ("the vault role is held by a user, not a service principal",
         all(a.get("principalType") == "User" for a in below) and bool(below), ""),
    ]
    names = {}
    for a in sub:
        names[a.get("roleDefinitionName")] = names.get(a.get("roleDefinitionName"), 0) + 1
    res.append(("information: subscription-level roles (not managed here)", True,
                ", ".join("%s x%d" % kv for kv in sorted(names.items())) or "none"))
    return res


def mode_rbac():
    rep = Report("role assignments (after apply)")
    rep.add(rbac_findings(_stdin_json()))
    return rep.emit()


def network_findings(n):
    return [
        ("HP without key reaches Foundry and is refused by auth (401)", n.get("hp_foundry") == 401, str(n.get("hp_foundry"))),
        ("HP lists vault secret names (az exit code 0)", n.get("hp_kv") == 0, str(n.get("hp_kv"))),
        ("second egress (Cloud Shell) is stopped by the Foundry firewall (403)", n.get("remote_foundry") == 403, str(n.get("remote_foundry"))),
        ("second egress is stopped by the vault firewall (ForbiddenByFirewall)",
         n.get("remote_kv") == "ForbiddenByFirewall", str(n.get("remote_kv"))),
    ]


def mode_network():
    rep = Report("network rules (D7)")
    rep.add(network_findings(_stdin_json()))
    return rep.emit()


def smoke_findings(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    def line(prefix):
        return next((l for l in lines if l.startswith(prefix)), "")
    chat, embed = line("chat http="), line("embed http=")
    dims = re.search(r"dims=(\d+)", embed)
    return [
        ("key read from the account", line("key-read=ok") != "", ""),
        ("key written to Key Vault and read back equal", line("kv-write=ok") != "" and line("kv-match=yes") != "", ""),
        ("chat deployment answers (200, %s)" % DEPLOYMENTS["chat"][0],
         chat.startswith("chat http=200 model=" + DEPLOYMENTS["chat"][0]), chat[:80]),
        ("embedding deployment answers (200, %d dims)" % EMBED_DIMS,
         embed.startswith("embed http=200 model=" + DEPLOYMENTS["embed"][0]) and bool(dims) and int(dims.group(1)) == EMBED_DIMS,
         embed[:80]),
        ("script finished", line("sync-foundry-key: done") != "", ""),
        ("output carries no key-like string", not re.search(r"[A-Za-z0-9]{32,}", text), ""),
    ]


def mode_smoke():
    rep = Report("key sync and smoke test")
    rep.add(smoke_findings(_stdin_text()))
    return rep.emit()


def telemetry_findings(rows):
    def count(provider, category=None):
        n = 0
        for r in rows:
            if str(r.get("ResourceProvider", "")).upper() == provider and (category is None or r.get("Category") == category):
                try:
                    n += int(float(r.get("count_", 0)))
                except (TypeError, ValueError):
                    pass
        return n
    cs, kv = count("MICROSOFT.COGNITIVESERVICES"), count("MICROSOFT.KEYVAULT", "AuditEvent")
    return [
        ("Foundry diagnostic records arrived", cs > 0, "%d record(s)" % cs),
        ("Key Vault AuditEvent records arrived", kv > 0, "%d record(s)" % kv),
    ]


def mode_telemetry():
    rep = Report("telemetry (Log Analytics)")
    rep.add(telemetry_findings(_stdin_json()))
    return rep.emit()


def gone_findings(d):
    acc = [x.get("name", "") for x in d.get("deleted_accounts") or [] if ACCOUNT_RE.match(x.get("name", ""))]
    kv = [x.get("name", "") for x in d.get("deleted_vaults") or [] if VAULT_RE.match(x.get("name", ""))]
    ws = [x.get("name", "") for x in d.get("deleted_workspaces") or [] if x.get("name") == WORKSPACE]
    subs = [b.get("name") for b in (d.get("sub_budgets") or {}).get("value", [])]
    keys = ["rg_exists", "tagged", "deleted_accounts", "deleted_vaults", "deleted_workspaces", "sub_budgets"]
    return [
        ("input carries all six lists (an empty answer must not pass by omission)",
         all(k in d for k in keys), ", ".join(k for k in keys if k not in d)),
        ("resource group no longer exists", d.get("rg_exists") is False, str(d.get("rg_exists"))),
        ("no resource carries the project tag", (d.get("tagged") or []) == [], "%d" % len(d.get("tagged") or [])),
        ("no soft-deleted Foundry account left", not acc, "%d" % len(acc)),
        ("no soft-deleted Key Vault left", not kv, "%d" % len(kv)),
        ("no soft-deleted workspace left", not ws, "%d" % len(ws)),
        ("subscription budget is still in place", SUB_BUDGET_NAME in subs, ""),
    ]


def mode_gone():
    rep = Report("after destroy (F2)")
    rep.add(gone_findings(_stdin_json()))
    return rep.emit()


def cost_findings(q):
    p = q.get("properties") or {}
    cols = [c.get("name") for c in p.get("columns") or []]
    rows = p.get("rows") or []
    ci = next((i for i, c in enumerate(cols) if c in ("Cost", "PreTaxCost", "CostUSD")), None)
    ki = next((i for i, c in enumerate(cols) if c == "Currency"), None)
    total = sum(float(r[ci]) for r in rows) if ci is not None else None
    cur = sorted({r[ki] for r in rows}) if ki is not None else []
    return [
        ("cost column present", ci is not None, "%s; %d row(s)" % (", ".join(c for c in cols if c), len(rows))),
        ("cost below %.2f per run" % COST_LIMIT, total is not None and total < COST_LIMIT,
         "%.2f %s" % (total, "/".join(cur) or "") if total is not None else "n/a"),
    ]


def mode_cost():
    rep = Report("cost (Cost Management, resource group)")
    q = _stdin_json()
    rep.add(cost_findings(q))
    if not (q.get("properties") or {}).get("rows"):
        rep.warn("no cost rows: either the cost is 0 or the data is not available yet",
                 "treat as 0 only when the window ended more than 72 hours ago")
    return rep.emit()


# -------------------------------------------------------------- selftest mode

def _good_plan():
    tags = dict(EXPECTED_TAGS)

    def rc(t, name, after, sens=None):
        return {"mode": "managed", "type": t, "name": name,
                "change": {"actions": ["create"], "after": after, "after_sensitive": sens or {}}}
    acl = [{"default_action": "Deny", "ip_rules": ["203.0.113.7"], "bypass": "AzureServices"}]
    sens = {"network_acls": [{"ip_rules": True}]}
    ch = []
    ch.append(rc("azurerm_resource_group", "this", {"name": RG_NAME, "location": LOCATION, "tags": tags}))
    ch.append(rc("azurerm_consumption_budget_resource_group", "this", {"name": "b"}))
    ch.append(rc("azurerm_cognitive_account", "foundry", {
        "name": "ais-ftg-0a1b2c", "custom_subdomain_name": "ais-ftg-0a1b2c", "kind": "AIServices", "sku_name": "S0",
        "location": LOCATION, "resource_group_name": RG_NAME, "project_management_enabled": True,
        "local_auth_enabled": True, "public_network_access_enabled": True, "network_acls": acl, "tags": tags}, sens))
    ch.append(rc("azurerm_cognitive_account_project", "foundry", {"name": AI_PROJECT, "tags": tags}))
    for label, (model, version, sku, cap) in DEPLOYMENTS.items():
        ch.append(rc("azurerm_cognitive_deployment", label, {
            "name": model, "version_upgrade_option": "NoAutoUpgrade",
            "model": [{"format": FORMATS[label], "name": model, "version": version}], "sku": [{"name": sku, "capacity": cap}]}))
    ch.append(rc("azurerm_key_vault", "this", {
        "name": "kv-ftg-0a1b2c", "resource_group_name": RG_NAME, "rbac_authorization_enabled": True,
        "purge_protection_enabled": False, "soft_delete_retention_days": 7, "public_network_access_enabled": True,
        "network_acls": acl, "tags": tags}, sens))
    ch.append(rc("azurerm_role_assignment", "kv_secrets_officer", {"role_definition_name": KV_ROLE}))
    ch.append(rc("azurerm_log_analytics_workspace", "this", {
        "name": WORKSPACE, "resource_group_name": RG_NAME, "sku": "PerGB2018", "retention_in_days": 30, "tags": tags}))
    ch.append(rc("azurerm_monitor_diagnostic_setting", "foundry", {"name": "diag-to-log"}))
    ch.append(rc("azurerm_monitor_diagnostic_setting", "key_vault", {"name": "diag-to-log"}))
    ch.append({"mode": "data", "type": "azurerm_client_config", "name": "current", "change": {"actions": ["read"]}})
    return {"resource_changes": ch}


def _fails(findings, needle):
    """True when the finding whose name contains needle FAILs."""
    hit = [ok for name, ok, _ in findings if needle in name]
    return bool(hit) and not all(hit)


def _all_pass(findings):
    return all(ok for _, ok, _ in findings)


def mode_selftest():
    rep = Report("selftest (reverse tests)")
    rep.check("scanner finds nothing in f2check.py itself", f1.scan_key_fetch([os.path.abspath(__file__)]) == [])

    tf = load_tf()
    base = hcl_findings(tf)
    rep.check("repository Terraform passes every HCL assertion", _all_pass(base),
              "; ".join(n for n, ok, _ in base if not ok))

    def mutated(fname, old, new):
        # Whitespace-tolerant, so the tests still bite after terraform fmt re-aligns.
        pat = re.compile(r"\s+".join(re.escape(w) for w in old.split()))
        t = dict(tf)
        t[fname], n = pat.subn(lambda _m: new, t[fname], count=1)
        return hcl_findings(t), n == 1
    for fname, old, new, needle, label in [
        ("foundry.tf", 'default_action = "Deny"', 'default_action = "Allow"', "Foundry firewall", "Foundry default Allow"),
        ("foundry.tf", "ip_rules       = [var.allowed_ip]", 'ip_rules       = ["198.51.100.0/24"]', "Foundry firewall", "Foundry open IP rule"),
        ("keyvault.tf", 'default_action = "Deny"', 'default_action = "Allow"', "Key Vault firewall", "vault default Allow"),
        ("keyvault.tf", "purge_protection_enabled   = false", "purge_protection_enabled   = true", "purge protection off", "purge protection on"),
        ("keyvault.tf", "resource \"azurerm_role_assignment\"",
         "resource \"azurerm_key_vault_secret\" \"k\" {\n  name = \"x\"\n}\n\nresource \"azurerm_role_assignment\"",
         "no secret / key resource", "planted azurerm_key_vault_secret"),
        ("foundry.tf", "depends_on = [azurerm_cognitive_deployment.chat]", "", "then chat, then embed", "embed not serialised"),
        ("outputs.tf", "value       = azurerm_resource_group.this.name", "value       = azurerm_resource_group.this.id",
         "resource ID", "output with a resource ID"),
        ("providers.tf", "purge_soft_delete_on_destroy = true", "purge_soft_delete_on_destroy = false",
         "purges account", "account purge switched off"),
    ]:
        found, applied = mutated(fname, old, new)
        rep.check("HCL reverse test: %s -> FAIL" % label, applied and _fails(found, needle),
                  "" if applied else "mutation did not apply")

    script = _read("scripts/sync-foundry-key.sh")
    rep.check("key script passes its lint", lint_sync(script) == [], "; ".join(lint_sync(script)))
    for label, extra in [("echo of the key", 'echo "$FOUNDRY_KEY"'),
                         ("key on a command line", 'az keyvault secret set --vault-name v -n s --value "$FOUNDRY_KEY"'),
                         ("write to a file", "printf x > /tmp/k"), ("xtrace", "set -x"),
                         ("gateway file replaced by install", "install -m 600 /dev/null .secrets/foundry_api_key"),
                         ("redirect to a double-quoted path", 'printf x > "/tmp/k"'),
                         ("redirect to a single-quoted path", "printf x > '/tmp/k'"),
                         ("key fetched straight into a file",
                          "az cognitiveservices account " + KF_1 + ' -g g -n a --query key1 -o tsv > "/tmp/k"'),
                         ("curl -o", 'curl -s -o /tmp/body.json "$base/models"'),
                         ("cp from stdin", "cp /dev/stdin /tmp/k"),
                         ("declare -p", "declare -p")]:
        rep.check("key script reverse test: %s -> flagged" % label, lint_sync(script + "\n" + extra + "\n") != [])

    rep.check("exact allow 'python3 scripts/f2check.py static' does not cover a chained command",
              not f1.claude_matches(["python3 scripts/f2check.py static"], "python3 scripts/f2check.py static && cat x"))
    deny = f1.parse_settings(_read(".claude/settings.json"))["deny"]
    without = [d for d in deny if d != REVERSE_DENY_F2]
    rep.check("removing '%s' lets '%s' through (reverse test)" % (REVERSE_DENY_F2, REVERSE_SAMPLE_F2),
              bool(f1.claude_matches(deny, REVERSE_SAMPLE_F2)) and not f1.claude_matches(without, REVERSE_SAMPLE_F2))

    schema = {"provider_schemas": {"registry.terraform.io/hashicorp/azurerm": {
        "provider": {"block": {"block_types": {"features": {"block": {"block_types": {}}}}}},
        "resource_schemas": {"azurerm_cognitive_account": {"block": {"attributes": {"kind": {}}}}}}}}
    f = schema_findings(schema)
    rep.check("schema reverse test: missing fields and resources -> FAIL",
              _fails(f, "azurerm_cognitive_account:") and _fails(f, "azurerm_key_vault exists")
              and _fails(f, "provider features"))

    good = _good_plan()
    rep.check("plan checks pass on a synthetic good plan", _all_pass(plan_findings(good)),
              "; ".join(n for n, ok, _ in plan_findings(good) if not ok))
    bad = json.loads(json.dumps(good))
    for c in bad["resource_changes"]:
        if c.get("name") == "embed":
            c["change"]["after"]["sku"][0]["name"] = "GlobalStandard"
        if c["type"] == "azurerm_key_vault":
            c["change"]["after_sensitive"] = {}
    f = plan_findings(bad)
    rep.check("plan reverse test: embedding on GlobalStandard -> FAIL", _fails(f, "deployment embed"))
    rep.check("plan reverse test: vault IP rule not sensitive -> FAIL", _fails(f, "vault IP rule is marked sensitive"))
    old_family = json.loads(json.dumps(good))
    for c in old_family["resource_changes"]:
        if c.get("name") == "chat":
            c["change"]["after"]["model"][0]["format"] = "OpenAI"
    rep.check("plan reverse test: chat deployment with format OpenAI -> FAIL",
              _fails(plan_findings(old_family), "deployment chat"))

    acc = {"name": "ais-ftg-0a1b2c", "kind": "AIServices", "location": LOCATION, "tags": dict(EXPECTED_TAGS),
           "properties": {"provisioningState": "Succeeded", "customSubDomainName": "ais-ftg-0a1b2c",
                          "allowProjectManagement": True, "disableLocalAuth": False, "publicNetworkAccess": "Enabled",
                          "networkAcls": {"defaultAction": "Deny", "ipRules": [{"value": "203.0.113.7"}]},
                          "capabilities": [{"name": "VirtualNetworks"}]}}
    rep.check("account checks pass on a synthetic account", _all_pass(account_findings(acc)))
    acc["properties"]["capabilities"].append({"name": "ContentLogging", "value": "false"})
    rep.check("account reverse test: ContentLogging=false -> FAIL", _fails(account_findings(acc), "abuse-monitoring"))

    rb = [{"scope": "/subscriptions/x", "roleDefinitionName": "Owner", "principalType": "User"},
          {"scope": "/subscriptions/x/resourceGroups/%s/providers/Microsoft.KeyVault/vaults/kv-ftg-0a1b2c" % RG_NAME,
           "roleDefinitionName": KV_ROLE, "principalType": "User"}]
    rep.check("rbac checks pass on the expected set", _all_pass(rbac_findings(rb)))
    rb.append({"scope": "/subscriptions/x/resourceGroups/%s" % RG_NAME, "roleDefinitionName": "Contributor", "principalType": "ServicePrincipal"})
    rep.check("rbac reverse test: extra Contributor on the group -> FAIL", _fails(rbac_findings(rb), "directly on the project"))

    rep.check("network reverse test: Cloud Shell gets 401 (firewall open) -> FAIL",
              _fails(network_findings({"hp_foundry": 401, "hp_kv": 0, "remote_foundry": 401, "remote_kv": "ForbiddenByFirewall"}),
                     "Foundry firewall"))
    ok_smoke = ("account=a kv=k chat=gpt-oss-120b embed=text-embedding-3-small\nkey-read=ok length=84\nkv-write=ok\nkv-match=yes\n"
                "chat http=200 model=gpt-oss-120b total_tokens=120\n"
                "embed http=200 model=text-embedding-3-small dims=1536\nsync-foundry-key: done\n")
    rep.check("smoke checks pass on a good transcript", _all_pass(smoke_findings(ok_smoke)))
    rep.check("smoke reverse test: a key-like string in the output -> FAIL",
              _fails(smoke_findings(ok_smoke + "A" * 40 + "\n"), "no key-like"))
    rep.check("gone reverse test: soft-deleted vault left -> FAIL",
              _fails(gone_findings({"rg_exists": False, "tagged": [], "deleted_vaults": [{"name": "kv-ftg-0a1b2c"}],
                                    "sub_budgets": {"value": [{"name": SUB_BUDGET_NAME}]}}), "Key Vault left"))
    rep.check("gone reverse test: a list missing from the input -> FAIL",
              _fails(gone_findings({"rg_exists": False, "tagged": [], "deleted_accounts": [], "deleted_vaults": [],
                                    "sub_budgets": {"value": [{"name": SUB_BUDGET_NAME}]}}), "all six lists"))
    rep.check("cost reverse test: 1.50 CAD -> FAIL",
              _fails(cost_findings({"properties": {"columns": [{"name": "Cost"}, {"name": "Currency"}],
                                                   "rows": [[1.5, "CAD"]]}}), "cost below"))
    return rep.emit()


MODES = {
    "static": mode_static, "selftest": mode_selftest, "schema": mode_schema, "plan": mode_plan,
    "account": mode_account, "deployments": mode_deployments, "keyvault": mode_keyvault,
    "rbac": mode_rbac, "network": mode_network, "smoke": mode_smoke, "telemetry": mode_telemetry,
    "gone": mode_gone, "cost": mode_cost,
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in MODES:
        print("usage: f2check.py {%s}" % "|".join(MODES), file=sys.stderr)
        sys.exit(2)
    sys.exit(MODES[sys.argv[1]]())
