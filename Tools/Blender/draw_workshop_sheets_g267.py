"""
G-267: the drawings on the walls of the hidden workshop, made with pencil, ink and red chalk by the prisoners who were here before. Nothing to read: only
pictures, scribbles and a few numbers. The island's shore is traced from the plan on the dorm's notice board (draw_noticeboard_sheets_g123.py), so it is the real one.

  blender --background --factory-startup --python Tools/Blender/draw_workshop_sheets_g267.py

-> SourceArt/Art/MainIsland/Mine/Textures/T_Mine_WorkshopSheets_BC.png (2048 px); SHEETS says where each one lies.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import draw_noticeboard_sheets_g123 as old  # noqa: E402
import numpy as np  # noqa: E402

ROOT, SIZE = old.ROOT, 2048
# x, y (from the top left), width, height in pixels
SHEETS = {"rocket": (4, 4, 760, 1180), "island": (772, 4, 1270, 900), "stages": (772, 912, 1270, 560), "volcano": (4, 1192, 760, 560), "parts": (4, 1760, 760, 284),
          "engine": (772, 1480, 520, 564), "orbit": (1300, 1480, 740, 330), "chair": (1300, 1818, 360, 226), "tally": (1668, 1818, 374, 226)}
INK, SOFT, RED, BLUE, CHALK = (0.12, 0.11, 0.12), (0.26, 0.24, 0.24), (0.68, 0.13, 0.08), (0.13, 0.24, 0.50), (0.90, 0.92, 0.90)
KRAFT, CREAM, GREY, PRINT = (0.74, 0.58, 0.38), (0.89, 0.82, 0.66), (0.78, 0.76, 0.70), (0.16, 0.28, 0.42)
DIGITS = {"0": [[(.5, 0), (.1, .25), (.1, .75), (.5, 1), (.9, .75), (.9, .25), (.5, 0)]], "1": [[(.2, .25), (.55, 0), (.55, 1)]], "2": [[(.1, .2), (.5, 0), (.9, .25), (.1, 1), (.95, 1)]],
          "3": [[(.1, .1), (.6, 0), (.85, .25), (.4, .48), (.9, .72), (.55, 1), (.1, .9)]], "4": [[(.65, 1), (.65, 0), (.05, .68), (.95, .68)]], "5": [[(.85, 0), (.2, 0), (.15, .45), (.7, .42), (.9, .7), (.5, 1), (.1, .9)]],
          "6": [[(.75, 0), (.25, .4), (.1, .75), (.45, 1), (.85, .8), (.6, .52), (.2, .65)]], "7": [[(.1, 0), (.9, 0), (.35, 1)]], "8": [[(.5, .48), (.15, .25), (.5, 0), (.85, .25), (.5, .48), (.1, .75), (.5, 1), (.9, .75), (.5, .48)]],
          "9": [[(.85, .3), (.45, .5), (.15, .25), (.5, 0), (.85, .3), (.6, 1)]], "x": [[(.1, .3), (.9, 1)], [(.9, .3), (.1, 1)]], ".": [[(.45, .95), (.5, 1)]], "-": [[(.1, .55), (.9, .55)]], "/": [[(.9, 0), (.1, 1)]]}


class Sketch(old.Sheet):
    def __init__(self, name, paper, seed, folds=(), pen=INK):
        super().__init__(*SHEETS[name][2:], paper, seed, folds)
        self.rng, self.pen = random.Random(seed), pen

    def draw(self, pts, r=1.5, col=None, k=0.85, dry=0.4):
        """A line, worked out only where it runs"""
        for a, b in zip(pts, pts[1:]):
            x0, x1 = int(max(0, min(a[0], b[0]) - r - 2)), int(min(self.w, max(a[0], b[0]) + r + 3))
            y0, y1 = int(max(0, min(a[1], b[1]) - r - 2)), int(min(self.h, max(a[1], b[1]) + r + 3))
            if x0 >= x1 or y0 >= y1:
                continue
            X, Y = self.xx[y0:y1, x0:x1], self.yy[y0:y1, x0:x1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = np.clip(((X - a[0]) * dx + (Y - a[1]) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
            m = np.clip(r - np.hypot(X - a[0] - t * dx, Y - a[1] - t * dy) + 0.5, 0, 1) * (1 - dry * (self.grain[y0:y1, x0:x1] > 0.5))
            m = (m * k)[..., None]
            self.a[y0:y1, x0:x1] = self.a[y0:y1, x0:x1] * (1 - m) + np.array(col or self.pen) * m

    def line(self, pts, r=1.5, col=None, shake=1.6, twice=True, k=0.85, close=False):
        """By hand: it trembles, runs a little too far and is gone over a second time"""
        pts = list(pts) + ([pts[0]] if close else [])
        for turn in range(2 if twice else 1):
            out, L = [], 0.0
            p1, p2, amp = self.rng.uniform(0, 9), self.rng.uniform(0, 9), shake * (1.0 if turn == 0 else 1.7)
            for a, b in zip(pts, pts[1:]):
                d = math.hypot(b[0] - a[0], b[1] - a[1])
                n = max(1, int(d / 11))
                for i in range(n):
                    t = i / n
                    s = L + d * t
                    out.append((a[0] + (b[0] - a[0]) * t + amp * math.sin(s * 0.043 + p1) + 0.4 * amp * math.sin(s * 0.17 + p2), a[1] + (b[1] - a[1]) * t + amp * math.sin(s * 0.037 + p2) + 0.4 * amp * math.sin(s * 0.19 + p1)))
                L += d
            out.append(pts[-1])
            self.draw(out, r * (1.0 if turn == 0 else 0.7), col, k * (1.0 if turn == 0 else 0.6))

    def oval(self, x, y, rx, ry, r=1.5, col=None, a0=0.0, a1=2 * math.pi, **kw):
        n = max(10, int(abs(a1 - a0) * max(rx, ry) / 9))
        self.line([(x + rx * math.cos(a0 + (a1 - a0) * i / n), y + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)], r, col, **kw)

    def hatch(self, poly, gap=9, angle=0.8, r=0.9, col=None, k=0.55):
        """Slanting lines inside a shape"""
        c, s = math.cos(angle), math.sin(angle)
        q = [(x * c + y * s, -x * s + y * c) for x, y in poly]
        v = min(p[1] for p in q) + gap / 2
        while v < max(p[1] for p in q):
            hits = sorted(a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1]) for a, b in zip(q, q[1:] + q[:1]) if (a[1] <= v) != (b[1] <= v))
            for a, b in zip(hits[::2], hits[1::2]):
                a, b = a + self.rng.uniform(0, 3), b - self.rng.uniform(-1, 4)
                self.draw([(a * c - v * s, a * s + v * c), (b * c - v * s, b * s + v * c)], r, col, k)
            v += gap * self.rng.uniform(0.85, 1.15)

    def arrow(self, pts, r=2.0, col=RED, head=17, **kw):
        self.line(pts, r, col, **kw)
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        a = math.atan2(by - ay, bx - ax)
        self.line([(bx + head * math.cos(a + 2.6), by + head * math.sin(a + 2.6)), (bx, by), (bx + head * math.cos(a - 2.6), by + head * math.sin(a - 2.6))], r, col, shake=0.5)

    def number(self, s, x, y, h, col=None, r=1.5):
        for ch in s:
            for part in DIGITS.get(ch, ()):
                self.line([(x + px * h * 0.52 + self.rng.uniform(-1, 1), y + py * h + self.rng.uniform(-1, 1)) for px, py in part], r, col, shake=0.4, twice=False, k=0.9)
            x += h * (0.72 if ch != "." else 0.45)

    def scribble(self, x, y, w, rows, col=None, high=9, r=1.2):
        """What looks like a note from afar and is none"""
        for i in range(rows):
            u, e, yy = x + self.rng.uniform(0, 6), x + w * (self.rng.uniform(0.75, 1.0) if i < rows - 1 else self.rng.uniform(0.3, 0.7)), y + i * high * 2.3
            while u < e:
                word, p = self.rng.uniform(18, 55), []
                n = int(word / 4.5)
                for j in range(n + 1):
                    tall = self.rng.choice((0.35, 0.4, 0.45, 0.4, 1.0))
                    p.append((u + word * j / n, yy + (-high * tall if j % 2 else 0) + self.rng.uniform(-1, 1)))
                self.draw(p, r, col, 0.8)
                u += word + self.rng.uniform(8, 14)

    def measure(self, a, b, s, off=14, col=None):
        """Dimension line with a number"""
        self.line([a, b], 1.0, col, shake=0.8, twice=False)
        ang = math.atan2(b[1] - a[1], b[0] - a[0]) + math.pi / 2
        for p in (a, b):
            self.line([(p[0] - 7 * math.cos(ang), p[1] - 7 * math.sin(ang)), (p[0] + 7 * math.cos(ang), p[1] + 7 * math.sin(ang))], 1.0, col, shake=0.2, twice=False)
        self.number(s, (a[0] + b[0]) / 2 + off * math.cos(ang) - 8 * len(s), (a[1] + b[1]) / 2 + off * math.sin(ang) - 11, 22, col, 1.3)

    def stain(self, x, y, r, col=(0.52, 0.36, 0.20), k=0.35, ring=True):
        d = np.hypot(self.xx - x, self.yy - y) + 9 * (old.cloud(self.w, self.h, 40, self.seed + int(x)) - 0.5)
        self.put(np.clip(r - d, 0, 1) * 0.35 + (np.exp(-((d - r) / 3.2) ** 2) if ring else np.clip((r - d) / r, 0, 1)), col, k, True)

    def smudge(self, x, y, r, k=0.16):
        self.put(np.exp(-(np.hypot((self.xx - x) / 1.6, self.yy - y) / r) ** 2), (0.25, 0.22, 0.20), k, True)

    def tape(self, x, y, w, h, a):
        c, s = math.cos(a), math.sin(a)
        u, v = (self.xx - x) * c + (self.yy - y) * s, -(self.xx - x) * s + (self.yy - y) * c
        m = np.clip(w / 2 + 2 * np.sin(v * 1.3) - np.abs(u), 0, 1) * np.clip(h / 2 - np.abs(v), 0, 1)
        self.put(m, (0.80, 0.72, 0.50), 0.82)
        self.put(m * (np.abs(v) > h / 2 - 2.5), (0.5, 0.42, 0.26), 0.4)

    def corners(self, n=4):
        for i, (x, y, a) in enumerate(((20, 18, -0.75), (self.w - 20, 18, 0.75), (20, self.h - 18, 0.75), (self.w - 20, self.h - 18, -0.75))):
            if i < n:
                self.tape(x, y, 92, 27, a + self.rng.uniform(-0.15, 0.15))


def rocket_outline(x, y, w, h):
    """Nose up; x = middle, y = top"""
    side = [(0.0, 0.0), (0.16, 0.055), (0.33, 0.13), (0.45, 0.22), (0.50, 0.33), (0.50, 0.80), (0.42, 0.86)]
    return [(x + u * w, y + v * h) for u, v in side], [(x - u * w, y + v * h) for u, v in side]


def rocket():
    s = Sketch("rocket", KRAFT, 71, folds=(("y", 0.5), ("x", 0.5)))
    x, y, w, h = 350, 110, 250, 900
    right, left = rocket_outline(x, y, w, h)
    s.draw([(x, 40), (x, 1130)], 0.8, SOFT, 0.5)
    for q in range(5):
        s.draw([(150, 330 + q * 150), (560, 330 + q * 150)], 0.7, SOFT, 0.35)
    body = right + left[::-1]
    s.put(np.zeros((s.h, s.w)), INK)
    s.hatch([(x + 0.50 * w, y + 0.33 * h), (x + 0.50 * w, y + 0.80 * h), (x + 0.36 * w, y + 0.80 * h), (x + 0.36 * w, y + 0.33 * h)], 10, 0.9)
    s.line(right, 2.8)
    s.line(left, 2.8)
    inner = lambda pts, k: [(x + (px - x) * k, py) for px, py in pts]
    s.line(inner(right[2:6], 0.88), 1.2)
    s.line(inner(left[2:6], 0.88), 1.2)
    for v in (0.20, 0.33, 0.50, 0.78, 0.86):                                        # decks
        k = 0.42 if v in (0.20, 0.86) else 0.5
        s.line([(x - k * w, y + v * h), (x + k * w, y + v * h)], 2.0)
    s.oval(x, y + 0.265 * h, 26, 26, 2.2)                                             # window
    s.oval(x, y + 0.265 * h, 18, 18, 1.2)
    for i in range(3):                                                              # seats lying on their backs
        yy = y + (0.375 + 0.045 * i) * h
        s.line([(x - 62, yy - 16), (x - 62, yy + 6), (x + 34, yy + 6), (x + 52, yy - 14)], 1.9)
        s.oval(x - 46, yy - 9, 9, 9, 1.4)
        s.line([(x - 36, yy - 4), (x + 10, yy - 3), (x + 24, yy - 16), (x + 44, yy - 6)], 1.4)
    for x0, col, v0, v1 in ((x, BLUE, 0.525, 0.645), (x, RED, 0.665, 0.765)):          # two tanks
        a, b, ww = y + v0 * h, y + v1 * h, 0.37 * w
        s.line([(x0 - ww, a + 22), (x0 - ww, b - 22)], 1.8, col)
        s.line([(x0 + ww, a + 22), (x0 + ww, b - 22)], 1.8, col)
        s.oval(x0, a + 22, ww, 22, 1.8, col)
        s.oval(x0, b - 22, ww, 22, 1.8, col, 0, math.pi)
        s.hatch([(x0 - ww, a + 50), (x0 + ww, a + 50), (x0 + ww, b - 20), (x0 - ww, b - 20)], 12, -0.6, 0.9, col, 0.4)
    s.line([(x - 40, y + 0.765 * h), (x - 40, y + 0.80 * h), (x - 14, y + 0.82 * h), (x - 14, y + 0.88 * h)], 1.6)      # pipes
    s.line([(x + 30, y + 0.645 * h), (x + 104, y + 0.66 * h), (x + 104, y + 0.80 * h), (x + 16, y + 0.83 * h), (x + 16, y + 0.88 * h)], 1.6)
    bell = [(x - 26, y + 0.87 * h), (x - 34, y + 0.90 * h), (x - 78, y + 0.985 * h)]
    s.line(bell, 2.4)
    s.line([(2 * x - p, q) for p, q in bell], 2.4)
    s.oval(x, y + 0.985 * h, 78, 14, 2.0)
    for sx in (1, -1):                                                              # fins
        f = [(x + sx * 0.50 * w, y + 0.68 * h), (x + sx * 0.92 * w, y + 0.88 * h), (x + sx * 0.92 * w, y + 1.0 * h), (x + sx * 0.44 * w, y + 0.86 * h)]
        s.line(f, 2.4)
        s.hatch(f, 11, 0.5 * sx)
    for i in range(7):
        a = (i - 3) * 0.16
        s.line([(x + 60 * a, y + 1.0 * h + 14), (x + 330 * a, y + 1.0 * h + 60 + 22 * (i % 2))], 1.5, RED)
    s.measure((95, y), (95, y + 0.985 * h), "14.2", -40)
    s.measure((x - 0.5 * w, 62), (x + 0.5 * w, 62), "3.6", -20)
    for (ax, ay), (bx, by) in (((x + 0.30 * w, y + 0.27 * h), (585, 250)), ((x + 0.30 * w, y + 0.43 * h), (590, 455)), ((x + 0.30 * w, y + 0.59 * h), (590, 625)), ((x + 0.30 * w, y + 0.72 * h), (590, 740)), ((x + 60, y + 0.95 * h), (560, 1000))):
        s.line([(ax, ay), (bx - 30, by), (bx, by)], 1.1, SOFT)
        s.scribble(bx + 8, by + 2, 115, 2)
    s.oval(x, y + 0.92 * h, 128, 62, 2.6, RED, 0.3, 6.9, shake=4)
    s.arrow([(690, 1080), (600, 1050), (490, 985)], 2.6)
    s.number("x4", 640, 1095, 38, RED, 2.4)
    s.scribble(60, 1105, 200, 2)
    s.stain(610, 860, 66)
    s.smudge(200, 700, 70)
    s.corners()
    return s.done()


def stages():
    s = Sketch("stages", GREY, 72, folds=(("x", 0.333), ("x", 0.667)))
    s.line([(30, 486), (300, 478), (330, 440), (420, 430)], 2.0)                       # the ground, and the crater's edge
    s.hatch([(30, 486), (300, 478), (330, 440), (420, 430), (420, 530), (30, 530)], 13, 0.8, 0.9, k=0.4)

    def small(x, y, a, size, parts=3, fire=True):
        c, n = math.cos(a), math.sin(a)
        P = lambda u, v: (x + (u * c - v * n) * size, y + (u * n + v * c) * size)
        nose = [(-0.5, 0.0), (-0.42, -0.35), (0, -0.9), (0.42, -0.35), (0.5, 0.0)]
        s.line([P(*p) for p in nose], 2.0, close=True)
        s.oval(*P(0, -0.28), 0.14 * size, 0.14 * size, 1.4)
        low = 0.0
        if parts > 1:
            s.line([P(-0.5, 0), P(-0.5, 1.2), P(0.5, 1.2), P(0.5, 0)], 2.0)
            s.line([P(-0.5, 0.6), P(0.5, 0.6)], 1.1)
            low = 1.2
        if parts > 2:
            s.line([P(-0.5, 1.2), P(-0.5, 2.5), P(0.5, 2.5), P(0.5, 1.2)], 2.0)
            s.hatch([P(-0.5, 1.2), P(-0.5, 2.5), P(0.5, 2.5), P(0.5, 1.2)], 8, a + 0.8)
            for q in (1, -1):
                s.line([P(0.5 * q, 1.8), P(0.95 * q, 2.6), P(0.5 * q, 2.4)], 1.8)
            low = 2.5
        s.line([P(-0.2, low), P(-0.34, low + 0.3), P(0.34, low + 0.3), P(0.2, low)], 1.6)
        if fire:
            for q in range(5):
                u = (q - 2) * 0.15
                s.line([P(u, low + 0.38), P(u * 2.2, low + 0.95 + 0.25 * (q % 2))], 1.8, RED)
    small(210, 300, 0.0, 62)
    small(470, 210, 0.30, 52)
    small(730, 170, 0.62, 50, 2)
    s.line([(640, 310), (650, 375), (700, 366), (688, 300), (640, 310)], 1.8)             # the lower part falls off
    s.hatch([(640, 310), (650, 375), (700, 366), (688, 300)], 8)
    s.arrow([(668, 390), (660, 440), (640, 490)], 1.8, SOFT, 13)
    small(980, 150, 1.05, 50, 1, False)
    s.line([(1005, 250), (1040, 300), (1090, 268), (1052, 218)], 1.6, close=True)
    small(1165, 330, 2.6, 46, 1, False)
    s.oval(1185, 235, 62, 40, 1.8, None, math.pi, 2 * math.pi)                         # parachute
    for q in (-62, -22, 22, 62):
        s.line([(1185 + q, 235), (1172, 300)], 0.9)
    s.line([(1050, 470), (1110, 460), (1180, 472), (1245, 462)], 1.6, BLUE)
    s.line([(1070, 490), (1130, 482), (1200, 492)], 1.6, BLUE)
    for pts in ([(285, 300), (330, 250), (395, 215)], [(560, 165), (610, 145), (655, 140)], [(815, 125), (860, 110), (900, 108)], [(1070, 130), (1120, 150), (1150, 185)]):
        s.arrow(pts, 2.6)
    for i, (x, y) in enumerate(((95, 80), (385, 70), (640, 60), (890, 40), (1195, 60))):
        s.oval(x + 9, y + 15, 25, 25, 1.7, BLUE)
        s.number(str(i + 1), x, y, 30, BLUE, 2.0)
    s.scribble(430, 470, 170, 3)
    s.scribble(760, 330, 150, 3)
    s.scribble(880, 480, 140, 2)
    s.stain(920, 400, 50, k=0.28)
    s.smudge(360, 380, 60)
    s.corners(3)
    return s.done()


def island():
    """The shore of the real island as a line, everything else from memory"""
    s = Sketch("island", CREAM, 73, folds=(("x", 0.25), ("x", 0.5), ("x", 0.75), ("y", 0.5)))
    im = old.load(os.path.join(ROOT, "SourceArt", "Art", "DormIsland", "Textures", "T_Dorm_NoticeBoard_Sheets_BC.png"))
    x0, y0, w, h = old.SHEETS["plan"]
    im = im[y0 + 56:y0 + h - 56, x0 + 56:x0 + w - 56, :3]
    k = min((s.w - 90) / im.shape[1], (s.h - 90) / im.shape[0])
    ox, oy = (s.w - im.shape[1] * k) / 2, (s.h - im.shape[0] * k) / 2
    im = old.blur(im, 3.0)
    dark = im.mean(-1) < 0.42                                                         # its lines, houses and signs belong to neither
    sea = (im[..., 2] > im[..., 0] * 0.79) & ~dark
    v, u = np.mgrid[0:sea.shape[0], 0:sea.shape[1]] + 56                                # in that plan's pixels: its signs, compass and scale go
    M, X0, Y0, K = 52, 262.0, 318.0, 1592.0 / (w - 2 * 52)
    for gx_, gy_, dx, dy in ((-2524, -3231, 56, 76), (-1650, -200, 78, -96), (-6400, -10700, 0, 0), (-10150, -7007, 104, -58)):
        px, py = M + ((gy_ + 4000.0) / 48000.0 * 2048 + 1024 - X0) / K + dx, M + (1024 - (gx_ - 1500.0) / 48000.0 * 2048 - Y0) / K + dy
        sea[np.hypot(u - px, v - py) < 54] = False
        if dx == 104:
            sea[(np.hypot(u - px, v - py) < 56) & (v > py + 20)] = True                 # the shore runs under this one
    sea[(np.hypot(u - (w - 190), v - 215) < 135) | ((u > w - 360) & (v > h - 135))] = True
    sea = old.blur(sea.astype(float), 7.0)
    warp = lambda seed: 7 * (old.cloud(s.w, s.h, 70, seed) - 0.5)
    X, Y = (s.xx - ox + warp(5)) / k, (s.yy - oy + warp(6)) / k
    S = np.where((X > 0) & (Y > 0) & (X < im.shape[1] - 1) & (Y < im.shape[0] - 1), old.sample(sea, X, Y), 1.0)
    gy, gx = np.gradient(S)
    d = np.abs(S - 0.5) / (np.hypot(gx, gy) + 1e-4)
    s.put(np.clip(2.6 - d, 0, 1) * (np.hypot(gx, gy) > 0.004) * (1 - 0.35 * (s.grain > 0.5)), INK, 0.9)
    for lv, kk in ((0.80, 0.5), (0.96, 0.3)):
        d = np.abs(S - lv) / (np.hypot(gx, gy) + 1e-4)
        s.put(np.clip(1.2 - d, 0, 1) * (np.hypot(gx, gy) > 0.002), BLUE, kk)
    s.put(np.clip((0.5 - S) * 4, 0, 1), (0.93, 0.86, 0.70), 0.35, True)

    # places as on that plan: gx, gy of the world -> pixels of the plan -> here
    def at(gx_, gy_):
        px, py = M + ((gy_ + 4000.0) / 48000.0 * 2048 + 1024 - X0) / K, M + (1024 - (gx_ - 1500.0) / 48000.0 * 2048 - Y0) / K
        return ox + (px - 56) * k, oy + (py - 56) * k
    cx, cy = at(-1700, 9800)                                                         # the volcano
    for r, n in ((34, 15), (64, 24), (96, 32)):
        for i in range(n):
            a = 2 * math.pi * i / n + s.rng.uniform(-0.05, 0.05)
            s.draw([(cx + r * math.cos(a), cy + r * math.sin(a)), (cx + (r + 20) * math.cos(a), cy + (r + 20) * math.sin(a))], 1.3, SOFT, 0.7)
    s.oval(cx, cy, 30, 27, 2.4)
    for gx_, gy_, ww, hh in ((12158, -17491, 74, 48), (2769, -14784, 34, 26), (-4064, -9491, 26, 34), (-9033, -6585, 28, 24)):
        x, y = at(gx_, gy_)
        s.line([(x - ww / 2, y - hh / 2), (x + ww / 2, y - hh / 2), (x + ww / 2, y + hh / 2), (x - ww / 2, y + hh / 2)], 1.8, close=True)
        s.hatch([(x - ww / 2, y - hh / 2), (x + ww / 2, y - hh / 2), (x + ww / 2, y + hh / 2), (x - ww / 2, y + hh / 2)], 7)
    way = [at(*p) for p in ((11800, -16600), (8800, -14390), (3890, -14390), (1200, -12700), (-1455, -10436), (-1753, -3405), (-1828, -176), (-1800, 5400), (-1700, 9300))]
    for a, b in zip(way, way[1:]):                                                   # the way there, dashed in red
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(d / 24))
        for i in range(n):
            t, u = i / n, (i + 0.6) / n
            s.line([(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)], 2.8, RED, shake=1.0)
    s.oval(*way[0], 30, 26, 2.4, RED, 0.2, 6.8, shake=3)
    for q in (1, -1):                                                              # there
        s.line([(cx - 15, cy - 15 * q), (cx + 15, cy + 15 * q)], 3.6, RED)
    s.arrow([(cx + 46, cy - 26), (cx + 130, cy - 130), (cx + 160, cy - 250)] if cx < s.w - 260 else [(cx - 46, cy - 26), (cx - 130, cy - 130), (cx - 150, cy - 250)], 3.0, head=24)
    for gx_, gy_ in ((6500, -15600), (-300, -8300), (10800, -13200)):                 # an eye where someone looks
        x, y = at(gx_, gy_)
        s.line([(x - 22, y), (x - 8, y - 11), (x + 8, y - 11), (x + 22, y), (x + 8, y + 10), (x - 8, y + 10)], 1.6, BLUE, close=True)
        s.oval(x, y, 5, 5, 2.4, BLUE)
    x, y = 110, 120                                                                 # north
    s.line([(x, y + 46), (x, y - 46), (x - 12, y - 22)], 2.0)
    s.line([(x, y - 46), (x + 12, y - 22)], 2.0)
    s.oval(x, y, 28, 28, 1.3)
    s.scribble(60, s.h - 105, 190, 3)
    s.scribble(s.w - 260, 80, 180, 3)
    s.number("23.40", s.w - 230, s.h - 130, 40, RED, 2.2)
    s.stain(s.w * 0.62, s.h * 0.80, 72)
    s.smudge(420, 300, 80)
    s.corners()
    return s.done()


def volcano():
    s = Sketch("volcano", KRAFT, 74, folds=(("x", 0.5),))
    hill = [(20, 470), (120, 400), (215, 290), (290, 165), (318, 120)], [(452, 118), (480, 160), (560, 300), (650, 405), (742, 470)]
    shaft = [(330, 122), (338, 250), (330, 430)], [(440, 120), (434, 250), (442, 430)]
    for p in hill:
        s.line(p, 2.8)
    for p in shaft:
        s.line(p, 2.0)
    s.line([(330, 430), (442, 430)], 2.4)
    s.hatch(hill[0] + [(330, 122), (338, 250), (330, 430), (190, 430), (190, 470)], 14, 0.9, 1.0, k=0.45)
    s.hatch([(440, 120), (452, 118), (480, 160), (560, 300), (650, 405), (742, 470), (442, 470), (442, 430), (434, 250)], 14, -0.9, 1.0, k=0.45)
    s.put(np.clip(1 - np.abs(s.yy - 405) / 24, 0, 1) * (s.xx > 90) * (s.xx < 335), KRAFT, 0.8)     # the way in
    s.line([(95, 385), (215, 384), (334, 386)], 1.8)
    s.line([(80, 428), (215, 430), (334, 430)], 1.8)
    for x in (150, 205, 260):
        s.line([(x, 386), (x, 428)], 1.6)
    s.arrow([(28, 415), (100, 408), (180, 408)], 2.8)
    r, l = rocket_outline(386, 262, 56, 170)
    s.line(r, 2.2)
    s.line(l, 2.2)
    for q in (1, -1):
        s.line([(386 + 28 * q, 385), (386 + 46 * q, 428), (386 + 24 * q, 410)], 1.8)
    s.oval(386, 318, 8, 8, 1.5)
    s.arrow([(386, 240), (384, 150), (386, 34)], 3.2, head=26)
    for q in (1, -1):
        s.oval(386 + 74 * q, 92, 28, 16, 1.4, SOFT)
        s.oval(386 + 108 * q, 74, 22, 14, 1.4, SOFT)
    s.measure((476, 128), (476, 428), "38", -24)
    s.measure((330, 455), (442, 455), "9", 16)
    s.scribble(540, 90, 170, 3)
    s.scribble(60, 60, 170, 2)
    s.line([(20, 500), (740, 500)], 1.2, SOFT)
    s.stain(630, 210, 44)
    s.corners(4)
    return s.done()


def engine():
    s = Sketch("engine", PRINT, 75, folds=(("y", 0.5),), pen=CHALK)
    for i in range(1, 13):
        s.draw([(i * 42, 0), (i * 42, s.h)], 0.6, CHALK, 0.13)
        s.draw([(0, i * 45), (s.w, i * 45)], 0.6, CHALK, 0.13)
    x = 250
    side = [(40, 105), (62, 125), (62, 200), (38, 236), (34, 254), (62, 310), (100, 370), (132, 440)]
    s.line([(x + a, b) for a, b in side], 2.6)
    s.line([(x - a, b) for a, b in side], 2.6)
    s.line([(x - 40, 105), (x + 40, 105)], 2.4)
    s.oval(x, 440, 132, 24, 2.2)
    for t in (0.25, 0.5, 0.75):
        s.oval(x, 262 + 178 * t, 40 + 92 * t, 7 + 14 * t, 1.1, None, 0, math.pi)
    for i in range(9):
        a = (i - 4) / 4.4
        s.line([(x + 34 * a, 256), (x + 74 * a, 350), (x + 130 * a, 452)], 0.9, k=0.6)
    s.line([(x - 18, 105), (x - 18, 62), (x - 130, 58), (x - 150, 90), (x - 148, 180), (x - 62, 182)], 2.0)
    s.line([(x + 18, 105), (x + 18, 50), (x + 128, 52), (x + 140, 160), (x + 62, 164)], 2.0)
    s.oval(x + 136, 108, 20, 20, 1.8)
    s.oval(x - 149, 132, 16, 16, 1.8)
    s.measure((x - 132, 496), (x + 132, 496), "1.8", 20)
    s.scribble(405, 270, 90, 3)
    s.scribble(30, 300, 80, 2)
    s.arrow([(430, 420), (410, 400), (372, 392)], 2.0, (0.92, 0.70, 0.30))
    s.corners(4)
    return s.done()


def orbit():
    s = Sketch("orbit", CREAM, 76)
    s.oval(180, 620, 440, 430, 2.6, None, 4.0, 6.05)
    s.hatch([(180 + 440 * math.cos(a), 620 + 430 * math.sin(a)) for a in np.linspace(4.0, 6.05, 30)] + [(560, 330), (0, 330)], 13, 0.8, k=0.35)
    p = [(150, 190), (172, 120), (225, 70), (310, 42), (410, 45), (500, 85), (570, 150), (612, 235)]
    s.line(p[:-1], 2.2, RED)
    s.arrow(p[-2:], 2.2)
    for i, (x, y) in enumerate((p[0], p[2], p[4], p[6])):
        s.oval(x, y, 7, 7, 2.4)
        s.number(str(i * 40), x + 12, y - 36, 22)
    s.oval(655, 70, 34, 34, 2.0)
    s.oval(645, 62, 7, 7, 1.2)
    s.oval(666, 82, 5, 5, 1.2)
    s.scribble(470, 200, 90, 2)
    s.scribble(260, 120, 120, 2)
    s.stain(80, 70, 36, k=0.3)
    s.corners(2)
    return s.done()


def parts():
    s = Sketch("parts", GREY, 77)
    s.oval(110, 140, 72, 72, 2.2)                                                    # a cog
    s.oval(110, 140, 22, 22, 2.0)
    for i in range(12):
        a = i * math.pi / 6
        c, n = math.cos(a), math.sin(a)
        s.line([(110 + 72 * c - 9 * n, 140 + 72 * n + 9 * c), (110 + 90 * c - 7 * n, 140 + 90 * n + 7 * c), (110 + 90 * c + 7 * n, 140 + 90 * n - 7 * c), (110 + 72 * c + 9 * n, 140 + 72 * n - 9 * c)], 1.8)
    s.line([(250, 60), (300, 60), (300, 95), (250, 95)], 2.0, close=True)               # a bolt
    s.line([(262, 95), (262, 225), (288, 225), (288, 95)], 2.0)
    for i in range(8):
        s.line([(262, 130 + 12 * i), (288, 124 + 12 * i)], 1.2)
    s.oval(425, 140, 60, 60, 2.2)                                                    # a valve
    s.line([(365, 140), (330, 140)], 3.0)
    s.line([(485, 140), (530, 140)], 3.0)
    s.line([(425, 80), (425, 48), (385, 40), (465, 40), (425, 48)], 2.2)
    s.hatch([(383, 100), (467, 100), (467, 180), (383, 180)], 10)
    s.line([(585, 215), (625, 70), (690, 70), (725, 215)], 2.2, close=True)             # a funnel of sheet metal
    s.line([(655, 70), (655, 215)], 1.0, SOFT)
    s.measure((585, 240), (725, 240), "72", 14)
    s.number("x12", 312, 190, 26, RED, 1.8)
    s.number("x2", 520, 60, 26, RED, 1.8)
    s.corners(2)
    return s.done()


def chair():
    s = Sketch("chair", CREAM, 78)
    s.line([(60, 185), (110, 185), (145, 70), (170, 40)], 3.0)                          # someone strapped into a chair, knees up
    s.line([(110, 185), (235, 185), (255, 120)], 3.0)
    s.oval(178, 62, 20, 20, 2.2)
    s.line([(166, 86), (140, 160), (215, 150), (238, 100)], 2.4)
    s.line([(158, 100), (200, 118), (226, 112)], 2.0)
    s.line([(128, 125), (176, 138), (180, 172)], 2.4, RED)
    s.line([(162, 38), (178, 26), (204, 34), (206, 62)], 2.0, BLUE)
    s.arrow([(310, 175), (308, 110), (310, 50)], 2.4)
    s.number("4", 325, 100, 28, RED, 2.0)
    s.corners(1)
    return s.done()


def tally():
    s = Sketch("tally", KRAFT, 79)
    n = 0
    for row in range(3):
        for g in range(5):
            x, y = 34 + g * 66, 34 + row * 58
            if n > 12:
                break
            for i in range(4):
                s.line([(x + i * 10, y), (x + i * 10 + s.rng.uniform(-3, 3), y + 38)], 1.9, shake=0.8, twice=False)
            s.line([(x - 6, y + 32), (x + 38, y + 6)], 2.1, shake=0.8, twice=False)
            n += 1
    s.oval(262, 172, 42, 24, 2.0, RED)
    s.stain(320, 60, 28, k=0.3)
    s.corners(1)
    return s.done()


if __name__ == "__main__":
    a = np.ones((SIZE, SIZE, 3)) * np.array(KRAFT)
    for name, (x, y, w, h) in SHEETS.items():
        a[y:y + h, x:x + w] = globals()[name]()
        print("[SHOP] drawn", name)
    p = os.path.join(ROOT, "SourceArt", "Art", "MainIsland", "Mine", "Textures", "T_Mine_WorkshopSheets_BC.png")
    old.save(a, p)
    print("[SHOP]", p)
