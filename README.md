# Agentic QA Lab

[![QA lab verification](https://github.com/saSaimon/agentic-qa-lab/actions/workflows/qa.yml/badge.svg)](https://github.com/saSaimon/agentic-qa-lab/actions/workflows/qa.yml)

**Independent quality engineering portfolio demonstration** · Python · HTTP · SQLite · local LLM evaluation · CI

A fictional order-support product used to demonstrate rigorous ticket-driven QA, API contract testing, state verification, AI response evaluation and evidence-based release decisions. Created as an AI-assisted portfolio exercise. All data and system behavior are synthetic; this is not employer source code, a production environment or a claim of product sign-off.

## Reviewer's quick start

- [QA Lead release review](docs/QA_LEAD_RELEASE_REVIEW.md) — evidence, risks, triage and release gate.
- [Risk-based test strategy](docs/RISK_BASED_TEST_STRATEGY.md) — coverage and exit criteria.
- [Measured local evidence](evidence/) — raw JSON, CSV and Markdown reports from the local review run.
- [Architecture and constraints](docs/ARCHITECTURE.md) — simulator/planner design and limits.

## What was independently tested locally

| Layer | Result | Interpretation |
|---|---:|---|
| Original framework unit tests | 22/22 pass | Harness, schema, guard, planning and oracle checks |
| Ticket-driven synthetic simulator | 12/12 pass | Controlled fixture |
| Actual HTTP API + SQLite clean scenarios | 24/24 pass | HTTP contract, tenant boundaries and state |
| Intentional HTTP mutations | 17/24 pass, 7 fail | Expected gate block: false success, cross-tenant leakage, silent writes, duplicate events |
| Bounded loopback read probe | 100/100 valid; 8 workers | Fixture only, not a production capacity benchmark |
| Actual local Ollama Qwen2.5 1.5B response evaluation | 10/24 strict contract pass | 12 cases, two repetitions; AI release blocked |
| Independent policy-guard prototype | 12/12 pass | 9 unsuitable candidates blocked; 3 valid candidates accepted |

The dashboard upgrade was additionally verified locally with 27/27 tests on Python 3.14 and 3.15.3, plus browser rendering and a real HTTP run initiated through the dashboard (24/24 pass). The screenshots show the synthetic archived LLM result and new local HTTP result.

The raw model failed privacy and policy cases. Some strict contract failures were semantically plausible answers, so the [triage review](evidence/llm/triage-review.csv) retains the original verdict and identifies proposed review categories. Human review remains pending. The guard uses trusted app context; it is an isolated mitigation prototype, not proof that the model or an integrated product has been fixed.

## Expanded agentic orchestration matrix

**268 independently executed logical cases** on both Python 3.14.11 and 3.15.3: 268 passed, zero failures/errors. The matrix adds ticket completeness, malformed/ambiguous typed plans, trusted tool authorization, actual local HTTP/SQLite reconciliation, multi-step lifecycle, policy-response safety, mutation detection and an explicit human-review gate.

49 actual orchestrated HTTP steps plus 22 mutation-control/injection HTTP steps; 9/9 intentional regressions detected. Automated gate PASS; **release HUMAN_REVIEW_REQUIRED**. This is deterministic synthetic candidate execution, not 268 live LLM prompts or a model accuracy claim. The archived actual Ollama result and original HTTP baseline remain separate and unchanged.

- [Expanded matrix architecture, scope and run instructions](agentic_matrix/README.md)
- [Actual case-by-case HTML evidence](evidence/agentic-matrix/index.html) · [JSON](evidence/agentic-matrix/report.json) · [JUnit](evidence/agentic-matrix/junit.xml)
- [Python 3.14 rerun](evidence/agentic-matrix/report-python314.json)

Run from repository root:

```bash
python3.15 -m agentic_matrix.run --output reports/agentic-matrix-new
```

## Architecture

```mermaid
flowchart LR
    A[Ticket + criteria] --> B[Constrained planner]
    B --> C[Scenario simulator]
    D[HTTP contract catalogue] --> E[Loopback HTTP service]
    E --> F[In-memory SQLite]
    G[Synthetic labelled LLM cases] --> H[Local Ollama model]
    I[Trusted context + candidate fixtures] --> J[Independent policy guard]
    C --> K[Evidence and gates]
    F --> K
    H --> K
    J --> K
```

The four test tracks are independent demonstrations. The AI planner cannot choose the final verdict. HTTP tests assert response codes, contract, before/after state and audit events. The model evaluation uses fixed expected code/value pairs. The guard fixtures check whether untrusted candidate output is blocked or safely accepted.

## Interactive dashboard

![Local LLM results and release gate in the QA dashboard](docs/images/dashboard.png)

[View the actual HTTP run screen](docs/images/dashboard-http.png).


Launch the local browser-based control center to execute each suite, inspect archived or new reports, filter case verdicts, review structured expected/actual evidence, and see the release gate.

```bash
python3.15 dashboard.py --open
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) if your browser does not open. Stop with Ctrl+C. The dashboard binds only to loopback, accepts only fixed allowlisted runs with a per-session token, and uses the same Python runtime as the dashboard for child processes. Local LLM execution requires the preinstalled model in Ollama. The UI shows historical measured reports until you start a new run. No internet or package installation needed for the dashboard itself.

## Run locally

Python 3.14 or 3.15 recommended; standard library only. CI tests both supported versions. No dependency installs, credentials, paid APIs or real transactions.

```bash
python3.15 -m unittest discover -s tests -v
python3.15 -m qa_lab --ticket fixtures/ticket.json --output reports/scenario-new
python3.15 -m http_lab --output reports/http-new --load-probe
python3.15 -m http_lab --mutation all --output reports/http-mutants-new
python3.15 policy_guard.py --output reports/guard-new
```

The intentional mutation job **must exit 1** when regressions are detected. Use a fresh output folder for each run.

Optional: real local model response evaluation (Ollama service and model installed first).

```bash
ollama list
python3.15 llm_eval.py --model qwen2.5:1.5b --repeats 2 --output reports/llm-new
```

Optional constrained model planner:

```bash
python3.15 -m qa_lab --ticket fixtures/ticket.json --planner ollama --model qwen2.5:1.5b --output reports/planner-new
```

All networking stays on loopback. The AI response evaluation can block, and the planner falls back if the model cannot return a valid complete plan. The GitHub Actions workflow executes deterministic tests, clean runs, expected-failure mutation checks and policy guard validation; the optional Ollama inference is local only.

## Layout

- `dashboard.py`, `web/`: local interactive test controls and evidence dashboard.
- `qa_lab/`: independent ticket-driven scenario runner, planner, oracle, synthetic target.
- `http_lab/`: HTTP contract runner, loopback service and SQLite state.
- `llm_eval.py`: black-box response evaluation; fixed expected code/value rubric.
- `policy_guard.py`: isolated trusted-context guard prototype.
- `fixtures/`, `tests/`: fictional input and regression test suite.
- `evidence/`: sanitized, measured local run records.
- `docs/`: QA strategy, decision report, architecture and constraints.
- `.github/workflows/qa.yml`: CI workflow.

## Limitations

Not a production release, model leaderboard or security certification. Inference is a small fixture, not an independent generalization study. Real system integration, browser/mobile adapters, larger held-out evaluation, production-scale performance and authorized security validation remain future extensions.
