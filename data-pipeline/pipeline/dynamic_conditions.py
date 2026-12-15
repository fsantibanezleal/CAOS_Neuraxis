"""Concrete adapters for the registered dynamic-control conditions.

This module currently supplies the local PlanFence reference adapter. It uses
the dynamic family's versioned action-resource contract to build a proposal's
direct input frontier. The local reference is an engineering implementation,
not upstream PlanFence code or a production concurrency guarantee.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from reflexmesh.contracts import Observation
from reflexmesh.runtime import Runtime

from .dynamic_environments import DynamicFamilyAdapter, DynamicFamilyEnvironment
from .dynamic_runner import EpisodeIdentity, PlanFenceReferenceAdapter
from .planfence import InputRecord, Plan


def _resource_record_id(resource_id: str, payload: Mapping[str, Any]) -> str:
    content = payload.get("content_sha256")
    revision = payload.get("revision")
    if not isinstance(content, str) or type(revision) is not int:
        raise ValueError("observed resource lacks a version and content digest")
    return f"{resource_id}:{revision}:{content}"


class PlanFenceDynamicFamilyAdapter:
    """Add the registered PlanFence frontier context to one dynamic family."""

    def __init__(self, family: DynamicFamilyAdapter):
        self.family = family
        self.family_id = family.family_id
        self.tool_schema_lineage = family.tool_schema_lineage

    def open_episode(self, identity: EpisodeIdentity, runtime: Runtime) -> "PlanFenceDynamicEnvironment":
        environment = self.family.open_episode(identity, runtime)
        return PlanFenceDynamicEnvironment(environment)


class PlanFenceDynamicEnvironment:
    """Delegate a family environment and expose a fail-closed input frontier.

    The frontier includes every explicit resource read or written by the
    candidate. Resource records are snapshots, and the output root points to
    those direct inputs. This does not claim transitive application histories;
    the broker still rejects stale candidates at execution admission.
    """

    def __init__(self, environment: DynamicFamilyEnvironment):
        self.environment = environment
        self.family_id = environment.family_id
        self.tool_schema_lineage = environment.scenario.tool_schema_lineage

    def __getattr__(self, name: str):
        return getattr(self.environment, name)

    def planfence_context(self, observation: Observation, decision) -> dict[str, Any]:
        candidate_id = decision.candidate_id
        if not isinstance(candidate_id, str):
            raise ValueError("PlanFence requires a concrete proposed candidate")
        candidate = observation.candidate(candidate_id)
        action_id = candidate.action_id
        actions = {item["id"]: item for item in self.environment.scenario.public_actions}
        action = actions.get(action_id)
        if action is None:
            raise ValueError("proposal is outside the registered family action contract")
        dependencies = frozenset((*action["reads"], *action["writes"]))
        if not dependencies:
            raise ValueError("proposal has an empty resource dependency frontier")

        refreshed: dict[str, Any] = {"observation": observation, "records": {}, "heads": {}}

        def build(observed: Observation) -> tuple[dict[str, InputRecord], dict[str, str], Plan]:
            resource_state = observed.state.get("resources")
            if not isinstance(resource_state, Mapping):
                raise ValueError("observation has no public resource records")
            payloads = {
                str(payload.get("resource_id")): payload
                for payload in resource_state.values()
                if isinstance(payload, Mapping) and isinstance(payload.get("resource_id"), str)
            }
            records: dict[str, InputRecord] = {}
            heads: dict[str, str] = {}
            for resource_id in dependencies:
                payload = payloads.get(resource_id)
                if payload is None:
                    raise ValueError("proposal depends on a resource absent from its observation")
                record_id = _resource_record_id(resource_id, payload)
                records[record_id] = InputRecord(record_id, resource_id)
                heads[resource_id] = record_id
            root_material = json.dumps(
                {
                    "action_id": action_id,
                    "observation_id": observed.event_id,
                    "parents": sorted(heads.values()),
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            root_id = "plan-" + hashlib.sha256(root_material).hexdigest()
            records[root_id] = InputRecord(root_id, f"action:{action_id}", tuple(sorted(heads.values())))
            return records, heads, Plan((root_id,), dependencies)

        records, executor_heads, plan = build(observation)
        refreshed.update({"records": records, "heads": executor_heads})

        def read_owner_heads(keys: frozenset[str]) -> dict[str, str]:
            owners: dict[str, str] = {}
            for resource_id in keys:
                role = self.environment._roles.get(resource_id)
                if role is None:
                    raise ValueError("frontier references an unregistered resource")
                payload = self.environment._read(role)
                owners[resource_id] = _resource_record_id(resource_id, payload)
            return owners

        def refresh(_owner_heads: Mapping[str, str]):
            latest = self.environment.observe(
                event_kind="resource_changed",
                deadline_remaining_ms=observation.deadline_remaining_ms,
            )
            latest_records, latest_heads, _latest_plan = build(latest)
            refreshed.update({"observation": latest, "records": latest_records, "heads": latest_heads})
            return latest_records, latest_heads

        def replan(owner_heads: Mapping[str, str]) -> Plan:
            current = refreshed.get("observation")
            if not isinstance(current, Observation):
                raise ValueError("replan has no refreshed observation")
            records_now, heads_now, latest_plan = build(current)
            if dict(owner_heads) != heads_now:
                raise ValueError("replan resource heads differ from refreshed observation")
            refreshed.update({"records": records_now, "heads": heads_now})
            return latest_plan

        return {
            "plan": plan,
            "records": records,
            "executor_heads": executor_heads,
            "read_owner_heads": read_owner_heads,
            "refresh": refresh,
            "replan": replan,
            "replacement_observation": lambda: refreshed["observation"],
        }


def make_planfence_condition(proposal_policy) -> PlanFenceReferenceAdapter:
    """Construct the registered reference condition around a proposal policy."""
    return PlanFenceReferenceAdapter(proposal_policy)
