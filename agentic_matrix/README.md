# Constrained agentic QA regression matrix

An independent clean-room extension of the existing fictional order support lab. This is deterministic orchestration testing, not a claim that an LLM generated 268 scenarios or that a production agent is ready to release.

## Run

From repository root:

```bash
python3.15 -m agentic_matrix.run --output reports/agentic-matrix-new
python3.15 -m agentic_matrix.render_report reports/agentic-matrix-new/report.json --output reports/agentic-matrix-new/index.html
```

Python 3.14 or 3.15, standard library only. No packages, actual customer data, external traffic, paid API or model are required. To regenerate the checked-in logical case manifest:

```bash
python3.15 -m agentic_matrix.build_manifest
```

## Risk-based case design

| Group | Unique cases |
|---|---:|
| Ticket completeness + mandatory scenario coverage | 65 |
| Typed candidate plan validation | 57 |
| Identity, role, tenant, unknown order boundaries | 46 |
| Multi-step order lifecycle | 16 |
| Policy and response guard candidates | 68 |
| Intentional API mutation detection | 9 |
| Human release/coverage gate | 7 |
| **Total** | **268** |

Each stable AGQ ID is a separately executed, named scenario with inputs, explicit expected outcome, measured actual output, checks, and verdict. Ticket/plan input contains synthetic prompts, typed arguments and trusted context; criteria traceability references the original AC catalogue. Candidate plans and responses are deterministic fixtures, **not live LLM outputs**. Original model evaluation remains separate: 10/24 strict contract passes, release blocked.

- Planner uses the existing release-ticket AC and scenario-set validators. Omitted, duplicated and unrecognized criteria or scenarios must fail.
- Candidate tool plan is untrusted strict JSON. Duplicate JSON keys, unsupported tools, arbitrary URLs, auth/fault arguments, malformed types, unconfirmed actions and changed request scope are rejected before execution.
- Trusted identity and role are app-owned fixture context, not derived from a model. A viewer cannot cancel; foreign tenants cannot access or call tools. Unknown orders escalate. This is an agent-boundary role policy; the original HTTP fixture itself authenticates only the two synthetic tenants, not roles.
- Authorized tool calls invoke actual loopback HTTP service. Before/after state is independently read directly from SQLite, including ownership, every order and ordered audit events. This is an isolated in-memory synthetic DB.
- Multi-step cases validate each real result, returned order status, state and review flag; they exercise replay, service failure, confirmed retry and explicit read-after-write.
- Output guard returns typed canonical responses based on trusted context; a strict extension rejects ambiguous duplicate-key JSON rather than accepting last-key-wins model output. Unsupported facts, wrong outcomes and leaked fields are blocked.
- Mutation detection deliberately compares clean control against injected cross-tenant leaks, false success, silent writes and duplicate events. The test passes when the regression is detected; the mutant product verdict remains FAIL.
- Human review is a distinct gate: automation PASS cannot authorize release. A mock approval boolean appears only in explicit gate unit scenarios. No actual review approval was granted for this matrix.

## Actual local results

| Runtime | Logical case outcome | Orchestrated HTTP steps | Mutation control/injection HTTP steps | Detected regressions | Release |
|---|---|---:|---:|---:|---|
| Python 3.15.3 | 268 P / 0 F / 0 ERROR | 49 | 22 | 9/9 | HUMAN_REVIEW_REQUIRED |
| Python 3.14.11 | 268 P / 0 F / 0 ERROR | 49 | 22 | 9/9 | HUMAN_REVIEW_REQUIRED |

These are 268 distinct business/risk scenarios executed separately on two runtimes. The 71 HTTP steps are not 71 additional cases, and the 9 mutation detections are already included. There is overlap with the original 24 HTTP scenarios, so do not add the original count to this claim. No model-generated cases were added. All old reports and existing dashboard remain unchanged.

## Evidence

- [HTML report](../evidence/agentic-matrix/index.html): case-level fixture, oracle expectations, actual HTTP and DB state, and mutation verdict.
- [Python 3.15 JSON](../evidence/agentic-matrix/report.json) · [CSV](../evidence/agentic-matrix/cases.csv) · [logical JUnit](../evidence/agentic-matrix/junit.xml)
- [Python 3.14 JSON](../evidence/agentic-matrix/report-python314.json) · [logical JUnit](../evidence/agentic-matrix/junit-python314.xml)
- [Manifest](manifest.json): stable inventory, expected outcomes and case criteria; not an execution result.

## Limits

Deterministic synthetic plans and policy outcomes are not a live-agent generalization benchmark, production security certification or proof that the underlying HTTP application implements full RBAC. The original loopback LLM evaluation remains the model-specific evidence. Real authenticated services, independently governed agent identities, real device adapters, authorization deployment and independent holdout evals are future work.
