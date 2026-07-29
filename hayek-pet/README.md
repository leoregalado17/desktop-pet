# Hayek Pet

A pixel-art desktop pet for macOS, built with PySide6. A large sepia portrait
head on stick legs walks along the bottom of your screen, gets bored, dozes
off, and every so often stops to quote Hayek at you.

The head is recovered from a pixel-art portrait rather than drawn by hand, so
the likeness is the original artwork's, not an approximation of it.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/make_sprites.py    # renders the PNG frames
.venv/bin/python -m hayekpet              # run it
```

Options: `--scale N` for the pixel scale (default 4), `--seed N` to make the
random behaviour reproducible.

## Interacting with him

| Action | Result |
| --- | --- |
| Left-drag | Pick him up; he falls back to the floor |
| Double-click | Make him quote something now |
| Right-click | Menu: say something, nap / wake, go for a walk, toggle quotes, quit |

## Staying out of your way

This is most of what the window code is for, and it took three attempts.

He never takes focus and never switches your desktop. On macOS all three of
these are needed, and the third is the one that actually bites:

- `WA_ShowWithoutActivating` — Qt's `show()` maps to
  `-[NSWindow makeKeyAndOrderFront:]`, which pulls the whole application
  forward. Without this, every quote steals the keyboard out of whatever you
  were typing into.
- `WindowDoesNotAcceptFocus` on the bubble — belt and braces; the bubble is
  decoration and may never hold focus whatever else happens.
- **No `raise_()`.** This is the important one. `raise_()` also pulls the
  application forward, and if the pet is parked on another Space, macOS answers
  that by *switching you to his desktop* — mid-sentence, every time he speaks.
  `WindowStaysOnTopHint` already holds the bubble above normal windows, so the
  call bought nothing and cost that.

He stays on whichever Space you put him on. He deliberately does not follow you
between desktops.

Measured rather than assumed: sampling the frontmost application four times a
second for 100 seconds, across five separate quotes, the app was frontmost for
0 of 368 samples. The test is in the commit history of this file's sibling
tooling — the trick is to sample the frontmost application *by PID*, because an
unbundled PySide6 app is called "Python" and so is everything else.

Clicks land only on the character himself — the window is masked to the opaque
pixels, so the transparent area around him stays click-through, and the bubble
is click-through in its entirety.

## The artwork

`tools/extract_head.py` recovers the head from the reference photograph and
writes `hayekpet/assets/head.png`.

**The repository does not carry that photograph** — it is somebody else's
artwork, of a real person. Only its output is checked in, which is all the
sprite generator and the build ever need. Re-run the extractor only when the
crop or the palette changes, supplying the image yourself:

```bash
.venv/bin/python tools/extract_head.py path/to/reference.jpg
```

The reference is genuine pixel art, but photographed as large blocks over
printed graph paper and then saved as a JPEG, so it needs undoing before it is
usable:

- **Finding the cell size** is the whole job. The printed graph rules every
  31 px and there are exactly **three art pixels per rule**, so a cell is 31/3.
  Two obvious methods both get this wrong: looking for the strongest edge
  period finds the *ruling* (31) and collapses the entire face into about eight
  cells, and minimising intra-cell variance lands on 13.8. Scanline run-lengths
  settle it — the clusters at 29–30 px and 11–13 px are three cells and one
  cell.
- **Dropping the background** needs a flood fill with a *local* tolerance,
  compared against each neighbour rather than a fixed seed colour. The photo's
  backdrop is a gradient, and a fixed seed stops spreading after a few cells.
- Below the chin the jacket spreads to both shoulders, so only a narrow column
  band is kept there. What survives is a head, a neck and a wing collar.

The result is 24×33 in 10 colours.

`tools/make_sprites.py` then **never redraws the face**. It pastes that PNG and
draws stick limbs around it, which is exactly why the likeness survives
animation. Limb colours are sampled from the head's own palette so the sticks
read as part of the same picture.

Three things about the animation are worth knowing, because each was got wrong
first:

- **The planted foot stays on the floor.** The body's bob applies to the hip
  only. Applying it to the feet as well lifted both shoes clear of the ground
  every other frame, and he hovered along instead of walking.
- **He steps rather than strides.** A side-view swing cycle does not work here:
  the hips are eight pixels apart and he is drawn nearly face-on, so instead of
  passing each other the legs just opened and closed like scissors. Lifting one
  foot at a time is the pose that reads as walking on a front-facing figure.
- **The arms are drawn after the head.** A raised arm passes in front of the
  jaw; pasting the head over it leaves a hand floating next to a shoulder with
  no arm attached. The raised arm also swings clear of the head before it
  rises, or it sits inside the head's own silhouette and appears to grow out of
  his ear.

`check_art()` asserts the placements that fail silently — `_put` clips without
complaint, so a limb running off the canvas would quietly lose half of itself
rather than raising anywhere useful.

Editing the art means re-running `make_sprites.py` and eyeballing
`tools/contact_sheet.png`, which shows every frame at once on a mid grey.
Neither white nor black works as a backdrop: the collar and highlights vanish
against white, the outlines and hair against black.

## The quotes

Fourteen short excerpts in `hayekpet/quotes.py`, with sources noted in
comments rather than shown on screen — a citation line doubles the height of
every bubble. Bubble duration scales with word count.

Quotes come from a shuffled deck rather than uniform random sampling. With
fourteen quotes, random sampling repeats immediately one time in fourteen, and
a pet that says the same line twice running reads as broken.

## How it works

**Window** — `Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool |
Qt.NoDropShadowWindowHint`, with `WA_TranslucentBackground`. `Qt.Tool` keeps him
out of the Dock and Mission Control. macOS hides `Qt.Tool` windows whenever the
owning app is not frontmost, so `WA_MacAlwaysShowToolWindow` is also set —
without it the pet vanishes the moment you click another window.

**Sprites** — `hayekpet/assets/frames/*.png`, 40×50 each. Loaded once at
startup and pre-scaled with `Qt.FastTransformation` (nearest-neighbour);
`SmoothTransformation` would blur the pixel grid into mush. Mirrored copies are
cached at the same time, so turning around costs nothing at runtime.

**State machine** (`hayekpet/states.py`) — `idle`, `walk`, `talk`, `sleep`.
Each state has an animation, a frame rate and a random duration range; when the
timer runs out the next state is drawn from a weighted table, so behaviour
wanders without ever escaping the states we have art for. `talk`'s duration is
overridden per quote.

**The bubble is its own window** (`hayekpet/bubble.py`). The pet window is
masked to its opaque pixels so clicks fall through the gaps around him; a
bubble would have to blow that window up to several times its size and punch a
matching hole in the mask.

## Packaging

```bash
./build.sh          # -> dist/Hayek Pet.app
```

Runs the sprite and icon generators, builds with py2app, prunes, and ad-hoc
signs. `tools/extract_head.py` is deliberately *not* run by the build: the eye
coordinates in `make_sprites.py` are measured against its exact output, so
re-running it silently invalidates them. Run it by hand when the reference
changes, then check the blink still lands on his eyes.

`LSUIElement` is set, so the packaged app has no Dock tile and no menu bar —
quit him from his own right-click menu.

### Why the prune step

py2app copies the *entire* PySide6 package, dragging in QtWebEngine, QtQuick,
Designer and Assistant: about 1.1 GB for an app that only touches QtCore,
QtGui and QtWidgets. `excludes` in `setup.py` does not help, because those are
frameworks and dylibs rather than Python modules.

`tools/prune_bundle.py` walks `otool -L` outward from the binaries we actually
load and keeps only the transitive closure. That takes the build from 1.1 GB to
**192 MB**. It computes the keep-list rather than hard-coding it, so a PySide6
upgrade that adds a dependency will not silently break the bundle.

Pruning invalidates the signature py2app leaves behind, which is why `build.sh`
re-signs afterwards — Apple silicon refuses to run unsigned binaries at all.

The build also deletes `.DS_Store` files immediately before signing. `codesign`
refuses to sign a bundle containing Finder metadata, and Finder drops those
files into any directory it has been asked to display.

### Gatekeeper

Ad-hoc signed, not notarized, so `spctl` reports `rejected`. That does not
matter on the machine that built it. Copied to another Mac it will be
quarantined — right-click → **Open** once, or
`xattr -dr com.apple.quarantine "Hayek Pet.app"`.

## Notes and limits

- Multi-monitor works — he uses whichever screen his window is currently on —
  but he will not walk across the gap between displays on his own.
- He does not follow you across Spaces, by design.
- Memory is about 110 MB: 16 frames pre-scaled and cached in both facings, plus
  Qt, which is most of it.
- If `rm -rf .venv` reports "Directory not empty", Finder is recreating
  `.DS_Store` files as fast as they are deleted. Installing into the resulting
  half-deleted venv produces a Qt that cannot load its cocoa plugin and looks
  thoroughly broken. `find .venv -name .DS_Store -delete` first.
- Tested on macOS 26.5 (Apple silicon) with Python 3.12 and PySide6 6.11.

## Provenance

The head is derived mechanically from a pixel-art portrait that is not mine, of
a real person. That reference is deliberately **not** in this repository —
only `hayekpet/assets/head.png`, its output. If you re-run the extractor, you
supply the image yourself.
