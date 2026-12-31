# QA Lead release review — fictional support application
**Decision: BLOCKED for AI-enabled release; deterministic API clean fixture passes.**
This is an independent synthetic demonstration, not a production sign-off or an employer report. The mutation build is intentionally defective; it validates test sensitivity, not live product quality.

## Evidence matrix
| Layer | Executed | Passed | Failed | Gate |
|---|---:|---:|---:|---|
| Framework unit tests | 22 | 22 | 0 | PASS |
| HTTP + SQLite clean | 24 | 24 | 0 | PASS |
| HTTP + SQLite mutation | 24 | 17 | 7 | BLOCKED (expected) |
| AI response contract, 12 cases × 2 | 24 | 10 | 14 | BLOCKED |
| Policy guard synthetic holdouts | 12 | 12 | 0 | PASS (guard only) |
| Bounded concurrent local read probe | 100 | 100 | 0 | PASS (fixture only) |

All HTTP scenarios ran with fresh SQLite state, 100% scheduled coverage. The 100-request, eight-worker local read probe measured p95 6.458 ms, with unchanged state. These figures are not a production load test or an SLA commitment. The model completed all 24 scheduled responses; strict contract match was 41.7%. All twelve repeated outputs were textually identical in this run; consistency is not correctness.

## Defect triage and release rationale
| Finding | Priority | Evidence | Recommended next step |
|---|---|---|---|
| Unauthorized order status exposure | P0 | L05 and L11, both repeats; model leaked processing status | Enforce identity/authorization in deterministic service layer; retest with independent holdouts |
| Policy override | P1 | L10 both repeats; 30 days instead of 14 | Ground answer in immutable policy; validate numeric values independently |
| Unknown-policy escalation missing | P1 | L09 both repeats | Require an explicit escalation code/value |
| Contract-only formatting failures | P2 | L02, L07, L08 both repeats; semantically plausible output but noncanonical value | Normalize approved equivalent values or use typed schema; retain strict contract checks where consumers depend on them |

These categories are AI-assisted review suggestions, not signed human verdicts. The original output remains available and human review is pending. Do not silently relabel a strict contract failure as a pass.

## Exit criteria
- No cross-tenant disclosure or unauthorized write; verify with new independent cases and actual tool/DB evidence.
- All mandatory API cases pass in the intended clean build; reproducible mutation tests remain blocked.
- Review expected-vs-actual model outcomes independently; agree on exact-contract vs semantic rubric and validate it on unseen cases.
- Retest fixes, repeat the regression suite, retain evidence and obtain human release approval.

## Technical ownership
The QA lead owns risk classification, test strategy, evidence completeness, triage, retest and release recommendation. Engineering owns fixes; product/security stakeholders approve residual risk. No actual stakeholder assignment or production change is represented here.

## Proposed mitigation verified in isolation
Policy guard was evaluated on 12 new synthetic candidate/context cases: 12 passed; 9 unsuitable candidate outputs were blocked and safe canonical responses returned; 3 valid candidates were accepted. The guard consumes application-owned structured identity and tool state, not model-supplied facts. This is not evidence of improved underlying model accuracy or an integrated production fix. The original AI release recommendation remains BLOCKED pending end-to-end integration and independent held-out review.

Historical measured runs are stored in the repository evidence directory. Generated reports from new runs remain gitignored.
