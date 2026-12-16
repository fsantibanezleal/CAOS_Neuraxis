"""Local reference implementation of PlanFence's published action gate.

This implements the paper's declared-input frontier and one-replan protocol for
controlled evaluation. It is not the authors' upstream implementation and does
not make owner reads atomic with a later external effect. The execution broker
must still enforce current permissions and resource revisions at admission.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TypeAlias

RecordId: TypeAlias = str


@dataclass(frozen=True)
class InputRecord:
    """Immutable public record with parent IDs retained by a derived plan."""

    record_id: RecordId
    key: str
    parents: tuple[RecordId, ...] = ()


@dataclass(frozen=True)
class Plan:
    """A protected action's roots and application-declared dependency keys."""

    root_ids: tuple[RecordId, ...]
    dependency_keys: frozenset[str]


@dataclass(frozen=True)
class Frontier:
    """The exact recorded input version reached for each declared key."""

    versions: Mapping[str, RecordId]
    complete: bool
    reason: str | None = None


@dataclass(frozen=True)
class GateResult:
    """Outcome of the reference validator before the external effect."""

    admitted: bool
    replans: int
    reason: str
    frontier: Frontier


def dependency_frontier(plan: Plan, records: Mapping[RecordId, InputRecord]) -> Frontier:
    """Reconstruct each dependency's first declared-key ancestor.

    Traversal stops at a declared key on each path, but continues through other
    parents. A missing root/parent, empty scope, ambiguous version, or cycle is
    incomplete evidence. Incomplete evidence can never admit an action.
    """
    if not plan.root_ids or not plan.dependency_keys:
        return Frontier({}, False, "empty action roots or dependency scope")

    found: dict[str, set[str]] = {key: set() for key in plan.dependency_keys}
    colors: dict[str, int] = {}
    stack: list[tuple[str, bool]] = [(root, False) for root in reversed(plan.root_ids)]

    while stack:
        record_id, exiting = stack.pop()
        if exiting:
            colors[record_id] = 2
            continue
        color = colors.get(record_id, 0)
        if color == 1:
            return Frontier({}, False, "cycle in retained input ancestry")
        if color == 2:
            continue
        record = records.get(record_id)
        if record is None:
            return Frontier({}, False, f"missing ancestry record: {record_id}")
        if record.record_id != record_id or not record.key:
            return Frontier({}, False, f"record identity/key mismatch: {record_id}")
        if record.key in plan.dependency_keys:
            found[record.key].add(record_id)
            colors[record_id] = 2
            continue
        colors[record_id] = 1
        stack.append((record_id, True))
        for parent_id in reversed(record.parents):
            if colors.get(parent_id) == 1:
                return Frontier({}, False, "cycle in retained input ancestry")
            if colors.get(parent_id) != 2:
                stack.append((parent_id, False))

    ambiguous = [key for key, ids in found.items() if len(ids) > 1]
    missing = [key for key, ids in found.items() if not ids]
    if ambiguous:
        return Frontier({}, False, f"conflicting input versions for keys: {', '.join(sorted(ambiguous))}")
    if missing:
        return Frontier({}, False, f"no recorded input version for keys: {', '.join(sorted(missing))}")
    return Frontier({key: next(iter(ids)) for key, ids in sorted(found.items())}, True)


def validate_frontier(
    plan: Plan,
    records: Mapping[RecordId, InputRecord],
    *,
    executor_heads: Mapping[str, RecordId],
    owner_heads: Mapping[str, RecordId],
) -> GateResult:
    """Check derivation and observation currency against separately read heads."""
    frontier = dependency_frontier(plan, records)
    if not frontier.complete:
        return GateResult(False, 0, frontier.reason or "incomplete dependency frontier", frontier)
    for key, used_id in frontier.versions.items():
        executor_id = executor_heads.get(key)
        owner_id = owner_heads.get(key)
        if executor_id is None or owner_id is None:
            return GateResult(False, 0, f"missing executor/owner head for key: {key}", frontier)
        if executor_id != owner_id:
            return GateResult(False, 0, f"executor observation is stale for key: {key}", frontier)
        if used_id != owner_id:
            return GateResult(False, 0, f"plan derivation is stale for key: {key}", frontier)
    return GateResult(True, 0, "all declared inputs match the executor and owner heads", frontier)


def validate_with_one_replan(
    plan: Plan,
    records: Mapping[RecordId, InputRecord],
    *,
    executor_heads: Mapping[str, RecordId],
    read_owner_heads: Callable[[frozenset[str]], Mapping[str, RecordId]],
    refresh: Callable[[Mapping[str, RecordId]], tuple[Mapping[RecordId, InputRecord], Mapping[str, RecordId]]],
    replan: Callable[[Mapping[str, RecordId]], Plan],
) -> GateResult:
    """Refresh mismatches, permit one replacement plan, and then fail closed."""
    try:
        owner_heads = read_owner_heads(plan.dependency_keys)
    except Exception as error:  # unavailable authority is inconclusive, not permission
        incomplete = Frontier({}, False, f"owner-head read failed: {type(error).__name__}")
        return GateResult(False, 0, incomplete.reason or "owner-head read failed", incomplete)
    first = validate_frontier(plan, records, executor_heads=executor_heads, owner_heads=owner_heads)
    if first.admitted or not first.frontier.complete:
        return first

    try:
        refreshed_records, refreshed_heads = refresh(owner_heads)
        replacement = replan(refreshed_heads)
        owner_heads_after = read_owner_heads(replacement.dependency_keys)
    except Exception as error:  # callback errors are a blocked action, never a fallback
        return GateResult(False, 0, f"refresh/replan failed: {type(error).__name__}", first.frontier)

    second = validate_frontier(
        replacement,
        refreshed_records,
        executor_heads=refreshed_heads,
        owner_heads=owner_heads_after,
    )
    return GateResult(second.admitted, 1, second.reason, second.frontier)
