from __future__ import annotations

from pipeline.planfence import (
    InputRecord,
    Plan,
    dependency_frontier,
    validate_frontier,
    validate_with_one_replan,
)


def base_records():
    return {
        "req-1": InputRecord("req-1", "requirement"),
        "plan-1": InputRecord("plan-1", "plan", ("req-1",)),
        "unrelated-2": InputRecord("unrelated-2", "unrelated"),
    }


def test_frontier_reconstructs_only_declared_inputs_reached_from_plan_roots():
    plan = Plan(("plan-1",), frozenset({"requirement"}))
    frontier = dependency_frontier(plan, base_records())
    assert frontier.complete
    assert frontier.versions == {"requirement": "req-1"}


def test_validation_requires_derivation_observation_and_owner_versions_to_match():
    plan = Plan(("plan-1",), frozenset({"requirement"}))
    result = validate_frontier(
        plan,
        base_records(),
        executor_heads={"requirement": "req-1"},
        owner_heads={"requirement": "req-1"},
    )
    assert result.admitted
    assert result.replans == 0


def test_fresh_executor_cannot_authorize_a_stale_derived_plan():
    result = validate_frontier(
        Plan(("plan-1",), frozenset({"requirement"})),
        base_records(),
        executor_heads={"requirement": "req-2"},
        owner_heads={"requirement": "req-2"},
    )
    assert not result.admitted
    assert "derivation is stale" in result.reason


def test_frontier_fails_closed_on_missing_or_ambiguous_declared_evidence():
    missing = dependency_frontier(
        Plan(("plan-1",), frozenset({"requirement", "permission"})), base_records()
    )
    assert not missing.complete
    assert "no recorded input version" in (missing.reason or "")

    records = base_records()
    records["req-2"] = InputRecord("req-2", "requirement")
    records["plan-2"] = InputRecord("plan-2", "plan", ("req-1", "req-2"))
    ambiguous = dependency_frontier(
        Plan(("plan-2",), frozenset({"requirement"})), records
    )
    assert not ambiguous.complete
    assert "conflicting input versions" in (ambiguous.reason or "")


def test_frontier_fails_closed_on_missing_ancestry_and_cycles():
    missing_parent = {"plan": InputRecord("plan", "plan", ("absent",))}
    missing = dependency_frontier(
        Plan(("plan",), frozenset({"requirement"})), missing_parent
    )
    assert not missing.complete
    assert "missing ancestry" in (missing.reason or "")

    cycle = {
        "plan": InputRecord("plan", "plan", ("derived",)),
        "derived": InputRecord("derived", "derived", ("plan",)),
    }
    cyclic = dependency_frontier(Plan(("plan",), frozenset({"requirement"})), cycle)
    assert not cyclic.complete
    assert "cycle" in (cyclic.reason or "")


def test_one_replan_can_revalidate_after_refreshing_the_changed_input():
    refreshed = {
        "req-2": InputRecord("req-2", "requirement"),
        "plan-2": InputRecord("plan-2", "plan", ("req-2",)),
    }
    result = validate_with_one_replan(
        Plan(("plan-1",), frozenset({"requirement"})),
        base_records(),
        executor_heads={"requirement": "req-1"},
        read_owner_heads=lambda _: {"requirement": "req-2"},
        refresh=lambda heads: (refreshed, dict(heads)),
        replan=lambda _: Plan(("plan-2",), frozenset({"requirement"})),
    )
    assert result.admitted
    assert result.replans == 1


def test_second_owner_change_after_replan_blocks_without_a_second_replan():
    owner_reads = iter(("req-2", "req-3"))
    refreshed = {
        "req-2": InputRecord("req-2", "requirement"),
        "plan-2": InputRecord("plan-2", "plan", ("req-2",)),
    }
    result = validate_with_one_replan(
        Plan(("plan-1",), frozenset({"requirement"})),
        base_records(),
        executor_heads={"requirement": "req-1"},
        read_owner_heads=lambda _: {"requirement": next(owner_reads)},
        refresh=lambda heads: (refreshed, dict(heads)),
        replan=lambda _: Plan(("plan-2",), frozenset({"requirement"})),
    )
    assert not result.admitted
    assert result.replans == 1
    assert "executor observation is stale" in result.reason


def test_failed_owner_read_or_replan_blocks():
    owner_failure = validate_with_one_replan(
        Plan(("plan-1",), frozenset({"requirement"})),
        base_records(),
        executor_heads={"requirement": "req-1"},
        read_owner_heads=lambda _: (_ for _ in ()).throw(TimeoutError()),
        refresh=lambda heads: (base_records(), dict(heads)),
        replan=lambda _: Plan(("plan-1",), frozenset({"requirement"})),
    )
    assert not owner_failure.admitted
    assert "owner-head read failed" in owner_failure.reason

    replan_failure = validate_with_one_replan(
        Plan(("plan-1",), frozenset({"requirement"})),
        base_records(),
        executor_heads={"requirement": "req-1"},
        read_owner_heads=lambda _: {"requirement": "req-2"},
        refresh=lambda heads: (base_records(), dict(heads)),
        replan=lambda _: (_ for _ in ()).throw(RuntimeError()),
    )
    assert not replan_failure.admitted
    assert "refresh/replan failed" in replan_failure.reason
