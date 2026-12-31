"""
G-350: the rocket journal that lies open on the bench of the hidden workshop, and the empty open book the game writes its words on.

  blender --background --factory-startup --python Tools/Blender/build_journal_g350.py [-- <folder for pictures>]

-> SourceArt/Art/Props/Letter: SM_RocketJournal.fbx, Textures/T_RocketJournal_BC.png, T_Journal_Open.png. Then Tools/UE5/import_journal_g350.py.

SM_RocketJournal  open 30 x 21 cm, lies on its back, origin in the middle of its underside, X = up of the pages; a pencil lies on the right page
T_Journal_Open    2048 x 1400 with alpha: the leather, both pages, the shadow between them. The pages: PAPER below (UWBP_Journal goes by it)
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_letter_g310 as lt  # noqa: E402

shop, old = lt.shop, lt.old
W, H = lt.W, lt.H
LEFT, RIGHT, LEATHER, EDGE, WOOD, RED, LEAD = (6, 6, 700, 1010), (716, 6, 700, 1010), (1428, 6, 612, 500), (1428, 520, 300, 240), (1740, 520, 90, 240), (1840, 520, 90, 240), (1940, 520, 90, 240)
shop.SHEETS.update({"jleft": LEFT, "jright": RIGHT})
PAPER = (0.89, 0.83, 0.69)


def rows(s, x0, x1, y, n, col=lt.PEN, step=52, high=25):
    for i in range(n):
        lt.written(s, x0 + s.rng.uniform(-5, 6), x1 - s.rng.uniform(0, 60) if i < n - 1 else x0 + (x1 - x0) * s.rng.uniform(0.35, 0.7), y + step * i, high, s.rng, col, 1.5, s.rng.uniform(-0.006, 0.006))


def left():
    s = shop.Sketch("jleft", PAPER, 61, pen=lt.PEN)
    lt.written(s, 80, 430, 118, 36, s.rng, shop.RED, 2.2)
    s.line([(80, 142), (250, 146), (440, 139)], 2.0, shop.RED)
    rows(s, 80, 630, 215, 5)
    for i in range(6):                                                             # a list: some ticked off
        y = 520 + 62 * i
        s.line([(84, y - 22), (108, y - 22), (108, y + 2), (84, y + 2)], 1.6, close=True)
        if i < 3:
            s.line([(86, y - 12), (96, y), (120, y - 34)], 2.4, shop.RED)
        lt.written(s, 132, 132 + s.rng.uniform(260, 430), y, 24, s.rng, lt.PEN, 1.5)
    s.stain(560, 150, 58, k=0.22)
    s.smudge(420, 880, 40)
    return lt.crumple(s.done(0.5), 21, 0.05)


def right():
    s = shop.Sketch("jright", PAPER, 62, pen=shop.INK)
    x, y0, w, h = 235, 90, 170, 560                                                # the rocket
    r, l = shop.rocket_outline(x, y0, w, h)
    s.hatch([(x + 0.5 * w, y0 + 0.33 * h), (x + 0.5 * w, y0 + 0.8 * h), (x + 0.2 * w, y0 + 0.8 * h), (x + 0.2 * w, y0 + 0.33 * h)], 10)
    s.line(r, 2.6)
    s.line(l, 2.6)
    for v, k in ((0.20, 0.42), (0.50, 0.5), (0.80, 0.5), (0.86, 0.42)):
        s.line([(x - k * w, y0 + v * h), (x + k * w, y0 + v * h)], 2.0)
    s.oval(x, y0 + 0.31 * h, 24, 24, 2.2)
    for q in (-1, 1):
        s.line([(x + q * 0.5 * w, y0 + 0.60 * h), (x + q * 0.98 * w, y0 + 0.84 * h), (x + q * 0.94 * w, y0 + 0.97 * h), (x + q * 0.46 * w, y0 + 0.83 * h)], 2.4)
    for i in range(5):
        a = -0.36 + 0.18 * i
        s.line([(x + 80 * a, y0 + 0.90 * h), (x + 220 * a, y0 + 0.90 * h + s.rng.uniform(60, 100))], 2.2, shop.RED)
    for i, v in enumerate((0.12, 0.31, 0.62, 0.90)):                               # what is what
        y = y0 + v * h
        s.line([(x + 60, y), (408, y - 14), (440, y - 14)], 1.2, shop.SOFT)
        lt.written(s, 452, 640, y - 8, 21, s.rng, lt.PEN, 1.4)
    rows(s, 74, 630, 800, 4, step=50)
    s.smudge(120, 700, 34)
    return lt.crumple(s.done(0.5), 22, 0.05)


def cloudy(w, h, a, b, sizes, seed):
    c = np.clip(0.6 * old.cloud(w, h, sizes[0], seed) + 0.4 * old.cloud(w, h, sizes[1], seed + 1), 0, 1)[..., None]
    return np.array(a) * (1 - c) + np.array(b) * c


def leather(w, h, seed=31):
    a = cloudy(w, h, (0.30, 0.16, 0.09), (0.46, 0.27, 0.15), (90, 14), seed)
    f = old.cloud(w, h, 4, seed + 5, 2)[..., None]
    return np.clip(a * (0.82 + 0.36 * f), 0, 1)


def edges(w, h):
    """The cut edge of many pages"""
    g = np.random.default_rng(4)
    line = np.repeat(g.uniform(0.62, 1.02, h // 3 + 1), 3)[:h]
    return np.clip(np.array(PAPER) * 0.94 * line[:, None, None] * (0.94 + 0.1 * old.cloud(w, h, 40, 8)[..., None]), 0, 1)


def book():
    """Points in cm: right, up, off the bench"""
    V, F, uv = [], [], []

    def cell(region, u, v):
        x, y, w, h = region
        return ((x + 4 + (w - 8) * u) / W, 1 - (y + 4 + (h - 8) * (1 - v)) / H)

    def strip(points, region, nu):                                                 # rows of nu + 1 points, from below to above; both ways round are given by the order
        base, n = len(V), len(points)
        V.extend(p for row in points for p in row)
        for j in range(n - 1):
            for i in range(nu):
                q = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                F.append(tuple(base + a * (nu + 1) + b for a, b in q))
                uv.extend(cell(region, b / nu, a / (n - 1)) for a, b in q)

    def box(x0, x1, y0, y1, z0, z1, region, bend=lambda x: 0.0, n=6):
        xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
        strip([[(x, y0, z1 + bend(x)) for x in xs], [(x, y1, z1 + bend(x)) for x in xs]], region, n)
        strip([[(x, y0, z0 + bend(x)) for x in xs], [(x, y0, z1 + bend(x)) for x in xs]], region, n)
        strip([[(x, y1, z1 + bend(x)) for x in xs], [(x, y1, z0 + bend(x)) for x in xs]], region, n)
        strip([[(x0, y1, z0 + bend(x0)), (x0, y0, z0 + bend(x0))], [(x0, y1, z1 + bend(x0)), (x0, y0, z1 + bend(x0))]], region, 1)
        strip([[(x1, y0, z0 + bend(x1)), (x1, y1, z0 + bend(x1))], [(x1, y0, z1 + bend(x1)), (x1, y1, z1 + bend(x1))]], region, 1)
    box(-15.4, 15.4, -10.9, 10.9, 0.0, 0.30, LEATHER, lambda x: 0.35 * (abs(x) / 15.4) ** 6)
    lift = lambda u, thick: 0.36 + thick * (1 - (1 - min(1, u / 0.22)) ** 2.4) * (1 - 0.34 * max(0, (u - 0.22) / 0.78) ** 1.3)
    bump = lt.bumps(12, 0.05)
    nu, nv = 16, 10
    top = {}
    for side, region, thick in ((-1, LEFT, 1.05), (1, RIGHT, 1.45)):
        def at(u, v, k=1.0):                                                       # u from the spine outwards
            z = lift(u, thick) + bump(u, v) * min(1, u * 5) + (0.55 * max(0, u + abs(v - 0.08) * -3 - 0.74) * 2 if side > 0 else 0)
            return (side * (0.12 + 14.3 * u), (v - 0.5) * 20.6, 0.30 + (z - 0.30) * k)
        top[side] = at
        us = [i / nu for i in range(nu + 1)]
        us = [u ** 1.5 for u in us]
        order = us if side > 0 else us[::-1]
        base = len(V)
        for j in range(nv + 1):
            V.extend(at(u, j / nv) for u in order)
        for j in range(nv):
            for i in range(nu):
                q = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                F.append(tuple(base + a * (nu + 1) + b for a, b in q))
                uv.extend(cell(region, order[b] if side > 0 else 1 - order[b], a / nv) for a, b in q)
        strip([[at(u, 0, 0) for u in order], [at(u, 0) for u in order]], EDGE, nu)
        strip([[at(u, 1, 0) for u in order[::-1]], [at(u, 1) for u in order[::-1]]], EDGE, nu)
        vs = [j / nv for j in range(nv + 1)]
        vs = vs if side > 0 else vs[::-1]
        strip([[at(1, v, 0) for v in vs], [at(1, v) for v in vs]], EDGE, nv)
    # the pencil on the right page
    a, b = np.array(top[1](0.30, 0.10)), np.array(top[1](0.86, 0.42))
    a[2] += 0.36
    b[2] += 0.40
    d = (b - a) / np.linalg.norm(b - a)
    side = np.cross(d, (0, 0, 1))
    side /= np.linalg.norm(side)
    up = np.cross(side, d)
    L = 13.0

    def tube(t0, r0, t1, r1, region):
        ring = lambda t, r: [tuple(a + d * t + r * (side * math.cos(k * math.pi / 3) + up * math.sin(k * math.pi / 3))) for k in range(7)]
        strip([ring(t0, r0), ring(t1, r1)], region, 6)
    tube(0.0, 0.02, 0.35, 0.09, LEAD)
    tube(0.35, 0.09, 1.35, 0.36, WOOD)
    tube(1.35, 0.36, L, 0.36, RED)
    tube(L, 0.36, L + 0.01, 0.0, WOOD)
    return lt.make("SM_RocketJournal", [(p[1], -p[0], p[2]) for p in V], F, uv, False)


def open_book():
    """What the window shows"""
    w, h = 2048, 1400
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5

    def shape(x0, y0, x1, y1, r, seed, amp):                                       # how far inside a rounded, not quite straight rectangle
        n = amp * (old.cloud(w, h, 90, seed) - 0.5) * 2 + amp * 0.4 * (old.cloud(w, h, 16, seed + 1) - 0.5) * 2
        qx, qy = np.maximum(np.maximum(x0 + r - xx, xx - x1 + r), 0), np.maximum(np.maximum(y0 + r - yy, yy - y1 + r), 0)
        return np.where((qx > 0) & (qy > 0), r - np.hypot(qx, qy), np.minimum(np.minimum(xx - x0, x1 - xx), np.minimum(yy - y0, y1 - yy))) + n
    cover = shape(14, 14, w - 14, h - 14, 46, 71, 4)
    a = leather(w, h, 35)
    a = a * (0.62 + 0.38 * np.clip(cover / 26, 0, 1))[..., None]                   # the rounded edge
    seam = np.exp(-((cover - 24) / 3.0) ** 2) * (np.sin((xx + yy) * 0.28) > -0.2)
    a = a * (1 - 0.65 * seam[..., None]) + np.array((0.80, 0.66, 0.42)) * 0.65 * seam[..., None]
    inside = np.zeros((h, w, 1))
    for k in range(5, -1, -1):                                                     # the pages below stick out a little
        for x0, x1 in ((62 - 4 * k, w / 2 + 3), (w / 2 - 3, w - 62 + 4 * k)):
            d = shape(x0, 56 - 2 * k, x1, h - 56 + 2 * k, 10, 73 + k, 2)
            m = np.clip(d + 0.5, 0, 1)[..., None]
            shade = np.exp(-(np.clip(-d, 0, None) / 14) ** 2)[..., None] * 0.35 if k == 5 else 0
            a = a * (1 - shade)
            tone = (0.78 if k % 2 else 0.9) if k else 1.0
            a = a * (1 - m) + np.array(PAPER) * tone * m
            if k == 0:
                inside = np.maximum(m, inside)
    s = old.Sheet(w, h, (1, 1, 1), 93)
    p = np.array(PAPER) * (0.965 + 0.05 * s.grain[..., None]) * (0.93 + 0.12 * old.cloud(w, h, 190, 94)[..., None])
    e = np.minimum(np.minimum(xx - 62, w - 62 - xx), np.minimum(yy - 56, h - 56 - yy))
    brown = (np.exp(-np.maximum(e, 0) / 40) * (0.35 + 0.5 * old.cloud(w, h, 80, 95)))[..., None]
    p = p * (1 - brown) + p * np.array((0.74, 0.55, 0.34)) * brown
    p = lt.crumple(p, 96, 0.035)
    c = np.abs(xx - w / 2)                                                         # the pages bend into the spine
    p = p * (1 - 0.62 * np.exp(-c / 26) - 0.22 * np.exp(-c / 95) + 0.05 * np.exp(-((c - 210) / 90) ** 2))[..., None]
    for x, y, r, k in ((1770, 1210, 88, 0.20), (230, 1250, 60, 0.15)):
        q = np.hypot(xx - x, yy - y) + 12 * (old.cloud(w, h, 50, int(x)) - 0.5)
        m = ((np.exp(-((q - r) / 4.5) ** 2) + 0.22 * np.clip((r - q) / 12, 0, 1)) * k)[..., None]
        p = p * (1 - m) + p * np.array((0.62, 0.44, 0.26)) * m
    a = a * (1 - inside) + p * inside
    return np.concatenate((np.clip(a, 0, 1), np.clip(cover + 0.5, 0, 1)[..., None]), -1)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = 0.01                            # everything here is in cm
    full = np.ones((H, W, 3)) * np.array(PAPER) * 0.85
    for region, picture in ((LEFT, left()), (RIGHT, right()), (LEATHER, leather(*LEATHER[2:])), (EDGE, edges(*EDGE[2:])), (WOOD, cloudy(*WOOD[2:], (0.80, 0.62, 0.40), (0.68, 0.50, 0.30), (30, 6), 3)),
                            (RED, cloudy(*RED[2:], (0.62, 0.15, 0.10), (0.50, 0.10, 0.07), (30, 6), 4)), (LEAD, cloudy(*LEAD[2:], (0.16, 0.15, 0.16), (0.24, 0.23, 0.24), (30, 6), 5))):
        x_, y_, w_, h_ = region
        full[y_:y_ + h_, x_:x_ + w_] = picture
    u_ = np.linspace(0, 1, 700)                                                    # the bend at the spine, as on a real book
    full[6:1016, 6:706] *= (1 - 0.45 * np.exp(-(1 - u_) * 22))[None, :, None]
    full[6:1016, 716:1416] *= (1 - 0.45 * np.exp(-u_ * 22))[None, :, None]
    skin = lt.png(full, "T_RocketJournal_BC")
    lt.png(open_book(), "T_Journal_Open")
    A = book()
    lt.save(A)
    if lt.LOOK:
        from mathutils import Vector
        lt.look(A, bpy.data.objects.new("none", None), skin)
        s_ = bpy.context.scene
        s_.camera.location = (-34, 12, 26)
        s_.camera.rotation_euler = (Vector((0, 0, 0)) - s_.camera.location).to_track_quat("-Z", "Y").to_euler()
        s_.render.filepath = os.path.join(lt.LOOK, "lt_journal.png")
        bpy.ops.render.render(write_still=True)
