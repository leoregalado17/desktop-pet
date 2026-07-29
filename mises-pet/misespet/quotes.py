"""What he says.

Two books, because he has two registers. LECTURE is the economist explaining
something; RANT is the man who reportedly walked out of a room full of the best
free-market economists alive calling them socialists. The pet draws from LECTURE
when it wanders into a talk, and from RANT when it has been provoked -- dropped,
or cornered by the pointer.

Every quote here was checked against a primary text, and each carries the work it
came from, which the bubble prints underneath. Three rules were applied while
building it, because Mises is unusually badly served by quote aggregators:

* Nothing goes in that could not be found in a real edition. A number of lines
  widely credited to him are Bastiat's, Hayek's, Friedman's or nobody's -- see
  MISATTRIBUTED below, which is kept as a comment so they do not creep back in.
* Nothing is silently truncated. "In fact Socialism is not in the least what it
  pretends to be" keeps its "In fact"; "Liberalism, however, must be intolerant"
  keeps its "however".
* Where a line is a *reported remark* rather than something he wrote, the
  attribution says so instead of dressing it up with a page number.
"""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Quote:
    text: str
    source: str


# Quotes are kept short deliberately. The bubble wraps, but a paragraph floating
# over the Dock is a wall of text, not a desktop pet.
MAX_SENSIBLE = 200


LECTURE: tuple[Quote, ...] = (
    Quote("Human action is purposeful behavior.", "Human Action, 1949"),
    Quote(
        "Economics is not about things and tangible material objects; "
        "it is about men, their meanings and actions.",
        "Human Action, 1949",
    ),
    Quote(
        "The market is not a place, a thing, or a collective entity.",
        "Human Action, 1949",
    ),
    Quote("The market is a consumers' democracy.", "Human Action, 1949"),
    Quote("The captain is the consumer.", "Human Action, 1949"),
    Quote(
        "There is no means of avoiding the final collapse of a boom "
        "brought about by credit expansion.",
        "Human Action, 1949",
    ),
    Quote("Inflation is a policy that cannot last forever.", "Human Action, 1949"),
    Quote(
        "History is a long record of price ceilings and anti-usury laws.",
        "Human Action, 1949",
    ),
    Quote(
        "Where economic calculation is unfeasible, "
        "bureaucratic methods are indispensable.",
        "Human Action, 1949",
    ),
    Quote(
        "Men must choose between the market economy and socialism.",
        "Human Action, 1949",
    ),
    Quote("Inflation is a policy. And a policy can be changed.", "Economic Policy, 1958"),
    Quote(
        "The real bosses in the economic system are the consumers.",
        "Economic Policy, 1958",
    ),
    Quote(
        "It was mass production to satisfy the needs of the masses.",
        "Economic Policy, 1958",
    ),
    Quote("Ideas and only ideas can light the darkness.", "Economic Policy, 1958"),
    Quote(
        "Only the individual thinks. Only the individual reasons. "
        "Only the individual acts.",
        "Socialism, 1922",
    ),
    Quote("Without calculation, economic activity is impossible.", "Socialism, 1922"),
    Quote("All violence is aimed at the property of others.", "Socialism, 1922"),
    Quote(
        "Everyone carries a part of society on his shoulders; "
        "no one is relieved of his share of responsibility by others.",
        "Socialism, 1922",
    ),
    Quote(
        "Liberalism, however, must be intolerant of every kind of intolerance.",
        "Liberalism, 1927",
    ),
    Quote(
        "Whoever wants to see the world governed according to his own ideas "
        "must strive for dominion over men's minds.",
        "Liberalism, 1927",
    ),
    Quote(
        "In economics there are no constant relations between various magnitudes.",
        "Theory and History, 1957",
    ),
    Quote(
        "War prosperity is like the prosperity that an earthquake "
        "or a plague brings.",
        "Nation, State, and Economy, 1919",
    ),
    Quote(
        "If one rejects laissez faire on account of man's fallibility and moral "
        "weakness, one must for the same reasons also reject every kind of "
        "government action.",
        "Planning for Freedom, 1949",
    ),
    Quote(
        "Laissez faire does not mean: let the evils last.",
        "letter to Hayek, 1946",
    ),
    Quote(
        "Thanks to these loopholes this country is still a free country.",
        "Defense, Controls, and Inflation, 1952",
    ),
    Quote(
        "I set out to be a reformer, but only became the historian of decline.",
        "Notes and Recollections, 1940",
    ),
    Quote(
        "I would not tire in professing what I knew to be right.",
        "Notes and Recollections, 1940",
    ),
    # Combative, but aimed at government and bureaucracy rather than at
    # socialists, so they lecture rather than denounce.
    Quote(
        "Government is an apparatus of compulsion and coercion.",
        "Human Action, 1949",
    ),
    Quote(
        "Governments are monopoly-governments.",
        "Mont Pelerin Society transcripts, 1947",
    ),
    Quote("The worship of the state is the worship of force.", "Omnipotent Government, 1944"),
    Quote(
        "The worst evils which mankind ever had to endure were inflicted "
        "by bad governments.",
        "Omnipotent Government, 1944",
    ),
    Quote(
        "The culprit is not the bureaucrat but the political system.",
        "Bureaucracy, 1944",
    ),
    Quote("The consumers are merciless.", "Bureaucracy, 1944"),
    Quote(
        "Socialism is the watchword and the catchword of our day.",
        "Socialism, 1922",
    ),
)


RANT: tuple[Quote, ...] = (
    # The line the whole pet exists for, and the one thing in this file that is
    # not from a text. Milton Friedman told it at least four times over fifty
    # years -- the wording never varies -- and the fullest telling is Two Lucky
    # People (1998), p. 161: Mises "stood up, announced to the assembly 'You're
    # all a bunch of socialists,' and stomped out of the room." The room, at the
    # 1947 founding meeting of the Mont Pelerin Society, included Hayek, Knight,
    # Robbins and Machlup, and the argument was about income distribution.
    #
    # Friedman is the only witness who ever reported it, writing four decades
    # later, and Bruce Caldwell notes there is nothing about it in the
    # conference note-taker's record. Hence "reported" rather than a citation.
    Quote(
        "You're all a bunch of socialists!",
        "reported, Mont Pelerin Society, 1947",
    ),
    # The same joke with the other word. Nobody reports him saying "communists",
    # so it does not get to borrow the 1947 citation -- an honest label costs
    # nothing and keeps the rest of this file trustworthy.
    Quote(
        "You're all a bunch of communists!",
        "apocryphal, after Mont Pelerin 1947",
    ),
    # Two consecutive sentences, quoted together on purpose: "It does not build;
    # it destroys" is the better line, but on its own in a bubble the reader has
    # no idea what "it" is.
    Quote(
        "In fact Socialism is not in the least what it pretends to be. "
        "It does not build; it destroys.",
        "Socialism, 1922",
    ),
    Quote("Socialism is the renunciation of rational economy.", "Socialism, 1922"),
    Quote(
        "They are socialists because they are blinded by envy and ignorance.",
        "The Anti-Capitalistic Mentality, 1956",
    ),
    Quote(
        "There is no such thing as a mixed economy, a system that would stand "
        "midway between capitalism and socialism.",
        "The Anti-Capitalistic Mentality, 1956",
    ),
    Quote(
        "A socialist system with a market and market prices is as "
        "self-contradictory as is the notion of a triangular square.",
        "Human Action, 1949",
    ),
    Quote(
        "The paradox of \"planning\" is that it cannot plan, "
        "because of the absence of economic calculation.",
        "Human Action, 1949",
    ),
    Quote("Planning is the patent medicine of our day.", "Omnipotent Government, 1944"),
    Quote(
        "Planning and capitalism are utterly incompatible.",
        "Omnipotent Government, 1944",
    ),
    Quote(
        "There is no third social system feasible which would be neither "
        "market economy nor socialism.",
        "Planned Chaos, 1947",
    ),
    Quote(
        "The middle-of-the-road policy is not an economic system that can last. "
        "It is a method for the realization of socialism by installments.",
        "Middle-of-the-Road Policy, 1950",
    ),
    Quote(
        "However, all the methods of interventionism are doomed to failure.",
        "Planned Chaos, 1947",
    ),
)

# The two lines the "Denounce the Socialists" menu item exists for. They lead
# RANT so the draw below can favour them.
HEADLINE = RANT[:2]


# Lines credited to Mises all over the internet that are not his, kept here so
# nobody adds them back in good faith:
#
#   "Government is the only institution that can take a valuable commodity like
#    paper, and make it worthless by applying ink."   -- nobody's; orphan
#   "The worst thing that can happen to a good cause is not to be skillfully
#    attacked, but to be ineptly defended."           -- Bastiat
#   "The curious task of economics is to demonstrate to men how little they
#    really know about what they imagine they can design."  -- Hayek
#   "The state is that great fiction by which everyone endeavors to live at the
#    expense of everyone else."                       -- Bastiat
#   "If goods don't cross borders, soldiers will."    -- Otto Tod Mallery, and
#                                                       not in those words
#   "War is the health of the state."                 -- Randolph Bourne
#   "Inflation is taxation without legislation."      -- Friedman
#   "Useful idiots"                                   -- Mises wrote "useful
#                                                       innocents", and credited
#                                                       the phrase to communists


class QuoteBook:
    """Draws quotes without repeating itself.

    A plain random choice repeats often enough to be noticeable -- on a book this
    size you see the same line twice within a handful of draws, which makes the
    pet feel like it knows three quotes. Drawing from a shuffled bag and
    reshuffling when it empties means every quote appears once per pass, and only
    the seam between passes can repeat.
    """

    def __init__(self, rng: random.Random | None = None):
        self._rng = rng or random.Random()
        self._bags: dict[int, list[Quote]] = {}

    def _draw(self, book: tuple[Quote, ...]) -> tuple[str, str]:
        bag = self._bags.get(id(book))
        if not bag:
            bag = list(book)
            self._rng.shuffle(bag)
            self._bags[id(book)] = bag
        quote = bag.pop()
        return quote.text, quote.source

    def lecture(self) -> tuple[str, str]:
        return self._draw(LECTURE)

    def rant(self) -> tuple[str, str]:
        """Something rude about socialists.

        Everything in RANT is about socialism, central planning or
        interventionism -- nothing about consumers or bureaucrats -- because
        this is what the "Denounce the Socialists" menu item calls, and being
        told that consumers are merciless is not a denunciation of anybody.
        """
        # The two headline lines are the whole point of that menu item, so one
        # of them jumps the queue rather than waiting its turn in the bag.
        if self._rng.random() < 0.40:
            headline = self._rng.choice(HEADLINE)
            return headline.text, headline.source
        return self._draw(RANT)
