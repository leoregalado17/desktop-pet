"""The behaviour state machine.

Each state has an animation, a frame rate and a random duration range. When the
timer runs out the next state is drawn from a weighted table, so his behaviour
wanders without ever escaping the states we actually have art for.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum


class State(str, Enum):
    IDLE = "idle"
    WALK = "walk"
    TALK = "talk"
    SLEEP = "sleep"


@dataclass(frozen=True)
class StateSpec:
    fps: float
    min_seconds: float
    max_seconds: float


SPECS: dict[State, StateSpec] = {
    State.IDLE: StateSpec(5.0, 2.5, 6.0),
    State.WALK: StateSpec(8.0, 3.0, 9.0),
    # TALK's duration is almost always overridden by the pet, which sizes it to
    # how long the quote actually takes to read. The range here is only the
    # fallback for a quote of unknown length.
    State.TALK: StateSpec(4.0, 5.0, 8.0),
    State.SLEEP: StateSpec(2.0, 10.0, 22.0),
}

# Weights, not probabilities -- they are normalised on use, so tuning one does
# not mean rebalancing all the others.
TRANSITIONS: dict[State, list[tuple[State, int]]] = {
    State.IDLE: [(State.WALK, 40), (State.TALK, 25), (State.IDLE, 15), (State.SLEEP, 20)],
    State.WALK: [(State.IDLE, 35), (State.TALK, 30), (State.WALK, 25), (State.SLEEP, 10)],
    State.TALK: [(State.WALK, 45), (State.IDLE, 40), (State.TALK, 15)],
    State.SLEEP: [(State.IDLE, 70), (State.SLEEP, 30)],
}


class StateMachine:
    def __init__(
        self, frame_counts: dict[str, int], rng: random.Random | None = None
    ) -> None:
        self._frames = frame_counts
        self._rng = rng or random.Random()
        self.state = State.IDLE
        self.frame = 0
        self._held = False
        self._frame_timer = 0.0
        self._state_timer = 0.0
        self._duration = self._pick_duration(State.IDLE)

    # -- queries ---------------------------------------------------------

    @property
    def animation(self) -> str:
        return self.state.value

    def _frame_count(self) -> int:
        return max(1, self._frames.get(self.animation, 1))

    def _pick_duration(self, state: State) -> float:
        spec = SPECS[state]
        return self._rng.uniform(spec.min_seconds, spec.max_seconds)

    # -- driving ---------------------------------------------------------

    def enter(self, state: State, hold: bool = False, seconds: float | None = None) -> None:
        """Switch state now. `hold` freezes the timer until `release`."""
        self.state = state
        self.frame = 0
        self._frame_timer = 0.0
        self._state_timer = 0.0
        self._held = hold
        self._duration = seconds if seconds is not None else self._pick_duration(state)

    def release(self) -> None:
        self._held = False
        self._state_timer = 0.0

    def _next_state(self) -> State:
        options = TRANSITIONS[self.state]
        total = sum(weight for _, weight in options)
        roll = self._rng.uniform(0.0, total)
        upto = 0.0
        for state, weight in options:
            upto += weight
            if roll <= upto:
                return state
        return options[-1][0]

    def tick(self, dt: float) -> bool:
        """Advance time. Returns True if the drawn frame changed."""
        changed = False

        spec = SPECS[self.state]
        self._frame_timer += dt
        step = 1.0 / spec.fps
        while self._frame_timer >= step:
            self._frame_timer -= step
            self.frame = (self.frame + 1) % self._frame_count()
            changed = True

        if not self._held:
            self._state_timer += dt
            if self._state_timer >= self._duration:
                self.enter(self._next_state())
                changed = True

        return changed
