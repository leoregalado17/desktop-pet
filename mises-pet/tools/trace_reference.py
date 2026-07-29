"""Traces the head out of the reference portrait and writes it as sprite art.

The reference is itself pixel art, upscaled and then saved as a JPEG -- so every
"pixel" in the file is really a ~6.94px block with JPEG ringing around its
edges. Recovering the original grid is therefore a real step, not a resize: we
find the artwork panel, work out how many blocks span it, and sample the centre
of each block, which is the one place the colour survives the JPEG intact.

The head is then cut out of the background, quantised to a small palette, and
written to `head_art.py` as character rows. That file is what `make_sprites.py`
imports, so the sprite generator does not need the photograph -- this tool is
only re-run when the crop or the palette needs to change.

    python3 tools/trace_reference.py [path/to/reference.jpg]
"""

from __future__ import annotations

import os
import sys
from collections import Counter

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_REF = os.path.expanduser("~/Downloads/unknown.jpg")
OUT_PY = os.path.join(HERE, "head_art.py")
OUT_PROOF = os.path.join(HERE, "traced_head.png")

# The reference's native grid, measured by `_block_size`. Kept as a constant
# because it is a property of the artwork, not of the crop.
NOMINAL_BLOCK = 6.94

# The head, in native reference pixels. Deliberately loose on the left, right
# and top -- the background cut finds the real silhouette and the result is
# auto-cropped to it. Only the bottom edge is a real decision: it is set at the
# base of the chin, because the pet is a head on stick limbs and the reference's
# neck, collar and suit are not wanted.
HEAD_BOX = (16, 0, 78, 46)  # left, top, right, bottom -- right/bottom exclusive

# How many tones the sprite gets. Eight is what the face quantises to before it
# starts to band: enough for the dome, the shading under the cheekbones and the
# mustache to stay separate.
TONES = 8

# Letters run darkest to lightest, which is what lets the hand-drawn body art in
# make_sprites.py use the same alphabet as the traced head.
LETTERS = "KDMTSLGW"

TRANSPARENT = "."


def load_native(path: str) -> Image.Image:
    """Recover the artwork at its original pixel resolution."""
    src = Image.open(path).convert("RGB")
    width, height = src.size
    px = src.load()

    border = px[10, 10]

    def is_border(colour, tol=30):
        return sum(abs(a - b) for a, b in zip(colour, border)) < tol

    mid_x, mid_y = width // 2, height // 2
    left = next(x for x in range(width) if not is_border(px[x, mid_y]))
    right = next(x for x in range(width - 1, -1, -1) if not is_border(px[x, mid_y]))
    top = next(y for y in range(height) if not is_border(px[mid_x, y]))
    bottom = next(y for y in range(height - 1, -1, -1) if not is_border(px[mid_x, y]))

    panel_w, panel_h = right - left + 1, bottom - top + 1
    cols = round(panel_w / NOMINAL_BLOCK)
    rows = round(panel_h / NOMINAL_BLOCK)
    cell_w, cell_h = panel_w / cols, panel_h / rows

    out = Image.new("RGB", (cols, rows))
    op = out.load()
    for r in range(rows):
        for c in range(cols):
            x = int(left + (c + 0.5) * cell_w)
            y = int(top + (r + 0.5) * cell_h)
            op[c, r] = px[x, y]
    return out


def cut_background(image: Image.Image) -> Image.Image:
    """Flood the panel background away from the edges, leaving the figure.

    Run on the whole panel rather than on the head crop: the panel's edges are
    reliably background, whereas a tight crop's corners may be hair or suit.

    A colour-distance threshold alone would eat into the hair, which sits close
    to the background in tone where it is in shadow. Flooding inwards from the
    border instead means only background actually *connected* to the edge is
    removed, so an enclosed shadow inside the hair survives.
    """
    width, height = image.size
    px = image.convert("RGBA")
    data = px.load()

    corners = [data[0, 0], data[width - 1, 0]]
    background = Counter(corners).most_common(1)[0][0][:3]

    def near_background(colour, tol=52):
        return sum(abs(a - b) for a, b in zip(colour[:3], background)) < tol

    stack = []
    for x in range(width):
        stack.extend([(x, 0), (x, height - 1)])
    for y in range(height):
        stack.extend([(0, y), (width - 1, y)])

    seen = set()
    while stack:
        x, y = stack.pop()
        if (x, y) in seen or not (0 <= x < width and 0 <= y < height):
            continue
        seen.add((x, y))
        if not near_background(data[x, y]):
            continue
        data[x, y] = (0, 0, 0, 0)
        stack.extend([(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)])

    return px


def quantise(head: Image.Image, tones: int) -> tuple[list[tuple[int, int, int]], list[str]]:
    """Reduce to `tones` colours and return the palette plus character rows."""
    width, height = head.size
    data = head.load()

    opaque = [
        data[x, y][:3]
        for y in range(height)
        for x in range(width)
        if data[x, y][3] > 0
    ]

    # Median-cut over just the head, so none of the palette is spent on the
    # background we already removed.
    sample = Image.new("RGB", (len(opaque), 1))
    sample.putdata(opaque)
    reduced = sample.quantize(colors=tones, method=Image.Quantize.MEDIANCUT)
    raw = reduced.getpalette()[: tones * 3]
    palette = [tuple(raw[i * 3 : i * 3 + 3]) for i in range(tones)]

    # Darkest first, so LETTERS reads as a brightness ramp.
    palette.sort(key=lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])

    def nearest(colour: tuple[int, int, int]) -> str:
        best = min(
            range(len(palette)),
            key=lambda i: sum((a - b) ** 2 for a, b in zip(colour, palette[i])),
        )
        return LETTERS[best]

    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            pixel = data[x, y]
            row.append(TRANSPARENT if pixel[3] == 0 else nearest(pixel[:3]))
        rows.append("".join(row))
    return palette, rows


def write_module(palette, rows) -> None:
    width = len(rows[0])
    lines = [
        '"""Mises\'s head, traced from the reference portrait.',
        "",
        "Generated by tools/trace_reference.py -- do not edit by hand. The palette",
        "runs darkest to lightest so the hand-drawn body art in make_sprites.py can",
        "share the same alphabet.",
        '"""',
        "",
        f"HEAD_W, HEAD_H = {width}, {len(rows)}",
        "",
        "HEAD_PALETTE = {",
    ]
    for letter, colour in zip(LETTERS, palette):
        lines.append(f'    "{letter}": ({colour[0]:#04x}, {colour[1]:#04x}, {colour[2]:#04x}, 255),')
    lines.append("}")
    lines.append("")
    lines.append("HEAD = [")
    for index, row in enumerate(rows):
        lines.append(f'    "{row}",  # {index}')
    lines.append("]")
    lines.append("")
    with open(OUT_PY, "w") as handle:
        handle.write("\n".join(lines))


def render(palette, rows, scale: int = 10) -> Image.Image:
    """Draw the quantised art back out, so the proof shows what was written.

    Compositing the pre-quantisation crop would prove the crop and nothing else;
    the whole question is whether the face survives eight tones.
    """
    width, height = len(rows[0]), len(rows)
    image = Image.new("RGBA", (width, height), (96, 92, 86, 255))
    data = image.load()
    lookup = dict(zip(LETTERS, palette))
    for y, row in enumerate(rows):
        for x, letter in enumerate(row):
            if letter != TRANSPARENT:
                data[x, y] = lookup[letter] + (255,)
    return image.resize((width * scale, height * scale), Image.NEAREST)


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_REF
    if not os.path.exists(path):
        raise SystemExit(f"no reference image at {path}")

    native = load_native(path)
    print(f"native artwork: {native.width}x{native.height}")

    # Cut first, crop second: the flood needs the panel's own edges to start
    # from. Then tighten to whatever silhouette survived.
    cut = cut_background(native)
    head = cut.crop(HEAD_BOX)
    box = head.getbbox()
    if box is None:
        raise SystemExit("the background cut removed everything -- check HEAD_BOX")
    head = head.crop(box)
    print(f"head: {head.width}x{head.height}  (tightened by {box})")

    palette, rows = quantise(head, TONES)
    write_module(palette, rows)
    render(palette, rows).save(OUT_PROOF)

    print("palette (dark to light):")
    for letter, colour in zip(LETTERS, palette):
        print(f"    {letter} {colour}")
    print(f"wrote {OUT_PY}")
    print(f"proof  {OUT_PROOF}")


if __name__ == "__main__":
    main()
