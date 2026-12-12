"""Importable deterministic policy factory for the runner capacity measurement."""

from reflexmesh.contracts import Decision


class BenchmarkPolicy:
    def __init__(self, condition_id: str):
        self.condition_id = condition_id

    def reset(self, _episode_id: str) -> None:
        return None

    def decide(self, observation):
        return Decision(self.condition_id, observation.candidates[0].action_id)


def make_policy(condition_id: str = "M01") -> BenchmarkPolicy:
    return BenchmarkPolicy(condition_id)
