# F4 check: selftest (reverse tests)

Run: 2026-12-09 20:01 UTC

| Result | Assertion | Detail |
|---|---|---|
| PASS | README checks pass on a consistent fixture |  |
| PASS | reverse: a missing section -> FAIL |  |
| PASS | reverse: a hand-edited Results cell -> FAIL |  |
| PASS | reverse: Results markers in the wrong order -> no block |  |
| PASS | reverse: a result file from an earlier run (Run before this apply) -> FAIL |  |
| PASS | reverse: a result file made after destroy started -> FAIL |  |
| PASS | reverse: a malformed Summary line after a valid one -> FAIL |  |
| PASS | reverse: a failed assertion hidden behind a PASS summary -> FAIL |  |
| PASS | reverse: an incorrect passing assertion count -> FAIL |  |
| PASS | reverse: an incorrect warning count -> FAIL |  |
| PASS | reverse: a bare PASS cell with matching counts -> FAIL |  |
| PASS | reverse: the budget file with only one of its two reports -> FAIL |  |
| PASS | reverse: the budget file holding two copies of the same report -> FAIL |  |
| PASS | reverse: two summaries under one Run line -> FAIL |  |
| PASS | reverse: a different passing title replacing the subscription budget -> FAIL |  |
| PASS | reverse: two Run lines in one report and none in the other -> FAIL |  |
| PASS | reverse: two summaries in one report and none in the other -> FAIL |  |
| PASS | reverse: a different passing report substituted for positive controls -> FAIL |  |
| PASS | reverse: a different saved plan report within the old two-hour window -> FAIL |  |
| PASS | reverse: an earlier report claiming the applied plan digest -> FAIL |  |
| PASS | reverse: a cleanup report timed after release completion -> FAIL |  |
| PASS | reverse: a different cleanup report timed within this run -> FAIL |  |
| PASS | reverse: a cleanup report without completion evidence -> FAIL |  |
| PASS | onboarding output: the synthetic gateway runs without credential output |  |
| PASS | reverse: a synthetic credential reaching stdout -> FAIL |  |
| PASS | reverse: a synthetic credential reaching stderr -> FAIL |  |
| PASS | README checks pass again once the files are restored |  |
| PASS | reverse: a broken docs link -> FAIL |  |
| PASS | reverse: a result file with FAIL makes the row and the block FAIL |  |
| PASS | ADR checks pass on the fixture |  |
| PASS | reverse: ADR index naming the files without links -> FAIL |  |
| PASS | reverse: an ADR with an empty Evidence section -> FAIL |  |
| PASS | reverse: an evidence link under a later heading -> FAIL |  |
| PASS | reverse: an ADR evidence file that does not exist -> FAIL |  |
| PASS | reverse: a missing ADR -> FAIL |  |
| PASS | apply file: a failed destroy (6 removed) finished by recovery (5) passes |  |
| PASS | reverse: attempts that leave a resource in state -> FAIL |  |
| PASS | reverse: only the recovery attempt recorded (removed 5 of 11) -> FAIL |  |
| PASS | reverse: an attempt line whose numbers do not agree -> FAIL |  |
| PASS | reverse: attempts that add up to 11 but do not chain -> FAIL |  |
| PASS | reverse: an apply that also changed something -> FAIL |  |
| PASS | reverse: 'Second plan: exit 01' -> FAIL |  |
| PASS | reverse: an attempt line without its ID -> FAIL |  |
| PASS | reverse: an apply that finished with a non-zero exit -> FAIL |  |
| PASS | reverse: a public address after a dot in a name or file name -> FAIL |  |
| PASS | reverse: the former employer's name only in a file name -> FAIL |  |
| PASS | apply file: a destroy that failed before its first deletion, then a full one, passes |  |
| PASS | reverse: the same attempt recorded twice -> FAIL |  |
| PASS | reverse: a second creation summary next to the good one -> FAIL |  |
| PASS | forbidden word: clean texts pass |  |
| PASS | reverse: the former employer's name in any case -> FAIL |  |
| PASS | reverse: the name inside a binary file -> FAIL |  |
| PASS | IP samples: documentation and private addresses pass |  |
| PASS | reverse: a public address in a sample -> FAIL |  |
| PASS | reverse: a public address right after an underscore -> FAIL |  |
| PASS | reverse: a public address only in a file name -> FAIL |  |
| PASS | hard rules: the onboarding rule as a numbered hard rule passes |  |
| PASS | reverse: the onboarding rule as a bullet, not a numbered rule -> FAIL |  |
| PASS | reverse: a whole fenced Hard rules example with the rule, real section without it -> FAIL |  |
| PASS | reverse: an address after a number in file content -> FAIL |  |
| PASS | reverse: the onboarding rule only inside a tilde fence -> FAIL |  |
| PASS | reverse: the onboarding rule only inside a code fence -> FAIL |  |
| PASS | reverse: the onboarding rule only mentioned outside the hard rules -> FAIL |  |
| PASS | onboard.validate accepts the analytics spec shape |  |
| PASS | reverse: onboard.validate rejects chat-cloud in models |  |
| PASS | reverse: onboard.validate rejects chat-foundry without chat-default |  |
| PASS | reverse: onboard.validate rejects budget over $1.00 |  |
| PASS | reverse: onboard.validate rejects RPM over 30 |  |
| PASS | onboard checks pass on a synthetic run |  |
| PASS | reverse: a model outside the spec answering 200 -> FAIL |  |
| PASS | reverse: the old key still working after offboarding -> FAIL |  |
| PASS | reverse: a previously refused alias cannot prove key revocation |  |
| PASS | reverse: a kept team as release evidence -> FAIL |  |
| PASS | reverse: missing call IDs matched to audit rows without IDs -> FAIL |  |
| PASS | reverse: an audit row for another key -> FAIL |  |
| PASS | reverse: a negative time to first 200 -> FAIL |  |
| PASS | reverse: a boolean time to first 200 -> FAIL |  |
| PASS | controls pass when both refused keys can make an allowed call |  |
| PASS | reverse: an invalid key behind a refusal (control 401) -> FAIL |  |
| PASS | publish checks pass on a public repository with protection on |  |
| PASS | reverse: another owner's repository with the same name -> FAIL |  |
| PASS | reverse: push protection disabled -> FAIL |  |
| PASS | gwpublic checks pass on the expected refs |  |
| PASS | reverse: foundry-integration not pushed -> FAIL |  |
| PASS | reverse: foundry-integration still on the F3 commit (model switch not pushed) -> FAIL |  |
| PASS | reverse: remote main is some other commit than the verified README commit -> FAIL |  |
| PASS | permission checks pass on the F4 rules |  |
| PASS | reverse: a wildcard allow for f4check -> FAIL |  |
| PASS | reverse: no deny for onboard.py -> FAIL |  |
| PASS | scanner finds no key-fetch command in f4check.py itself |  |
| PASS | forbidden-word scan finds nothing in f4check.py itself |  |

Summary: PASS (PASS 91, FAIL 0, WARN 0)
