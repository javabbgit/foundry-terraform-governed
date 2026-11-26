#!/usr/bin/env python3
"""Mask identifiers and secrets in raw command output before it goes into docs/.

Usage:
    some-command | python3 scripts/redact.py > docs/raw_excerpt.txt
    python3 scripts/redact.py --selftest

Masks (in this order):
  1. Literal values of ARM_SUBSCRIPTION_ID, ARM_TENANT_ID, TF_VAR_allowed_ip and
     TF_VAR_budget_contact_email, when those variables are set.
  2. GUIDs (subscription, tenant, principal, object IDs).
  3. E-mail addresses.
  4. IPv4 addresses, except 127.0.0.1, 0.0.0.0 and the documentation ranges
     192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24.
  5. Key-like strings: sk- style keys and runs of 32+ base64/hex characters.

A count of replacements goes to stderr; the text itself is never echoed elsewhere.
"""
import os
import re
import sys

ENV_VARS = ("ARM_SUBSCRIPTION_ID", "ARM_TENANT_ID", "TF_VAR_allowed_ip", "TF_VAR_budget_contact_email")

GUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
IPV4 = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
SK_KEY = re.compile(r"\bsk-[A-Za-z0-9_-]{8,}")
LONG_TOKEN = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/_-]{32,}={0,2}(?![A-Za-z0-9+/=_-])")

ALLOWED_IPS = {"127.0.0.1", "0.0.0.0"}
DOC_PREFIXES = ("192.0.2.", "198.51.100.", "203.0.113.")


def _ip_sub(match):
    ip = match.group(0)
    if ip in ALLOWED_IPS or ip.startswith(DOC_PREFIXES):
        return ip
    return "<IP>"


def _token_sub(match):
    tok = match.group(0)
    # Leave long words that are clearly not keys: Terraform/Azure resource paths
    # are split on '/', so a 32+ run without digits is almost always prose.
    if not any(c.isdigit() for c in tok):
        return tok
    return "<REDACTED>"


def redact(text, env=None):
    env = os.environ if env is None else env
    counts = {}

    def apply(name, pattern, repl, s):
        new, n = pattern.subn(repl, s)
        if n:
            counts[name] = counts.get(name, 0) + n
        return new

    for var in ENV_VARS:
        val = env.get(var, "").strip()
        if len(val) >= 4:
            n = text.count(val)
            if n:
                text = text.replace(val, "<" + var + ">")
                counts[var] = n
    text = apply("guid", GUID, "<GUID>", text)
    text = apply("email", EMAIL, "<EMAIL>", text)
    text = apply("ipv4", IPV4, _ip_sub, text)
    text = apply("sk_key", SK_KEY, "<REDACTED>", text)
    text = apply("long_token", LONG_TOKEN, _token_sub, text)
    return text, counts


def selftest():
    env = {"ARM_SUBSCRIPTION_ID": "11111111-2222-3333-4444-555555555555",
           "TF_VAR_allowed_ip": "10.9.8.7",
           "TF_VAR_budget_contact_email": "someone@example.org"}
    sample = (
        "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-x\n"
        "tenant aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee\n"
        "ip 10.9.8.7 other 172.16.4.5 local 127.0.0.1 doc 203.0.113.7\n"
        "mail someone@example.org other a.b@contoso.com\n"
        "key sk-test-abcdefghijklmnop azure 3f9c2a7b8d1e4f60a5b2c3d4e5f60718\n"
        "words thisisaverylongidentifierwithoutanydigitsatall\n"
    )
    out, counts = redact(sample, env)
    checks = [
        ("subscription masked", "11111111-2222" not in out),
        ("tenant GUID masked", "aaaaaaaa-bbbb" not in out),
        ("allowed_ip masked", "10.9.8.7" not in out),
        ("other IPv4 masked", "172.16.4.5" not in out),
        ("127.0.0.1 kept", "127.0.0.1" in out),
        ("doc IP kept", "203.0.113.7" in out),
        ("emails masked", "@example.org" not in out and "@contoso.com" not in out),
        ("sk- key masked", "sk-test" not in out),
        ("hex key masked", "3f9c2a7b8d1e" not in out),
        ("digitless word kept", "thisisaverylongidentifierwithoutanydigitsatall" in out),
        ("env var label used", "<ARM_SUBSCRIPTION_ID>" in out),
    ]
    failed = 0
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
        failed += 0 if ok else 1
    print("redact selftest: %s (%d/%d)" % ("PASS" if not failed else "FAIL", len(checks) - failed, len(checks)))
    return 1 if failed else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    text = sys.stdin.read()
    out, counts = redact(text)
    sys.stdout.write(out)
    summary = ", ".join("%s=%d" % kv for kv in sorted(counts.items())) or "none"
    sys.stderr.write("redact: replacements: %s\n" % summary)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
