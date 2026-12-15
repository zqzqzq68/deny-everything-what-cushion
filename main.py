#!/usr/bin/env python3
"""Deny Everything: a golden retriever, one exploded sofa cushion, zero remorse.

Pure-stdlib raster cartoon. Draws at 2x and box-downsamples to 1024x1024,
then writes a PNG to /output/entry.png (override with ENTRY_PNG for local runs).
Deterministic: every scattered fluff puff comes from a fixed seed.
"""

import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024               # final size
CW, CH = W * S, H * S      # canvas size

# Palette: warm room, teal sofa, golden dog, white fluff, ink outlines.
INK = (58, 38, 28)
WALL = (246, 226, 190)
WALL_SHADE = (238, 210, 165)
FLOOR = (178, 120, 78)
FLOOR_LINE = (150, 98, 60)
SOFA = (38, 128, 128)
SOFA_DARK = (27, 96, 100)
SOFA_LIGHT = (66, 158, 152)
HOLE = (24, 52, 56)
GOLD = (232, 168, 76)
GOLD_DARK = (198, 128, 48)
GOLD_DEEP = (166, 98, 36)
CREAM = (252, 238, 205)
FLUFF = (255, 253, 248)
FLUFF_SHADE = (214, 220, 226)
PINK = (238, 150, 150)
RED = (196, 64, 54)
WHITE = (255, 255, 255)
BLACK = (30, 24, 22)

buf = bytearray(CW * CH * 3)


def put(x, y, color):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        buf[i:i + 3] = bytes(color)


def span(y, x0, x1, color):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        span(y, int(x0 * S), int(x1 * S), color)


def ellipse(cx, cy, rx, ry, color):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, int(cx - dx), int(cx + dx), color)


def polygon(points, color):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, int(nodes[i]), int(nodes[i + 1]), color)


def capsule(x0, y0, x1, y1, r, color):
    """Thick round-capped line segment."""
    x0, y0, x1, y1, r = x0 * S, y0 * S, x1 * S, y1 * S, r * S
    lo_x, hi_x = int(min(x0, x1) - r), int(max(x0, x1) + r)
    lo_y, hi_y = int(min(y0, y1) - r), int(max(y0, y1) + r)
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy or 1.0
    for y in range(lo_y, hi_y + 1):
        for x in range(lo_x, hi_x + 1):
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / length2))
            px, py = x0 + t * dx, y0 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= r * r:
                put(x, y, color)


def polyline(points, r, color, close=False):
    pts = list(points) + ([points[0]] if close else [])
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, color)


def ellipse_outline(cx, cy, rx, ry, r, color, a0=0.0, a1=2 * math.pi):
    steps = max(24, int((a1 - a0) * max(rx, ry) / 6))
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, r, color)


def rounded_rect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, color)


def puff(cx, cy, r, rng):
    """One cloud of cushion stuffing: shaded rim, bright core, ink flecks."""
    blobs = [(0, 0, 1.0), (-0.55, 0.18, 0.62), (0.55, 0.15, 0.66),
              (-0.28, -0.34, 0.58), (0.3, -0.3, 0.6), (0, 0.34, 0.62)]
    for ox, oy, k in blobs:
        ellipse(cx + ox * r, cy + oy * r + r * 0.10, r * k, r * k * 0.82,
                FLUFF_SHADE)
    for ox, oy, k in blobs:
        ellipse(cx + ox * r, cy + oy * r, r * k * 0.92, r * k * 0.74, FLUFF)
    for _ in range(3):
        fx = cx + rng.uniform(-0.6, 0.6) * r
        fy = cy + rng.uniform(-0.4, 0.4) * r
        capsule(fx, fy, fx + rng.uniform(6, 14), fy + rng.uniform(-3, 3),
                1.6, FLUFF_SHADE)


FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "?": ["01110", "10001", "00001", "00010", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def text(cx, cy, s, scale, color):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    rect(x + col * scale, cy + row * scale,
                         x + (col + 1) * scale, cy + (row + 1) * scale,
                         color)
        x += 6 * scale


def draw_room(rng):
    rect(0, 0, W, 800, WALL)
    rect(0, 800, W, H, FLOOR)
    for i in range(6):
        capsule(0, 836 + i * 34, W, 828 + i * 34, 2, FLOOR_LINE)
    rect(0, 788, W, 802, WALL_SHADE)
    # Crooked picture frame, knocked askew by the blast.
    frame = [(96, 118), (300, 92), (318, 262), (112, 288)]
    polygon(frame, INK)
    inner = [(118, 136), (286, 114), (300, 248), (130, 270)]
    polygon(inner, (188, 216, 228))
    ellipse(212, 196, 52, 34, GOLD)          # the portrait dog, unimpressed
    ellipse(212, 182, 30, 24, GOLD)
    ellipse(196, 176, 5, 6, BLACK)
    ellipse(228, 176, 5, 6, BLACK)
    capsule(198, 202, 226, 202, 3, INK)
    # Wall clock stopped at the moment of the incident.
    ellipse(452, 138, 56, 56, WHITE)
    ellipse_outline(452, 138, 56, 56, 6, INK)
    capsule(452, 138, 452, 100, 5, INK)
    capsule(452, 138, 482, 154, 5, INK)
    ellipse(452, 138, 7, 7, RED)


def draw_sofa(rng):
    # Backrest and arms.
    rounded_rect(120, 356, 904, 716, 56, SOFA_DARK)
    rounded_rect(140, 372, 884, 700, 48, SOFA)
    for x in (300, 512, 724):                # back cushion seams
        capsule(x, 396, x, 640, 4, SOFA_DARK)
    rounded_rect(84, 520, 226, 806, 48, SOFA_DARK)    # left arm
    rounded_rect(798, 520, 940, 806, 48, SOFA_DARK)   # right arm
    rounded_rect(104, 540, 210, 786, 38, SOFA)
    rounded_rect(814, 540, 920, 786, 38, SOFA)
    # Seat base.
    rounded_rect(196, 660, 828, 824, 30, SOFA_DARK)
    # Left seat cushion: intact, smug about it.
    rounded_rect(216, 628, 500, 726, 26, SOFA_LIGHT)
    polyline([(216, 654), (500, 654)], 3, SOFA_DARK)
    # Right seat cushion: the crime scene. Torn shell, dark hollow, flaps.
    rounded_rect(524, 628, 808, 726, 26, SOFA_LIGHT)
    hole = [(580, 664), (640, 640), (716, 648), (762, 682), (736, 716),
            (652, 724), (592, 706)]
    polygon(hole, HOLE)
    flaps = [[(580, 664), (640, 640), (606, 612)],
             [(716, 648), (762, 682), (792, 640)],
             [(736, 716), (652, 724), (700, 756)],
             [(592, 706), (580, 664), (548, 700)]]
    for flap in flaps:
        polygon(flap, SOFA)
        polyline(flap, 3, INK, close=True)
    # Burst lines radiating from the hole.
    for ang in (-2.6, -2.0, -1.2, -0.5, 0.15, 2.9):
        x0 = 668 + 118 * math.cos(ang)
        y0 = 682 + 62 * math.sin(ang)
        x1 = 668 + 168 * math.cos(ang)
        y1 = 682 + 96 * math.sin(ang)
        capsule(x0, y0, x1, y1, 4, INK)
    # Sofa feet.
    rect(150, 824, 186, 862, INK)
    rect(838, 824, 874, 862, INK)


def draw_dog(rng):
    cx = 512
    # Tail sweeping out to the right, fluff riding on it.
    polyline([(596, 742), (690, 756), (762, 724), (796, 668)], 30, GOLD_DARK)
    polyline([(596, 736), (690, 748), (756, 716), (788, 668)], 20, GOLD)
    puff(788, 656, 30, rng)
    # Hind legs splayed, paws up like he owns the place (he does).
    ellipse(382, 764, 92, 52, GOLD_DARK)
    ellipse(642, 764, 92, 52, GOLD_DARK)
    ellipse(352, 792, 58, 30, GOLD)
    ellipse(672, 792, 58, 30, GOLD)
    for px in (330, 356, 382, 646, 672, 698):
        capsule(px, 778, px, 798, 3, GOLD_DEEP)
    # Body: a proud pear, planted dead centre of the wreckage.
    polygon([(cx - 128, 786), (cx - 142, 612), (cx - 96, 500),
             (cx + 96, 500), (cx + 142, 612), (cx + 128, 786)], GOLD)
    ellipse(cx, 700, 132, 104, GOLD)
    ellipse(cx, 560, 118, 92, GOLD)
    # Cream chest bib.
    polygon([(cx - 62, 786), (cx - 74, 620), (cx - 40, 528),
             (cx + 40, 528), (cx + 74, 620), (cx + 62, 786)], CREAM)
    # Front legs ramrod straight, paws together: a statue of innocence.
    rounded_rect(cx - 84, 648, cx - 16, 806, 30, GOLD)
    rounded_rect(cx + 16, 648, cx + 84, 806, 30, GOLD)
    ellipse(cx - 50, 806, 46, 24, CREAM)
    ellipse(cx + 50, 806, 46, 24, CREAM)
    for px in (cx - 66, cx - 42, cx + 42, cx + 66):
        capsule(px, 794, px, 814, 3, GOLD_DEEP)
    capsule(cx, 664, cx, 790, 4, GOLD_DEEP)
    # Ears: long, floppy, darker, faintly dusted with evidence.
    ellipse(cx - 138, 408, 52, 108, GOLD_DEEP)
    ellipse(cx + 138, 408, 52, 108, GOLD_DEEP)
    ellipse(cx - 132, 420, 34, 84, GOLD_DARK)
    ellipse(cx + 132, 420, 34, 84, GOLD_DARK)
    # Head held high.
    ellipse(cx, 392, 148, 132, GOLD)
    ellipse(cx, 330, 118, 84, GOLD)
    # Cheek fluff of his own, plus one incriminating tuft on top.
    ellipse(cx - 116, 452, 52, 44, GOLD)
    ellipse(cx + 116, 452, 52, 44, GOLD)
    puff(cx + 26, 238, 34, rng)
    # Muzzle.
    ellipse(cx, 462, 84, 62, CREAM)
    ellipse(cx, 430, 40, 28, BLACK)          # nose
    ellipse(cx - 13, 420, 12, 8, (96, 84, 80))
    capsule(cx, 456, cx, 478, 5, INK)
    # The mouth: one flat, unbothered line, ticked up at one corner.
    capsule(cx - 44, 492, cx + 34, 492, 6, INK)
    capsule(cx + 34, 492, cx + 52, 480, 6, INK)
    # Eyes sliding sideways toward the hole. Brows up: who, me?
    for ex in (cx - 62, cx + 62):
        ellipse(ex, 382, 27, 31, WHITE)
        ellipse(ex + 13, 390, 13, 16, BLACK)   # pupils parked far right
        ellipse(ex + 17, 383, 4, 5, WHITE)
        # Heavy lids: the calm of a dog who has rehearsed this.
        polygon([(ex - 28, 346), (ex + 28, 346), (ex + 28, 366),
                 (ex - 28, 374)], GOLD)
        capsule(ex - 27, 373, ex + 27, 365, 5, GOLD_DEEP)
    capsule(cx - 92, 330, cx - 36, 318, 8, GOLD_DEEP)
    capsule(cx + 36, 318, cx + 92, 330, 8, GOLD_DEEP)
    # A single puff stuck to his cheek. He has not noticed. Or has he.
    puff(cx - 122, 486, 26, rng)
    # Collar with a tag, because he is a good boy with paperwork.
    polyline([(cx - 92, 516), (cx - 40, 540), (cx + 40, 540), (cx + 92, 516)],
             13, RED)
    ellipse(cx, 552, 17, 17, (244, 196, 64))
    ellipse_outline(cx, 552, 17, 17, 3, GOLD_DEEP)


def draw_fluff_field(rng):
    # The great drift he is sitting in, spilling over the seat edge.
    for x, y, r in [(292, 724, 50), (396, 752, 54), (512, 770, 56),
                    (628, 752, 54), (736, 730, 48), (356, 690, 40),
                    (512, 724, 46)]:
        puff(x, y, r, rng)
    # Floor drifts and scattered singles.
    for x, y, r in [(196, 908, 62), (360, 946, 54), (560, 922, 68),
                    (760, 948, 56), (884, 902, 60), (112, 972, 48),
                    (940, 976, 50), (462, 978, 44)]:
        puff(x, y, r, rng)
    for _ in range(46):
        x = rng.uniform(60, 964)
        y = rng.uniform(560, 990)
        if 360 < x < 664 and y < 800:
            continue
        puff(x, y, rng.uniform(10, 26), rng)
    # Still airborne.
    for _ in range(26):
        x = rng.uniform(70, 954)
        y = rng.uniform(90, 540)
        if 330 < x < 694 and 200 < y < 540:
            continue
        puff(x, y, rng.uniform(9, 22), rng)


def draw_aftermath(rng):
    """Evidence that must stay readable on top of the fluff: the torn
    cushion shell to his left (our right) and his prim front paws."""
    hole = [(668, 648), (724, 630), (786, 648), (806, 690), (772, 722),
            (700, 724), (664, 694)]
    polygon(hole, HOLE)
    for flap in ([(668, 648), (724, 630), (694, 598)],
                 [(786, 648), (806, 690), (840, 646)],
                 [(772, 722), (700, 724), (744, 758)]):
        polygon(flap, SOFA_LIGHT)
        polyline(flap, 3, INK, close=True)
    puff(724, 682, 34, rng)                  # stuffing still escaping
    puff(664, 716, 26, rng)
    for ang in (-0.9, -0.35, 0.25):
        capsule(736 + 96 * math.cos(ang), 678 + 58 * math.sin(ang),
                736 + 140 * math.cos(ang), 678 + 86 * math.sin(ang), 4, INK)
    # Front paws placed neatly on top of the drift. Not a care in the world.
    ellipse(462, 800, 48, 25, CREAM)
    ellipse(562, 800, 48, 25, CREAM)
    ellipse_outline(462, 800, 48, 25, 3, GOLD_DEEP, 0.15 * math.pi,
                    0.85 * math.pi)
    ellipse_outline(562, 800, 48, 25, 3, GOLD_DEEP, 0.15 * math.pi,
                    0.85 * math.pi)
    for px in (446, 470, 546, 570):
        capsule(px, 788, px, 808, 3, GOLD_DEEP)


def draw_bubble():
    # Speech bubble, top right, tail pointing at the accused.
    rounded_rect(612, 52, 972, 212, 44, WHITE)
    polygon([(668, 204), (724, 204), (640, 284)], WHITE)
    polyline([(668, 204), (640, 284), (724, 204)], 6, INK)
    for x0, y0, x1, y1 in [(656, 52, 928, 52), (972, 96, 972, 168),
                           (928, 212, 740, 212), (612, 168, 612, 96)]:
        capsule(x0, y0, x1, y1, 6, INK)
    for cx, cy, a0, a1 in [(656, 96, math.pi, 1.5 * math.pi),
                           (928, 96, 1.5 * math.pi, 2 * math.pi),
                           (928, 168, 0, 0.5 * math.pi),
                           (656, 168, 0.5 * math.pi, math.pi)]:
        ellipse_outline(cx, cy, 44, 44, 6, INK, a0, a1)
    text(792, 70, "WHAT", 9, INK)
    text(792, 140, "CUSHION?", 7, INK)


def render():
    rng = random.Random(20261215)
    draw_room(rng)
    draw_sofa(rng)
    # Fluff behind the dog first, so he sits IN it, not on it.
    for x, y, r in [(330, 648, 52), (694, 648, 52), (452, 622, 44),
                    (572, 622, 44)]:
        puff(x, y, r, rng)
    draw_dog(rng)
    draw_fluff_field(rng)
    draw_aftermath(rng)
    draw_bubble()
    return downsample()


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        base = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = base + 3 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) // 4
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] +
                          buf[i1 + 4]) // 4
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] +
                          buf[i1 + 5]) // 4
    return bytes(out)


def write_png(path, pixels):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + pixels[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    path = os.environ.get("ENTRY_PNG", "/output/entry.png")
    write_png(path, render())


if __name__ == "__main__":
    main()
