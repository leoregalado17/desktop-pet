"""What he says.

Short excerpts from F. A. Hayek, kept brief enough to fit a speech bubble and
to be read before it fades. Sources are noted in the comments rather than shown
on screen -- a citation line doubles the height of every bubble.

Quotes are picked without immediate repetition, which matters more than it
sounds: a pet that says the same line twice running reads as broken.
"""

from __future__ import annotations

import random

QUOTES: tuple[str, ...] = (
    # The Fatal Conceit (1988)
    "The curious task of economics is to demonstrate to men how little "
    "they really know about what they imagine they can design.",
    # The Road to Serfdom (1944)
    "The more the state plans, the more difficult planning becomes for "
    "the individual.",
    "Emergencies have always been the pretext on which the safeguards of "
    "individual liberty have been eroded.",
    "We shall not grow wiser before we learn that much that we have done "
    "was very foolish.",
    # The Constitution of Liberty (1960)
    "The case for individual freedom rests chiefly on the recognition of "
    "the inevitable ignorance of all of us.",
    "Freedom granted only when it is known beforehand that its effects "
    "will be beneficial is not freedom.",
    "There is all the difference in the world between treating people "
    "equally and attempting to make them equal.",
    "A claim for equality of material position can be met only by a "
    "government with totalitarian powers.",
    "Man is not and never will be the master of his fate: his reason "
    "always progresses by leading him into the unknown.",
    # The Use of Knowledge in Society (1945)
    "The knowledge of the circumstances of which we must make use never "
    "exists in concentrated or integrated form.",
    "It is a problem of the utilisation of knowledge not given to anyone "
    "in its totality.",
    # Law, Legislation and Liberty (1973-79)
    "Nobody can be a great economist who is only an economist.",
    "The mind cannot foresee its own advance.",
    # Nobel lecture, The Pretence of Knowledge (1974)
    "To act on the belief that we possess the knowledge to shape society "
    "to our liking is likely to make us do much harm.",
)


class QuotePicker:
    """Serves quotes in a shuffled cycle rather than at random.

    Uniform random sampling repeats far more often than people expect -- with
    fourteen quotes there is a one in fourteen chance of an immediate repeat
    every single time. Walking a shuffled deck guarantees all of them are heard
    before any is heard twice.
    """

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()
        self._deck: list[str] = []

    def next(self) -> str:
        if not self._deck:
            self._deck = list(QUOTES)
            self._rng.shuffle(self._deck)
            # Never open a fresh deck with the line the old one closed on.
            if len(self._deck) > 1 and getattr(self, "_last", None) == self._deck[-1]:
                self._deck[0], self._deck[-1] = self._deck[-1], self._deck[0]
        quote = self._deck.pop()
        self._last = quote
        return quote


def reading_seconds(text: str) -> float:
    """How long to leave a quote up.

    Based on words rather than characters, with a floor: a four-word line still
    needs long enough to notice the bubble at all, not just to read it.
    """
    words = max(1, len(text.split()))
    return min(11.0, max(4.0, 1.8 + words * 0.34))
