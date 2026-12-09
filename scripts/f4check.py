#!/usr/bin/env python3
"""F4 checks for foundry-terraform-governed (release run, README, ADRs, onboarding, publication).

Like the other f*check scripts it never calls Terraform, the Azure CLI, the gateway or GitHub itself.
Modes that need live data read it from stdin, produced by a command the human runs (F4 manual).

    static              repository: README sections and Results block, ADRs, links, onboarding spec,
                        permission rules added in F4, forbidden word, test IP samples
    selftest            reverse tests (planted problems must FAIL)
    results [--write]   print the README Results block built from docs/; --write replaces it in README.md
    onboard             jq -n '{onboard:..., audit:...}' | ... onboard
    controls            jq -n '{calls:[...]}' | ... controls   (positive controls for the team-isolation test)
    publish             gh api repos/javabbgit/foundry-terraform-governed | ... publish
    gwpublic            git ls-remote --heads --tags origin (gateway repository) | F4_GW_MAIN=<sha> F4_GW_INT=<sha> ... gwpublic

Output is Markdown: assertions, counts and PASS / FAIL only. Exit code 1 on any FAIL. Stdlib only.
"""
import datetime as _dt
from collections import Counter
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import secrets
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f1check as f1  # noqa: E402  (shared parsers and constants, F2-D10)

ROOT = f1.ROOT
POLICY_VERSION = "2026-11-f3"
CHAT, EMBED, LOCAL, CLOUD = "chat-foundry", "embed-foundry-ca", "chat-default", "chat-cloud"
BEGIN, END = "<!-- results:begin -->", "<!-- results:end -->"
README_SECTIONS = ["## What this shows", "## Architecture", "## Results", "## Cost", "## Quick start",
                   "## Onboard a new team", "## Decisions", "## Repository layout", "## How it is built",
                   "## Limitations", "## Provenance & originality"]
ADR_SECTIONS = ["## Status", "## Context", "## Decision", "## Options rejected", "## Consequences", "## Evidence"]
ADR_NUMBERS = ["001", "002", "003", "004", "005", "006"]
# The former employer's name, built from pieces so this file never holds it and can scan itself.
FORBIDDEN = ("m" + "c" + "a" + "p",)
SUMMARY_RE = re.compile(r"^Summary: (PASS|FAIL) \(PASS (\d+), FAIL (\d+), WARN (\d+)\)\s*$", re.M)
SUMMARY_ANY = re.compile(r"^\s*Summary:.*$", re.M)
ASSERTION_ANY = re.compile(r"^[ \t]*\|[ \t]*(PASS|FAIL|WARN)[ \t]*\|", re.M)
ASSERTION_RE = re.compile(ASSERTION_ANY.pattern + r"[ \t]*([^|\s][^|\n]*?)[ \t]*\|[^\n]*\|[ \t]*$", re.M)
MINUTE = r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC"
RUN_RE = re.compile(r"^Run: " + MINUTE + r"[ \t]*$", re.M)
RUN_ANY = re.compile(r"^[ \t]*Run:", re.M)
IPV4_TEXT = re.compile(rb"(?<![0-9])(?<![0-9]\.)((?:[0-9]{1,3}\.){3}[0-9]{1,3})(?![0-9]|\.[0-9])")
TITLE_RE = re.compile(r"^# (F\d check: [^\n]+?)[ \t]*$", re.M)

# README Results table: (claim, how it is checked, result files). One release run, docs/f4_*.md (F4-D3).
RESULTS = [
    ("Infrastructure is code", "Plan gate on the saved plan; apply; a second plan shows no changes; resource group and tags",
     ["docs/f4_plan.md", "docs/f4_apply.md", "docs/f4_rg.md"]),
    ("Deployment type backs the residency claim", "Actual SKUs: embedding Standard (Canada), chat GlobalStandard",
     ["docs/f4_deployments.md", "docs/f4_account.md"]),
    ("Keys stay in the secrets path", "Key read from the account, written to Key Vault, read back, smoke-tested, written in place to the gateway",
     ["docs/f4_smoke.md", "docs/f4_keyvault.md"]),
    ("Least privilege", "Every role assignment compared with the expected list (names and counts only)",
     ["docs/f4_rbac.md"]),
    ("Network open to one address only", "200 with a key from the allowed address; 403 firewall from a second egress",
     ["docs/f4_network.md"]),
    ("Telemetry arrives", "Diagnostic logs from both resources found in Log Analytics after the calls",
     ["docs/f4_telemetry.md"]),
    ("Cost has alerts", "Resource-group budget and the portal-made subscription budget, amounts and thresholds",
     ["docs/f4_budget.md"]),
    ("Usable through the gateway", "Both aliases answer; the audit row names the deployment; client sampling parameters are tolerated",
     ["docs/f4_routing.md"]),
    ("Routing by data residency", "Synthetic PII at three levels against both deployments; audit rows match the matrix",
     ["docs/f4_matrix.md"]),
    ("Detector failure and non-English", "Presidio stopped, then French text: Global reroutes to local, Regional passes",
     ["docs/f4_failcases.md"]),
    ("Team isolation", "Teams without the aliases are refused; the Foundry team cannot reach other cloud models",
     ["docs/f4_allowlist.md"]),
    ("No prompt storage", "A random marker sent three ways is absent from the whole database dump and every container log",
     ["docs/f4_canary.md"]),
    ("One-command onboarding", "A new team from a spec file: created, both aliases answer, other models refused, then removed",
     ["docs/f4_onboard.md"]),
    ("Nothing left after destroy", "Resource group, tagged resources and the three soft-delete lists are empty; subscription budget kept",
     ["docs/f4_destroy.md"]),
]
APPLY_FILE = "docs/f4_apply.md"
PLAN_FILE, DESTROY_FILE = "docs/f4_plan.md", "docs/f4_destroy.md"
CREATE_SUMMARY = "Apply complete! Resources: 11 added, 0 changed, 0 destroyed."
SECOND_PLAN = "Second plan: exit 0 (no changes)"
CREATE_ANY = re.compile(r"^Apply complete! Resources: (\d+) added.*$", re.M)
SECOND_ANY = re.compile(r"^Second plan:.*$", re.M)
APPLY_STARTED = re.compile(r"^F4 apply started (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC\s*$", re.M)
DESTROY_STARTED = re.compile(r"^F4 destroy started (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC\s*$", re.M)
ATTEMPT_RE = re.compile(r"^F4 destroy attempt: state before (\d+), state after (\d+), removed (\d+) \(attempt ([0-9a-f]{8})\)\s*$", re.M)
APPLY_FINISH = re.compile(r"^F4 apply finished .* \(apply exit (\d+)\)\s*$", re.M)
ATTEMPT_ANY = re.compile(r"^F4 destroy attempt:.*$", re.M)
EXPECTED_RESOURCES = 11
# Report writers from the release commands. Earlier phase titles come from their installed
# scripts, using synthetic stdin of the same shape as the release command.
REPORTS = {
    PLAN_FILE: [(2, "plan", {"resource_changes": []})],
    "docs/f4_rg.md": [(1, "rg", {})],
    "docs/f4_deployments.md": [(2, "deployments", [])],
    "docs/f4_account.md": [(2, "account", {})],
    "docs/f4_smoke.md": [(3, "smoke", {})],
    "docs/f4_keyvault.md": [(2, "keyvault", {})],
    "docs/f4_rbac.md": [(2, "rbac", [])],
    "docs/f4_network.md": [(2, "network", {"hp_foundry": 0, "hp_kv": 0, "remote_foundry": 0, "remote_kv": 0})],
    "docs/f4_telemetry.md": [(2, "telemetry", {})],
    "docs/f4_budget.md": [(1, "budget", {"value": []}), (1, "subbudget", {"value": []})],
    "docs/f4_routing.md": [(3, "routing", {"probe": {}, "audit": []})],
    "docs/f4_matrix.md": [(3, "matrix", {"probe": {}, "audit": []})],
    "docs/f4_failcases.md": [(3, "failcases", {"detector": {}, "language": {}, "audit": []})],
    "docs/f4_allowlist.md": [(3, "allowlist", {}), (4, "controls", {})],
    "docs/f4_canary.md": [(3, "canary", {"probe": {}, "db_hits": 0, "log_hits": 0, "dump_bytes": 0, "log_lines": 0})],
    "docs/f4_onboard.md": [(4, "onboard", {})],
    DESTROY_FILE: [(2, "gone", {"rg_exists": False, "tagged": [], "deleted_accounts": [], "deleted_vaults": [],
                              "deleted_workspaces": [], "sub_budgets": {"value": []}})],
}
CONTROLS_TITLE = "positive controls for team isolation"
ONBOARD_TITLE = "one-command onboarding"
F4_TITLES = {"controls": CONTROLS_TITLE, "onboard": ONBOARD_TITLE}
PLAN_HASH = re.compile(r"^Saved plan SHA-256: ([0-9a-f]{64})$", re.M)
APPLIED_PLAN = re.compile(r"^F4 applied plan SHA-256: ([0-9a-f]{64}); report SHA-256: ([0-9a-f]{64})$", re.M)
DESTROY_FINISH = re.compile(r"^F4 destroy finished " + MINUTE
                            + r" \((?:apply exit \d+|attempt recorded late)\)[ \t]*$", re.M)
CLEANUP = re.compile(r"^F4 cleanup verified " + MINUTE + r"; report SHA-256: ([0-9a-f]{64})$", re.M)
ONBOARD_SECONDS = 300            # documented in the manual (4.6, 5.11)


def destroy_attempts_ok(text):
    """Destroy evidence comes from state, written after every attempt, failed ones included. The
    attempts form one chain from 11 resources to none: the first starts at 11, each starts where
    the previous one ended, each line is consistent, and the last leaves nothing in state."""
    found = ATTEMPT_RE.findall(text)
    if len(found) != len(ATTEMPT_ANY.findall(text)):
        return False                                   # a malformed attempt line
    ids = [m[3] for m in found]
    if len(ids) != len(set(ids)):
        return False                                   # the same attempt recorded twice
    rows = [tuple(int(x) for x in m[:3]) for m in found]
    if not rows or rows[0][0] != EXPECTED_RESOURCES or rows[-1][1] != 0:
        return False
    if any(b - a != r or r < 0 for b, a, r in rows):    # an attempt that removed nothing (failed early) is fine
        return False
    return all(rows[i][0] == rows[i - 1][1] for i in range(1, len(rows)))


def apply_file_checks(text):
    """f4_apply.md: exactly one apply of 11 with nothing changed or destroyed, a second plan with no
    changes, and destroy attempts that took state from 11 to 0 (a destroy that failed part-way and
    was finished by the recovery path is still one run)."""
    creates = [m.group(0).rstrip() for m in CREATE_ANY.finditer(text) if int(m.group(1)) > 0]
    seconds = [m.group(0).rstrip() for m in SECOND_ANY.finditer(text)]
    finishes = APPLY_FINISH.findall(text)
    got = (creates == [CREATE_SUMMARY] and finishes == ["0"]) + (seconds == [SECOND_PLAN])
    return got + (1 if destroy_attempts_ok(text) else 0), 3


def _minute(s):
    return _dt.datetime.strptime(s, "%Y-%m-%d %H:%M")


def run_window(apply_text):
    """Apply start, first destroy start and final destroy finish, in evidence order."""
    starts = list(APPLY_STARTED.finditer(apply_text))
    destroys = list(DESTROY_STARTED.finditer(apply_text))
    finishes = list(DESTROY_FINISH.finditer(apply_text))
    if len(starts) != 1 or not destroys or not finishes or not starts[0].start() < destroys[0].start():
        return None
    if finishes[-1].start() < destroys[-1].start():
        return None
    try:
        start = _minute(starts[0][1])
        destroy = _minute(destroys[0][1])
        finished = _minute(finishes[-1][1])
    except ValueError:
        return None
    return (start, destroy, finished) if start <= destroy <= finished else None


def in_window(rel, run, window, body, apply_text):
    """Tie the plan and cleanup to the recorded artifacts, and all other reports to the run."""
    try:
        t = _minute(run)
        start, destroy, finished = window
        if rel == PLAN_FILE:
            applied = APPLIED_PLAN.findall(apply_text)
            return (t <= start and len(applied) == 1 and PLAN_HASH.findall(body) == [applied[0][0]]
                    and applied[0][1] == _report_hash(body))
        if rel == DESTROY_FILE:
            cleanup = CLEANUP.findall(apply_text)
            return (len(cleanup) == 1 and finished <= t <= _minute(cleanup[0][0])
                    and cleanup[0][1] == _report_hash(body))
        return start <= t <= destroy
    except ValueError:
        return False


def _report_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

# Permission samples added in F4 (the earlier sets stay with f1check / f2check / f3check static).
MUST_ALLOW_F4 = ["python3 scripts/f4check.py static", "python3 scripts/f4check.py selftest"]
MUST_NOT_AUTO_APPROVE_F4 = [
    "python3 scripts/f4check.py results --write", "python3 scripts/f4check.py onboard",
    "python3 scripts/f4check.py publish", "python3 scripts/f4check.py static; rm -rf docs",
    "python3 scripts/f4check.py selftest > README.md",
]
MUST_BLOCK_F4 = ["python3 scripts/onboard.py onboarding/analytics.toml", "scripts/onboard.py onboarding/analytics.toml",
                 "./scripts/onboard.py onboarding/analytics.toml --offboard", "python3 scripts/onboard.py --help"]
COPILOT_MUST_DENY_F4 = ["scripts/onboard.py onboarding/analytics.toml", "./scripts/onboard.py --keep"]
STDLIB_ONLY = {"argparse", "json", "math", "os", "re", "stat", "sys", "time", "tomllib", "urllib.error", "urllib.parse",
               "urllib.request"}


class Report(f1.Report):
    def emit(self):
        now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        out = ["# F4 check: %s" % self.title, "", "Run: %s" % now, "",
               "| Result | Assertion | Detail |", "|---|---|---|"]
        for status, name, detail in self.rows:
            out.append("| %s | %s | %s |" % (status, name, str(detail).replace("|", "/")))
        fails = sum(1 for r in self.rows if r[0] == "FAIL")
        passes = sum(1 for r in self.rows if r[0] == "PASS")
        warns = sum(1 for r in self.rows if r[0] == "WARN")
        out += ["", "Summary: %s (PASS %d, FAIL %d, WARN %d)" % ("PASS" if fails == 0 else "FAIL", passes, fails, warns)]
        print("\n".join(out))
        return 1 if fails else 0

    def add(self, findings):
        for name, ok, detail in findings:
            self.check(name, ok, detail)


def _read(rel, root=None):
    with open(os.path.join(root or ROOT, rel), encoding="utf-8", newline="") as fh:
        return fh.read()


def _exists(rel, root=None):
    return os.path.exists(os.path.join(root or ROOT, rel))


# ------------------------------------------------------------ results table

def expected_assertions(rel, root):
    reports = {}
    for phase, mode, sample in REPORTS[rel]:
        if phase == 4:
            findings = (controls_findings if mode == "controls" else onboard_findings)(sample)
            reports["F4 check: " + F4_TITLES[mode]] = {name for name, _, _ in findings}
            continue
        script = os.path.join(root, "scripts", "f%dcheck.py" % phase)
        try:
            r = subprocess.run([sys.executable, script, mode], cwd=root, input=json.dumps(sample),
                               capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return None
        headers = TITLE_RE.findall(r.stdout)
        if r.returncode not in (0, 1) or len(headers) != 1 or not headers[0].startswith("F%d check: " % phase):
            return None
        reports[headers[0]] = {row[2].strip() for row in ASSERTION_RE.finditer(r.stdout)}
    return reports if len(reports) == len(REPORTS[rel]) and all(reports.values()) else None


def row_result(files, root=None):
    """('PASS 12/12' | 'FAIL ...' | 'missing: ...', ok)."""
    root = os.path.abspath(root or ROOT)
    missing = [f for f in files + [APPLY_FILE] if not _exists(f, root)]
    if missing:
        return "missing: " + ", ".join(sorted(set(missing))), False
    apply_text = _read(APPLY_FILE, root)
    window = run_window(apply_text)
    if window is None:
        return "no complete apply and destroy window in " + APPLY_FILE, False
    passes, total, ok = 0, 0, True
    for f in files:
        text = _read(f, root)
        if f == APPLY_FILE:
            got, want = apply_file_checks(text)
            passes += got
            total += want
            ok = ok and got == want
            continue
        expected = expected_assertions(f, root)
        if expected is None:
            return "could not obtain expected report assertions for " + f, False
        headings = list(TITLE_RE.finditer(text))
        if len(headings) != len(expected) or {m[1] for m in headings} != set(expected):
            return "%s does not hold exactly its expected reports" % f, False
        if text[:headings[0].start()].strip():
            return "unexpected text before first report in " + f, False
        for i, heading in enumerate(headings):
            section = text[heading.end():headings[i + 1].start() if i + 1 < len(headings) else len(text)]
            runs = list(RUN_RE.finditer(section))
            summaries = list(SUMMARY_RE.finditer(section))
            if (len(runs) != 1 or len(RUN_ANY.findall(section)) != 1
                    or len(summaries) != 1 or len(SUMMARY_ANY.findall(section)) != 1
                    or runs[0].start() >= summaries[0].start()):
                return "each report must have one Run followed by one well-formed Summary in " + f, False
            status, *counts = summaries[0].groups()
            p, failed, warned = map(int, counts)
            rows = list(ASSERTION_RE.finditer(section))
            observed = Counter(row[1] for row in rows)
            if (len(rows) != len(ASSERTION_ANY.findall(section))
                    or (p, failed, warned) != (observed["PASS"], observed["FAIL"], observed["WARN"])
                    or any(not runs[0].end() <= row.start() < summaries[0].start() for row in rows)):
                return "assertion rows do not match the Summary in " + f, False
            if not expected[heading[1]] <= {row[2].strip() for row in rows}:
                return "report is missing required assertions in " + f, False
            if p == 0:
                return "%s holds a report with no passing assertion" % f, False
            if not in_window(f, runs[0][1], window, text, apply_text):
                return "%s was not produced during this release run" % f, False
            passes += p
            total += p + failed
            ok = ok and status == "PASS" and failed == 0
    return ("PASS %d/%d" % (passes, total) if ok else "FAIL %d/%d" % (passes, total)), ok


def results_block(root=None):
    lines = [BEGIN, "", "| Claim | How it is checked | Result | Evidence |", "| --- | --- | --- | --- |"]
    all_ok = True
    for claim, how, files in RESULTS:
        res, ok = row_result(files, root)
        all_ok = all_ok and ok
        ev = ", ".join("[%s](%s)" % (os.path.basename(f), f) for f in files)
        lines.append("| %s | %s | %s | %s |" % (claim, how, res, ev))
    lines += ["", END]
    return "\n".join(lines), all_ok


def readme_block(readme):
    if readme.count(BEGIN) != 1 or readme.count(END) != 1 or readme.index(BEGIN) > readme.index(END):
        return None
    a, b = readme.index(BEGIN), readme.index(END) + len(END)
    return readme[a:b]


def mode_results(write=False):
    block, ok = results_block()
    if not write:
        print(block)
        return 0 if ok else 1
    readme = _read("README.md")
    cur = readme_block(readme)
    if cur is None:
        print("README.md must hold exactly one %s ... %s pair" % (BEGIN, END), file=sys.stderr)
        return 1
    if not ok:
        print("not writing: some Results rows are not PASS", file=sys.stderr)
        print(block)
        return 1
    a = readme.index(BEGIN)
    with open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(readme[:a] + block + readme[a + len(cur):])
    print("README results block: %d rows written" % len(RESULTS))
    return 0


# ------------------------------------------------------------------ static

def strip_fences(text):
    """The text with every line inside a ``` or ~~~ fenced block blanked (line count unchanged)."""
    out, inside, fence = [], False, ""
    for l in text.split("\n"):
        m = re.match(r"^ {0,3}(`{3,}|~{3,})", l)
        if m and (not inside or (m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence))):
            inside, fence = (not inside), m.group(1)
            out.append("")
            continue
        out.append("" if inside else l)
    return "\n".join(out)


def ipv4s(data):
    """Addresses with numeric boundaries plus every 4-number window of a longer dotted number run."""
    found = [m.group(1).decode() for m in IPV4_TEXT.finditer(data)]
    for run in re.findall(rb"(?<![0-9.])[0-9]{1,3}(?:\.[0-9]{1,3}){4,}(?![0-9])", data):
        parts = run.decode().split(".")
        found += [".".join(parts[i:i + 4]) for i in range(len(parts) - 3)]
    return found


def readme_findings(readme, root=None):
    readme = strip_fences(readme)          # a heading or link inside an example does not count
    res = []
    missing = [s for s in README_SECTIONS if not re.search(r"^" + re.escape(s) + r"\s*$", readme, re.M)]
    res.append(("README has the F4 sections", not missing, ", ".join(missing)))
    cur = readme_block(readme)
    block, ok = results_block(root)
    res.append(("README Results block equals the one built from docs/", cur is not None and cur == block,
                "run: python3 scripts/f4check.py results --write" if cur != block else "%d rows" % len(RESULTS)))
    res.append(("every Results row is PASS", ok, ""))
    links = sorted(set(re.findall(r"\]\(((?:docs|scripts|onboarding|infra)/[^)#\s]+)", readme)))
    broken = [l for l in links if not _exists(l, root)]
    res.append(("README links to repository files resolve", not broken,
                "broken: " + ", ".join(broken) if broken else "%d links" % len(links)))
    return res


def adr_findings(root=None):
    res = []
    adr_dir = os.path.join(root or ROOT, "docs", "adr")
    names = sorted(os.listdir(adr_dir)) if os.path.isdir(adr_dir) else []
    found = {n[:3]: n for n in names if re.match(r"^\d{3}-[a-z0-9-]+\.md$", n)}
    res.append(("ADR-001 to 006 present", all(n in found for n in ADR_NUMBERS),
                "missing: " + ", ".join(n for n in ADR_NUMBERS if n not in found)))
    index = _read("docs/adr/README.md", root) if "README.md" in names else ""
    linked = set(re.findall(r"\]\((\d{3}-[a-z0-9-]+\.md)\)", index))
    res.append(("ADR index links to all six", bool(index) and all(found.get(n) in linked for n in ADR_NUMBERS),
                "%d links" % len(linked)))
    bad_sec, bad_ev = [], []
    for n in ADR_NUMBERS:
        if n not in found:
            continue
        text = strip_fences(_read("docs/adr/" + found[n], root))
        if any(not re.search(r"^" + re.escape(s) + r"\s*$", text, re.M) for s in ADR_SECTIONS):
            bad_sec.append(n)
        m = re.search(r"^## Evidence\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
        ev = m.group(1) if m else ""
        links = re.findall(r"\]\(\.\./((?:[^)#\s])+)", ev)
        if not links:
            bad_ev.append("%s:no evidence link" % n)
        for l in links:
            if not _exists("docs/" + l, root):
                bad_ev.append("%s:%s" % (n, l))
    res.append(("every ADR has Status, Context, Decision, Options rejected, Consequences, Evidence",
                not bad_sec, ", ".join(bad_sec)))
    res.append(("every ADR has at least one evidence link and every evidence link resolves", not bad_ev, ", ".join(bad_ev)))
    return res


def _bytes(t):
    return t if isinstance(t, bytes) else t.encode("utf-8", "replace")


def forbidden_findings(files_text):
    """files_text: {path: bytes or text}. The former employer's name must appear nowhere (binary files too)."""
    hits = [p for p, t in files_text.items()
            if any(w.encode() in _bytes(t).lower() or w in p.lower() for w in FORBIDDEN)]
    return [("former employer's name appears in no tracked file or file name", not hits,
             "%d file(s), names withheld" % len(hits) if hits else "%d files" % len(files_text))]


def tracked_texts(root=None):
    """{path: bytes} for every tracked file (NUL-separated listing, binary files included).
    A file that cannot be read stops static with a FAIL instead of being skipped."""
    r = subprocess.run(["git", "-C", root or ROOT, "ls-files", "-z"], capture_output=True)
    if r.returncode != 0:
        raise SystemExit("git ls-files failed (exit %d)" % r.returncode)
    out, unreadable = {}, []
    for p in [x.decode("utf-8", "surrogateescape") for x in r.stdout.split(b"\0") if x]:
        full = os.path.join(root or ROOT, p)
        if os.path.islink(full):
            out[p] = os.readlink(full).encode("utf-8", "surrogateescape")
            continue
        try:
            with open(full, "rb") as fh:
                out[p] = fh.read()
        except OSError:
            unreadable.append(p)
    return out, unreadable


def is_reserved(ip):
    o = [int(x) for x in ip.split(".")]
    if any(x > 255 for x in o):
        return True
    return (ip in ("127.0.0.1", "0.0.0.0") or o[:3] in ([192, 0, 2], [198, 51, 100], [203, 0, 113])
            or o[0] == 10 or (o[0] == 172 and 16 <= o[1] <= 31) or (o[0] == 192 and o[1] == 168))


def ip_findings(files_text):
    real = {p for p, t in files_text.items()
            for ip in ipv4s(_bytes(t)) + ipv4s(_bytes(p)) if not is_reserved(ip)}
    return [("no non-reserved IPv4 address in tracked files or their names (samples: RFC 5737 / RFC 1918)",
             not real, "%d file(s); names withheld, locate them with f4_selfcheck.py --locate" % len(real) if real else "")]


def load_onboard(path=None):
    spec = importlib.util.spec_from_file_location("onboard", path or os.path.join(ROOT, "scripts", "onboard.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _exercise_onboarding(ob, master, key, token):
    """Run onboard.main with a synthetic gateway at the HTTP boundary."""
    spec_file = os.path.join(ROOT, "onboarding", "analytics.toml")
    team, keys, fail_embed = [], [], False

    def fake_http(method, path, credential, body=None, timeout=60):
        if path.startswith("/v1/"):
            model = body["model"]
            if credential != key or not keys or model == CLOUD:
                return 401, {}, {}, 0
            if model == EMBED:
                return (500 if fail_embed else 200), {}, {"data": [{"embedding": [0]}]}, 0
            return 200, {}, {"choices": [{"message": {"content": "ok"}}]}, 0
        if credential != master:
            return 401, {}, {}, 0
        if path == "/team/list":
            result = team
        elif path == "/team/new":
            team.append(dict(body, team_id="fixture"))
            result = team[0]
        elif path.startswith("/team/info?"):
            result = {"team_info": team[0], "keys": keys}
        elif path == "/key/generate":
            keys.append({"token": token})
            result = {"key": key}
        elif path == "/key/delete":
            if body["keys"] != [token]:
                return 400, {}, {}, 0
            keys.clear()
            result = {}
        elif path == "/team/delete":
            team.clear()
            result = {}
        else:
            return 404, {}, {}, 0
        return 200, {}, result, 0

    with tempfile.TemporaryDirectory() as tmp:
        secret_dir = os.path.join(tmp, ".secrets")
        os.mkdir(secret_dir, 0o700)
        fd = os.open(os.path.join(secret_dir, "litellm_master_key"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(master + "\n")
        with patch.object(ob, "GW_DIR", tmp), patch.object(ob, "URL", "http://127.0.0.1"), \
                patch.object(ob, "http", fake_http), patch.object(sys, "stdin", io.StringIO()) as tty, \
                patch.dict(os.environ):
            tty.isatty = lambda: True
            os.environ.pop("ASCIINEMA_REC", None)
            for flags, want in (([], 0), (["--keep"], 0), (["--offboard"], 0), ([], 1)):
                fail_embed = want == 1
                if ob.main([spec_file] + flags) != want:
                    return 1
    return 0


def onboarding_output(path=None):
    credentials = [secrets.token_hex(24) for _ in range(3)]
    driver = ("import json, sys; sys.path.insert(0, sys.argv[1]); import f4check as f; "
              "sys.exit(f._exercise_onboarding(f.load_onboard(sys.argv[2]), *json.load(sys.stdin)))")
    try:
        r = subprocess.run([sys.executable, "-c", driver, os.path.dirname(os.path.abspath(__file__)),
                            path or os.path.join(ROOT, "scripts", "onboard.py")],
                           input=json.dumps(credentials), capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return False, "could not capture the synthetic onboarding output"
    for stream, captured in (("stdout", r.stdout), ("stderr", r.stderr)):
        if any(value in captured for value in credentials):
            return False, "synthetic credential reached " + stream
    expected = [
        {"key_created": True, "team_gone": True, "after_offboard_status": 401},
        {"key_created": True, "kept": True},
        {"team_gone": True, "keys_deleted": 1},
        {"key_created": True, "team_gone": True, "checks_passed": False},
    ]
    try:
        outputs = [json.loads(line) for line in r.stdout.splitlines()]
    except ValueError:
        outputs = []
    exercised = (r.returncode == 0 and len(outputs) == len(expected)
                 and all(isinstance(out, dict) and all(out.get(k) == v for k, v in want.items())
                         for out, want in zip(outputs, expected)))
    if not exercised:
        return False, "synthetic onboarding did not exercise the expected output"
    return True, "default, keep, offboard and failed probe; stdout and stderr checked"


def onboarding_findings():
    import tomllib
    ob = load_onboard()
    res = []
    specs = sorted(f for f in os.listdir(os.path.join(ROOT, "onboarding")) if f.endswith(".toml"))
    bad = []
    for f in specs:
        with open(os.path.join(ROOT, "onboarding", f), "rb") as fh:
            if ob.validate(tomllib.load(fh)):
                bad.append(f)
    res.append(("onboarding specs pass onboard.validate", bool(specs) and not bad,
                ", ".join(bad) if bad else "%d spec(s)" % len(specs)))
    src = _read("scripts/onboard.py")
    imports = set(re.findall(r"^import ([\w.]+)", src, re.M)) | set(re.findall(r"^from ([\w.]+) import", src, re.M))
    res.append(("onboard.py uses the standard library only", imports <= STDLIB_ONLY,
                ", ".join(sorted(imports - STDLIB_ONLY))))
    spec_file = os.path.join(ROOT, "onboarding", specs[0]) if specs else ""
    env = dict(os.environ, GW_DIR=os.path.join(ROOT, "nonexistent-gateway"), GW_URL="http://127.0.0.1:9")
    rec = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "onboard.py"), spec_file],
                         env=dict(env, ASCIINEMA_REC="1"), stdin=subprocess.DEVNULL, capture_output=True, text=True)
    res.append(("onboard.py refuses to run inside a recording (exercised, before any key is read)",
                rec.returncode == 2 and "recording" in rec.stderr, "exit %d" % rec.returncode))
    env.pop("ASCIINEMA_REC", None)
    tty = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "onboard.py"), spec_file],
                         env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    res.append(("onboard.py refuses to run without an interactive terminal (exercised, before any key is read)",
                tty.returncode == 2 and "interactive terminal" in tty.stderr, "exit %d" % tty.returncode))
    ok, detail = onboarding_output()
    res.append(("onboard.py prints no credential in the synthetic gateway exercise", ok, detail))
    return res


def permission_findings(settings_text, copilot_text):
    cs = f1.parse_settings(settings_text)
    cp = f1.parse_copilot(copilot_text)
    res = []
    bad = []
    for c in MUST_ALLOW_F4:
        hits = f1.claude_matches(cs["allow"], c)
        if not hits or f1.claude_matches(cs["deny"], c) or any("*" in h for h in hits):
            bad.append(c)
    res.append(("settings.json pre-approves f4check static / selftest by exact rule only", not bad, "; ".join(bad)))
    auto = [c for c in MUST_NOT_AUTO_APPROVE_F4 if f1.claude_matches(cs["allow"], c) and not f1.claude_matches(cs["deny"], c)]
    res.append(("other f4check modes and chained commands are not auto-approved", not auto, "; ".join(auto)))
    leaks = [c for c in MUST_BLOCK_F4 if not f1.claude_matches(cs["deny"], c)]
    res.append(("settings.json denies every way of running onboard.py", not leaks, "; ".join(leaks)))
    miss = [c for c in COPILOT_MUST_DENY_F4 if not f1.copilot_matches(cp["deny"], c)]
    res.append(("copilot.sh hard-denies onboard.py (both spellings)", not miss, "; ".join(miss)))
    return res


ONBOARD_RULE = "Never run `scripts/onboard.py`"


def hard_rule_findings(agents):
    """The onboarding prohibition must be a numbered item of the ## Hard rules section, outside code fences."""
    m = re.search(r"^## Hard rules\s*$(.*?)(?=^## |\Z)", strip_fences(agents), re.M | re.S)
    body = m.group(1) if m else ""
    items = re.findall(r"^\d+\.\s+(.*)$", body, re.M)
    return [("AGENTS.md hard rules forbid running onboard.py", any(i.startswith(ONBOARD_RULE) for i in items),
             "%d hard rules" % len(items))]


def mode_static():
    rep = Report("static (F4 repository)")
    rep.add(readme_findings(_read("README.md")))
    rep.add(adr_findings())
    texts, unreadable = tracked_texts()
    rep.check("every tracked file could be read", not unreadable,
              "%d unreadable (names withheld)" % len(unreadable) if unreadable else "%d files" % len(texts))
    rep.add(forbidden_findings(texts))
    rep.add(ip_findings(texts))
    rep.add(onboarding_findings())
    rep.add(permission_findings(_read(".claude/settings.json"), _read("scripts/copilot.sh")))
    rep.add(hard_rule_findings(_read("AGENTS.md")))
    targets = f1.check_scripts_to_scan()
    hits = f1.scan_key_fetch(targets)
    rep.check("check scripts (f4check.py included) contain no key-fetch commands", not hits,
              "%d file(s) scanned" % len(targets) if not hits else
              ", ".join("%s:%d" % (os.path.relpath(p, ROOT), n) for p, n in hits))
    return rep.emit()


# ---------------------------------------------------------------- stdin modes

def _stdin_text():
    raw = sys.stdin.read()
    if not raw.strip():
        print("Nothing on stdin.", file=sys.stderr)
        sys.exit(2)
    return raw


def onboard_findings(d):
    ob, audit = d.get("onboard") or {}, d.get("audit") or []
    rows = {r.get("call_id"): r for r in audit if isinstance(r, dict) and r.get("call_id")}
    calls = {c.get("model"): c for c in ob.get("calls") or []}
    ids = [c.get("x-litellm-call-id") for c in ob.get("calls") or [] if c.get("status") == 200]
    res = [("spec is valid", ob.get("spec_problems") == [], "; ".join(ob.get("spec_problems") or [])),
           ("onboard.py reported success: its own checks passed and the gateway holds the requested team settings",
            ob.get("checks_passed") is True and ob.get("config_matches") is True,
            "checks_passed %s, config_matches %s" % (ob.get("checks_passed"), ob.get("config_matches"))),
           ("team and key created through the admin API", ob.get("team_created") is True and ob.get("key_created") is True, ""),
           ("new key written to the gateway secrets for the scan", ob.get("key_file_written") is True, "")]
    res.append(("every answered call has its own non-empty call ID",
                all(isinstance(i, str) and i for i in ids) and len(set(ids)) == len(ids), "%d IDs" % len(ids)))
    want = {CHAT: ("R4", None), EMBED: ("R1", 1536)}
    reached = []
    for model, (rule, dims) in want.items():
        c = calls.get(model) or {}
        cid = c.get("x-litellm-call-id")
        row = rows.get(cid, {}) if isinstance(cid, str) and cid else {}
        ok = c.get("status") == 200 and c.get("x-litellm-model-group") == model and row.get("action") == "pass" \
            and row.get("rule") == rule and row.get("served_model") == model and row.get("policy_version") == POLICY_VERSION \
            and row.get("requested_model") == model and row.get("key_alias") == ob.get("key_alias") \
            and (dims is None or c.get("dims") == dims)
        res.append(("%s answers the new key at once (200, %s, audit row)" % (model, rule), ok,
                    "status %s, rule %s, served %s" % (c.get("status"), row.get("rule"), row.get("served_model"))))
        if ok:
            reached.append(model)
    cl = calls.get(CLOUD) or {}
    res.append(("a model outside the spec is refused (%s)" % CLOUD, cl.get("status") in (401, 403), "status %s" % cl.get("status")))
    res.append(("offboarded: team gone and the old key gets 401 (a kept team is not release evidence)",
                ob.get("kept") is False and ob.get("team_gone") is True and ob.get("after_offboard_status") == 401
                and ob.get("after_offboard_model") in reached,
                "kept" if ob.get("kept") else "after-offboard status %s, retried a reached model: %s" %
                (ob.get("after_offboard_status"), ob.get("after_offboard_model") in reached)))
    secs = ob.get("seconds_to_first_200")
    res.append(("seconds from team creation to the first 200 (finite, 0 to %d)" % ONBOARD_SECONDS,
                isinstance(secs, (int, float)) and not isinstance(secs, bool) and math.isfinite(secs)
                and 0 <= secs < ONBOARD_SECONDS, str(secs)))
    return res


CONTROLS = {("mkt-copywriter", CLOUD), ("uw-loan-assistant", LOCAL)}


def controls_findings(d):
    """Positive controls for the isolation test: each refused key can make a request it is allowed to make."""
    calls = d.get("calls") if isinstance(d, dict) else None
    calls = calls if isinstance(calls, list) else []
    got = {(c.get("key_alias"), c.get("model")): c.get("status") for c in calls if isinstance(c, dict)}
    return [("%s answers 200 on %s (the key is valid, so its refusals mean isolation)" % (k, m), got.get((k, m)) == 200,
             "status %s" % got.get((k, m))) for k, m in sorted(CONTROLS)]


def publish_findings(r):
    sa = r.get("security_and_analysis") or {}
    return [
        ("repository is javabbgit/foundry-terraform-governed", r.get("full_name") == "javabbgit/" + f1.PROJECT,
         str(r.get("full_name"))),
        ("repository is public", r.get("visibility") == "public" and r.get("private") is False, str(r.get("visibility"))),
        ("default branch is main", r.get("default_branch") == "main", str(r.get("default_branch"))),
        ("secret scanning enabled", (sa.get("secret_scanning") or {}).get("status") == "enabled", ""),
        ("push protection enabled", (sa.get("secret_scanning_push_protection") or {}).get("status") == "enabled", ""),
    ]


# foundry-f3 stays on the F3 commit; foundry-integration is one commit further: the model switch of manual 3.4.
GW_EXPECT = {"refs/tags/foundry-f3^{}": "2ebef4f", "refs/tags/v1.0^{}": "d375030"}
GW_MAIN_BEFORE = "245ab65"


def gwpublic_findings(text, expected_main=None, expected_int=None):
    refs = {}
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) == 2:
            refs[parts[1]] = parts[0]
    res = []
    for ref, short in GW_EXPECT.items():
        res.append(("%s on the remote at %s" % (ref.replace("^{}", ""), short),
                    refs.get(ref, "").startswith(short), refs.get(ref, "missing")[:7]))
    integ = refs.get("refs/heads/foundry-integration", "")
    want_int = expected_int if expected_int is not None else os.environ.get("F4_GW_INT", "")
    res.append(("foundry-integration on the remote is exactly the verified model-switch commit (3.4)",
                bool(re.fullmatch(r"[0-9a-f]{40}", want_int or "")) and integ == want_int, integ[:7] or "missing"))
    main = refs.get("refs/heads/main", "")
    want = expected_main if expected_main is not None else os.environ.get("F4_GW_MAIN", "")
    res.append(("main on the remote is exactly the locally verified README commit",
                bool(re.fullmatch(r"[0-9a-f]{40}", want or "")) and main == want, main[:7] or "missing"))
    return res


def _mode(title, fn, as_json=True):
    def run():
        rep = Report(title)
        raw = _stdin_text()
        rep.add(fn(json.loads(raw) if as_json else raw))
        return rep.emit()
    return run


# ----------------------------------------------------------------- selftest

def _all_pass(findings):
    return all(ok for _, ok, _ in findings)


def _fails(findings, needle):
    return any(not ok and needle in name for name, ok, _ in findings)


APPLY_OK = ("F4 apply started 2026-12-05 01:00 UTC\nApply complete! Resources: 11 added, 0 changed, 0 destroyed.\n"
            "F4 apply finished 2026-12-05 01:05 UTC (apply exit 0)\nSecond plan: exit 0 (no changes)\n"
            "F4 destroy started 2026-12-05 03:00 UTC\n")


FIXTURE_ASSERTIONS = ["fixture assertion %d" % n for n in range(1, 4)]


def _report(run, title, names):
    rows = "".join("| PASS | %s | |\n" % name for name in names)
    return ("# %s\n\nRun: %s UTC\n\n| Result | Assertion | Detail |\n|---|---|---|\n"
            "%s\nSummary: PASS (PASS %d, FAIL 0, WARN 0)\n" % (title, run, rows, len(names)))


def _fixture(tmp):
    os.makedirs(os.path.join(tmp, "docs", "adr"))
    os.mkdir(os.path.join(tmp, "scripts"))
    for phase in (1, 2, 3):
        with open(os.path.join(tmp, "scripts", "f%dcheck.py" % phase), "w", encoding="utf-8") as fh:
            fh.write("import sys\nprint('# F%d check: fixture ' + sys.argv[1])\n" % phase)
            for name in FIXTURE_ASSERTIONS:
                fh.write("print(%r)\n" % ("| PASS | %s | |" % name))
    plan_hash = "a" * 64
    for f, modes in REPORTS.items():
        run = {PLAN_FILE: "2026-12-05 00:50", DESTROY_FILE: "2026-12-05 03:30"}.get(f, "2026-12-05 02:00")
        body = "".join(_report(run, "F%d check: %s" % (phase, F4_TITLES.get(mode, "fixture " + mode)),
                               [name for name, _, _ in (controls_findings if mode == "controls" else onboard_findings)(sample)]
                               if phase == 4 else FIXTURE_ASSERTIONS)
                       for phase, mode, sample in modes)
        if f == PLAN_FILE:
            body += "Saved plan SHA-256: " + plan_hash + "\n"
        with open(os.path.join(tmp, f), "w", encoding="utf-8") as fh:
            fh.write(body)
    applied = "F4 applied plan SHA-256: %s; report SHA-256: %s\n" % (plan_hash, _report_hash(_read(PLAN_FILE, tmp)))
    finished = ("F4 destroy attempt: state before 11, state after 0, removed 11 (attempt 00001001)\n"
                "F4 destroy finished 2026-12-05 03:20 UTC (apply exit 0)\n"
                "F4 cleanup verified 2026-12-05 03:31 UTC; report SHA-256: %s\n"
                % _report_hash(_read(DESTROY_FILE, tmp)))
    with open(os.path.join(tmp, APPLY_FILE), "w", encoding="utf-8") as fh:
        start, rest = APPLY_OK.split("\n", 1)
        fh.write(start + "\n" + applied + rest + finished)
    idx = ["# ADRs", ""]
    for n in ADR_NUMBERS:
        name = "%s-x.md" % n
        idx.append("- [%s](%s)" % (n, name))
        body = "\n\n".join(ADR_SECTIONS) + "\n\n- [f4_plan.md](../f4_plan.md)\n"
        with open(os.path.join(tmp, "docs", "adr", name), "w", encoding="utf-8") as fh:
            fh.write("# ADR-%s\n\n%s" % (n, body))
    with open(os.path.join(tmp, "docs", "adr", "README.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(idx) + "\n")
    block, _ = results_block(tmp)
    return "\n\n".join(README_SECTIONS[:3]) + "\n\n" + block + "\n\n" + "\n\n".join(README_SECTIONS[3:]) + \
        "\n\nSee [ADRs](docs/adr/README.md).\n"


def mode_selftest():
    rep = Report("selftest (reverse tests)")
    with tempfile.TemporaryDirectory() as tmp:
        readme = _fixture(tmp)
        rep.check("README checks pass on a consistent fixture", _all_pass(readme_findings(readme, tmp)))
        rep.check("reverse: a missing section -> FAIL",
                  _fails(readme_findings(readme.replace("## Cost", "## Costs"), tmp), "sections"))
        rep.check("reverse: a hand-edited Results cell -> FAIL",
                  _fails(readme_findings(readme.replace("| PASS ", "| PASS 1", 1), tmp), "Results block"))
        rep.check("reverse: Results markers in the wrong order -> no block",
                  readme_block(END + "\n" + BEGIN) is None)
        good_rg = _read("docs/f4_rg.md", tmp)

        def write(rel, body):
            with open(os.path.join(tmp, rel), "w", encoding="utf-8") as fh:
                fh.write(body)

        def row_fails(rel, body):
            write(rel, body)
            return not row_result([rel], tmp)[1]

        rep.check("reverse: a result file from an earlier run (Run before this apply) -> FAIL",
                  row_fails("docs/f4_rg.md", good_rg.replace("2026-12-05 02:00", "2026-12-04 22:00")))
        rep.check("reverse: a result file made after destroy started -> FAIL",
                  row_fails("docs/f4_rg.md", good_rg.replace("02:00", "03:10")))
        rep.check("reverse: a malformed Summary line after a valid one -> FAIL",
                  row_fails("docs/f4_rg.md", good_rg + "Summary: FAIL (oops)\n"))
        rep.check("reverse: a failed assertion hidden behind a PASS summary -> FAIL",
                  row_fails("docs/f4_rg.md", good_rg.replace("Summary:", "| FAIL | fixture failure | |\n\nSummary:")))
        rep.check("reverse: an incorrect passing assertion count -> FAIL",
                  row_fails("docs/f4_rg.md", good_rg.replace("PASS 3,", "PASS 4,")))
        rep.check("reverse: an incorrect warning count -> FAIL",
                  row_fails("docs/f4_rg.md", good_rg.replace("WARN 0)", "WARN 1)")))
        rep.check("reverse: a bare PASS cell with matching counts -> FAIL",
                  row_fails("docs/f4_rg.md", re.sub(r"^\| PASS \|.*\n", "", good_rg, flags=re.M)
                            .replace("Summary: PASS (PASS 3", "| PASS |\n\nSummary: PASS (PASS 1")))
        write("docs/f4_rg.md", good_rg)
        good_budget = _read("docs/f4_budget.md", tmp)
        first, second = good_budget.split("# F1 check: fixture subbudget")
        second = "# F1 check: fixture subbudget" + second
        rep.check("reverse: the budget file with only one of its two reports -> FAIL",
                  row_fails("docs/f4_budget.md", first))
        rep.check("reverse: the budget file holding two copies of the same report -> FAIL",
                  row_fails("docs/f4_budget.md", first * 2))
        rep.check("reverse: two summaries under one Run line -> FAIL",
                  row_fails("docs/f4_budget.md", first + second.replace("Run:", "Other:")))
        rep.check("reverse: a different passing title replacing the subscription budget -> FAIL",
                  row_fails("docs/f4_budget.md", first + second.replace("fixture subbudget", "fixture rg")))
        rep.check("reverse: two Run lines in one report and none in the other -> FAIL",
                  row_fails("docs/f4_budget.md", first.replace("Run:", "Run: 2026-12-05 02:00 UTC\nRun:")
                            + second.replace("Run:", "Other:")))
        rep.check("reverse: two summaries in one report and none in the other -> FAIL",
                  row_fails("docs/f4_budget.md", first + first[first.index("Summary:"):]
                            + second[:second.index("Summary:")]))
        good_allowlist = _read("docs/f4_allowlist.md", tmp)
        rep.check("reverse: a different passing report substituted for positive controls -> FAIL",
                  row_fails("docs/f4_allowlist.md", good_allowlist.replace(CONTROLS_TITLE, "other")))
        write("docs/f4_budget.md", good_budget)
        write("docs/f4_allowlist.md", good_allowlist)
        plan_report, destroy_report, apply = (_read(f, tmp) for f in (PLAN_FILE, DESTROY_FILE, APPLY_FILE))
        rep.check("reverse: a different saved plan report within the old two-hour window -> FAIL",
                  row_fails(PLAN_FILE, plan_report.replace("a" * 64, "b" * 64)))
        rep.check("reverse: an earlier report claiming the applied plan digest -> FAIL",
                  row_fails(PLAN_FILE, plan_report.replace("00:50", "00:45")))
        write(PLAN_FILE, plan_report)
        late = destroy_report.replace("03:30", "03:32")
        write(APPLY_FILE, apply.replace(_report_hash(destroy_report), _report_hash(late)))
        rep.check("reverse: a cleanup report timed after release completion -> FAIL",
                  row_fails(DESTROY_FILE, late))
        write(APPLY_FILE, apply)
        rep.check("reverse: a different cleanup report timed within this run -> FAIL",
                  row_fails(DESTROY_FILE, destroy_report.replace("03:30", "03:29")))
        write(DESTROY_FILE, destroy_report)
        write(APPLY_FILE, re.sub(r"^F4 cleanup verified .*\n", "", apply, flags=re.M))
        rep.check("reverse: a cleanup report without completion evidence -> FAIL",
                  not row_result([DESTROY_FILE], tmp)[1])
        write(APPLY_FILE, apply)
        source = _read("scripts/onboard.py")
        rep.check("onboarding output: the synthetic gateway runs without credential output", onboarding_output()[0])
        for old, new, stream in (
            ('out["key_file_written"] = True', 'out["credential"] = newkey', "stdout"),
            ("mk = master_key()", "mk = master_key()\n        print(mk, file=sys.stderr)", "stderr"),
        ):
            mutated = "scripts/onboard_%s.py" % stream
            write(mutated, source.replace(old, new, 1))
            ok, detail = onboarding_output(os.path.join(tmp, mutated))
            rep.check("reverse: a synthetic credential reaching %s -> FAIL" % stream,
                      not ok and detail == "synthetic credential reached " + stream)
        rep.check("README checks pass again once the files are restored", _all_pass(readme_findings(readme, tmp)))
        rep.check("reverse: a broken docs link -> FAIL",
                  _fails(readme_findings(readme + "\n[x](docs/nope.md)\n", tmp), "links"))
        write("docs/f4_matrix.md", _read("docs/f4_matrix.md", tmp).replace(
            "Summary: PASS (PASS 3, FAIL 0", "| FAIL | fixture failure | |\n\nSummary: FAIL (PASS 3, FAIL 1"))
        rep.check("reverse: a result file with FAIL makes the row and the block FAIL",
                  _fails(readme_findings(readme, tmp), "every Results row"))
        rep.check("ADR checks pass on the fixture", _all_pass(adr_findings(tmp)))
        idx_path = os.path.join(tmp, "docs", "adr", "README.md")
        idx = _read("docs/adr/README.md", tmp)
        with open(idx_path, "w", encoding="utf-8") as fh:
            fh.write(re.sub(r"\[(\d{3})\]\((\d{3}-x\.md)\)", r"\2", idx))
        rep.check("reverse: ADR index naming the files without links -> FAIL", _fails(adr_findings(tmp), "index"))
        with open(idx_path, "w", encoding="utf-8") as fh:
            fh.write(idx)
        a1 = os.path.join(tmp, "docs", "adr", "001-x.md")
        a1_text = _read("docs/adr/001-x.md", tmp)
        with open(a1, "w", encoding="utf-8") as fh:
            fh.write(a1_text.split("## Evidence")[0] + "## Evidence\n\nNone.\n")
        rep.check("reverse: an ADR with an empty Evidence section -> FAIL", _fails(adr_findings(tmp), "evidence link"))
        with open(a1, "w", encoding="utf-8") as fh:
            fh.write(a1_text.split("## Evidence")[0] + "## Evidence\n\nNone.\n\n## Notes\n\n[p](../f4_plan.md)\n")
        rep.check("reverse: an evidence link under a later heading -> FAIL", _fails(adr_findings(tmp), "evidence link"))
        with open(a1, "w", encoding="utf-8") as fh:
            fh.write(a1_text)
        os.remove(os.path.join(tmp, "docs", "f4_plan.md"))
        rep.check("reverse: an ADR evidence file that does not exist -> FAIL", _fails(adr_findings(tmp), "evidence"))
        os.remove(os.path.join(tmp, "docs", "adr", "006-x.md"))
        rep.check("reverse: a missing ADR -> FAIL", _fails(adr_findings(tmp), "006"))
    base_apply = APPLY_OK
    # a failed destroy writes no "Apply complete!" line, but its attempt line is recorded from state
    split = base_apply + "F4 destroy attempt: state before 11, state after 5, removed 6 (attempt 00001002)\n" \
        "F4 destroy attempt: state before 5, state after 0, removed 5 (attempt 00001003)\n" \
        "Apply complete! Resources: 0 added, 0 changed, 5 destroyed.\n"
    rep.check("apply file: a failed destroy (6 removed) finished by recovery (5) passes", apply_file_checks(split) == (3, 3))
    short = base_apply + "F4 destroy attempt: state before 11, state after 1, removed 10 (attempt 00001004)\n"
    rep.check("reverse: attempts that leave a resource in state -> FAIL", apply_file_checks(short) == (2, 3))
    only_last = base_apply + "F4 destroy attempt: state before 5, state after 0, removed 5 (attempt 00001005)\n"
    rep.check("reverse: only the recovery attempt recorded (removed 5 of 11) -> FAIL", apply_file_checks(only_last) == (2, 3))
    bad_line = base_apply + "F4 destroy attempt: state before 11, state after 0, removed 9 (attempt 00001006)\n"
    rep.check("reverse: an attempt line whose numbers do not agree -> FAIL", apply_file_checks(bad_line) == (2, 3))
    gap = base_apply + "F4 destroy attempt: state before 11, state after 6, removed 5 (attempt 00001007)\n" \
        "F4 destroy attempt: state before 7, state after 1, removed 6\nF4 destroy attempt: state before 1, state after 0, removed 1\n"
    rep.check("reverse: attempts that add up to 11 but do not chain -> FAIL", apply_file_checks(gap) == (2, 3))
    ok_destroy = "F4 destroy attempt: state before 11, state after 0, removed 11 (attempt 00001008)\n"
    changed = APPLY_OK.replace("0 changed", "1 changed") + ok_destroy
    rep.check("reverse: an apply that also changed something -> FAIL", apply_file_checks(changed) == (2, 3))
    plan01 = APPLY_OK.replace("Second plan: exit 0 (no changes)", "Second plan: exit 01") + ok_destroy
    rep.check("reverse: 'Second plan: exit 01' -> FAIL", apply_file_checks(plan01) == (2, 3))
    noid = base_apply + "F4 destroy attempt: state before 11, state after 0, removed 11\n"
    rep.check("reverse: an attempt line without its ID -> FAIL", apply_file_checks(noid) == (2, 3))
    failed_apply = APPLY_OK.replace("(apply exit 0)", "(apply exit 1)") + ok_destroy
    rep.check("reverse: an apply that finished with a non-zero exit -> FAIL", apply_file_checks(failed_apply) == (2, 3))
    rep.check("reverse: a public address after a dot in a name or file name -> FAIL",
              _fails(ip_findings({"x/host." + ".".join(["45", "61", "7", "19"]): "host." + ".".join(["45", "61", "7", "19"])}), "IPv4"))
    rep.check("reverse: the former employer's name only in a file name -> FAIL",
              _fails(forbidden_findings({"docs/" + FORBIDDEN[0] + ".md": "clean"}), "former employer"))
    zero = base_apply + "F4 destroy attempt: state before 11, state after 11, removed 0 (attempt 0000aaaa)\n" \
        "F4 destroy attempt: state before 11, state after 0, removed 11 (attempt 0000bbbb)\n"
    rep.check("apply file: a destroy that failed before its first deletion, then a full one, passes", apply_file_checks(zero) == (3, 3))
    dup = base_apply + "F4 destroy attempt: state before 11, state after 5, removed 6 (attempt 0000aaaa)\n" \
        "F4 destroy attempt: state before 11, state after 5, removed 6 (attempt 0000aaaa)\n"
    rep.check("reverse: the same attempt recorded twice -> FAIL", apply_file_checks(dup) == (2, 3))
    second = APPLY_OK + "Apply complete! Resources: 3 added, 0 changed, 0 destroyed.\n" + ok_destroy
    rep.check("reverse: a second creation summary next to the good one -> FAIL", apply_file_checks(second) == (2, 3))
    rep.check("forbidden word: clean texts pass", _all_pass(forbidden_findings({"a.md": "a lender, in practice"})))
    rep.check("reverse: the former employer's name in any case -> FAIL",
              _fails(forbidden_findings({"a.md": "worked at " + FORBIDDEN[0].upper()}), "former employer"))
    rep.check("reverse: the name inside a binary file -> FAIL",
              _fails(forbidden_findings({"b.bin": b"\x00\x01" + FORBIDDEN[0].encode() + b"\x00"}), "former employer"))
    rep.check("IP samples: documentation and private addresses pass",
              _all_pass(ip_findings({"r.py": "10.9.8.7 172.16.4.5 203.0.113.7 127.0.0.1 1.106.12"})))
    rep.check("reverse: a public address in a sample -> FAIL",
              _fails(ip_findings({"r.py": "ip " + ".".join(["45", "61", "7", "19"])}), "IPv4"))
    rep.check("reverse: a public address right after an underscore -> FAIL",
              _fails(ip_findings({"r.py": "host_" + ".".join(["45", "61", "7", "19"])}), "IPv4"))
    rep.check("reverse: a public address only in a file name -> FAIL",
              _fails(ip_findings({"docs/" + ".".join(["45", "61", "7", "19"]) + ".md": "clean"}), "IPv4"))
    rules = "# A\n\n## Hard rules\n\n1. Never run `apply`.\n2. %s: it reads the gateway master key.\n\n## Other\n" % ONBOARD_RULE
    rep.check("hard rules: the onboarding rule as a numbered hard rule passes", _all_pass(hard_rule_findings(rules)))
    rep.check("reverse: the onboarding rule as a bullet, not a numbered rule -> FAIL",
              _fails(hard_rule_findings("## Hard rules\n\n1. Never run `apply`.\n- %s\n" % ONBOARD_RULE), "hard rules"))
    rep.check("reverse: a whole fenced Hard rules example with the rule, real section without it -> FAIL",
              _fails(hard_rule_findings("```\n## Hard rules\n\n2. %s\n```\n\n## Hard rules\n\n1. Never run `apply`.\n" % ONBOARD_RULE), "hard rules"))
    rep.check("reverse: an address after a number in file content -> FAIL",
              _fails(ip_findings({"r.md": "v1." + ".".join(["45", "61", "7", "19"])}), "IPv4"))
    rep.check("reverse: the onboarding rule only inside a tilde fence -> FAIL",
              _fails(hard_rule_findings("## Hard rules\n\n~~~\n2. %s\n~~~\n" % ONBOARD_RULE), "hard rules"))
    rep.check("reverse: the onboarding rule only inside a code fence -> FAIL",
              _fails(hard_rule_findings("## Hard rules\n\n```\n2. %s\n```\n" % ONBOARD_RULE), "hard rules"))
    rep.check("reverse: the onboarding rule only mentioned outside the hard rules -> FAIL",
              _fails(hard_rule_findings("## Hard rules\n\n1. Never run `apply`.\n\n## Notes\n\n- %s\n" % ONBOARD_RULE),
                     "hard rules"))
    ob = load_onboard()
    good = {"team": {"alias": "analytics", "models": [CHAT, EMBED, LOCAL], "max_budget": 0.25,
                     "budget_duration": "30d", "rpm_limit": 10}, "key": {"alias": "analytics-app"}}
    rep.check("onboard.validate accepts the analytics spec shape", ob.validate(good) == [])
    for label, change in [("chat-cloud in models", {"models": [CHAT, LOCAL, CLOUD]}),
                          ("chat-foundry without chat-default", {"models": [CHAT, EMBED]}),
                          ("budget over $1.00", {"max_budget": 5}), ("RPM over 30", {"rpm_limit": 100})]:
        bad = json.loads(json.dumps(good))
        bad["team"].update(change)
        rep.check("reverse: onboard.validate rejects %s" % label, bool(ob.validate(bad)))
    probe = {"onboard": {"spec_problems": [], "key_alias": "analytics-app", "team_created": True, "key_created": True,
                         "key_file_written": True, "after_offboard_model": CHAT,
                         "seconds_to_first_200": 1.2, "checks_passed": True, "config_matches": True, "team_gone": True, "after_offboard_status": 401, "kept": False,
                         "calls": [{"model": CHAT, "status": 200, "x-litellm-call-id": "a", "x-litellm-model-group": CHAT},
                                   {"model": EMBED, "status": 200, "x-litellm-call-id": "b", "x-litellm-model-group": EMBED,
                                    "dims": 1536},
                                   {"model": CLOUD, "status": 403}]},
             "audit": [{"call_id": "a", "action": "pass", "rule": "R4", "served_model": CHAT, "policy_version": POLICY_VERSION,
                        "requested_model": CHAT, "key_alias": "analytics-app"},
                       {"call_id": "b", "action": "pass", "rule": "R1", "served_model": EMBED, "policy_version": POLICY_VERSION,
                        "requested_model": EMBED, "key_alias": "analytics-app"}]}
    rep.check("onboard checks pass on a synthetic run", _all_pass(onboard_findings(probe)))
    bad = json.loads(json.dumps(probe))
    bad["onboard"]["calls"][2]["status"] = 200
    rep.check("reverse: a model outside the spec answering 200 -> FAIL", _fails(onboard_findings(bad), "outside the spec"))
    bad = json.loads(json.dumps(probe))
    bad["onboard"]["after_offboard_status"] = 200
    rep.check("reverse: the old key still working after offboarding -> FAIL", _fails(onboard_findings(bad), "offboarded"))
    bad = json.loads(json.dumps(probe))
    bad["onboard"]["after_offboard_model"] = CLOUD
    rep.check("reverse: a previously refused alias cannot prove key revocation", _fails(onboard_findings(bad), "offboarded"))
    bad = json.loads(json.dumps(probe))
    bad["onboard"]["kept"] = True
    rep.check("reverse: a kept team as release evidence -> FAIL", _fails(onboard_findings(bad), "offboarded"))
    bad = json.loads(json.dumps(probe))
    for c in bad["onboard"]["calls"][:2]:
        c.pop("x-litellm-call-id")
    bad["audit"] = [dict(r, call_id=None) for r in bad["audit"]]
    rep.check("reverse: missing call IDs matched to audit rows without IDs -> FAIL", _fails(onboard_findings(bad), "call ID"))
    bad = json.loads(json.dumps(probe))
    bad["audit"][0]["key_alias"] = "someone-else"
    rep.check("reverse: an audit row for another key -> FAIL", _fails(onboard_findings(bad), CHAT))
    for label, secs in (("negative", -1), ("boolean", True)):
        bad = json.loads(json.dumps(probe))
        bad["onboard"]["seconds_to_first_200"] = secs
        rep.check("reverse: a %s time to first 200 -> FAIL" % label, _fails(onboard_findings(bad), "seconds"))
    ctl = {"calls": [{"key_alias": "mkt-copywriter", "model": CLOUD, "status": 200},
                     {"key_alias": "uw-loan-assistant", "model": LOCAL, "status": 200}]}
    rep.check("controls pass when both refused keys can make an allowed call", _all_pass(controls_findings(ctl)))
    ctl["calls"][1]["status"] = 401
    rep.check("reverse: an invalid key behind a refusal (control 401) -> FAIL", _fails(controls_findings(ctl), "uw-loan-assistant"))
    pub = {"name": f1.PROJECT, "full_name": "javabbgit/" + f1.PROJECT, "visibility": "public", "private": False, "default_branch": "main",
           "security_and_analysis": {"secret_scanning": {"status": "enabled"},
                                     "secret_scanning_push_protection": {"status": "enabled"}}}
    rep.check("publish checks pass on a public repository with protection on", _all_pass(publish_findings(pub)))
    rep.check("reverse: another owner's repository with the same name -> FAIL",
              _fails(publish_findings(dict(pub, full_name="someone/" + f1.PROJECT)), "javabbgit/"))
    rep.check("reverse: push protection disabled -> FAIL", _fails(publish_findings(dict(
        pub, security_and_analysis={"secret_scanning": {"status": "enabled"}})), "push protection"))
    ls = "\n".join(["3" * 40 + "\trefs/heads/foundry-integration", "1" * 40 + "\trefs/heads/main",
                    "2ebef4f" + "0" * 33 + "\trefs/tags/foundry-f3^{}", "d375030" + "0" * 33 + "\trefs/tags/v1.0^{}"])
    rep.check("gwpublic checks pass on the expected refs", _all_pass(gwpublic_findings(ls, "1" * 40, "3" * 40)))
    rep.check("reverse: foundry-integration not pushed -> FAIL",
              _fails(gwpublic_findings(ls.replace("refs/heads/foundry-integration", "refs/heads/other"), "1" * 40, "3" * 40),
                     "foundry-integration"))
    rep.check("reverse: foundry-integration still on the F3 commit (model switch not pushed) -> FAIL",
              _fails(gwpublic_findings(ls.replace("3" * 40, "2ebef4f" + "0" * 33), "1" * 40, "3" * 40), "foundry-integration"))
    rep.check("reverse: remote main is some other commit than the verified README commit -> FAIL",
              _fails(gwpublic_findings(ls, "2" * 40, "3" * 40), "main on the remote"))
    settings = json.dumps({"permissions": {"allow": ["Bash(%s)" % c for c in MUST_ALLOW_F4],
                                           "deny": ["Bash(*onboard.py*)"]}})
    copilot = "ALLOW=(\n  'shell(git status)'\n)\nDENY=(\n  'shell(scripts/onboard.py)'\n  'shell(./scripts/onboard.py)'\n)\n"
    rep.check("permission checks pass on the F4 rules", _all_pass(permission_findings(settings, copilot)))
    rep.check("reverse: a wildcard allow for f4check -> FAIL", _fails(permission_findings(
        settings.replace("f4check.py static", "f4check.py *"), copilot), "other f4check modes"))
    rep.check("reverse: no deny for onboard.py -> FAIL", _fails(permission_findings(
        settings.replace("*onboard.py*", "*nothing*"), copilot), "onboard.py"))
    rep.check("scanner finds no key-fetch command in f4check.py itself",
              f1.scan_key_fetch([os.path.abspath(__file__)]) == [])
    rep.check("forbidden-word scan finds nothing in f4check.py itself",
              _all_pass(forbidden_findings({"f4check.py": _read("scripts/f4check.py")})))
    return rep.emit()


MODES = {
    "static": mode_static, "selftest": mode_selftest,
    "onboard": _mode(ONBOARD_TITLE, onboard_findings),
    "controls": _mode(CONTROLS_TITLE, controls_findings),
    "publish": _mode("public repository and secret protection", publish_findings),
    "gwpublic": _mode("gateway branches and tags on GitHub", gwpublic_findings, as_json=False),
}

if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["results"] and args[1:] in ([], ["--write"]):
        sys.exit(mode_results(write=args[1:] == ["--write"]))
    if len(args) != 1 or args[0] not in MODES:
        print("usage: f4check.py {%s|results [--write]}" % "|".join(MODES), file=sys.stderr)
        sys.exit(2)
    sys.exit(MODES[args[0]]())
