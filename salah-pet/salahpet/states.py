"""Behaviour state machine.

Each state owns an animation, a playback rate and a random duration range.
When a state's timer runs out the next state is drawn from a weighted table,
which gives the pet a wandering, unpredictable feel without ever leaving the
set of states we have art for.

Costume is deliberately *not* a state. He can be the footballer or the pharaoh
in any of them, and the animation to draw is the pair: ``walk`` versus
``pharaoh_walk``. The one state that touches costume is TRANSFORM, whose
animation ends already wearing the other outfit -- so the costume flips as he
leaves it, and the switch is invisible.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum


class State(str, Enum):
    IDLE = "idle"
    WALK = "walk"
    SLEEP = "sleep"
    CELEBRATE = "celebrate"
    TROPHY = "trophy"
    SHOOT = "shoot"
    TRANSFORM = "transform"


class Costume(str, Enum):
    KIT = ""
    PHARAOH = "pharaoh"

    @property
    def other(self) -> "Costume":
        return Costume.PHARAOH if self is Costume.KIT else Costume.KIT


def animation_name(costume: Costume, state: State) -> str:
    """The sprite animation for a (costume, state) pair."""
    return f"{costume.value}_{state.value}" if costume.value else state.value


@dataclass(frozen=True)
class StateSpec:
    fps: float
    min_seconds: float
    max_seconds: float


# SHOOT and TRANSFORM are one-shots: their duration is exactly one pass of
# their frames, so the kick lands once and the magic flash is not repeated.
SPECS: dict[State, StateSpec] = {
    State.IDLE: StateSpec(fps=6.0, min_seconds=2.0, max_seconds=6.0),
    State.WALK: StateSpec(fps=10.0, min_seconds=3.0, max_seconds=9.0),
    State.SLEEP: StateSpec(fps=2.5, min_seconds=8.0, max_seconds=20.0),
    State.CELEBRATE: StateSpec(fps=8.0, min_seconds=1.6, max_seconds=3.0),
    State.TROPHY: StateSpec(fps=3.0, min_seconds=3.0, max_seconds=5.5),
    State.SHOOT: StateSpec(fps=7.0, min_seconds=6 / 7.0, max_seconds=6 / 7.0),
    State.TRANSFORM: StateSpec(fps=12.0, min_seconds=0.5, max_seconds=0.5),
}

# state -> [(next state, relative weight), ...]. Weights, not probabilities:
# they are normalised at draw time, so adding a state here does not mean
# rebalancing every other row.
TRANSITIONS: dict[State, list[tuple[State, int]]] = {
    State.IDLE: [
        (State.WALK, 45),
        (State.IDLE, 15),
        (State.SLEEP, 12),
        (State.SHOOT, 8),
        (State.CELEBRATE, 8),
        (State.TROPHY, 6),
        (State.TRANSFORM, 6),
    ],
    State.WALK: [
        (State.IDLE, 38),
        (State.WALK, 28),
        (State.SHOOT, 12),
        (State.CELEBRATE, 8),
        (State.TROPHY, 6),
        (State.SLEEP, 5),
        (State.TRANSFORM, 3),
    ],
    State.SLEEP: [(State.IDLE, 75), (State.SLEEP, 25)],
    State.CELEBRATE: [(State.IDLE, 45), (State.WALK, 40), (State.TROPHY, 15)],
    State.TROPHY: [(State.IDLE, 55), (State.WALK, 45)],
    # He scores, so he celebrates.
    State.SHOOT: [
        (State.CELEBRATE, 55),
        (State.IDLE, 20),
        (State.TROPHY, 15),
        (State.WALK, 10),
    ],
    State.TRANSFORM: [(State.IDLE, 60), (State.WALK, 25), (State.CELEBRATE, 15)],
}


class StateMachine:
    """Advances the animation frame and picks the next behaviour."""

    def __init__(self, frame_counts: dict[str, int], rng: random.Random | None = None):
        self._counts = frame_counts
        self._rng = rng or random.Random()
        self.costume = Costume.KIT
        self.state = State.IDLE
        self.frame = 0
        self._state_elapsed = 0.0
        self._frame_elapsed = 0.0
        self._duration = self._random_duration(State.IDLE)
        # When set, the machine holds this state until released (dragging, or a
        # user-requested nap) instead of transitioning on its own.
        self._held = False

    # -- queries ----------------------------------------------------------

    @property
    def animation(self) -> str:
        """The sprite animation to draw right now."""
        return animation_name(self.costume, self.state)

    @property
    def held(self) -> bool:
        return self._held

    def _frame_count(self) -> int:
        return max(1, self._counts.get(self.animation, 1))

    # -- control ---------------------------------------------------------

    def _random_duration(self, state: State) -> float:
        spec = SPECS[state]
        return self._rng.uniform(spec.min_seconds, spec.max_seconds)

    def enter(self, state: State, hold: bool = False) -> None:
        """Switch immediately, restarting the animation and the timer."""
        self.state = state
        self.frame = 0
        self._state_elapsed = 0.0
        self._frame_elapsed = 0.0
        self._duration = self._random_duration(state)
        self._held = hold

    def release(self) -> None:
        """Stop holding, and let the current state run out normally."""
        self._held = False

    def set_costume(self, costume: Costume) -> None:
        """Change outfit with no transformation animation."""
        self.costume = costume
        self.frame = 0

    def _next_state(self) -> State:
        choices = TRANSITIONS[self.state]
        states = [s for s, _ in choices]
        weights = [w for _, w in choices]
        return self._rng.choices(states, weights=weights, k=1)[0]

    # -- per-tick --------------------------------------------------------

    def tick(self, dt: float) -> bool:
        """Advance by `dt` seconds. Returns True if the visible frame changed."""
        spec = SPECS[self.state]
        changed = False

        self._frame_elapsed += dt
        frame_time = 1.0 / spec.fps
        while self._frame_elapsed >= frame_time:
            self._frame_elapsed -= frame_time
            self.frame = (self.frame + 1) % self._frame_count()
            changed = True

        if self._held:
            return changed

        self._state_elapsed += dt
        if self._state_elapsed >= self._duration:
            # Leaving TRANSFORM is what actually changes him: its last frames
            # already show the other outfit, so the swap is seamless.
            if self.state is State.TRANSFORM:
                self.costume = self.costume.other

            nxt = self._next_state()
            if nxt is self.state:
                # Same state again: keep the animation running, just re-roll
                # the timer so it does not restart mid-stride.
                self._state_elapsed = 0.0
                self._duration = self._random_duration(nxt)
            else:
                self.enter(nxt)
            changed = True

        return changed
