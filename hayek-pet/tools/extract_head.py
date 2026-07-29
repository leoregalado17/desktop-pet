"""Recovers the pixel-art head from the reference image.

The reference is a photograph of a cross-stitch/bead pattern: real pixel art,
but rendered as large blocks over printed graph paper and then saved as a JPEG.
So it is not usable as-is -- every art pixel is a ~10px block with JPEG ringing
around it, sitting on a ruled background.

This script undoes that, once, and writes a true one-pixel-per-cell PNG that
`make_sprites.py` then animates. Doing it here rather than by hand is what
keeps the likeness: the face comes from the original artwork instead of from
somebody's approximation of it.

The repository does not carry the reference photograph -- it is somebody else's
artwork, of a real person. Its *output*, `hayekpet/assets/head.png`, is checked
in, so `make_sprites.py` and the build never need the original. This tool is
only re-run when the crop or the palette needs to change, and then you supply
the image yourself.

    python3 tools/extract_head.py [path/to/reference.jpg]
"""

from __future__ import annotations

import os
import sys
from collections import deque

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# Deliberately not in git; see the module docstring. Kept as the default path so
# that a local copy dropped here just works.
DEFAULT_SOURCE = os.path.join(ROOT, "assets", "reference", "hayek.jpg")
OUT = os.path.join(ROOT, "hayekpet", "assets", "head.png")

# The art grid, measured from the source rather than guessed. The printed graph
# paper rules every 31px and there are exactly three art pixels per rule, so a
# cell is 31/3. Detecting this by looking for the strongest edge period finds
# the *ruling* instead (31) and yields a 30x33 mush; the giveaway that 31 is
# wrong is that it puts the whole face in about eight cells.
CELL = 31 / 3.0
ORIGIN_X, ORIGIN_Y = 2, 1

# The head, in art-grid coordinates: hair crown at row 4, chin at 33, collar
# running to 39.
CROP = (36, 4, 63, 40)

# Below the chin the suit spreads out to both shoulders. Keep only this column
# band there, so what remains is a head, a neck and a wing collar rather than a
# head with two stumps of jacket attached.
CHIN_ROW = 28
COLLAR_COLS = (9, 21)
BOTTOM_ROW = 34

# Colour distance below which a neighbouring cell counts as more background.
# Compared against the neighbour rather than a fixed seed colour: the photo's
# backdrop is a gradient, and a fixed seed stops spreading after a few cells.
FILL_TOLERANCE = 14

PALETTE_SIZE = 10


def sample_grid(image: Image.Image) -> Image.Image:
    """Collapse each art block to one pixel, averaging its interior.

    Only the middle of each block is sampled. The edges carry both the printed
    rule lines and the JPEG ringing, and including them muddies every colour.
    """
    width, height = image.size
    pixels = image.load()
    cols = int((width - ORIGIN_X) // CELL)
    rows = int((height - ORIGIN_Y) // CELL)
    out = Image.new("RGB", (cols, rows))
    target = out.load()
    for r in range(rows):
        for c in range(cols):
            x0 = ORIGIN_X + c * CELL
            y0 = ORIGIN_Y + r * CELL
            xs = range(int(x0 + 2), max(int(x0 + CELL - 2), int(x0 + 3)))
            ys = range(int(y0 + 2), max(int(y0 + CELL - 2), int(y0 + 3)))
            block = [
                pixels[x, y] for y in ys for x in xs if x < width and y < height
            ] or [(255, 255, 255)]
            n = len(block)
            target[c, r] = tuple(sum(p[i] for p in block) // n for i in range(3))
    return out


def _distance(a: tuple[int, ...], b: tuple[int, ...]) -> float:
    return sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5


def cut_out(head: Image.Image) -> Image.Image:
    """Drop the photographic backdrop and the jacket, leaving head and collar."""
    width, height = head.size
    pixels = head.load()

    background: set[tuple[int, int]] = set()
    queue: deque[tuple[int, int]] = deque()
    for seed in (
        [(0, y) for y in range(height)]
        + [(width - 1, y) for y in range(height)]
        + [(x, 0) for x in range(width)]
    ):
        if seed not in background:
            background.add(seed)
            queue.append(seed)
    while queue:
        point = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (point[0] + dx, point[1] + dy)
            if (
                0 <= n[0] < width
                and 0 <= n[1] < height
                and n not in background
                and _distance(pixels[n], pixels[point]) < FILL_TOLERANCE
            ):
                background.add(n)
                queue.append(n)

    for y in range(CHIN_ROW, height):
        for x in range(width):
            if not (COLLAR_COLS[0] <= x <= COLLAR_COLS[1]) or y > BOTTOM_ROW:
                background.add((x, y))

    out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    target = out.load()
    for y in range(height):
        for x in range(width):
            if (x, y) not in background:
                target[x, y] = pixels[x, y] + (255,)
    return out


def quantise(head: Image.Image) -> Image.Image:
    """Flatten to a small palette, preserving alpha.

    The sampled blocks carry a smooth photographic range; reducing it makes the
    result read as pixel art rather than as a small photograph, and keeps the
    limbs we draw alongside it from looking like they belong to another image.
    """
    width, height = head.size
    opaque = Image.new("RGB", (width, height), (0, 0, 0))
    source = head.load()
    flat = opaque.load()
    for y in range(height):
        for x in range(width):
            if source[x, y][3]:
                flat[x, y] = source[x, y][:3]
    reduced = opaque.quantize(colors=PALETTE_SIZE, method=Image.MEDIANCUT).convert("RGB")
    result = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    target = result.load()
    picked = reduced.load()
    for y in range(height):
        for x in range(width):
            if source[x, y][3]:
                target[x, y] = picked[x, y] + (255,)
    return result


def trim(head: Image.Image) -> Image.Image:
    box = head.getbbox()
    return head.crop(box) if box else head


def main() -> None:
    source = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SOURCE
    if not os.path.exists(source):
        raise SystemExit(
            f"reference image not found: {source}\n"
            "The repository does not carry it. Pass a path, or drop a copy at\n"
            f"  {DEFAULT_SOURCE}\n"
            "You do not need it in order to build: hayekpet/assets/head.png is "
            "checked in."
        )
    grid = sample_grid(Image.open(source).convert("RGB"))
    head = trim(quantise(cut_out(grid.crop(CROP))))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    head.save(OUT)
    colours = {head.getpixel((x, y)) for y in range(head.height) for x in range(head.width)}
    print(f"wrote {OUT}  {head.width}x{head.height}, {len(colours) - 1} colours")


if __name__ == "__main__":
    main()
