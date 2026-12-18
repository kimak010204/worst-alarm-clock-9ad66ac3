#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

A caption-free editorial cartoon drawn from scratch with the Python
standard library only.  The frantic little red alarm clock is ringing,
sweating, shouting and kicking with everything it has -- while the huge
orange cat, blissfully asleep on its pillow, stretches one lazy paw
across and holds the snooze button down.

No text, letters or numerals appear anywhere in the picture; the clock
face carries tick marks only.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor
W = H = SIZE * SS

# ---------------------------------------------------------------- palette
INK    = (38, 34, 64)       # deep indigo outline
NAVY   = (23, 55, 84)       # night wall, top
NAVY2  = (31, 92, 110)      # night wall, bottom
MOON   = (255, 232, 176)
CREAM  = (255, 246, 224)
FLOOR  = (18, 52, 72)
RUG    = (31, 111, 120)
RUG2   = (24, 92, 102)
RED    = (226, 63, 52)      # clock body
RED_D  = (178, 40, 38)
GOLD   = (255, 190, 64)     # bells
GOLD_D = (232, 150, 40)
ORANGE = (242, 140, 40)     # cat
ORANGE_D = (205, 102, 24)   # cat stripes
BELLY  = (255, 226, 184)
PINK   = (244, 130, 150)
TEAL   = (21, 154, 156)     # blanket
TEAL_D = (14, 118, 122)
PILLOW = (223, 243, 245)
PILLOW_D = (168, 214, 222)
SWEAT  = (120, 205, 245)
WHITE  = (255, 255, 255)


class Canvas:
    """Tiny RGB rasteriser working in 1024-space, stored supersampled."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    # -- low level -----------------------------------------------------
    def _span(self, y, x0, x1, col):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(col) * n

    def gradient(self, top, bottom):
        for y in range(H):
            t = y / (H - 1)
            col = tuple(round(top[k] + (bottom[k] - top[k]) * t)
                        for k in range(3))
            self._span(y, 0, W - 1, col)

    # -- shapes (all coordinates in 1024-space) ------------------------
    def rect(self, x0, y0, x1, y1, col):
        for y in range(round(y0 * SS), round(y1 * SS)):
            self._span(y, round(x0 * SS), round(x1 * SS) - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, angle=0.0):
        a = math.radians(angle)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.hypot(rx, ry) + 2
        y_lo = max(0, int((cy - ext) * SS))
        y_hi = min(H - 1, int((cy + ext) * SS))
        for Y in range(y_lo, y_hi + 1):
            dy = (Y + 0.5) / SS - cy
            # solve for dx range of the rotated ellipse on this row
            # (dx*ca + dy*sa)^2/rx^2 + (-dx*sa + dy*ca)^2/ry^2 <= 1
            A = (ca / rx) ** 2 + (sa / ry) ** 2
            B = 2 * dy * (ca * sa / rx ** 2 - sa * ca / ry ** 2)
            C = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            root = math.sqrt(disc)
            dx0 = (-B - root) / (2 * A)
            dx1 = (-B + root) / (2 * A)
            self._span(Y, round((cx + dx0) * SS), round((cx + dx1) * SS), col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def ring(self, cx, cy, r, width, col, a0=0.0, a1=360.0):
        steps = max(24, int(abs(a1 - a0) * r / 90))
        pts = []
        for i in range(steps + 1):
            t = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
        self.polyline(pts, width, col)

    def polygon(self, pts, col):
        ys = [p[1] for p in pts]
        y_lo = max(0, int(min(ys) * SS))
        y_hi = min(H - 1, int(max(ys) * SS))
        n = len(pts)
        for Y in range(y_lo, y_hi + 1):
            y = (Y + 0.5) / SS
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(Y, round(xs[i] * SS), round(xs[i + 1] * SS), col)

    def line(self, x0, y0, x1, y1, width, col):
        r = width / 2
        pad = r + 2
        X0 = max(0, int((min(x0, x1) - pad) * SS))
        X1 = min(W - 1, int((max(x0, x1) + pad) * SS))
        Y0 = max(0, int((min(y0, y1) - pad) * SS))
        Y1 = min(H - 1, int((max(y0, y1) + pad) * SS))
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy or 1.0
        for Y in range(Y0, Y1 + 1):
            y = (Y + 0.5) / SS
            run_start = None
            for X in range(X0, X1 + 2):
                inside = False
                if X <= X1:
                    x = (X + 0.5) / SS
                    t = ((x - x0) * dx + (y - y0) * dy) / length2
                    t = max(0.0, min(1.0, t))
                    px, py = x0 + t * dx, y0 + t * dy
                    inside = (x - px) ** 2 + (y - py) ** 2 <= r * r
                if inside and run_start is None:
                    run_start = X
                elif not inside and run_start is not None:
                    self._span(Y, run_start, X - 1, col)
                    run_start = None

    def polyline(self, pts, width, col):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            self.line(x0, y0, x1, y1, width, col)
        for x, y in pts[::max(1, len(pts) // 24)]:
            self.circle(x, y, width / 2, col)

    def bezier(self, p0, p1, p2, p3, width, col):
        pts = []
        for i in range(41):
            t = i / 40
            u = 1 - t
            x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
                 + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
            y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
                 + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.polyline(pts, width, col)

    def outlined_ellipse(self, cx, cy, rx, ry, col, angle=0.0, ow=9):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, angle)
        self.ellipse(cx, cy, rx, ry, col, angle)

    def outlined_polygon(self, pts, col, ow=9):
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        big = []
        for x, y in pts:
            d = math.hypot(x - cx, y - cy) or 1
            big.append((x + (x - cx) / d * ow, y + (y - cy) / d * ow))
        self.polygon(big, INK)
        self.polygon(pts, col)

    # -- output --------------------------------------------------------
    def downsample(self):
        out = bytearray(SIZE * SIZE * 3)
        src = self.px
        for y in range(SIZE):
            row0 = (2 * y) * W * 3
            row1 = (2 * y + 1) * W * 3
            dst = y * SIZE * 3
            for x in range(SIZE):
                i0 = row0 + 6 * x
                i1 = row1 + 6 * x
                j = dst + 3 * x
                out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3] + 2) >> 2
                out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4] + 2) >> 2
                out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5] + 2) >> 2
        return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def star(c, cx, cy, r, col):
    c.polygon([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
               (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
               (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
               (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)], col)


def sweat_drop(c, cx, cy, s, tilt=0):
    pts = []
    for i in range(25):
        t = i / 24 * 2 * math.pi
        # teardrop: narrow at the top, round at the bottom
        x = math.sin(t) * s * (0.55 + 0.45 * math.cos(t))
        y = -math.cos(t) * s * 1.35
        a = math.radians(tilt)
        pts.append((cx + x * math.cos(a) - y * math.sin(a),
                    cy + x * math.sin(a) + y * math.cos(a)))
    c.outlined_polygon(pts, SWEAT, ow=5)
    c.circle(cx - s * 0.25, cy + s * 0.45, s * 0.22, WHITE)


def draw():
    c = Canvas()

    # ---------------------------------------------------------- backdrop
    c.gradient(NAVY, NAVY2)
    c.circle(540, 345, 328, MOON)                    # big sleepy moon halo
    for cx, cy, r in [(120, 110, 16), (905, 95, 20), (985, 250, 13),
                      (70, 300, 12), (150, 700, 10)]:
        star(c, cx, cy, r, CREAM)
    c.rect(0, 800, SIZE, SIZE, FLOOR)
    c.outlined_ellipse(515, 888, 480, 100, RUG, ow=8)
    c.ellipse(515, 888, 385, 70, RUG2)
    c.ellipse(300, 828, 215, 34, FLOOR)              # grounding shadows
    c.ellipse(745, 856, 300, 40, FLOOR)

    # ------------------------------------------------- sound / shake arcs
    for r, wdt in [(105, 13), (142, 13), (179, 13)]:
        c.ring(172, 292, r, wdt, GOLD, 138, 226)     # left bell ringing
    for r, wdt in [(100, 13), (136, 13)]:
        c.ring(446, 282, r, wdt, GOLD, -52, 38)      # right bell ringing
    # vibration ghosts behind the clock body
    c.ring(272, 528, 196, 10, RED_D, 95, 265)
    c.ring(330, 500, 196, 10, RED_D, -80, 80)

    # ---------------------------------------------------------- the cat
    # pillow the cat is sunk into, spilling out on both sides
    c.outlined_ellipse(745, 772, 330, 104, PILLOW, ow=9)
    c.ellipse(745, 758, 285, 74, PILLOW_D)
    c.ellipse(745, 750, 272, 66, PILLOW)
    c.outlined_ellipse(868, 650, 185, 96, PILLOW, angle=-16, ow=9)
    c.ellipse(868, 644, 140, 62, PILLOW_D, angle=-16)
    c.ellipse(868, 638, 128, 54, PILLOW, angle=-16)

    # huge sprawled body
    c.outlined_ellipse(692, 652, 312, 178, ORANGE, angle=-10, ow=10)
    c.ellipse(668, 706, 208, 104, BELLY, angle=-10)
    for x, y, a in [(520, 560, -30), (600, 528, -18), (700, 512, -6),
                    (478, 632, -42)]:
        dx = 34 * math.cos(math.radians(a))
        dy = 34 * math.sin(math.radians(a))
        c.line(x - dx, y - dy, x + dx, y + dy, 19, ORANGE_D)

    # puffy pillow spilling out under the whole cat, tufted ends
    c.outlined_ellipse(718, 812, 308, 80, PILLOW, ow=9)
    c.outlined_ellipse(438, 818, 62, 56, PILLOW, ow=8)
    c.outlined_ellipse(998, 818, 62, 56, PILLOW, ow=8)
    c.ellipse(718, 798, 262, 52, PILLOW_D)
    c.ellipse(718, 792, 246, 45, PILLOW)
    for x in (560, 718, 876):
        c.circle(x, 836, 9, PILLOW_D)                # tufting buttons
    # soft round blanket tucked over the hindquarters, dotted
    c.outlined_ellipse(868, 796, 168, 86, TEAL, angle=-6, ow=9)
    c.ellipse(868, 772, 146, 60, TEAL_D, angle=-6)
    c.ellipse(868, 763, 134, 51, TEAL, angle=-6)
    for x, y in [(796, 806), (868, 832), (934, 794), (832, 782)]:
        c.circle(x, y, 12, CREAM)

    # tail curling lazily across the rug in front, cream tip up
    c.bezier((955, 790), (1015, 880), (885, 940), (775, 905), 72, INK)
    c.bezier((955, 790), (1015, 880), (885, 940), (775, 905), 54, ORANGE)
    for x, y in [(965, 862), (892, 908), (822, 908)]:
        c.line(x - 8, y - 24, x + 10, y + 24, 15, ORANGE_D)
    c.circle(775, 905, 29, BELLY)

    # dangling front paw, utterly limp over the pillow edge
    c.bezier((600, 715), (568, 782), (578, 822), (606, 840), 76, INK)
    c.bezier((600, 715), (568, 782), (578, 822), (606, 840), 58, ORANGE)
    c.outlined_ellipse(614, 848, 52, 40, ORANGE, angle=12, ow=8)
    for dx in (-26, 2, 30):
        c.ellipse(614 + dx, 862, 12, 15, PINK)

    # head: one ear up, one ear flopped right over
    c.outlined_polygon([(712, 392), (700, 268), (806, 338)], ORANGE, ow=9)
    c.polygon([(730, 372), (726, 306), (782, 348)], PINK)
    c.outlined_ellipse(828, 470, 168, 158, ORANGE, ow=10)
    c.outlined_polygon([(898, 348), (992, 282), (958, 442)],
                       ORANGE, ow=9)                 # flopped ear
    c.polygon([(912, 366), (962, 326), (944, 420)], PINK)
    c.line(898, 348, 958, 442, 9, ORANGE_D)          # the fold
    c.ellipse(828, 548, 108, 74, BELLY)              # muzzle / cheeks
    for x in (778, 828, 878):                        # forehead stripes
        c.line(x, 330, x + (x - 828) // 4, 378, 17, ORANGE_D)
    # blissfully shut eyes
    c.ring(758, 478, 40, 13, INK, 18, 162)
    c.ring(898, 478, 40, 13, INK, 18, 162)
    # tiny nose and a deeply contented mouth
    c.outlined_polygon([(806, 528), (850, 528), (828, 552)], PINK, ow=5)
    c.ring(806, 552, 24, 9, INK, 15, 150)
    c.ring(852, 552, 24, 9, INK, 30, 165)
    c.ellipse(712, 540, 30, 18, PINK)                # rosy cheeks
    c.ellipse(946, 540, 30, 18, PINK)
    for x0, y0, x1, y1 in [(716, 532, 632, 512), (720, 556, 640, 562),
                           (940, 532, 1012, 508), (936, 556, 1008, 566)]:
        c.line(x0, y0, x1, y1, 7, CREAM)             # whiskers
    # sleep bubbles drifting up from the cat (no letters, just bubbles)
    for cx, cy, r in [(688, 318, 14), (724, 248, 20)]:
        c.circle(cx, cy, r, PILLOW)
        c.ring(cx, cy, r, 6, WHITE)
        c.circle(cx - r // 3, cy - r // 3, max(4, r // 4), WHITE)

    # -------------------------------------------------------- the clock
    # kicking legs first, behind the body: running on the spot
    c.line(242, 668, 182, 768, 30, INK)
    c.line(242, 668, 182, 768, 18, RED_D)
    c.outlined_ellipse(156, 788, 54, 30, INK, angle=-22, ow=0)
    c.line(368, 668, 438, 752, 30, INK)
    c.line(368, 668, 438, 752, 18, RED_D)
    c.outlined_ellipse(468, 762, 56, 30, INK, angle=14, ow=0)
    for x, y in [(88, 736), (76, 788), (100, 834)]:
        c.line(x, y, x + 50, y - 6, 11, GOLD)        # kick motion lines

    # flailing arm (left) ...
    c.bezier((152, 498), (64, 446), (52, 356), (80, 272), 40, INK)
    c.bezier((152, 498), (64, 446), (52, 356), (80, 272), 26, RED)
    c.outlined_ellipse(82, 258, 32, 38, RED, angle=-16, ow=8)
    for dx, dy in [(-26, -28), (0, -42), (28, -24)]:
        c.line(82, 244, 82 + dx, 244 + dy, 14, INK)   # splayed fingers
    # ... and the other arm shoving at the cat's belly with all its might
    c.bezier((462, 566), (528, 596), (552, 630), (566, 664), 40, INK)
    c.bezier((462, 566), (528, 596), (552, 630), (566, 664), 26, RED)
    c.outlined_ellipse(578, 676, 30, 42, RED, angle=24, ow=8)
    for dy in (-30, -6, 18):
        c.line(596, 676 + dy, 626, 664 + dy, 13, INK)   # straining fingers

    # bell stems, splayed wide by the shaking
    c.line(224, 396, 182, 318, 26, INK)
    c.line(386, 396, 432, 310, 26, INK)

    # body and face
    c.outlined_ellipse(305, 528, 196, 196, RED, ow=11)
    c.ellipse(305, 528, 160, 160, CREAM)
    c.ring(305, 528, 160, 7, RED_D)
    for i in range(12):                              # tick marks only
        a = math.radians(i * 30)
        r0 = 128 if i % 3 else 118
        wdt = 13 if i % 3 == 0 else 8
        c.line(305 + r0 * math.sin(a), 528 - r0 * math.cos(a),
               305 + 146 * math.sin(a), 528 - 146 * math.cos(a), wdt, INK)
    # hands straining toward morning
    c.line(305, 528, 305, 414, 17, INK)
    c.line(305, 528, 392, 580, 15, INK)
    c.circle(305, 528, 17, RED)
    c.ring(305, 528, 17, 6, INK)
    # eyes screwed tight shut in a shout (chevrons), brows slanted hard
    c.polyline([(198, 450), (252, 480), (198, 510)], 16, INK)
    c.polyline([(412, 450), (358, 480), (412, 510)], 16, INK)
    c.line(192, 418, 264, 444, 16, INK)
    c.line(418, 418, 346, 444, 16, INK)
    # wide-open yelling mouth with tongue
    c.outlined_ellipse(305, 622, 56, 66, (120, 30, 40), ow=8)
    c.ellipse(305, 656, 36, 28, PINK)
    c.ellipse(196, 566, 28, 17, PINK)                # flushed cheeks
    c.ellipse(414, 566, 28, 17, PINK)
    # bells, ringing themselves silly, tilted hard outward
    c.outlined_ellipse(172, 292, 80, 47, GOLD, angle=-40, ow=9)
    c.ellipse(172, 292, 52, 25, GOLD_D, angle=-40)
    c.ellipse(162, 282, 38, 15, GOLD, angle=-40)
    c.outlined_ellipse(446, 282, 80, 47, GOLD, angle=40, ow=9)
    c.ellipse(446, 282, 52, 25, GOLD_D, angle=40)
    c.ellipse(436, 272, 38, 15, GOLD, angle=40)

    # sweat flying off the effort
    sweat_drop(c, 158, 168, 22, tilt=-28)
    sweat_drop(c, 612, 150, 24, tilt=30)
    sweat_drop(c, 588, 452, 18, tilt=44)
    sweat_drop(c, 62, 584, 18, tilt=-42)

    # --------------------------------------- the gag: snooze, held down
    # big snooze button on its stem, squashed flat, ends poking out
    c.line(305, 372, 305, 332, 36, INK)
    c.outlined_ellipse(305, 338, 102, 31, TEAL_D, ow=8)
    c.ellipse(305, 329, 90, 22, TEAL)
    # the cat's lazy arm, bent at the elbow, reaching all the way across
    arm = [(652, 612), (512, 548), (420, 438), (348, 348)]
    c.polyline(arm, 74, INK)
    c.polyline(arm, 56, ORANGE)
    c.ellipse(652, 612, 44, 40, ORANGE)              # shoulder merges in
    for x, y in [(478, 500), (420, 420)]:
        c.line(x - 23, y + 15, x + 23, y - 15, 15, ORANGE_D)
    # ...and the paw squashing the button, toe beans and all
    c.outlined_ellipse(312, 308, 60, 42, ORANGE, angle=-14, ow=9)
    for dx, dy in [(-33, -11), (-3, -22), (26, -14)]:
        c.ellipse(312 + dx, 308 + dy, 12, 15, PINK)
    c.ellipse(318, 316, 22, 15, PINK)

    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    canvas = draw()
    write_png(os.path.join(out_dir, "entry.png"), canvas.downsample())


if __name__ == "__main__":
    main()
