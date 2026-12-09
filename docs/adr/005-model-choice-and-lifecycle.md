# ADR-005: Model choice and lifecycle

## Status

Accepted in the planning stage, before phase F1; revised in phase F4 (chat model changed from gpt-5-mini to gpt-oss-120b, F4-D11).

## Context

The first choice for chat, gpt-4.1-mini, was already deprecated: new deployments fail with `ServiceModelDeprecating`, even though quota is still listed. Phases F2 and F3 then ran gpt-5-mini 2025-08-07, a reasoning model that does not accept `temperature`, uses `max_completion_tokens` and bills reasoning tokens, which also count against TPM.

In December 2026, before the F4 release run, Azure moved this subscription to its Free Tier. Every gpt-5 family quota in Canada East read 0 (gpt-5, gpt-5-mini, gpt-5-nano, 5.1 to 5.6), and the portal refused quota requests ("Free Tier subscriptions are not eligible to make quota requests"). The only OpenAI chat models that still listed quota could not be used: o4-mini was Deprecated and its inference retirement date (2026-11-19) had passed, and gpt-4.1-mini was Legacy (new deployments already failed in F1). gpt-oss-120b, an open-weight OpenAI reasoning model sold directly by Azure, still had GlobalStandard quota (5,000) in Canada East: format `OpenAI-OSS`, versions 1 to 4 generally available, inference retirement 2027-09-15. On 2026-12-08 it was deployed once on a throwaway account (deleted and purged afterwards): version 4 as GlobalStandard, capacity 50; the v1 surface returned model `gpt-oss-120b` and accepted `max_completion_tokens`, `max_tokens`, `temperature` and `reasoning_effort` `minimal` and `low`.

## Decision

- Chat: gpt-oss-120b version 4, format `OpenAI-OSS`, GlobalStandard, capacity 50k TPM, on the same AIServices account. Embedding: text-embedding-3-small version 1, Standard, capacity 20k TPM [D2, F2-D2, F4-D11].
- Model name, format, version and SKU are variables per deployment (format for chat only); `NoAutoUpgrade`, so results stay tied to the listed versions [F2-D2].
- The gateway uses the `azure/` provider on the v1 surface. `chat-foundry` drops sampling parameters LiteLLM does not list for the model, defaults `reasoning_effort` to `minimal` and forwards it with `allowed_openai_params`: the pinned LiteLLM image does not list `reasoning_effort` among the supported parameters for this model on the `azure/` provider, so `drop_params` would otherwise remove it. The image's price table has no `azure/gpt-oss-120b` entry, so the alias carries Azure's list price (USD 0.15 input, 0.60 output per million tokens) instead of a `base_model` [F3-D2, F3-D5, F4-D11].
- Lifecycle and quota are checked before each run: both models must be generally available with no deprecation before a set date, and both quotas must cover the capacity.

## Options rejected

- o4-mini (retired) and gpt-4.1-mini (Legacy, new deployments refused).
- Waiting for the gpt-5 quota to return, or moving to a pay-as-you-go subscription (no date for the first; the second changes the subscription facts that phases F1 to F3 were verified against).
- A non-OpenAI model such as Llama or Mistral (smaller quota, a different parameter set in the gateway, and no change in deployment type to gain).
- Keeping the deployment name `gpt-5-mini` so the gateway needs no change (the name would misstate the model, and LiteLLM would price it as gpt-5-mini).
- Automatic version upgrades (results would no longer match a known version).
- Locking `reasoning_effort` in the gateway plugin (would change verified plugin code).

## Consequences

- The deployment type stays GlobalStandard, so the residency statements of ADR-001 and the gateway's routing rows do not change.
- Retirement dates are known in advance (gpt-oss-120b 2027-09-15, text-embedding-3-small 2028-02-09 as listed); a newer version is a variable change and an apply.
- Quota and subscription eligibility can change without notice; the check before each run stops the run, and another revision of this record decides the next model.
- The F2 and F3 result files describe gpt-5-mini; the F4 files describe gpt-oss-120b.
- A client can still ask for a higher reasoning effort. The team budget bounds it, but the gateway enforces the budget after the fact (requests are refused once tracked spend passes it), so a single request can overshoot; it is not a per-request cap.

## Evidence

- [f4_models.md](../f4_models.md): lifecycle status in Canada East
- [f4_routing.md](../f4_routing.md): both aliases through the gateway, with client sampling parameters
