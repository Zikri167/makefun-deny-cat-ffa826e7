#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

One-frame cartoon drawn from scratch with a tiny supersampling rasterizer
(stdlib only). A ginger cat sprawled across a giant foreground keyboard,
caught mid-denial: one paw still slamming the keys, the other raised in a
"stop, not me" gesture, while the screen behind shows the paw-typed
gibberish already marked SENT!
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas ---
SS = 2                      # supersample factor for anti-aliasing
OUT = 1024
W = OUT * SS
H = OUT * SS
px = bytearray(W * H * 3)


def _row_span(y, x0, x1, rgb):
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x1 <= x0:
        return
    i = (y * W + x0) * 3
    px[i:i + (x1 - x0) * 3] = bytes(rgb) * (x1 - x0)


def rect(x, y, w, h, rgb):
    x0, x1 = int(x * SS), int((x + w) * SS)
    for yy in range(int(y * SS), int((y + h) * SS)):
        _row_span(yy, x0, x1, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = int(cy - ry), int(cy + ry) + 1
    for yy in range(y0, y1):
        t = (yy + 0.5 - cy) / ry
        if -1.0 <= t <= 1.0:
            dx = rx * math.sqrt(1.0 - t * t)
            _row_span(yy, int(cx - dx), int(cx + dx) + 1, rgb)


def poly(points, rgb):
    """Scanline polygon fill; points in output-pixel coordinates."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)) + 1)
    n = len(pts)
    for yy in range(y0, y1 + 1):
        yc = yy + 0.5
        hits = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                hits.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            _row_span(yy, int(hits[i]), int(hits[i + 1]) + 1, rgb)


def line(x1, y1, x2, y2, width, rgb):
    """Thick segment with round caps."""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], rgb)
    ellipse(x1, y1, width / 2, width / 2, rgb)
    ellipse(x2, y2, width / 2, width / 2, rgb)


def polyline(points, width, rgb):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        line(x1, y1, x2, y2, width, rgb)


def rrect(x, y, w, h, r, rgb):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for k in range(7):
            a = math.radians(a0 + k * 15)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(pts, rgb)


def outlined_ellipse(cx, cy, rx, ry, fill, ink, ow=7):
    ellipse(cx, cy, rx + ow, ry + ow, ink)
    ellipse(cx, cy, rx, ry, fill)


def outlined_poly(points, fill, ink, ow=7):
    poly(points, fill)
    polyline(points + [points[0]], ow, ink)


def outlined_rrect(x, y, w, h, r, fill, ink, ow=7):
    rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, ink)
    rrect(x, y, w, h, r, fill)


# ------------------------------------------------------------------ text ---
# Stroke glyphs on a 0..10 grid (y grows downward), drawn as thick polylines.
GLYPHS = {
    "A": [[(0, 10), (5, 0), (10, 10)], [(2.2, 6.6), (7.8, 6.6)]],
    "B": [[(1, 0), (1, 10)], [(1, 0), (6, 0), (8.6, 2.5), (6, 5), (1, 5)],
          [(6, 5), (9, 7.5), (6, 10), (1, 10)]],
    "C": [[(9, 2), (5, 0), (1.6, 3), (1.6, 7), (5, 10), (9, 8)]],
    "D": [[(1, 0), (1, 10)], [(1, 0), (5.5, 0), (9, 3.5), (9, 6.5),
                               (5.5, 10), (1, 10)]],
    "E": [[(9, 0), (1, 0), (1, 10), (9, 10)], [(1, 5), (7, 5)]],
    "F": [[(9, 0), (1, 0), (1, 10)], [(1, 5), (7, 5)]],
    "G": [[(9, 2.5), (5, 0), (1.6, 3), (1.6, 7), (5, 10), (9, 8.5),
           (9, 5.5), (6, 5.5)]],
    "H": [[(1, 0), (1, 10)], [(9, 0), (9, 10)], [(1, 5), (9, 5)]],
    "I": [[(5, 0), (5, 10)], [(2, 0), (8, 0)], [(2, 10), (8, 10)]],
    "J": [[(8, 0), (8, 8), (5, 10), (2, 8)]],
    "K": [[(1, 0), (1, 10)], [(9, 0), (1.6, 5.6)], [(3.2, 4.4), (9, 10)]],
    "L": [[(1, 0), (1, 10), (9, 10)]],
    "M": [[(0, 10), (0, 0), (5, 6), (10, 0), (10, 10)]],
    "N": [[(1, 10), (1, 0), (9, 10), (9, 0)]],
    "O": [[(5, 0), (8.6, 1.6), (10, 5), (8.6, 8.4), (5, 10), (1.4, 8.4),
           (0, 5), (1.4, 1.6), (5, 0)]],
    "P": [[(1, 10), (1, 0), (6.5, 0), (9, 2.5), (6.5, 5), (1, 5)]],
    "Q": [[(5, 0), (8.6, 1.6), (10, 5), (8.6, 8.4), (5, 10), (1.4, 8.4),
           (0, 5), (1.4, 1.6), (5, 0)], [(6, 7), (10, 10.6)]],
    "R": [[(1, 10), (1, 0), (6.5, 0), (9, 2.5), (6.5, 5), (1, 5)],
          [(5, 5), (9, 10)]],
    "S": [[(8.6, 2), (5, 0), (1.6, 2.6), (5, 5), (8.6, 7.4), (5, 10),
           (1.6, 8)]],
    "T": [[(0, 0), (10, 0)], [(5, 0), (5, 10)]],
    "U": [[(1, 0), (1, 7), (5, 10), (9, 7), (9, 0)]],
    "V": [[(0, 0), (5, 10), (10, 0)]],
    "W": [[(0, 0), (2.5, 10), (5, 3), (7.5, 10), (10, 0)]],
    "X": [[(0, 0), (10, 10)], [(10, 0), (0, 10)]],
    "Y": [[(0, 0), (5, 5), (10, 0)], [(5, 5), (5, 10)]],
    "Z": [[(0, 0), (10, 0), (0, 10), (10, 10)]],
    "!": [[(5, 0), (5, 6.8)]],
}


def text(s, cx, cy, size, rgb, weight=None, tracking=0.78):
    """Centered stroke text; size = cap height in output pixels."""
    if weight is None:
        weight = size * 0.16
    adv = size * tracking
    x = cx - adv * (len(s) - 1) / 2
    for ch in s:
        if ch != " ":
            for stroke in GLYPHS[ch]:
                pts = [(x + (gx - 5) / 10 * size * 0.82,
                        cy + (gy - 5) / 10 * size) for gx, gy in stroke]
                polyline(pts, weight, rgb)
            if ch == "!":
                ellipse(x, cy + size * 0.44, weight * 0.62, weight * 0.62, rgb)
        x += adv


# --------------------------------------------------------------- palette ---
INK = (16, 34, 44)
BG_TOP = (10, 52, 66)
BG_BOT = (7, 34, 46)
GLOW = (17, 84, 102)
CREAM = (252, 240, 214)
SCREEN = (253, 243, 218)
TEAL_TXT = (10, 92, 104)
RED = (228, 48, 56)
RED_DK = (176, 28, 40)
ORANGE = (245, 140, 32)
ORANGE_DK = (214, 104, 18)
BELLY = (253, 238, 205)
PINK = (250, 160, 178)
KB_BASE = (30, 58, 84)
KB_EDGE = (20, 42, 64)
KEY = (250, 240, 216)
KEY_SHADE = (222, 206, 172)
SWEAT = (120, 205, 245)
WHITE = (255, 255, 255)

# ------------------------------------------------------------ background ---
for yy in range(OUT):
    t = yy / OUT
    rgb = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
    rect(0, yy, OUT, 1, rgb)
ellipse(545, 560, 470, 430, GLOW)          # halo behind the cat

# ---------------------------------------------------------------- screen ---
outlined_rrect(64, 36, 896, 296, 34, SCREEN, INK, 9)
text("ASDFGH", 512, 102, 92, INK)
text("QQWWEE", 512, 196, 68, TEAL_TXT)

# -------------------------------------------------------------- keyboard ---
# Perspective slab: narrow at the top edge, bleeding off the bottom corners.
KB_TOP_Y, KB_BOT_Y = 648, 1030
KB_TOP_L, KB_TOP_R = 36, 988
KB_BOT_L, KB_BOT_R = -110, 1134


def kb_x(frac, y):
    """Keyboard x for a 0..1 column fraction at height y."""
    t = (y - KB_TOP_Y) / (KB_BOT_Y - KB_TOP_Y)
    left = KB_TOP_L + (KB_BOT_L - KB_TOP_L) * t
    right = KB_TOP_R + (KB_BOT_R - KB_TOP_R) * t
    return left + (right - left) * frac


def keycap(f0, f1, y0, y1, label=None, fill=KEY, label_rgb=INK):
    gap_f, gap_y = 0.006, 7
    pts = [(kb_x(f0 + gap_f, y0 + gap_y), y0 + gap_y),
           (kb_x(f1 - gap_f, y0 + gap_y), y0 + gap_y),
           (kb_x(f1 - gap_f, y1 - gap_y), y1 - gap_y),
           (kb_x(f0 + gap_f, y1 - gap_y), y1 - gap_y)]
    # side wall (fake thickness) then the cap face
    poly([(x, y + 9) for x, y in pts], KEY_SHADE if fill == KEY else RED_DK)
    poly(pts, fill)
    if label:
        cx = (pts[0][0] + pts[2][0]) / 2
        cy = (pts[0][1] + pts[2][1]) / 2
        ls = (y1 - y0) * (0.52 if len(label) == 1 else 0.34)
        text(label, cx, cy, ls, label_rgb, weight=ls * 0.17)


ROWS = [("QWERTYUIOP", 656, 742),
        ("ASDFGHJKL", 742, 830),
        ("ZXCVBNM", 830, 924)]
HOT = {(2, 0), (2, 1), (1, 0), (1, 1), (2, 6)}   # keys lit under paws/belly


def draw_keyboard(rows):
    poly([(KB_TOP_L, KB_TOP_Y), (KB_TOP_R, KB_TOP_Y),
          (KB_BOT_R, KB_BOT_Y), (KB_BOT_L, KB_BOT_Y)], KB_BASE)
    polyline([(KB_TOP_L, KB_TOP_Y), (KB_TOP_R, KB_TOP_Y)], 10, INK)
    for ri, (letters, y0, y1) in enumerate(rows):
        n = len(letters)
        inset = 0.03 + ri * 0.035
        for ci, ch in enumerate(letters):
            f0 = inset + (1 - 2 * inset) * ci / n
            f1 = inset + (1 - 2 * inset) * (ci + 1) / n
            if (ri, ci) in HOT:
                keycap(f0, f1, y0, y1, ch, fill=RED, label_rgb=WHITE)
            else:
                keycap(f0, f1, y0, y1, ch)


def draw_bottom_row():
    y0, y1 = 924, 1032
    # fractions inset so every label sits fully inside the frame
    keycap(0.10, 0.21, y0, y1, "CTRL")
    keycap(0.22, 0.305, y0, y1, "ALT")
    keycap(0.315, 0.685, y0, y1, "SPACE", fill=RED, label_rgb=WHITE)
    keycap(0.695, 0.78, y0, y1, "ALT")
    keycap(0.79, 0.90, y0, y1, "CTRL")


draw_keyboard(ROWS)

# No tail on the left: it read as a second arm crossing the slamming leg.
# The left side stays clean so the one foreleg and paw read instantly.

# ------------------------------------------------------------------ body ---
# Belly sprawled across the middle rows of the keyboard.
outlined_ellipse(548, 822, 262, 118, ORANGE, INK, 8)
ellipse(548, 844, 168, 88, BELLY)
# haunch stripes
for sx, sy in ((336, 788), (760, 788)):
    line(sx, sy - 26, sx + (18 if sx < 548 else -18), sy + 30, 14, ORANGE_DK)

# right hind paw kicked out over the keys
outlined_ellipse(840, 930, 94, 56, ORANGE, INK, 8)
for tx in (802, 840, 878):
    line(tx, 896, tx, 928, 9, INK)

# slamming foreleg (shoulder tucked behind the head, paw added later):
# one straight diagonal down-left onto the red keys, nothing crossing it.
line(382, 712, 222, 812, 104, INK)
line(382, 712, 222, 812, 86, ORANGE)

# ------------------------------------------------------------------ head ---
HX, HY, HRX, HRY = 548, 500, 274, 230
# ears (behind head, in front of screen)
for ex, flip in ((352, 1), (744, -1)):
    ear = [(ex - 86 * flip, HY - 150), (ex - 34 * flip, HY - 308),
           (ex + 96 * flip, HY - 196)]
    outlined_poly(ear, ORANGE, INK, 8)
    inner = [(ex - 44 * flip, HY - 178), (ex - 26 * flip, HY - 262),
             (ex + 44 * flip, HY - 196)]
    poly(inner, PINK)
outlined_ellipse(HX, HY, HRX, HRY, ORANGE, INK, 8)
# forehead stripes
for dx in (-64, 0, 64):
    line(HX + dx, HY - 238, HX + dx, HY - 188, 16, ORANGE_DK)
# cheek stripes
for sx, flip in ((HX - 252, 1), (HX + 252, -1)):
    line(sx, HY + 62, sx + 52 * flip, HY + 74, 13, ORANGE_DK)
    line(sx + 6 * flip, HY + 104, sx + 54 * flip, HY + 112, 13, ORANGE_DK)
# muzzle
ellipse(HX, HY + 118, 168, 104, BELLY)

# guilty brows: inner ends raised, classic "who, me?" slope
line(HX - 196, HY - 96, HX - 78, HY - 138, 20, INK)
line(HX + 196, HY - 96, HX + 78, HY - 138, 20, INK)

# huge innocent eyes, pupils slid up-right toward the SENT! pill
for ex in (HX - 128, HX + 128):
    outlined_ellipse(ex, HY - 6, 82, 102, WHITE, INK, 8)
    ellipse(ex + 34, HY - 40, 40, 52, INK)
    ellipse(ex + 48, HY - 62, 13, 13, WHITE)

# nose + wobbly denial mouth
poly([(HX - 24, HY + 84), (HX + 24, HY + 84), (HX, HY + 112)], RED)
line(HX, HY + 112, HX, HY + 130, 9, INK)
polyline([(HX - 58, HY + 152), (HX - 30, HY + 132), (HX, HY + 150),
          (HX + 30, HY + 132), (HX + 58, HY + 152)], 11, INK)

# whiskers
for wy, tilt in ((HY + 92, -10), (HY + 132, 8)):
    line(HX - 150, wy, HX - 318, wy + tilt, 7, WHITE)
    line(HX + 150, wy, HX + 318, wy + tilt, 7, WHITE)

# keycap stuck to the forehead
def flying_keycap(cx, cy, size, label, angle_deg):
    a = math.radians(angle_deg)
    pts = []
    for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        pts.append((cx + (dx * math.cos(a) - dy * math.sin(a)) * size / 2,
                    cy + (dx * math.sin(a) + dy * math.cos(a)) * size / 2))
    outlined_poly(pts, KEY, INK, 7)
    # letter rotated with the cap
    for stroke in GLYPHS[label]:
        sp = []
        for gx, gy in stroke:
            lx, ly = (gx - 5) / 10 * size * 0.62, (gy - 5) / 10 * size * 0.78
            sp.append((cx + lx * math.cos(a) - ly * math.sin(a),
                       cy + lx * math.sin(a) + ly * math.cos(a)))
        polyline(sp, size * 0.11, RED)


flying_keycap(HX - 176, HY - 172, 90, "K", -14)

# sweat drop flying off the right cheek
drop = [(HX + 272, HY - 110), (HX + 306, HY - 34), (HX + 292, HY + 14),
        (HX + 254, HY + 20), (HX + 238, HY - 24)]
outlined_poly(drop, SWEAT, INK, 7)
ellipse(HX + 264, HY - 12, 9, 15, WHITE)

# ------------------------------------------------- raised "stop" paw (R) ---
# Arm reaching up-right, pad facing the viewer: "stop — not me!"
line(766, 768, 884, 664, 96, INK)
line(766, 768, 884, 664, 78, ORANGE)
outlined_ellipse(902, 626, 84, 88, ORANGE, INK, 8)
ellipse(902, 652, 40, 32, PINK)                       # main pad
for bx, by in ((852, 588), (890, 570), (928, 570), (956, 596)):
    ellipse(bx, by, 17, 21, PINK)                     # toe beans
# motion ticks around the raised paw
for x1, y1, x2, y2 in ((902, 512, 902, 468), (992, 548, 1012, 508)):
    line(x1, y1, x2, y2, 12, WHITE)

# ------------------------------------------- bottom row in front of belly -
draw_bottom_row()

# ------------------------------------------- slamming paw (L) on the keys -
# Big oval paw flat on the red A/S/Z keys, same read as the hind paw.
outlined_ellipse(202, 842, 104, 60, ORANGE, INK, 8)
for tx in (160, 202, 244):
    line(tx, 804, tx, 840, 10, INK)
# impact ticks + keycaps launched by the slam, clear of the leg and paw
for x1, y1, x2, y2 in ((92, 772, 64, 736), (202, 752, 202, 710)):
    line(x1, y1, x2, y2, 12, RED)
flying_keycap(116, 608, 62, "!", -18)
flying_keycap(952, 812, 64, "K", 20)

# ------------------------------------------------------- speech + SENT! ----
# NOT ME! bubble, fully inside the frame, tail pointing at the head.
outlined_rrect(24, 372, 246, 172, 44, WHITE, INK, 8)
poly([(244, 462), (322, 504), (244, 522)], WHITE)
polyline([(244, 462), (322, 504)], 8, INK)
polyline([(322, 504), (244, 522)], 8, INK)
text("NOT", 143, 430, 62, INK)
text("ME!", 143, 500, 62, RED)

# SENT! pill overlapping the screen's lower-right corner.
outlined_rrect(688, 284, 308, 86, 43, RED, INK, 8)
text("SENT!", 842, 328, 60, WHITE)

# ---------------------------------------------------------------- output ---
def downsample():
    rows = []
    for y in range(OUT):
        row = bytearray(OUT * 3)
        base0 = (2 * y) * W * 3
        base1 = (2 * y + 1) * W * 3
        for x in range(OUT):
            i0 = base0 + 6 * x
            i1 = base1 + 6 * x
            o = 3 * x
            row[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            row[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            row[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
        rows.append(b"\x00" + bytes(row))
    return b"".join(rows)


def write_png(path, raw, width, height):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    raw = downsample()
    for target in ("/output/entry.png", "entry.png"):
        try:
            folder = os.path.dirname(target)
            if folder:
                os.makedirs(folder, exist_ok=True)
            size = write_png(target, raw, OUT, OUT)
            print(f"wrote {target} ({size} bytes, {OUT}x{OUT})")
            return
        except OSError:
            continue
    raise SystemExit("could not write entry.png anywhere")


if __name__ == "__main__":
    main()
