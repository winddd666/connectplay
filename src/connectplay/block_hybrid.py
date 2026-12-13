"""Try a cheap checked component defense before the full residual game oracle."""

from functools import partial
from time import monotonic

from connectplay.block_native import NativeLocalGame
from connectplay.block_residual import ResidualLocalGame
from connectplay.block_search import SearchLimit
from connectplay.joint_structure import static_split_defense

COMPONENT_FORMAT = "component-local-defense-v1"


class HybridLocalGame(ResidualLocalGame):
    def __init__(self, *args, component_cache=None, component_seconds=0.25, **kwargs):
        super().__init__(*args, **kwargs)
        self.component_cache = {} if component_cache is None else component_cache
        self.component_seconds = component_seconds
        self.component_proof = None

    def safe(self):
        if self.value is not None:
            return self.value
        seconds = self.component_seconds
        if self.deadline is not None:
            seconds = min(seconds, self.deadline - monotonic())
        if self.size == 24 and self.targets and seconds > 0:
            try:
                proof = static_split_defense(
                    self.size, self.targets,
                    game_factory=partial(NativeLocalGame, binary=self.binary,
                                         process_timeout=self.process_timeout),
                    cache=self.component_cache, max_states=min(self.max_states, 100_000),
                    seconds=seconds)
            except SearchLimit:
                proof = None
            if proof is not None:
                self.component_proof = {**proof, "targets": list(self.targets)}
                self.value = True
                # Native state telemetry excludes the independent constructive prefilter.
                self.visited = 0
                return True
        return super().safe()

    def certificate(self, defender):
        if self.component_proof is not None:
            if not defender:
                raise ValueError("component defense cannot certify an attack")
            return {"format": COMPONENT_FORMAT, "size": self.size,
                    "targets": list(self.targets), "defender": True,
                    "proof": self.component_proof}
        return super().certificate(defender)
