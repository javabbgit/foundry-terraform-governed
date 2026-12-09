#!/usr/bin/env python3
"""F1 checks for foundry-terraform-governed.

This script never calls Terraform or the Azure CLI itself. Modes that need live
data read JSON from stdin, produced by a command the human runs, e.g.

    python3 scripts/f1check.py static
    python3 scripts/f1check.py selftest
    az cognitiveservices model list -l canadaeast -o json | python3 scripts/f1check.py models
    terraform -chdir=infra show -json plan.tfplan | python3 scripts/f1check.py plan
    az group show -n rg-foundry-terraform-governed -o json | python3 scripts/f1check.py rg
    az rest --method get --url ".../budgets?api-version=2023-05-01" | python3 scripts/f1check.py budget
    az rest --method get --url ".../budgets?api-version=2023-05-01" | python3 scripts/f1check.py subbudget
    <json with exists/resources> | python3 scripts/f1check.py gone

Output is Markdown: assertions, counts and PASS / FAIL only. It never prints
IDs, e-mail addresses, IP addresses or key material. Exit code 1 on any FAIL.
"""
import datetime as _dt
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
PROJECT = "foundry-terraform-governed"
RG_NAME = "rg-" + PROJECT
RG_BUDGET_NAME = "budget-" + RG_NAME
SUB_BUDGET_NAME = "budget-sub-vs-enterprise"
LOCATION = "canadaeast"
RG_BUDGET_AMOUNT = 20
SUB_BUDGET_AMOUNT = 210
EXPECTED_TAGS = {
    "project": PROJECT,
    "managed-by": "terraform",
    "environment": "demo",
    "repo": "github.com/javabbgit/" + PROJECT,
}
# Models must stay deployable well past the planned F4 publication.
MODEL_CUTOFF = "2027-03-01"
MODELS = {
    "gpt-oss-120b": "GlobalStandard",
    "text-embedding-3-small": "Standard",
}

# Commands that fetch key material. Built from pieces so that a plain grep of the
# repo for these strings only finds real uses, and so this file can scan itself.
KEY_FETCH_PATTERNS = [
    "keys" + " list",
    "list" + "Keys",
    "keyvault" + " secret show",
    "secret" + " download",
]

REQUIRED_FILES = [
    "AGENTS.md", "CLAUDE.md", "README.md", ".gitignore", "env.example",
    ".claude/settings.json", "scripts/copilot.sh", "scripts/redact.py",
    "scripts/f1check.py", "docs/progress.md",
    "infra/versions.tf", "infra/providers.tf", "infra/variables.tf",
    "infra/main.tf", "infra/budget.tf", "infra/outputs.tf",
    "infra/.terraform.lock.hcl",
]

GITIGNORE_REQUIRED = [
    ".terraform/", "*.tfstate", "*.tfstate.*", "*.tfplan", "*.tfvars",
    "*.tfvars.json", "crash.log", "*override.tf", ".terraformrc", ".env",
    ".secrets/", ".claude/settings.local.json",
]
MUST_BE_IGNORED = [
    "infra/terraform.tfstate", "infra/terraform.tfstate.backup",
    "infra/plan.tfplan", "infra/x.tfvars", "infra/x.tfvars.json",
    "infra/.terraform/providers/x", ".secrets/foundry_api_key", ".env",
    "infra/crash.log", "infra/x_override.tf", ".claude/settings.local.json",
]
# Dotfiles the Claude Code sandbox shows as placeholders in the working directory;
# git add -A run inside the sandbox must not stage them (F1 measurement R9).
SANDBOX_PLACEHOLDERS = [
    ".bash_profile", ".bashrc", ".gitconfig", ".gitmodules", ".idea/workspace.xml",
    ".mcp.json", ".profile", ".ripgreprc", ".vscode/settings.json", ".zprofile", ".zshrc",
]
MUST_NOT_BE_IGNORED = [
    "env.example", "infra/.terraform.lock.hcl", "infra/main.tf",
    ".claude/settings.json", "scripts/copilot.sh",
]
FORBIDDEN_TRACKED = re.compile(
    r"(^|/)(\.env|\.terraformrc)$|\.tfstate(\.|$)|\.tfplan$|\.tfvars(\.json)?$|(^|/)\.secrets/|(^|/)\.terraform/"
)

# Permission checks work on concrete command samples, not on rule text.
# Claude Code: every Bash(...) rule is a glob where '*' matches any characters,
# spaces included. Copilot CLI: shell(X) matches when the command's leading words
# equal the words of X (command name, plus a subcommand where Copilot supports it).
# Key-fetch samples are built from KEY_FETCH_PATTERNS so this file never holds them
# as literals and can scan itself.
KF_1, KF_2, KF_3, KF_4 = KEY_FETCH_PATTERNS

MUST_BLOCK = [
    "terraform -chdir=infra apply", "terraform apply -auto-approve",
    "terraform -chdir=infra apply -help", "terraform -chdir=infra destroy",
    "terraform -chdir=infra test", "terraform -chdir=infra refresh",
    "terraform -chdir=infra import a b", "terraform -chdir=infra state list",
    "terraform -chdir=infra taint a", "terraform -chdir=infra force-unlock 1",
    "terraform -chdir=infra output", "terraform -chdir=infra show -json plan.tfplan",
    "terraform -chdir=infra console", "TF_LOG=TRACE terraform -chdir=infra validate",
    "git push", "git push origin main", "git tag -a f1-skeleton -m x", "git reset --hard",
    "git add -f .", "git add --force infra/plan.tfplan", "git add infra -f",
    "git diff --no-index /dev/null infra/decoy.tfplan",
    "git commit -m x -F infra/decoy.tfplan", "git commit -m x -F infra/terraform.tfst?te",
    "git commit --file=infra/x -m y", "git commit -t infra/x", "git commit --template=infra/x",
    "git diff --output=.claude/settings.json", "git log -p --output=scripts/f1check.py",
    "git add --pathspec-from-file=infra/x",
    "sudo ls", "apt install jq", "apt-get install jq",
    "scripts/sync-foundry-key.sh", "bash scripts/sync-foundry-key.sh",
    "az rest --method get --url u", "az login", "az account set -s x",
    "az account get-access-token", "az storage account show-connection-string -n x",
    "az cognitiveservices account keys regenerate -n x -g y --key-name key1",
    "az group create -n x -l canadaeast", "az group delete -n x --yes",
    "az resource update --ids x", "az keyvault purge -n x", "az vm stop -g g -n v",
    "az vm deallocate -g g -n v", "az vm restart -g g -n v", "az vm start -g g -n v",
    "az vm run-command invoke -g g -n v --command-id RunShellScript",
    "az resource invoke-action --ids x --action y", "az vm nic add -g g --vm-name v --nics n",
    "az vm nic remove -g g --vm-name v --nics n", "az webapp config ssl import -g g -n n",
    "az keyvault secret restore --file f --vault-name v", "az keyvault recover -n v",
    "docker exec -it c sh", "docker container exec c sh",
    "docker compose -f x exec postgres psql", "docker compose exec -T postgres psql",
    "docker inspect c", "docker compose config", "docker compose -f x config",
    "cat README.md", "cat infra/x.tfstate", "head -5 x", "tail -1 x", "less x",
    "more x", "strings x", "xxd x",
    "grep KEY infra/terraform.tfstate", "grep x infra/a.tfvars", "ls .secrets/",
    "python3 -c print(open('.env').read())",
    "grep x infra/plan.tfplan", "grep x plan.tfplan", "grep x ./plan.tfplan",
    "sed -i s/a/b/ .claude/settings.json", "cp x .claude/settings.local.json",
    "sed -i s/a/b/ scripts/copilot.sh",
    "az cognitiveservices account " + KF_1 + " -n x -g y",
    "az resource invoke-action --action " + KF_2 + " --ids x",
    "az " + KF_3 + " --vault-name v -n s",
    "az keyvault " + KF_4 + " --vault-name v -n s -f out",
]

# Commands the executor runs without a prompt (Claude Code). Each must match an
# allow rule and no deny rule, so a deny that swallows an allow is caught here.
MUST_ALLOW = [
    "terraform version", "terraform -chdir=infra version",
    "terraform -chdir=infra fmt -check -recursive", "terraform -chdir=infra fmt -recursive",
    "terraform -chdir=infra validate", "terraform -chdir=infra plan -out=plan.tfplan",
    "terraform -chdir=infra providers",
    "python3 scripts/f1check.py static", "python3 scripts/f1check.py selftest",
    "python3 scripts/redact.py --selftest",
    "git status", "git status --short", "git diff", "git diff --stat",
    "git log", "git log --oneline -5", "git add -A", "git add -- infra/main.tf",
    "git add -- README.md docs/progress.md",
    "az account show", "az account show --query name -o tsv",
    "az cognitiveservices usage list -l canadaeast -o table",
    "az cognitiveservices model list -l canadaeast -o json",
]

# git accepts abbreviated long options and combined short options, so these cannot
# all be denied by substring; each must be denied OR fall outside every allow rule
# (the executor then gets a prompt). R3-1.
MUST_NOT_AUTO_APPROVE = [
    "git add --fo .", "git add -Af .", "git add --pathspec-from=infra/x",
    "git commit --allow-empty -aF infra/decoy.tfpl?n", "git commit --fil=infra/terraform.tfst?te",
    "git commit -tinfra/x", "git commit --templ=infra/x", 'git commit -m "x" -aF infra/x',
]
# Broad allow rules that must not exist (git add / commit have file-reading options).
FORBIDDEN_ALLOW = ["git add *", "git commit", "git commit *"]

# Copilot must hard-deny at least these (command-name or git subcommand matching).
COPILOT_MUST_DENY = [
    "terraform apply", "terraform destroy", "git push", "git tag -a x", "git reset --hard",
    "sudo ls", "apt install jq", "apt-get install jq", "docker exec c sh",
    "docker compose exec -T postgres psql", "cat x", "head x", "tail x",
    "scripts/sync-foundry-key.sh", "bash scripts/sync-foundry-key.sh", "sh scripts/x.sh",
]
# Copilot cannot pre-approve these: the safe and unsafe forms look the same to it.
COPILOT_NEVER_ALLOW = ["git add", "git diff", "git log", "git commit", "terraform", "az", "python3", "bash"]
# copilot.sh must refuse each of these (bare and as --flag=value).
BYPASS_FLAGS = ["--allow-all-tools", "--allow-all", "--yolo", "--allow-all-paths", "--allow-tool"]
# The permission files themselves must not be editable by the executor.
REQUIRED_EDIT_DENY = ["**/.claude/**", "scripts/copilot.sh"]
# Sandbox (F1 measurement C6 / C7): paths a sandboxed command must not read, and
# environment variables it must not see. excludedCommands run unsandboxed, so each
# must be an exact allow rule and never an interpreter or shell.
REQUIRED_CRED_DENY = ["~/.azure", "~/.config/gh", "~/.ssh"]
REQUIRED_ENV_DENY = ["GH_TOKEN", "GITHUB_TOKEN", "ARM_SUBSCRIPTION_ID", "ARM_TENANT_ID",
                     "TF_VAR_budget_contact_email"]
NEVER_EXCLUDE = ["python", "python3", "bash", "sh", "node", "perl", "ruby", "env", "xargs", "git"]
# Reverse test (R2-S2): this deny alone must stop a commit message read from a file.
REVERSE_DENY, REVERSE_SAMPLE = "git commit *-F*", "git commit -m x -F a"

REQUIRED_PATH_DENY = [
    "**/.secrets/**", "**/*.tfstate", "**/*.tfstate.backup", "**/*.tfvars",
    "**/*.tfvars.json", "**/*.tfplan", "**/.env",
]


class Report:
    def __init__(self, title):
        self.title = title
        self.rows = []

    def check(self, name, ok, detail=""):
        self.rows.append(("PASS" if ok else "FAIL", name, detail))
        return ok

    def warn(self, name, detail=""):
        self.rows.append(("WARN", name, detail))

    def emit(self):
        now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        out = ["# F1 check: %s" % self.title, "", "Run: %s" % now, "",
               "| Result | Assertion | Detail |", "|---|---|---|"]
        for status, name, detail in self.rows:
            out.append("| %s | %s | %s |" % (status, name, detail.replace("|", "/")))
        fails = sum(1 for r in self.rows if r[0] == "FAIL")
        passes = sum(1 for r in self.rows if r[0] == "PASS")
        warns = sum(1 for r in self.rows if r[0] == "WARN")
        out += ["", "Summary: %s (PASS %d, FAIL %d, WARN %d)" % (
            "PASS" if fails == 0 else "FAIL", passes, fails, warns)]
        print("\n".join(out))
        return 1 if fails else 0


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def _git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True)


def _glob(pattern):
    """Claude Code style: '*' matches any run of characters, spaces included."""
    return re.compile("^" + ".*".join(re.escape(p) for p in pattern.split("*")) + "$", re.S)


def parse_settings(text):
    data = json.loads(text)
    perms = data.get("permissions", {})
    out = {"allow": [], "deny": [], "Read": [], "Edit": [], "data": data}
    for rule in perms.get("allow", []):
        if rule.startswith("Bash(") and rule.endswith(")"):
            out["allow"].append(rule[5:-1])
    for rule in perms.get("deny", []):
        if rule.startswith("Bash(") and rule.endswith(")"):
            out["deny"].append(rule[5:-1])
        for tool in ("Read", "Edit"):
            if rule.startswith(tool + "(") and rule.endswith(")"):
                out[tool].append(rule[len(tool) + 1:-1])
    return out


def claude_matches(patterns, cmd):
    return [p for p in patterns if _glob(p).match(cmd)]


def parse_copilot(text):
    def array(name):
        m = re.search(r"^%s=\((.*?)^\)" % name, text, re.S | re.M)
        return re.findall(r"'([^']+)'", m.group(1)) if m else []
    allow_raw, deny_raw = array("ALLOW"), array("DENY")
    return {
        "allow": [r[6:-1] for r in allow_raw if r.startswith("shell(")],
        "deny": [r[6:-1] for r in deny_raw if r.startswith("shell(")],
        "read": [r[5:-1] for r in deny_raw if r.startswith("read(")],
        "write": [r[6:-1] for r in deny_raw if r.startswith("write(")],
    }


def copilot_matches(rules, cmd):
    """shell(X) matches when the command's leading words are the words of X."""
    words = cmd.split()
    return [r for r in rules if words[:len(r.split())] == r.split()]


def copilot_auto_approved(cp, cmd):
    return bool(copilot_matches(cp["allow"], cmd)) and not copilot_matches(cp["deny"], cmd)


def copilot_refused_flags(text):
    """Alternatives of the case pattern that makes copilot.sh exit (parsed, not grepped)."""
    m = re.search(r'case "\$arg" in\s*\n\s*([^)\n]+)\)\s*\n(.*?);;', text, re.S)
    if not m or "exit" not in m.group(2):
        return set()
    return {alt.strip() for alt in m.group(1).split("|")}


def scan_key_fetch(paths):
    """Return (path, line_no) pairs where a key-fetch command appears."""
    hits = []
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh, 1):
                flat = re.sub(r"\s+", " ", line)
                if any(p.lower() in flat.lower() for p in KEY_FETCH_PATTERNS):
                    hits.append((path, i))
    return hits


def check_scripts_to_scan():
    scripts = os.path.join(ROOT, "scripts")
    targets = set()
    # Every phase check, this file included: its own key-fetch strings are split
    # into pieces, so scanning it finds nothing unless someone adds a real one.
    for name in sorted(os.listdir(scripts)):
        if re.match(r"^f\d+check\.py$", name):
            targets.add(os.path.join(scripts, name))
    # Add local modules imported by those scripts (one level is enough here).
    for path in list(targets):
        with open(path, encoding="utf-8") as fh:
            for mod in re.findall(r"^\s*(?:from|import)\s+([A-Za-z_]\w*)", fh.read(), re.M):
                candidate = os.path.join(scripts, mod + ".py")
                if os.path.exists(candidate):
                    targets.add(candidate)
    return sorted(targets)


# ---------------------------------------------------------------- static mode

def mode_static():
    rep = Report("static (repository)")

    missing = [f for f in REQUIRED_FILES if not os.path.exists(os.path.join(ROOT, f))]
    rep.check("required files present (%d)" % len(REQUIRED_FILES), not missing,
              "missing: " + ", ".join(missing) if missing else "")

    rep.check("CLAUDE.md is exactly '@AGENTS.md'", _read("CLAUDE.md").strip() == "@AGENTS.md")

    agents = _read("AGENTS.md")
    needles = ["`apply`", "`destroy`", "`push`", "sync-foundry-key.sh", "TF_LOG",
               "two fix attempts", "edit tool", "redact.py", "az account show"]
    absent = [n for n in needles if n not in agents]
    rep.check("AGENTS.md states the hard rules", not absent,
              "missing: " + ", ".join(absent) if absent else "%d phrases" % len(needles))

    gi = [l.strip() for l in _read(".gitignore").splitlines()]
    gi_missing = [p for p in GITIGNORE_REQUIRED if p not in gi]
    rep.check(".gitignore has required patterns", not gi_missing,
              "missing: " + ", ".join(gi_missing) if gi_missing else "%d patterns" % len(GITIGNORE_REQUIRED))

    not_ignored = [p for p in MUST_BE_IGNORED
                   if _git("check-ignore", "-q", "--no-index", p).returncode != 0]
    rep.check("secret-bearing sample paths are ignored", not not_ignored,
              "not ignored: " + ", ".join(not_ignored) if not_ignored else "%d paths" % len(MUST_BE_IGNORED))
    not_ignored = [p for p in SANDBOX_PLACEHOLDERS
                   if _git("check-ignore", "-q", "--no-index", p).returncode != 0]
    rep.check("sandbox placeholder dotfiles are ignored", not not_ignored,
              "not ignored: " + ", ".join(not_ignored) if not_ignored else "%d paths" % len(SANDBOX_PLACEHOLDERS))
    wrongly = [p for p in MUST_NOT_BE_IGNORED
               if _git("check-ignore", "-q", "--no-index", p).returncode == 0]
    rep.check("files that must be committed are not ignored", not wrongly,
              "ignored: " + ", ".join(wrongly) if wrongly else "%d paths" % len(MUST_NOT_BE_IGNORED))

    tracked = _git("ls-files").stdout.splitlines()
    bad = [t for t in tracked if FORBIDDEN_TRACKED.search(t)]
    rep.check("no state, plan, tfvars, .env or .secrets tracked", not bad,
              "%d tracked files checked" % len(tracked) if not bad else "%d bad paths" % len(bad))

    env_ex = [l for l in _read("env.example").splitlines() if l and not l.startswith("#")]
    filled = [l.split("=", 1)[0] for l in env_ex if "=" in l and l.split("=", 1)[1].strip()]
    rep.check("env.example carries names only", not filled and len(env_ex) >= 3,
              "%d names" % len(env_ex) if not filled else "values set for: " + ", ".join(filled))

    readme = _read("README.md")
    rep.check("README has Limitations and Provenance & originality",
              "## Limitations" in readme and "## Provenance & originality" in readme)

    # Permission files: Claude Code
    cs = parse_settings(_read(".claude/settings.json"))
    leaks = [c for c in MUST_BLOCK if not claude_matches(cs["deny"], c)]
    rep.check("settings.json denies every must-block sample", not leaks,
              "not denied: " + "; ".join(leaks) if leaks else "%d samples" % len(MUST_BLOCK))
    broken = []
    for c in MUST_ALLOW:
        if not claude_matches(cs["allow"], c):
            broken.append(c + " (no allow rule)")
        elif claude_matches(cs["deny"], c):
            broken.append(c + " (hit by deny " + ", ".join(claude_matches(cs["deny"], c)) + ")")
    rep.check("settings.json pre-approves the safe set and no deny swallows it", not broken,
              "; ".join(broken) if broken else "%d samples" % len(MUST_ALLOW))
    auto = [c for c in MUST_NOT_AUTO_APPROVE
            if claude_matches(cs["allow"], c) and not claude_matches(cs["deny"], c)]
    rep.check("abbreviated / combined git options are denied or prompt, never auto-approved", not auto,
              "auto-approved: " + "; ".join(auto) if auto else "%d samples" % len(MUST_NOT_AUTO_APPROVE))
    broad = [a for a in cs["allow"] if a in FORBIDDEN_ALLOW or a.startswith("git commit")]
    rep.check("no broad allow for git add / git commit", not broad, ", ".join(broad))
    miss = [g for g in REQUIRED_PATH_DENY if g not in cs["Read"] or g not in cs["Edit"]]
    rep.check("settings.json denies Read and Edit on secret paths", not miss,
              "missing: " + ", ".join(miss) if miss else "%d globs x 2" % len(REQUIRED_PATH_DENY))
    miss = [g for g in REQUIRED_EDIT_DENY if g not in cs["Edit"]]
    rep.check("settings.json denies editing the permission files", not miss,
              "missing: " + ", ".join(miss) if miss else ", ".join(REQUIRED_EDIT_DENY))
    perms = cs["data"].get("permissions", {})
    rep.check("bypass-permissions mode is disabled",
              perms.get("disableBypassPermissionsMode") == "disable"
              and perms.get("defaultMode", "default") == "default")
    rep.check("auto mode is disabled", perms.get("disableAutoMode") == "disable")
    sandbox = cs["data"].get("sandbox") or {}
    rep.check("sandbox enabled, required, prompts, no unsandboxed retry",
              sandbox.get("enabled") is True and sandbox.get("failIfUnavailable") is True
              and sandbox.get("autoAllowBashIfSandboxed") is False
              and sandbox.get("allowUnsandboxedCommands") is False)
    net = sandbox.get("network") or {}
    # strictAllowlist is honoured only in user or managed settings (F1 measurement R8),
    # so the repo can only promise that it pre-allows no domain; README Setup covers the rest.
    rep.check("sandbox pre-allows no network domain", "allowedDomains" in net
              and not net.get("allowedDomains") and "strictAllowlist" not in net)
    excl = sandbox.get("excludedCommands") or []
    bad = [e for e in excl if e not in cs["allow"]
           or e.split()[0] in NEVER_EXCLUDE or claude_matches(cs["deny"], e)]
    rep.check("unsandboxed commands are exact allow rules, no interpreter or shell", not bad,
              "bad: " + ", ".join(bad) if bad else "%d commands" % len(excl))
    creds = sandbox.get("credentials") or {}
    files = {f.get("path") for f in creds.get("files", []) if f.get("mode") == "deny"}
    envs = {v.get("name") for v in creds.get("envVars", []) if v.get("mode") == "deny"}
    miss = [x for x in REQUIRED_CRED_DENY if x not in files] + [x for x in REQUIRED_ENV_DENY if x not in envs]
    rep.check("sandbox hides credential files and environment variables", not miss,
              "missing: " + ", ".join(miss) if miss else "%d paths, %d variables" % (len(files), len(envs)))

    # Permission files: Copilot CLI
    copilot_text = _read("scripts/copilot.sh")
    cp = parse_copilot(copilot_text)
    miss = [c for c in COPILOT_MUST_DENY if not copilot_matches(cp["deny"], c)]
    rep.check("copilot.sh hard-denies the core set", not miss,
              "not denied: " + "; ".join(miss) if miss else "%d samples" % len(COPILOT_MUST_DENY))
    auto = [c for c in MUST_BLOCK + MUST_NOT_AUTO_APPROVE if copilot_auto_approved(cp, c)]
    rep.check("copilot.sh auto-approves no must-block sample", not auto,
              "auto-approved: " + "; ".join(auto) if auto else "%d samples" % (len(MUST_BLOCK) + len(MUST_NOT_AUTO_APPROVE)))
    prompt_only = [c for c in MUST_BLOCK if not copilot_matches(cp["deny"], c)]
    rep.warn("Copilot only prompts (cannot deny) for %d must-block samples" % len(prompt_only),
             "; ".join(prompt_only[:6]) + (" ..." if len(prompt_only) > 6 else ""))
    bad = [a for a in cp["allow"] if any(a == n or a.startswith(n + " ") for n in COPILOT_NEVER_ALLOW)]
    rep.check("copilot.sh pre-approves no ambiguous command", not bad, ", ".join(bad))
    def _claude_ok(c):
        return bool(claude_matches(cs["allow"], c)) and not claude_matches(cs["deny"], c)
    # A Copilot rule such as shell(git commit) pre-approves the command with any arguments.
    extra = [a for a in cp["allow"] if not (_claude_ok(a) or _claude_ok(a + " -m x"))]
    rep.check("copilot.sh pre-approves nothing that settings.json does not", not extra,
              "extra: " + ", ".join(extra) if extra else "%d rules" % len(cp["allow"]))
    miss = [g for g in REQUIRED_PATH_DENY if g not in cp["read"] or g not in cp["write"]]
    rep.check("copilot.sh denies read and write on secret paths", not miss,
              "missing: " + ", ".join(miss) if miss else "%d globs x 2" % len(REQUIRED_PATH_DENY))
    miss = [g for g in REQUIRED_EDIT_DENY if g not in cp["write"]]
    rep.check("copilot.sh denies writing the permission files", not miss,
              "missing: " + ", ".join(miss) if miss else ", ".join(REQUIRED_EDIT_DENY))
    refused = copilot_refused_flags(copilot_text)
    guard = [f for f in BYPASS_FLAGS if f not in refused or (f != "--yolo" and f + "=*" not in refused)]
    rep.check("copilot.sh refuses rule-bypass and rule-adding flags", not guard,
              "missing: " + ", ".join(guard) if guard else "%d flags" % len(BYPASS_FLAGS))
    rep.check("copilot.sh disables the built-in GitHub MCP server",
              'exec copilot --disable-builtin-mcps ' in copilot_text)

    rep.check("sync-foundry-key.sh is denied in both permission files",
              bool(claude_matches(cs["deny"], "scripts/sync-foundry-key.sh"))
              and bool(copilot_matches(cp["deny"], "scripts/sync-foundry-key.sh")))

    targets = check_scripts_to_scan()
    hits = scan_key_fetch(targets)
    rep.check("check scripts (f1check.py included) contain no key-fetch commands", not hits,
              "%d file(s) scanned" % len(targets) if not hits else
              "hits: " + ", ".join("%s:%d" % (os.path.relpath(p, ROOT), n) for p, n in hits))

    versions = _read("infra/versions.tf")
    m = re.search(r'version\s*=\s*"~>\s*(5\.\d+)\.0"', versions)
    rep.check("azurerm pinned to one 5.x minor", bool(m) and "__AZURERM" not in versions,
              "~> %s.0" % m.group(1) if m else "constraint not found")
    rep.check("provider registers no resource providers automatically",
              re.search(r'resource_provider_registrations\s*=\s*"none"', _read("infra/providers.tf")) is not None)
    lock_path = os.path.join(ROOT, "infra/.terraform.lock.hcl")
    if os.path.exists(lock_path):
        lock = _read("infra/.terraform.lock.hcl")
        lm = re.search(r'provider "registry.terraform.io/hashicorp/azurerm"\s*\{\s*version\s*=\s*"([\d.]+)"', lock)
        same_minor = bool(lm and m and lm.group(1).startswith(m.group(1) + "."))
        hashes = len(re.findall(r'"(?:h1|zh):', lock))
        rep.check("lock file pins azurerm inside the constraint", same_minor,
                  "locked %s" % lm.group(1) if lm else "azurerm not in lock file")
        rep.check("lock file carries hashes for several platforms", hashes >= 3, "%d hashes" % hashes)
    else:
        rep.check("lock file pins azurerm inside the constraint", False, "run terraform init first")

    all_tf = "".join(_read("infra/" + f) for f in sorted(os.listdir(os.path.join(ROOT, "infra"))) if f.endswith(".tf"))
    backends = re.findall(r'backend\s+"(\w+)"', all_tf)
    rep.check("state stays local (no remote backend)", all(b == "local" for b in backends),
              "backends: " + (", ".join(backends) or "none (default local)"))
    rep.check("no subscription or tenant ID written in Terraform code",
              not re.search(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", all_tf, re.I))
    rep.check("Terraform code never touches dzusgroup", "dzusgroup" not in all_tf.lower())
    return rep.emit()


# -------------------------------------------------------------- selftest mode

def mode_selftest():
    rep = Report("selftest (reverse tests)")
    with tempfile.TemporaryDirectory() as tmp:
        bad = os.path.join(tmp, "f9check.py")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("import subprocess\nsubprocess.run('az cognitiveservices account " + "keys" + "  list -n x -g y', shell=True)\n")
        good = os.path.join(tmp, "f8check.py")
        with open(good, "w", encoding="utf-8") as fh:
            fh.write("print('az cognitiveservices model list')\n")
        rep.check("scanner flags a planted key-fetch command", len(scan_key_fetch([bad])) == 1)
        rep.check("scanner passes a clean check script", scan_key_fetch([good]) == [])
    rep.check("scanner finds nothing in f1check.py itself", scan_key_fetch([os.path.abspath(__file__)]) == [])
    rep.check("exact rule 'terraform apply' does NOT cover 'terraform -chdir=infra apply'",
              not claude_matches(["terraform apply"], "terraform -chdir=infra apply"))
    rep.check("wildcard rule 'terraform *apply*' covers 'terraform -chdir=infra apply'",
              bool(claude_matches(["terraform *apply*"], "terraform -chdir=infra apply")))
    rep.check("a deny like '*.tfplan*' is caught swallowing the allowed plan command",
              bool(claude_matches(["*.tfplan*"], "terraform -chdir=infra plan -out=plan.tfplan")))
    rep.check("Copilot 'docker' covers 'docker compose exec -T postgres psql'",
              bool(copilot_matches(["docker"], "docker compose exec -T postgres psql")))
    rep.check("Copilot 'git tag' does not cover 'git status'",
              not copilot_matches(["git tag"], "git status"))
    deny = parse_settings(_read(".claude/settings.json"))["deny"]
    without = [d for d in deny if d != REVERSE_DENY]
    rep.check("removing '%s' lets '%s' through (reverse test)" % (REVERSE_DENY, REVERSE_SAMPLE),
              bool(claude_matches(deny, REVERSE_SAMPLE)) and not claude_matches(without, REVERSE_SAMPLE))
    case = 'for a in "$@"; do\n  case "$arg" in\n    --yolo|--allow-tool|--allow-tool=*)\n      exit 2\n      ;;\n  esac\ndone\n'
    rep.check("copilot.sh case parser reads the refused flags",
              copilot_refused_flags(case) == {"--yolo", "--allow-tool", "--allow-tool=*"}
              and copilot_refused_flags("# --allow-tool mentioned in a comment only\n") == set())
    sample = "ALLOW=(\n  'shell(git status)'\n)\nDENY=(\n  'shell(git push)'\n  'read(**/.env)'\n)\n"
    cp = parse_copilot(sample)
    rep.check("'git add -- *' does not pre-approve a force-add written before '--'",
              not claude_matches(["git add -- *"], "git add -f -- x")
              and bool(claude_matches(["git add -- *"], "git add -- infra/main.tf")))
    rep.check("copilot.sh parser reads both arrays",
              cp["allow"] == ["git status"] and cp["deny"] == ["git push"] and cp["read"] == ["**/.env"])
    return rep.emit()


# ------------------------------------------------------------ stdin JSON modes

def _stdin_json():
    raw = sys.stdin.read()
    if not raw.strip():
        print("No JSON on stdin.", file=sys.stderr)
        sys.exit(2)
    return json.loads(raw)


def _date(s):
    return (s or "")[:10]


def mode_models():
    rep = Report("models (Canada East lifecycle)")
    data = _stdin_json()
    for name, sku in MODELS.items():
        entries = [e.get("model", {}) for e in data if e.get("model", {}).get("name") == name]
        usable = []
        for m in entries:
            status = m.get("lifecycleStatus", "")
            skus = {s.get("name"): s for s in m.get("skus", [])}
            if status in ("GenerallyAvailable", "Stable") and sku in skus:
                sku_dep = _date(skus[sku].get("deprecationDate"))
                inf_dep = _date((m.get("deprecation") or {}).get("inference"))
                if (not sku_dep or sku_dep >= MODEL_CUTOFF) and (not inf_dep or inf_dep >= MODEL_CUTOFF):
                    usable.append((m.get("version"), status, sku_dep or inf_dep or "none listed"))
        rep.check("%s: %d version(s) listed" % (name, len(entries)), bool(entries))
        if usable:
            v, s, dep = sorted(usable)[-1]
            rep.check("%s: %s version usable past %s" % (name, sku, MODEL_CUTOFF), True,
                      "version %s, %s, deprecation %s" % (v, s, dep))
        else:
            seen = ", ".join("%s/%s" % (m.get("version"), m.get("lifecycleStatus")) for m in entries)
            rep.check("%s: %s version usable past %s" % (name, sku, MODEL_CUTOFF), False, seen or "none")
    return rep.emit()


def mode_plan():
    rep = Report("plan")
    plan = _stdin_json()
    changes = plan.get("resource_changes", [])
    actions = {}
    for c in changes:
        key = "+".join(c.get("change", {}).get("actions", []))
        actions[key] = actions.get(key, 0) + 1
    rep.check("plan has exactly 2 resources to create", actions == {"create": 2},
              ", ".join("%s=%d" % kv for kv in sorted(actions.items())))
    by_type = {c["type"]: c for c in changes}
    rg = by_type.get("azurerm_resource_group", {}).get("change", {}).get("after", {}) or {}
    rep.check("resource group name", rg.get("name") == RG_NAME, rg.get("name", "missing"))
    rep.check("resource group location", rg.get("location") == LOCATION, rg.get("location", "missing"))
    tags = rg.get("tags") or {}
    rep.check("resource group tags", tags == EXPECTED_TAGS, "%d tags" % len(tags))
    b = by_type.get("azurerm_consumption_budget_resource_group", {}).get("change", {}).get("after", {}) or {}
    rep.check("budget name", b.get("name") == RG_BUDGET_NAME, b.get("name", "missing"))
    rep.check("budget amount", b.get("amount") == RG_BUDGET_AMOUNT, str(b.get("amount")))
    rep.check("budget time grain", b.get("time_grain") == "Monthly", str(b.get("time_grain")))
    start = ((b.get("time_period") or [{}])[0]).get("start_date", "")
    rep.check("budget starts on the 1st", start[8:10] == "01", start[:10])
    notes = b.get("notification") or []
    rep.check("budget has 3 notifications", len(notes) == 3, "%d" % len(notes))
    rep.check("no resource outside the project resource group",
              all(c["type"] in ("azurerm_resource_group", "azurerm_consumption_budget_resource_group") for c in changes))
    return rep.emit()


def mode_rg():
    rep = Report("resource group (after apply)")
    rg = _stdin_json()
    rep.check("name", rg.get("name") == RG_NAME, rg.get("name", ""))
    rep.check("location", rg.get("location") == LOCATION, rg.get("location", ""))
    rep.check("provisioning state", (rg.get("properties") or {}).get("provisioningState") == "Succeeded")
    rep.check("tags match", (rg.get("tags") or {}) == EXPECTED_TAGS, "%d tags" % len(rg.get("tags") or {}))
    return rep.emit()


def _budget_checks(rep, budget, amount, thresholds, label):
    p = budget.get("properties", {})
    rep.check("%s amount" % label, p.get("amount") == amount, str(p.get("amount")))
    rep.check("%s time grain Monthly" % label, p.get("timeGrain") == "Monthly", str(p.get("timeGrain")))
    rep.check("%s starts on the 1st" % label, _date((p.get("timePeriod") or {}).get("startDate"))[8:10] == "01")
    notes = list((p.get("notifications") or {}).values())
    got = sorted((n.get("threshold"), n.get("thresholdType", "Actual")) for n in notes)
    rep.check("%s thresholds" % label, got == sorted(thresholds),
              ", ".join("%s%% %s" % (t, k) for t, k in got))
    rep.check("%s notifications enabled" % label, notes and all(n.get("enabled") for n in notes))
    rep.check("%s every notification has an e-mail recipient" % label,
              notes and all(len(n.get("contactEmails") or []) >= 1 for n in notes),
              "%d recipient address(es) per notification" % min([len(n.get("contactEmails") or []) for n in notes] or [0]))


def mode_budget():
    rep = Report("resource-group budget (after apply)")
    data = _stdin_json()
    items = data.get("value", [])
    mine = [b for b in items if b.get("name") == RG_BUDGET_NAME]
    rep.check("exactly one project budget on the resource group", len(mine) == 1, "%d budget(s) total" % len(items))
    if mine:
        _budget_checks(rep, mine[0], RG_BUDGET_AMOUNT,
                       [(80, "Actual"), (100, "Actual"), (100, "Forecasted")], "RG budget")
        roles = [set(n.get("contactRoles") or []) for n in mine[0]["properties"].get("notifications", {}).values()]
        rep.check("RG budget also notifies the Owner role", roles and all("Owner" in r for r in roles))
    return rep.emit()


def mode_subbudget():
    rep = Report("subscription budget (portal, manual)")
    data = _stdin_json()
    items = data.get("value", [])
    mine = [b for b in items if b.get("name") == SUB_BUDGET_NAME]
    rep.check("subscription budget '%s' exists" % SUB_BUDGET_NAME, len(mine) == 1, "%d budget(s) total" % len(items))
    if mine:
        _budget_checks(rep, mine[0], SUB_BUDGET_AMOUNT,
                       [(50, "Actual"), (80, "Actual"), (100, "Actual")], "subscription budget")
    return rep.emit()


def mode_gone():
    rep = Report("after destroy")
    data = _stdin_json()
    rep.check("resource group no longer exists", data.get("exists") is False, str(data.get("exists")))
    res = data.get("resources", [])
    rep.check("no resource carries the project tag", res == [], "%d resource(s)" % len(res))
    subs = [b.get("name") for b in data.get("sub_budgets", {}).get("value", [])]
    rep.check("subscription budget is still in place", SUB_BUDGET_NAME in subs)
    rep.check("no RG budget left at subscription scope", RG_BUDGET_NAME not in subs)
    return rep.emit()


MODES = {
    "static": mode_static, "selftest": mode_selftest, "models": mode_models,
    "plan": mode_plan, "rg": mode_rg, "budget": mode_budget,
    "subbudget": mode_subbudget, "gone": mode_gone,
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in MODES:
        print("usage: f1check.py {%s}" % "|".join(MODES), file=sys.stderr)
        sys.exit(2)
    sys.exit(MODES[sys.argv[1]]())
