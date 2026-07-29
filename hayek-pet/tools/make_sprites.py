"""Draws every animation frame for the pet.

The head is not drawn here. It is recovered from the reference artwork by
`extract_head.py` and loaded as a finished PNG; this script only ever pastes it
and draws stick limbs around it. That split is deliberate and is the whole
reason the character is recognisable: the likeness comes from the original
pixel art, and nothing in the animation is allowed to redraw the face.

    python3 tools/extract_head.py     # first, if assets/head.png is missing
    python3 tools/make_sprites.py     # -> hayekpet/assets/frames/*.png

A contact sheet lands at `tools/contact_sheet.png` for eyeballing every frame
at once.
"""

from __future__ import annotations

import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HEAD_PATH = os.path.join(ROOT, "hayekpet", "assets", "head.png")
FRAMES_DIR = os.path.join(ROOT, "hayekpet", "assets", "frames")
SHEET = os.path.join(HERE, "contact_sheet.png")

if not os.path.exists(HEAD_PATH):
    raise SystemExit(f"missing {HEAD_PATH}\nrun: python3 tools/extract_head.py")

HEAD = Image.open(HEAD_PATH).convert("RGBA")
HEAD_W, HEAD_H = HEAD.size

# The head's own palette, darkest first. Limbs are drawn from it rather than
# from invented colours, so the sticks read as part of the same picture.
_PALETTE = sorted(
    {
        HEAD.getpixel((x, y))[:3]
        for y in range(HEAD_H)
        for x in range(HEAD_W)
        if HEAD.getpixel((x, y))[3]
    },
    key=sum,
)
INK = _PALETTE[1] + (255,)          # limb and outline dark
CLOTH = _PALETTE[2] + (255,)        # trouser / shoe brown
SKIN = _PALETTE[7] + (255,)         # hands


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------

W, H = 40, 50
HEAD_LEFT = (W - HEAD_W) // 2
HEAD_TOP = 4

# Features, in head-image coordinates, read off the extracted PNG. Only used to
# shut his eyes -- nothing else touches the face.
EYES = ((4, 15), (11, 15))
EYE_SPAN = (3, 13)

# The collar is the only place a stick limb can attach without crossing the
# face, so both arms and legs hang off it.
SHOULDER_Y = HEAD_TOP + 29
SHOULDER_L = HEAD_LEFT + 7
SHOULDER_R = HEAD_LEFT + 19

CENTRE_X = HEAD_LEFT + HEAD_W // 2
LEG_DX = 4
LEG_TOP = HEAD_TOP + HEAD_H - 2
LEG_BOTTOM = H - 3
SHOE_Y = H - 2


def _put(canvas: Image.Image, x: int, y: int, colour: tuple[int, int, int, int]) -> None:
    if 0 <= x < W and 0 <= y < H:
        canvas.putpixel((x, y), colour)


def _stroke(
    canvas: Image.Image,
    p0: tuple[int, int],
    p1: tuple[int, int],
    colour: tuple[int, int, int, int],
    thickness: int = 2,
) -> None:
    """A thick straight run between two points, plotted pixel by pixel.

    ImageDraw.line's own width is centred on the geometric line and lands
    unpredictably on a canvas this small; stepping the pixels keeps limbs
    exactly the thickness asked for.
    """
    (x0, y0), (x1, y1) = p0, p1
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        x = round(x0 + (x1 - x0) * i / steps)
        y = round(y0 + (y1 - y0) * i / steps)
        for t in range(thickness):
            _put(canvas, x + t, y, colour)


def _hand(canvas: Image.Image, x: int, y: int) -> None:
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (2, 0), (0, 2), (1, 2)):
        _put(canvas, x + dx, y + dy, SKIN)
    for dx, dy in ((-1, -1), (0, -1), (1, -1), (2, -1), (-2, 0), (-2, 1), (2, 2)):
        _put(canvas, x + dx, y + dy, INK)


# --------------------------------------------------------------------------
# Pieces
# --------------------------------------------------------------------------


def paste_head(canvas: Image.Image, dy: int = 0) -> None:
    canvas.alpha_composite(HEAD, (HEAD_LEFT, HEAD_TOP + dy))


def close_eyes(canvas: Image.Image, dy: int = 0) -> None:
    """Shut both eyes with a short lid over each socket.

    One line spanning both eyes was tried first and reads as a blindfold -- it
    crosses the bridge of the nose, which no eyelid does. Anything cleverer
    than a lid, such as repainting the sockets in skin, fights the photographic
    shading around them and reads as damage rather than as a blink.
    """
    for ex, ey in EYES:
        y = HEAD_TOP + dy + ey
        for x in range(ex - 1, ex + 3):
            _put(canvas, HEAD_LEFT + x, y, INK)


PLANTED = (0, 0)


def draw_legs(canvas: Image.Image, left: tuple, right: tuple, dy: int = 0) -> None:
    """Legs from a bobbing hip to each foot, given as (dx, lift) per side.

    Only the hip takes the body's bob; a foot moves only when its own `lift`
    says so. Two earlier versions got this wrong in different ways. The first
    applied the bob to the feet as well, so both shoes left the ground every
    other frame and he hovered along. The second swung the feet forward and
    back like a side-view walk cycle -- but the hips are eight pixels apart and
    he is drawn very nearly face-on, so instead of striding past each other the
    legs simply opened and closed like scissors.

    Alternately lifting one foot is the pose that actually reads as walking on
    a front-facing figure, and it cannot produce either artefact.
    """
    for sign, (dx, lift) in ((-1, left), (1, right)):
        hip = (CENTRE_X + sign * LEG_DX, LEG_TOP + dy)
        foot = (hip[0] + dx, LEG_BOTTOM - lift)
        _stroke(canvas, hip, foot, CLOTH, thickness=3)
        _stroke(canvas, hip, foot, INK, thickness=1)
        # Shoe travels with its own foot, so a raised one lifts clear.
        for x in range(foot[0] - 1, foot[0] + 4):
            _put(canvas, x, foot[1] + 2, INK)
            _put(canvas, x, foot[1] + 1, CLOTH)


# Arm poses as (dx, dy) joint chains from the shoulder, always pointing away
# from the body. `right` mirrors them.
ARM_DOWN = ((0, 0), (2, 5), (2, 9))
ARM_OUT = ((0, 0), (4, 3), (7, 4))
ARM_BACK = ((0, 0), (1, 6), (0, 10))
# The raised arm swings well clear of the head before it rises. Going straight
# up from the shoulder keeps it inside the head's own silhouette, where it is
# drawn but unreadable -- the hand appears to be growing out of his ear.
ARM_UP = ((0, 0), (5, -3), (9, -9))


def draw_arm(
    canvas: Image.Image, joints: tuple, right: bool, dy: int = 0
) -> None:
    sign = 1 if right else -1
    ox = SHOULDER_R if right else SHOULDER_L
    points = [(ox + sign * dx, SHOULDER_Y + jy + dy) for dx, jy in joints]
    for a, b in zip(points, points[1:]):
        _stroke(canvas, a, b, INK, thickness=2)
    _hand(canvas, points[-1][0], points[-1][1] + 1)


def draw_zzz(canvas: Image.Image, phase: int) -> None:
    def zed(x: int, y: int, size: int) -> None:
        for i in range(size):
            _put(canvas, x + i, y, INK)
            _put(canvas, x + i, y + size - 1, INK)
            _put(canvas, x + size - 1 - i, y + i, INK)

    zed(W - 7, 6 - phase, 3)
    if phase >= 2:
        zed(W - 12, 1, 4)


# --------------------------------------------------------------------------
# Poses
# --------------------------------------------------------------------------


def frame() -> Image.Image:
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


# Draw order is legs, head, then arms. The arms must come last: a raised arm
# passes in front of the jaw, and pasting the head over it leaves a hand
# floating beside a shoulder with no arm attached to it.


def pose_idle(bob: int = 0, blink: bool = False) -> Image.Image:
    canvas = frame()
    draw_legs(canvas, PLANTED, PLANTED, dy=bob)
    paste_head(canvas, dy=bob)
    draw_arm(canvas, ARM_DOWN, right=False, dy=bob)
    draw_arm(canvas, ARM_DOWN, right=True, dy=bob)
    if blink:
        close_eyes(canvas, dy=bob)
    return canvas


# One foot up, both down, other foot up, both down. The raised foot also swings
# a little forward, which is what separates a step from a knee-lift.
WALK_LEGS = (
    (PLANTED, (2, 3)),
    (PLANTED, PLANTED),
    (((2, 3)), PLANTED),
    (PLANTED, PLANTED),
)
# The body rides up on the frames where it is balanced on one foot.
WALK_BOB = (-1, 0, -1, 0)

# Arms swing in antiphase with the legs -- left arm forward when the left leg
# is back -- and hang neutral on the two passing frames. Keying them to
# `phase == 0` instead, as an earlier version did, left one arm forward for a
# single frame and back for three, so the swing jerked once per cycle.
WALK_ARMS = (
    (ARM_BACK, ARM_OUT),
    (ARM_DOWN, ARM_DOWN),
    (ARM_OUT, ARM_BACK),
    (ARM_DOWN, ARM_DOWN),
)


def pose_walk(phase: int) -> Image.Image:
    canvas = frame()
    left, right = WALK_LEGS[phase]
    bob = WALK_BOB[phase]
    draw_legs(canvas, left, right, dy=bob)
    paste_head(canvas, dy=bob)
    left_arm, right_arm = WALK_ARMS[phase]
    draw_arm(canvas, left_arm, right=False, dy=bob)
    draw_arm(canvas, right_arm, right=True, dy=bob)
    return canvas


def pose_talk(phase: int) -> Image.Image:
    """Lecturing: one hand up making a point."""
    canvas = frame()
    bob = (0, -1, 0, 0)[phase]
    draw_legs(canvas, PLANTED, PLANTED, dy=bob)
    paste_head(canvas, dy=bob)
    draw_arm(canvas, ARM_DOWN, right=False, dy=bob)
    draw_arm(canvas, ARM_UP, right=True, dy=bob + (0 if phase % 2 else -1))
    return canvas


def pose_sleep(phase: int) -> Image.Image:
    canvas = frame()
    bob = (0, 0, 1, 1)[phase]
    draw_legs(canvas, PLANTED, PLANTED, dy=bob)
    paste_head(canvas, dy=bob)
    draw_arm(canvas, ARM_DOWN, right=False, dy=bob)
    draw_arm(canvas, ARM_DOWN, right=True, dy=bob)
    close_eyes(canvas, dy=bob)
    draw_zzz(canvas, phase)
    return canvas


ANIMATIONS = {
    "idle": [
        lambda: pose_idle(),
        lambda: pose_idle(bob=-1),
        lambda: pose_idle(),
        lambda: pose_idle(blink=True),
    ],
    "walk": [(lambda p=p: pose_walk(p)) for p in range(4)],
    "talk": [(lambda p=p: pose_talk(p)) for p in range(4)],
    "sleep": [(lambda p=p: pose_sleep(p)) for p in range(4)],
}


def check_art() -> None:
    """Fail loudly on the mistakes that are otherwise invisible.

    `_put` clips silently, so a limb running off the canvas would quietly lose
    half of itself rather than raising anywhere useful.
    """
    assert HEAD_LEFT >= 0 and HEAD_TOP >= 0, "head does not fit the canvas"
    assert HEAD_LEFT + HEAD_W <= W, "head is wider than the canvas"
    assert HEAD_TOP + HEAD_H <= H, "head is taller than the canvas"
    assert SHOE_Y == H - 2, "shoes must sit on the last rows or he floats"

    for name, joints in (
        ("ARM_DOWN", ARM_DOWN), ("ARM_OUT", ARM_OUT),
        ("ARM_BACK", ARM_BACK), ("ARM_UP", ARM_UP),
    ):
        for right in (False, True):
            sign = 1 if right else -1
            ox = SHOULDER_R if right else SHOULDER_L
            for dx, dy in joints:
                x, y = ox + sign * dx, SHOULDER_Y + dy
                assert 2 <= x < W - 2, f"{name} leaves the canvas at x={x}"
                assert 2 <= y < H - 2, f"{name} leaves the canvas at y={y}"

    # Every frame must actually land inside the canvas, with nothing touching
    # the very edge (which would mean it had been clipped).
    for name, makers in ANIMATIONS.items():
        for i, maker in enumerate(makers):
            box = maker().getbbox()
            assert box, f"{name}_{i:02d} is empty"
            assert box[0] >= 0 and box[1] >= 0, f"{name}_{i:02d} clipped"
            assert box[2] <= W and box[3] <= H, f"{name}_{i:02d} clipped"


def contact_sheet(images: list[tuple[str, Image.Image]], scale: int = 5, cols: int = 4):
    """All frames at once, on a mid grey.

    Neither white nor black works as a backdrop: the collar and highlights
    disappear against white, the outlines and hair against black.
    """
    rows = (len(images) + cols - 1) // cols
    pad = 4
    cell_w, cell_h = W * scale + pad, H * scale + pad
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (96, 92, 86, 255))
    for i, (_, image) in enumerate(images):
        big = image.resize((W * scale, H * scale), Image.NEAREST)
        sheet.alpha_composite(
            big, ((i % cols) * cell_w + pad // 2, (i // cols) * cell_h + pad // 2)
        )
    return sheet


def main() -> None:
    check_art()
    os.makedirs(FRAMES_DIR, exist_ok=True)
    for stale in os.listdir(FRAMES_DIR):
        if stale.endswith(".png"):
            os.remove(os.path.join(FRAMES_DIR, stale))

    rendered: list[tuple[str, Image.Image]] = []
    for name, makers in ANIMATIONS.items():
        for index, maker in enumerate(makers):
            image = maker()
            image.save(os.path.join(FRAMES_DIR, f"{name}_{index:02d}.png"))
            rendered.append((f"{name}_{index:02d}", image))

    contact_sheet(rendered).save(SHEET)
    print(f"wrote {len(rendered)} frames ({W}x{H}) to {FRAMES_DIR}")
    print(f"contact sheet: {SHEET}")


if __name__ == "__main__":
    main()
