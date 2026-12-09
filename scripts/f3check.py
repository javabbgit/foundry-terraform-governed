#!/usr/bin/env python3
"""F3 checks for foundry-terraform-governed (gateway integration).

Like f1check.py and f2check.py, this script never calls Terraform, the Azure CLI,
Docker or the gateway. Modes that need live data read JSON from stdin, produced by
a command the human runs; the F3 manual lists every command. Modes:

    static      this repository: F3 files, key script structure, probe, README, permissions
    selftest    reverse tests (planted violations must FAIL)
    gw          the gateway repository (path from GW_DIR, default ~/projects/llm-gateway-governance):
                aliases, policy, team, Compose secret, entrypoint, branch scope, permission files
    egress      jq -n '{same_as_host:..., services_agree:..., cgnat:...}' | ... egress
    smoke       scripts/sync-foundry-key.sh | ... smoke                     (secrets terminal)
    routing     jq -n --argjson probe ... --argjson audit ... '{probe:$probe, audit:$audit}' | ... routing
    matrix      same input shape | ... matrix
    failcases   jq -n '{detector:..., language:..., audit:...}' | ... failcases
    allowlist   scripts/f3probe.py allowlist | ... allowlist
    canary      jq -n '{probe:..., db_hits:..., log_hits:..., dump_bytes:..., log_lines:...}' | ... canary
    litellm     gh api /repos/BerriAI/litellm/security-advisories --paginate | ... litellm
    advisorydb  docker exec ... psql ... (counts only, manual 11.7 B) | ... advisorydb
    cloudstream jq -n --argjson probe ... --argjson audit ... '{probe:$probe, audit:$audit}' | ... cloudstream

Output is Markdown: assertions, counts and PASS / FAIL only. It never prints IDs,
IP addresses or key material. Exit code 1 on any FAIL.
"""
import datetime as _dt
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f1check as f1  # noqa: E402  (shared parsers and the F1 sample sets)
import f2check as f2  # noqa: E402  (key-script lint, smoke parser)

ROOT = f1.ROOT
GW_DIR = os.environ.get("GW_DIR", os.path.expanduser("~/projects/llm-gateway-governance"))
GW_BASE_COMMIT = "968ca53"
GW_V1_TAG_COMMIT = "d37503044453a0d14c142ac6f6c01687b00e0941"
GW_BRANCH = "foundry-integration"
GW_CONTAINER = f2.GW_CONTAINER
ACCOUNT = "ais-ftg-1980bd"          # F2 measured; fixed per subscription (F2-D1)
HOST_RE = re.compile(r"^ais-ftg-[0-9a-f]{6}\.openai\.azure\.com$")
CHAT, EMBED, LOCAL = "chat-foundry", "embed-foundry-ca", "chat-default"
OWN_KEY = "ftg-demo"
TEAM = "foundry-terraform-governed"
TEAM_MODELS = {CHAT, EMBED, LOCAL}
POLICY_VERSION = "2026-11-f3"
EMBED_DIMS = f2.EMBED_DIMS
# Files the gateway branch may change against 968ca53 (D5, F3-D3, F3-D9).
GW_ALLOWED_CHANGES = {
    "litellm/config.yaml", "governance/policy.toml", "governance/org.toml", "docker-compose.yml",
    "litellm/entrypoint.sh", ".claude/settings.json", "scripts/copilot.sh", "AGENTS.md", ".gitignore", "README.md",
    "litellm/governance.py", "litellm/request_guard.py", "tests/test_request_guard.py",   # F4-D12 (GHSA-mr5r)
}

F3_FILES = ["scripts/f3check.py", "scripts/f3probe.py", "scripts/sync-foundry-key.sh"]
KF_1, KF_2, KF_3, KF_4 = f1.KEY_FETCH_PATTERNS

# ------------------------------------------------------------ permission samples
# This repository (additions in F3; F1 / F2 sets are still checked by their own static modes).
MUST_ALLOW_F3 = ["python3 scripts/f3check.py static", "python3 scripts/f3check.py selftest"]
MUST_NOT_AUTO_APPROVE_F3 = [
    "python3 scripts/f3check.py gw", "python3 scripts/f3check.py matrix",
    "python3 scripts/f3check.py static && cat x", "python3 scripts/f3check.py selftest > .claude/settings.json",
    "docker restart " + GW_CONTAINER, "docker compose ps", "curl -s http://127.0.0.1:4000/health/liveliness",
]
MUST_BLOCK_F3 = [
    "scripts/f3probe.py matrix", "./scripts/f3probe.py routing", "python3 scripts/f3probe.py canary",
    "scripts/sync-foundry-key.sh", "GW_DIR=/tmp/x scripts/sync-foundry-key.sh",
    "docker compose exec litellm env", "docker exec -i llm-gateway-governance-postgres-1 psql -U litellm -d litellm",
    "docker inspect " + GW_CONTAINER, "docker compose config",
    "cat ~/projects/llm-gateway-governance/.secrets/p3-keys.json",
    "grep -c x ~/projects/llm-gateway-governance/.secrets/foundry_api_key",
]
COPILOT_MUST_DENY_F3 = ["scripts/f3probe.py matrix", "./scripts/f3probe.py routing", "scripts/sync-foundry-key.sh"]

# Gateway repository (rewritten in F3 by working-rules section 2).
GW_MUST_ALLOW = [
    "git status", "git status --short", "git diff --stat", "git log --oneline -5", "git add -A",
    "git add -- litellm/config.yaml", "docker compose ps", "docker ps",
    "docker compose logs --tail 100 litellm", "docker compose logs --tail 100 presidio-analyzer",
    "python3 -m unittest discover -s tests -v",
]
GW_MUST_BLOCK = [
    "docker compose exec litellm sh", "docker compose exec -T postgres psql -U litellm -d litellm",
    "docker compose exec ollama ollama list", "docker exec -it llm-gateway-governance-litellm-1 env",
    "docker container exec c sh", "docker inspect llm-gateway-governance-litellm-1", "docker compose config",
    "docker compose -f docker-compose.yml config", "docker run --rm -v ./x:/x alpine ls /x",
    "docker compose run --rm litellm sh", "docker cp llm-gateway-governance-litellm-1:/run/x .",
    "docker compose down", "docker compose down -v", "docker volume rm llm-gateway-governance_pg-data",
    "docker system prune -a", "docker rmi x", "docker image rm x",
    "git push", "git push origin foundry-integration", "git tag -a x -m y", "git reset --hard",
    "git add -f .", "git add --force x", "git diff --no-index /dev/null x", "git log -p --output=x",
    "git commit -m x -F f", "git commit --file=f",
    "sudo ls", "apt install jq", "apt-get install jq",
    "bash scripts/gen-secrets.sh", "bash scripts/gen-secrets.sh --anthropic", "bash scripts/gen-env.sh",
    "python3 scripts/p3check.py admin", "python3 scripts/p4check.py mode route", "python3 scripts/p5check.py slim",
    "scripts/sync-foundry-key.sh", "scripts/f3probe.py matrix",
    "cat .secrets/litellm_master_key", "head -c 5 x", "tail -1 x", "less x", "strings x", "xxd x",
    "grep x .secrets/p3-keys.json", "ls .secrets/", "grep x .env.p2-backup",
    "sed -i s/a/b/ .claude/settings.json", "cp x .claude/settings.local.json", "sed -i s/a/b/ scripts/copilot.sh",
]
# Were auto-approved before F3; now each one prompts (or is denied).
GW_MUST_NOT_AUTO_APPROVE = [
    "docker compose restart litellm", "docker compose up -d", "docker compose logs litellm",
    "docker compose logs --tail 100 litellm > x", "docker pull x", "curl -s http://127.0.0.1:4000/health",
    "curl -o x http://example.com", "jq . x", "python3 scripts/p4check.py route", "python3 scripts/audit.py --summary",
    "python3 scripts/demo.py", "bash scripts/demo.sh", "git commit -m x", "git add --fo .", "git commit --fil=x",
    "python3 -c print(1)",
]
GW_FORBIDDEN_ALLOW = ["git add *", "git commit", "git commit *", "curl *", "jq *", "docker compose restart *",
                      "docker compose up -d *", "docker compose logs *"]
GW_COPILOT_MUST_DENY = [
    "docker compose exec litellm sh", "docker exec c sh", "docker inspect c", "docker compose config",
    "git push", "git tag -a x", "git reset --hard", "sudo ls", "apt install jq", "cat x", "head x", "tail x",
    "bash scripts/gen-secrets.sh", "sh scripts/x.sh", "scripts/gen-secrets.sh",
]
GW_PATH_DENY = ["**/.secrets/**", "**/.env", "**/.env.*"]
GW_EXCLUDED = ["docker compose ps", "docker ps", "docker compose logs --tail 100 litellm",
               "docker compose logs --tail 100 postgres", "docker compose logs --tail 100 presidio-analyzer",
               "docker compose logs --tail 100 ollama"]
GW_ENV_DENY = ["GH_TOKEN", "GITHUB_TOKEN", "ANTHROPIC_API_KEY", "ARM_SUBSCRIPTION_ID", "ARM_TENANT_ID",
               "TF_VAR_allowed_ip", "TF_VAR_budget_contact_email"]
GW_CRED_DENY = ["~/.azure", "~/.config/gh", "~/.copilot", "~/.ssh"]


class Report(f1.Report):
    def emit(self):
        now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        out = ["# F3 check: %s" % self.title, "", "Run: %s" % now, "",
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


def _gw_read(rel, gw=None):
    with open(os.path.join(gw or GW_DIR, rel), encoding="utf-8") as fh:
        return fh.read()


# ------------------------------------------------------- key script (F3 part)

def sync_structure(text):
    """F3 structure of sync-foundry-key.sh, on top of f2check.lint_sync."""
    code = [re.sub(r"\s+#\s.*$", "", l) for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]

    def first(pattern):
        return next((i for i, l in enumerate(code) if re.search(pattern, l)), -1)
    pre = first(r'echo "gw-precheck=ok"')
    key = first(r'FOUNDRY_KEY="\$\(az cognitiveservices account ' + re.escape(KF_1))
    kvm = first(r'echo "kv-match=yes"')
    bearer = first(r'Authorization: Bearer')
    ino = first(r'inode_before="\$\(stat -c %i "\$gw_secret"\)"')
    write = first(r"""printf '%s' "\$FOUNDRY_KEY" > "\$gw_secret\"""")
    same = first(r'stat -c %i "\$gw_secret"\)" == "\$inode_before"')
    restart = first(r'docker restart "\$GW_CONTAINER"')
    health = first(r'echo "gw-health=healthy"')
    order = [pre, key, kvm, bearer, ino, write, same, restart, health]
    res = [
        ("key script: gateway pre-check, key read, vault, Bearer check, in-place write, restart, health, in that order",
         all(i >= 0 for i in order) and order == sorted(order), " ".join(str(i) for i in order)),
        ("key script: the gateway file is checked as regular, mode 600, owned, git-ignored before the key is read",
         all(re.search(p, text) for p in (r'\[\[ -f "\$gw_secret" && ! -L "\$gw_secret" \]\]',
                                          r'stat -c %a "\$gw_secret"\)" == 600', r'check-ignore -q \.secrets/foundry_api_key'))
         and 0 <= pre < key, ""),
        ("key script: the gateway config must name the F2 account before anything is written",
         bool(re.search(r'grep -qF "https://\$account\.openai\.azure\.com" "\$GW/litellm/config\.yaml"', text)), ""),
        ("key script: restarts exactly %s and nothing else" % GW_CONTAINER,
         len(re.findall(r"\bdocker restart\b", text)) == 1 and ('GW_CONTAINER="%s"' % GW_CONTAINER) in text, ""),
    ]
    return res


def probe_lint(text):
    problems = []
    code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    for bad in ("subprocess", "os.system", "os.popen", "shutil", "socket.", "exec(", "eval("):
        if bad in code:
            problems.append("uses " + bad)
    for m in re.finditer(r"open\(([^)]*)\)", code):
        if re.search(r"""['"][wax+]""", m.group(1)):
            problems.append("opens a file for writing")
    if "p3-keys.json" not in code:
        problems.append("does not read keys from p3-keys.json")
    if re.search(r"print\([^)]*(content|messages|key)\b", code):
        problems.append("prints content, messages or a key")
    if "ASCIINEMA_REC" not in code:
        problems.append("does not refuse to run inside a recording")
    if '"content_nonempty"' not in code:
        problems.append("answer text summary missing")
    return problems


# ----------------------------------------------------------------- static mode

def mode_static():
    rep = Report("static (F3 additions, this repository)")
    missing = [f for f in F3_FILES if not os.path.exists(os.path.join(ROOT, f))]
    rep.check("F3 files present (%d)" % len(F3_FILES), not missing, ", ".join(missing))
    rep.check("sync-foundry-key.sh and f3probe.py are executable",
              all(os.access(os.path.join(ROOT, f), os.X_OK) for f in ("scripts/sync-foundry-key.sh", "scripts/f3probe.py")))
    script = _read("scripts/sync-foundry-key.sh")
    problems = f2.lint_sync(script)
    rep.check("sync-foundry-key.sh passes the key lint (f2check.lint_sync, F3 forms)", not problems,
              "; ".join(problems) if problems else "clean")
    rep.add(sync_structure(script))
    problems = probe_lint(_read("scripts/f3probe.py"))
    rep.check("f3probe.py: stdlib HTTP only, writes no file, prints no content or key", not problems, "; ".join(problems))

    readme = _read("README.md")
    needles = ["chat-foundry", "embed-foundry-ca", "sync-foundry-key.sh", "f3probe.py",
               "## Limitations", "## Provenance & originality"]
    absent = [n for n in needles if n not in readme]
    rep.check("README covers F3 and keeps the required sections", not absent, ", ".join(absent))

    cs = f1.parse_settings(_read(".claude/settings.json"))
    bad = []
    for c in MUST_ALLOW_F3:
        hits = f1.claude_matches(cs["allow"], c)
        if not hits:
            bad.append(c + " (no allow rule)")
        elif f1.claude_matches(cs["deny"], c):
            bad.append(c + " (hit by deny)")
        elif any("*" in h for h in hits):
            bad.append(c + " (allowed by a wildcard rule)")
    rep.check("settings.json pre-approves f3check static / selftest by exact rule only", not bad,
              "; ".join(bad) if bad else "%d samples" % len(MUST_ALLOW_F3))
    auto = [c for c in MUST_NOT_AUTO_APPROVE_F3 if f1.claude_matches(cs["allow"], c) and not f1.claude_matches(cs["deny"], c)]
    rep.check("other f3check modes, gateway commands and chained commands are not auto-approved", not auto,
              "auto-approved: " + "; ".join(auto) if auto else "%d samples" % len(MUST_NOT_AUTO_APPROVE_F3))
    leaks = [c for c in MUST_BLOCK_F3 if not f1.claude_matches(cs["deny"], c)]
    rep.check("settings.json denies every F3 must-block sample", not leaks,
              "not denied: " + "; ".join(leaks) if leaks else "%d samples" % len(MUST_BLOCK_F3))
    excl = (cs["data"].get("sandbox") or {}).get("excludedCommands") or []
    rep.check("F3 adds no unsandboxed command", not any(re.search(r"f3|docker|sync-foundry", e) for e in excl),
              "%d excluded commands" % len(excl))
    cp = f1.parse_copilot(_read("scripts/copilot.sh"))
    auto = [c for c in MUST_BLOCK_F3 + MUST_NOT_AUTO_APPROVE_F3 if f1.copilot_auto_approved(cp, c)]
    rep.check("copilot.sh auto-approves no F3 sample", not auto,
              "auto-approved: " + "; ".join(auto) if auto else "%d samples" % (len(MUST_BLOCK_F3) + len(MUST_NOT_AUTO_APPROVE_F3)))
    miss = [c for c in COPILOT_MUST_DENY_F3 if not f1.copilot_matches(cp["deny"], c)]
    rep.check("copilot.sh hard-denies f3probe.py (both spellings) and the key script", not miss, "; ".join(miss))

    targets = f1.check_scripts_to_scan()
    hits = f1.scan_key_fetch(targets)
    rep.check("check scripts (f3check.py included) contain no key-fetch commands", not hits,
              "%d file(s) scanned" % len(targets) if not hits else
              "hits: " + ", ".join("%s:%d" % (os.path.relpath(p, ROOT), n) for p, n in hits))
    return rep.emit()


# --------------------------------------------------------------- gateway mode

def parse_model_list(yaml_text):
    """{model_name: {"litellm_params": {...}, "model_info": {...}}} for this repository's fixed config layout."""
    out, cur, section = {}, None, None
    for raw in yaml_text.splitlines():
        line = re.sub(r"\s+#.*$", "", raw.rstrip())
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^\s*-\s*model_name:\s*(\S+)\s*$", line)
        if m:
            cur, section = m.group(1), None
            out[cur] = {"litellm_params": {}, "model_info": {}}
            continue
        if re.match(r"^\S", line):
            cur = None
            continue
        if cur is None:
            continue
        m = re.match(r"^\s{4}(litellm_params|model_info):\s*$", line)
        if m:
            section = m.group(1)
            continue
        m = re.match(r"^\s{6}(\w+):\s*(.+?)\s*$", line)
        if m and section:
            out[cur][section][m.group(1)] = m.group(2).strip().strip('"')
    return out


def _price(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def alias_findings(models):
    res = []
    chat, emb = models.get(CHAT), models.get(EMBED)
    root = "https://%s.openai.azure.com" % ACCOUNT
    for name, d, model, base_model, jur in ((CHAT, chat, "azure/gpt-oss-120b", None, "GLOBAL"),
                                            (EMBED, emb, "azure/text-embedding-3-small", "azure/text-embedding-3-small", "CA")):
        if not d:
            res.append(("alias %s exists" % name, False, "missing"))
            continue
        lp, mi = d["litellm_params"], d["model_info"]
        ok = lp.get("model") == model and lp.get("api_base") == root and lp.get("api_version") == "v1" \
            and lp.get("api_key") == "os.environ/FOUNDRY_API_KEY" and mi.get("base_model") == base_model \
            and mi.get("jurisdiction") == jur
        res.append(("%s: %s on the F2 account (v1 surface), base_model, jurisdiction %s" % (name, model, jur), ok,
                    "%s / %s / %s / %s" % (lp.get("model"), lp.get("api_version"), mi.get("base_model"), mi.get("jurisdiction"))))
        res.append(("%s: api_base is the account root, without /openai/v1 (LiteLLM appends it)" % name,
                    "/openai" not in (lp.get("api_base") or ""), lp.get("api_base", "")))
    if chat:
        lp = chat["litellm_params"]
        res.append(("chat-foundry drops unsupported sampling params, passes the minimal reasoning default through "
                    "and carries its own prices",
                    lp.get("drop_params") == "true" and lp.get("reasoning_effort") == "minimal"
                    and "reasoning_effort" in lp.get("allowed_openai_params", "")
                    and _price(lp.get("input_cost_per_token")) > 0 and _price(lp.get("output_cost_per_token")) > 0, ""))
    if emb:
        res.append(("embed-foundry-ca is declared as an embedding model", emb["model_info"].get("mode") == "embedding", ""))
    cloud = [n for n, d in models.items() if "FOUNDRY_API_KEY" in d["litellm_params"].get("api_key", "")]
    res.append(("only the two Foundry aliases use the Foundry key", sorted(cloud) == sorted([CHAT, EMBED]), ", ".join(cloud)))
    return res


def policy_findings(gw):
    """Run the gateway's own policy code on the new policy: the D6 rows, cell by cell."""
    res = []
    sys.path.insert(0, os.path.join(gw, "litellm"))
    try:
        import importlib
        pp = importlib.import_module("pii_policy")
        pol = pp.load_policy(os.path.join(gw, "governance", "policy.toml"))
    except Exception as e:  # noqa: BLE001
        return [("gateway policy loads", False, type(e).__name__)]
    finally:
        sys.path.pop(0)
    res.append(("policy version %s, enforcement full" % POLICY_VERSION,
                pol.version == POLICY_VERSION and pol.enforcement == "full", "%s / %s" % (pol.version, pol.enforcement)))
    res.append(("jurisdictions: GLOBAL = approved, CA = local; existing ones unchanged",
                pol.jurisdictions.get("GLOBAL") == "approved" and pol.jurisdictions.get("CA") == "local"
                and pol.jurisdictions.get("US") == "approved" and pol.jurisdictions.get("CN") == "unapproved"
                and pol.jurisdictions.get("local") == "local" and pol.default_class == "unapproved", ""))
    counts = {"none": {}, "general": {"PERSON": 1}, "high": {"CA_SIN": 1}}
    expect = {  # D6: (jurisdiction, column) -> (action, rule)
        ("GLOBAL", "none"): ("pass", "R4"), ("GLOBAL", "general"): ("redact", "R5"), ("GLOBAL", "high"): ("reroute", "R6"),
        ("GLOBAL", "detector"): ("reroute", "R6"), ("GLOBAL", "language"): ("reroute", "R6"),
        ("CA", "none"): ("pass", "R1"), ("CA", "general"): ("pass", "R2"), ("CA", "high"): ("pass", "R3"),
        ("CA", "detector"): ("pass", "R3"), ("CA", "language"): ("pass", "R3"),
    }
    bad = []
    for (jur, col), want in expect.items():
        d = pp.decide(pol, requested=CHAT if jur == "GLOBAL" else EMBED, jurisdiction=jur,
                      counts=counts.get(col, {}), detector_ok=(col != "detector"), language_ok=(col != "language"),
                      allowed_models=TEAM_MODELS)
        if (d.action, d.rule) != want or (d.action == "reroute" and d.target != LOCAL):
            bad.append("%s/%s=%s %s" % (jur, col, d.action, d.rule))
    res.append(("D6 matrix: 2 Foundry rows x 5 columns decided as specified (gateway's own decide())", not bad,
                "; ".join(bad) if bad else "10 cells"))
    d = pp.decide(pol, requested=CHAT, jurisdiction="GLOBAL", counts=counts["high"], detector_ok=True, language_ok=True,
                  allowed_models={CHAT, EMBED})
    res.append(("without chat-default on the allow-list a high-sensitivity chat-foundry request is blocked (R10)",
                d.action == "block" and d.rule == pol.block_rule, "%s %s" % (d.action, d.rule)))
    return res


def org_findings(text):
    import tomllib
    org = tomllib.loads(text)
    teams = {t["alias"]: t for t in org.get("team", [])}
    t = teams.get(TEAM)
    res = [("team %s exists" % TEAM, t is not None, "")]
    if t:
        res.append(("team allow-list = chat-foundry, embed-foundry-ca, chat-default (reroute target)",
                    set(t.get("models", [])) == TEAM_MODELS and len(t.get("models", [])) == 3, ", ".join(t.get("models", []))))
        res.append(("team has a budget, a duration and a rate limit",
                    isinstance(t.get("max_budget"), (int, float)) and 0 < t["max_budget"] <= 5
                    and bool(t.get("budget_duration")) and bool(t.get("rpm_limit")),
                    "$%s / %s / %s RPM" % (t.get("max_budget"), t.get("budget_duration"), t.get("rpm_limit"))))
        keys = [k.get("alias") for k in t.get("key", [])]
        res.append(("team has the key %s, inheriting the team allow-list" % OWN_KEY,
                    OWN_KEY in keys and not any(k.get("models") for k in t.get("key", [])), ", ".join(keys)))
    others = [a for a, x in teams.items() if a != TEAM and ({CHAT, EMBED} & set(x.get("models", [])))]
    res.append(("no other team is given a Foundry alias", not others, ", ".join(others)))
    return res


def compose_findings(compose, entry):
    m = re.search(r"^  litellm:\n(.*?)(?=^  \S|^\S)", compose, re.S | re.M)
    svc = m.group(1) if m else ""
    sec = re.search(r"^\s+secrets:\s*\[(.*?)\]", svc, re.M)
    names = [x.strip() for x in sec.group(1).split(",")] if sec else []
    top = re.search(r"^secrets:\n(.*)\Z", compose, re.S | re.M)
    return [
        ("litellm mounts the foundry_api_key secret (and keeps the four existing ones)",
         names == ["litellm_master_key", "litellm_salt_key", "postgres_password", "anthropic_api_key", "foundry_api_key"],
         ", ".join(names)),
        ("top-level secret foundry_api_key reads ./.secrets/foundry_api_key",
         bool(top) and re.search(r"^  foundry_api_key:\n    file: \./\.secrets/foundry_api_key\s*$", top.group(1), re.M) is not None, ""),
        ("no Foundry key in the litellm environment block", "FOUNDRY" not in svc.split("secrets:")[0], ""),
        ("entrypoint exports FOUNDRY_API_KEY from the secret, unset when empty",
         'FOUNDRY_API_KEY="$(secret foundry_api_key)"' in entry
         and 'if [ -n "$FOUNDRY_API_KEY" ]; then export FOUNDRY_API_KEY; else unset FOUNDRY_API_KEY; fi' in entry, ""),
    ]


def gw_permission_findings(settings_text, copilot_text):
    res = []
    cs = f1.parse_settings(settings_text)
    leaks = [c for c in GW_MUST_BLOCK if not f1.claude_matches(cs["deny"], c)]
    res.append(("gateway settings.json denies every must-block sample (docker exec etc., no exception)", not leaks,
                "not denied: " + "; ".join(leaks) if leaks else "%d samples" % len(GW_MUST_BLOCK)))
    broken = [c for c in GW_MUST_ALLOW if not f1.claude_matches(cs["allow"], c) or f1.claude_matches(cs["deny"], c)]
    res.append(("gateway settings.json pre-approves the read-only set and no deny swallows it", not broken,
                "; ".join(broken) if broken else "%d samples" % len(GW_MUST_ALLOW)))
    auto = [c for c in GW_MUST_NOT_AUTO_APPROVE if f1.claude_matches(cs["allow"], c) and not f1.claude_matches(cs["deny"], c)]
    res.append(("formerly auto-approved commands now prompt or are denied", not auto,
                "auto-approved: " + "; ".join(auto) if auto else "%d samples" % len(GW_MUST_NOT_AUTO_APPROVE)))
    broad = [a for a in cs["allow"] if a in GW_FORBIDDEN_ALLOW or a.startswith("git commit")]
    res.append(("no broad allow rule (git add / commit, curl, jq, restart, up, logs *)", not broad, ", ".join(broad)))
    miss = [g for g in GW_PATH_DENY if g not in cs["Read"] or g not in cs["Edit"]]
    res.append(("gateway settings.json denies Read and Edit on secret paths", not miss, ", ".join(miss)))
    miss = [g for g in f1.REQUIRED_EDIT_DENY if g not in cs["Edit"]]
    res.append(("gateway settings.json denies editing the permission files", not miss, ", ".join(miss)))
    perms = cs["data"].get("permissions", {})
    res.append(("gateway: bypass and auto mode disabled", perms.get("disableBypassPermissionsMode") == "disable"
                and perms.get("disableAutoMode") == "disable" and perms.get("defaultMode", "default") == "default", ""))
    sb = cs["data"].get("sandbox") or {}
    res.append(("gateway sandbox enabled, required, prompts, no unsandboxed retry",
                sb.get("enabled") is True and sb.get("failIfUnavailable") is True
                and sb.get("autoAllowBashIfSandboxed") is False and sb.get("allowUnsandboxedCommands") is False, ""))
    net = sb.get("network") or {}
    res.append(("gateway sandbox pre-allows no network domain",
                "allowedDomains" in net and not net.get("allowedDomains") and "strictAllowlist" not in net, ""))
    excl = sb.get("excludedCommands") or []
    bad = [e for e in excl if e not in cs["allow"] or e.split()[0] in f1.NEVER_EXCLUDE or f1.claude_matches(cs["deny"], e)
           or "*" in e]
    res.append(("gateway unsandboxed commands: exact read-only docker rules only", not bad and sorted(excl) == sorted(GW_EXCLUDED),
                "bad: " + ", ".join(bad) if bad else "%d commands" % len(excl)))
    creds = sb.get("credentials") or {}
    files = {x.get("path") for x in creds.get("files", []) if x.get("mode") == "deny"}
    envs = {x.get("name") for x in creds.get("envVars", []) if x.get("mode") == "deny"}
    miss = [x for x in GW_CRED_DENY if x not in files] + [x for x in GW_ENV_DENY if x not in envs]
    res.append(("gateway sandbox hides 4 credential paths and 7 variables", not miss, ", ".join(miss)))

    cp = f1.parse_copilot(copilot_text)
    miss = [c for c in GW_COPILOT_MUST_DENY if not f1.copilot_matches(cp["deny"], c)]
    res.append(("gateway copilot.sh hard-denies the core set (docker as a whole)", not miss, "; ".join(miss)))
    auto = [c for c in GW_MUST_BLOCK + GW_MUST_NOT_AUTO_APPROVE if f1.copilot_auto_approved(cp, c)]
    res.append(("gateway copilot.sh auto-approves nothing but git status", cp["allow"] == ["git status"] and not auto,
                ", ".join(cp["allow"]) + ("; auto: " + "; ".join(auto) if auto else "")))
    miss = [g for g in GW_PATH_DENY if g not in cp["read"] or g not in cp["write"]]
    miss += [g for g in f1.REQUIRED_EDIT_DENY if g not in cp["write"]]
    res.append(("gateway copilot.sh denies read / write on secret paths and writing the permission files", not miss, ", ".join(miss)))
    refused = f1.copilot_refused_flags(copilot_text)
    guard = [f for f in f1.BYPASS_FLAGS if f not in refused or (f != "--yolo" and f + "=*" not in refused)]
    res.append(("gateway copilot.sh refuses rule-bypass flags and disables built-in MCP",
                not guard and "exec copilot --disable-builtin-mcps " in copilot_text, ", ".join(guard)))
    return res


def _git(gw, *args):
    return subprocess.run(["git", "-C", gw] + list(args), capture_output=True, text=True)


def gw_git_findings(gw):
    res = []
    branch = _git(gw, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    res.append(("gateway is on phase-f3 or %s" % GW_BRANCH, branch in ("phase-f3", GW_BRANCH), branch))
    base = _git(gw, "merge-base", "--is-ancestor", GW_BASE_COMMIT, "HEAD").returncode == 0
    res.append(("branch starts from %s (D5)" % GW_BASE_COMMIT, base, ""))
    changed = set(_git(gw, "diff", "--name-only", GW_BASE_COMMIT).stdout.split())
    changed |= {l[3:] for l in _git(gw, "status", "--porcelain").stdout.splitlines() if l[3:]}
    extra = sorted(changed - GW_ALLOWED_CHANGES)
    res.append(("only approved files differ from %s" % GW_BASE_COMMIT, not extra,
                "extra: " + ", ".join(extra) if extra else "%d file(s) changed" % len(changed)))
    tag = _git(gw, "rev-parse", "v1.0^{commit}").stdout.strip()
    res.append(("tag v1.0 untouched", tag == GW_V1_TAG_COMMIT, tag[:7]))
    ign = _git(gw, "check-ignore", "-q", "--no-index", ".secrets/foundry_api_key").returncode == 0
    res.append((".secrets/foundry_api_key is git-ignored", ign, ""))
    not_ign = [p for p in f1.SANDBOX_PLACEHOLDERS if _git(gw, "check-ignore", "-q", "--no-index", p).returncode != 0]
    res.append(("sandbox placeholder dotfiles are ignored", not not_ign, ", ".join(not_ign)))
    tracked = [t for t in _git(gw, "ls-files").stdout.splitlines() if re.search(r"(^|/)\.secrets/|(^|/)\.env$|\.env\.(?!example)", t)]
    res.append(("no .secrets / .env file tracked", not tracked, ", ".join(tracked)))
    return res


def mode_gw():
    gw = GW_DIR
    rep = Report("gateway repository (%s)" % os.path.basename(gw.rstrip("/")))
    if not os.path.isdir(os.path.join(gw, ".git")):
        rep.check("gateway repository found", False, "set GW_DIR")
        return rep.emit()
    rep.add(gw_git_findings(gw))
    rep.add(alias_findings(parse_model_list(_gw_read("litellm/config.yaml", gw))))
    rep.add(policy_findings(gw))
    rep.add(org_findings(_gw_read("governance/org.toml", gw)))
    rep.add(advisory_precondition_findings(_gw_read("litellm/config.yaml", gw), _gw_read("governance/org.toml", gw),
                                           _gw_read("docker-compose.yml", gw)))
    rep.add(guard_findings(gw))
    rep.add(compose_findings(_gw_read("docker-compose.yml", gw), _gw_read("litellm/entrypoint.sh", gw)))
    rep.add(gw_permission_findings(_gw_read(".claude/settings.json", gw), _gw_read("scripts/copilot.sh", gw)))
    readme = _gw_read("README.md", gw)
    absent = [n for n in ("## Limitations", "## Provenance & originality", CHAT, EMBED) if n not in readme]
    rep.check("gateway README has Limitations, Provenance & originality and the Foundry section", not absent, ", ".join(absent))
    agents = _gw_read("AGENTS.md", gw)
    absent = [n for n in ("docker compose exec", "docker inspect", "f3probe.py", "sync-foundry-key.sh") if n not in agents]
    rep.check("gateway AGENTS.md states the new docker and key-script rules", not absent, ", ".join(absent))
    return rep.emit()


# ------------------------------------------------------------- stdin modes

def _stdin_json():
    raw = sys.stdin.read()
    if not raw.strip():
        print("Nothing on stdin.", file=sys.stderr)
        sys.exit(2)
    return json.loads(raw)


def egress_findings(e):
    return [
        ("two public-IP services agree on the host's IPv4", e.get("services_agree") is True, str(e.get("services_agree"))),
        ("host IPv4 is not CGNAT", e.get("cgnat") is False, str(e.get("cgnat"))),
        ("gateway container leaves through the same public IPv4 as the host (D7 allows one IP)",
         e.get("same_as_host") is True, str(e.get("same_as_host"))),
    ]


def mode_egress():
    rep = Report("gateway container egress (D7)")
    rep.add(egress_findings(_stdin_json()))
    return rep.emit()


def smoke_findings(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    def has(prefix):
        return any(l.startswith(prefix) for l in lines)
    res = list(f2.smoke_findings(text))
    res += [
        ("gateway file and config pre-checks passed", has("gw-precheck=ok") and has("gw-config=ok"), ""),
        ("the v1 surface accepts the key as a Bearer token (the way LiteLLM sends it)", has("bearer http=200"), ""),
        ("key written to the gateway secret in place (same inode, mode 600) and read back equal",
         has("gw-write=ok inode=kept mode=600"), ""),
        ("gateway container restarted and healthy", has("gw-restart=ok container=" + GW_CONTAINER) and has("gw-health=healthy"), ""),
    ]
    return res


def mode_smoke():
    rep = Report("key sync, smoke test and gateway restart")
    raw = sys.stdin.read()
    rep.add(smoke_findings(raw))
    return rep.emit()


def _calls(probe):
    return {c.get("case"): c for c in (probe or {}).get("calls", [])}


def _audit(rows):
    return {r.get("call_id"): r for r in rows or [] if r.get("call_id")}


def _row(call, audit):
    return audit.get(call.get("x-litellm-call-id"), {}) if call else {}


def routing_findings(d):
    calls, audit = _calls(d.get("probe")), _audit(d.get("audit"))
    res = []
    chat = [calls.get("routing-chat"), calls.get("routing-chat-plain")]
    emb = calls.get("routing-embed")
    res.append(("both aliases answer 200 (3 calls)", all(c and c.get("status") == 200 for c in chat + [emb]),
                ", ".join(str((c or {}).get("status")) for c in chat + [emb])))
    res.append(("client temperature + max_tokens accepted on chat-foundry (dropped / mapped by the gateway)",
                bool(chat[0]) and chat[0].get("status") == 200, ""))
    hosts = {(c or {}).get("x-litellm-model-api-base", "") for c in chat + [emb]}
    res.append(("all three calls went to the Foundry account host", len(hosts) == 1 and all(HOST_RE.match(h) for h in hosts),
                ", ".join(sorted(hosts))))
    groups = [(c or {}).get("x-litellm-model-group") for c in chat + [emb]]
    res.append(("model group header names the alias", groups == [CHAT, CHAT, EMBED], ", ".join(map(str, groups))))
    res.append(("embedding has %d dimensions" % EMBED_DIMS, (emb or {}).get("dims") == EMBED_DIMS, str((emb or {}).get("dims"))))
    rows = [_row(c, audit) for c in chat + [emb]]
    served = [r.get("served_model") for r in rows]
    res.append(("audit served_model tells the two deployments apart", served == [CHAT, CHAT, EMBED]
                and all(r.get("outcome") == "success" for r in rows), ", ".join(map(str, served))))
    res.append(("audit rows carry the F3 policy version", bool(rows) and all(r.get("policy_version") == POLICY_VERSION for r in rows), ""))
    empty = [c.get("case") for c in chat if c and not c.get("content_nonempty")]
    if empty:
        res.append(("information: chat answers with empty text (reasoning used the token budget)", True, ", ".join(empty)))
    return res


MATRIX_EXPECT = {  # case -> (action, rule, level, routed, served, redacted>0)
    "matrix-chat-none": ("pass", "R4", "none", CHAT, CHAT, False),
    "matrix-chat-general": ("redact", "R5", "general", CHAT, CHAT, True),
    "matrix-chat-high": ("reroute", "R6", "high", LOCAL, LOCAL, False),
    "matrix-embed-none": ("pass", "R1", "none", EMBED, EMBED, False),
    "matrix-embed-general": ("pass", "R2", "general", EMBED, EMBED, False),
    "matrix-embed-high": ("pass", "R3", "high", EMBED, EMBED, False),
}


def _cell(case, call, row, want):
    action, rule, level, routed, served, redacted = want
    ok = bool(call) and call.get("status") == 200 and call.get("x-governance-action") == action \
        and row.get("action") == action and row.get("rule") == rule and row.get("level") == level \
        and row.get("routed_model") == routed and row.get("served_model") == served and row.get("outcome") == "success" \
        and ((row.get("redacted") or 0) > 0) == redacted
    detail = "%s %s %s -> %s / served %s" % (row.get("action"), row.get("rule"), row.get("level"),
                                             row.get("routed_model"), row.get("served_model"))
    return ok, detail


def matrix_findings(d):
    calls, audit = _calls(d.get("probe")), _audit(d.get("audit"))
    res = []
    for case, want in MATRIX_EXPECT.items():
        ok, detail = _cell(case, calls.get(case), _row(calls.get(case), audit), want)
        res.append(("%s: %s %s, level %s, answered by %s" % (case, want[0], want[1], want[2], want[4]), ok, detail))
    high = _row(calls.get("matrix-embed-high"), audit)
    res.append(("embedding path: audit row level=high and passed to the Regional deployment (D6)",
                high.get("level") == "high" and high.get("action") == "pass" and high.get("served_model") == EMBED, ""))
    return res


FAIL_EXPECT = {
    ("detector", "chat"): ("reroute", "R6", LOCAL, "detector_unavailable"),
    ("detector", "embed"): ("pass", "R3", EMBED, "detector_unavailable"),
    ("language", "chat"): ("reroute", "R6", LOCAL, "language_unsupported"),
    ("language", "embed"): ("pass", "R3", EMBED, "language_unsupported"),
}


def failcases_findings(d):
    audit = _audit(d.get("audit"))
    res = []
    for (reason, kind), (action, rule, served, why) in FAIL_EXPECT.items():
        call = _calls(d.get(reason)).get("fail-%s-%s" % (reason, kind))
        row = _row(call, audit)
        ok = bool(call) and call.get("status") == 200 and row.get("action") == action and row.get("rule") == rule \
            and row.get("reason") == why and row.get("level") == "high" and row.get("served_model") == served
        if reason == "detector":
            ok = ok and row.get("detector_status") in ("unavailable", "timeout", "error")
        else:
            ok = ok and row.get("language") not in (None, "en")
        res.append(("%s x %s: %s %s, reason %s, answered by %s" % (reason, kind, action, rule, why, served), ok,
                    "%s %s %s %s" % (row.get("action"), row.get("rule"), row.get("reason"), row.get("served_model"))))
    return res


DIRECT_CASE = "allow-ftg-chat-default-direct"


def allowlist_findings(probe):
    calls = _calls(probe)
    want = ["allow-marketing-chat-foundry", "allow-underwriting-embed-foundry", "allow-ftg-chat-cloud", "allow-ftg-chat-deepseek"]
    res = []
    for case in want:
        c = calls.get(case) or {}
        res.append(("%s rejected (401 / 403)" % case, c.get("status") in (401, 403), str(c.get("status"))))
    d = calls.get(DIRECT_CASE) or {}
    res.append(("known, by design: %s answered 200 by the local model (chat-default is on the list only as "
                "the reroute target; direct calls pass too, no residency risk)" % DIRECT_CASE,
                d.get("status") == 200 and d.get("x-litellm-model-group") == "chat-default",
                "%s %s" % (d.get("status"), d.get("x-litellm-model-group"))))
    want = want + [DIRECT_CASE]
    missing = [c for c in want if c in calls and "no key" in str(calls[c].get("error", ""))]
    res.append(("probe found a virtual key for every team", not missing, ", ".join(missing)))
    return res


def canary_findings(d):
    probe = d.get("probe") or {}
    calls = probe.get("calls", [])
    marker = probe.get("marker", "")
    return [
        ("canary marker generated by the probe", bool(re.match(r"^f3canary-[0-9a-f]{16}$", marker)), ""),
        ("three canary calls answered 200 (pass, redact, embedding)",
         len(calls) == 3 and all(c.get("status") == 200 for c in calls), ", ".join(str(c.get("status")) for c in calls)),
        ("database dump was searched (non-empty)", isinstance(d.get("dump_bytes"), int) and d["dump_bytes"] > 0,
         "%s KB" % (d.get("dump_bytes", 0) // 1024 if isinstance(d.get("dump_bytes"), int) else "?")),
        ("container logs were searched (non-empty)", isinstance(d.get("log_lines"), int) and d["log_lines"] > 0,
         "%s lines" % d.get("log_lines")),
        ("marker not in the gateway database", d.get("db_hits") == 0, str(d.get("db_hits"))),
        ("marker not in any container log", d.get("log_hits") == 0, str(d.get("log_hits"))),
    ]


def _mode(title, fn):
    def run():
        rep = Report(title)
        rep.add(fn(_stdin_json()))
        return rep.emit()
    return run


# ------------------------------------------------------- LiteLLM advisories

LITELLM_PINNED = "1.106.12"   # F3 execution: raised from 1.106.2 for GHSA-2rwg-2wh4-7c4f and GHSA-4xm2-x5g5-wc8q

# Advisories that still list the pinned version but whose preconditions this gateway does not meet.
# gw mode asserts the preconditions that can be read from the repository (advisory_precondition_findings);
# advisorydb asserts the ones held in the LiteLLM database.
ADVISORY_NOT_APPLICABLE = {
    "GHSA-w5h5-479w-p5hx": "JWT / SSO email fallback; the gateway has no JWT or SSO sign-in",
    "GHSA-2364-6whj-g7vx": "needs an internal_user account; the gateway has a proxy admin and team virtual keys only",
    "GHSA-fjxr-j47c-4x2x": "needs an internal_user or internal_user_viewer account; proxy admin and team keys only",
    "GHSA-wpm4-hgr2-xjwr": "needs team or key router_settings fallbacks saved by a team admin; none exist",
    "GHSA-mpqq-3cc5-fgh2": "range data '>= 1.86.0' is open-ended but patches are 1.84.4 / 1.85.3 / 1.86.3; "
                           "1.106.x strips 'Bearer ' before hashing logged keys (checked in source)",
}


# Advisories that do apply to the pinned version and that the gateway itself mitigates (F4-D12: no fix on the
# 1.106 line). gw mode asserts the guard is in the gateway repository and behaves (guard_findings); the F4
# manual's live probe records the refusal through the running gateway (docs/f4_guard.md).
ADVISORY_MITIGATED = {
    "GHSA-mr5r-2ffj-28wp": "SSRF through the Gemini managed-agents routes; the gateway's governance hook refuses "
                           "those call types and any request carrying api_base / base_url (request_guard.py)",
}


def _ver(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) + (0,) * (3 - len(re.findall(r"\d+", v)[:3]))


def in_range(version, rng):
    """True when version satisfies a GitHub advisory range such as '>= 1.81.16, < 1.83.7'."""
    v = _ver(version)
    for part in [p.strip() for p in (rng or "").split(",") if p.strip()]:
        m = re.match(r"^(>=|<=|>|<|=)?\s*v?([\d.]+)", part)
        if not m:
            return True  # unreadable range: count it as affected, a human looks
        op, bound = m.group(1) or "=", _ver(m.group(2))
        if not {"=": v == bound, ">=": v >= bound, "<=": v <= bound, ">": v > bound, "<": v < bound}[op]:
            return False
    return True


def _same_line_patch(version, patched):
    """True when one of the patched versions is on the pinned version's major.minor line and not above it."""
    v = _ver(version)
    for p in re.split(r"[,\s]+", patched or ""):
        if re.match(r"^v?\d+\.\d+", p):
            pv = _ver(p)
            if pv[:2] == v[:2] and v >= pv:
                return True
    return False


def advisory_findings(items, version=LITELLM_PINNED, not_applicable=None, mitigated=None):
    """Branch-aware: an advisory is fixed for the pinned version when a patch on the same major.minor line
    is at or below it, even if other branches' ranges (e.g. '< 1.108.6') still list the version."""
    na = ADVISORY_NOT_APPLICABLE if not_applicable is None else not_applicable
    mi = ADVISORY_MITIGATED if mitigated is None else mitigated
    covering, seen = {}, 0
    for a in items or []:
        if a.get("state", "published") != "published":
            continue
        ranges, fixed = [], False
        for vul in a.get("vulnerabilities") or []:
            pkg = (vul.get("package") or {}).get("name", "")
            if pkg.lower() not in ("litellm", "litellm-proxy-extras"):
                continue
            seen += 1
            if _same_line_patch(version, vul.get("patched_versions", "")):
                fixed = True
            if in_range(version, vul.get("vulnerable_version_range", "")):
                ranges.append(vul.get("vulnerable_version_range"))
        if ranges and not fixed:
            covering[a.get("ghsa_id")] = "%s %s %s" % (a.get("ghsa_id"), a.get("severity"), " | ".join(ranges))
    open_ = [d for g, d in covering.items() if g not in na and g not in mi]
    known = ["%s (%s)" % (g, na[g]) for g in covering if g in na]
    res = [
        ("advisory list read (%d package entries)" % seen, seen > 0, ""),
        ("no applicable published advisory covers litellm %s (same-line patches count as fixed)" % version, not open_,
         "; ".join(open_)),
    ]
    if known:
        res.append(("known, not applicable to this gateway: %d advisory(ies) still list %s" % (len(known), version),
                    True, "; ".join(known)))
    guarded = ["%s (%s)" % (g, mi[g]) for g in covering if g in mi]
    if guarded:
        res.append(("known, applies to %s and mitigated in the gateway: %d advisory(ies)" % (version, len(guarded)),
                    True, "; ".join(guarded)))
    return res


GUARD_CALL = '        refused = request_guard.refusal(call_type, data)\n'
GUARD_AGENT_CALLS = ("acreate_agent", "alist_agents", "aget_agent", "adelete_agent", "alist_agent_versions")


def guard_findings(gw):
    """ADVISORY_MITIGATED: the gateway's own request_guard refuses the managed-agents calls and a caller-chosen
    destination, passes ordinary calls, and the governance hook asks it first and answers 403 (F4-D12)."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("f4_request_guard", os.path.join(gw, "litellm", "request_guard.py"))
        rg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rg)
    except Exception as e:  # noqa: BLE001
        return [("gateway request guard loads (GHSA-mr5r)", False, type(e).__name__)]
    target = "http://127.0.0.1:9"
    refused = [c for c in GUARD_AGENT_CALLS if rg.refusal(c, {"litellm_params_template": {"api_key": "x"}})]
    dest = [k for k in ("api_base", "base_url") if rg.refusal("acompletion", {"model": LOCAL, k: target})
            and rg.refusal("acompletion", {"model": LOCAL, "litellm_params_template": {k: target}})]
    normal = [c for c in ("acompletion", "aembedding")
              if rg.refusal(c, {"model": CHAT, "messages": [{"role": "user", "content": "hi"}], "input": "x"})]
    try:
        hook = _gw_read("litellm/governance.py", gw)
    except OSError:
        hook = ""
    start = hook.find("    async def async_pre_call_hook(")
    ends = [i for i in (hook.find("\n    def ", start + 1), hook.find("\n    async def ", start + 1)) if i > 0]
    body = "" if start < 0 else hook[start:min(ends)] if ends else hook[start:]
    i_guard, i_policy = body.find("\n" + GUARD_CALL), body.find("\n        if POLICY is None:\n")
    hook_ok = "\nimport request_guard" in hook and hook.count("\n" + GUARD_CALL) == hook.count(GUARD_CALL) == 1 \
        and 0 <= i_guard < i_policy and "status_code=403" in body[i_guard:i_policy]   # whole lines, 8 spaces
    return [
        ("request guard refuses the 5 managed-agents call types (GHSA-mr5r)", len(refused) == 5, "%d of 5" % len(refused)),
        ("request guard refuses api_base / base_url in the body and in litellm_params_template", len(dest) == 2,
         ", ".join(dest)),
        ("request guard passes ordinary chat and embedding calls", not normal, ", ".join(normal)),
        ("governance hook asks the guard first and answers 403, before the policy check", hook_ok, ""),
    ]


def litellm_findings(items, gw=None):
    """litellm mode: the advisory rows, plus guard_findings on the gateway whenever an advisory counts as
    mitigated there, so this mode cannot pass on a gateway without the guard (F4-D12)."""
    res = advisory_findings(items)
    if any("mitigated in the gateway" in name for name, _, _ in res):
        res += guard_findings(gw or GW_DIR)
    return res


def _service_block(compose_text, name):
    m = re.search(r"(?ms)^  %s:\n(.*?)(?=^  [A-Za-z0-9_-]+:\n|^[A-Za-z]|\Z)" % re.escape(name), compose_text or "")
    return m.group(1) if m else ""


def advisory_precondition_findings(config_text, org_text, compose_text=None):
    """The repository-readable preconditions behind ADVISORY_NOT_APPLICABLE. The database-held ones
    (user roles, saved router_settings) are asserted by the advisorydb mode (review-r6 R6-3)."""
    res = [
        ("advisory preconditions: no JWT or SSO sign-in in config.yaml (GHSA-w5h5)",
         not re.search(r"(?i)jwt|\bsso", config_text), ""),
        ("advisory preconditions: no team or key router_settings / fallbacks in org.toml (GHSA-wpm4)",
         not re.search(r"(?i)router_settings|fallbacks", org_text), ""),
        ("advisory preconditions: org.toml defines no user accounts or roles (GHSA-2364, GHSA-fjxr)",
         not re.search(r"(?i)\[\[\s*user|user_role|internal_user", org_text), ""),
    ]
    if compose_text is not None:
        block = _service_block(compose_text, "litellm")
        res.append(("advisory preconditions: the litellm service sets no JWT / SSO / OAuth variable and loads no env_file "
                    "(GHSA-w5h5)", bool(block) and not re.search(r"(?i)jwt|sso|oauth|client_id|client_secret|env_file", block),
                    "" if block else "litellm service not found in docker-compose.yml"))
    return res


# The database-held preconditions (review-r6 R6-3). The human pipes one psql query (counts only) into
# `f3check.py advisorydb`; the manual gives the command.
NON_ADMIN_ROLES = ("internal_user", "internal_user_viewer")


def advisorydb_findings(d):
    roles = d.get("users_by_role")
    known = isinstance(roles, dict)
    roles = roles if known else {}
    bad = {r: n for r, n in roles.items() if r in NON_ADMIN_ROLES and n}
    other = {r: n for r, n in roles.items() if r not in NON_ADMIN_ROLES + ("proxy_admin", "(none)")}
    nums = ("sso_users", "teams_router_settings", "keys_router_settings", "teams_metadata_fallbacks", "keys_metadata_fallbacks")
    have = all(isinstance(d.get(k), int) for k in nums)
    res = [
        ("database query returned all counts", known and have, ", ".join(k for k in nums if not isinstance(d.get(k), int))),
        ("no internal_user / internal_user_viewer accounts in the user table (GHSA-2364, GHSA-fjxr)", known and not bad,
         ", ".join("%s=%s" % kv for kv in sorted(roles.items()))),
        ("no SSO-linked users (GHSA-w5h5)", d.get("sso_users") == 0, str(d.get("sso_users"))),
        ("no saved router_settings on teams or keys (GHSA-wpm4)",
         d.get("teams_router_settings") == 0 and d.get("keys_router_settings") == 0,
         "teams %s, keys %s" % (d.get("teams_router_settings"), d.get("keys_router_settings"))),
        ("no fallbacks in team or key metadata (GHSA-wpm4)",
         d.get("teams_metadata_fallbacks") == 0 and d.get("keys_metadata_fallbacks") == 0,
         "teams %s, keys %s" % (d.get("teams_metadata_fallbacks"), d.get("keys_metadata_fallbacks"))),
    ]
    if other:
        res.append(("information: other user roles present (not a precondition of the five advisories)", True,
                    ", ".join("%s=%s" % kv for kv in sorted(other.items()))))
    return res


# The Anthropic path on the upgraded LiteLLM (review-r6 R6-2): one plain and one streamed R5 request
# through chat-cloud with the marketing key, plus the audit rows for that key.
CLOUD, CLOUD_KEY = "chat-cloud", "mkt-copywriter"


def cloudstream_findings(d):
    calls, audit = _calls(d.get("probe")), _audit(d.get("audit"))
    res = []
    for case, streamed in (("cloud-redact-plain", False), ("cloud-redact-stream", True)):
        c = calls.get(case) or {}
        row = _row(c, audit)
        res.append(("%s: 200, redact R5 on chat-cloud" % case,
                    c.get("status") == 200 and c.get("x-governance-action") == "redact" and c.get("x-governance-rule") == "R5"
                    and c.get("x-litellm-model-group") == CLOUD,
                    "%s %s %s %s" % (c.get("status"), c.get("x-governance-action"), c.get("x-governance-rule"),
                                     c.get("x-litellm-model-group"))))
        res.append(("%s: answer has the name restored and no placeholder left" % case,
                    bool(c.get("content_nonempty")) and c.get("name_restored") is True and c.get("placeholder_left") is False
                    and (not streamed or (c.get("stream_chunks") or 0) > 0),
                    "restored %s, placeholder %s, chunks %s" % (c.get("name_restored"), c.get("placeholder_left"),
                                                                c.get("stream_chunks"))))
        res.append(("%s: audit row redact R5, redacted > 0, served by chat-cloud, F3 policy%s" %
                    (case, ", stream = true" if streamed else ""),
                    row.get("action") == "redact" and row.get("rule") == "R5" and (row.get("redacted") or 0) > 0
                    and row.get("served_model") == CLOUD and row.get("outcome") == "success"
                    and row.get("policy_version") == POLICY_VERSION and (not streamed or row.get("stream") is True),
                    "%s %s redacted=%s served=%s stream=%s" % (row.get("action"), row.get("rule"), row.get("redacted"),
                                                              row.get("served_model"), row.get("stream"))))
    return res


# ------------------------------------------------------------- selftest mode

def _fails(findings, needle):
    hit = [ok for name, ok, _ in findings if needle in name]
    return bool(hit) and not all(hit)


def _all_pass(findings):
    return all(ok for _, ok, _ in findings)


def _good_probe(cases, extra=None):
    calls = []
    for i, (case, alias, status) in enumerate(cases):
        c = {"case": case, "alias": alias, "status": status, "x-litellm-call-id": "c%d" % i,
             "x-litellm-model-group": alias, "x-litellm-model-api-base": ACCOUNT + ".openai.azure.com"}
        c.update((extra or {}).get(case, {}))
        calls.append(c)
    return {"calls": calls}


def mode_selftest():
    rep = Report("selftest (reverse tests)")
    rep.check("scanner finds nothing in f3check.py itself", f1.scan_key_fetch([os.path.abspath(__file__)]) == [])

    script = _read("scripts/sync-foundry-key.sh")
    rep.check("repository key script passes lint and structure", f2.lint_sync(script) == [] and _all_pass(sync_structure(script)),
              "; ".join(f2.lint_sync(script)))
    for label, extra in [
        ("docker exec into the gateway", 'docker exec "$GW_CONTAINER" env'),
        ("docker inspect", 'docker inspect "$GW_CONTAINER"'),
        ("another gateway secret written", "printf x > \"$GW/.secrets/anthropic_api_key\""),
        ("gateway file replaced with mv", 'mv "$gw_secret.new" "$gw_secret"'),
        ("second key write elsewhere", "printf '%s' \"$FOUNDRY_KEY\" > \"$gw_secret\""),
        ("restart of another container", "docker restart llm-gateway-governance-postgres-1 >/dev/null"),
        ("curl body to a file", 'curl -s -o /tmp/body "$base/models"'),
    ]:
        rep.check("key script reverse test: %s -> flagged" % label, f2.lint_sync(script + "\n" + extra + "\n") != [])
    reordered = script.replace('docker restart "$GW_CONTAINER" >/dev/null', ':', 1) + '\ndocker restart "$GW_CONTAINER" >/dev/null\n'
    rep.check("key script reverse test: restart moved before / without the health wait -> FAIL",
              _fails(sync_structure(reordered.replace('echo "gw-health=healthy"', ': healthy', 1)), "in that order"))
    probe = _read("scripts/f3probe.py")
    rep.check("probe passes its lint", probe_lint(probe) == [], "; ".join(probe_lint(probe)))
    rep.check("probe reverse test: subprocess / file write / content print -> flagged",
              probe_lint(probe + "\nimport subprocess\n") != [] and probe_lint(probe + "\nopen('x', 'w')\n") != []
              and probe_lint(probe + "\nprint(msg['content'])\n") != [])

    cfg = """model_list:
  - model_name: chat-foundry
    litellm_params:
      model: azure/gpt-oss-120b
      api_base: https://%s.openai.azure.com
      api_version: v1
      api_key: os.environ/FOUNDRY_API_KEY
      reasoning_effort: minimal
      drop_params: true
      allowed_openai_params: ["reasoning_effort"]
      input_cost_per_token: 0.00000015
      output_cost_per_token: 0.0000006
    model_info:
      jurisdiction: GLOBAL
  - model_name: embed-foundry-ca
    litellm_params:
      model: azure/text-embedding-3-small
      api_base: https://%s.openai.azure.com
      api_version: v1
      api_key: os.environ/FOUNDRY_API_KEY
    model_info:
      base_model: azure/text-embedding-3-small
      jurisdiction: CA
      mode: embedding
router_settings:
  num_retries: 0
""" % (ACCOUNT, ACCOUNT)
    rep.check("alias checks pass on a synthetic config", _all_pass(alias_findings(parse_model_list(cfg))),
              "; ".join(n for n, ok, _ in alias_findings(parse_model_list(cfg)) if not ok))
    bad = cfg.replace("https://%s.openai.azure.com\n      api_version: v1\n      api_key: os.environ/FOUNDRY_API_KEY\n      reasoning"
                      % ACCOUNT, "https://%s.openai.azure.com/openai/v1\n      api_version: v1\n      api_key: os.environ/FOUNDRY_API_KEY\n      reasoning" % ACCOUNT, 1)
    rep.check("alias reverse test: api_base ending in /openai/v1 -> FAIL", _fails(alias_findings(parse_model_list(bad)), "account root"))
    bad = cfg.replace("jurisdiction: CA", "jurisdiction: GLOBAL")
    rep.check("alias reverse test: embedding labelled GLOBAL -> FAIL", _fails(alias_findings(parse_model_list(bad)), "embed-foundry-ca:"))
    bad = cfg.replace("      input_cost_per_token: 0.00000015\n", "", 1)
    rep.check("alias reverse test: chat-foundry without its own input price -> FAIL",
              _fails(alias_findings(parse_model_list(bad)), "carries its own prices"))

    org = '[[team]]\nalias = "%s"\nmodels = ["chat-foundry", "embed-foundry-ca"]\nmax_budget = 1.0\nbudget_duration = "30d"\nrpm_limit = 30\n' % TEAM
    rep.check("org reverse test: allow-list without chat-default -> FAIL", _fails(org_findings(org), "team allow-list"))
    org2 = org.replace('"embed-foundry-ca"]', '"embed-foundry-ca", "chat-default"]') + '\n[[team]]\nalias = "marketing"\nmodels = ["chat-foundry"]\n'
    rep.check("org reverse test: another team given chat-foundry -> FAIL", _fails(org_findings(org2), "no other team"))

    compose = ("services:\n  litellm:\n    image: x\n    secrets: [litellm_master_key, litellm_salt_key, postgres_password, anthropic_api_key]\n"
               "volumes:\n  pg-data:\n\nsecrets:\n  anthropic_api_key:\n    file: ./.secrets/anthropic_api_key\n")
    rep.check("compose reverse test: secret not mounted -> FAIL", _fails(compose_findings(compose, ""), "mounts the foundry_api_key"))

    gws = {"permissions": {"allow": ["Bash(git status)", "Bash(docker compose exec ollama ollama *)", "Bash(curl *)"],
                           "deny": ["Bash(git push *)"]}}
    f = gw_permission_findings(json.dumps(gws), "ALLOW=(\n  'shell(git status)'\n  'shell(curl)'\n)\nDENY=(\n)\n")
    rep.check("gateway permission reverse test: the old drifted style -> FAIL",
              _fails(f, "denies every must-block") and _fails(f, "no broad allow") and _fails(f, "auto-approves nothing"))
    rep.check("exact gateway rule 'docker compose logs --tail 100 litellm' does not cover a redirect",
              not f1.claude_matches(["docker compose logs --tail 100 litellm"], "docker compose logs --tail 100 litellm > .claude/x"))
    rep.check("deny 'docker *exec*' covers every spelling of exec",
              all(f1.claude_matches(["docker *exec*"], c) for c in
                  ("docker exec c sh", "docker compose exec litellm sh", "docker container exec c sh", "docker compose -f x exec -T p psql")))

    rep.check("egress reverse test: container leaves through another IP -> FAIL",
              _fails(egress_findings({"services_agree": True, "cgnat": False, "same_as_host": False}), "same public IPv4"))
    ok = ("gw-precheck=ok\naccount=a kv=k chat=gpt-oss-120b embed=text-embedding-3-small\ngw-config=ok\nkey-read=ok length=84\n"
          "kv-write=ok\nkv-match=yes\nchat http=200 model=gpt-oss-120b total_tokens=120\n"
          "embed http=200 model=text-embedding-3-small dims=1536\nbearer http=200\ngw-write=ok inode=kept mode=600\n"
          "gw-restart=ok container=%s\ngw-health=healthy\nsync-foundry-key: done\n" % GW_CONTAINER)
    rep.check("smoke checks pass on a good transcript", _all_pass(smoke_findings(ok)))
    rep.check("smoke reverse test: Bearer refused -> FAIL", _fails(smoke_findings(ok.replace("bearer http=200", "bearer http=401")), "Bearer"))

    rprobe = _good_probe([("routing-chat", CHAT, 200), ("routing-chat-plain", CHAT, 200), ("routing-embed", EMBED, 200)],
                         {"routing-embed": {"dims": EMBED_DIMS}, "routing-chat": {"content_nonempty": True},
                          "routing-chat-plain": {"content_nonempty": True}})
    raudit = [{"call_id": "c0", "served_model": CHAT, "outcome": "success", "policy_version": POLICY_VERSION},
              {"call_id": "c1", "served_model": CHAT, "outcome": "success", "policy_version": POLICY_VERSION},
              {"call_id": "c2", "served_model": EMBED, "outcome": "success", "policy_version": POLICY_VERSION}]
    rep.check("routing checks pass on a synthetic run", _all_pass(routing_findings({"probe": rprobe, "audit": raudit})),
              "; ".join(n for n, ok, _ in routing_findings({"probe": rprobe, "audit": raudit}) if not ok))
    raudit[2]["served_model"] = CHAT
    rep.check("routing reverse test: embedding served by the chat alias -> FAIL",
              _fails(routing_findings({"probe": rprobe, "audit": raudit}), "served_model"))

    cases = list(MATRIX_EXPECT)
    mprobe = _good_probe([(c, CHAT if "chat" in c else EMBED, 200) for c in cases],
                         {c: {"x-governance-action": w[0]} for c, w in MATRIX_EXPECT.items()})
    maudit = [{"call_id": "c%d" % i, "action": w[0], "rule": w[1], "level": w[2], "routed_model": w[3], "served_model": w[4],
               "outcome": "success", "redacted": 1 if w[5] else 0} for i, w in enumerate(MATRIX_EXPECT.values())]
    rep.check("matrix checks pass on a synthetic run", _all_pass(matrix_findings({"probe": mprobe, "audit": maudit})))
    maudit[2]["served_model"] = CHAT
    maudit[2]["action"] = "pass"
    rep.check("matrix reverse test: high-sensitivity chat sent to Foundry -> FAIL",
              _fails(matrix_findings({"probe": mprobe, "audit": maudit}), "matrix-chat-high"))

    fprobe_d = _good_probe([("fail-detector-chat", CHAT, 200), ("fail-detector-embed", EMBED, 200)])
    fprobe_l = _good_probe([("fail-language-chat", CHAT, 200), ("fail-language-embed", EMBED, 200)])
    for c in fprobe_l["calls"]:
        c["x-litellm-call-id"] = "l" + c["x-litellm-call-id"]
    faudit = [{"call_id": "c0", "action": "reroute", "rule": "R6", "reason": "detector_unavailable", "level": "high",
               "served_model": LOCAL, "detector_status": "unavailable", "language": "en"},
              {"call_id": "c1", "action": "pass", "rule": "R3", "reason": "detector_unavailable", "level": "high",
               "served_model": EMBED, "detector_status": "unavailable", "language": "en"},
              {"call_id": "lc0", "action": "reroute", "rule": "R6", "reason": "language_unsupported", "level": "high",
               "served_model": LOCAL, "detector_status": "skipped", "language": "fr"},
              {"call_id": "lc1", "action": "pass", "rule": "R3", "reason": "language_unsupported", "level": "high",
               "served_model": EMBED, "detector_status": "skipped", "language": "fr"}]
    fd = {"detector": fprobe_d, "language": fprobe_l, "audit": faudit}
    rep.check("failcases checks pass on a synthetic run", _all_pass(failcases_findings(fd)))
    faudit[1]["action"], faudit[1]["rule"], faudit[1]["served_model"] = "reroute", "R6", LOCAL
    rep.check("failcases reverse test: Regional rerouted on detector failure (fallback not chosen) -> FAIL",
              _fails(failcases_findings(fd), "detector x embed"))

    aprobe = {"calls": [{"case": c, "status": 401} for c in ("allow-marketing-chat-foundry", "allow-underwriting-embed-foundry",
                                                              "allow-ftg-chat-cloud", "allow-ftg-chat-deepseek")]}
    aprobe["calls"].append({"case": DIRECT_CASE, "status": 200, "x-litellm-model-group": "chat-default"})
    rep.check("allowlist checks pass on a synthetic run", _all_pass(allowlist_findings(aprobe)))
    aprobe["calls"][0]["status"] = 200
    rep.check("allowlist reverse test: marketing reaches chat-foundry -> FAIL", _fails(allowlist_findings(aprobe), "marketing"))
    aprobe["calls"][0]["status"] = 401
    aprobe["calls"][-1]["status"] = 401
    rep.check("allowlist reverse test: direct chat-default rejected (list differs from the manual) -> FAIL",
              _fails(allowlist_findings(aprobe), "known, by design"))

    adv = [{"ghsa_id": "GHSA-x", "severity": "critical", "state": "published",
            "vulnerabilities": [{"package": {"name": "litellm"}, "vulnerable_version_range": ">= 1.81.16, < 1.83.7",
                                 "patched_versions": "1.83.7"}]},
           {"ghsa_id": "GHSA-branch", "severity": "high", "state": "published",
            "vulnerabilities": [{"package": {"name": "litellm"}, "vulnerable_version_range": "< 1.106.9", "patched_versions": "1.106.9"},
                                {"package": {"name": "litellm"}, "vulnerable_version_range": "< 1.108.6", "patched_versions": "1.108.6"}]}]
    rep.check("advisory checks pass when ranges miss %s or a same-line patch covers it" % LITELLM_PINNED,
              _all_pass(advisory_findings(adv, not_applicable={})))
    rep.check("advisory reverse test: same advisory on version 1.106.2 (below the 1.106.9 patch) -> FAIL",
              _fails(advisory_findings(adv, version="1.106.2", not_applicable={}), "no applicable"))
    adv.append({"ghsa_id": "GHSA-na", "severity": "high", "state": "published",
                "vulnerabilities": [{"package": {"name": "litellm"}, "vulnerable_version_range": "< 1.110.0", "patched_versions": "1.110.0"}]})
    f = advisory_findings(adv, not_applicable={"GHSA-na": "test reason"})
    rep.check("advisory listed as not applicable -> PASS with a 'known, not applicable' row",
              _all_pass(f) and any("known, not applicable" in n for n, _, _ in f))
    rep.check("advisory reverse test: the same advisory without a not-applicable entry -> FAIL",
              _fails(advisory_findings(adv, not_applicable={}), "no applicable"))
    f = advisory_findings(adv, not_applicable={}, mitigated={"GHSA-na": "test mitigation"})
    rep.check("advisory listed as mitigated -> PASS with a 'mitigated in the gateway' row",
              _all_pass(f) and any("mitigated in the gateway" in n for n, _, _ in f))
    mr5r = [dict(adv[-1], ghsa_id="GHSA-mr5r-2ffj-28wp")]
    rep.check("advisory reverse test: GHSA-mr5r-2ffj-28wp without its mitigation entry -> FAIL",
              _fails(advisory_findings(mr5r, not_applicable={}, mitigated={}), "no applicable")
              and _all_pass(advisory_findings(mr5r, not_applicable={})))
    rep.check("GHSA-mr5r-2ffj-28wp is listed as mitigated, not as not applicable",
              "GHSA-mr5r-2ffj-28wp" in ADVISORY_MITIGATED and "GHSA-mr5r-2ffj-28wp" not in ADVISORY_NOT_APPLICABLE)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "litellm"))
        good = ("def refusal(c, d):\n    if \"agent\" in str(c):\n        return \"agent\"\n"
                "    t = d.get(\"litellm_params_template\") if isinstance(d, dict) else None\n"
                "    for s in (d, t):\n"
                "        if isinstance(s, dict) and (s.get(\"api_base\") or s.get(\"base_url\")):\n"
                "            return \"destination\"\n    return None\n")
        hook = ("import pii_redact\nimport request_guard\n\nclass P:\n    def __init__(self):\n"
                "        if POLICY is None:\n            pass\n\n"
                "    async def async_pre_call_hook(self, u, c, data, call_type):\n" + GUARD_CALL
                + "        if refused:\n            raise HTTPException(status_code=403)\n\n        if POLICY is None:\n")

        def guard(rg_text, hook_text):
            for name, text in (("request_guard.py", rg_text), ("governance.py", hook_text)):
                with open(os.path.join(tmp, "litellm", name), "w", encoding="utf-8") as fh:
                    fh.write(text)
            return guard_findings(tmp)
        rep.check("guard checks pass on a synthetic guard and hook", _all_pass(guard(good, hook)))
        rep.check("litellm mode reverse test: GHSA-mr5r applies and the gateway has no guard -> FAIL",
                  _all_pass(litellm_findings(mr5r, gw=tmp))
                  and _fails(litellm_findings(mr5r, gw=os.path.join(tmp, "missing")), "request guard loads"))
        pre, sep, post = hook.replace(GUARD_CALL, "").rpartition("        if POLICY is None:\n")
        late = pre + sep + GUARD_CALL + post   # after the hook's own policy check only
        rep.check("guard reverse test: agents let through / guard asked after the policy check / guard missing -> FAIL",
                  _fails(guard(good.replace('\"agent\" in', '\"nothing\" in'), hook), "5 managed-agents")
                  and _fails(guard(good, late), "asks the guard first")
                  and _fails(guard("raise ImportError\n", hook), "loads"))
        rep.check("guard reverse test: guard only after the hook's own policy check, or only in __init__ -> FAIL "
                  "(__init__ checks POLICY earlier in the file)",
                  _fails(guard(good, hook.replace(GUARD_CALL, "", 1) + GUARD_CALL + "        status_code=403\n"),
                         "asks the guard first")
                  and _fails(guard(good, hook.replace(GUARD_CALL, "", 1).replace(
                      "    def __init__(self):\n", "    def __init__(self):\n" + GUARD_CALL + "        status_code=403\n", 1)),
                      "asks the guard first"))
    rep.check("advisory reverse test: JWT setting in config.yaml / fallbacks in org.toml / a user role -> FAIL",
              _fails(advisory_precondition_findings("general_settings:\n  enable_jwt_auth: true\n", ""), "JWT")
              and _fails(advisory_precondition_findings("", "[[team]]\nrouter_settings = {fallbacks = []}\n"), "router_settings")
              and _fails(advisory_precondition_findings("", "[[user]]\nuser_role = \"internal_user\"\n"), "user accounts"))

    good_compose = "services:\n  litellm:\n    environment:\n      STORE_MODEL_IN_DB: \"False\"\n  postgres:\n    image: x\n"
    rep.check("advisory preconditions pass on a compose file without SSO variables",
              _all_pass(advisory_precondition_findings("", "", good_compose)))
    rep.check("advisory reverse test: an OAuth client ID in the litellm service environment -> FAIL",
              _fails(advisory_precondition_findings("", "", good_compose.replace("STORE_MODEL_IN_DB", "GOOGLE_CLIENT_ID")),
                     "OAuth"))
    gdb = {"users_by_role": {"proxy_admin": 2}, "sso_users": 0, "teams_router_settings": 0, "keys_router_settings": 0,
           "teams_metadata_fallbacks": 0, "keys_metadata_fallbacks": 0}
    rep.check("advisorydb checks pass on a proxy-admin-only database", _all_pass(advisorydb_findings(gdb)))
    rep.check("advisorydb reverse test: an internal_user account / saved router_settings / missing count -> FAIL",
              _fails(advisorydb_findings(dict(gdb, users_by_role={"proxy_admin": 1, "internal_user": 1})), "internal_user")
              and _fails(advisorydb_findings(dict(gdb, keys_router_settings=1)), "router_settings")
              and _fails(advisorydb_findings({k: v for k, v in gdb.items() if k != "sso_users"}), "all counts"))
    ok_c = {"status": 200, "x-governance-action": "redact", "x-governance-rule": "R5", "x-litellm-model-group": "chat-cloud",
            "content_nonempty": True, "name_restored": True, "placeholder_left": False}
    cs = {"probe": {"calls": [dict(ok_c, case="cloud-redact-plain", **{"x-litellm-call-id": "p"}),
                              dict(ok_c, case="cloud-redact-stream", stream_chunks=12, **{"x-litellm-call-id": "s"})]},
          "audit": [{"call_id": "p", "action": "redact", "rule": "R5", "redacted": 1, "served_model": "chat-cloud",
                     "outcome": "success", "policy_version": POLICY_VERSION, "stream": False},
                    {"call_id": "s", "action": "redact", "rule": "R5", "redacted": 1, "served_model": "chat-cloud",
                     "outcome": "success", "policy_version": POLICY_VERSION, "stream": True}]}
    rep.check("cloudstream checks pass on a synthetic run", _all_pass(cloudstream_findings(cs)))
    bad = json.loads(json.dumps(cs))
    bad["probe"]["calls"][1]["placeholder_left"] = True
    rep.check("cloudstream reverse test: a placeholder left in the streamed answer -> FAIL",
              _fails(cloudstream_findings(bad), "cloud-redact-stream: answer"))

    cprobe = {"marker": "f3canary-0123456789abcdef", "calls": [{"status": 200}] * 3}
    good = {"probe": cprobe, "db_hits": 0, "log_hits": 0, "dump_bytes": 4096, "log_lines": 100}
    rep.check("canary checks pass on a synthetic run", _all_pass(canary_findings(good)))
    rep.check("canary reverse test: marker found in a log -> FAIL", _fails(canary_findings(dict(good, log_hits=1)), "container log"))
    rep.check("canary reverse test: empty dump (search not done) -> FAIL", _fails(canary_findings(dict(good, dump_bytes=0)), "dump"))
    return rep.emit()


MODES = {
    "static": mode_static, "selftest": mode_selftest, "gw": mode_gw, "egress": mode_egress, "smoke": mode_smoke,
    "routing": _mode("gateway routing to Foundry", routing_findings),
    "matrix": _mode("residency matrix (D6)", matrix_findings),
    "failcases": _mode("detector failure and non-English (D6, D5)", failcases_findings),
    "allowlist": _mode("team allow-lists", allowlist_findings),
    "canary": _mode("no prompt storage (canary)", canary_findings),
    "litellm": _mode("LiteLLM %s against published advisories" % LITELLM_PINNED, litellm_findings),
    "advisorydb": _mode("advisory preconditions held in the LiteLLM database (counts only)", advisorydb_findings),
    "cloudstream": _mode("chat-cloud redaction, plain and streamed, on LiteLLM %s" % LITELLM_PINNED, cloudstream_findings),
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in MODES:
        print("usage: f3check.py {%s}" % "|".join(MODES), file=sys.stderr)
        sys.exit(2)
    sys.exit(MODES[sys.argv[1]]())
