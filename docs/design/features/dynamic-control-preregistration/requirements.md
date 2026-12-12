# Prospective dynamic-control study requirements

The confirmatory research study remains blocked pending authored workflows, the candidate implementation, independent review, power calculation, and a complete validated matrix. This feature implements only its prospective protocol and fail-closed test-spec generator.

| ID | Requirement | Gate |
|---|---|---|
| DCP-001 | WHEN the prospective study protocol is checked, THE repository SHALL reject changes that relax its split, comparator, outcome, safety, uncertainty, or stopping rules. | `scripts/check_preregistration.py` |
| DCP-002 | WHEN a confirmatory test-spec matrix is generated, THE generator SHALL require disjoint family/schema lineages, exact protocol/source/method digests, dual independent review records, a frozen power calculation, and a committed held-out salt before it emits any test assignment. | `tests/test_dynamic_control_protocol.py::test_adversarial_confirmatory_generation_is_locked_in_current_protocol` |
