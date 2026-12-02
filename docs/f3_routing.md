# F3 check: gateway routing to Foundry

Run: 2026-12-02 00:55 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | both aliases answer 200 (3 calls) | 200, 200, 200 |
| PASS | client temperature + max_tokens accepted on chat-foundry (dropped / mapped by the gateway) |  |
| PASS | all three calls went to the Foundry account host | ais-ftg-1980bd.openai.azure.com |
| PASS | model group header names the alias | chat-foundry, chat-foundry, embed-foundry-ca |
| PASS | embedding has 1536 dimensions | 1536 |
| PASS | audit served_model tells the two deployments apart | chat-foundry, chat-foundry, embed-foundry-ca |
| PASS | audit rows carry the F3 policy version |  |

Summary: PASS (PASS 7, FAIL 0, WARN 0)
