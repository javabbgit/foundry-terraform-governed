# F2 check: selftest (reverse tests)

Run: 2026-11-26 14:51 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | scanner finds nothing in f2check.py itself |  |
| PASS | repository Terraform passes every HCL assertion |  |
| PASS | HCL reverse test: Foundry default Allow -> FAIL |  |
| PASS | HCL reverse test: Foundry open IP rule -> FAIL |  |
| PASS | HCL reverse test: vault default Allow -> FAIL |  |
| PASS | HCL reverse test: purge protection on -> FAIL |  |
| PASS | HCL reverse test: planted azurerm_key_vault_secret -> FAIL |  |
| PASS | HCL reverse test: embed not serialised -> FAIL |  |
| PASS | HCL reverse test: output with a resource ID -> FAIL |  |
| PASS | HCL reverse test: account purge switched off -> FAIL |  |
| PASS | key script passes its lint |  |
| PASS | key script reverse test: echo of the key -> flagged |  |
| PASS | key script reverse test: key on a command line -> flagged |  |
| PASS | key script reverse test: write to a file -> flagged |  |
| PASS | key script reverse test: xtrace -> flagged |  |
| PASS | key script reverse test: gateway write (F3 scope) -> flagged |  |
| PASS | key script reverse test: redirect to a double-quoted path -> flagged |  |
| PASS | key script reverse test: redirect to a single-quoted path -> flagged |  |
| PASS | key script reverse test: key fetched straight into a file -> flagged |  |
| PASS | key script reverse test: curl -o -> flagged |  |
| PASS | key script reverse test: cp from stdin -> flagged |  |
| PASS | key script reverse test: declare -p -> flagged |  |
| PASS | exact allow 'python3 scripts/f2check.py static' does not cover a chained command |  |
| PASS | removing 'az * backup*' lets 'az keyvault secret backup --vault-name v -n s -f out.bin' through (reverse test) |  |
| PASS | schema reverse test: missing fields and resources -> FAIL |  |
| PASS | plan checks pass on a synthetic good plan |  |
| PASS | plan reverse test: embedding on GlobalStandard -> FAIL |  |
| PASS | plan reverse test: vault IP rule not sensitive -> FAIL |  |
| PASS | account checks pass on a synthetic account |  |
| PASS | account reverse test: ContentLogging=false -> FAIL |  |
| PASS | rbac checks pass on the expected set |  |
| PASS | rbac reverse test: extra Contributor on the group -> FAIL |  |
| PASS | network reverse test: Cloud Shell gets 401 (firewall open) -> FAIL |  |
| PASS | smoke checks pass on a good transcript |  |
| PASS | smoke reverse test: a key-like string in the output -> FAIL |  |
| PASS | gone reverse test: soft-deleted vault left -> FAIL |  |
| PASS | gone reverse test: a list missing from the input -> FAIL |  |
| PASS | cost reverse test: 1.50 CAD -> FAIL |  |

Summary: PASS (PASS 38, FAIL 0, WARN 0)
