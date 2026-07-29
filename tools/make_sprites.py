#!/usr/bin/env python3
"""Generate the pixel-art sprite frames for the desktop pet.

The base pose is a faithful transcription of the reference pixel art: a big
round afro over a small face, arms held out wide, red kit, striped socks and
oversized black boots. Its palette is the reference's four colours exactly
(#000000 / #FD0000 / #F7DBBC / #FFFFFF), and it already carries its own black
outlines, so there is no outline pass here.

Most animation never redraws the character. Every frame is the base grid with
tagged regions (each arm, each leg) shifted by a pixel or two, which keeps the
states unmistakably the same figure. The poses that *do* need new art -- arms
raised overhead for the trophy lift and the celebration -- clear the arm
regions and stamp a drawn arm in their place, because the afro is too wide for
the outstretched arms to simply rotate up without cutting through his head.

He has a second costume. PHARAOH is a parallel grid whose opaque pixels sit
exactly where BASE's do, so REGIONS still describes it and every pose below
generates for both outfits from one definition. Frames for the costume are
written with a prefix (pharaoh_walk_00.png), and `transform` is the animation
that carries him from one to the other.

Run:  python3 tools/make_sprites.py
"""

from __future__ import annotations

import os
from PIL import Image

# --------------------------------------------------------------------------
# Palette -- sampled straight from the reference art
# --------------------------------------------------------------------------

TRANSPARENT = "."

PALETTE = {
    "K": (0x00, 0x00, 0x00, 255),  # outline, hair, beard, boots
    "R": (0xFD, 0x00, 0x00, 255),  # kit red
    "S": (0xF7, 0xDB, 0xBC, 255),  # skin
    "W": (0xFF, 0xFF, 0xFF, 255),  # eye whites, sock stripes, shirt badge
    # Props and the pharaoh costume. The footballer himself stays on the
    # reference's four colours.
    "d": (0x7C, 0x84, 0x94, 255),  # trophy silver, shadow
    "m": (0xA8, 0xAE, 0xBB, 255),  # trophy silver, midtone
    "l": (0xE8, 0xEA, 0xEE, 255),  # trophy silver, highlight
    "G": (0xF2, 0xC1, 0x30, 255),  # nemes gold, collar, sandals
    "B": (0x1B, 0x4F, 0xA8, 255),  # nemes lapis blue
}

# --------------------------------------------------------------------------
# The reference sprite, 21 wide x 26 tall.
# --------------------------------------------------------------------------

BASE = [
    ".....................",  # 0
    "........KKKKKKK......",  # 1
    "......KKKKKKKKKKK....",  # 2
    ".....KKKKKKKKKKKKK...",  # 3
    "....KKKKKKKKKKKKKKK..",  # 4
    "...KKKKKKKKKKKKKKKK..",  # 5
    "...KKKKKKSSSSSSSKKK..",  # 6   forehead
    "...KKKKKSSSWWSWSKK...",  # 7   eyes
    "...KKKKSSSWKKSKWKK...",  # 8
    "....KKKKSSWKKSKWK....",  # 9
    "......KKKSSWWSWSK....",  # 10
    "....KKKKKKKKKKKKK....",  # 11  beard
    "...KWRRKKKSSKKKRWK...",  # 12  mouth patch + shoulders
    "..KSWWRRKKKKKKRWWSK..",  # 13
    ".KSSSWKRRRRRRRRWSSSK.",  # 14  arms out, torso
    ".KSSKKKRRRRRWRKKKSSK.",  # 15  shirt badge
    ".KSSSKKRRRRRRRKKSSSK.",  # 16
    ".KSSSKKRRRRRRRKKSSSK.",  # 17
    "..KKKWKRRRRRRRKWKKK..",  # 18
    ".....KWRRRRRRRWK.....",  # 19
    "....KWRRRRKRRRRWK....",  # 20  shorts
    "...KKSSSSK.KSSSSKK...",  # 21  legs
    ".KKWRWRWK...KWRWRWKK.",  # 22  striped socks
    "KKKKKKKKK...KKKKKKKKK",  # 23  boots
    "KKKKKKKKK...KKKKKKKKK",  # 24
    ".....................",  # 25
]

# Which pixels belong to which movable limb. Everything else is the fixed
# head/torso. 'L'/'r' are the left/right arm, 'g'/'h' the left/right leg.
REGIONS = [
    ".....................",  # 0
    ".....................",  # 1
    ".....................",  # 2
    ".....................",  # 3
    ".....................",  # 4
    ".....................",  # 5
    ".....................",  # 6
    ".....................",  # 7
    ".....................",  # 8
    ".....................",  # 9
    ".....................",  # 10
    ".....................",  # 11
    "...LLLL........rrr...",  # 12
    "..LLLL.........rrrr..",  # 13
    ".LLLLLL........rrrrr.",  # 14
    ".LLLLLL.......rrrrrr.",  # 15
    ".LLLLLL.......rrrrrr.",  # 16
    ".LLLLLL.......rrrrrr.",  # 17
    "..LLLLL.......rrrrr..",  # 18
    ".....................",  # 19
    ".....................",  # 20
    "...ggggggg.hhhhhhh...",  # 21
    ".gggggggg...hhhhhhhh.",  # 22
    "ggggggggg...hhhhhhhhh",  # 23
    "ggggggggg...hhhhhhhhh",  # 24
    ".....................",  # 25
]

# The same character in a pharaoh's kit. Every outline pixel sits exactly where
# it does in BASE -- the striped nemes fills the afro's silhouette, the collar
# and kilt fill the shirt's -- so REGIONS still describes it and every pose
# written for the footballer works on this grid untouched.
PHARAOH = [
    ".....................",  # 0
    "........KKKKKKK......",  # 1
    "......KKGGGGGGGKK....",  # 2   nemes headcloth
    ".....KBGBGBGBGBGBK...",  # 3
    "....KGBGBGBGBGBGBGK..",  # 4
    "...KBGBGBGBGBGBGBGK..",  # 5
    "...KGBGBKSSSSSSSKGK..",  # 6   forehead
    "...KGBGKSSSWWSWSKK...",  # 7   eyes
    "...KGBKSSSWKKSKWKK...",  # 8
    "....KGBKSSWKKSKWK....",  # 9   lappets frame the face
    "......KGKSSWWSWSK....",  # 10
    "....KKKKKKKKKKKKK....",  # 11  beard
    "...KWGGKKKSSKKKGWK...",  # 12  gold armbands
    "..KSWWGGKKKKKKGWWSK..",  # 13
    ".KSSSWKGGGGGGGGWSSSK.",  # 14  broad collar
    ".KSSKKKWWWGWWWKKKSSK.",  # 15  linen tunic
    ".KSSSKKWWWWWWWKKSSSK.",  # 16
    ".KSSSKKWWWWWWWKKSSSK.",  # 17
    "..KKKWKGGGGGGGKWKKK..",  # 18  gold belt
    ".....KWWWWWWWWWK.....",  # 19
    "....KWWWWWKWWWWWK....",  # 20  kilt
    "...KKSSSSK.KSSSSKK...",  # 21  bare legs
    ".KKWGWGWK...KWGWGWKK.",  # 22  sandal straps
    "KGGGGGGGK...KGGGGGGGK",  # 23  sandals
    "KKKKKKKKK...KKKKKKKKK",  # 24  soles
    ".....................",  # 25
]

REF_W, REF_H = 21, 26

# Canvas: room beside his head for the trophy, side room for the ball he kicks,
# and the boots flush with the last row so the widget's bottom edge is the
# floor. OFF_Y must stay at H - 1 - 24 (the last boot row) or he floats.
# There is no deep headroom here on purpose -- he holds the cup at head height
# with one hand rather than reaching over his head, so the rows above are only
# what the sleep Zs and the ball's exit need.
W, H = 31, 34
OFF_X, OFF_Y = 5, 9

# Face landmarks in reference coordinates.
EYE_ROWS = (7, 8, 9, 10)
EYE_COLS = (10, 11, 12, 13, 14, 15)
EYE_LID_ROW = 9
EYE_LID_COLS = (10, 11, 12, 14, 15)
MOUTH = ((12, 10), (12, 11))

# Clearing an arm takes the torso's outline with it, because those outline
# pixels are tagged as part of the arm. These put the missing edge back, per
# side, so one arm can be raised while the other stays out.
TORSO_EDGE = {
    "L": ((13, 5), (14, 6), (15, 6), (16, 6), (17, 6), (18, 6)),
    "r": ((13, 15), (14, 15), (15, 14), (16, 14), (17, 14), (18, 14)),
}

# --------------------------------------------------------------------------
# Props, in canvas coordinates
# --------------------------------------------------------------------------

# The trophy: two hollow handles standing clear of the bowl and hooking into
# its neck, a bowl tapering to a narrow stem, and a stepped base. Silver, lit
# from the left. Sized to be carried in one hand -- 9x10 fits in the gap beside
# his head, where a wider one would overlap the afro. Its narrow base is what
# lets it clear the widest part of his hair.
TROPHY = [
    "dd.....dd",
    "d.d...d.d",
    "d.ddddd.d",
    "d.dlmmd.d",
    "d.dlmmd.d",
    "dddlmmddd",
    "..dlmmd..",
    "...dlmd..",
    "...dlmd..",
    "..ddddd..",
]
# Bottom-left corner of the trophy, positioned so its base meets the raised
# fist and its body sits in the clear column to the right of his head.
# Its base lands on the row above the raised fist (ARM_UP_TOP, defined below).
TROPHY_TOP = OFF_Y + 5 - len(TROPHY)
TROPHY_LEFT = 22

# A football, small enough to read at 4x4.
BALL = [
    ".KK.",
    "KWWK",
    "KWKK",
    ".KK.",
]

# A four-pointed spark for the costume change.
SPARKLE = [
    ".G.",
    "GWG",
    ".G.",
]

# Where the sparks sit on each frame of the transformation: a couple gathering,
# a swarm at the flash, then a couple trailing off. Hand-placed rather than
# random so the burst reads the same every time he changes.
SPARKLES = [
    [(22, 2), (14, 26)],
    [(18, 1), (8, 24), (28, 27)],
    [(4, 6), (12, 0), (16, 27), (26, 3), (22, 25), (8, 17)],
    [(2, 12), (10, 2), (14, 26), (24, 6), (20, 24), (30, 14)],
    [(6, 4), (16, 26), (26, 2)],
    [(12, 27), (22, 1)],
]


# One raised arm, drawn in canvas coordinates over columns 2..8. It is the same
# length as the outstretched arm it replaces -- nine rows from shoulder to fist
# -- so raising it puts the hand level with his temple, not somewhere a real
# arm could never reach. The other arm is this one mirrored, so the two match.
ARM_UP = [
    "KKKK......",  # fist, level with his temple
    "KSSK......",
    "KSSK......",
    "KSSK......",
    ".KSSK.....",
    ".KSSK.....",
    "..KSSK....",
    "..KSSK....",
    "...KSSSK..",
    "....KSSSK.",  # shoulder -- must reach TORSO_EDGE or the arm floats free
]
ARM_UP_TOP = OFF_Y + 5
ARM_UP_LEFT = 2

# --------------------------------------------------------------------------
# Grid helpers
# --------------------------------------------------------------------------


def check_art():
    """Catch a mistyped row before it turns into a baffling render."""
    for name, art in (("BASE", BASE), ("REGIONS", REGIONS), ("PHARAOH", PHARAOH)):
        assert len(art) == REF_H, f"{name}: {len(art)} rows, want {REF_H}"
        for i, row in enumerate(art):
            assert len(row) == REF_W, f"{name}[{i}]: {len(row)} cols, want {REF_W}"
    # The costumes must occupy the same pixels, or REGIONS stops describing the
    # pharaoh and his limbs come apart when a pose shifts them.
    for r in range(REF_H):
        for c in range(REF_W):
            assert (BASE[r][c] == TRANSPARENT) == (PHARAOH[r][c] == TRANSPARENT), (
                f"PHARAOH[{r}][{c}] does not match BASE's silhouette"
            )
    for name, art in (
        ("TROPHY", TROPHY), ("BALL", BALL), ("ARM_UP", ARM_UP), ("SPARKLE", SPARKLE)
    ):
        widths = {len(row) for row in art}
        assert len(widths) == 1, f"{name}: ragged rows {sorted(widths)}"
    assert OFF_Y == H - 1 - 24, "boots must sit on the last canvas row"

    # Props must fit the canvas. stamp() clips silently, so a bad offset would
    # quietly eat half the trophy instead of failing where it can be seen.
    def fits(name, art, top, left):
        assert 0 <= top and top + len(art) <= H, f"{name} off canvas vertically"
        assert 0 <= left and left + len(art[0]) <= W, f"{name} off canvas sideways"

    fits("TROPHY", TROPHY, TROPHY_TOP - 1, TROPHY_LEFT)  # -1 covers the sway
    fits("ARM_UP", ARM_UP, ARM_UP_TOP - 3, ARM_UP_LEFT)  # -3 covers the hop
    fits("ARM_UP mirrored", ARM_UP, ARM_UP_TOP - 3, W - ARM_UP_LEFT - len(ARM_UP[0]))
    for phase in SPARKLES:
        for row, col in phase:
            fits("SPARKLE", SPARKLE, row, col)
    for pos in SHOOT_BALL:
        if pos is not None:
            fits("BALL", BALL, pos[0], pos[1])


def base_grid(base=BASE):
    return [list(row) for row in base]


def shift_region(grid, tag, dx, dy):
    """Move every pixel tagged `tag` in REGIONS by (dx, dy)."""
    moving = [
        (r, c, grid[r][c])
        for r in range(REF_H)
        for c in range(REF_W)
        if REGIONS[r][c] == tag and grid[r][c] != TRANSPARENT
    ]
    for r, c, _ in moving:
        grid[r][c] = TRANSPARENT
    for r, c, ch in moving:
        nr, nc = r + dy, c + dx
        if 0 <= nr < REF_H and 0 <= nc < REF_W:
            grid[nr][nc] = ch


def clear_arm(grid, tag):
    """Erase one outstretched arm and restore the torso outline it took."""
    for r in range(REF_H):
        for c in range(REF_W):
            if REGIONS[r][c] == tag:
                grid[r][c] = TRANSPARENT
    for r, c in TORSO_EDGE[tag]:
        grid[r][c] = "K"


def clear_arms(grid):
    clear_arm(grid, "L")
    clear_arm(grid, "r")


def close_eyes(grid):
    for r in EYE_ROWS:
        for c in EYE_COLS:
            grid[r][c] = "S"
    for c in EYE_LID_COLS:
        grid[EYE_LID_ROW][c] = "K"


def open_mouth(grid):
    for r, c in MOUTH:
        grid[r][c] = "K"


def to_canvas(grid, dx=0, dy=0):
    """Blit the 21x26 reference grid onto the padded output canvas."""
    out = [[TRANSPARENT] * W for _ in range(H)]
    for r in range(REF_H):
        for c in range(REF_W):
            ch = grid[r][c]
            if ch == TRANSPARENT:
                continue
            y, x = r + OFF_Y + dy, c + OFF_X + dx
            if 0 <= y < H and 0 <= x < W:
                out[y][x] = ch
    return out


def stamp(canvas, art, top, left, mirror=False):
    """Draw a block of art onto the canvas; '.' leaves what is underneath."""
    for j, row in enumerate(art):
        if mirror:
            row = row[::-1]
        for i, ch in enumerate(row):
            if ch == TRANSPARENT:
                continue
            y, x = top + j, left + i
            if 0 <= y < H and 0 <= x < W:
                canvas[y][x] = ch


def stamp_arm_up(canvas, dy=0, right=False):
    """One raised arm. The right-hand one is the left mirrored, so they match."""
    left = W - ARM_UP_LEFT - len(ARM_UP[0]) if right else ARM_UP_LEFT
    stamp(canvas, ARM_UP, ARM_UP_TOP + dy, left, mirror=right)


def stamp_arms_up(canvas, dy=0):
    """Both hands up."""
    stamp_arm_up(canvas, dy)
    stamp_arm_up(canvas, dy, right=True)


def draw_zzz(canvas, phase):
    """Floating 'z' glyphs drifting up from beside his head."""
    small = ["WW", ".W", "W.", "WW"]
    big = ["WWW", "..W", ".W.", "W..", "WWW"]
    if phase >= 1:
        stamp(canvas, small, OFF_Y - phase, OFF_X + 19)
    if phase >= 2:
        stamp(canvas, big, OFF_Y - 6, OFF_X + 20)


def to_image(canvas):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = img.load()
    for y in range(H):
        for x in range(W):
            ch = canvas[y][x]
            if ch != TRANSPARENT:
                px[x, y] = PALETTE[ch]
    return img


# --------------------------------------------------------------------------
# Poses
#
# Every pose takes the costume grid to draw, so one definition serves both the
# footballer and the pharaoh. Nothing below knows which is which.
# --------------------------------------------------------------------------


def pose_idle(base, arm_dy=0, blink=False):
    g = base_grid(base)
    if arm_dy:
        shift_region(g, "L", 0, arm_dy)
        shift_region(g, "r", 0, arm_dy)
    if blink:
        close_eyes(g)
    return to_canvas(g)


# One stride: legs apart, pass, legs apart the other way, pass.
WALK_LEGS = [
    ((1, 0), (-1, 0)),
    ((0, -1), (0, 0)),
    ((-1, 0), (1, 0)),
    ((0, 0), (0, -1)),
]


def pose_walk(base, phase):
    g = base_grid(base)
    (lx, ly), (hx, hy) = WALK_LEGS[phase]
    shift_region(g, "g", lx, ly)
    shift_region(g, "h", hx, hy)
    # Arms swing gently against the stride.
    shift_region(g, "L", 0, -ly)
    shift_region(g, "r", 0, -hy)
    return to_canvas(g)


def pose_celebrate(base, phase):
    """Both hands in the air, hopping."""
    hop = [0, -2, -3, -2][phase]
    reach = [0, -1, -2, -1][phase]
    g = base_grid(base)
    clear_arms(g)
    close_eyes(g)
    open_mouth(g)
    canvas = to_canvas(g, dy=hop)
    stamp_arms_up(canvas, dy=hop + reach)
    return canvas


def pose_trophy(base, phase):
    """Holding the cup up in one hand, swaying with the weight of it.

    One hand, not two, and only as high as a real arm goes: the other stays
    out where it always is. Two arms overhead needed limbs half again as long
    as his own to clear the afro, which read as reaching rather than lifting.
    """
    sway = [0, -1, -1, 0][phase]
    g = base_grid(base)
    clear_arm(g, "r")
    close_eyes(g)
    open_mouth(g)
    canvas = to_canvas(g, dy=sway)
    # Trophy first, then the arm: the fist reads as gripping the base rather
    # than disappearing behind it.
    stamp(canvas, TROPHY, TROPHY_TOP + sway, TROPHY_LEFT)
    stamp_arm_up(canvas, dy=sway, right=True)
    return canvas


# Kick: plant, wind up, strike, follow through, then wheel away. The ball sits
# ahead of his leading boot and leaves the frame on the diagonal.
SHOOT_LEG = [(0, 0), (-3, 0), (5, -4), (3, -2), (0, 0), (0, 0)]
SHOOT_BALL = [(30, 25), (30, 25), (25, 26), (16, 27), (5, 27), None]


def pose_shoot(base, phase):
    g = base_grid(base)
    dx, dy = SHOOT_LEG[phase]
    shift_region(g, "h", dx, dy)
    if phase >= 4:
        clear_arms(g)
        close_eyes(g)
        open_mouth(g)
        canvas = to_canvas(g)
        stamp_arms_up(canvas, dy=-1 if phase == 5 else 0)
    else:
        # Left arm counterbalances the swinging leg.
        shift_region(g, "L", 0, -1 if dy else 0)
        canvas = to_canvas(g)
    ball = SHOOT_BALL[phase]
    if ball is not None:
        stamp(canvas, BALL, ball[0], ball[1])
    return canvas


def pose_sleep(base, phase):
    """Dozing on his feet: eyes shut, arms hanging, Zs drifting up.

    Sitting him down was tried and abandoned -- with arms this wide and boots
    this big there is no room to fold the legs without wrecking the
    silhouette, and the whole point is that he stays recognisably the same
    character in every state.
    """
    breath = [0, 0, 1, 1][phase]
    g = base_grid(base)
    # Arms hang slack against his sides.
    shift_region(g, "L", 1, 2 + breath)
    shift_region(g, "r", -1, 2 + breath)
    close_eyes(g)
    canvas = to_canvas(g)
    draw_zzz(canvas, phase)
    return canvas


def silhouette(canvas, colour="W"):
    """Flatten every opaque pixel to one colour, for the transformation flash."""
    return [[colour if ch != TRANSPARENT else ch for ch in row] for row in canvas]


def pose_transform(base, other, phase):
    """The costume change: sparkles gather, he flares white, and comes back
    dressed as the other one. `base` is who he starts as, `other` who he ends
    as, so the same function generates the change in both directions.
    """
    # Which grid is on screen, and how bright the flash is, per frame.
    grid = base if phase < 3 else other
    g = base_grid(grid)
    close_eyes(g)
    canvas = to_canvas(g)
    if phase in (2, 3):
        canvas = silhouette(canvas)
    for row, col in SPARKLES[phase]:
        stamp(canvas, SPARKLE, row, col)
    return canvas


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

COSTUMES = {"": BASE, "pharaoh": PHARAOH}


def build(base, other):
    """Every animation for one costume."""
    return {
        "idle": [
            lambda: pose_idle(base),
            lambda: pose_idle(base),
            lambda: pose_idle(base, arm_dy=-1),
            lambda: pose_idle(base, arm_dy=-1),
            lambda: pose_idle(base, blink=True),
            lambda: pose_idle(base),
        ],
        "walk": [(lambda p=p: pose_walk(base, p)) for p in range(4)],
        "sleep": [(lambda p=p: pose_sleep(base, p)) for p in range(4)],
        "celebrate": [(lambda p=p: pose_celebrate(base, p)) for p in range(4)],
        "trophy": [(lambda p=p: pose_trophy(base, p)) for p in range(4)],
        "shoot": [(lambda p=p: pose_shoot(base, p)) for p in range(6)],
        "transform": [(lambda p=p: pose_transform(base, other, p)) for p in range(6)],
    }


ANIMATIONS = {}
for _name, _grid in COSTUMES.items():
    _other = PHARAOH if _grid is BASE else BASE
    _prefix = f"{_name}_" if _name else ""
    for _anim, _makers in build(_grid, _other).items():
        ANIMATIONS[f"{_prefix}{_anim}"] = _makers


def main():
    check_art()

    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.normpath(
        os.path.join(here, os.pardir, "salahpet", "assets", "frames")
    )
    os.makedirs(out_dir, exist_ok=True)
    for old in os.listdir(out_dir):
        if old.endswith(".png"):
            os.remove(os.path.join(out_dir, old))

    frames = []
    for name, makers in ANIMATIONS.items():
        for i, make in enumerate(makers):
            img = to_image(make())
            img.save(os.path.join(out_dir, f"{name}_{i:02d}.png"))
            frames.append(img)
        print(f"wrote {len(makers):2d} {name} frames")

    scale, cols = 6, 6
    rows = (len(frames) + cols - 1) // cols
    # Dark navy, not white or grey: the ball is white and the trophy is silver,
    # and both vanish against a background anywhere near their own value.
    sheet = Image.new("RGBA", (cols * W * scale, rows * H * scale), (32, 34, 48, 255))
    for i, img in enumerate(frames):
        big = img.resize((W * scale, H * scale), Image.NEAREST)
        sheet.alpha_composite(big, ((i % cols) * W * scale, (i // cols) * H * scale))
    sheet.save(os.path.join(here, "contact_sheet.png"))
    print(f"wrote tools/contact_sheet.png ({len(frames)} frames)")


if __name__ == "__main__":
    main()
