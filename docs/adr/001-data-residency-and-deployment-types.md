# ADR-001: Data residency and deployment types

## Status

Accepted (phase F1 to F3; measured again in the F4 release run).

## Context

The gateway routes requests by PII level: highly sensitive data (SIN, card and bank numbers) may only be processed where its residency is known. In this subscription, quota for chat models exists only as GlobalStandard in every region checked (Canada East, Canada Central, East US, East US 2); Standard (Regional) quota in Canada East exists only for embedding models. Microsoft documents a Standard deployment as processing and storing data in the deployment's geography, possibly in any region of that geography, and a GlobalStandard deployment as possibly running inference outside the geography while data at rest stays in it. Abuse monitoring applies to prompts and completions; the documentation does not exclude embeddings.

## Decision

- Two deployments in Canada East: `text-embedding-3-small` as Standard and a chat model as GlobalStandard (`gpt-5-mini` in phases F2 and F3, `gpt-oss-120b` from F4; see ADR-005) [D2, F4-D11].
- In the gateway they are two backends with their own jurisdiction: `embed-foundry-ca` is `CA`, mapped to the local class, so every level passes, including detector failure and non-English text; `chat-foundry` is `GLOBAL`, mapped to the approved class, the same row as the existing Anthropic backend: general PII is redacted, high PII, detector failure and non-English text are rerouted to the local model [D6, F3-D1].
- The gateway's policy plugin is not changed; only `governance/policy.toml` gains the two jurisdictions [F3-D1].
- Both deployments are treated as subject to abuse monitoring; checks assert only that abuse-monitoring storage is not disabled [F1-D6].

## Options rejected

- Forcing everything into Canada (no Regional chat quota exists for this subscription).
- Using East US (no residency benefit, and no Data Zone chat quota either).
- Treating the Regional deployment like any cloud backend (would waste the one place inside Canada that can take sensitive text).
- Adding a `regional` class to the plugin (changes code that was verified in the gateway's v1.0).

## Consequences

- "High PII goes to a Regional deployment" is true for embeddings only; high-PII chat goes to the local model.
- Audit rows for `embed-foundry-ca` use rule numbers R1 to R3, shared with local models.
- A Standard deployment may move data between regions of the Canada geography; it is not "Canada East only".

## Evidence

- [f4_deployments.md](../f4_deployments.md): actual SKUs of both deployments
- [f4_matrix.md](../f4_matrix.md): three PII levels against both deployments, with audit rows
- [f4_failcases.md](../f4_failcases.md): detector stopped and French text
