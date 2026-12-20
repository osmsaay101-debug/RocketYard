"""G-41: the stone crab of the mine (SK_MineCrab). Its shell is a lump of the mine's rock; run through build_mine_crabbat_g41.py."""
import math
import os
import sys

import numpy as np
from build_mine_crabbat_g41 import (
    FLIP, FPS, WORK, A, Part, Rig, Z, blend_rot, blob, cone, ease, euler, fbm, frame, frozen, join, make_anim, make_mesh,
    move, noise, noise3, normals, picture, rot, scene, smax, spring, srgb, step, surface, tl, tube, unit, worley,
)

C_HIP = 21.0
LEGS = {"FL": (A(13, 16, C_HIP), 38.0), "ML": (A(0, 17.5, C_HIP), 90.0), "RL": (A(-13, 16, C_HIP), 140.0),
        "FR": (A(13, -16, C_HIP), -38.0), "MR": (A(0, -17.5, C_HIP), -90.0), "RR": (A(-13, -16, C_HIP), -140.0)}
L_COXA, L_KNEE, L_FOOT = A(6, 0, 1), A(25, 0, 6), A(31, 0, -C_HIP)                 # in the leg's own plane, from the hip
FEET = {"FL": (34, 39), "ML": (-1, 48), "RL": (-33, 39)}                           # where they stand
FEET.update({k[0] + "R": (v[0], -v[1]) for k, v in list(FEET.items())})
S_BIG, E_BIG, W_BIG, T_BIG = A(19, -16, 20), A(28, -32, 23), A(37, -30, 21), A(52, -7, 17)
S_SML, E_SML, W_SML, T_SML = A(19, 15, 20), A(28, 28, 22), A(36, 26.5, 20), A(46, 13, 17)
SHELL_C, SHELL_R = A(-2, 0, 27), A(32, 41, 29)
OCHRE, OCHRE_D, PALE, BONE, ORE, DARK = [srgb(h) for h in ("#7C5B3A", "#443229", "#C99A72", "#E0BE97", "#7E4A2E", "#1E1612")]


# =====================================================================================================================
# 1. Sculpt
# =====================================================================================================================
def shell_field(x):
    rnd = np.random.default_rng(7)
    q = x + 1.6 * noise3(x / 11, 40)
    d = blob(q, SHELL_C, SHELL_R)
    d = join(d, blob(q, (-14, 17, 43), (14, 14, 11)), blob(q, (4, -22, 41), (15, 13, 11)), blob(q, (16, 15, 36), (11, 14, 10)), k=3)
    flat = x + 0.5 * noise3(x / 7, 90)
    for i in range(34):                                                           # broken faces
        n = rnd.normal(size=3) + (0, 0, 0.45)
        n = unit((n[0], n[1], max(n[2], -0.1)))
        far = np.linalg.norm(SHELL_R * n) * rnd.uniform(0.80, 0.97)
        d = smax(d, (flat - SHELL_C) @ n - far, 0.7)
    d = smax(d, -(d + 4.6), 1.2)                                                   # hollow
    # the rim: four corner lobes reach down, high arches for legs, face and the pale back
    a = np.abs(np.arctan2(x[:, 1] / 41, (x[:, 0] + 2) / 32))
    lobes = step(np.abs(a - 0.88), 0.46, 0.1) + step(np.abs(a - 2.28), 0.44, 0.1)
    rim = 25.5 - 7.5 * lobes + 1.2 * noise(x * (0.16, 0.16, 0), 9) + 3.0 * step(-x[:, 0], 20, 30)
    return smax(d, rim - x[:, 2], 1.2)


def parts():
    out = []

    # ---- the shell: facets, splits, flakes, dull ore
    v, t = surface(shell_field, (-42, -50, 10), (36, 50, 62), 0.62)
    n = normals(v, t)
    outer = step(np.einsum('ij,ij->i', n, v - SHELL_C + (0, 0, 8)), -4, 4)
    warp = v + 2.2 * noise3(v / 5, 60)
    f1, f2, cid = worley(warp / (17, 17, 13), 3)
    crack = np.exp(-((f2 - f1) / 0.045) ** 2) * step(fbm(v / 14, 2, 8), -0.45, 0.1)
    g1, g2, gid = worley(warp / 5.5, 5)
    disp = (cid - 0.5) * 1.9 + (gid - 0.5) * 0.8 + 0.5 * fbm(v / 4, 3, 21) - 1.3 * crack - 0.25 * np.exp(-((g2 - g1) / 0.06) ** 2)
    spots = A((18, -18, 47), (2, 10, 55), (-20, -14, 45), (-16, 26, 42), (22, 14, 39), (-4, -35, 38), (6, 33, 38), (-31, 3, 36), (27, -5, 34))
    near = np.min([np.linalg.norm(v - s, axis=1) - r for s, r in zip(spots, (4.5, 3.2, 4.8, 3.6, 3.4, 4.2, 3.0, 3.4, 2.6))], 0)
    ore = step(near + 2.6 * fbm(v / 2.6, 3, 31), 1.6, 0.2) * outer * step(worley(v / 2.7, 9)[0], 0.66, 0.50)
    disp += 0.6 * ore
    v = v + n * (disp * (0.25 + 0.75 * outer))[:, None]
    tone = A(1.03, 0.85, 0.63) * ((1 + 0.22 * (cid - 0.5)) * (1 - 0.45 * crack) * (1 + 0.28 * step(normals(v, t)[:, 2], 0.5, 1.0) * outer))[:, None]
    col = tone * 0.80 * outer[:, None] + A(0.55, 0.40, 0.27) * (1 - outer[:, None])
    flecks = ORE * A(0.62, 0.66, 0.8) * (0.7 + 1.5 * step(noise(v / 1.1, 3), -0.1, 0.5))[:, None]
    col = col * (1 - ore[:, None]) + flecks * ore[:, None]
    out.append(Part("Shell", v, t, col, 0.88 - 0.36 * ore, 1850, 1.0, rock=1 - 0.75 * ore))

    def chitin(name, field, lo, hi, vox, count, share, color, rough=0.62, rocky=0.0, bumps=0.25, glow=0.0):
        v, t = surface(field, lo, hi, vox)
        n = normals(v, t)
        k = bumps * (1.6 * np.maximum(0.45 - worley(v / 2.4, 13)[0], 0) + 0.5 * fbm(v / 2.0, 3, 5))
        out.append(Part(name, v + n * k[:, None], t, color(v, n) if callable(color) else color, rough, count, share, rock=rocky, glow=glow))

    # ---- belly and face under the shell
    def body(x):
        d = join(blob(x, (2, 0, 25), (23, 25, 9)), blob(x, (17, 0, 23), (11, 14, 7.5)), k=5)
        for s in (-1, 1):
            d = smax(d, -blob(x, (28.5, 7 * s, 25.5), (4, 3.6, 3.2)), 1.0)          # eye hollows
            d = join(d, cone(x, (24, 2.5 * s, 27.5), (29, 1.2 * s, 26.0), 1.5, 0.5), cone(x, (20, 13 * s, 25), (28.5, 12 * s, 25), 2.2, 0.4), k=1.2)
        for i in range(4):                                                         # plates on the belly
            d = smax(d, 0.55 - np.maximum(np.abs(x[:, 0] - (10 - 8 * i)), np.maximum(x[:, 2] - 19, 0)), 0.8)
        return d

    def body_c(v, n):
        k = step(v[:, 2], 22, 17)[:, None]
        return OCHRE_D * 1.1 * (1 - k) + PALE * 0.75 * k
    chitin("Body", body, (-28, -32, 10), (36, 32, 38), 0.6, 500, 0.62, body_c)

    # ---- the soft pale sac at the back
    ring = lambda x: np.abs(((x[:, 0] + 40 + 1.1 * noise(x / 6, 70)) / 4.4) % 1.0 - 0.5) * 4.4  # noqa: E731

    def sac(x):
        return blob(x, (-25, 0, 22.5), (13.5, 16, 8.0)) - 0.7 + 0.5 * noise(x / 2.5, 71) + 1.5 * np.exp(-(ring(x) / 0.55) ** 2)

    def sac_c(v, n):
        k = np.exp(-(ring(v) / 0.8) ** 2)[:, None]
        blush = (0.5 + 0.5 * noise(v / 4, 3))[:, None]
        return (BONE * (1 - 0.25 * blush) + A(0.10, -0.02, -0.02) * blush) * (1 - k) + srgb("#A4644A") * k
    chitin("Sac", sac, (-44, -21, 9), (-8, 21, 34), 0.5, 440, 0.8, sac_c, 0.42, bumps=0.2)

    # ---- one leg, used six times (its own plane: X outwards, hip at the origin)
    def joints(a, b, tip=None):
        def c(v, n):
            k = step(np.minimum(np.linalg.norm(v - a, axis=1), np.linalg.norm(v - b, axis=1)), 4.6, 2.6)[:, None] * 0.75
            spots_ = step(fbm(v / 3.2, 3, 17), -0.1, 0.35)[:, None]
            c_ = (OCHRE_D * 1.15 * (1 - spots_) + OCHRE * 0.95 * spots_) * (0.75 + 0.6 * step(n[:, 2], -0.2, 0.9))[:, None] * (1 - k) + PALE * 0.6 * k
            if tip is not None:
                q = step(np.linalg.norm(v - tip, axis=1), 9, 4)[:, None]
                c_ = c_ * (1 - q) + DARK * q
            return c_
        return c

    def coxa(x):
        return join(cone(x, (-3, 0, -0.5), (4, 0, 0.8), 4.6, 3.6), blob(x, L_COXA, (3.4, 3.8, 3.6)), k=1.5)
    chitin("Coxa", coxa, (-10, -7, -8), (12, 7, 8), 0.4, 90, 0.7, OCHRE_D * 1.5)
    mid = (L_COXA + L_KNEE) / 2 + (0, 0, 1)

    def femur(x):
        q = x * (1, 1.25, 1)
        d = join(cone(q, L_COXA, mid, 2.6, 3.7), cone(q, mid, L_KNEE - (2, 0, 0), 3.7, 3.4), blob(x, L_KNEE, (3.5, 4.0, 3.5)), k=1.8)
        for i, h in ((0.25, 2.0), (0.5, 2.8), (0.75, 2.4)):
            c = L_COXA + (L_KNEE - L_COXA) * i + (0, 0, 3.4)
            d = join(d, cone(x, c, c + (1.4, 0, h), 1.3, 0.25), k=1.0)
        return d
    chitin("Femur", femur, (0, -7, -5), (31, 7, 16), 0.38, 170, 0.85, joints(L_COXA, L_KNEE), rocky=0.25, bumps=0.5)

    def tibia(x):
        a, b = L_KNEE, L_FOOT
        m1, m2 = a + (b - a) * 0.16 + (1.5, 0, 0), a + (b - a) * 0.55 + (2.3, 0, 0)
        q = x * (1, 1.15, 1)
        d = join(blob(x, a, (3.3, 3.4, 3.3)), cone(q, a, m1, 2.3, 3.3), cone(q, m1, m2, 3.3, 2.2), cone(q, m2, b, 2.2, 0.35), k=1.5)
        d = join(d, blob(x, m1 + (0, 0, -0.5), (4.0, 3.8, 1.6)), k=1.0)
        for i, s in ((0.28, 1), (0.42, -1), (0.56, 1), (0.70, -1)):
            c = a + (b - a) * i + (2.6, 0, 0)
            d = join(d, cone(x, c, c + (3.0, 0.9 * s, -1.2), 1.0, 0.2), k=0.8)
        return d
    chitin("Tibia", tibia, (18, -6, -23), (40, 6, 12), 0.36, 210, 0.9, joints(L_KNEE, L_KNEE, L_FOOT), rocky=0.15, bumps=0.5)

    # ---- claws: arm, wrist, hand with the fixed finger, moving finger (built at their place in the rest pose)
    def claw(tag, s, e, w, tip, g, counts, share):
        fr = frame(tip - w, Z)
        loc = lambda x: ((x - w) @ fr) / g  # noqa: E731
        big = tag == "Big"
        fat, r, vox = (1.0, 3.4, 0.42) if big else (0.72, 2.4, 0.3)

        def arm(x):
            c = (s + e) / 2 + (0, 0, r)
            return join(cone(x, s, e, r, r * 1.35), blob(x, e, r * 1.3), cone(x, c, c + (2, 0, 2.4), 1.3, 0.2), k=1.2)
        chitin(tag + "Arm", arm, np.minimum(s, e) - 8, np.maximum(s, e) + 8, 0.4, counts[0], 0.7, joints(s, e), rocky=0.25)

        def wrist(x):
            m = (e + w) / 2
            d = join(blob(x, m, r * 1.55), cone(x, e, w, r * 1.1, r * 1.1), k=2)
            for o in ((1, 1.1, 1.4), (-0.3, 1.3, 1.0), (1.2, -0.1, 1.7)):
                o = A(*o) * (1, np.sign(s[1]), 1)
                d = join(d, cone(x, m + o * r * 0.75, m + o * r * 1.35, 1.3 * r / 3.4, 0.2), k=0.9)
            return d
        chitin(tag + "Wrist", wrist, np.minimum(e, w) - 11, np.maximum(e, w) + 11, 0.4, counts[1], 0.75, joints(w, w), rocky=0.4)

        def hand(x):
            q = loc(x)
            d = join(blob(q, (8, 0, -0.3), (10, 5.6 * fat, 8.4 * fat)), cone(q, (0, 0, 0), (4, 0, 0), 3.2, 4.5), k=2)
            d = join(d, tube(q, A((12, 0, -3.8), (21, 0, -5.6), (27, 0, -3.6), (29.5, 0, -0.6)), (4.2, 3.2, 1.9, 0.5)), k=2)
            for i, (a, rr) in enumerate(((15.5, 1.5), (18.6, 1.9), (21.8, 1.5), (24.6, 1.2))):      # teeth
                d = join(d, blob(q, (a, 0.2 * (-1) ** i, -2.6 - 0.1 * i), rr), k=0.6)
            for a, h in ((2.5, 6.0), (6.0, 7.9), (9.8, 7.9)):                       # crest
                d = join(d, cone(q, (a, 0, h * fat), (a - 1.0, 0, h * fat + 2.4), 1.6, 0.3), k=1.0)
            return smax(d, -blob(q, (14.8, 0, 3.6), (3.4, 4.2, 3.2)), 0.8) * g        # the hinge

        def finger(x):
            q = loc(x)
            d = tube(q, A((13.2, 0, 4.2), (19, 0, 8.6), (25.5, 0, 6.8), (29.3, 0, 1.6)), (3.5 * fat + 0.4, 3.0, 2.1, 0.5), k=1.2)
            for a, h, rr in ((18.0, 5.2, 1.5), (21.4, 5.0, 1.7), (24.6, 4.0, 1.3)):
                d = join(d, blob(q, (a, 0, h), rr), k=0.6)
            return join(d, cone(q, (17, 0, 10.5), (17.5, 0, 13.2), 1.4, 0.25), k=0.8) * g

        def color(v, n):
            q = loc(v)
            spots_ = step(fbm(v / (4.5 * g), 3, 23), -0.25, 0.35)[:, None]
            base = (OCHRE_D * A(1.4, 1.0, 0.85) * (1 - spots_) + OCHRE * A(1.05, 0.85, 0.72) * spots_) * (0.75 + 0.55 * step(n[:, 2], -0.5, 0.9))[:, None]
            k = step(q[:, 0], 19, 25)[:, None]
            teeth = (step(q[:, 2], -2.9, -1.4) * step(q[:, 2], 5.6, 4.4) * step(q[:, 0], 14.5, 16))[:, None] * 0.8
            return (base * (1 - k) + DARK * 1.3 * k) * (1 - teeth) + BONE * 0.7 * teeth
        corner = np.array([w + fr @ (A(a, b, c) * g) for a in (-6, 34) for b in (-9, 9) for c in (-12, 17)])
        chitin(tag + "Hand", hand, corner.min(0), corner.max(0), vox, counts[2], share, color, 0.55, 0.35, 0.4 if big else 0.25)
        chitin(tag + "Finger", finger, corner.min(0), corner.max(0), vox, counts[3], share, color, 0.55, 0.25, 0.3 if big else 0.2)
    claw("Big", S_BIG, E_BIG, W_BIG, T_BIG, 1.0, (110, 200, 560, 260), 0.95)
    claw("Sml", S_SML, E_SML, W_SML, T_SML, 0.56, (70, 110, 250, 120), 0.8)

    # ---- eye on its stalk, feeler, mouth plate (the left ones; the right ones are mirrored)
    ball = A(35.5, 9.5, 35)

    def eye(x):
        d = tube(x, A((24, 6.5, 24), (31, 7.5, 26), (34.5, 9, 32)), (1.9, 1.5, 1.3), k=1)
        return np.minimum(join(d, blob(x, ball - (0.4, 0, 1.2), (2.9, 2.9, 2.6)), k=1.0), blob(x, ball, 3.0))
    v, t = surface(eye, (20, 2, 20), (41, 15, 41), 0.28)
    on = step(np.linalg.norm(v - ball, axis=1), 3.3, 3.1) * step(v[:, 2] - ball[2], -1.3, -0.7)
    q = (v - ball - (0, 0, 0.3)) / 3.0
    r = np.hypot(q[:, 1] - 0.10, q[:, 2])
    iris = step(r, 0.80, 0.70) * step(q[:, 0], 0.1, 0.3) * on
    slit = step(np.hypot((q[:, 1] - 0.10) / 0.56, q[:, 2] / 0.20), 1.1, 0.9)
    amber = srgb("#E08A1E") * (0.45 + 0.75 * step(r, 0.75, 0.25))[:, None]
    c = OCHRE_D * 1.2 * (1 - on[:, None]) + A(0.012, 0.008, 0.006) * on[:, None]
    c = c * (1 - iris[:, None]) + (amber * (1 - slit[:, None]) + A(0.004, 0.002, 0.002) * slit[:, None]) * iris[:, None]
    out.append(Part("Eye", v, t, c, 0.6 - 0.45 * on, 190, 1.7, glow=iris * (1 - slit)))

    def feeler(x):
        return tube(x, A((26, 3.5, 25), (34, 6, 27), (41, 9, 25), (46, 11.5, 20.5)), (0.95, 0.7, 0.45, 0.2), k=0.5)
    chitin("Feeler", feeler, (23, 1, 17), (49, 14, 30), 0.25, 60, 0.7, OCHRE_D * 2.2, bumps=0.05)

    def mouth(x):
        d = join(blob(x, (26.5, 3.0, 19.5), (2.2, 2.9, 4.6)), cone(x, (27, 3.2, 17), (28.2, 1.2, 12.6), 1.7, 0.5), k=1.2)
        return smax(d, 0.15 - x[:, 1], 0.4)
    chitin("Mouth", mouth, (22, -1, 10), (32, 8, 27), 0.28, 90, 1.0, lambda v, n: OCHRE * 1.2 * step(v[:, 2], 8, 20)[:, None] + PALE * 0.2, bumps=0.15)
    return out


def leg_place(leg):
    m = move(LEGS[leg][0], rot(Z, LEGS[leg][1]))
    return m if leg[1] == "L" else m @ FLIP


def instances(p):
    one = np.eye(4)
    inst = [(p["Shell"], one, "shell"), (p["Body"], one, "body"),
            (p["Sac"], one, lambda v: {"sac": step(v[:, 0], -10, -20) + 0.01, "body": 1.0 - step(v[:, 0], -10, -20)})]
    for k in LEGS:
        for n in ("Coxa", "Femur", "Tibia"):
            inst.append((p[n], leg_place(k), "%s_%s" % (n.lower(), k)))
    for t in ("Big", "Sml"):
        for n in ("Arm", "Wrist", "Hand", "Finger"):
            inst.append((p[t + n], one, t.lower() + "_" + n.lower()))
    for s, m in (("L", one), ("R", FLIP)):
        inst.append((p["Eye"], m, lambda v, s=s: {"eye_" + s: step(v[:, 0], 25, 30) + 0.01, "body": 1 - step(v[:, 0], 25, 30)}))
        inst.append((p["Feeler"], m, lambda v, s=s: {"feeler1_" + s: 1.01 - step(v[:, 0], 33, 37), "feeler2_" + s: step(v[:, 0], 33, 37)}))
        inst.append((p["Mouth"], m, "mouth_" + s))
    return inst


# =====================================================================================================================
# 2. Rig and pose helpers
# =====================================================================================================================
def rig():
    b = [("root", None, (0, 0, 0), (0, 10, 0)), ("body", "root", (0, 0, 24), (10, 0, 24)), ("shell", "body", (-2, 0, 30), (-2, 0, 45)),
         ("sac", "body", (-16, 0, 23), (-34, 0, 21))]
    for k in LEGS:
        m = leg_place(k)
        at = [m[:3, :3] @ p + m[:3, 3] for p in (A(0, 0, 0), L_COXA, L_KNEE, L_FOOT)]
        for i, n in enumerate(("coxa", "femur", "tibia")):
            b.append(("%s_%s" % (n, k), "body" if i == 0 else "%s_%s" % (("coxa", "femur")[i - 1], k), at[i], at[i + 1]))
    for t, s, e, w, tip, g in (("big", S_BIG, E_BIG, W_BIG, T_BIG, 1.0), ("sml", S_SML, E_SML, W_SML, T_SML, 0.56)):
        hinge = w + frame(tip - w, Z) @ (A(13.2, 0, 4.2) * g)
        b += [(t + "_arm", "body", s, e), (t + "_wrist", t + "_arm", e, w), (t + "_hand", t + "_wrist", w, tip), (t + "_finger", t + "_hand", hinge, tip + (0, 0, 2))]
    for s, f in (("L", 1), ("R", -1)):
        m = A(1, f, 1)
        b += [("eye_" + s, "body", A(26, 6.8, 24.6) * m, A(35.5, 9.5, 35) * m), ("feeler1_" + s, "body", A(26, 3.5, 25) * m, A(35, 6.4, 26.8) * m),
              ("feeler2_" + s, "feeler1_" + s, A(35, 6.4, 26.8) * m, A(46, 11.5, 20.5) * m), ("mouth_" + s, "body", A(25, 3.4, 23) * m, A(27, 2.5, 13) * m)]
    return Rig(b)


L1, L2 = np.linalg.norm(L_KNEE - L_COXA), np.linalg.norm(L_FOOT - L_KNEE)
E1, E2 = [math.degrees(math.atan2(d[2], d[0])) for d in (L_KNEE - L_COXA, L_FOOT - L_KNEE)]


def leg_ik(body, leg, foot):
    """Yaw from the rest direction and the lift of both long segments (degrees) that put the tip of the leg on `foot` (world)"""
    h, yaw0 = LEGS[leg]
    p = (np.linalg.inv(body) @ np.append(foot, 1.0))[:3] - h
    yaw = (math.degrees(math.atan2(p[1], p[0])) - yaw0 + 180) % 360 - 180
    r, z = math.hypot(p[0], p[1]) - L_COXA[0], p[2] - L_COXA[2]
    d = min(max(math.hypot(r, z), abs(L1 - L2) + 0.5), L1 + L2 - 0.05)
    a = math.atan2(z, r)
    e1 = a + math.acos((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))
    e2 = math.atan2(d * math.sin(a) - L1 * math.sin(e1), d * math.cos(a) - L1 * math.cos(e1))
    return A(yaw, math.degrees(e1), math.degrees(e2) - (360 if e2 > math.pi / 2 else 0))


def leg_pose(pose, leg, ang):
    yaw0 = math.radians(LEGS[leg][1])
    side = np.cross(A(math.cos(yaw0), math.sin(yaw0), 0), Z)
    yaw, e1, e2 = ang
    for n, r in (("coxa_", rot(Z, yaw)), ("femur_", rot(side, e1 - E1)), ("tibia_", rot(side, (e2 - E2) - (e1 - E1)))):
        pose[n + leg] = (r, np.zeros(3), 1.0)


# claw poses in the body's axes: (direction, up) of arm, wrist and hand, then how far the finger opens
CLAW0 = {"big": [(E_BIG - S_BIG, Z), (W_BIG - E_BIG, Z), (T_BIG - W_BIG, Z)], "sml": [(E_SML - S_SML, Z), (W_SML - E_SML, Z), (T_SML - W_SML, Z)]}
CLAW = {
    "big": {"guard": CLAW0["big"] + [6],
            "up": [((1, -9, 11), Z), ((1, 1, 9), (-1, 0, 0)), ((0.15, 0.45, 1), (-1, 0.2, 0.2)), 42],
            "up2": [((-2, -9, 12), Z), ((-2, 1, 9), (-1, 0, 0)), ((-0.15, 0.45, 1), (-1, 0.2, 0.0)), 50],
            "slam": [((15, -8, -3), Z), ((9, 2, -5), Z), ((1, 0.22, -0.30), (0.3, 0, 1)), 2],
            "fold": [((-6, 10, 3), Z), ((-9, 2, 1), Z), ((-1, 0.25, 0.05), Z), 0],
            "limp": [((7, -12, -9), Z), ((8, 3, -5), Z), ((1, 0.9, -0.5), (0, -1, 1)), 24],
            "flinch": [((4, -14, 7), Z), ((8, 4, 2), Z), ((0.6, 1, 0.1), Z), 20]},
    "sml": {"guard": CLAW0["sml"] + [6],
            "up": [((8, 12, 6), Z), ((8, -2, 3), Z), ((1, -0.5, 0.35), Z), 34],
            "slam": [((5, 13, 2), Z), ((8, -3, -1), Z), ((0.8, -1, -0.1), Z), 4],
            "fold": [((-6, -9, 3), Z), ((-7, -2, 1), Z), ((-1, -0.2, 0.05), Z), 0],
            "limp": [((7, 10, -8), Z), ((7, -4, -6), Z), ((0.7, -1, -0.8), Z), 26],
            "flinch": [((4, 12, 7), Z), ((7, -4, 2), Z), ((0.5, -1, 0.1), Z), 20]},
}


def claw_pose(pose, side, mixes, extra=None, size=1.0):
    """mixes: [(pose name, weight)], blended one after the other; extra: a turn added to the whole claw"""
    def absolute(which):
        c = CLAW[side][which]
        return [frame(d, u) @ frame(*CLAW0[side][i]).T for i, (d, u) in enumerate(c[:3])], c[3]
    cur, opened = absolute(mixes[0][0])
    for n, w in mixes[1:]:
        r, o = absolute(n)
        cur, opened = [blend_rot(a, b, w) for a, b in zip(cur, r)], opened + (o - opened) * float(w)
    if extra is not None:
        cur = [extra @ cur[0], extra @ extra @ cur[1], extra @ cur[2]]
    up = np.eye(3)
    for i, n in enumerate(("arm", "wrist", "hand")):
        pose["%s_%s" % (side, n)] = (up.T @ cur[i], np.zeros(3), size if i == 0 else 1.0)
        up = cur[i]
    tip, w = (T_BIG, W_BIG) if side == "big" else (T_SML, W_SML)
    pose[side + "_finger"] = (rot(np.cross(unit(tip - w), Z), opened), np.zeros(3), 1.0)


FOLD = {"F": A(112, 12, -172), "M": A(55, 8, -172), "R": A(-100, 12, -172)}           # legs tucked in: yaw, upper, lower
CURL = {"F": A(10, 62, -122), "M": A(0, 70, -128), "R": A(-10, 60, -124)}             # dead legs
SINK = -27.0


# =====================================================================================================================
# 3. Clips
# =====================================================================================================================
def clips(rg, rim):
    made = {}
    tucked_eye = (euler(0, -30, 0), A(-15, -1, -2.0))

    def pose_of(body, shell=(0, 0, 0, 0), feet=None, tuck=0.0, legs=None, big=(), sml=(), eyes=((0, 0, 0), (0, 0, 0)), feel=(0, 0), mouth=0.0,
                sac=(0, 0, 1.0), extra=(None, None), eye_tuck=None):
        """body = (shift, roll, pitch, yaw), shell = (lift, roll, pitch, yaw) on top of it; tuck 0..1 hides legs, claws, eyes under the shell"""
        p = {"body": (euler(*body[1:]), np.asarray(body[0], float), 1.0), "shell": (euler(*shell[1:]), A(0, 0, shell[0]), 1.0)}
        d = rg.solve({"body": p["body"]})["body"]
        for k in LEGS:
            fold = FOLD[k[0]] * (1 if k[1] == "L" else -1, 1, 1)
            if legs:
                ang = legs[k]
            elif tuck >= 1:
                ang = fold
            else:
                ang = leg_ik(d, k, feet[k] if feet else A(*FEET[k], 0)) * (1 - tuck) + fold * tuck
            leg_pose(p, k, ang)
            p["coxa_" + k] = (p["coxa_" + k][0], np.zeros(3), 1 - 0.25 * tuck)
        hide = [("fold", tuck)] if tuck else []
        claw_pose(p, "big", [("guard", 1)] + list(big) + hide, extra[0], 1 - 0.12 * tuck)
        claw_pose(p, "sml", [("guard", 1)] + list(sml) + hide, extra[1])
        for i, s in enumerate(("L", "R")):
            f, q = 1 - 2 * i, tuck if eye_tuck is None else eye_tuck[i]
            p["eye_" + s] = (blend_rot(euler(*eyes[i]), tucked_eye[0], q), tucked_eye[1] * (1, f, 1) * q, 1 - 0.15 * q)
            up, si = feel if np.ndim(feel[0]) == 0 else feel[i]
            p["feeler1_" + s] = (euler(0, up * (1 - tuck) - 75 * tuck, si * f), A(-9, 0, 0) * tuck, 1 - 0.3 * tuck)
            p["feeler2_" + s] = (euler(0, up * 0.8 * (1 - tuck) - 70 * tuck, si * f), np.zeros(3), 1.0)
            p["mouth_" + s] = (euler(0, 0, mouth * f), np.zeros(3), 1.0)
        p["sac"] = (euler(0, sac[0], sac[1]), A(9, 0, 2) * tuck, sac[2] * (1 - 0.15 * tuck))
        return p

    # asleep: a lump of rock that breathes a little (quick in, slow out)
    n, out = 90, []
    for f in range(n + 1):
        u = (f % n) / n
        b = step(u, 0.0, 0.34) if u < 0.34 else 1 - step(u, 0.42, 1.0)
        out.append(pose_of((A(0, 0, SINK + 0.40 * b), 0.25 * b, 0.5 * b, 0), (0.15 * b, 0, 0, 0), tuck=1.0))
    made["Sleep"] = out

    # waking: shivers, sinks a hair, heaves up on one side first, the eyes pop last
    n, out = 27, []
    lift = np.array([float(tl(f, (0, SINK), (7, SINK + 1.0), (9, SINK - 0.8), (17, 3.5, "o"), (21, -1.6), (27, 0))) for f in range(n + 1)])
    late = spring(lift, 3.2, 0.4)
    for f in range(n + 1):
        sh = tl(f, (0, 0), (2, 1), (7, 1.6), (10, 0.2), (27, 0)) * A(math.sin(f * 2.9), math.sin(f * 2.3 + 1), math.sin(f * 3.4))
        body = (A(sh[0] * 0.5, sh[1] * 0.6, lift[f]), sh[1] * 1.8 + tl(f, (9, 0), (13, 5), (18, -2), (24, 0)),
                sh[0] * 1.2 + tl(f, (9, 0), (13, -7), (18, 5), (24, 0)), 0)
        feet = {k: np.append(A(*v) * tl(f, (8, 0.62), (14, 0.8), (20, 1.0)), tl(f, (8 + j % 3, 2), (12 + j % 3, 6), (16 + j % 3, 0, "i")))
                for j, (k, v) in enumerate(FEET.items())}
        out.append(pose_of(body, (np.clip((late[f] - lift[f]) * 0.10, -1.5, 1.5), 0, sh[2] * 1.2, 0), feet, float(tl(f, (0, 1), (8, 1), (17, 0))),
                           eyes=[(0, float(tl(f, (18 + i, 0), (20 + i, 16, "o"), (23 + i, -7), (26, 0))), 0) for i in (0, 1)],
                           eye_tuck=[float(tl(f, (14 + i, 1), (18 + i, 0, "o"))) for i in (0, 1)],
                           feel=(tl(f, (14, -40), (20, 18, "o"), (27, 0)), 0), big=[("up", tl(f, (12, 0.35), (19, 0.28), (27, 0)))]))
    made["Wake"] = out

    # scuttle: two rounds of alternating tripods, a foot stays on its spot at 150 cm/s
    cyc, speed, n = 12, 150.0, 24
    amp = speed * cyc / FPS * 0.5 / 2
    tripod = {"FL": 0.0, "MR": 0.0, "RL": 0.0, "FR": 0.5, "ML": 0.5, "RR": 0.5}
    w = 2 * math.pi / cyc
    bob = np.array([(1.3 * math.cos(2 * w * f - 0.9), 3.2 * math.sin(w * f + 0.5), 2.6 * math.sin(w * f - 0.6), 1.3 * math.sin(2 * w * f) + 0.6 * math.sin(w * f / 2))
                    for f in range(n)])                                              # height, roll, yaw, pitch
    lag, soft = spring(bob, 2.6, 0.30, True) - bob, spring(bob, 4.2, 0.22, True) - bob
    out = []
    for f in range(n + 1):
        i = f % n
        feet = {}
        for k, ph in tripod.items():
            u = (i / cyc + ph) % 1.0
            if u < 0.5:
                at = A(amp - 4 * amp * u, 0, 0)
            else:
                s = (u - 0.5) * 2
                at = A(-amp + 2 * amp * ease(s, "s"), 2.0 * math.sin(math.pi * s) * np.sign(FEET[k][1]), 8.5 * math.sin(math.pi * s ** 0.8))
            feet[k] = A(*FEET[k], 0) + at
        b, l_, s_ = bob[i], lag[i], soft[i]
        out.append(pose_of((A(0, b[2] * 0.4, -2.0 + b[0]), b[1], b[3] - 2.5, b[2]), (np.clip(l_[0] * 0.45, -1, 1), l_[1] * 0.5, l_[3] * 0.7, 0), feet,
                           eyes=[(s_[1] * 1.6, s_[0] * 5 + 4 * math.sin(w * i / 2 + j), s_[2] * 2) for j in (0, 1)],
                           feel=[(s_[0] * 9 + 6 * math.sin(w * i + 2 * j), 8 * math.sin(w * i / 2 + 3 * j)) for j in (0, 1)],
                           mouth=8 + 9 * math.sin(1.5 * w * i), sac=(s_[0] * 4 - 3, s_[2] * 2.5, 1 + 0.02 * s_[0]),
                           big=[("up", 0.10)], sml=[("up", 0.25 + 0.15 * math.sin(w * i))],
                           extra=(euler(0, -l_[0] * 3.0, -l_[2] * 1.2), euler(0, -s_[0] * 4.0, -l_[2] * 1.5))))
    made["Walk"] = out

    # the blow: rears back with the claw high, holds it, slams it down at frame 18 (0.60 s)
    n, out = 30, []
    pitch = np.array([float(tl(f, (0, 0), (3, -3), (10, 13), (15, 15), (18, -13, "i"), (20, -10), (23, -11), (30, 0))) for f in range(n + 1)])
    after = spring(pitch, 3.5, 0.28) - pitch
    after *= [float(tl(f, (24, 1), (30, 0))) for f in range(n + 1)]
    for f in range(n + 1):
        shake = tl(f, (10, 0), (12, 1), (15, 1), (16, 0)) * 0.7 * math.sin(f * 2.6)
        body = (A(tl(f, (0, 0), (3, 2), (11, -8), (15, -9), (18, 11, "i"), (22, 9), (30, 0)), shake * 0.4,
                  tl(f, (0, 0), (3, -3), (11, 3), (15, 3.5), (18, -6, "i"), (21, -3.5), (24, -4), (30, 0))),
                tl(f, (0, 0), (10, 7), (15, 8), (18, -6, "i"), (30, 0)), pitch[f], tl(f, (0, 0), (10, -9), (15, -10), (18, 8, "i"), (30, 0)))
        up, hi = tl(f, (1, 0), (10, 1, "o")), tl(f, (9, 0), (15, 1))
        down, back = tl(f, (15, 0), (18, 1, "i")), tl(f, (22, 0), (30, 1))
        feet = {k: A(*v, 0) for k, v in FEET.items()}
        for k, t0 in (("FL", 3), ("FR", 5)):                                         # the front legs brace wider before the blow
            q = float(tl(f, (t0, 0), (t0 + 5, 1), (24, 1), (29, 0)))
            feet[k] = feet[k] + A(3, 3 * np.sign(FEET[k][1]), 0) * q + (0, 0, 5 * math.sin(math.pi * q))
        eye = (0, tl(f, (0, 0), (10, -14), (15, -20), (18, 12, "i"), (24, -6), (30, 0)) - after[f] * 0.9, 0)
        out.append(pose_of(body, (np.clip(after[f] * 0.12, -1.5, 1.5), 0, after[f] * 0.45, 0), feet,
                           big=[("up", up), ("up2", hi), ("slam", down), ("guard", back)], sml=[("up", up * 0.7), ("slam", down), ("guard", back)],
                           eyes=[eye, eye], feel=(tl(f, (0, 0), (10, 25), (18, -10), (21, 22), (30, 0)) - after[f] * 1.2, 0),
                           mouth=tl(f, (4, 0), (12, 26), (18, 4), (30, 0)), sac=(after[f] * 1.1, 0, 1.0)))
    made["Attack"] = out

    # a hit on the shell
    n, out = 10, []
    for f in range(n + 1):
        k = float(tl(f, (0, 0), (2, 1, "o"), (5, -0.28), (8, 0.06), (10, 0)))
        q = max(k, 0)
        out.append(pose_of((A(-5 * k, 0, -5 * abs(k)), 5 * k, 7 * k, 3 * k), (2.2 * k, -9 * k, 5 * k, 6 * k), big=[("flinch", q)], sml=[("flinch", q)],
                           eyes=[(0, -55 * q + 20 * min(k, 0), 0)] * 2, feel=(35 * k, 10 * k), mouth=20 * q, sac=(-14 * k, 4 * k, 1 - 0.08 * k)))
    made["Hit"] = out

    # death: buckles, tips over its left side, rocks on the shell, the legs curl in one after another
    n, out, held = 39, [], {}
    for f in range(n + 1):
        roll = float(tl(f, (0, 0), (3, 8), (9, -6), (20, -108, "i"), (25, -166, "o"), (30, -146), (35, -153), (39, -151)))
        tip, turn = float(tl(f, (0, 0), (4, 9), (12, -5), (24, 4), (39, 2))), float(tl(f, (9, 0), (39, 14)))
        low = ((rim - (0, 0, 24)) @ euler(roll, tip, turn).T)[:, 2].min() + 24
        lying = float(tl(f, (11, 0), (16, 1)))
        z = float(tl(f, (0, 0), (3, 2), (9, -13, "i"), (12, -11))) * (1 - lying) + (-low - 0.8) * lying
        body = (A(0, tl(f, (9, 0), (24, 24), (39, 22)), z), roll, tip, turn)
        d = rg.solve({"body": (euler(*body[1:]), body[0], 1.0)})["body"]
        legs = {}
        for j, k in enumerate(LEGS):
            s = 1 if k[1] == "L" else -1
            t0 = j % 3 * 1.2 + (2 if s < 0 else 0)
            q = float(tl(f, (9 + t0, 0), (17 + t0, 0.45, "o"), (34 + t0 * 0.6, 1)))
            if f <= 14:
                held[k] = leg_ik(d, k, A(*FEET[k], 0))
            kick = A(0, 14, 26) * (math.sin(f * 1.7 + j * 2) * float(tl(f, (15, 0), (20, 1), (32, 0))))
            legs[k] = held[k] * (1 - q) + CURL[k[0]] * (s, 1, 1) * q + kick
        limp = tl(f, (4, 0), (22, 1))
        out.append(pose_of(body, (float(tl(f, (20, 0), (22, -1.5), (27, 0))), tl(f, (20, 0), (23, 7), (28, -2), (33, 0)), 0, 0), legs=legs,
                           big=[("flinch", tl(f, (0, 0), (4, 1), (14, 0.5))), ("limp", limp)], sml=[("up", tl(f, (0, 0), (5, 1), (15, 0))), ("limp", limp)],
                           eyes=[(0, tl(f, (0, 0), (4, 22), (14, -20), (24, 35), (31, -62 + 25 * i), (39, -50 + 25 * i)), 0) for i in (0, 1)],
                           feel=(tl(f, (0, 0), (5, 30), (20, 40), (30, -20), (39, -12)), 0), mouth=tl(f, (0, 0), (6, 24), (39, 12)),
                           sac=(tl(f, (18, 0), (24, 12), (30, -5), (39, 0)), 0, float(tl(f, (20, 1), (39, 0.9))))))
    made["Death"] = out
    return made


def sheets(ob, acts):
    at = lambda n, *fs: [(frozen(ob, acts.get(n), f), yaw) for f, yaw in fs]  # noqa: E731
    look = os.path.join(WORK, "look_crab_")
    picture(look + "model.png", [at(None, (0, -60), (0, 25)), at("Sleep", (0, 120), (0, -60))], 22, (130, 80), (1600, 1000))
    picture(look + "clips1.png", [at("Wake", *[(f, -50) for f in (6, 11, 14, 18, 22)]), at("Walk", *[(f, -15) for f in (0, 3, 6, 9, 12)]),
                                  at("Attack", *[(f, -30) for f in (3, 10, 15, 18, 24)])], 28, (130, 92), (1900, 820))
    picture(look + "clips2.png", [at("Hit", *[(f, -50) for f in (1, 2, 4, 6)]), at("Death", *[(f, -60) for f in (4, 10, 16, 19)]),
                                  at("Death", *[(f, -60) for f in (22, 26, 32, 39)])], 28, (135, 95), (1800, 950))


def main():
    scene()
    if "mesh" in sys.argv:
        make_mesh("MineCrab", parts(), instances, (0.45, 0.18))
    if "anim" in sys.argv:
        rim = surface(shell_field, (-42, -50, 10), (36, 50, 62), 2.0)[0]
        rg = rig()
        make_anim("MineCrab", rg, clips(rg, rim), sheets)
