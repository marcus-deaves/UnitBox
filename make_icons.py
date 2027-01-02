#!/usr/bin/env python3
"""Generate the UnitBox PWA icons with the standard library only.

Draws a dark rounded square (the app's panel colours) with a bold
"UB" in the Engineering accent blue, using a tiny 5x7 block font.
Writes icon-192.png, icon-512.png and apple-touch-icon.png (180)
into static/. Run once at build time; the PNGs are committed, so
the Pi never needs to run this.
"""

import struct
import zlib
from pathlib import Path

BG = (22, 22, 24)        # #161618 window background
FACE = (29, 29, 32)      # #1d1d20 sidebar surface
ACCENT = (10, 132, 255)  # #0a84ff Engineering accent

FONT = {
    "U": ("X...X", "X...X", "X...X", "X...X", "X...X", "X...X", ".XXX."),
    "B": ("XXXX.", "X...X", "X...X", "XXXX.", "X...X", "X...X", "XXXX."),
}


def draw(size):
    px = [[BG] * size for _ in range(size)]
    margin = size * 0.06
    radius = size * 0.20
    for y in range(size):
        for x in range(size):
            # rounded-rectangle mask for the face
            dx = max(margin - x, 0, x - (size - margin - 1))
            dy = max(margin - y, 0, y - (size - margin - 1))
            cx = min(max(x, margin + radius), size - margin - radius - 1)
            cy = min(max(y, margin + radius), size - margin - radius - 1)
            if (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2 or \
                    (margin <= x < size - margin and
                     margin <= y < size - margin and
                     (abs(x - cx) <= radius or abs(y - cy) <= radius)):
                px[y][x] = FACE
    # letters: two 5x7 glyphs + 1 gap = 11 units wide, 7 tall
    units_w, units_h = 11, 7
    cell = size * 0.62 / units_w
    x0 = (size - cell * units_w) / 2
    y0 = (size - cell * units_h) / 2
    for i, ch in enumerate("UB"):
        glyph = FONT[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] != "X":
                    continue
                gx = x0 + (i * 6 + col) * cell
                gy = y0 + row * cell
                for yy in range(int(gy), int(gy + cell + 0.99)):
                    for xx in range(int(gx), int(gx + cell + 0.99)):
                        if 0 <= xx < size and 0 <= yy < size:
                            px[yy][xx] = ACCENT
    return px


def write_png(path, px):
    size = len(px)
    raw = b""
    for row in px:
        raw += b"\x00" + b"".join(struct.pack("BBB", *p) for p in row)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    Path(path).write_bytes(png)


def main():
    static = Path(__file__).resolve().parent / "static"
    static.mkdir(exist_ok=True)
    for name, size in (("icon-512.png", 512), ("icon-192.png", 192),
                       ("apple-touch-icon.png", 180)):
        write_png(static / name, draw(size))
        print(f"wrote static/{name} ({size}x{size})")


if __name__ == "__main__":
    main()
