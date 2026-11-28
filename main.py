#!/usr/bin/env python3
"""THE DAILY SIGNAL - Friday 27 November 2026.

A program-drawn newspaper front page that sums up one day of world news
in a single 1024x1024 PNG. Standard library only: the file carries its
own PNG encoder (zlib + struct) and a hand-set 5x7 bitmap typeface,
renders at double size and box-downsamples so edges stay smooth.
Deterministic by construction: no clock, no randomness, no network,
no input files. Output directory is resolved FIRST, before any drawing:
$MAKEFUN_OUTPUT_DIR when set, otherwise /output.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- typeface
# 5 wide, 7 tall glyphs; '#' marks an inked pixel.
GLYPHS = {
    'A': (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'B': ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    'C': (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    'D': ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    'E': ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    'F': ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    'G': (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    'H': ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'I': ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    'J': ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    'K': ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    'L': ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    'M': ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    'N': ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    'O': (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'P': ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    'Q': (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    'R': ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    'S': (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    'T': ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    'U': ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'V': ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    'W': ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    'X': ("#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"),
    'Y': ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    'Z': ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    '0': (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    '1': ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", "#####"),
    '2': (".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"),
    '3': ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    '4': ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    '5': ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    '6': (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    '7': ("#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."),
    '8': (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    '9': (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    ' ': (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    '.': (".....", ".....", ".....", ".....", ".....", ".....", "..#.."),
    ',': (".....", ".....", ".....", ".....", ".....", "..#..", ".#..."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    '-': (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    ':': (".....", "..#..", ".....", ".....", ".....", "..#..", "....."),
    '!': ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    '?': (".###.", "#...#", "....#", "..##.", "..#..", ".....", "..#.."),
    '%': ("##..#", "##.#.", "....#", "...#.", "..#..", ".#...", "#..##"),
    '$': ("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."),
    '+': (".....", ".....", "..#..", ".###.", "..#..", ".....", "....."),
    '/': ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    '(': ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ')': (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    '&': (".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"),
    '\u00b0': (".##..", "#..#.", ".##..", ".....", ".....", ".....", "....."),
    '\u00b7': (".....", ".....", ".....", "..#..", ".....", ".....", "....."),
    '\u2022': (".....", ".....", ".###.", ".###.", ".###.", ".....", "....."),
    '\u2019': ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
}

STEP = 6  # advance per character, in font pixels


def measure(text, scale):
    return 0.0 if not text else (len(text) * STEP - 1) * scale


def wrapped(text, scale, width):
    lines, current = [], ""
    for word in text.split():
        trial = (current + " " + word) if current else word
        if measure(trial, scale) <= width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines

# ------------------------------------------------------------------- canvas
SS = 2
SIZE = 1024
DW = SIZE * SS

PAPER = (247, 242, 230)
INK = (22, 19, 15)
CRIMSON = (178, 42, 34)
SLATE = (102, 97, 86)
HAIRLINE = (199, 192, 173)
FOG = (159, 153, 139)
WATER = (172, 203, 219)
GRASS = (143, 163, 120)
AMBER = (219, 118, 38)
NAVY = (38, 64, 110)


class Page:
    def __init__(self):
        self.buf = bytearray(DW * DW * 3)
        row = bytes(PAPER) * DW
        for y in range(DW):
            self.buf[y * DW * 3:(y + 1) * DW * 3] = row

    def _put(self, dx, dy, col):
        if 0 <= dx < DW and 0 <= dy < DW:
            i = (dy * DW + dx) * 3
            self.buf[i:i + 3] = bytes(col)

    def box(self, x, y, w, h, col):
        x0, y0 = max(0, int(round(x * SS))), max(0, int(round(y * SS)))
        x1, y1 = min(DW, int(round((x + w) * SS))), min(DW, int(round((y + h) * SS)))
        if x1 <= x0 or y1 <= y0:
            return
        seg = bytes(col) * (x1 - x0)
        for dy in range(y0, y1):
            i = (dy * DW + x0) * 3
            self.buf[i:i + (x1 - x0) * 3] = seg

    def dot(self, cx, cy, r, col):
        rr = (r * SS) ** 2
        for dy in range(max(0, int((cy - r) * SS) - 1), min(DW, int((cy + r) * SS) + 2)):
            for dx in range(max(0, int((cx - r) * SS) - 1), min(DW, int((cx + r) * SS) + 2)):
                if (dx - cx * SS) ** 2 + (dy - cy * SS) ** 2 <= rr:
                    self._put(dx, dy, col)

    def stroke(self, x0, y0, x1, y1, col, thick=2.0):
        n = max(2, int(max(abs(x1 - x0), abs(y1 - y0)) * SS * 2))
        for i in range(n + 1):
            t = i / n
            self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, thick / 2, col)

    def circle(self, cx, cy, r, col, thick=2.0):
        steps = max(72, int(2 * math.pi * r * 2))
        for i in range(steps + 1):
            a = 2 * math.pi * i / steps
            self.dot(cx + r * math.cos(a), cy + r * math.sin(a), thick / 2, col)

    def oval(self, cx, cy, rx, ry, col, thick=2.0):
        steps = max(72, int(2 * math.pi * max(rx, ry) * 2))
        for i in range(steps + 1):
            a = 2 * math.pi * i / steps
            self.dot(cx + rx * math.cos(a), cy + ry * math.sin(a), thick / 2, col)

    def fill_poly(self, pts, col):
        lo = int(min(p[1] for p in pts) * SS)
        hi = int(max(p[1] for p in pts) * SS) + 1
        n = len(pts)
        for dy in range(max(0, lo), min(DW, hi)):
            ly = dy / SS
            hits = []
            for i in range(n):
                xa, ya = pts[i]
                xb, yb = pts[(i + 1) % n]
                if (ya <= ly < yb) or (yb <= ly < ya):
                    hits.append(xa + (ly - ya) * (xb - xa) / (yb - ya))
            hits.sort()
            for k in range(0, len(hits) - 1, 2):
                self.box(hits[k], ly, hits[k + 1] - hits[k], 1.0 / SS + 0.01, col)

    def say(self, x, y, text, scale, col, bold=False, align="left"):
        w = measure(text, scale)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        for ch in text:
            glyph = GLYPHS.get(ch, GLYPHS[' '])
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == '#':
                        self.box(x + gx * scale, y + gy * scale, scale, scale, col)
                        if bold:
                            self.box(x + gx * scale + scale * 0.4, y + gy * scale,
                                     scale, scale, col)
            x += STEP * scale
        return w

    def say_fit(self, x, y, text, width, scale, col, bold=False, align="left"):
        while scale > 0.5 and measure(text, scale) > width:
            scale -= 0.05
        return self.say(x, y, text, scale, col, bold=bold, align=align)

    def shrink(self):
        out = bytearray(SIZE * SIZE * 3)
        src = self.buf
        for y in range(SIZE):
            r0, r1 = (2 * y) * DW * 3, (2 * y + 1) * DW * 3
            o = y * SIZE * 3
            for x in range(SIZE):
                i0, i1, j = r0 + 6 * x, r1 + 6 * x, o + 3 * x
                for c in range(3):
                    out[j + c] = (src[i0 + c] + src[i0 + c + 3] +
                                  src[i1 + c] + src[i1 + c + 3]) // 4
        return bytes(out)


def encode_png(rgb, w, h):
    def chunk(tag, data):
        body = struct.pack(">I", len(data)) + tag + data
        return body + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))

# ------------------------------------------------------------- illustrations
def draw_ship_scene(pg, cx, cy):
    """Lead picture: a bulk carrier under a jet arc in the Gulf of Oman."""
    # sea
    pg.box(cx - 150, cy + 52, 300, 66, WATER)
    for wy in (cy + 66, cy + 84, cy + 102):
        for wx in range(-138, 130, 34):
            pg.stroke(cx + wx, wy, cx + wx + 18, wy, NAVY, 1.6)
    # hull and superstructure
    pg.fill_poly([(cx - 118, cy + 30), (cx + 118, cy + 30),
                  (cx + 92, cy + 56), (cx - 92, cy + 56)], INK)
    pg.box(cx - 118, cy + 24, 236, 7, CRIMSON)
    pg.box(cx + 62, cy - 6, 34, 30, INK)
    pg.box(cx + 70, cy + 2, 8, 8, PAPER)
    pg.box(cx + 84, cy + 2, 8, 8, PAPER)
    for bx in (-96, -58, -20, 18):
        pg.box(cx + bx, cy + 8, 30, 16, SLATE)
    pg.stroke(cx - 104, cy + 24, cx - 104, cy - 26, INK, 3.0)
    pg.stroke(cx - 104, cy - 26, cx - 78, cy + 2, INK, 2.0)
    # jet arc and burst at the stern
    arc = []
    for i in range(31):
        t = i / 30
        arc.append((cx - 148 + t * 118, cy - 96 + 62 * t * t))
    for a, b in zip(arc, arc[1:]):
        pg.stroke(a[0], a[1], b[0], b[1], CRIMSON, 3.4)
    bx, by = cx - 26, cy - 28
    for a in range(0, 360, 40):
        pg.stroke(bx, by, bx + 15 * math.cos(math.radians(a)),
                  by + 15 * math.sin(math.radians(a)), AMBER, 3.2)
    pg.dot(bx, by, 5, CRIMSON)
    # smoke from the stern
    for sx, sy, sr in ((-52, -44, 9), (-66, -58, 12), (-84, -70, 9)):
        pg.dot(cx + sx, cy + sy, sr, FOG)


def icon_ballot(pg, x, y):
    """Ballot box with a paper slip going in (Spain votes Sunday)."""
    pg.box(x + 14, y + 44, 64, 40, INK)
    pg.box(x + 8, y + 38, 76, 8, INK)
    pg.fill_poly([(x + 34, y + 2), (x + 58, y + 2), (x + 54, y + 38),
                  (x + 38, y + 38)], PAPER)
    pg.stroke(x + 34, y + 2, x + 58, y + 2, INK, 2.4)
    pg.stroke(x + 58, y + 2, x + 54, y + 38, INK, 2.4)
    pg.stroke(x + 34, y + 2, x + 38, y + 38, INK, 2.4)
    pg.stroke(x + 40, y + 14, x + 46, y + 20, CRIMSON, 3.0)
    pg.stroke(x + 46, y + 20, x + 54, y + 10, CRIMSON, 3.0)
    pg.box(x + 36, y + 58, 20, 12, PAPER)


def icon_virus(pg, x, y):
    """Spiked virus disc in a ring (Congo Ebola passes 12,000 cases)."""
    pg.circle(x + 46, y + 46, 30, INK, 3.6)
    for a in range(0, 360, 30):
        ex = x + 46 + 38 * math.cos(math.radians(a))
        ey = y + 46 + 38 * math.sin(math.radians(a))
        pg.stroke(x + 46, y + 46, ex, ey, CRIMSON, 3.0)
        pg.dot(ex, ey, 4.5, CRIMSON)
    pg.dot(x + 38, y + 38, 5, INK)
    pg.dot(x + 56, y + 52, 6, INK)
    pg.dot(x + 44, y + 60, 4, INK)


def icon_storm(pg, x, y):
    """Storm cloud, lightning bolt and a leaning power pole (US outages)."""
    for cx, cy, r in ((30, 30, 15), (52, 22, 19), (72, 32, 13)):
        pg.dot(x + cx, y + cy, r, SLATE)
    pg.box(x + 14, y + 28, 70, 12, SLATE)
    pg.fill_poly([(x + 50, y + 44), (x + 64, y + 44), (x + 52, y + 62),
                  (x + 64, y + 62), (x + 42, y + 88), (x + 48, y + 66),
                  (x + 38, y + 66)], AMBER)
    pg.stroke(x + 84, y + 48, x + 78, y + 88, INK, 3.4)
    pg.stroke(x + 66, y + 52, x + 92, y + 50, INK, 2.6)


def icon_scales(pg, x, y):
    """Scales of justice (Kenya cult leader convicted)."""
    pg.stroke(x + 46, y + 8, x + 46, y + 76, INK, 4.0)
    pg.stroke(x + 18, y + 18, x + 74, y + 18, INK, 3.4)
    pg.dot(x + 46, y + 8, 5, INK)
    for px in (18, 74):
        pg.stroke(px, y + 18, px - 10, y + 44, INK, 2.2)
        pg.stroke(px, y + 18, px + 10, y + 44, INK, 2.2)
        pg.fill_poly([(px - 14, y + 44), (px + 14, y + 44),
                      (px + 8, y + 54), (px - 8, y + 54)], CRIMSON)
    pg.box(x + 28, y + 78, 36, 7, INK)


def icon_flags(pg, x, y):
    """Two flags and a speech mark (Zelensky on Trump and Putin)."""
    pg.stroke(x + 22, y + 6, x + 22, y + 86, INK, 3.4)
    pg.box(x + 22, y + 8, 30, 11, (66, 110, 178))
    pg.box(x + 22, y + 19, 30, 11, (232, 190, 60))
    pg.stroke(x + 70, y + 6, x + 70, y + 86, INK, 3.4)
    pg.box(x + 70, y + 8, 30, 10, PAPER)
    pg.box(x + 70, y + 18, 30, 10, (66, 110, 178))
    pg.box(x + 70, y + 28, 30, 10, CRIMSON)
    pg.circle(x + 46, y + 66, 13, INK, 3.0)
    pg.dot(x + 41, y + 66, 2.6, INK)
    pg.dot(x + 51, y + 66, 2.6, INK)

def draw_plane(pg, x, y):
    """A grounded jet with a red cross over it (Europe's airline wave)."""
    pg.fill_poly([(x + 6, y + 52), (x + 62, y + 52), (x + 86, y + 40),
                  (x + 88, y + 48), (x + 70, y + 62), (x + 14, y + 62)],
                 SLATE)
    pg.fill_poly([(x + 40, y + 52), (x + 56, y + 30), (x + 66, y + 30),
                  (x + 58, y + 52)], SLATE)
    pg.fill_poly([(x + 12, y + 52), (x + 4, y + 34), (x + 14, y + 34),
                  (x + 22, y + 52)], SLATE)
    for wx in range(20, 78, 11):
        pg.dot(x + wx, y + 55, 2.4, PAPER)
    pg.stroke(x + 30, y + 78, x + 64, y + 78, INK, 3.0)
    pg.stroke(x + 66, y + 14, x + 84, y + 32, CRIMSON, 4.4)
    pg.stroke(x + 84, y + 14, x + 66, y + 32, CRIMSON, 4.4)


def draw_wave_marks(pg, x, y, n=5):
    """A row of short wave ticks used as a divider under the lead art."""
    for i in range(n):
        bx = x + i * 26
        pg.stroke(bx, y, bx + 8, y - 5, NAVY, 2.2)
        pg.stroke(bx + 8, y - 5, bx + 16, y, NAVY, 2.2)


# ---------------------------------------------------------------- front page
def story_block(pg, x, y, w, kicker, headline, deck, icon):
    icon(pg, x + 2, y + 6)
    tx, tw = x + 108, w - 108
    pg.say(tx, y + 2, kicker, 1.9, CRIMSON, bold=True)
    ly = y + 20
    for ln in wrapped(headline, 2.9, tw)[:2]:
        pg.say(tx, ly, ln, 2.9, INK, bold=True)
        ly += 25
    dy = y + 72
    for ln in wrapped(deck, 1.7, tw)[:2]:
        pg.say(tx, dy, ln, 1.7, INK)
        dy += 15


def compose():
    pg = Page()
    M, R = 36, SIZE - 36

    # masthead
    pg.box(M, 20, R - M, 5, INK)
    pg.say(SIZE / 2, 34, "THE DAILY SIGNAL", 10.0, INK, bold=True, align="center")
    pg.box(M, 118, R - M, 4, INK)
    pg.box(M, 126, R - M, 1.6, INK)
    pg.say(M, 134, "FRIDAY, 27 NOVEMBER 2026", 2.5, INK, bold=True)
    pg.say(R, 134, "GLOBAL EDITION", 2.5, INK, bold=True, align="right")
    pg.box(M, 160, R - M, 2.4, INK)

    # lead: the Iran blockade
    pg.say(M, 174, "GULF OF OMAN  \u00b7  IRAN BLOCKADE", 2.3, CRIMSON, bold=True)
    for i, ln in enumerate(("U.S. JET STOPS", "SECOND SHIP AT", "IRAN BLOCKADE")):
        pg.say(M, 198 + i * 64, ln, 7.2, INK, bold=True)
    deck = ("CENTCOM: A U.S. JET FIRED ON THE STERN OF THE PALAU-FLAGGED "
            "PACIFIC ARCHER AFTER IT RAN THE BLOCKADE OUT OF BANDAR ABBAS. "
            "TEHRAN CLAIMS COMMANDOS RETOOK TWO TANKERS - UNCONFIRMED.")
    dy = 398
    for ln in wrapped(deck, 2.1, 580):
        pg.say(M, dy, ln, 2.1, INK)
        dy += 22
    pg.say(M, 492, "SECOND SHIP DISABLED IN THE BLOCKADE.", 2.1, CRIMSON, bold=True)
    pg.stroke(636, 178, 636, 528, HAIRLINE, 2.0)
    draw_ship_scene(pg, 818, 300)
    draw_wave_marks(pg, 752, 428, 5)
    pg.say(818, 452, "PACIFIC ARCHER, STOPPED AT SEA", 1.9, SLATE, align="center")
    pg.box(M, 534, R - M, 2.0, INK)

    # markets strip
    pg.box(M, 546, R - M, 46, INK)
    pg.say_fit(SIZE / 2, 558,
               "MARKETS: SHANGHAI +3.74% \u00b7 STOCKS UP WORLDWIDE \u00b7 "
               "U.S. GOODS DEFICIT $149.5BN \u00b7 IMPORTS AT A RECORD",
               R - M - 28, 2.0, PAPER, bold=True, align="center")

    # story panels, row one
    PW = 458
    story_block(pg, M, 606, PW, "UKRAINE",
                "ZELENSKY CALLS PUTIN LABEL 'STRANGE'",
                "KYIV OFFERS A BLACK SEA CEASEFIRE; TRUMP MAY "
                "HOST PUTIN AT THE G20.", icon_flags)
    story_block(pg, 530, 606, PW, "SPAIN",
                "SPAIN VOTES SUNDAY, CONSERVATIVES AHEAD",
                "SNAP ELECTION ON HOUSING AND IMMIGRATION; "
                "VOX EYES POWER.", icon_ballot)
    pg.stroke(512, 602, 512, 706, HAIRLINE, 2.0)
    pg.box(M, 716, R - M, 1.6, HAIRLINE)

    # story panels, row two
    story_block(pg, M, 728, PW, "CONGO \u00b7 HEALTH",
                "EBOLA PASSES 12,000 CASES IN CONGO",
                "5,900 DEAD IN THE SECOND-LARGEST EBOLA "
                "OUTBREAK ON RECORD.", icon_virus)
    story_block(pg, 530, 728, PW, "UNITED STATES",
                "THANKSGIVING STORMS BLACK OUT 100,000S",
                "STORMS HIT BOTH COASTS; HUNDREDS OF "
                "THOUSANDS STILL DARK FRIDAY.", icon_storm)
    pg.stroke(512, 724, 512, 828, HAIRLINE, 2.0)
    pg.box(M, 838, R - M, 1.6, HAIRLINE)

    # bottom row: verdict panel + in brief
    story_block(pg, M, 850, PW, "KENYA \u00b7 JUSTICE",
                "CULT LEADER GUILTY OVER 123 MORE DEATHS",
                "A MALINDI COURT CONVICTS PAUL MACKENZIE OF "
                "MANSLAUGHTER.", icon_scales)
    bx = 530
    pg.say(bx, 852, "IN BRIEF", 1.9, CRIMSON, bold=True)
    briefs = ("NZ COALITION ONE SEAT SHORT; LUXON SEEKS A DEAL",
              "NORSE ATLANTIC HALTS FLIGHTS IN EUROPE AIRLINE WAVE",
              "GAZA STRIKES KILL AT LEAST FOUR ON FRIDAY",
              "TAIWAN HOLDS LOCAL ELECTIONS ON SATURDAY")
    by = 878
    for b in briefs:
        pg.say(bx, by, ">", 1.8, CRIMSON, bold=True)
        pg.say_fit(bx + 18, by, b, PW - 18, 1.75, INK)
        by += 20
    pg.stroke(512, 846, 512, 950, HAIRLINE, 2.0)

    # ticker
    pg.box(M, 962, R - M, 40, INK)
    pg.say_fit(SIZE / 2, 974,
               "MEXICO PROTESTS DEA TIP LINE \u2022 BRAZIL PICKS TRABUCO "
               "FOR FINANCE \u2022 SAP CONFIRMS SECURITY INCIDENT",
               R - M - 28, 1.75, PAPER, bold=True, align="center")
    return pg


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(outdir, exist_ok=True)
    data = encode_png(compose().shrink(), SIZE, SIZE)
    with open(os.path.join(outdir, "entry.png"), "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
