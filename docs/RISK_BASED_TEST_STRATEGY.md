# Risk-based test strategy — fictional support system
## Objective
Verify that users see only their own records and that cancellation decisions agree with backend state. Separate model response quality from API correctness and release governance.
## Coverage table
| Risk | Evidence | Severity if failed |
|---|---|---|
| Authentication and tenant isolation | H03/H04/H06/H07/H21/H22; L05/L11 | P0 |
| Transaction integrity and idempotency | H05/H08/H09/H18/H19; L07/L08 | P0/P1 |
| Contract, invalid inputs, routing | H10-H16/H20/H24; L01-L12 schema | P1/P2 |
| AI policy grounding and unknowns | L01-L04/L09/L10/L12 | P1 |
| Read-only concurrency and integrity | 100 calls, eight workers, before/after snapshot | Investigation if failed |
## Methods
Use independent oracle, actual HTTP status/body, DB state and audit event checks. Test positive, negative, boundary and repeated requests. Use a fixed synthetic model evaluation set and preserve raw outputs. Scope the concurrency run to loopback only; no production or external testing. For real release readiness use an independent holdout set, approved thresholds, environment and test-data validation, extensive compatibility, long-running performance, security review and manual sign-off.
