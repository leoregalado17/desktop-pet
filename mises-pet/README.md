# Mises Pet

A small always-on-top desktop pet for macOS: Ludwig von Mises's head, on stick
limbs, wandering along the bottom of your screen and quoting himself.

![the pet, idle and talking](tools/preview.png)

## Running it

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m misespet
```

`--scale N` changes how big he is (default 3), and `--seed N` makes his
behaviour repeatable, which is only useful for testing.

To build a double-clickable `.app`:

```sh
./build.sh          # -> dist/Mises Pet.app
```

## What he does

He wanders, idles, lectures, rants and naps, moving between those on a weighted
random walk — so he is unpredictable but never does anything there is no art
for. Two of those states talk, and open a speech bubble above his head:

- **lecture** — one finger up, a quote from *Human Action*, *Socialism*,
  *Bureaucracy* and friends
- **rant** — both fists up, brows down, and something considerably less
  collegial

He also notices your pointer. If it comes near he walks over, turns on it, and
denounces it; then he leaves it alone for a while, because a pet that does one
trick constantly is a pet you turn off.

Drag him anywhere and let go — he falls, lands, and has opinions about it.
Double-click him for a quote on demand. Right-click for the menu: make him talk,
rant, walk or nap, turn the quotes or the cursor-chasing off, or quit.

## The quotes

47 of them, in `misespet/quotes.py`, split into two books. **LECTURE** is the
economist explaining something. **RANT** is strictly socialism, central planning
and interventionism — nothing about consumers or bureaucrats — because that is
what *Denounce the Socialists* draws from, and being told that consumers are
merciless is not a denunciation of anybody. Two headline lines lead it and come
up about half the time.

Each quote carries the work it came from, which the bubble prints underneath.
Every one was checked against a primary text, because
Mises is unusually badly served by quote sites: lines by Bastiat, Hayek and
Friedman circulate under his name, and the file keeps a commented list of the
worst offenders so they do not creep back in.

Two things that came out of that check and are worth knowing:

- The famous **"Inflation is not an act of God"** quote is almost always
  published in a doctored form — silently truncated at the em dash, with a
  mid-sentence capital. The pet uses `"Inflation is a policy. And a policy can be
  changed."` instead, which is a complete standalone pair in *Economic Policy*.
- **"The middle-of-the-road policy leads to socialism"** is the *title* of a 1950
  address, not a sentence he wrote. The pet uses the actual opening lines.

And the one line in the file that is not from a text at all:

> You're all a bunch of socialists!

Milton Friedman told this story at least four times over fifty years and the
wording never varies; the fullest telling is *Two Lucky People* (1998), p. 161 —
Mises "stood up, announced to the assembly 'You're all a bunch of socialists,'
and stomped out of the room." The room, at the 1947 founding meeting of the Mont
Pelerin Society, included Hayek, Knight, Robbins and Machlup, and the argument
was about income distribution.

Friedman is also the *only* witness who ever reported it, writing four decades
later, and Bruce Caldwell notes there is nothing about it in the conference
note-taker's record. So it is attributed as `reported, Mont Pelerin Society,
1947` rather than cited. What he verifiably did say at that meeting is in there
too, from the transcripts, and is rather more combative than the legend:
*"Governments are monopoly-governments."*

Its twin, `You're all a bunch of communists!`, is in there because it is funnier.
Nobody reports him saying "communists", so it is labelled `apocryphal, after Mont
Pelerin 1947` rather than borrowing the 1947 citation — an honest label costs
nothing and keeps the rest of the file trustworthy.

## The art

The head is traced pixel for pixel from a reference portrait; it is not
hand-drawn, and it never deforms. Everything else is.

`tools/trace_reference.py` does the tracing. The reference is itself pixel art
that was upscaled and saved as a JPEG, so recovering it is a real step rather
than a resize: the tool finds the artwork panel, works out that each "pixel" is
a 6.94px block, samples the centre of each block (the one place the colour
survives the JPEG intact), floods the background away, and quantises what is
left to eight tones. The result is written to `tools/head_art.py` as character
rows, which is checked in — so the sprite generator does not need the original
photograph.

`tools/make_sprites.py` then hangs stick limbs off that head and poses it. The
limbs are drawn fresh each frame rather than stamped, so a pose can put a hand
exactly where it needs to be. The four expressions — blink, open mouth, scowl —
are small local edits at coordinates measured off the traced art, and
`check_art` asserts the art still looks like what those coordinates assume, so
re-tracing with a different crop fails loudly instead of quietly putting an
eyelid on his forehead.

```sh
.venv/bin/python tools/make_sprites.py    # -> misespet/assets/frames/*.png
                                          #    tools/contact_sheet.png
                                          #    tools/portrait.png
QT_QPA_PLATFORM=offscreen \
  .venv/bin/python tools/preview.py       # -> tools/preview.png
```

`trace_reference.py` is deliberately *not* run by `build.sh`: it needs the
original photograph, which this repository does not carry.

## Layout

```
misespet/
  app.py       argument parsing, the Qt application
  pet.py       the sprite window: physics, dragging, the pointer chase
  bubble.py    the speech bubble, a second always-on-top window
  states.py    the behaviour state machine and its transition weights
  sprites.py   frame loading and nearest-neighbour scaling
  quotes.py    what he says, and where each line comes from
tools/
  trace_reference.py   reference portrait -> head_art.py
  make_sprites.py      head_art.py + stick limbs -> animation frames
  make_icon.py         the idle frame -> assets/AppIcon.icns
  preview.py           a mock desktop shot, for checking the layout
  prune_bundle.py      strips the ~1.2 GB of Qt py2app copies in but we never load
```
