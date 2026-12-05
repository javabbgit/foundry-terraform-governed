# Progress

| Phase | Tag | Status | Result files |
|---|---|---|---|
| F1 Repository skeleton, resource group, budgets | f1-skeleton | done | f1_preflight.md, f1_static.md, f1_plan.md, f1_budget.md, f1_destroy.md, f1_permissions.md |
| F2 Foundry resources | f2-foundry | done | f2_permissions.md, f2_schema.md, f2_f1static.md, f2_static.md, f2_selftest.md, f2_plan.md, f2_apply.md, f2_smoke.md, f2_account.md, f2_deployments.md, f2_keyvault.md, f2_rbac.md, f2_network.md, f2_telemetry.md, f2_destroy.md |
| F3 Gateway integration | f3-gateway | not started | |
| F4 Verification and release | v1.0 | not started | |

## Notes

- F1 Azure run: apply started 2026-11-25 15:25 UTC, destroy finished 2026-11-25 15:40 UTC. Cost: CA$0.00, confirmed in Cost Management on 2026-11-29 (no cost rows; window closed more than 72 hours earlier; docs/f1_cost.md).
- Secret scanning and push protection: not available for a private personal repository (HTTP 422). Re-run the enable call on the day the repository goes public (F4).
- F2 Azure run: apply started 2026-11-26 15:05 UTC, destroy finished 2026-11-26 16:24 UTC; azurerm locked at 5.15.0. Cost: CA$0.00 (1 cost row, total rounds to 0.00; window 2026-11-26; docs/f2_cost.md). The log-analytics CLI extension was 1.0.0b3 (preview), used only for the read-only telemetry query.
- F3 (2026-12-02 UTC): gateway integration. Gateway branch foundry-integration and tag foundry-f3 stay local; they go public with this repository in F4. Gateway main gained a Provenance & originality section. Apply 00:43 to 00:47 UTC, destroy 01:12 to 01:39 UTC (docs/f3_apply.md). Results: f3_routing, f3_matrix, f3_failcases, f3_allowlist, f3_canary, plus f3_permissions, f3_versions, f3_models, f3_litellm, f3_regression, f3_static, f3_selftest, f3_gateway, f3_egress, f3_plan, f3_apply, f3_smoke, f3_destroy. Cost: CA$0.00 (1 cost row, total rounds to 0.00; window 2026-12-02 to 2026-12-05; docs/f3_cost.md)..
