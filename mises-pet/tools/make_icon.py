#!/usr/bin/env python3
"""Build assets/AppIcon.icns from the idle sprite.

Composes the character over a warm dark rounded-square plate at 1024x1024 (the
sprite itself scaled with nearest-neighbour so it stays pixel-crisp), writes the
.iconset, then hands it to macOS `iconutil`.

Run:  python3 tools/make_icon.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw

BASE = 1024
CORNER = 185  # matches the macOS squircle closely enough at this size
# Warm near-black, to sit under a sepia sprite rather than fight it.
BG_TOP = (0x3A, 0x35, 0x2F)
BG_BOTTOM = (0x1C, 0x19, 0x16)
ICON_SIZES = [16, 32, 128, 256, 512]


def build_master(sprite_path: str) -> Image.Image:
    plate = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))

    gradient = Image.new("RGBA", (1, BASE))
    for y in range(BASE):
        t = y / (BASE - 1)
        gradient.putpixel(
            (0, y),
            tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM)) + (255,),
        )
    gradient = gradient.resize((BASE, BASE))

    mask = Image.new("L", (BASE, BASE), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, BASE - 1, BASE - 1], CORNER, fill=255)
    plate.paste(gradient, (0, 0), mask)

    sprite = Image.open(sprite_path).convert("RGBA")
    # Crop to the head. At icon sizes the stick limbs are a few stray pixels and
    # the face is the whole point, so the icon is a portrait rather than the
    # full sprite.
    box = sprite.getbbox()
    head = sprite.crop((box[0], box[1], box[2], box[1] + int((box[3] - box[1]) * 0.66)))

    scale = int(BASE * 0.78) // max(head.width, head.height)
    big = head.resize((head.width * scale, head.height * scale), Image.NEAREST)
    plate.alpha_composite(big, ((BASE - big.width) // 2, (BASE - big.height) // 2))
    return plate


def main() -> int:
    if not shutil.which("iconutil"):
        print("error: iconutil not found (macOS only)", file=sys.stderr)
        return 1

    root = os.path.normpath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir)
    )
    sprite_path = os.path.join(root, "misespet", "assets", "frames", "idle_00.png")
    if not os.path.exists(sprite_path):
        print("error: run tools/make_sprites.py first", file=sys.stderr)
        return 1

    out_dir = os.path.join(root, "assets")
    os.makedirs(out_dir, exist_ok=True)
    iconset = os.path.join(out_dir, "AppIcon.iconset")
    shutil.rmtree(iconset, ignore_errors=True)
    os.makedirs(iconset)

    master = build_master(sprite_path)
    for size in ICON_SIZES:
        for factor, suffix in ((1, ""), (2, "@2x")):
            px = size * factor
            master.resize((px, px), Image.LANCZOS).save(
                os.path.join(iconset, f"icon_{size}x{size}{suffix}.png")
            )

    icns = os.path.join(out_dir, "AppIcon.icns")
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", icns], check=True)
    shutil.rmtree(iconset, ignore_errors=True)
    print(f"wrote {os.path.relpath(icns, root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
