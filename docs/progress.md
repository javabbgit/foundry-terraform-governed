# Progress

| Phase | Tag | Status | Result files |
|---|---|---|---|
| F1 Repository skeleton, resource group, budgets | f1-skeleton | done | f1_preflight.md, f1_static.md, f1_plan.md, f1_budget.md, f1_destroy.md, f1_permissions.md |
| F2 Foundry resources | f2-foundry | not started | |
| F3 Gateway integration | f3-gateway | not started | |
| F4 Verification and release | v1.0 | not started | |

## Notes

- F1 Azure run: apply started 2026-11-25 15:25 UTC, destroy finished 2026-11-25 15:40 UTC. Expected cost CA$0; confirm in Cost Management (filter by resource group) after 72 hours.
- Secret scanning and push protection: not available for a private personal repository (HTTP 422). Re-run the enable call on the day the repository goes public (F4).
