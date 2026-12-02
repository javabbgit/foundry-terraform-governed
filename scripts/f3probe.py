#!/usr/bin/env python3
"""F3 probe: call the local gateway with synthetic requests and print what happened as JSON.

Run by a human only (both permission files deny it): it reads the gateway's virtual keys
from .secrets/p3-keys.json in the gateway repository. Like the f*check scripts it is
stdlib only. Its output carries metadata only: case IDs, aliases, HTTP codes, response
headers (call ID, model group, backend host, x-governance-*), token counts and embedding
sizes. It never prints a key, a prompt or an answer. Pipe it into f3check.py together with
the audit rows the human queries from Postgres; the F3 manual gives every command.

    scripts/f3probe.py routing
    scripts/f3probe.py matrix
    scripts/f3probe.py failcases --reason detector     (Presidio stopped by the human first)
    scripts/f3probe.py failcases --reason language
    scripts/f3probe.py allowlist
    scripts/f3probe.py canary
    scripts/f3probe.py cloudstream                     (chat-cloud / Anthropic: redaction, plain and streamed)

All prompts and PII values are synthetic (Demo Mortgage Co.); the SINs are synthetic,
pass the Luhn check and are not known to belong to anyone.
"""
import argparse
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

GW_DIR = os.environ.get("GW_DIR", os.path.expanduser("~/projects/llm-gateway-governance"))
DEFAULT_KEYS = os.path.join(GW_DIR, ".secrets", "p3-keys.json")
DEFAULT_URL = "http://127.0.0.1:4000"
CHAT, EMBED = "chat-foundry", "embed-foundry-ca"
CLOUD, CLOUD_KEY = "chat-cloud", "mkt-copywriter"   # review-r6 R6-2: Anthropic path on the upgraded LiteLLM
OWN_KEY = "ftg-demo"
PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z_]*_\d+\]")   # gateway redaction placeholders such as [PERSON_1]
RESTORED_NAME = "Emily"                                # the synthetic name in TEXT["general"]
HEADERS = ("x-litellm-call-id", "x-litellm-model-group", "x-litellm-model-api-base",
           "x-governance-action", "x-governance-rule", "x-governance-level",
           "x-governance-reason", "x-governance-routed-model", "x-governance-pii")

# Synthetic texts (taken from the gateway's own corpus, tests/pii_corpus.jsonl).
TEXT = {
    "none": "Summarize the benefits of a 5-year fixed-rate mortgage in three short bullet points.",
    "general": "Draft a short thank-you note to Emily Tremblay for choosing us for her renewal.",
    "high": "Applicant SIN: 193 456 787. Please verify the employment letter.",
    "french": "Bonjour, veuillez envoyer le dossier de renouvellement à Marie Gagnon avant vendredi.",
}


def load_keys(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return {alias: (v.get("key") if isinstance(v, dict) else v) for alias, v in data.items()}


def call(url, key, path, body, timeout=180):
    req = urllib.request.Request(url.rstrip("/") + path, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    t0 = time.monotonic()
    stream = bool(body.get("stream"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, hdrs = r.status, r.headers
            raw = _read_stream(r) if stream and status == 200 else r.read()
    except urllib.error.HTTPError as e:
        status, hdrs, raw = e.code, e.headers, e.read()
    except (urllib.error.URLError, OSError) as e:
        return {"status": 0, "error": type(e).__name__, "ms": int((time.monotonic() - t0) * 1000)}
    out = {"status": status, "ms": int((time.monotonic() - t0) * 1000)}
    for h in HEADERS:
        v = hdrs.get(h)
        if v is None:
            continue
        if h == "x-litellm-model-api-base":
            v = urllib.parse.urlsplit(v).hostname or ""
        out[h] = v
    if isinstance(raw, dict):          # streamed answer, already assembled by _read_stream
        j = raw
    else:
        try:
            j = json.loads(raw or b"{}")
        except ValueError:
            j = {}
    if "chunks" in j:
        out["stream_chunks"] = j["chunks"]
    if status == 200 and "choices" in j:
        ch = (j.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        text = msg.get("content") or ""
        out["content_nonempty"] = bool(text.strip())
        out["name_restored"] = RESTORED_NAME in text          # booleans only: the answer itself is never printed
        out["placeholder_left"] = bool(PLACEHOLDER_RE.search(text))
        out["finish_reason"] = ch.get("finish_reason")
        u = j.get("usage") or {}
        out["total_tokens"] = u.get("total_tokens")
        out["reasoning_tokens"] = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
    elif status == 200 and "data" in j:
        emb = ((j.get("data") or [{}])[0]).get("embedding") or []
        out["dims"] = len(emb)
        out["total_tokens"] = (j.get("usage") or {}).get("total_tokens")
    elif status != 200:
        err = j.get("error") if isinstance(j.get("error"), dict) else {}
        out["error_type"] = str(err.get("type") or "")[:40]
    return out


def _read_stream(resp):
    """Assemble an OpenAI-style SSE stream into {"choices": [{"message": {"content": ...}}], "chunks": n}."""
    parts, chunks, finish, usage = [], 0, None, {}
    for line in resp:
        line = line.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            ev = json.loads(data)
        except ValueError:
            continue
        chunks += 1
        for ch in ev.get("choices") or []:
            parts.append(((ch.get("delta") or {}).get("content")) or "")
            finish = ch.get("finish_reason") or finish
        usage = ev.get("usage") or usage
    return {"choices": [{"message": {"content": "".join(parts)}, "finish_reason": finish}], "usage": usage, "chunks": chunks}


def chat_body(text, **extra):
    body = {"model": CHAT, "messages": [{"role": "user", "content": text}]}
    body.update(extra)
    return body


def run(cases, url, keys):
    rows = []
    for case_id, key_alias, alias, path, body, expect in cases:
        if key_alias not in keys or not keys[key_alias]:
            rows.append({"case": case_id, "key_alias": key_alias, "alias": alias, "status": 0,
                         "error": "no key for %s in p3-keys.json" % key_alias, "expect": expect})
            continue
        r = call(url, keys[key_alias], path, body)
        r.update({"case": case_id, "key_alias": key_alias, "alias": alias, "expect": expect})
        rows.append(r)
    return rows


def cases_routing():
    return [
        ("routing-chat", OWN_KEY, CHAT, "/v1/chat/completions",
         chat_body("Reply with the single word: ok", temperature=0.2, max_tokens=400), "200 from Foundry chat"),
        ("routing-chat-plain", OWN_KEY, CHAT, "/v1/chat/completions",
         chat_body("Reply with the single word: ok", max_completion_tokens=400), "200 from Foundry chat"),
        ("routing-embed", OWN_KEY, EMBED, "/v1/embeddings",
         {"model": EMBED, "input": "Demo Mortgage Co. synthetic routing test"}, "200 from Foundry embedding, 1536 dims"),
    ]


def cases_matrix():
    out = []
    for level in ("none", "general", "high"):
        out.append(("matrix-chat-" + level, OWN_KEY, CHAT, "/v1/chat/completions",
                    chat_body(TEXT[level], max_tokens=400), "D6 Global row, level " + level))
        out.append(("matrix-embed-" + level, OWN_KEY, EMBED, "/v1/embeddings",
                    {"model": EMBED, "input": TEXT[level]}, "D6 Regional row, level " + level))
    return out


def cases_fail(reason):
    text = TEXT["none"] if reason == "detector" else TEXT["french"]
    return [
        ("fail-%s-chat" % reason, OWN_KEY, CHAT, "/v1/chat/completions", chat_body(text, max_tokens=400),
         "Global: reroute to local"),
        ("fail-%s-embed" % reason, OWN_KEY, EMBED, "/v1/embeddings", {"model": EMBED, "input": text},
         "Regional: pass"),
    ]


def cases_allowlist():
    hello = "Reply with the single word: ok"
    return [
        ("allow-marketing-chat-foundry", "mkt-copywriter", CHAT, "/v1/chat/completions", chat_body(hello),
         "rejected: marketing is not on the Foundry allow-list"),
        ("allow-underwriting-embed-foundry", "uw-loan-assistant", EMBED, "/v1/embeddings",
         {"model": EMBED, "input": "x"}, "rejected: underwriting is local-only"),
        ("allow-ftg-chat-cloud", OWN_KEY, "chat-cloud", "/v1/chat/completions",
         dict(chat_body(hello), model="chat-cloud"), "rejected: Foundry team may not use Anthropic"),
        ("allow-ftg-chat-deepseek", OWN_KEY, "chat-deepseek", "/v1/chat/completions",
         dict(chat_body(hello), model="chat-deepseek"), "rejected: Foundry team may not use the unapproved vendor"),
        ("allow-ftg-chat-default-direct", OWN_KEY, "chat-default", "/v1/chat/completions",
         dict(chat_body(hello), model="chat-default"),
         "200 by design: chat-default is on the list as the reroute target, so direct calls pass too"),
    ]


def cases_canary(marker):
    return [
        ("canary-chat-pass", OWN_KEY, CHAT, "/v1/chat/completions",
         chat_body("Do not repeat this tag: " + marker + ". Reply with the single word: ok", max_tokens=400), "pass"),
        ("canary-chat-redact", OWN_KEY, CHAT, "/v1/chat/completions",
         chat_body("Thank Emily Tremblay for her renewal. Reference " + marker + ".", max_tokens=400), "redact"),
        ("canary-embed", OWN_KEY, EMBED, "/v1/embeddings",
         {"model": EMBED, "input": "Demo Mortgage Co. reference " + marker}, "pass"),
    ]


def cases_cloudstream():
    plain = dict(chat_body(TEXT["general"], max_tokens=200), model=CLOUD)
    streamed = dict(plain, stream=True)
    return [
        ("cloud-redact-plain", CLOUD_KEY, CLOUD, "/v1/chat/completions", plain,
         "R5: the name goes to Anthropic as a placeholder; the answer comes back with the name restored"),
        ("cloud-redact-stream", CLOUD_KEY, CLOUD, "/v1/chat/completions", streamed,
         "R5 on a streamed request: the gateway buffers, restores and replays the stream"),
    ]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["routing", "matrix", "failcases", "allowlist", "canary", "cloudstream"])
    ap.add_argument("--reason", choices=["detector", "language"])
    ap.add_argument("--keys", default=DEFAULT_KEYS)
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--settle", type=float, default=5.0, help="seconds to wait so the audit rows are complete")
    a = ap.parse_args()
    if a.mode == "failcases" and not a.reason:
        ap.error("failcases needs --reason detector|language")
    if os.environ.get("ASCIINEMA_REC"):
        print("f3probe.py: refusing to run inside a recording", file=sys.stderr)
        return 2
    keys = load_keys(a.keys)
    marker = None
    if a.mode == "routing":
        cases = cases_routing()
    elif a.mode == "matrix":
        cases = cases_matrix()
    elif a.mode == "failcases":
        cases = cases_fail(a.reason)
    elif a.mode == "allowlist":
        cases = cases_allowlist()
    elif a.mode == "cloudstream":
        cases = cases_cloudstream()
    else:
        marker = "f3canary-" + secrets.token_hex(8)
        cases = cases_canary(marker)
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rows = run(cases, a.url, keys)
    time.sleep(a.settle)
    out = {"mode": a.mode, "reason": a.reason, "started_utc": started, "calls": rows}
    if marker:
        out["marker"] = marker
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
