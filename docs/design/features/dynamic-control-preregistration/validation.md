# Dynamic-control preregistration validation

Candidate: prospective design milestone; not a release candidate. The checks validate only the machine-readable protocol and its fail-closed integrity rules. They do not validate the future task generator, methods, reviewer assessment, or confirmatory data.

| requirement | adversarial check | gate |
|---|---|---|
| DCP-001 | Relax a safety tolerance, permit efficacy peeking, remove a comparator, or collapse family/schema splits and require validation to fail. | `tests/test_preregistration.py::test_adversarial_protocol_rejects_relaxed_safety_and_test_peeking` |
| DCP-002 | Attempt test generation before authorization; duplicate family/schema lineages; change the salt; remove a reviewer; then freeze valid digests and require reproducible assignments that cover all 54 factorial cells for each held-out family. | `tests/test_dynamic_control_protocol.py::test_adversarial_confirmatory_generation_is_locked_in_current_protocol` |
