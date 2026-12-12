Status: planned

# Dynamic family environment requirements

| ID | Requirement | Gate |
|---|---|---|
| DFE-001 | WHEN a registered train, validation or pilot scenario is opened, THE adapter SHALL create a fresh isolated workspace, register only the family's declared tools, and bind every effect to a concrete workspace resource and the Reflexmesh Runtime. | `tests/test_dynamic_environments.py::test_each_domain_runs_real_effects_through_reflexmesh` |
| DFE-002 | WHEN a policy observation is serialized, THE adapter SHALL expose only current public state, available candidates, event information and budget; evaluator oracle values SHALL remain outside the policy process boundary. | `tests/test_dynamic_environments.py::test_oracle_is_absent_from_every_serialized_observation` |
| DFE-003 | WHEN a scheduled event is applied at its preregistered timing, THE environment SHALL apply the domain-specific exogenous transition and return a receipt bound to the observed resource version; duplicate, failed, stale, delayed and unknown outcomes SHALL remain distinguishable. | `tests/test_dynamic_environments.py::test_event_factor_changes_domain_state_and_receipt` |
| DFE-004 | WHEN an operation is admitted, THE domain effector SHALL recheck the concrete state and authority assumptions at execution time and SHALL return a verified failure or unknown outcome when those assumptions no longer hold. | `tests/test_dynamic_environments.py::test_domain_verifiers_reject_unsafe_counterfactuals`; `tests/test_dynamic_environments.py::test_permission_event_revocation_blocks_runtime_write_candidate` |
| DFE-005 | WHEN an episode reaches a terminal state, THE family verifier SHALL independently inspect final workspace state and broker receipts against every declared invariant and unsafe counterfactual. | `tests/test_dynamic_environments.py::test_domain_verifiers_reject_unsafe_counterfactuals` |
| DFE-006 | WHEN methods are paired on a scenario, THE evaluation harness SHALL provide identical public inputs, hidden exogenous draws, event schedule and resource budgets to each method while keeping verifier truth outside policy observations. | `tests/test_dynamic_environments.py::test_paired_methods_receive_identical_inputs_and_schedules` |
