# Desktop Pets

Three pixel-art desktop pets for macOS, built with PySide6. Each lives in its
own directory, builds independently, and runs on its own.

| | Who | What he does |
| --- | --- | --- |
| [`salah-pet/`](salah-pet/) | A footballer in a red kit | Walks, naps, kicks a ball, lifts a trophy, turns into a pharaoh in a puff of sparks. Stands on Spotify's playback bar, chases your cursor and boots it a couple of inches. |
| [`hayek-pet/`](hayek-pet/) | F. A. Hayek | A large sepia portrait head on stick legs. Walks, naps, and stops to quote Hayek at you in a speech bubble. |
| [`mises-pet/`](mises-pet/) | Ludwig von Mises | The same idea, his own portrait and his own lines. |

Each directory has its own README with the details. Start there.

## Running one

Every pet works the same way:

```bash
cd hayek-pet                              # or salah-pet, or mises-pet
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/make_sprites.py    # renders the PNG frames
.venv/bin/python -m hayekpet              # the module matches the directory
```

Or build a real `.app`:

```bash
./build.sh          # -> dist/<Name> Pet.app
```

## Why they are separate

They share a great deal of structure — a frameless always-on-top `Qt.Tool`
window masked to its opaque pixels, a weighted-random state machine, a sprite
loader that pre-scales with nearest-neighbour and caches both facings, and a
py2app pipeline that prunes ~1.1 GB of unused Qt down to under 200 MB.

They are still kept separate on purpose. Each is a self-contained thing you can
copy out, hand to somebody, or build without touching the other two, and the
art pipelines genuinely differ: salah-pet's character is an ASCII grid with
tagged limb regions, while the other two paste a portrait recovered from a
reference image and never redraw the face. Factoring the common half into a
shared package is a real option, and would be a real refactor — the duplication
is deliberate, not an oversight.

## Things learned the hard way

Each of these cost real time, and they apply to all three:

**Never call `raise_()` on macOS.** It pulls the whole application forward. If
the pet is parked on another Space, the system answers that by switching the
user to his desktop — mid-sentence, every time he speaks. `WindowStaysOnTopHint`
already holds a window above normal ones, so the call buys nothing.
`WA_ShowWithoutActivating` is also needed, since plain `show()` maps to
`-[NSWindow makeKeyAndOrderFront:]` and steals the keyboard.

**`Qt.Tool` windows are hidden by macOS** whenever the owning app is not
frontmost, which makes the pet vanish the moment you click anything else.
`WA_MacAlwaysShowToolWindow` fixes it. They also report on **CGWindowList layer
8**, not layer 0, which matters if you ever go looking for one.

**`kCGWindowIsOnscreen` is false for windows on another Space**, so a pet on
desktop 2 looks like it has crashed when queried from desktop 1.

**Sample the frontmost app by PID, not by name.** An unbundled PySide6 app is
called "Python", and so is everything else — matching on the name produced a
completely wrong answer twice.

**Finder recreates `.DS_Store` faster than `rm -rf` deletes it.** `rm -rf .venv`
then fails with "Directory not empty" and leaves a half-deleted virtualenv;
installing into the wreckage yields a Qt that cannot load its cocoa plugin and
looks thoroughly broken for unrelated reasons. Run
`find .venv -name .DS_Store -delete` first. The same thing makes `codesign`
refuse to sign a bundle, which is why each `build.sh` strips them immediately
before signing.

**Virtualenvs are not relocatable.** Moving a project rewrites nothing, and the
absolute shebangs in `.venv/bin/*` all break. Rebuild rather than repair.

## Provenance

The characters are fan art of real, identifiable people. Two of them are traced
from pixel-art portraits that are not mine, and **those reference images are
deliberately not in this repository** — only the derived output
(`hayek-pet/hayekpet/assets/head.png`, `mises-pet/tools/head_art.py`), which is
all the sprite generators and the builds need. Re-running either tracing tool
means supplying the image yourself.
