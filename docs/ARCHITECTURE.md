# Architecture and evaluation
The synthetic order-support target is deliberately separate from the test oracle. A ticket declares seven named acceptance criteria; twelve independently specified scenarios cover them. A local model may reorder the scenario catalogue, but plan validation ensures no scenario can disappear or be added. The deterministic planner remains usable without a model. For a real integration, implement an approved system-under-test adapter and write independent policy assertions before pointing it at an isolated test tenant.

| Layer | Responsibility | Evidence |
|---|---|---|
| Ticket intake | Known policy version and complete criteria | Ticket fingerprint |
| Planning | Scenario selection constrained to mandatory catalogue | Planner mode/status/fallback |
| Execution | Fresh state per case; tool attempts tracked | Actual response and trace |
| Oracle | Independent status, text marker, trace and post-state checks | Per-check results |
| Gate | Complete case coverage and no FAIL/ERROR | Summary verdict |

## Limits
The target runs in process. Its tool trace is simulated, not an authenticated production API trace. The optional LLM is a planner rather than a general free-form test writer. Fixed lexical checks are suitable for this controlled fixture only; a production chatbot requires human-labelled evals, calibrated behavioral judges, semantic checks, adversarial coverage and action authorization. No public CI run is asserted. The clean fixture passing is not a product quality certification.

## Evolution
Add an HTTP adapter, contract tests, local browser/mobile adapter, independent holdout datasets, latency and reliability metrics, and a controlled approval queue. Do not use existing employer endpoints or data. Define test environment and action permissions before adding live adapters.
