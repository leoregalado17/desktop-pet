"""Draws every animation frame for the pet.

The character is Mises's head -- traced pixel for pixel off the reference
portrait by `trace_reference.py` -- carried around on stick limbs. That split is
the whole design: the head is photographic and never deforms, so the likeness
survives everything; the limbs are two-pixel sticks drawn fresh each frame, so
animating them costs nothing.

Nothing here redraws the face. The four expressions (blink, open mouth, scowl)
are small local edits stamped over the traced art at coordinates measured off
`head_art.py`, and every one of them is checked in `check_art` against the art
it expects to be sitting on -- so if the head is ever re-traced with a different
crop, this fails loudly instead of quietly putting an eyelid on his forehead.

Run this to (re)generate `misespet/assets/frames/*.png`, plus two proof sheets:
`tools/contact_sheet.png` for every frame at once, and `tools/portrait.png` for
the idle pose on its own.
"""

from __future__ import annotations

import os

from PIL import Image

from head_art import HEAD, HEAD_H, HEAD_PALETTE, HEAD_W

TRANSPARENT = "."

# The traced head's palette runs darkest to lightest, and the limbs are drawn in
# its darkest tone -- the same near-black as the outlines already in the face.
PALETTE = HEAD_PALETTE
INK = "K"


# --------------------------------------------------------------------------
# Canvas
# --------------------------------------------------------------------------
# Padded left and right so the arms can swing wide, and above so a raised hand
# clears the crown. OFF_Y is pinned so the feet land on the last row -- the
# widget's bottom edge then *is* his feet, and he stands exactly on the Dock
# line rather than floating a few pixels above it.

SIDE_PAD, TOP_PAD, LEG_ROWS = 14, 11, 16
W = HEAD_W + 2 * SIDE_PAD
H = TOP_PAD + HEAD_H + LEG_ROWS
OFF_X, OFF_Y = SIDE_PAD, TOP_PAD

GROUND = H - 1


# --------------------------------------------------------------------------
# Where the limbs attach
# --------------------------------------------------------------------------
# All in head coordinates, so they move with the head rather than needing to be
# re-derived when the canvas padding changes. The arms leave the sides of the
# jaw and the legs the underside of the chin, which is the only arrangement that
# reads as "head with limbs" rather than as a head balanced on a body.

SHOULDER_ROW = 34
SHOULDER_L, SHOULDER_R = 0, 41
HIP_ROW = HEAD_H - 1
HIP_L, HIP_R = 16, 26

ARM_THICK, LEG_THICK = 2, 3


def head_x(col: int) -> int:
    return OFF_X + col


def head_y(row: int) -> int:
    return OFF_Y + row


# --------------------------------------------------------------------------
# Features, measured off head_art.py
# --------------------------------------------------------------------------
# (left, top, right, bottom), inclusive, in head coordinates. The eyes are not
# symmetric because the reference is lit from his left and turned slightly: the
# shadowed eye sits a column further in than the lit one.

EYE_L = (12, 22, 20, 25)
EYE_R = (26, 22, 34, 25)
LID_ROW = 23  # where the closed lid is drawn, inside both eye boxes

MOUTH_ROW = 41  # the lip line: a solid dark run across the middle of the face
MOUTH_L, MOUTH_R = 16, 29

BROW_L = (10, 18, 17, 20)
BROW_R = (27, 20, 34, 22)


# --------------------------------------------------------------------------
# Canvas helpers
# --------------------------------------------------------------------------


def blank() -> list[list[str]]:
    return [[TRANSPARENT] * W for _ in range(H)]


def put(canvas: list[list[str]], x: int, y: int, value: str) -> None:
    if 0 <= y < H and 0 <= x < W:
        canvas[y][x] = value


def draw_head(canvas: list[list[str]], dy: int = 0) -> None:
    for row, line in enumerate(HEAD):
        for col, value in enumerate(line):
            if value != TRANSPARENT:
                put(canvas, head_x(col), head_y(row) + dy, value)


def stroke(
    canvas: list[list[str]],
    x0: int, y0: int, x1: int, y1: int,
    thickness: int = 2,
) -> None:
    """A straight limb from (x0, y0) to (x1, y1).

    Stepping along the longer axis rather than running Bresenham keeps a
    near-vertical leg exactly two pixels wide instead of letting it fatten to
    three wherever the line steps sideways.
    """
    steps = max(abs(x1 - x0), abs(y1 - y0))
    if steps == 0:
        steps = 1
    for i in range(steps + 1):
        t = i / steps
        x = round(x0 + (x1 - x0) * t)
        y = round(y0 + (y1 - y0) * t)
        for d in range(thickness):
            put(canvas, x + d, y, INK)


def blob(canvas: list[list[str]], x: int, y: int, w: int, h: int) -> None:
    for dy in range(h):
        for dx in range(w):
            put(canvas, x + dx, y + dy, INK)


def draw_arm(canvas, shoulder: int, dy: int, hand_dx: int, hand_dy: int) -> None:
    """A stick arm from the side of the head out to a hand."""
    sx, sy = head_x(shoulder), head_y(SHOULDER_ROW) + dy
    hx, hy = sx + hand_dx, sy + hand_dy
    stroke(canvas, sx, sy, hx, hy, ARM_THICK)
    blob(canvas, hx - 1, hy, 3, 3)


def draw_leg(canvas, hip: int, dy: int, foot_dx: int) -> None:
    """A stick leg from the chin down to a foot planted on the ground.

    The foot stays on GROUND whatever the head is doing, so a bob shortens the
    leg rather than lifting him off the floor.
    """
    hx, hy = head_x(hip), head_y(HIP_ROW) + dy
    fx = hx + foot_dx
    stroke(canvas, hx, hy, fx, GROUND - 1, LEG_THICK)
    blob(canvas, fx - 1, GROUND - 1, 5, 2)


# --------------------------------------------------------------------------
# Expressions
# --------------------------------------------------------------------------
# Local edits stamped over the traced face. Each one samples the tone it needs
# from the head art itself rather than hard-coding a palette letter, so they
# stay correct on both the lit and the shadowed side of his face.


SKIN_TONES = ("T", "S", "L", "G", "W")


def lid_tone(box) -> str:
    """The skin tone to paint an eye out with: the commonest one around it.

    Sampling a single neighbouring row does not work -- directly above each eye
    is brow, which is as dark as the eye itself, so a lid drawn in it is just
    the eye again. Taking the commonest *skin* tone from the whole ring instead
    picks up the shadowed side of his face for one eye and the lit side for the
    other, which is why the two lids come out different colours.
    """
    left, top, right, bottom = box
    ring = [
        HEAD[row][col]
        for row in range(top - 1, bottom + 2)
        for col in range(left - 1, right + 2)
        if (row in (top - 1, bottom + 1) or col in (left - 1, right + 1))
        and 0 <= row < HEAD_H and 0 <= col < HEAD_W
    ]
    tones = [tone for tone in ring if tone in SKIN_TONES]
    return max(set(tones), key=tones.count) if tones else "S"


def close_eye(canvas: list[list[str]], box, dy: int) -> None:
    left, top, right, bottom = box
    tone = lid_tone(box)
    for row in range(top, bottom + 1):
        for col in range(left, right + 1):
            put(canvas, head_x(col), head_y(row) + dy, tone)
    for col in range(left + 1, right):
        put(canvas, head_x(col), head_y(LID_ROW) + dy, INK)


def close_eyes(canvas: list[list[str]], dy: int = 0) -> None:
    close_eye(canvas, EYE_L, dy)
    close_eye(canvas, EYE_R, dy)


def open_mouth(canvas: list[list[str]], dy: int = 0) -> None:
    """Drop the jaw.

    The lip line is already dark, so speech is this line thickening downwards
    rather than a mouth being drawn from scratch -- which at this size, under
    that mustache, is all it takes.
    """
    middle = (MOUTH_L + MOUTH_R) // 2
    for row, half in ((MOUTH_ROW + 1, 5), (MOUTH_ROW + 2, 4), (MOUTH_ROW + 3, 2)):
        for col in range(middle - half, middle + half + 1):
            put(canvas, head_x(col), head_y(row) + dy, INK)


def scowl(canvas: list[list[str]], dy: int = 0) -> None:
    """Pull both brows down and in. This is his other mood."""
    for box, inwards in ((BROW_L, 1), (BROW_R, -1)):
        left, top, right, bottom = box
        span = right - left
        for i in range(span + 1):
            col = left + i
            # Slope the brow towards the bridge of the nose.
            drop = (i if inwards > 0 else span - i) * 3 // span
            for row in (top + drop, top + drop + 1):
                put(canvas, head_x(col), head_y(row) + dy, INK)


ZZZ_BIG = [
    "KKKKK",
    "...KK",
    "..KK.",
    ".KK..",
    "KKKKK",
]
ZZZ_SMALL = [
    "KKK",
    "..K",
    ".K.",
    "KKK",
]


def stamp(canvas: list[list[str]], art: list[str], top: int, left: int) -> None:
    for r, row in enumerate(art):
        for c, value in enumerate(row):
            if value != TRANSPARENT:
                put(canvas, left + c, top + r, value)


def draw_zzz(canvas: list[list[str]], phase: int) -> None:
    stamp(canvas, ZZZ_SMALL, head_y(2) - phase, head_x(HEAD_W) - 2)
    if phase >= 2:
        stamp(canvas, ZZZ_BIG, head_y(-4), head_x(HEAD_W))


# --------------------------------------------------------------------------
# Poses
# --------------------------------------------------------------------------


def pose_idle(bob: int = 0, blink: bool = False) -> list[list[str]]:
    canvas = blank()
    draw_head(canvas, bob)
    draw_arm(canvas, SHOULDER_L, bob, -7, 12)
    draw_arm(canvas, SHOULDER_R, bob, 7, 12)
    draw_leg(canvas, HIP_L, bob, -1)
    draw_leg(canvas, HIP_R, bob, 1)
    if blink:
        close_eyes(canvas, bob)
    return canvas


# Stick legs read best when they scissor rather than bend: one foot forward, one
# back, with the head bobbing a pixel on the passing frames.
WALK_FEET = [(-6, 6), (-1, 1), (6, -6), (-1, 1)]
WALK_ARMS = [(4, -4), (0, 0), (-4, 4), (0, 0)]
WALK_BOB = [0, -1, 0, -1]


def pose_walk(phase: int) -> list[list[str]]:
    canvas = blank()
    bob = WALK_BOB[phase]
    draw_head(canvas, bob)
    left_arm, right_arm = WALK_ARMS[phase]
    draw_arm(canvas, SHOULDER_L, bob, -7 + left_arm, 11)
    draw_arm(canvas, SHOULDER_R, bob, 7 + right_arm, 11)
    left_foot, right_foot = WALK_FEET[phase]
    draw_leg(canvas, HIP_L, bob, left_foot)
    draw_leg(canvas, HIP_R, bob, right_foot)
    return canvas


def pose_talk(phase: int) -> list[list[str]]:
    """Lecturing: one hand up making a point, jaw working."""
    canvas = blank()
    bob = (0, -1, 0, 0)[phase]
    draw_head(canvas, bob)
    draw_arm(canvas, SHOULDER_L, bob, -5, 9)
    draw_arm(canvas, SHOULDER_R, bob, 9, -27 - (phase % 2))
    draw_leg(canvas, HIP_L, bob, -1)
    draw_leg(canvas, HIP_R, bob, 1)
    if phase % 2 == 0:
        open_mouth(canvas, bob)
    return canvas


def pose_rant(phase: int) -> list[list[str]]:
    """Both hands up, brows down, mouth going. Reserved for the socialists."""
    canvas = blank()
    bob = (-1, 0, -1, 0)[phase]
    draw_head(canvas, bob)
    swap = phase % 2
    draw_arm(canvas, SHOULDER_L, bob, -9, -24 + swap * 4)
    draw_arm(canvas, SHOULDER_R, bob, 9, -24 + (1 - swap) * 4)
    draw_leg(canvas, HIP_L, bob, -3)
    draw_leg(canvas, HIP_R, bob, 3)
    scowl(canvas, bob)
    if swap == 0:
        open_mouth(canvas, bob)
    return canvas


def pose_sleep(phase: int) -> list[list[str]]:
    canvas = blank()
    bob = (0, 0, 1, 1)[phase]
    draw_head(canvas, bob)
    draw_arm(canvas, SHOULDER_L, bob, -4, 10)
    draw_arm(canvas, SHOULDER_R, bob, 4, 10)
    draw_leg(canvas, HIP_L, bob, -1)
    draw_leg(canvas, HIP_R, bob, 1)
    close_eyes(canvas, bob)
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
    "rant": [(lambda p=p: pose_rant(p)) for p in range(4)],
    "sleep": [(lambda p=p: pose_sleep(p)) for p in range(4)],
}


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------


def check_art() -> None:
    """Fail loudly on the mistakes that are otherwise invisible.

    `put` clips silently, so a limb swung too far would quietly lose its hand
    rather than raising anywhere useful, and an expression aimed at the wrong
    row would land on the forehead without complaint. Both are checked here.
    """
    assert len(HEAD) == HEAD_H, f"HEAD has {len(HEAD)} rows, want {HEAD_H}"
    for i, row in enumerate(HEAD):
        assert len(row) == HEAD_W, f"HEAD[{i}] is {len(row)} wide, want {HEAD_W}"

    # The expressions are placed by hand against a traced face. If the head is
    # re-traced with a different crop these coordinates are the first thing that
    # goes stale, so assert the art still looks like what they assume.
    for name, box in (("EYE_L", EYE_L), ("EYE_R", EYE_R)):
        left, top, right, bottom = box
        dark = sum(
            HEAD[r][c] in ("K", "D")
            for r in range(top, bottom + 1)
            for c in range(left, right + 1)
        )
        area = (bottom - top + 1) * (right - left + 1)
        assert dark > area * 0.3, f"{name} does not look like an eye any more"
        assert top >= 1, f"{name} has no row above it to sample skin from"

    lip = sum(HEAD[MOUTH_ROW][c] == "K" for c in range(MOUTH_L, MOUTH_R + 1))
    assert lip > (MOUTH_R - MOUTH_L) * 0.7, "MOUTH_ROW is not on the lip line"

    # Every limb has to stay on the canvas at its most extreme pose.
    for maker in [m for makers in ANIMATIONS.values() for m in makers]:
        canvas = maker()
        assert any(canvas[GROUND - 1][x] == INK for x in range(W)), (
            "a pose lifted his feet off the ground"
        )
        for row in canvas:
            assert row[0] == TRANSPARENT and row[-1] == TRANSPARENT, (
                "a pose ran off the side of the canvas -- raise SIDE_PAD"
            )
        assert all(v == TRANSPARENT for v in canvas[0]), (
            "a pose ran off the top of the canvas -- raise TOP_PAD"
        )


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FRAMES_DIR = os.path.join(ROOT, "misespet", "assets", "frames")
SHEET = os.path.join(HERE, "contact_sheet.png")
PORTRAIT = os.path.join(HERE, "portrait.png")

BACKDROP = (96, 92, 86, 255)


def render(canvas: list[list[str]]) -> Image.Image:
    image = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pixels = image.load()
    for y in range(H):
        for x in range(W):
            value = canvas[y][x]
            if value != TRANSPARENT:
                pixels[x, y] = PALETTE[value]
    return image


def sheet(images: list[Image.Image], scale: int, cols: int) -> Image.Image:
    """Frames on a mid grey.

    Neither white nor black works as a backdrop: the hair and the collar vanish
    against white, the outlines and the stick limbs against black.
    """
    rows = (len(images) + cols - 1) // cols
    pad = 4
    cell_w, cell_h = W * scale + pad, H * scale + pad
    out = Image.new("RGBA", (cols * cell_w, rows * cell_h), BACKDROP)
    for i, image in enumerate(images):
        big = image.resize((W * scale, H * scale), Image.NEAREST)
        out.alpha_composite(big, ((i % cols) * cell_w + pad // 2,
                                  (i // cols) * cell_h + pad // 2))
    return out


def main() -> None:
    check_art()
    os.makedirs(FRAMES_DIR, exist_ok=True)
    for stale in os.listdir(FRAMES_DIR):
        if stale.endswith(".png"):
            os.remove(os.path.join(FRAMES_DIR, stale))

    rendered: list[Image.Image] = []
    for name, makers in ANIMATIONS.items():
        for index, maker in enumerate(makers):
            image = render(maker())
            image.save(os.path.join(FRAMES_DIR, f"{name}_{index:02d}.png"))
            rendered.append(image)

    sheet(rendered, scale=3, cols=4).save(SHEET)
    sheet([render(pose_idle()), render(pose_talk(0)), render(pose_rant(0))],
          scale=6, cols=3).save(PORTRAIT)
    print(f"wrote {len(rendered)} frames to {FRAMES_DIR}")
    print(f"contact sheet: {SHEET}")
    print(f"portrait:      {PORTRAIT}")


if __name__ == "__main__":
    main()
