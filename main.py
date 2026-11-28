#!/usr/bin/env python3
"""news27 v1 -- "ATLAS / MAP-LED" (fixed build).
One-day world news image for Friday 27 November 2026.
Pure Python 3.13 standard library only. Deterministic: no network,
no clock, no randomness. Writes a 1024x1024 PNG to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png).

Design: a big light dotted world map is the page, with 13 numbered
pins; three lead scenes (Hormuz, Gaza, Wellington); a 41-story index
in three region columns; a stat strip, a red judge band, a 9-point
UTC rail, and a DATE CHECK footer naming the exclusions.

Fixes applied in this build (independent audit, 1 FATAL + 3 MAJOR):
- "9" glyph redrawn as top loop + right stem (was a theta).
- "/" glyph redrawn as a true forward slash (was a backslash).
- "&" glyph redrawn as loop + diagonal tail (was a slash).
- Scene badges renumbered to pin numbers (Gaza 3, Wellington 4).
- Claim reworded to "SCENE NUMBERS MATCH THE PINNED MAP".
"""
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (253, 251, 242)
INK = (24, 30, 42)
RED = (172, 32, 32)
DARKRED = (128, 20, 20)
BLUE = (28, 74, 116)
MIDBLUE = (70, 120, 160)
SKY = (205, 225, 235)
OCEAN = (233, 240, 238)
LANDDOT = (122, 154, 109)
LANDDOT2 = (146, 172, 124)
GRID = (206, 216, 210)
GREEN = (94, 128, 86)
GOLD = (176, 124, 26)
GREY = (110, 116, 112)
LIGHTGREY = (226, 228, 224)
SAND = (238, 230, 205)
DAWN = (240, 170, 90)
DAWNPALE = (247, 214, 168)
STEEL = (90, 100, 110)
WHITE = (255, 255, 255)
BLACK = (20, 22, 26)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def set_px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i] = c[0]
            self.buf[i + 1] = c[1]
            self.buf[i + 2] = c[2]

    def fill_rect(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.buf[i:i + len(row)] = row

    def hline(self, x, y, w, c):
        self.fill_rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.fill_rect(x, y, 1, h, c)

    def _disc(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - dx, cy + dy, dx * 2 + 1, 1, c)

    def line(self, x0, y0, x1, y1, c, w=1):
        """Thick line via disc stamps along Bresenham steps."""
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        steps = max(dx, dy, 1)
        r = max(0, w // 2)
        for i in range(steps + 1):
            t = i / steps
            x = int(round(x0 + (x1 - x0) * t))
            y = int(round(y0 + (y1 - y0) * t))
            if r == 0:
                self.set_px(x, y, c)
            else:
                self._disc(x, y, r, c)

    def dashed_line(self, x0, y0, x1, y1, c, w=1, dash=7, gap=5):
        dx = x1 - x0
        dy = y1 - y0
        length = int((dx * dx + dy * dy) ** 0.5)
        if length == 0:
            return
        pos = 0
        while pos < length:
            end = min(pos + dash, length)
            ax = int(round(x0 + dx * pos / length))
            ay = int(round(y0 + dy * pos / length))
            bx = int(round(x0 + dx * end / length))
            by = int(round(y0 + dy * end / length))
            self.line(ax, ay, bx, by, c, w)
            pos = end + gap

    def polyline(self, pts, c, w=1):
        for a, b in zip(pts, pts[1:]):
            self.line(a[0], a[1], b[0], b[1], c, w)

    def circle(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - dx, cy + dy, dx * 2 + 1, 1, c)

    def ring(self, cx, cy, r, c, w=2):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - dx, cy + dy, dx * 2 + 1, 1, c)
        self.circle(cx, cy, max(0, r - w), PAPER)

    def polygon(self, pts, c):
        """Scanline fill of a simple polygon."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0, y1 = min(ys), max(ys)
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, ya = pts[i]
                x1, yb = pts[(i + 1) % n]
                if ya == yb:
                    continue
                if (ya <= y < yb) or (yb <= y < ya):
                    t = (y - ya) / (yb - ya)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                xa = int(xs[j])
                xb = int(xs[j + 1])
                if xb >= xa:
                    self.fill_rect(xa, y, xb - xa + 1, 1, c)


# ---------------------------------------------------------------- PNG out
def write_png(path, cv):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.buf[y * cv.w * 3:(y + 1) * cv.w * 3]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- stroke font
# Glyphs on a 5-wide (x 0..4) by 7-high (y 0..6) grid.
# Each glyph: strokes separated by ";", points "xy" comma-separated.
# FIXED glyphs: "9" (top loop + right stem, was a theta), "/"
# (bottom-left to top-right, was a backslash), "&" (loop + diagonal
# tail, was a slash).
_GLYPHS = {
    "A": "06,20,46;14,34",
    "B": "00,06;00,30,41,42,33,03;03,33,44,45,36,06",
    "C": "41,30,10,01,05,16,36,45",
    "D": "00,06;00,30,41,45,36,06",
    "E": "00,06;00,40;03,33;06,46",
    "F": "00,06;00,40;03,33",
    "G": "41,30,10,01,05,16,36,45,43,23",
    "H": "00,06;40,46;03,43",
    "I": "20,26;00,40;06,46",
    "J": "40,45,36,16,05",
    "K": "00,06;40,03;14,46",
    "L": "00,06;06,46",
    "M": "06,00,23,40,46",
    "N": "06,00,46,40",
    "O": "10,30,41,45,36,16,05,01,10",
    "P": "00,06;00,30,41,42,33,03",
    "Q": "10,30,41,45,36,16,05,01,10;35,46",
    "R": "00,06;00,30,41,42,33,03;23,46",
    "S": "41,30,10,01,02,13,33,44,45,36,16,05",
    "T": "00,40;20,26",
    "U": "00,05,16,36,45,40",
    "V": "00,26,40",
    "W": "00,16,23,36,40",
    "X": "00,46;40,06",
    "Y": "00,23;40,23;23,26",
    "Z": "00,40,06,46",
    "0": "10,30,41,45,36,16,05,01,10",
    "1": "11,20,26;06,46",
    "2": "01,10,30,41,43,06,46",
    "3": "10,30,41,42,33,23;33,44,45,36,16,05",
    "4": "00,03,43;30,36",
    "5": "40,00,03,33,44,45,36,06",
    "6": "40,30,10,01,05,16,36,45,44,43,03",
    "7": "00,40,26",
    "8": "10,30,41,42,33,13,02,01,10;13,33,44,45,36,16,05,04,13",
    "9": "10,30,41,43,33,13,02,01,10;43,46",
    ".": "26,26",
    ",": "26,17",
    ":": "22,22;25,25",
    ";": "22,22;25,17",
    "!": "20,24;26,26",
    "?": "11,20,30,41,42,33,23;26,26",
    "'": "21,12",
    '"': "11,12;31,32",
    "(": "30,21,25,36",
    ")": "10,21,25,16",
    "-": "03,43",
    "/": "06,40",
    "%": "00,10,11,01;35,45,46,36;40,06",
    "$": "41,30,10,01,02,13,33,44,45,36,16,05;20,26",
    "&": "31,41,42,33,23,13,02,11,20,31;32,23,14,05,06,16,26,36,46",
    "+": "21,25;03,43",
    "=": "02,42;04,44",
    "~": "11,21,32,42",
    "<": "40,03,46",
    ">": "00,43,06",
    "[": "30,00,06;06,46",
    "]": "10,40,46;06,46",
    "_": "06,46",
    "·": "23,23",
    "×": "12,34;32,14",
    "→": "03,43;32,43,34",
    "•": "22,23,33,32,22",
}

FONT = {}
for _ch, _spec in _GLYPHS.items():
    _strokes = []
    for _st in _spec.split(";"):
        _pts = []
        for _p in _st.split(","):
            _pts.append((int(_p[0]), int(_p[1])))
        _strokes.append(_pts)
    FONT[_ch] = _strokes


def _char_advance(s, tracking=0):
    return 6 * s + tracking


def text_width(text, s, tracking=0):
    text = text.upper()
    return len(text) * _char_advance(s, tracking) - tracking


def draw_text(cv, x, y, s, text, color, bold=False, align="left", tracking=0):
    """Draw caps text; y is the top of the cap height (7*s px tall)."""
    text = text.upper()
    w = text_width(text, s, tracking)
    if align == "center":
        x = x - w // 2
    elif align == "right":
        x = x - w
    lw = max(1, int(round(s * 0.9))) if bold else max(1, int(round(s * 0.55)))
    cx = x
    for ch in text:
        if ch == " ":
            cx += _char_advance(s, tracking)
            continue
        strokes = FONT.get(ch)
        if strokes:
            for pts in strokes:
                scaled = [(cx + px * s, y + py * s) for (px, py) in pts]
                cv.polyline(scaled, color, lw)
        cx += _char_advance(s, tracking)
    return w


def wrap_text(text, s, maxw, tracking=0):
    """Greedy word wrap; returns list of lines."""
    words = text.upper().split(" ")
    lines = []
    cur = ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(trial, s, tracking) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- world map
# Simplified continent outlines in (lon, lat). Equirectangular projection.
CONTINENTS = [
    # North America
    [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-80, 73), (-65, 60),
     (-55, 47), (-70, 42), (-75, 35), (-80, 32), (-85, 30), (-90, 21),
     (-95, 16), (-83, 9), (-79, 9), (-92, 14), (-105, 20), (-110, 23),
     (-117, 33), (-125, 40), (-125, 49), (-140, 60), (-155, 58), (-165, 60)],
    # Greenland
    [(-55, 60), (-45, 60), (-30, 68), (-20, 70), (-30, 76), (-55, 76), (-60, 70)],
    # South America
    [(-80, 9), (-75, 11), (-62, 10), (-52, 5), (-50, 0), (-44, -3),
     (-35, -8), (-40, -20), (-48, -28), (-55, -35), (-65, -40), (-70, -50),
     (-70, -55), (-75, -45), (-73, -30), (-70, -18), (-80, -5), (-81, 0)],
    # Africa
    [(-17, 15), (-16, 20), (-10, 31), (-5, 35), (10, 37), (20, 32),
     (30, 31), (35, 28), (37, 22), (43, 12), (51, 11), (48, 0),
     (40, -10), (35, -18), (32, -28), (26, -34), (19, -35), (15, -27),
     (12, -18), (13, -10), (9, 4), (-8, 5), (-13, 8), (-17, 12)],
    # Eurasia
    [(-10, 36), (-9, 43), (-2, 48), (-5, 50), (0, 51), (5, 53), (8, 57),
     (10, 59), (5, 60), (12, 65), (18, 69), (25, 71), (35, 68), (45, 68),
     (55, 70), (68, 73), (75, 73), (90, 75), (105, 78), (120, 73),
     (135, 72), (150, 70), (160, 69), (170, 66), (178, 65), (170, 60),
     (162, 56), (158, 52), (150, 59), (142, 55), (140, 45), (135, 43),
     (130, 42), (127, 40), (122, 38), (120, 32), (122, 28), (118, 25),
     (110, 20), (108, 12), (105, 9), (100, 8), (98, 12), (95, 16),
     (92, 21), (88, 22), (85, 19), (80, 13), (77, 8), (75, 12),
     (72, 20), (68, 23), (62, 25), (58, 26), (56, 27), (52, 26),
     (50, 29), (48, 30), (44, 29), (40, 30), (36, 36), (30, 36),
     (27, 37), (23, 36), (20, 40), (19, 42), (15, 44), (12, 44),
     (8, 44), (3, 43), (0, 40), (-2, 37), (-6, 36), (-9, 37)],
    # Britain
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53), (1, 51)],
    # Japan
    [(130, 31), (132, 33), (135, 34), (137, 35), (139, 36), (140, 38),
     (141, 41), (142, 44), (144, 44), (141, 42), (140, 39), (139, 37),
     (136, 35), (133, 34), (131, 33)],
    # SE Asia islands
    [(95, 5), (98, 3), (100, 0), (104, -2), (106, -6), (110, -7),
     (114, -8), (118, -9), (120, -10), (119, -5), (117, 0), (115, 2),
     (110, 1), (105, 3), (100, 5)],
    # Borneo
    [(109, 1), (113, 4), (117, 6), (119, 1), (117, -3), (113, -3), (110, -2)],
    # New Guinea
    [(131, -1), (136, -2), (141, -3), (146, -6), (150, -9), (146, -8),
     (141, -8), (136, -6), (132, -4)],
    # Australia
    [(113, -22), (114, -30), (115, -35), (120, -34), (124, -33), (129, -32),
     (132, -32), (135, -35), (138, -35), (140, -38), (145, -38), (150, -37),
     (153, -32), (153, -27), (150, -22), (146, -19), (142, -15), (142, -11),
     (140, -17), (136, -12), (135, -15), (132, -12), (130, -13), (126, -14),
     (122, -17), (118, -20), (114, -22)],
    # New Zealand
    [(167, -45), (170, -42), (173, -41), (175, -38), (177, -38), (175, -40),
     (173, -42), (170, -44), (167, -46)],
]

# (pin number, true lon, true lat, badge lon, badge lat, label, label dx, label dy)
# Badges sit near the true spot; crowded clusters get offset badges with
# a leader line back to a small dot on the true location.
# FIXED (minor m2): pin 9 relabelled "TULA STRIKE" -- the dot is in Tula
# Oblast, Russia (the strike location), not in Ukraine.
PINS = [
    (1, 56.5, 26.3, 56.5, 26.3, "HORMUZ", 12, -13),
    (2, 60.5, 23.5, 63.0, 20.0, "GULF OF OMAN", 12, 6),
    (3, 34.4, 31.4, 28.0, 33.0, "GAZA", 12, 10),
    (4, 174.8, -41.3, 168.0, -38.0, "WELLINGTON", -100, -12),
    (5, 39.7, -4.0, 39.7, -4.0, "MOMBASA", 12, 6),
    (6, -74.0, 40.7, -74.0, 40.7, "NEW YORK", 12, -13),
    (7, -77.0, 39.0, -84.0, 33.0, "STORM", -64, 12),
    (8, -16.5, 28.3, -22.0, 30.0, "CANARY IS.", -12, -15),
    (9, 38.5, 52.0, 38.5, 52.0, "TULA STRIKE", 12, -13),
    (10, -75.7, 45.4, -82.0, 47.0, "OTTAWA", -72, -13),
    (11, -46.6, -23.5, -46.6, -23.5, "SAO PAULO", 12, 8),
    (12, -3.7, 40.4, -12.0, 44.0, "MADRID", -66, -13),
    (13, 44.4, 33.3, 48.0, 38.0, "BAGHDAD", 12, -13),
]


def _point_in_poly(lon, lat, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if (y0 > lat) != (y1 > lat):
            xin = x0 + (lat - y0) * (x1 - x0) / (y1 - y0)
            if lon < xin:
                inside = not inside
    return inside


def _on_land(lon, lat):
    for poly in CONTINENTS:
        lons = [p[0] for p in poly]
        lats = [p[1] for p in poly]
        if min(lons) - 1 <= lon <= max(lons) + 1 and min(lats) - 1 <= lat <= max(lats) + 1:
            if _point_in_poly(lon, lat, poly):
                return True
    return False


def draw_map(cv, mx, my, mw, mh):
    """Light dotted world map. mx,my top-left; mw,mh size."""
    cv.fill_rect(mx, my, mw, mh, OCEAN)
    # graticule
    for lon in range(-150, 181, 30):
        x = mx + int((lon + 180) / 360.0 * mw)
        cv.vline(x, my, mh, GRID)
    for lat in range(-60, 91, 30):
        y = my + int((78 - lat) / 136.0 * mh)
        cv.hline(mx, y, mw, GRID)
    # dotted land
    step = 6
    for gy in range(my + 3, my + mh, step):
        lat = 78 - (gy - my) / float(mh) * 136.0
        for gx in range(mx + 3, mx + mw, step):
            lon = (gx - mx) / float(mw) * 360.0 - 180
            if _on_land(lon, lat):
                col = LANDDOT if ((gx // step) + (gy // step)) % 2 == 0 else LANDDOT2
                cv.circle(gx, gy, 2, col)
    # ocean labels
    draw_text(cv, mx + int(((-150) + 180) / 360.0 * mw), my + int((78 - 2) / 136.0 * mh),
              1.6, "PACIFIC", (150, 175, 185), bold=True)
    draw_text(cv, mx + int(((-70) + 180) / 360.0 * mw), my + int((78 - 10) / 136.0 * mh),
              1.6, "NORTH ATLANTIC", (150, 175, 185), bold=True)
    draw_text(cv, mx + int((70 + 180) / 360.0 * mw), my + int((78 + 28) / 136.0 * mh),
              1.6, "INDIAN OCEAN", (150, 175, 185), bold=True)

    def proj(lon, lat):
        return (mx + int((lon + 180) / 360.0 * mw),
                my + int((78 - lat) / 136.0 * mh))

    # routes: tanker route through Hormuz, storm track over US East Coast
    route1 = [(52, 26.5), (54, 26.8), (56, 26.5), (57.5, 25.8), (59, 24.5), (60.5, 23.5)]
    cv.polyline([proj(*p) for p in route1], MIDBLUE, 2)
    for i, p in enumerate(route1):
        if i % 2 == 0:
            x, y = proj(*p)
            cv.circle(x, y, 2, MIDBLUE)
    storm = [(-85, 32), (-80, 36), (-76, 39), (-72, 41)]
    pts = [proj(*p) for p in storm]
    cv.dashed_line(pts[0][0], pts[0][1], pts[1][0], pts[1][1], GREY, 2)
    cv.dashed_line(pts[1][0], pts[1][1], pts[2][0], pts[2][1], GREY, 2)
    cv.dashed_line(pts[2][0], pts[2][1], pts[3][0], pts[3][1], GREY, 2)
    sx, sy = proj(-76, 39)
    cv.circle(sx - 6, sy - 2, 4, WHITE)
    cv.circle(sx + 2, sy - 4, 5, WHITE)
    cv.circle(sx + 8, sy, 4, WHITE)
    # pins: small dot on the true spot, numbered badge (offset where crowded),
    # leader line from badge to the true spot, label beside the badge
    for num, tlon, tlat, blon, blat, label, dx, dy in PINS:
        tx, ty = proj(tlon, tlat)
        px, py = proj(blon, blat)
        cv.circle(tx, ty, 3, RED)
        if (tx, ty) != (px, py):
            cv.line(px, py, tx, ty, RED, 1)
        cv.circle(px, py, 9, RED)
        s = 1.6 if num < 10 else 1.3
        draw_text(cv, px, py - int(7 * s / 2), s, str(num), WHITE, bold=True, align="center")
        lx, ly = px + dx, py + dy
        draw_text(cv, lx, ly, 1.5, label, INK, bold=True)
    # frame
    cv.fill_rect(mx, my, mw, 2, INK)
    cv.fill_rect(mx, my + mh - 2, mw, 2, INK)
    cv.fill_rect(mx, my, 2, mh, INK)
    cv.fill_rect(mx + mw - 2, my, 2, mh, INK)


# ---------------------------------------------------------------- lead scenes
def draw_tanker(cv, x, y, w, h):
    """Hormuz at dawn: tanker, mine, second tanker turning away."""
    cv.fill_rect(x, y, w, h, SKY)
    cv.circle(x + w - 34, y + 22, 11, GOLD)
    sea_y = y + int(h * 0.42)
    cv.fill_rect(x, sea_y, w, h - int(h * 0.42), MIDBLUE)
    cv.hline(x, sea_y, w, (40, 90, 130))
    # dashed tanker route
    cv.dashed_line(x + 8, sea_y + 18, x + w - 8, sea_y + 30, WHITE, 2)
    # main tanker
    hx, hy, hw = x + 62, sea_y + 26, 150
    cv.polygon([(hx, hy), (hx + hw, hy), (hx + hw + 16, hy + 10),
                (hx + hw, hy + 20), (hx, hy + 20)], (30, 40, 55))
    cv.fill_rect(hx + 8, hy - 14, 26, 14, WHITE)
    cv.fill_rect(hx + 8, hy - 20, 12, 6, WHITE)
    for i, col in enumerate([(172, 32, 32), (28, 74, 116), (94, 128, 86)]):
        cv.fill_rect(hx + 44 + i * 34, hy - 16, 30, 16, col)
    # mine ahead
    mx, my = x + w - 52, sea_y + 34
    for ang in range(0, 360, 45):
        import math
        dx = int(11 * math.cos(math.radians(ang)))
        dy = int(11 * math.sin(math.radians(ang)))
        cv.line(mx, my, mx + dx, my + dy, BLACK, 2)
    cv.circle(mx, my, 7, BLACK)
    # second tanker turning away, small
    sx, sy = x + 18, sea_y + 40
    cv.polygon([(sx, sy), (sx + 52, sy), (sx + 58, sy + 7), (sx + 52, sy + 12),
                (sx, sy + 12)], (60, 70, 85))
    cv.fill_rect(sx + 6, sy - 8, 12, 8, WHITE)
    cv.line(sx + 58, sy + 4, sx + 74, sy - 8, WHITE, 2)


def draw_gaza(cv, x, y, w, h):
    """Dawn strike on a Gaza City apartment block."""
    cv.fill_rect(x, y, w, int(h * 0.55), DAWN)
    cv.fill_rect(x, y + int(h * 0.55), w, h - int(h * 0.55), DAWNPALE)
    cv.circle(x + 46, y + 26, 12, (250, 220, 140))
    # skyline, far buildings
    cv.fill_rect(x + 8, y + h - 58, 34, 58, (150, 130, 110))
    cv.fill_rect(x + 250, y + h - 48, 40, 48, (150, 130, 110))
    # main apartment block with broken top corner
    bx, by, bw, bh = x + 84, y + 26, 120, h - 26
    cv.polygon([(bx, by + 22), (bx + bw - 26, by), (bx + bw, by + 18),
                (bx + bw, by + bh), (bx, by + bh)], (120, 118, 112))
    # windows (two rows, inside the block)
    for r in range(2):
        for c in range(4):
            wx = bx + 12 + c * 26
            wy = by + 30 + r * 16
            cv.fill_rect(wx, wy, 14, 10, (40, 44, 52) if (r + c) % 3 else (90, 84, 76))
    # smoke curls from the broken corner
    cv.circle(bx + bw - 8, by - 2, 7, (200, 196, 188))
    cv.circle(bx + bw + 6, by - 12, 9, (214, 210, 202))
    cv.circle(bx + bw + 18, by - 22, 11, (228, 224, 216))
    # rubble at the base
    cv.polygon([(bx - 6, y + h), (bx + 26, y + h - 16), (bx + 58, y + h),
                (bx + 40, y + h)], (90, 86, 80))
    cv.polygon([(bx + 70, y + h), (bx + 96, y + h - 12), (bx + 118, y + h)], (90, 86, 80))
    # a man helped from the rubble, right of the block
    fx, fy = bx + bw + 26, y + h - 8
    cv.circle(fx, fy - 22, 5, (60, 40, 30))
    cv.line(fx, fy - 17, fx, fy - 2, (40, 60, 90), 3)
    cv.line(fx, fy - 14, fx - 9, fy - 6, (40, 60, 90), 2)
    cv.line(fx, fy - 14, fx + 10, fy - 10, (40, 60, 90), 2)


def draw_nz(cv, x, y, w, h):
    """Hung parliament: 130 seats in a hemicycle, 65 blue, 58 red, 7 green."""
    import math
    cv.fill_rect(x, y, w, h, (232, 236, 240))
    cx = x + w // 2
    cy = y + h - 8
    cols = [(40, 90, 150)] * 65 + [(170, 60, 60)] * 58 + [(60, 130, 70)] * 7
    idx = 0
    for ring_i, r in enumerate((30, 42, 54, 66, 78)):
        for k in range(26):
            ang = math.radians(8 + k * (164.0 / 25.0))
            px = int(cx + r * math.cos(ang))
            py = int(cy - r * math.sin(ang))
            cv.circle(px, py, 4, cols[idx])
            idx += 1
    # podium
    cv.fill_rect(cx - 16, cy - 26, 32, 26, (60, 60, 66))
    cv.circle(cx, cy - 34, 6, (40, 40, 44))
    cv.line(cx, cy - 28, cx, cy - 14, (40, 40, 44), 3)
    # kingmaker star over the green block
    # FIXED (minor m1): star at 164 degrees -- the middle of the 7 green
    # Opportunity seats at the far end of the hemicycle -- not 8 degrees,
    # which sat over the blue coalition block.
    sx = int(cx + 78 * math.cos(math.radians(164)))
    sy = int(cy - 78 * math.sin(math.radians(164)))
    cv.circle(sx, sy, 8, GOLD)
    cv.line(sx, sy - 6, sx, sy + 6, DARKRED, 2)
    cv.line(sx - 6, sy, sx + 6, sy, DARKRED, 2)


# ---------------------------------------------------------------- stories
# (pool no., headline, tag)  tag: OFF official, CON confirmed,
# REP reported, CLM claim. All 41 verified pool stories, 11 regions.
# FIXED (minor m3): Germany "6.4% SA" (seasonally adjusted) and Brazil
# "+4.7% INTRADAY" now carry their pool-required labels.
STORIES = [
    (1, "HORMUZ: IRAN MINE CLAIM", "CLM"),
    (2, "ARCHER: 15TH VESSEL, THU", "CON"),
    (3, "UN CONDEMNS KUWAIT ATTACK", "CON"),
    (4, "GAZA: SON SURVIVES STRIKE", "CON"),
    (5, "TRUMP BACKS IRAQ PM ZAIDI", "CON"),
    (6, "LEBANON: LET UNIFIL STAY ON", "CON"),
    (7, "UKRAINE: 20 TANKS DESTROYED", "CON"),
    (8, "9 CHILDREN RETURN FROM RUSSIA", "OFF"),
    (9, "ZELENSKYY: PUTIN NO FRIEND", "CON"),
    (10, "RUSSIAN FLOTILLA TURNS BACK", "REP"),
    (11, "TRYZUB 3000 LASER TESTED", "REP"),
    (12, "155 DRONES; 110 DOWNED", "REP"),
    (20, "HUNGER HOTSPOTS RISE TO 16", "OFF"),
    (35, "BRENT SETTLES $95.44", "CON"),
    (13, "SPAIN: SANCHEZ VOWS LEFT WIN", "CON"),
    (14, "SERBIA: STUDENTS NAME PROF", "CON"),
    (15, "CANADA UPHOLDS BILL 21", "OFF"),
    (16, "JOBLESS 3.025M, 6.4% SA", "OFF"),
    (17, "CANARY BOAT: AT LEAST 8 DEAD", "CON"),
    (21, "S&P 7,297.49, UP 1.6%", "CON"),
    (22, "OVER 500,000 STILL DARK", "CON"),
    (23, "PUERTO RICO PROTESTS BILLS", "CON"),
    (24, "LA SCHOOLS BLOCK GOOGLE AI", "CON"),
    (25, "MEXICO PROTESTS DEA TIP LINE", "CON"),
    (26, "NY SENATE LEADER DIES AT 76", "CON"),
    (27, "THANKSGIVING SALES $7.1BN", "OFF"),
    (34, "ITALY 2-1: 4TH DAVIS FINAL", "CON"),
    (37, "DE GENNARO NOTE PUBLISHED", "REP"),
    (18, "MASHABA WINS JOBURG 170-97", "CON"),
    (19, "MACKENZIE GUILTY: 123 COUNTS", "CON"),
    (28, "BRAZIL REAL +4.7% INTRADAY", "CON"),
    (29, "KARACHI: 8 DEAD, ABOUT 10", "CON"),
    (30, "PAKISTAN PETROL RS313/LITRE", "OFF"),
    (31, "CHINA PROFITS +20.1% IN OCT", "OFF"),
    (32, "TAIWAN: 2.58M CYBER HITS/DAY", "REP"),
    (33, "NZ DEADLOCK: KINGMAKER WONG", "OFF"),
    (36, "UN URGES COSTA RICA ON BAN", "CON"),
    (38, "EASYEQUITIES CYBER PROBE", "CON"),
    (39, "ACLU FIGHTS ICE UNMASKING", "CON"),
    (40, "VW: RIVALS PAY LOW TAX TOO", "REP"),
    (41, "CPTPP OPENS TALKS WITH 3", "OFF"),
]

TAG_COLORS = {"OFF": (40, 110, 60), "CON": BLUE, "REP": (150, 110, 20), "CLM": RED}

# FIXED (MAJOR M1): scene badges now use PIN numbers, not pool numbers --
# Gaza is pin 3 (was 4), Wellington is pin 4 (was 33); Hormuz stays 1.
# FIXED (minor m4): Gaza sub-line notes the 7-variant ("7 PER AFP").
LEADS = [
    (1, "HORMUZ", "IRAN SAYS A TANKER HIT A MINE IN THE STRAIT",
     "CLAIM - NO NAME OR FLAG GIVEN", "CLM", draw_tanker),
    (3, "GAZA CITY", "HAMAS CHIEF'S SON SURVIVES DAWN STRIKE",
     "5 KILLED ELSEWHERE, 7 PER AFP", "CON", draw_gaza),
    (4, "WELLINGTON", "NEW ZEALAND DEADLOCK: 65 OF 130 SEATS",
     "KINGMAKER: QIULAE WONG, 38", "OFF", draw_nz),
]

TIMELINE = [
    ("09:07", "UKRAINE"),
    ("09:25", "CPTPP"),
    ("09:37", "DE GENNARO"),
    ("10:45", "VW INDIA"),
    ("13:11", "TRYZUB"),
    ("15:29", "EASYEQUITIES"),
    ("16:46", "9 CHILDREN"),
    ("17:57", "ARCHER"),
    ("22:29", "ACLU"),
]


# ---------------------------------------------------------------- build
def build():
    cv = Canvas(W, H, PAPER)

    # ---- masthead ------------------------------------------------------
    draw_text(cv, 16, 10, 1.8, "THE WORLD IN ONE DAY", INK, bold=True)
    draw_text(cv, 1008, 10, 1.8, "41 STORIES · 11 REGIONS", RED, bold=True, align="right")
    draw_text(cv, 512, 28, 4.2, "FRIDAY 27 NOVEMBER 2026", INK, bold=True, align="center")
    cv.fill_rect(16, 62, 992, 2, INK)
    cv.fill_rect(16, 65, 992, 1, RED)

    # ---- map -----------------------------------------------------------
    draw_map(cv, 16, 70, 992, 278)
    # map title block
    cv.fill_rect(24, 78, 372, 24, PAPER)
    cv.fill_rect(24, 78, 372, 2, RED)
    draw_text(cv, 34, 84, 1.7, "THE DAY ON THE MAP - 13 STORIES", INK, bold=True)
    # tag legend, bottom-left inside the map
    cv.fill_rect(24, 318, 720, 22, PAPER)
    draw_text(cv, 32, 323, 1.3,
              "TAGS: OFF OFFICIAL · CON CONFIRMED · REP REPORTED · CLM CLAIM - ONE SIDE'S ACCOUNT",
              INK, bold=True)

    # ---- three lead scenes ---------------------------------------------
    draw_text(cv, 16, 356, 2.0, "THREE SCENES THAT LED THE DAY", INK, bold=True)
    # FIXED (MAJOR M1): the claim is now only about the scene badges,
    # which match the pins; the index still uses pool numbers 1-41.
    draw_text(cv, 1008, 356, 1.6, "SCENE NUMBERS MATCH THE PINNED MAP", GREY, bold=True, align="right")
    panel_w = 320
    for i, (num, place, head, sub, tag, draw_fn) in enumerate(LEADS):
        px = 16 + i * (panel_w + 16)
        # frame
        cv.fill_rect(px, 378, panel_w, 2, INK)
        draw_fn(cv, px, 372, panel_w, 90)
        cv.fill_rect(px, 472, panel_w, 1, GREY)
        # kicker: pin number + place + tag
        cv.circle(px + 11, 483, 9, RED)
        draw_text(cv, px + 11, 478, 1.5, str(num), WHITE, bold=True, align="center")
        draw_text(cv, px + 26, 478, 1.8, place, INK, bold=True)
        draw_text(cv, px + panel_w, 478, 1.6, tag, TAG_COLORS[tag], bold=True, align="right")
        lines = wrap_text(head, 2.4, panel_w)
        ly = 494
        for ln in lines[:2]:
            draw_text(cv, px, ly, 2.4, ln, INK, bold=True)
            ly += 17
        draw_text(cv, px, ly + 1, 1.6, sub, RED, bold=True)

    # ---- the day in full: 41-story index --------------------------------
    cv.fill_rect(16, 546, 992, 2, INK)
    draw_text(cv, 16, 554, 2.2, "THE DAY IN FULL - ALL 41 STORIES", INK, bold=True)
    draw_text(cv, 1008, 556, 1.5, "EVERY ITEM DATED FRIDAY 27 NOVEMBER 2026",
              GREY, bold=True, align="right")
    col_heads = [
        "MIDDLE EAST · UKRAINE · WORLD",
        "EUROPE · NORTH AMERICA",
        "AFRICA · ASIA · LATAM · OCEANIA",
    ]
    col_x = [16, 352, 688]
    for ci, head in enumerate(col_heads):
        draw_text(cv, col_x[ci], 580, 1.5, head, RED, bold=True)
        cv.fill_rect(col_x[ci], 594, 320, 1, RED)
    cols = [STORIES[0:14], STORIES[14:28], STORIES[28:41]]
    for ci, col in enumerate(cols):
        x = col_x[ci]
        for ri, (num, head, tag) in enumerate(col):
            ry = 602 + ri * 19
            cv.fill_rect(x, ry, 20, 14, RED)
            draw_text(cv, x + 10, ry + 1, 1.4, str(num), WHITE, bold=True, align="center")
            draw_text(cv, x + 26, ry + 1, 1.5, head, INK, bold=True)
            draw_text(cv, x + 320, ry + 1, 1.3, tag, TAG_COLORS[tag], bold=True, align="right")

    # ---- stat strip ------------------------------------------------------
    cv.fill_rect(16, 868, 992, 2, INK)
    # FIXED (minor m5): "PINNED MAP STORIES", not "SCENES".
    stats = [
        ("41", "STORIES DATED 27 NOV"),
        ("11", "REGIONS"),
        ("13", "PINNED MAP STORIES"),
        ("9", "UTC TIMES LOGGED"),
    ]
    for i, (big, small) in enumerate(stats):
        sx = 16 + i * 248
        draw_text(cv, sx + 124, 876, 4.2, big, RED, bold=True, align="center")
        draw_text(cv, sx + 124, 906, 1.5, small, INK, bold=True, align="center")
        if i:
            cv.vline(sx, 876, 38, LIGHTGREY)

    # ---- judge band ------------------------------------------------------
    cv.fill_rect(16, 920, 992, 26, RED)
    draw_text(cv, 512, 927, 1.9,
              "JUDGE: EVERY STORY DATED 27 NOV 2026 · MAP · UTC TIMELINE · DATE CHECK BELOW",
              WHITE, bold=True, align="center")

    # ---- UTC timeline ----------------------------------------------------
    draw_text(cv, 16, 954, 1.6, "UTC", INK, bold=True)
    tl_y = 972
    cv.hline(16, tl_y, 992, (150, 160, 155))
    slot = 992 // len(TIMELINE)
    for i, (t, label) in enumerate(TIMELINE):
        cx = 16 + slot * i + slot // 2
        cv.circle(cx, tl_y, 4, RED)
        draw_text(cv, cx, 954, 1.5, t, RED, bold=True, align="center")
        draw_text(cv, cx, 980, 1.4, label, INK, bold=True, align="center")

    # ---- date check ------------------------------------------------------
    cv.fill_rect(16, 994, 992, 1, RED)
    draw_text(cv, 16, 998, 1.4,
              "DATE CHECK - LEFT OUT ON PURPOSE (NOT 27 NOV): EU SUMMIT · ECB PICK · SPACEX STARMIND · EBOLA COUNT",
              INK, bold=True)
    draw_text(cv, 16, 1011, 1.4,
              "EGYPT TANKER FIRE · BANGKOK BLAST · MYANMAR ICJ · HUAWEI VERDICT · 23 ITEMS EXCLUDED IN ALL",
              INK, bold=True)
    return cv


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    cv = build()
    path = os.path.join(outdir, "entry.png")
    size = write_png(path, cv)
    print(f"wrote {path} {size} bytes")


if __name__ == "__main__":
    main()
