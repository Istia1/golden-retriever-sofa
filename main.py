#!/usr/bin/env python3
"""Deny Everything: a golden retriever sitting proudly in exploded
sofa-cushion fluff, denying everything. Pure-stdlib cartoon renderer:
span-filled shapes on a 2x supersampled canvas, box-downsampled to a
1024x1024 PNG written to the output directory."""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
rows = [bytearray(W * 3) for _ in range(H)]


def C(hexs):
    return bytes((int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16)))


WALL = C("#F2E3C6")
FLOOR = C("#C98B5E")
FLOOR_LINE = C("#A96F45")
SOFA = C("#1F7A78")
SOFA_DARK = C("#175C5A")
SOFA_LIGHT = C("#2E9995")
INK = C("#3D2A18")
GOLD = C("#E8A33D")
GOLD_DARK = C("#C97B25")
CREAM = C("#F7E3BC")
FLUFF = C("#FFFFFF")
FLUFF_SHADE = C("#D9E2EC")
PINK = C("#E88CA0")


def span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W, int(x1))
    if x1 > x0:
        rows[y][x0 * 3:x1 * 3] = col * (x1 - x0)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * S), int(y1 * S)):
        span(y, x0 * S, x1 * S, col)


def ellipse(cx, cy, rx, ry, col):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, cx - dx, cx + dx, col)


def ellipse_o(cx, cy, rx, ry, col, outline=INK, w=5):
    ellipse(cx, cy, rx + w, ry + w, outline)
    ellipse(cx, cy, rx, ry, col)


def rrect(x0, y0, x1, y1, r, col):
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, col)


def rrect_o(x0, y0, x1, y1, r, col, outline=INK, w=5):
    rrect(x0 - w, y0 - w, x1 + w, y1 + w, r + w, outline)
    rrect(x0, y0, x1, y1, r, col)


def poly(points, col):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], col)


def line(x0, y0, x1, y1, w, col):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * S / 2))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, w / 2, col)


def arc(cx, cy, r, a0, a1, w, col):
    steps = 60
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


def fluff_blob(cx, cy, r):
    ellipse(cx + r * 0.18, cy + r * 0.22, r, r * 0.82, FLUFF_SHADE)
    ellipse(cx, cy, r, r * 0.82, FLUFF)


def fluff_cluster(cx, cy, r, seed):
    """Irregular drift of stuffing: overlapping puffs, not one snowball."""
    import random
    rng = random.Random(seed)
    for _ in range(9):
        a = rng.uniform(0, 6.283)
        d = rng.uniform(0, 0.75) * r
        fluff_blob(cx + d * math.cos(a), cy + d * 0.55 * math.sin(a),
                   r * rng.uniform(0.34, 0.55))
    fluff_blob(cx, cy, r * 0.52)


FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    " ": ["....."] * 7,
}


def text(x, y, s, scale, col):
    cx = x
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, px in enumerate(row):
                if px == "#":
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale, y + (gy + 1) * scale, col)
        cx += 6 * scale
    return cx - x


def scene():
    rect(0, 0, 1024, 1024, WALL)
    rect(0, 800, 1024, 1024, FLOOR)
    for x in range(0, 1025, 128):
        line(x, 800, x - 60, 1024, 4, FLOOR_LINE)
    line(0, 800, 1024, 800, 5, FLOOR_LINE)

    # sofa
    rrect_o(120, 300, 904, 660, 70, SOFA)
    rrect(170, 350, 470, 620, 50, SOFA_LIGHT)
    rrect(554, 350, 854, 620, 50, SOFA_LIGHT)
    rrect_o(110, 640, 914, 810, 40, SOFA_DARK)
    rrect_o(70, 440, 235, 790, 60, SOFA)
    rrect_o(789, 440, 954, 790, 60, SOFA)
    rect(150, 810, 190, 860, INK)
    rect(834, 810, 874, 860, INK)

    # intact left cushion
    rrect_o(235, 585, 495, 715, 35, SOFA_LIGHT)

    # exploded cushion the dog sits in: torn cover flaps + fluff mound
    poly([(300, 720), (330, 590), (420, 660), (470, 575), (560, 720)], SOFA_DARK)
    poly([(480, 720), (560, 580), (650, 665), (720, 585), (800, 720)], SOFA_DARK)
    for x in range(345, 780, 36):  # ripped stitching
        line(x, 700, x + 16, 700, 5, CREAM)
    fluff_cluster(370, 675, 105, 11)
    fluff_cluster(665, 660, 120, 12)
    fluff_cluster(520, 720, 130, 13)

    # tail behind body
    arc(660, 760, 120, -30, 130, 46, GOLD)
    fluff_blob(762, 700, 34)

    # dog body sitting proudly in the middle
    ellipse_o(512, 705, 195, 125, GOLD)
    ellipse_o(512, 555, 150, 185, GOLD)
    ellipse(512, 600, 95, 135, CREAM)
    rrect_o(425, 630, 482, 805, 26, GOLD)
    rrect_o(542, 630, 599, 805, 26, GOLD)
    ellipse_o(453, 812, 48, 26, CREAM)
    ellipse_o(571, 812, 48, 26, CREAM)
    for x in (438, 453, 468, 556, 571, 586):
        line(x, 800, x, 822, 4, INK)

    # head
    ellipse_o(388, 375, 56, 115, GOLD_DARK)
    ellipse_o(636, 375, 56, 115, GOLD_DARK)
    ellipse_o(512, 335, 138, 128, GOLD)
    ellipse(512, 405, 80, 56, CREAM)
    ellipse_o(512, 378, 31, 21, INK, outline=INK, w=2)
    line(512, 398, 512, 416, 5, INK)
    # smug asymmetric smirk, mouth firmly shut
    arc(492, 410, 22, 20, 140, 6, INK)
    arc(540, 404, 26, 25, 165, 7, INK)
    # half-lidded side-eye: pupils slid away from the wreckage
    for ex in (452, 572):
        ellipse_o(ex, 322, 27, 24, FLUFF, w=4)
        ellipse(ex - 13, 326, 11, 13, INK)
        ellipse(ex - 17, 320, 4, 5, FLUFF)
        rect(ex - 30, 292, ex + 30, 312, GOLD)          # heavy lid
        line(ex - 28, 313, ex + 28, 309, 8, INK)        # lid line
    # raised innocent brows
    arc(452, 278, 34, 205, 335, 7, GOLD_DARK)
    arc(572, 278, 34, 205, 335, 7, GOLD_DARK)
    ellipse(408, 392, 24, 14, PINK)
    ellipse(616, 392, 24, 14, PINK)
    # evidence: fluff hat + one tuft stuck on the nose
    fluff_cluster(512, 212, 62, 21)
    fluff_blob(548, 362, 17)

    # speech bubble: the denial, in writing
    poly([(640, 192), (592, 295), (700, 200)], FLUFF)
    line(640, 192, 592, 295, 6, INK)
    line(592, 295, 700, 200, 6, INK)
    rrect_o(515, 45, 990, 208, 42, FLUFF, w=6)
    text(572, 74, "IT EXPLODED.", 5, INK)
    text(542, 136, "I SAW NOTHING.", 5, INK)

    # fluff drifts in front of the paws and all over the room
    fluff_cluster(400, 838, 78, 31)
    fluff_cluster(640, 845, 84, 32)
    for cx, cy, r, sd in ((185, 895, 72, 33), (855, 890, 76, 34),
                           (140, 755, 48, 35), (885, 740, 52, 36),
                           (255, 465, 42, 37), (805, 415, 46, 38),
                           (205, 210, 36, 39), (150, 330, 30, 40)):
        fluff_cluster(cx, cy, r, sd)
    # the empty cushion shell, discarded on the floor, still spilling
    poly([(770, 905), (815, 800), (905, 815), (945, 905)], SOFA_DARK)
    poly([(792, 895), (828, 822), (892, 832), (922, 895)], SOFA_LIGHT)
    fluff_cluster(858, 905, 58, 41)
    # torn cover draped over the left arm
    poly([(95, 470), (210, 445), (225, 585), (170, 540), (130, 600),
          (100, 545)], SOFA_DARK)
    fluff_blob(165, 520, 30)

    # airborne tufts with motion ticks
    for cx, cy in ((300, 300), (735, 300), (180, 520), (850, 540)):
        fluff_blob(cx, cy, 22)
        line(cx - 44, cy - 14, cx - 26, cy - 6, 5, FLUFF_SHADE)
        line(cx - 46, cy + 8, cx - 27, cy + 8, 5, FLUFF_SHADE)


def downsample():
    out = []
    for y in range(1024):
        r0, r1 = rows[2 * y], rows[2 * y + 1]
        row = bytearray(1024 * 3)
        for x in range(1024):
            i, j = x * 6, x * 3
            row[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
            row[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
            row[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
        out.append(bytes(row))
    return out


def write_png(path, img_rows):
    raw = b"".join(b"\x00" + r for r in img_rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    scene()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = "."
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample())
    os.chmod(path, 0o644)
    print(f"wrote {path} {size} bytes")


if __name__ == "__main__":
    main()
