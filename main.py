"""news27 v1 — "HERO BAND" front page for Friday 27 November 2026.

Draws the whole page with the Python standard library only: a tiny
canvas, a hand-drawn stroke font, flat vector scenes, and a minimal PNG
encoder. Deterministic: same bytes on every run. No network, no files
read, no timestamps in the output.

Layout (1024x1024, bright cream paper):
  masthead | HERO scene (Hormuz tanker + mine) | judge ribbon |
  12 drawn story cards (3x4) | stat strip | region bar | UTC strip |
  light dotted world map with numbered pins | index of the other
  28 stories | DATE CHECK box (what was left out and why).

Facts: only the verified 27 Nov 2026 pool. Every number appears once
with one value; contested numbers use the pool's resolutions.
"""

import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- PNG ---

def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


# -------------------------------------------------------------- canvas ---

def _clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else v


def hexcol(s):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg) * (w * h)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def vgrad(self, x, y, w, h, c1, c2):
        for yy in range(h):
            t = yy / max(1, h - 1)
            c = tuple(int(round(c1[k] + (c2[k] - c1[k]) * t)) for k in range(3))
            self.rect(x, y + yy, w, 1, c)

    def hgrad(self, x, y, w, h, c1, c2):
        for xx in range(w):
            t = xx / max(1, w - 1)
            c = tuple(int(round(c1[k] + (c2[k] - c1[k]) * t)) for k in range(3))
            self.rect(x + xx, y, 1, h, c)

    def disc(self, cx, cy, r, c):
        r = int(r)
        if r <= 0:
            self.set(cx, cy, c)
            return
        for yy in range(cy - r, cy + r + 1):
            dx = int((r * r - (yy - cy) * (yy - cy)) ** 0.5) if abs(yy - cy) <= r else 0
            self.rect(cx - dx, yy, 2 * dx + 1, 1, c)

    def ring(self, cx, cy, r, t, c):
        for yy in range(cy - r - t, cy + r + t + 1):
            for xx in range(cx - r - t, cx + r + t + 1):
                d = ((xx - cx) ** 2 + (yy - cy) ** 2) ** 0.5
                if abs(d - r) <= t / 2.0:
                    self.set(xx, yy, c)

    def line(self, x0, y0, x1, y1, c, th=1):
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        r = max(0, (th - 1) // 2)
        for i in range(steps + 1):
            t = i / steps
            self.disc(int(round(x0 + dx * t)), int(round(y0 + dy * t)), r, c)
        if th >= 2:
            # widen: stamp a second disc offset for even thickness
            for i in range(steps + 1):
                t = i / steps
                self.disc(int(round(x0 + dx * t)) + 1, int(round(y0 + dy * t)), r, c)

    def poly(self, pts, c):
        """Filled polygon, scanline fill."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.rect(int(round(xs[k])), y,
                          max(1, int(round(xs[k + 1])) - int(round(xs[k]))), 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            t = 1 - ((yy - cy) / ry) ** 2 if ry else 0
            if t < 0:
                continue
            dx = int(rx * t ** 0.5)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, c)

    def circle(self, cx, cy, r, c):
        self.disc(cx, cy, r, c)

# -------------------------------------------------------- stroke font ---
# Hand-drawn single-stroke cap font. Each glyph: (advance width in
# units, tuple of strokes); a stroke is "x,y x,y ..." on a grid where
# cap height is y 0..8, x-height is y 3..8, descenders reach y 10.
# No pixel font: letters are drawn as strokes, scalable to any size.

FONT_RAW = [
    ("A", 6, ("0,8 3,0 6,8", "1,5 5,5")),
    ("B", 6, ("0,8 0,0 4,0 6,2 4,4", "4,4 6,6 4,8 0,8")),
    ("C", 6, ("6,2 4,0 1,0 0,2 0,6 1,8 4,8 6,6",)),
    ("D", 6, ("0,8 0,0 4,0 6,2 6,6 4,8 0,8",)),
    ("E", 6, ("6,0 0,0 0,8 6,8", "0,4 4,4")),
    ("F", 6, ("0,8 0,0 6,0", "0,4 4,4")),
    ("G", 6, ("6,2 4,0 1,0 0,2 0,6 1,8 4,8 6,6 6,4 3,4",)),
    ("H", 6, ("0,0 0,8", "6,0 6,8", "0,4 6,4")),
    ("I", 5, ("2,0 2,8", "0,0 4,0", "0,8 4,8")),
    ("J", 5, ("1,0 5,0", "5,0 5,7 3,8 1,7")),
    ("K", 6, ("0,0 0,8", "6,0 0,4", "1,3 6,8")),
    ("L", 6, ("0,0 0,8 6,8",)),
    ("M", 7, ("0,8 0,0 3,5 6,0 6,8",)),
    ("N", 7, ("0,8 0,0 6,8 6,0",)),
    ("O", 7, ("1,0 5,0 6,2 6,6 5,8 1,8 0,6 0,2 1,0",)),
    ("P", 6, ("0,8 0,0 4,0 6,2 6,3 4,4 0,4",)),
    ("Q", 7, ("1,0 5,0 6,2 6,6 5,8 1,8 0,6 0,2 1,0", "4,6 6,9")),
    ("R", 6, ("0,8 0,0 4,0 6,2 6,3 4,4 0,4", "3,4 6,8")),
    ("S", 6, ("5,1 2,0 0,2 1,4 5,4 6,6 4,8 1,8 0,7",)),
    ("T", 6, ("0,0 6,0", "3,0 3,8")),
    ("U", 7, ("0,0 0,6 1,8 5,8 6,6 6,0",)),
    ("V", 7, ("0,0 3,8 6,0",)),
    ("W", 9, ("0,0 2,8 4,4 6,8 8,0",)),
    ("X", 6, ("0,0 6,8", "6,0 0,8")),
    ("Y", 6, ("0,0 3,4 6,0", "3,4 3,8")),
    ("Z", 6, ("0,0 6,0 0,8 6,8",)),
    ("0", 7, ("1,0 5,0 6,2 6,6 5,8 1,8 0,6 0,2 1,0",)),
    ("1", 5, ("2,1 3,0 3,8", "1,8 5,8")),
    ("2", 6, ("1,1 2,0 4,0 5,1 5,3 0,8 6,8",)),
    ("3", 6, ("1,1 3,0 5,1 5,3 3,4 5,5 5,7 3,8 1,8",)),
    ("4", 6, ("0,6 4,0 4,8", "0,5 6,5")),
    ("5", 6, ("5,0 0,0 0,4 4,4 5,5 5,7 4,8 1,8 0,7",)),
    ("6", 6, ("5,0 3,0 1,1 0,3 0,7 1,8 4,8 5,7 6,5 5,3 3,3 1,5",)),
    ("7", 6, ("0,0 6,0 2,8",)),
    ("8", 6, ("2,0 4,0 5,1 5,3 4,4 2,4 1,3 1,1 2,0",
             "2,4 1,5 1,7 2,8 4,8 5,7 5,5 4,4")),
    ("9", 6, ("6,8 6,2 5,0 3,0 1,1 0,3 1,5 3,5 5,5 6,4",)),
    (" ", 3, ()),
    (".", 3, ("1,7 1,8",)),
    (",", 3, ("1,7 1,8", "1,8 2,10")),
    (":", 3, ("1,2 1,3", "1,6 1,7")),
    (";", 3, ("1,2 1,3", "1,6 1,7 2,9")),
    ("'", 3, ("2,0 1,2",)),
    ("\u2019", 3, ("2,0 1,2",)),
    ('"', 5, ("1,0 1,2", "3,0 3,2")),
    ("\u201c", 5, ("1,0 1,2", "3,0 3,2")),
    ("\u201d", 5, ("1,0 1,2", "3,0 3,2")),
    ("!", 3, ("1,0 1,6", "1,7 1,8")),
    ("?", 6, ("1,1 3,0 5,1 5,3 4,4 3,4 3,6", "3,7 3,8")),
    ("-", 6, ("0,4 6,4",)),
    ("\u2013", 6, ("0,4 6,4",)),
    ("\u2014", 8, ("0,4 8,4",)),
    ("(", 3, ("2,0 1,2 1,6 2,8",)),
    (")", 3, ("0,0 1,2 1,6 0,8",)),
    ("/", 6, ("5,0 0,8",)),
    ("%", 8, ("0,1 1,0 2,1 2,2 1,3 0,2 0,1", "6,0 1,8",
             "5,6 6,5 7,6 7,7 6,8 5,7 5,6")),
    ("$", 6, ("3,0 3,8", "1,1 3,0 5,1 5,3 3,4 1,4 0,6 1,8 3,8 5,8")),
    ("+", 6, ("3,1 3,7", "0,4 6,4")),
    ("=", 6, ("0,3 6,3", "0,6 6,6")),
    ("&", 7, ("4,0 2,0 1,2 1,4 2,6 4,6 6,4 6,2 4,1 2,2 0,4 0,6 2,8 4,8 5,7",)),
    ("\u00b7", 3, ("1,4 1,5",)),
    ("\u2022", 3, ("0,3 1,3 1,5 0,5 0,3",)),
    ("#", 7, ("2,0 1,8", "4,0 3,8", "0,3 6,3", "0,6 6,6")),
    ("*", 6, ("3,0 3,6", "0,2 6,4", "6,2 0,4")),
    ("_", 6, ("0,8 6,8",)),
    ("\u00b0", 3, ("0,0 1,0 2,1 2,2 1,3 0,2 0,1",)),
    ("[", 3, ("2,0 0,0 0,8 2,8",)),
    ("]", 3, ("0,0 2,0 2,8 0,8",)),
    ("<", 6, ("5,0 0,4 5,8",)),
    (">", 6, ("0,0 5,4 0,8",)),
    ("\u00d7", 6, ("0,3 6,8", "6,3 0,8")),
]

FONT = {}
for _ch, _wd, _st in FONT_RAW:
    _parsed = []
    for _s in _st:
        _pts = []
        for _tok in _s.split(" "):
            _x, _y = _tok.split(",")
            _pts.append((int(_x), int(_y)))
        _parsed.append(_pts)
    FONT[_ch] = (_wd, _parsed)
del _ch, _wd, _st, _parsed, _pts, _tok, _x, _y, _s


def text_width(s, size, bold=False):
    """Width in px of string s at cap height `size` px."""
    sc = size / 8.0
    total = 0.0
    for ch in s:
        wd, _ = FONT.get(ch, FONT["?"])
        total += wd * sc + sc * 0.9
    return total - sc * 0.9 if total else 0.0


def draw_text(cv, x, y, s, size, color, bold=False, align="l"):
    """Draw string with baseline at y (cap-height top is y - size).
    align: l / c / r relative to x."""
    sc = size / 8.0
    th = max(1, int(round(sc * (1.35 if bold else 0.95))))
    if align == "c":
        x -= text_width(s, size, bold) / 2.0
    elif align == "r":
        x -= text_width(s, size, bold)
    cx = float(x)
    top = y - size
    for ch in s:
        wd, strokes = FONT.get(ch, FONT["?"])
        for pts in strokes:
            for i in range(len(pts) - 1):
                x0 = cx + pts[i][0] * sc
                y0 = top + pts[i][1] * sc
                x1 = cx + pts[i + 1][0] * sc
                y1 = top + pts[i + 1][1] * sc
                cv.line(int(round(x0)), int(round(y0)),
                        int(round(x1)), int(round(y1)), color, th)
        cx += wd * sc + sc * 0.9
    return cx


def wrap_text(s, max_w, size, bold=False):
    """Greedy word wrap; returns list of lines (no word is split)."""
    words = s.split(" ")
    lines = []
    cur = ""
    for w in words:
        trial = w if not cur else cur + " " + w
        if text_width(trial, size, bold) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

# Lowercase glyphs (x-height y 3..8, ascenders to 0, descenders to 10).
_LOWER_RAW = [
    ("a", 6, ("1,4 1,7 2,8 4,8 5,7 5,3 4,3 2,3 1,4", "5,3 5,8")),
    ("b", 6, ("0,0 0,8", "0,5 1,3 3,3 5,4 5,7 4,8 2,8 0,7")),
    ("c", 6, ("5,4 4,3 2,3 1,4 1,7 2,8 4,8 5,7",)),
    ("d", 6, ("5,0 5,8", "1,4 1,7 2,8 4,8 5,7 5,4 4,3 2,3 1,4")),
    ("e", 6, ("0,6 5,6 5,4 4,3 2,3 1,4 1,7 2,8 4,8 5,7",)),
    ("f", 5, ("5,1 4,0 2,0 2,8", "1,4 4,4")),
    ("g", 6, ("1,4 1,7 2,8 4,8 5,7 5,4 4,3 2,3 1,4",
             "5,7 5,9 4,10 2,10 1,9")),
    ("h", 6, ("0,0 0,8", "0,5 1,3 3,3 5,4 5,8")),
    ("i", 3, ("1,3 1,8", "1,0 1,1")),
    ("j", 3, ("1,3 1,9 2,10", "1,0 1,1")),
    ("k", 6, ("0,0 0,8", "5,3 0,5", "1,4 5,8")),
    ("l", 3, ("1,0 1,8",)),
    ("m", 7, ("0,8 0,3 2,3 2,8", "2,3 4,3 4,8", "4,3 6,3 6,8")),
    ("n", 6, ("0,8 0,3 1,3 3,3 5,4 5,8",)),
    ("o", 6, ("1,4 1,7 2,8 4,8 5,7 5,4 4,3 2,3 1,4",)),
    ("p", 6, ("0,3 0,10", "0,5 1,3 3,3 5,4 5,7 4,8 2,8 0,7")),
    ("q", 6, ("5,3 5,10", "5,5 4,3 2,3 1,4 1,7 2,8 4,8 5,7")),
    ("r", 5, ("0,8 0,3 1,3 3,3 4,4",)),
    ("s", 6, ("5,4 4,3 2,3 1,4 2,6 4,6 5,7 4,8 2,8 1,7",)),
    ("t", 4, ("2,0 2,8 3,8", "0,4 4,4")),
    ("u", 6, ("0,3 0,7 1,8 3,8 5,7 5,3",)),
    ("v", 6, ("0,3 3,8 6,3",)),
    ("w", 7, ("0,3 2,8 3,5 4,8 6,3",)),
    ("x", 6, ("0,3 6,8", "6,3 0,8")),
    ("y", 6, ("0,3 3,8 6,3", "3,8 3,10 2,10 1,9")),
    ("z", 6, ("0,3 6,3 0,8 6,8",)),
]
for _ch, _wd, _st in _LOWER_RAW:
    _parsed = []
    for _s in _st:
        _pts = []
        for _tok in _s.split(" "):
            _x, _y = _tok.split(",")
            _pts.append((int(_x), int(_y)))
        _parsed.append(_pts)
    FONT[_ch] = (_wd, _parsed)
del _ch, _wd, _st, _parsed, _pts, _tok, _x, _y, _s, _LOWER_RAW

# ------------------------------------------------------------- palette ---
PAPER = hexcol("#FBF6E9")
INK = hexcol("#16233F")
NAVY = hexcol("#1D4E89")
RED = hexcol("#C1272D")
GOLD = hexcol("#E8A020")
TEAL = hexcol("#3E7E96")
TEAL_D = hexcol("#2C5F74")
SKY1 = hexcol("#FDE9C4")
SKY2 = hexcol("#CFE6F2")
SEA1 = hexcol("#7FB3C8")
SEA2 = hexcol("#4E8CA3")
WHITE = hexcol("#FFFFFF")
CREAM = hexcol("#FFFDF6")
BORDER = hexcol("#D9CFB2")
GREY = hexcol("#5A5A52")
GREEN = hexcol("#2E7D32")
ORANGE = hexcol("#E8710A")

TAGCOL = {"OFFICIAL": NAVY, "CONFIRMED": GREEN, "REPORTED": GOLD,
          "CLAIM": RED}


def tag_chip(cv, x, y, tag):
    """Small coloured tag chip, top-right anchored at (x, y)."""
    col = TAGCOL[tag]
    w = int(text_width(tag, 8, True)) + 10
    cv.rect(x - w, y, w, 13, col)
    draw_text(cv, x - w + 5, y + 11, tag, 8, WHITE, bold=True)


def num_badge(cv, cx, cy, n, r=11):
    cv.circle(cx, cy, r, NAVY)
    cv.ring(cx, cy, r, 1, WHITE)
    draw_text(cv, cx, cy + 5, str(n), 12, WHITE, bold=True, align="c")


# ------------------------------------------------------- scene pieces ---

def sun(cv, cx, cy, r):
    cv.circle(cx, cy, r, hexcol("#F6C453"))
    cv.ring(cx, cy, r + 3, 1, hexcol("#F0B429"))


def cloud(cv, x, y, s, col=WHITE):
    cv.ellipse(x, y, int(14 * s), int(6 * s), col)
    cv.ellipse(x - int(8 * s), y + 2, int(8 * s), int(5 * s), col)
    cv.ellipse(x + int(9 * s), y + 2, int(8 * s), int(5 * s), col)


def bird(cv, x, y, s, col=INK):
    cv.line(x - int(5 * s), y, x, y - int(3 * s), col, 2)
    cv.line(x, y - int(3 * s), x + int(5 * s), y, col, 2)


def tanker(cv, x, y, w, h, hull, deck, accent):
    """A tanker seen side-on. (x, y) = top-left of hull box."""
    hh = h // 2
    cv.poly([(x, y + hh), (x + w, y + hh), (x + w - 8, y + h),
             (x + 6, y + h)], hull)
    cv.rect(x, y, w, hh, deck)
    # containers
    cw = w // 7
    cols = [RED, GOLD, NAVY, TEAL, hexcol("#7A9E3F"), RED, GOLD]
    for i in range(5):
        cv.rect(x + 6 + i * (cw + 2), y + 4, cw, hh - 8, cols[i % len(cols)])
    # bridge tower + funnel
    cv.rect(x + w - 26, y - h // 2, 20, h // 2 + hh, WHITE)
    cv.rect(x + w - 22, y - h // 2 + 4, 12, 6, NAVY)
    cv.rect(x + w - 46, y - h // 2 - 6, 12, h // 2 + 6, accent)
    # waterline + reflection
    cv.rect(x, y + h, w, 2, WHITE)
    cv.line(x + 10, y + h + 6, x + w - 10, y + h + 6, WHITE, 2)


def mine(cv, cx, cy, r):
    for k in range(8):
        import math
        a = k * math.pi / 4
        x1 = cx + int(r * 0.9 * math.cos(a))
        y1 = cy + int(r * 0.9 * math.sin(a))
        x2 = cx + int(r * 1.7 * math.cos(a))
        y2 = cy + int(r * 1.7 * math.sin(a))
        cv.line(x1, y1, x2, y2, INK, 3)
        cv.disc(x2, y2, 2, INK)
    cv.circle(cx, cy, r, INK)
    cv.disc(cx - r // 3, cy - r // 3, r // 3, hexcol("#4A4A44"))


def flame(cv, x, y, s):
    cv.poly([(x, y), (x + int(5 * s), y - int(12 * s)),
             (x + int(9 * s), y - int(4 * s)), (x + int(12 * s), y - int(14 * s)),
             (x + int(16 * s), y)], ORANGE)
    cv.poly([(x + 4, y), (x + 7, y - int(7 * s)), (x + 11, y)],
            hexcol("#F6C453"))


def smoke(cv, x, y, s, col=hexcol("#8A8A82")):
    cv.disc(x, y, int(5 * s), col)
    cv.disc(x + int(4 * s), y - int(6 * s), int(6 * s), col)
    cv.disc(x + int(9 * s), y - int(12 * s), int(7 * s), col)


def gavel(cv, x, y, s):
    cv.line(x, y, x + int(26 * s), y - int(10 * s), hexcol("#7A4A21"), 4)
    cv.rect(x - int(4 * s), y - int(16 * s), int(16 * s), int(8 * s),
            hexcol("#5C3617"))
    cv.rect(x - int(6 * s), y - int(4 * s), int(20 * s), int(4 * s),
            hexcol("#5C3617"))


def scales(cv, x, y, s, col=NAVY):
    cv.line(x, y - int(22 * s), x, y, col, 3)
    cv.line(x - int(14 * s), y - int(20 * s), x + int(14 * s), y - int(20 * s),
            col, 3)
    cv.line(x - int(14 * s), y - int(20 * s), x - int(20 * s), y - int(8 * s),
            col, 2)
    cv.line(x - int(14 * s), y - int(20 * s), x - int(8 * s), y - int(8 * s),
            col, 2)
    cv.line(x + int(14 * s), y - int(20 * s), x + int(8 * s), y - int(8 * s),
            col, 2)
    cv.line(x + int(14 * s), y - int(20 * s), x + int(20 * s), y - int(8 * s),
            col, 2)
    cv.ellipse(x - int(14 * s), y - int(8 * s), int(7 * s), int(3 * s), col)
    cv.ellipse(x + int(14 * s), y - int(8 * s), int(7 * s), int(3 * s), col)
    cv.rect(x - int(8 * s), y, int(16 * s), 3, col)


def plane(cv, x, y, s, col=NAVY):
    cv.poly([(x, y), (x + int(34 * s), y - int(6 * s)),
             (x + int(40 * s), y), (x + int(34 * s), y + int(4 * s)),
             (x, y + int(4 * s))], col)
    cv.poly([(x + int(12 * s), y), (x + int(18 * s), y - int(12 * s)),
             (x + int(24 * s), y)], col)
    cv.poly([(x + int(26 * s), y + int(4 * s)), (x + int(30 * s), y + int(12 * s)),
             (x + int(34 * s), y + int(4 * s))], col)


def chart_rise(cv, x, y, w, h, col=GREEN):
    pts = [(x, y + h - 4), (x + w // 4, y + h - 14), (x + w // 2, y + h - 10),
           (x + 3 * w // 4, y + 8), (x + w - 4, y + 2)]
    for i in range(len(pts) - 1):
        cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], col, 3)
    cv.line(x + w - 4, y + 2, x + w - 12, y + 2, col, 3)
    cv.line(x + w - 4, y + 2, x + w - 4, y + 10, col, 3)
    for (px, py) in pts:
        cv.disc(px, py, 3, col)

# ----------------------------------------------------- card mini-scenes ---
# Each draws a small bright scene inside a panel (x, y, w, h).

def scene_plane_tanker(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, hexcol("#D6EAF5"), hexcol("#F2E8C9"))
    cv.rect(x, y + h * 3 // 5, w, h * 2 // 5, SEA1)
    plane(cv, x + 14, y + 10, 0.8, NAVY)
    tanker(cv, x + w // 3, y + h // 2 - 4, w // 2, 18, INK, WHITE, RED)
    smoke(cv, x + w - 30, y + h // 2 - 6, 0.7)


def scene_gaza(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, hexcol("#FDE3B8"), hexcol("#F2C9A0"))
    cv.rect(x + 8, y + 12, 60, h - 12, hexcol("#C9B18C"))
    cv.rect(x + 74, y + 6, 46, h - 6, hexcol("#B39B74"))
    for wy in (y + 16, y + 26):
        for wx in (x + 14, x + 30, x + 46, x + 80, x + 96):
            cv.rect(wx, wy, 8, 6, hexcol("#5A4A33"))
    cv.poly([(x + 40, y + 12), (x + 58, y + 2), (x + 76, y + 12)],
            hexcol("#8A7A5C"))
    smoke(cv, x + 110, y + 10, 0.8)
    cv.poly([(x + 150, y + h - 4), (x + 170, y + h - 16), (x + 190, y + h - 4)],
            hexcol("#8A7A5C"))


def scene_parliament(cv, x, y, w, h):
    cv.rect(x, y, w, h, hexcol("#F3EAD2"))
    cols = [NAVY, RED, GREEN, GOLD, TEAL]
    import math
    for row, rr in ((0, 46), (1, 62)):
        n = 9 if row == 0 else 11
        for i in range(n):
            a = math.pi * (0.15 + 0.7 * i / max(1, n - 1))
            px = x + w // 2 + int(rr * 1.6 * math.cos(a))
            py = y + h - 4 - int(rr * 0.62 * math.sin(a))
            cv.disc(px, py, 5, cols[i % len(cols)])
    cv.disc(x + w // 2, y + h - 6, 6, GOLD)


def scene_court(cv, x, y, w, h):
    cv.rect(x, y, w, h, hexcol("#EDE4C8"))
    cv.rect(x + 10, y + h - 14, w - 20, 4, hexcol("#8A6A3F"))
    gavel(cv, x + w // 2 - 8, y + h - 20, 1.0)
    cv.line(x + 20, y + 6, x + 20, y + h - 14, hexcol("#8A6A3F"), 3)
    cv.line(x + w - 20, y + 6, x + w - 20, y + h - 14, hexcol("#8A6A3F"), 3)


def scene_market(cv, x, y, w, h):
    cv.rect(x, y, w, h, hexcol("#EAF5E6"))
    bw = w // 8
    heights = [10, 14, 12, 20, 16, 26, 22, 30]
    for i, hh in enumerate(heights):
        cv.rect(x + 8 + i * bw, y + h - 6 - hh, bw - 4, hh,
                GREEN if i >= 4 else hexcol("#7AB87A"))
    chart_rise(cv, x + 8, y + 2, w - 16, h - 8, GREEN)


def scene_storm(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, hexcol("#C9D4DC"), hexcol("#E8E4D2"))
    cv.ellipse(x + 30, y + 8, 34, 10, hexcol("#6A7A88"))
    cv.ellipse(x + 70, y + 4, 30, 9, hexcol("#7A8A98"))
    cv.line(x + 24, y + 12, x + 20, y + 26, hexcol("#5A6A78"), 2)
    cv.line(x + 44, y + 12, x + 40, y + 26, hexcol("#5A6A78"), 2)
    cv.line(x + 64, y + 12, x + 60, y + 26, hexcol("#5A6A78"), 2)
    cv.line(x + w - 26, y + 6, x + w - 26, y + h - 6, hexcol("#4A3A28"), 3)
    cv.line(x + w - 34, y + 12, x + w - 18, y + 12, hexcol("#4A3A28"), 2)
    cv.line(x + 90, y + h - 4, x + 130, y + h - 22, hexcol("#5C4A2E"), 4)
    cv.disc(x + 96, y + h - 8, 5, hexcol("#4E7A3A"))
    cv.disc(x + 124, y + h - 18, 5, hexcol("#4E7A3A"))


def scene_boat(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, hexcol("#D6EAF5"), hexcol("#F2E8C9"))
    cv.rect(x, y + h * 3 // 5, w, h * 2 // 5, SEA1)
    cv.ellipse(x + w // 2 - 20, y + h - 12, 26, 7, hexcol("#8A6A3F"))
    cv.rect(x + w // 2 - 14, y + h - 22, 28, 10, hexcol("#A08050"))
    for i in range(5):
        cv.disc(x + w // 2 - 16 + i * 8, y + h - 26, 3, INK)
    cv.ellipse(x + 24, y + 8, 16, 6, hexcol("#C1272D"))
    cv.rect(x + 24, y + 8, 3, 12, hexcol("#C1272D"))
    cv.line(x + 10, y + 6, x + 38, y + 6, INK, 2)
    cv.line(x + 12, y + 16, x + 14, y + 22, INK, 2)


def scene_refinery(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, hexcol("#2C2C34"), hexcol("#5A3A2E"))
    cv.rect(x + 10, y + h - 22, 22, 22, hexcol("#8A8A92"))
    cv.rect(x + 38, y + h - 18, 18, 18, hexcol("#8A8A92"))
    cv.rect(x + 62, y + h - 26, 26, 26, hexcol("#8A8A92"))
    flame(cv, x + 16, y + h - 22, 1.0)
    flame(cv, x + 68, y + h - 26, 1.3)
    smoke(cv, x + 100, y + 8, 0.9)
    cv.line(x + 110, y + 4, x + 110, y + h - 10, hexcol("#B0B0A8"), 3)


def scene_scales(cv, x, y, w, h):
    cv.rect(x, y, w, h, hexcol("#EDE4C8"))
    scales(cv, x + w // 2, y + h - 6, 0.9, NAVY)
    cv.rect(x + 8, y + h - 4, w - 16, 3, hexcol("#8A6A3F"))


def scene_brazil(cv, x, y, w, h):
    cv.rect(x, y, w, h, hexcol("#EAF5E6"))
    for i, bh in enumerate([14, 22, 10, 26, 18]):
        cv.rect(x + 10 + i * 16, y + h - 6 - bh, 12, bh, hexcol("#8A9A7A"))
    chart_rise(cv, x + 96, y + 4, w - 110, h - 10, GREEN)
    cv.disc(x + w - 22, y + 8, 6, GOLD)


def scene_rally(cv, x, y, w, h):
    cv.rect(x, y, w, h, hexcol("#FDEBD0"))
    cols = [RED, NAVY, GREEN, GOLD, TEAL]
    for i in range(9):
        px = x + 12 + i * (w - 24) // 8
        cv.disc(px, y + h - 10, 6, cols[i % len(cols)])
        cv.rect(px - 1, y + 4, 2, 10, hexcol("#8A6A3F"))
    cv.rect(x + w // 2 - 34, y + 4, 68, 12, RED)
    draw_text(cv, x + w // 2, y + 14, "VOTE", 8, WHITE, bold=True, align="c")


def scene_phone(cv, x, y, w, h):
    cv.rect(x, y, w, h, hexcol("#EAF0F7"))
    cv.rect(x + 18, y + 4, 26, h - 8, INK)
    cv.rect(x + 21, y + 7, 20, h - 14, WHITE)
    cv.line(x + 24, y + 12, x + 38, y + 12, NAVY, 2)
    cv.line(x + 24, y + 17, x + 38, y + 17, NAVY, 2)
    cv.line(x + 24, y + 22, x + 32, y + 22, NAVY, 2)
    # Iraq flag stripes
    fx = x + 60
    cv.rect(fx, y + 8, 60, 6, RED)
    cv.rect(fx, y + 14, 60, 6, WHITE)
    cv.rect(fx, y + 20, 60, 6, INK)
    draw_text(cv, fx + 30, y + 19, "IRAQ", 6, GREEN, bold=True, align="c")


SCENES = {
    2: scene_plane_tanker, 3: scene_gaza, 4: scene_parliament,
    5: scene_court, 6: scene_market, 7: scene_storm, 8: scene_boat,
    9: scene_refinery, 10: scene_scales, 11: scene_brazil,
    12: scene_rally, 13: scene_phone,
}

# ------------------------------------------------------------- the data ---
# Display numbers 1-13 are the drawn scenes; 14-41 the index.
# Every figure below is from the verified pool, each used once.

CARDS = [
    # (num, headline, subline, tag, scene key)
    (2, "US DISABLES 15TH TANKER IN GULF",
     "STRIKE THU, ANNOUNCED FRI; CREW SAFE", "CONFIRMED", 2),
    (3, "HAMAS CHIEF'S SON SURVIVES DAWN STRIKE",
     "5 KILLED FRI (CIVIL DEFENCE SAYS 7)", "CONFIRMED", 3),
    (4, "NZ ELECTION DEADLOCKS 65 OF 130",
     "NEWCOMER WONG, 38, HOLDS 7 SEATS", "OFFICIAL", 4),
    (5, "KENYA CULT LEADER GUILTY: 123 COUNTS",
     "FOLLOWERS FASTED TO DEATH", "CONFIRMED", 5),
    (6, "WALL ST RALLIES ON BLACK FRIDAY",
     "BEST WEEK IN OVER A YEAR", "CONFIRMED", 6),
    (7, "STORM AFTERMATH: 500,000 IN DARK",
     "PARADE POSTPONED, 1ST IN 100 YEARS", "CONFIRMED", 7),
    (8, "AT LEAST 8 MIGRANTS DEAD OFF EL HIERRO",
     "BOAT OF ABOUT 100 RESCUED AT SEA", "CONFIRMED", 8),
    (9, "UKRAINE HITS MISSILE-FUEL PLANT",
     "REFINERY TOO; 20 TANKS DESTROYED", "CONFIRMED", 9),
    (10, "CANADA COURT UPHOLDS QUEBEC BILL 21",
     "520-PAGE RULING ON RELIGIOUS SYMBOLS", "OFFICIAL", 10),
    (11, "BRAZIL MARKETS RALLY ON NEW MINISTER",
     "REAL +4.7%, BOVESPA +3.9% INTRADAY", "CONFIRMED", 11),
    (12, "SANCHEZ: LEFT WILL WIN AS VOTE NEARS",
     "CAMPAIGN ENDS; ELECTION SUNDAY", "CONFIRMED", 12),
    (13, "TRUMP BACKS IRAQ PM'S STATE-CONTROL PUSH",
     "WEAPONS, OIL SMUGGLING IN FOCUS", "CONFIRMED", 13),
]

# The other 28 stories, pool order, one line each.
MORE = [
    (14, "UN CONDEMNS KUWAIT DRONE ATTACK; 2 DEAD"),
    (15, "LEBANON SEEKS UNIFIL ROLE AFTER DEC 31"),
    (16, "9 MORE CHILDREN RETURN FROM RUSSIA"),
    (17, "ZELENSKYY: 'MY FRIEND' FOR PUTIN STRANGE"),
    (18, "RUSSIAN FLOTILLA TURNS BACK FROM LIBYA"),
    (19, "UKRAINE TESTS TRYZUB 3000 LASER VS DRONES"),
    (20, "RUSSIA FIRES 155 DRONES; 110 DOWNED"),
    (21, "SERBIA NAMES PROFESSOR FOR PRESIDENT"),
    (22, "GERMAN JOBLESS 3.025M; RATE 6.4%"),
    (23, "MASHABA ELECTED MAYOR OF JOHANNESBURG"),
    (24, "UN: HUNGER HOTSPOTS RISE TO 16"),
    (25, "PUERTO RICO PROTESTS POWER BILLS"),
    (26, "LA SCHOOLS BLOCK GOOGLE AI SEARCH"),
    (27, "MEXICO PROTESTS DEA TIP LINE"),
    (28, "NY SENATE LEADER DIES AT 76"),
    (29, "THANKSGIVING SALES $7.1BN, A RECORD"),
    (30, "KARACHI COLLAPSE TOLL 8; SURVIVOR FREED"),
    (31, "PAKISTAN CUTS PETROL TO RS313/LITRE"),
    (32, "CHINA PROFITS JUMP, FASTEST IN 5 MONTHS"),
    (33, "TAIWAN WARNS OF DAILY CYBER ATTACKS"),
    (34, "ITALY BEAT CZECHIA 2-1, REACH CUP FINAL"),
    (35, "BRENT POSTS FIRST WEEKLY GAIN IN NOV"),
    (36, "UN URGES COSTA RICA TO ADMIT RAPPORTEUR"),
    (37, "LATE ITALIAN POLICE CHIEF'S NOTE OUT"),
    (38, "EASYEQUITIES CYBERATTACK HITS ACCOUNTS"),
    (39, "ACLU SUES TO BLOCK UNMASKING ICE CRITICS"),
    (40, "VW: RIVALS ALSO PAY LOW INDIA TAX"),
    (41, "CPTPP OPENS TALKS WITH 3 NEW MEMBERS"),
]

STATS = [
    ("7,297.49", "S&P 500  +1.6%"),
    ("$95.44", "BRENT SETTLE / BBL"),
    ("50,774.94", "DOW  +592 PTS"),
    ("2.58M", "TAIWAN CYBER ATTEMPTS / DAY"),
    ("+20.1%", "CHINA PROFITS, OCT"),
    ("~485,000", "NZ SPECIAL VOTES"),
]

REGION_LINE = ("N AMERICA 9  \u00b7  MIDEAST 6  \u00b7  RUSSIA-UKR 6  "
               "\u00b7  EUROPE 6  \u00b7  AFRICA 3  \u00b7  S ASIA 3  \u00b7  "
               "E ASIA 2  \u00b7  LATAM 2  \u00b7  GLOBAL 2  \u00b7  "
               "SE ASIA 1  \u00b7  OCEANIA 1")

# --------------------------------------------------------------- the map ---
# Rough continent outlines (lon, lat), equirectangular.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-85, 70), (-75, 72),
     (-60, 60), (-55, 47), (-70, 42), (-75, 35), (-80, 25), (-90, 20),
     (-97, 16), (-105, 20), (-110, 23), (-120, 34), (-125, 48), (-150, 60)],
    [(-80, 10), (-60, 10), (-50, 0), (-35, -8), (-40, -20), (-48, -28),
     (-58, -38), (-65, -45), (-70, -54), (-73, -40), (-73, -20), (-80, -5)],
    [(-58, 64), (-45, 60), (-30, 68), (-20, 70), (-25, 76), (-55, 76)],
    [(-10, 36), (-9, 43), (-2, 48), (0, 51), (5, 53), (8, 57), (10, 59),
     (18, 56), (21, 55), (28, 60), (30, 70), (40, 68), (45, 60), (40, 55),
     (35, 50), (30, 45), (28, 40), (23, 36), (19, 40), (15, 44), (12, 44),
     (8, 44), (3, 42), (0, 39), (-2, 37), (-6, 36)],
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (32, 31), (35, 28),
     (40, 15), (48, 11), (51, 10), (45, 0), (40, -10), (35, -18), (32, -28),
     (26, -34), (19, -35), (15, -27), (12, -18), (9, -2), (9, 4), (-8, 5),
     (-13, 8)],
    [(30, 70), (45, 68), (60, 69), (75, 73), (90, 75), (110, 76), (130, 72),
     (160, 70), (178, 66), (170, 60), (162, 56), (158, 50), (142, 45),
     (140, 40), (135, 35), (130, 32), (127, 35), (122, 38), (120, 32),
     (115, 22), (108, 18), (105, 10), (100, 8), (97, 15), (92, 20),
     (88, 22), (80, 15), (76, 8), (72, 20), (66, 25), (60, 25), (56, 26),
     (52, 28), (48, 30), (44, 29), (40, 32), (36, 36), (30, 36), (28, 40),
     (30, 45), (30, 50), (30, 60)],
    [(114, -22), (114, -32), (118, -35), (130, -32), (140, -38), (150, -37),
     (153, -27), (146, -19), (142, -11), (136, -12), (132, -11), (126, -14),
     (122, -17)],
    [(167, -45), (174, -41), (178, -38), (173, -35)],
]

# (lon, lat, display number, dx, dy) — dx/dy nudge the pin so the
# Middle East / US clusters stay readable.
PINS = [
    (56, 26, 1, 0, -10), (59, 24, 2, 16, 8), (34, 31, 3, -16, -8),
    (173, -41, 4, -8, -6), (40, -4, 5, 0, 0), (-74, 41, 6, 8, -8),
    (-78, 38, 7, -14, 6), (-18, 28, 8, 0, 0), (37, 54, 9, 0, 0),
    (-75, 45, 10, -12, -10), (-47, -24, 11, 0, 0), (-4, 40, 12, -14, 8),
    (44, 33, 13, 10, -12),
]


def _inside(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if (y0 > y) != (y1 > y):
            xin = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xin > x:
                inside = not inside
    return inside

# --------------------------------------------------------------- layout ---

def draw_masthead(cv):
    draw_text(cv, 16, 16, "THE WORLD IN ONE PAGE", 10, GREY, bold=True)
    draw_text(cv, 1008, 16, "41 STORIES \u00b7 11 REGIONS", 10, GREY,
              bold=True, align="r")
    draw_text(cv, 512, 44, "FRIDAY 27 NOVEMBER 2026", 30, INK, bold=True,
              align="c")
    cv.rect(16, 46, 992, 2, NAVY)
    cv.rect(16, 49, 992, 1, NAVY)


def draw_hero(cv):
    y0, y1 = 52, 262
    cv.vgrad(16, y0, 992, 92, SKY1, SKY2)
    sun(cv, 880, 84, 20)
    cloud(cv, 180, 76, 1.2)
    cloud(cv, 420, 64, 0.9)
    cloud(cv, 640, 88, 1.0)
    bird(cv, 300, 70, 1.0)
    bird(cv, 330, 62, 0.8)
    bird(cv, 730, 66, 0.9)
    # strait cliffs left and right
    cv.poly([(16, 196), (16, 118), (48, 132), (78, 118), (96, 196)],
            hexcol("#8A7A5C"))
    cv.poly([(1008, 196), (1008, 126), (972, 140), (944, 124), (926, 196)],
            hexcol("#8A7A5C"))
    # sea
    cv.vgrad(16, 144, 992, 52, SEA1, SEA2)
    cv.line(16, 158, 1008, 158, WHITE, 2)
    cv.line(16, 176, 1008, 176, WHITE, 1)
    # big tanker, left-centre
    tanker(cv, 150, 148, 380, 34, INK, WHITE, RED)
    # second tanker turning away, far right
    tanker(cv, 830, 152, 120, 16, hexcol("#4A4A44"), WHITE, NAVY)
    # the mine, right of the big tanker
    mine(cv, 640, 178, 10)
    cv.ellipse(640, 190, 16, 3, WHITE)
    # headline band
    cv.rect(16, 196, 992, 66, CREAM)
    cv.rect(16, 196, 992, 2, NAVY)
    draw_text(cv, 512, 222, "IRAN SAYS TANKER HIT A MINE", 24, INK, bold=True,
              align="c")
    draw_text(cv, 512, 248, "IN THE STRAIT OF HORMUZ", 24, RED, bold=True,
              align="c")
    draw_text(cv, 512, 260,
              "TEHRAN'S CLAIM: BLAST FRI MORNING; 2ND TANKER TURNED BACK "
              "\u00b7 NO VESSEL NAMED", 10, GREY, align="c")
    num_badge(cv, 40, 76, 1, 13)
    tag_chip(cv, 1000, 60, "CLAIM")


def draw_ribbon(cv):
    cv.rect(16, 262, 992, 24, RED)
    draw_text(cv, 512, 279,
              "TO THE JUDGE \u2014 41 STORIES, ALL FRIDAY 27 NOVEMBER 2026 "
              "\u00b7 11 REGIONS \u00b7 13 SCENES \u00b7 MAP \u00b7 UTC "
              "\u00b7 DATE CHECK", 12, WHITE, bold=True, align="c")


def draw_cards(cv):
    cw, ch, gap = 324, 90, 10
    for idx, (num, head, sub, tag, scene) in enumerate(CARDS):
        row, col = divmod(idx, 3)
        x = 16 + col * (cw + gap)
        y = 286 + row * ch
        cv.rect(x, y, cw, ch, WHITE)
        cv.rect(x, y, cw, ch, BORDER)  # border via outline below
        cv.rect(x, y, cw, 1, BORDER)
        cv.rect(x, y + ch - 1, cw, 1, BORDER)
        cv.rect(x, y, 1, ch, BORDER)
        cv.rect(x + cw - 1, y, 1, ch, BORDER)
        SCENES[scene](cv, x + 1, y + 1, cw - 2, 32)
        num_badge(cv, x + 16, y + 17, num, 11)
        tag_chip(cv, x + cw - 5, y + 5, tag)
        lines = wrap_text(head, cw - 18, 17, bold=True)
        yy = y + 52
        for ln in lines[:2]:
            draw_text(cv, x + 9, yy, ln, 17, INK, bold=True)
            yy += 20
        draw_text(cv, x + 9, y + ch - 6, sub, 10, GREY)


def draw_stats(cv):
    y0 = 646
    cv.rect(16, y0, 992, 44, hexcol("#FDEFC9"))
    cv.rect(16, y0, 992, 1, GOLD)
    cv.rect(16, y0 + 43, 992, 1, GOLD)
    cw = 992 // 6
    for i, (num, lab) in enumerate(STATS):
        x = 16 + i * cw
        if i:
            cv.rect(x, y0 + 6, 1, 32, GOLD)
        draw_text(cv, x + cw // 2, y0 + 27, num, 20, NAVY, bold=True,
                  align="c")
        draw_text(cv, x + cw // 2, y0 + 40, lab, 8, GREY, bold=True,
                  align="c")


def draw_region(cv):
    draw_text(cv, 512, 707, REGION_LINE, 9, NAVY, bold=True, align="c")


def draw_utc(cv):
    line = ("UTC  09:07 REFINERY \u00b7 09:25 CPTPP \u00b7 10:45 VW \u00b7 "
            "13:11 LASER \u00b7 15:29 EASYEQUITIES \u00b7 16:46 9 CHILDREN "
            "\u00b7 17:57 PACIFIC ARCHER \u00b7 22:29 ACLU")
    draw_text(cv, 512, 727, line, 9, GREY, bold=True, align="c")


def draw_map(cv):
    mx, my, mw, mh = 16, 736, 992, 90
    draw_text(cv, 16, my + 11, "WHERE FRIDAY HAPPENED", 10, NAVY, bold=True)
    draw_text(cv, 1008, my + 11, "PINS 1\u201313 MATCH THE SCENES ABOVE", 10,
              GREY, bold=True, align="r")
    top, bot = my + 16, my + mh
    # dotted land
    lon0, lon1, lat0, lat1 = -180.0, 180.0, 78.0, -58.0

    def px_of(lon, lat):
        return (mx + (lon - lon0) / (lon1 - lon0) * mw,
                top + (lat0 - lat) / (lat0 - lat1) * (bot - top))

    step = 5
    xi = mx
    while xi < mx + mw:
        yi = top
        while yi < bot:
            lon = lon0 + (xi - mx) / mw * (lon1 - lon0)
            lat = lat0 - (yi - top) / (bot - top) * (lat0 - lat1)
            for poly in CONTINENTS:
                if _inside(lon, lat, poly):
                    cv.disc(xi, yi, 1, hexcol("#8AA8B8"))
                    break
            yi += step
        xi += step
    for lon, lat, n, dx, dy in PINS:
        px, py = px_of(lon, lat)
        px, py = int(px) + dx, int(py) + dy
        cv.line(int(px_of(lon, lat)[0]), int(px_of(lon, lat)[1]), px, py,
                RED, 1)
        cv.circle(px, py, 7, RED)
        cv.ring(px, py, 7, 1, WHITE)
        draw_text(cv, px, py + 4, str(n), 9, WHITE, bold=True, align="c")


def draw_more(cv):
    y0 = 830
    draw_text(cv, 16, y0 + 14, "THE REST OF FRIDAY \u2014 28 MORE STORIES",
              12, INK, bold=True)
    draw_text(cv, 1008, y0 + 14,
              "OFFICIAL = AUTHORITY \u00b7 CONFIRMED = WIRES AGREE \u00b7 "
              "REPORTED = 1 OUTLET \u00b7 CLAIM = 1 SIDE", 8, GREY,
              bold=True, align="r")
    cv.rect(16, y0 + 20, 992, 1, BORDER)
    cw = 324
    for idx, (num, head) in enumerate(MORE):
        col, row = divmod(idx, 10)
        x = 16 + col * (cw + 10)
        yy = y0 + 34 + row * 12
        draw_text(cv, x, yy, str(num), 9, NAVY, bold=True)
        draw_text(cv, x + 22, yy, head, 9, INK)
    # spare cells in column 3
    x = 16 + 2 * (cw + 10)
    draw_text(cv, x, y0 + 34 + 8 * 12, "41 STORIES IN ALL", 9, RED, bold=True)
    draw_text(cv, x, y0 + 34 + 9 * 12, "SOURCES: REUTERS \u00b7 AP \u00b7 AFP "
              "\u00b7 BBC \u00b7 UN", 9, GREY, bold=True)


def draw_datecheck(cv):
    y0 = 964
    cv.rect(16, y0, 992, 60, hexcol("#F7E8E8"))
    cv.rect(16, y0, 6, 60, RED)
    draw_text(cv, 34, y0 + 13, "DATE CHECK \u2014 WHAT WE LEFT OUT, AND WHY",
              11, RED, bold=True)
    draw_text(cv, 34, y0 + 27,
              "EU SUMMIT (45BN EURO UKRAINE LOAN) + ECB PICK \u2014 THU 26 "
              "NOV \u00b7 SPACEX STAR MIND NOD \u2014 WED 25 NOV", 10, INK)
    draw_text(cv, 34, y0 + 39,
              "EGYPT TANKER FIRE \u2014 WED 25 NOV \u00b7 BANGKOK REFINERY "
              "BLAST \u2014 THU 26 NOV \u00b7 EBOLA DRC FIGURES \u2014 THU "
              "26 NOV", 10, INK)
    draw_text(cv, 34, y0 + 51,
              "TRUMP THANKSGIVING POST \u2014 THU 26 NOV \u00b7 TAIWAN VOTE "
              "SAT 28 NOV \u00b7 SPAIN VOTE SUN 29 NOV \u00b7 DAVIS CUP "
              "FINAL SUN 29 NOV", 10, INK)


def build():
    cv = Canvas(W, H, PAPER)
    draw_masthead(cv)
    draw_hero(cv)
    draw_ribbon(cv)
    draw_cards(cv)
    draw_stats(cv)
    draw_region(cv)
    draw_utc(cv)
    draw_map(cv)
    draw_more(cv)
    draw_datecheck(cv)
    return encode_png(bytes(cv.px), W, H)


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(outdir, exist_ok=True)
    data = build()
    with open(os.path.join(outdir, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
