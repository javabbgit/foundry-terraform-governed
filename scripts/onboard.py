#!/usr/bin/env python3
"""Onboard a team to the Azure AI Foundry backends behind the gateway, in one command.

    python3 scripts/onboard.py onboarding/analytics.toml              # create, call, then offboard
    python3 scripts/onboard.py onboarding/analytics.toml --keep       # create and call, keep the team if all checks pass
    python3 scripts/onboard.py onboarding/analytics.toml --offboard   # remove the team and its keys (idempotent)
    python3 scripts/onboard.py onboarding/analytics.toml --check      # validate the spec only, no request

Run by a human only: both permission files deny it, and every mode except --check refuses to run
without an interactive terminal on stdin (an agent's shell tool has none) or inside a recording.
It reads the gateway master key from the gateway's .secrets/ inside this process and never prints
it. It talks only to a gateway on the loopback interface, ignores any proxy settings in the
environment (credentials never leave the machine) and follows no redirects.

The team is created through the gateway's admin API (/team/new) with a marker in its metadata, and
a key for it (/key/generate). The new key then calls each Foundry alias in the spec (each must
answer 200) and chat-cloud, which is not in the spec (must be refused). By default the team is then
offboarded and the old key must get 401. Offboarding only ever removes a team that carries the
marker: its keys are deleted by their tokens as listed by /team/info (the list is read back and must
be empty), then the team by its ID (read back too). Before the checks count, the team's budget,
budget period, RPM limit and model list are read back from /team/info and must equal the spec.
Anything created by a run that fails is offboarded before exit.

The new key is written, in place, to the gateway's .secrets/onboard-last.key (mode 600) only so that
the real-secret scan compares it like every other gateway secret; it is never printed.
Output is metadata JSON (team alias, HTTP codes, model group, timings) for f4check.py onboard.
Exit 0 only when every step succeeded. Stdlib only (Python 3.11+ for tomllib).
"""
import argparse
import json
import math
import os
import re
import stat
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request

GW_DIR = os.environ.get("GW_DIR", os.path.expanduser("~/projects/llm-gateway-governance"))
URL = os.environ.get("GW_URL", "http://127.0.0.1:4000")
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
MASTER_FILE = "litellm_master_key"
KEY_FILE = "onboard-last.key"
MANAGED_BY = "foundry-terraform-governed/onboarding"
FOUNDRY_ALIASES = {"chat-foundry", "embed-foundry-ca"}
REROUTE_TARGET = "chat-default"
ALLOWED_MODELS = FOUNDRY_ALIASES | {REROUTE_TARGET}
MAX_BUDGET, MAX_RPM = 1.00, 30
ALIAS_RE = re.compile(r"[a-z][a-z0-9-]{2,30}")
DURATION_RE = re.compile(r"[1-9][0-9]{0,2}d")
CREDENTIAL_RE = re.compile(r"[\x21-\x7e]{8,512}")
NOT_IN_SPEC = "chat-cloud"
HEADERS = ("x-litellm-call-id", "x-litellm-model-group", "x-governance-action", "x-governance-rule")


class Fail(Exception):
    pass


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate(spec):
    """Return a list of problems; empty when the spec may be applied."""
    p = []
    if not isinstance(spec, dict):
        return ["the spec must be a TOML table"]
    team, key = spec.get("team"), spec.get("key")
    if not isinstance(team, dict):
        p.append("[team] must be a table")
        team = {}
    if not isinstance(key, dict):
        p.append("[key] must be a table")
        key = {}
    for name, val in (("team.alias", team.get("alias")), ("key.alias", key.get("alias"))):
        if not isinstance(val, str) or not ALIAS_RE.fullmatch(val):
            p.append("%s must be 3-31 lowercase letters, digits or '-'" % name)
    models = team.get("models")
    if not isinstance(models, list) or not models or not all(isinstance(m, str) for m in models):
        p.append("team.models must be a non-empty list of strings")
        models = []
    if len(set(models)) != len(models):
        p.append("team.models has duplicates")
    extra = sorted(set(models) - ALLOWED_MODELS)
    if extra:
        p.append("team.models may only use %s (got %s)" % (", ".join(sorted(ALLOWED_MODELS)), ", ".join(extra)))
    if models and not set(models) & FOUNDRY_ALIASES:
        p.append("team.models must include at least one Foundry alias (chat-foundry or embed-foundry-ca)")
    if "chat-foundry" in models and REROUTE_TARGET not in models:
        p.append("team.models with chat-foundry must include chat-default (the reroute target, F3-D4)")
    b = team.get("max_budget")
    if not _number(b) or not 0 < b <= MAX_BUDGET:
        p.append("team.max_budget must be a number > 0 and <= %.2f" % MAX_BUDGET)
    d = team.get("budget_duration")
    if not isinstance(d, str) or not DURATION_RE.fullmatch(d):
        p.append("team.budget_duration must look like 30d")
    r = team.get("rpm_limit")
    if not isinstance(r, int) or isinstance(r, bool) or not 0 < r <= MAX_RPM:
        p.append("team.rpm_limit must be an integer 1..%d" % MAX_RPM)
    if "note" in team and not isinstance(team["note"], str):
        p.append("team.note must be a string")
    return p


def check_url():
    u = urllib.parse.urlsplit(URL)
    if u.scheme not in ("http", "https") or u.hostname not in LOOPBACK or u.username or u.password:
        raise Fail("GW_URL must be http(s) on the loopback interface (127.0.0.1, localhost or ::1)")


def master_key():
    path = os.path.join(GW_DIR, ".secrets", MASTER_FILE)
    with open(path, encoding="utf-8") as fh:
        v = fh.read().strip()
    if not CREDENTIAL_RE.fullmatch(v):          # checked before it goes into a header (no value in any error)
        raise Fail("%s is not one line of printable characters" % MASTER_FILE)
    return v


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None                                   # 3xx becomes an HTTPError; credentials never follow


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def http(method, path, key, body=None, timeout=60):
    """(status, headers, json-or-None, ms). Status 0 means no HTTP answer at all."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(URL.rstrip("/") + path, data=data, method=method,
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            status, hdrs, raw = r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        status, hdrs, raw = e.code, e.headers, e.read()
    except (urllib.error.URLError, OSError) as e:
        return 0, {}, {"error": type(e).__name__}, int((time.monotonic() - t0) * 1000)
    try:
        j = json.loads(raw) if raw else None
    except ValueError:
        j = None
    return status, hdrs, j, int((time.monotonic() - t0) * 1000)


def list_teams(mk):
    """All teams, validated. A malformed answer is an error, never an empty list."""
    status, _, j, _ = http("GET", "/team/list", mk)
    if status != 200:
        raise Fail("team/list: HTTP %d" % status)
    teams = j.get("teams") if isinstance(j, dict) else j
    if not isinstance(teams, list) or not all(
            isinstance(t, dict) and isinstance(t.get("team_id"), str) and "team_alias" in t
            and (t["team_alias"] is None or isinstance(t["team_alias"], str)) for t in teams):
        raise Fail("team/list: unexpected response shape (every team needs team_id and team_alias)")
    return teams


def teams_with_alias(mk, alias):
    return [t for t in list_teams(mk) if t.get("team_alias") == alias]


def is_ours(team):
    meta = team.get("metadata") if isinstance(team.get("metadata"), dict) else {}
    return meta.get("managed_by") == MANAGED_BY


def team_info(mk, team_id):
    status, _, j, _ = http("GET", "/team/info?team_id=" + urllib.parse.quote(team_id), mk)
    if status != 200 or not isinstance(j, dict) or not isinstance(j.get("keys"), list):
        raise Fail("team/info: HTTP %d or unexpected response shape" % status)
    return j


def team_keys(mk, team_id):
    keys = team_info(mk, team_id)["keys"]
    if not all(isinstance(k, dict) and isinstance(k.get("token"), str) and k["token"] for k in keys):
        raise Fail("team/info: a key entry without a token")
    return [k["token"] for k in keys]


def config_matches(mk, team_id, team):
    """The gateway really holds the requested limits and models (it could ignore a field)."""
    info = team_info(mk, team_id).get("team_info")
    info = info if isinstance(info, dict) else {}
    want = {"max_budget": team["max_budget"], "budget_duration": team["budget_duration"],
            "rpm_limit": team["rpm_limit"]}
    same = all(not isinstance(info.get(k), bool) and isinstance(info.get(k), type(v) if isinstance(v, str) else (int, float))
               and info.get(k) == v for k, v in want.items())      # True is not 1; numbers compare by value
    models = info.get("models")
    if not isinstance(models, list) or not all(isinstance(m, str) for m in models):
        return False                                   # a malformed answer is a mismatch, not a crash
    return same and sorted(models) == sorted(team["models"])


def offboard_team(mk, team):
    """Delete the keys of one marked team by token, then the team by ID; read both back."""
    if not is_ours(team):
        raise Fail("team %r was not created by onboard.py (no marker); refusing to remove it" % team.get("team_alias"))
    tid = team["team_id"]
    tokens = team_keys(mk, tid)
    ks = None
    if tokens:
        ks, _, _, _ = http("POST", "/key/delete", mk, {"keys": tokens})
        if ks != 200:
            raise Fail("key/delete: HTTP %d" % ks)
        if team_keys(mk, tid):
            raise Fail("keys still listed for the team after key/delete")
    ts, _, _, _ = http("POST", "/team/delete", mk, {"team_ids": [tid]})
    if ts != 200:
        raise Fail("team/delete: HTTP %d" % ts)
    gone = all(t["team_id"] != tid for t in list_teams(mk))
    if not gone:
        raise Fail("team still listed after team/delete")
    return {"keys_deleted": len(tokens), "key_delete_status": ks, "team_delete_status": ts}


def offboard(mk, team_alias):
    found = teams_with_alias(mk, team_alias)
    results = [offboard_team(mk, t) for t in found]
    return {"teams_removed": len(results), "keys_deleted": sum(r["keys_deleted"] for r in results),
            "team_gone": not teams_with_alias(mk, team_alias)}


def write_key_in_place(value):
    """Write the key to .secrets/onboard-last.key; create it 600 if missing. The file is checked on the
    opened descriptor (regular, owned by you, one link, mode 600) before anything is truncated."""
    path = os.path.join(GW_DIR, ".secrets", KEY_FILE)
    existed = os.path.lexists(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1 or \
                (existed and stat.S_IMODE(st.st_mode) != 0o600):
            raise Fail("%s must be a regular file owned by you, with one link and mode 600" % KEY_FILE)
        os.fchmod(fd, 0o600)
        os.ftruncate(fd, 0)
        os.write(fd, (value + "\n").encode("utf-8"))
    finally:
        os.close(fd)


def call(key, model):
    if model.startswith("embed"):
        body, path = {"model": model, "input": "Demo Mortgage Co. onboarding check"}, "/v1/embeddings"
    else:
        body = {"model": model, "messages": [{"role": "user", "content": "Reply with the single word: ok"}],
                "max_completion_tokens": 400}
        path = "/v1/chat/completions"
    status, hdrs, j, ms = http("POST", path, key, body, timeout=180)
    out = {"model": model, "status": status, "ms": ms}
    for h in HEADERS:
        v = hdrs.get(h) if hdrs else None
        if v is not None:
            out[h] = v
    j = j if isinstance(j, dict) else {}
    if status == 200 and model.startswith("embed"):
        data = j.get("data")
        embedding = data[0].get("embedding") if isinstance(data, list) and data and isinstance(data[0], dict) else None
        valid = isinstance(embedding, list) and all(type(v) is int or (type(v) is float and math.isfinite(v))
                                                    for v in embedding)
        out["dims"] = len(embedding) if valid else 0
    elif status == 200:
        out["content_nonempty"] = bool((((j.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip())
    return out


def run_onboarding(mk, spec, keep, out):
    team, key = spec["team"], spec["key"]
    if teams_with_alias(mk, team["alias"]):
        raise Fail("team already exists; run with --offboard first")
    body = {"team_alias": team["alias"], "models": team["models"], "max_budget": team["max_budget"],
            "budget_duration": team["budget_duration"], "rpm_limit": team["rpm_limit"],
            "metadata": {"org": "Demo Mortgage Co.", "note": team.get("note", ""), "managed_by": MANAGED_BY}}
    s, _, j, _ = http("POST", "/team/new", mk, body)
    j = j if isinstance(j, dict) else {}
    team_id = j.get("team_id") or (j.get("data") or {}).get("team_id")
    out["team_created"] = s == 200 and isinstance(team_id, str) and bool(team_id)
    if not out["team_created"]:
        raise Fail("team/new: HTTP %d" % s)
    created = time.monotonic()                        # timing starts when the team exists
    newkey, ok = "", False
    try:
        out["config_matches"] = config_matches(mk, team_id, team)   # before any key exists or any billed call
        if not out["config_matches"]:
            raise Fail("the gateway did not store the requested budget, period, RPM limit or models")
        s, _, j, _ = http("POST", "/key/generate", mk, {"key_alias": key["alias"], "team_id": team_id,
                                                        "metadata": {"managed_by": MANAGED_BY}})
        newkey = j.get("key", "") if s == 200 and isinstance(j, dict) and isinstance(j.get("key"), str) else ""
        newkey = newkey if CREDENTIAL_RE.fullmatch(newkey) else ""
        out["key_created"] = bool(newkey)
        if not newkey:
            raise Fail("key/generate: HTTP %d" % s)
        write_key_in_place(newkey)
        out["key_file_written"] = True
        calls = []
        for model in team["models"]:
            if model == REROUTE_TARGET:
                continue                              # the reroute target is not an onboarding goal
            c = call(newkey, model)
            c["s_since_create"] = round(time.monotonic() - created, 1)
            calls.append(c)
        out["seconds_to_first_200"] = next((c["s_since_create"] for c in calls if c["status"] == 200), None)
        refused = call(newkey, NOT_IN_SPEC)
        out["calls"] = calls + [refused]
        ok = (all(c["status"] == 200 and c.get("dims", 1) > 0 for c in calls)
              and refused["status"] in (401, 403) and out["config_matches"])
        out["checks_passed"] = ok
        if keep and ok:
            out["kept"] = True
            return True
    finally:
        if not out.get("kept"):
            try:
                out.update(offboard(mk, team["alias"]))
            except Fail as e:
                out["offboard_error"] = str(e)
                out["team_gone"] = False
    if newkey and out.get("team_gone"):
        probe = next((c["model"] for c in out.get("calls", []) if c["status"] == 200), None)
        if probe:
            out["after_offboard_status"] = call(newkey, probe)["status"]
            out["after_offboard_model"] = probe
    newkey = ""
    return ok and out.get("team_gone") is True and out.get("after_offboard_status") == 401 and not keep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("spec")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--keep", action="store_true")
    g.add_argument("--offboard", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if os.environ.get("ASCIINEMA_REC"):
        print("onboard.py: refusing to run inside a recording", file=sys.stderr)
        return 2
    with open(a.spec, "rb") as fh:
        spec = tomllib.load(fh)
    problems = validate(spec)
    team = spec.get("team") if isinstance(spec.get("team"), dict) else {}
    key = spec.get("key") if isinstance(spec.get("key"), dict) else {}
    out = {"spec": os.path.basename(a.spec), "team_alias": team.get("alias"), "key_alias": key.get("alias"),
           "spec_problems": problems, "kept": False, "team_created": False, "key_created": False}
    if problems or a.check:
        print(json.dumps(out))
        return 1 if problems else 0
    if not sys.stdin.isatty():
        print("onboard.py: refusing to run without an interactive terminal (agents and pipes are refused)",
              file=sys.stderr)
        return 2
    rc = 1
    try:
        check_url()
        mk = master_key()
        try:
            if a.offboard:
                out.update(offboard(mk, team["alias"]))
                rc = 0 if out["team_gone"] else 1
            else:
                rc = 0 if run_onboarding(mk, spec, a.keep, out) else 1
        finally:
            mk = ""
    except Fail as e:
        out["error"] = str(e)
    print(json.dumps(out))
    return rc


if __name__ == "__main__":
    sys.exit(main())
