#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Procedural editorial cartoon, pure stdlib. Draws a golden retriever sitting
proudly in the exploded fluff of a sofa cushion, denying everything, and
writes a 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2                      # supersampling factor for anti-aliasing
W = H = 1024
OUT = "/output/entry.png"

# palette -----------------------------------------------------------------
INK    = (59, 36, 22)       # warm brown outline
WALL   = (243, 226, 199)
WALL_D = (232, 208, 172)
FLOOR  = (176, 122, 79)
FLOOR_D= (150, 100, 62)
RUG    = (178, 62, 52)
RUG_D  = (148, 46, 40)
SOFA   = (31, 111, 120)
SOFA_D = (22, 82, 92)
SOFA_L = (47, 138, 148)
PILLOW = (217, 79, 61)
PILLOW_D = (184, 58, 44)
GOLD   = (232, 163, 61)
GOLD_D = (201, 122, 36)
GOLD_L = (245, 190, 96)
CREAM  = (255, 241, 214)
FLUFF  = (255, 255, 255)
FLUFF_S= (201, 214, 232)    # fluff shadow
FLUFF_M= (226, 234, 246)
NOSE   = (43, 30, 28)
PINK   = (240, 150, 140)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, c):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0); x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, c):
        for yy in range(int(y), int(y + h)):
            self.span(yy, int(x), int(x + w) - 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, int(cx - dx), int(cx + dx), c)

    def polygon(self, pts, c):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if yy1 == yy2:
                    continue
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[i]), int(xs[i + 1]), c)

    def line(self, p1, p2, width, c):
        (x1, y1), (x2, y2) = p1, p2
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, c)

    def polyline(self, pts, width, c, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, width, c)


def S(v):
    return v * SS


def pts(raw):
    return [(S(x), S(y)) for x, y in raw]


def smooth(raw, samples=10):
    """Closed Catmull-Rom spline through raw points (1024-space)."""
    n = len(raw)
    out = []
    for i in range(n):
        p0, p1, p2, p3 = raw[i - 1], raw[i], raw[(i + 1) % n], raw[(i + 2) % n]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    return out


def rot_ellipse_pts(cx, cy, rx, ry, deg, n=48):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + rx * math.cos(t) * ca - ry * math.sin(t) * sa,
             cy + rx * math.cos(t) * sa + ry * math.sin(t) * ca)
            for t in [2 * math.pi * i / n for i in range(n)]]


def shape(cv, raw, fill, outline=None, width=7, smooth_it=True):
    p = smooth(raw) if smooth_it else raw
    cv.polygon(pts(p), fill)
    if outline:
        cv.polyline(pts(p), S(width), outline, close=True)


def ell(cv, cx, cy, rx, ry, fill, outline=None, width=7, deg=0):
    if deg:
        p = rot_ellipse_pts(cx, cy, rx, ry, deg)
        cv.polygon(pts(p), fill)
        if outline:
            cv.polyline(pts(p), S(width), outline, close=True)
    else:
        cv.ellipse(S(cx), S(cy), S(rx), S(ry), fill)
        if outline:
            p = rot_ellipse_pts(cx, cy, rx, ry, 0)
            cv.polyline(pts(p), S(width), outline, close=True)


def puff(cv, cx, cy, r, seed=0):
    """One cloud of cushion fluff: shadow blobs, white blobs, inner arcs."""
    blobs = [(0, 0, 1.0), (-0.62, 0.18, 0.66), (0.62, 0.16, 0.7),
             (-0.3, -0.42, 0.62), (0.34, -0.4, 0.58), (0, 0.34, 0.72)]
    for dx, dy, k in blobs:
        cv.ellipse(S(cx + dx * r), S(cy + dy * r + r * 0.16),
                   S(r * k), S(r * k * 0.82), FLUFF_S)
    for dx, dy, k in blobs:
        cv.ellipse(S(cx + dx * r), S(cy + dy * r),
                   S(r * k), S(r * k * 0.82), FLUFF)
    # soft inner shading arcs
    for dx, dy, k in blobs[1:3]:
        p = [(cx + dx * r + k * r * 0.55 * math.cos(t),
              cy + dy * r + k * r * 0.45 * math.sin(t))
             for t in [math.radians(a) for a in range(20, 161, 14)]]
        cv.polyline(pts(p), S(4), FLUFF_M)


# 5x7 bitmap font (uppercase) ---------------------------------------------
FONT = {
    'A': ["01110","10001","10001","11111","10001","10001","10001"],
    'C': ["01110","10001","10000","10000","10000","10001","01110"],
    'D': ["11100","10010","10001","10001","10001","10010","11100"],
    'E': ["11111","10000","10000","11110","10000","10000","11111"],
    'H': ["10001","10001","10001","11111","10001","10001","10001"],
    'I': ["01110","00100","00100","00100","00100","00100","01110"],
    'L': ["10000","10000","10000","10000","10000","10000","11111"],
    'N': ["10001","11001","10101","10011","10001","10001","10001"],
    'O': ["01110","10001","10001","10001","10001","10001","01110"],
    'P': ["11110","10001","10001","11110","10000","10000","10000"],
    'S': ["01111","10000","10000","01110","00001","00001","11110"],
    'T': ["11111","00100","00100","00100","00100","00100","00100"],
    'V': ["10001","10001","10001","10001","10001","01010","00100"],
    'W': ["10001","10001","10001","10101","10101","10101","01010"],
    'Y': ["10001","10001","01010","00100","00100","00100","00100"],
    '.': ["00000","00000","00000","00000","00000","01100","01100"],
    ' ': ["00000"] * 7,
}


def text(cv, s, cx, y, scale, c):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == '1':
                    cv.rect(S(x + col * scale), S(y + row * scale),
                            S(scale), S(scale), c)
        x += 6 * scale


def draw():
    cv = Canvas(W * SS, H * SS)

    # room ----------------------------------------------------------------
    cv.rect(0, 0, S(W), S(712), WALL)
    for i in range(9):  # faint wallpaper stripes
        if i % 2 == 0:
            cv.rect(S(i * 128), 0, S(64), S(712), WALL_D)
    cv.rect(0, S(712), S(W), S(18), (250, 244, 230))          # baseboard
    cv.rect(0, S(730), S(W), S(H - 730), FLOOR)
    for i, y in enumerate(range(730, H, 58)):                 # floor planks
        cv.rect(0, S(y), S(W), S(5), FLOOR_D)
        for x in range((i % 3) * 220, W, 660):
            cv.rect(S(x), S(y), S(5), S(58), FLOOR_D)
    ell(cv, 512, 918, 430, 86, RUG, INK, 6)                   # rug
    ell(cv, 512, 918, 372, 64, RUG_D)
    ell(cv, 512, 918, 300, 44, RUG)

    # crooked picture frame, top left
    frame = [(96, 92), (300, 66), (326, 252), (122, 278)]
    shape(cv, frame, (120, 78, 46), INK, 6, smooth_it=False)
    inner = [(118, 112), (282, 90), (302, 232), (140, 254)]
    shape(cv, inner, (250, 244, 230), None, smooth_it=False)
    ell(cv, 212, 196, 34, 27, GOLD_D, None, deg=-8)           # paw print art
    for dx, dy in [(-42, -34), (-15, -48), (14, -48), (42, -32)]:
        ell(cv, 212 + dx, 196 + dy, 13, 17, GOLD_D, None, deg=dx // 3)

    # sofa ----------------------------------------------------------------
    for x in (168, 820):                                      # legs
        cv.rect(S(x), S(792), S(34), S(66), (92, 58, 34))
    shape(cv, [(128, 392), (170, 336), (854, 336), (896, 392),
               (896, 640), (128, 640)], SOFA, INK, 8)         # back
    shape(cv, [(176, 398), (196, 372), (486, 372), (500, 398),
               (500, 606), (176, 606)], SOFA_L, SOFA_D, 6)    # back cushion L
    shape(cv, [(524, 398), (538, 372), (828, 372), (848, 398),
               (848, 606), (524, 606)], SOFA_L, SOFA_D, 6)    # back cushion R
    shape(cv, [(120, 600), (904, 600), (904, 806), (120, 806)],
          SOFA, INK, 8)                                       # seat base
    shape(cv, [(104, 520), (140, 472), (232, 472), (258, 520),
               (258, 792), (196, 820), (128, 792), (104, 700)],
          SOFA, INK, 8)                                       # arm L
    shape(cv, [(766, 520), (792, 472), (884, 472), (920, 520),
               (920, 700), (896, 792), (828, 820), (766, 792)],
          SOFA, INK, 8)                                       # arm R
    ell(cv, 181, 492, 62, 30, SOFA_L, SOFA_D, 5)
    ell(cv, 843, 492, 62, 30, SOFA_L, SOFA_D, 5)

    # intact pillow, left, slightly squashed
    shape(cv, [(252, 520), (330, 492), (392, 530), (386, 632),
               (316, 660), (254, 628)], PILLOW, INK, 7)
    shape(cv, [(282, 548), (330, 530), (364, 556), (358, 612),
               (314, 628), (284, 602)], PILLOW_D, None)

    # exploded cushion: torn fabric flaps under the fluff mound
    shape(cv, [(300, 700), (360, 612), (430, 676), (470, 600),
               (512, 688), (556, 600), (600, 676), (664, 612),
               (724, 700), (700, 764), (324, 764)], SOFA_D, INK, 7,
          smooth_it=False)
    # a sprung spring, right of the dog
    spring = [(716 + 26 * math.sin(t * 2.4), 640 - t * 26)
              for t in [i * 0.55 for i in range(13)]]
    cv.polyline(pts(spring), S(7), (120, 124, 132))

    # tail, wagging out to the right, fluff stuck to it
    shape(cv, [(630, 690), (752, 726), (852, 690), (902, 596),
               (906, 508), (856, 500), (826, 592), (756, 640),
               (648, 636)], GOLD, INK, 7)
    shape(cv, [(848, 556), (856, 500), (906, 508), (902, 596),
               (884, 620)], GOLD_L, None)

    # dog body, sitting proudly -------------------------------------------
    shape(cv, [(512, 452), (618, 500), (664, 620), (652, 736),
               (560, 772), (464, 772), (372, 736), (360, 620),
               (406, 500)], GOLD, INK, 8)                     # torso/haunches
    # front legs planted in the fluff, cream chest between them
    for x0, x1 in [(438, 492), (532, 586)]:
        shape(cv, [(x0, 596), (x0 + 8, 556), (x1 - 8, 556), (x1, 596),
                   (x1, 748), (x0, 748)], GOLD, INK, 7)
    shape(cv, [(512, 486), (554, 542), (558, 662), (538, 748),
               (486, 748), (466, 662), (470, 542)], CREAM, None)  # chest
    for i in range(4):                                        # chest fluff zigzag
        y = 566 + i * 42
        cv.polyline(pts([(490, y), (512, y + 20), (534, y)]), S(5), GOLD_L)
    # haunch curves
    cv.polyline(pts(smooth([(392, 640), (430, 700), (486, 724)])),
                S(6), GOLD_D)
    cv.polyline(pts(smooth([(632, 640), (594, 700), (538, 724)])),
                S(6), GOLD_D)

    # ears (behind head)
    shape(cv, [(408, 268), (344, 300), (330, 430), (372, 520),
               (430, 492), (442, 368)], GOLD_D, INK, 7)
    shape(cv, [(616, 268), (680, 300), (694, 430), (652, 520),
               (594, 492), (582, 368)], GOLD_D, INK, 7)
    shape(cv, [(396, 330), (366, 380), (378, 468), (412, 446),
               (416, 362)], GOLD, None)
    shape(cv, [(628, 330), (658, 380), (646, 468), (612, 446),
               (608, 362)], GOLD, None)

    # head, chin up
    shape(cv, [(512, 208), (612, 238), (648, 340), (612, 452),
               (540, 502), (484, 502), (412, 452), (376, 340),
               (412, 238)], GOLD, INK, 8)
    ell(cv, 512, 252, 92, 44, GOLD_L)                         # forehead sheen
    # muzzle
    shape(cv, [(512, 372), (588, 392), (596, 452), (552, 496),
               (472, 496), (428, 452), (436, 392)], CREAM, INK, 6)
    ell(cv, 512, 404, 44, 30, NOSE, INK, 5)                   # nose
    ell(cv, 496, 394, 15, 9, (255, 255, 255))                 # nose shine
    cv.line((S(512), S(432)), (S(512), S(458)), S(6), INK)
    # smug little smirk, off to one side
    cv.polyline(pts(smooth([(470, 462), (512, 478), (562, 456)])),
                S(7), INK)
    cv.polyline(pts(smooth([(562, 456), (578, 444)])), S(6), INK)
    for x, y in [(452, 438), (468, 450), (556, 438), (572, 450)]:
        ell(cv, x, y, 4, 4, INK)                             # whisker dots
    ell(cv, 424, 420, 26, 15, PINK)                           # cheeks
    ell(cv, 600, 420, 26, 15, PINK)

    # eyes: half-lidded side-eye, looking away from the wreckage
    for cx in (452, 572):
        ell(cv, cx, 338, 34, 30, (255, 255, 255), INK, 6)
        ell(cv, cx - 14, 344, 15, 17, NOSE)                   # pupil, far left
        ell(cv, cx - 19, 337, 5, 6, (255, 255, 255))
        shape(cv, [(cx - 36, 322), (cx, 306), (cx + 36, 322),
                   (cx + 30, 336), (cx, 326), (cx - 30, 336)],
              GOLD, INK, 5)                                  # heavy eyelid
    # raised innocent brows
    cv.polyline(pts(smooth([(414, 288), (452, 272), (492, 286)])), S(9), GOLD_D)
    cv.polyline(pts(smooth([(532, 286), (572, 272), (610, 288)])), S(9), GOLD_D)

    # torn cushion fabric, jagged tips that will poke through the fluff
    for flap in [[(292, 780), (316, 668), (342, 716), (366, 648),
                  (398, 780)],
                 [(732, 780), (708, 668), (682, 716), (658, 648),
                  (626, 780)]]:
        shape(cv, flap, SOFA_D, INK, 6, smooth_it=False)
    # the fluff mound the dog is planted in (over body base, under paws' top)
    for cx, cy, r in [(330, 716, 74), (420, 748, 84), (512, 762, 92),
                      (606, 748, 84), (694, 716, 74), (372, 676, 58),
                      (652, 676, 58)]:
        puff(cv, cx, cy, r)
    for cx in (465, 559):                                     # paws sunk in fluff
        ell(cv, cx, 748, 46, 26, GOLD_L, INK, 6)
        for dx in (-16, 0, 16):
            cv.polyline(pts(smooth([(cx + dx, 732), (cx + dx, 746),
                                    (cx + dx, 756)])), S(4), INK)
        puff(cv, cx, 778, 30)

    # tail-wag motion arcs: the tail is not denying anything
    for r in (46, 74):
        arc = [(878 + r * math.cos(t), 548 + r * math.sin(t))
               for t in [math.radians(a) for a in range(-58, 24, 8)]]
        cv.polyline(pts(arc), S(6), GOLD_D)

    # fluff hat + fluff on the nose: the denial is not holding up
    puff(cv, 478, 202, 54)
    puff(cv, 420, 228, 34)
    puff(cv, 576, 222, 30)
    puff(cv, 548, 398, 20)

    # fluff everywhere else
    for cx, cy, r in [(196, 640, 52), (838, 636, 56), (150, 756, 62),
                      (884, 762, 66), (268, 856, 70), (756, 862, 74),
                      (512, 896, 60), (120, 896, 54), (920, 900, 56),
                      (300, 300, 34), (724, 300, 30), (180, 452, 36),
                      (858, 440, 34), (392, 128, 30), (640, 150, 26)]:
        puff(cv, cx, cy, r)
    # drifting single feathers of stuffing
    for cx, cy, deg in [(262, 392, 24), (756, 392, -30), (330, 540, 40),
                        (700, 540, -42), (452, 96, 18), (238, 792, -20),
                        (792, 800, 26), (604, 84, -16)]:
        ell(cv, cx, cy, 30, 11, FLUFF, FLUFF_S, 4, deg=deg)

    # speech bubble ---------------------------------------------------------
    bubble = [(560, 62), (944, 62), (976, 94), (976, 216), (944, 248),
              (560, 248), (528, 216), (528, 94)]
    shape(cv, bubble, (255, 255, 255), INK, 7, smooth_it=False)
    shape(cv, [(600, 244), (648, 244), (600, 368)], (255, 255, 255),
          None, smooth_it=False)                              # bubble tail
    cv.line((S(600), S(246)), (S(600), S(368)), S(7), INK)
    cv.line((S(600), S(368)), (S(648), S(246)), S(7), INK)
    text(cv, "I HAVE NO IDEA", 752, 92, 5, INK)
    text(cv, "HOW THIS", 752, 140, 5, INK)
    text(cv, "HAPPENED.", 752, 188, 5, INK)

    return cv


def downscale(cv):
    """Box-average SS x SS blocks down to 1024x1024 RGB bytes."""
    src, sw = cv.buf, cv.w
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i = (y * SS * sw + x * SS) * 3
            o = (y * W + x) * 3
            for ch in range(3):
                out[o + ch] = (src[i + ch] + src[i + 3 + ch]
                               + src[i + sw * 3 + ch]
                               + src[i + sw * 3 + 3 + ch]) // 4
    return bytes(out)


def write_png(path, rgb):
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    cv = draw()
    write_png(OUT, downscale(cv))


if __name__ == "__main__":
    main()
