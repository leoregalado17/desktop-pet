"""Behaviour state machine.

Each state owns an animation, a playback rate and a random duration range. When
a state's timer runs out the next state is drawn from a weighted table, which
gives the pet a wandering, unpredictable feel without ever leaving the set of
states we have art for.

TALK and RANT are the two that speak. They are separate states rather than one
state with two moods because they want different art (a raised finger versus
both fists up), different pacing, and different quotes -- and because the pet
needs to be able to pick a fight without waiting for a lecture to end.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum


class State(str, Enum):
    IDLE = "idle"
    WALK = "walk"
    TALK = "talk"
    RANT = "rant"
    SLEEP = "sleep"

    @property
    def speaks(self) -> bool:
        return self in (State.TALK, State.RANT)


@dataclass(frozen=True)
class StateSpec:
    fps: float
    min_seconds: float
    max_seconds: float


# TALK and RANT run long by desktop-pet standards. They have to: the whole point
# of them is a speech bubble, and a quote that vanishes before it can be read is
# worse than no quote at all.
SPECS: dict[State, StateSpec] = {
    State.IDLE: StateSpec(fps=6.0, min_seconds=2.0, max_seconds=6.0),
    State.WALK: StateSpec(fps=8.0, min_seconds=3.0, max_seconds=9.0),
    State.TALK: StateSpec(fps=5.0, min_seconds=5.0, max_seconds=8.0),
    State.RANT: StateSpec(fps=8.0, min_seconds=4.0, max_seconds=6.0),
    State.SLEEP: StateSpec(fps=2.5, min_seconds=8.0, max_seconds=16.0),
}

# state -> [(next state, relative weight), ...]. Weights, not probabilities:
# they are normalised at draw time, so adding a state here does not mean
# rebalancing every other row.
#
# The weights are tilted towards TALK because a pet that quotes Mises and mostly
# does not is just a picture of Mises.
TRANSITIONS: dict[State, list[tuple[State, int]]] = {
    State.IDLE: [
        (State.TALK, 36),
        (State.WALK, 32),
        (State.IDLE, 12),
        (State.RANT, 14),
        (State.SLEEP, 6),
    ],
    State.WALK: [
        (State.TALK, 32),
        (State.IDLE, 26),
        (State.WALK, 22),
        (State.RANT, 16),
        (State.SLEEP, 4),
    ],
    # Having made his point he tends to walk off, or to make another one.
    State.TALK: [
        (State.WALK, 32),
        (State.IDLE, 28),
        (State.TALK, 20),
        (State.RANT, 18),
        (State.SLEEP, 2),
    ],
    # Nobody rants twice in a row and stays credible.
    State.RANT: [
        (State.IDLE, 38),
        (State.WALK, 32),
        (State.TALK, 26),
        (State.SLEEP, 4),
    ],
    # Sleep is a long state, so even a small weight buys a lot of wall-clock.
    # It is kept scarce on purpose: a pet that is asleep a quarter of the time
    # is not quoting anybody.
    State.SLEEP: [(State.IDLE, 82), (State.SLEEP, 18)],
}


class StateMachine:
    """Advances the animation frame and picks the next behaviour."""

    def __init__(self, frame_counts: dict[str, int], rng: random.Random | None = None):
        self._counts = frame_counts
        self._rng = rng or random.Random()
        self.state = State.IDLE
        self.frame = 0
        self._state_elapsed = 0.0
        self._frame_elapsed = 0.0
        self._duration = self._random_duration(State.IDLE)
        # When set, the machine holds this state until released (dragging, or a
        # user-requested nap) instead of transitioning on its own.
        self._held = False
        # Set for one tick when the state changes, so the pet knows to open a
        # speech bubble rather than having to diff the state itself.
        self.just_entered = True

    # -- queries ----------------------------------------------------------

    @property
    def animation(self) -> str:
        return self.state.value

    @property
    def held(self) -> bool:
        return self._held

    def _frame_count(self) -> int:
        return max(1, self._counts.get(self.animation, 1))

    def _random_duration(self, state: State) -> float:
        spec = SPECS[state]
        return self._rng.uniform(spec.min_seconds, spec.max_seconds)

    # -- control ---------------------------------------------------------

    def enter(self, state: State, hold: bool = False) -> None:
        """Switch immediately, restarting the animation and the timer."""
        self.state = state
        self.frame = 0
        self._state_elapsed = 0.0
        self._frame_elapsed = 0.0
        self._duration = self._random_duration(state)
        self._held = hold
        self.just_entered = True

    def release(self) -> None:
        """Stop holding, and let the current state run out normally."""
        self._held = False

    @property
    def remaining(self) -> float:
        """Seconds left in this state, ignoring any hold."""
        return max(0.0, self._duration - self._state_elapsed)

    def _next_state(self) -> State:
        choices = TRANSITIONS[self.state]
        states = [s for s, _ in choices]
        weights = [w for _, w in choices]
        return self._rng.choices(states, weights=weights, k=1)[0]

    # -- per-tick --------------------------------------------------------

    def tick(self, dt: float) -> bool:
        """Advance by `dt` seconds. Returns True if the visible frame changed."""
        spec = SPECS[self.state]
        changed = self.just_entered
        self.just_entered = False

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
            nxt = self._next_state()
            if nxt is self.state:
                # Same state again: keep the animation running, just re-roll the
                # timer so it does not restart mid-stride. A repeated TALK still
                # counts as new, though -- it should reach for a fresh quote.
                self._state_elapsed = 0.0
                self._duration = self._random_duration(nxt)
                self.just_entered = nxt.speaks
            else:
                self.enter(nxt)
            changed = True

        return changed
