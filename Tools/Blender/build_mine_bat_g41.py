"""G-41: the cave bat of the mine (SK_MineBat). Rest pose: flying with the wings spread flat, origin at the body's centre.
Run through build_mine_crabbat_g41.py."""
import math
import os
import sys

import numpy as np
from build_mine_crabbat_g41 import (
    FLIP, FPS, WORK, A, Part, Rig, X, Y, Z, aim, blend_rot, blob, cone, euler, fbm, frozen, join, make_anim, make_mesh, noise, noise3, normals,
    picture, rot, scene, smax, spring, srgb, step, surface, tl, tube, unit, worley,
)

# the left wing (the right one is mirrored)
SHOULDER, ELBOW, WRIST = A(3.5, 3.6, 1.8), A(-3.0, 13.0, 2.2), A(8.5, 25.0, 1.8)
FINGERS = {"f3": (WRIST, A(6.5, 41.0, 1.4), A(-5.0, 55.0, 0.6)), "f4": (WRIST, A(-1.5, 35.5, 1.2), A(-13.5, 43.0, 0.2)),
           "f5": (WRIST, A(-5.0, 28.0, 1.0), A(-16.5, 28.0, 0.0))}
HIP, KNEE, ANKLE, TOES = A(-8.0, 2.4, -0.6), A(-10.6, 4.4, -0.2), A(-13.6, 3.4, -1.4), A(-15.8, 3.6, -2.0)
TAIL = A(-13.0, 0, -0.6)
HEAD_C, JAW, EYE = A(9.6, 0, 2.2), A(9.8, 0, 0.2), A(12.55, 1.95, 2.85)
FUR, FUR_D, FUR_L, SKIN, PINK, WING, WING_L, VEIN, IVORY = [srgb(h) for h in (
    "#5A4332", "#33231A", "#8C6C50", "#4A332B", "#A8695C", "#553730", "#7A4D40", "#2A1916", "#E8DCC0")]


# =====================================================================================================================
# 1. Sculpt
# =====================================================================================================================
def tufts(v, size, seed):
    """Overlapping pointed locks of fur lying backwards (-X): height and a 0..1 tone"""
    h, tone = np.full(len(v), -1.0), np.zeros(len(v))
    for k in range(2):
        q = (v + 0.5 * noise3(v / 2.5, seed + k)) / (size * 2.3, size, size) + 0.5 * k
        f1, f2, cid = worley(q, seed + 20 * k)
        lock = np.clip((f2 - f1) * 1.6, 0, 1) * (0.6 + 0.4 * cid)
        tone = np.where(lock > h, cid, tone)
        h = np.maximum(h, lock)
    return h, tone


def body_field(x):
    d = join(blob(x, (-3.2, 0, 0.0), (7.6, 4.6, 4.4)), blob(x, (2.8, 0, 0.6), (5.6, 5.3, 5.0)), cone(x, (5, 0, 1.2), (8, 0, 1.9), 4.6, 3.6), k=3)
    d = join(d, blob(x, HEAD_C, (4.1, 3.9, 3.6)), k=1.6)
    for s in (-1, 1):
        m = A(1, s, 1)
        d = join(d, cone(x, (2.6, 2.4 * s, 1.2), SHOULDER * m + (0, 1.0 * s, 0), 2.8, 1.7), cone(x, (-5.5, 2 * s, -0.4), HIP * m, 2.6, 1.3), k=1.6)
        d = join(d, blob(x, (12.0, 1.75 * s, 0.9), (1.9, 1.5, 1.35)), k=0.8)                   # cheek pads
        d = join(d, cone(x, (11.2, 0.6 * s, 4.1), (12.2, 2.9 * s, 4.3), 0.8, 0.6), k=0.7)       # frown
        d = smax(d, -blob(x, (13.1, 1.9 * s, 2.9), (1.2, 1.15, 1.05)), 0.5)                      # eye sockets
    d = join(d, blob(x, (13.0, 0, 1.5), (1.35, 1.2, 0.95)), blob(x, (12.3, 0, 2.9), (1.2, 0.7, 1.5)), k=0.7)   # short nose, turned up
    for s in (-1, 1):
        d = smax(d, -blob(x, (14.35, 0.5 * s, 1.75), (0.75, 0.28, 0.42)), 0.2)
    d = smax(d, -blob(x, (12.0, 0, -0.9), (3.0, 2.1, 1.0)), 0.5)                                  # roof of the mouth
    return d


def parts():
    out = []
    # ---- body and head in one piece, covered in locks of fur
    v, t = surface(body_field, (-13, -8, -7), (17, 8, 8), 0.23)
    n = normals(v, t)
    face = step(v[:, 0], 10.6, 12.4) * step(v[:, 2], 5.6, 4.4)
    inside = step(blob(v, (12.0, 0, -0.9), (3.3, 2.4, 1.25)), 0.12, -0.05)
    fuzzy = (1 - face) * (1 - inside)
    size = 1.15 + 0.5 * step(v[:, 0], 8, 3)
    h, tone = tufts(v / size[:, None], 1.0, 4)
    ruff = np.exp(-((v[:, 0] - 5.2) / 1.6) ** 2)
    v = v + n * (fuzzy * (0.15 + (0.55 + 0.5 * ruff) * h))[:, None] - X * (fuzzy * 0.5 * h * (1 + ruff))[:, None]
    wrinkle = 0.10 * np.sin(v[:, 2] * 5 + 2.5 * np.abs(v[:, 1])) * face + 0.12 * fbm(v / 0.9, 2, 4) * face
    v = v + n * wrinkle[:, None]
    under = step(n[:, 2], 0.2, -0.6)
    fur = FUR * (1 - under[:, None]) + FUR_L * 0.8 * under[:, None]
    fur = fur * (1 - 0.45 * ruff[:, None]) + FUR_L * 0.45 * ruff[:, None]
    fur = fur * (0.45 + 0.75 * step(h, 0.05, 0.75) + 0.35 * (tone - 0.5))[:, None]
    nose = step(np.linalg.norm((v - (13.9, 0, 1.6)) / (1.2, 1.5, 1.1), axis=1), 1.1, 0.6)[:, None]
    skin = SKIN * (1.0 + 0.5 * noise(v / 1.1, 6))[:, None] * (1 - nose) + PINK * 0.8 * nose
    col = fur * (1 - face[:, None]) + skin * face[:, None]
    col = col * (1 - inside[:, None]) + srgb("#5A1512") * inside[:, None]
    flow = v * A(0.35, 2.6, 2.6)
    out.append(Part("Body", v, t, col, 0.9 - 0.35 * face - 0.3 * inside, 1450, 1.25, fur=fuzzy, flow=flow))

    def piece(name, field, lo, hi, vox, count, share, color, rough=0.6, fur=0.0, bumps=0.06, glow=0.0):
        v, t = surface(field, lo, hi, vox)
        n = normals(v, t)
        v2 = v + n * (bumps * fbm(v / 0.8, 3, 5))[:, None]
        val = lambda a: a(v, n) if callable(a) else a  # noqa: E731
        out.append(Part(name, v2, t, val(color), val(rough), count, share, fur=fur, glow=val(glow), flow=v * A(0.6, 2.6, 2.6)))

    # ---- lower jaw with its teeth, upper fangs, eye
    def jaw(x):
        d = join(blob(x, (11.6, 0, -0.75), (2.7, 1.9, 0.75)), cone(x, (9.6, 1.4, -0.1), (11, 1.2, -0.6), 0.8, 0.7), cone(x, (9.6, -1.4, -0.1), (11, -1.2, -0.6), 0.8, 0.7), k=0.6)
        d = smax(d, -blob(x, (12.0, 0, -0.1), (2.2, 1.35, 0.5)), 0.2)
        for s in (-1, 1):
            d = join(d, cone(x, (13.4, 0.95 * s, -0.5), (13.65, 1.0 * s, 0.75), 0.30, 0.05), cone(x, (12.6, 1.35 * s, -0.4), (12.7, 1.4 * s, 0.35), 0.26, 0.05), k=0.15)
        return d

    def jaw_c(v, n):
        tooth = step(v[:, 2], -0.15, 0.05)[:, None] * step(v[:, 0], 12.0, 12.2)[:, None]
        wet = (step(n[:, 2], 0.2, 0.7) * step(v[:, 2], -0.9, -0.5))[:, None]
        c = SKIN * 0.9 * (1 - wet) + srgb("#8A2A24") * wet
        return c * (1 - tooth) + IVORY * 0.8 * tooth
    piece("Jaw", jaw, (7.5, -3.5, -2.5), (15.5, 3.5, 1.5), 0.12, 130, 1.5, jaw_c, 0.4)

    def fangs(x):
        return join(cone(x, (13.55, 0.8, 0.7), (13.75, 0.75, -0.95), 0.34, 0.05), cone(x, (12.7, 1.4, 0.5), (12.8, 1.4, -0.25), 0.26, 0.05), k=0.1)
    piece("Fangs", fangs, (12, 0, -1.5), (14.5, 2, 1.5), 0.07, 36, 1.6, IVORY * 0.85, 0.35, bumps=0)
    eye_c = EYE

    def iris(v, n):
        q = (v - eye_c) / 0.95
        r = np.hypot(q[:, 1] - 0.25, q[:, 2])
        return step(r, 0.72, 0.6) * step(q[:, 0], 0.1, 0.3), r
    piece("Eye", lambda x: blob(x, eye_c, 0.95), (11, 0.4, 1.4), (14.5, 3.5, 4.5), 0.08, 48, 2.2,
          # the back half is the closed lid: asleep or dead the ball simply turns round
          lambda v, n: (A(0.01, 0.006, 0.005) + SKIN * 0.9 * (step(v[:, 0], EYE[0] - 0.1, EYE[0] - 0.22) * step(np.abs(v[:, 2] - EYE[2] + 0.25), 0.05, 0.13))[:, None])
          * (1 - iris(v, n)[0][:, None]) + srgb("#D8641A") * (iris(v, n)[0] * step(iris(v, n)[1], 0.14, 0.24) * (
              0.5 + 0.6 * step(iris(v, n)[1], 0.65, 0.3)))[:, None],
          lambda v, n: 0.12 + 0.5 * step(v[:, 0], EYE[0] - 0.1, EYE[0] - 0.22), bumps=0, glow=lambda v, n: iris(v, n)[0] * step(iris(v, n)[1], 0.14, 0.24))

    # ---- big cupped ear with ridges
    a, b = A(8.2, 2.6, 4.6), A(6.6, 7.4, 13.2)
    d_ear = unit(b - a)
    side = unit(np.cross(d_ear, (1, -0.35, 0)))
    front = np.cross(side, d_ear)
    front = front if front[0] > 0 else -front

    def ear_uv(x):
        q = x - a
        return (q @ d_ear) / np.linalg.norm(b - a), q @ side, q @ front

    def ear(x):
        u, s, f = ear_uv(x)
        w = 3.3 * np.sin(np.pi * np.clip(0.16 + 0.80 * u, 0, 1)) ** 0.8 + 0.12                  # width along the ear
        sheet = f + 1.25 - 1.5 * (s / 3.3) ** 2 - 0.9 * step(u, 0.5, 1.0)                        # bowl, tip bent forward
        thick = 0.34 + 0.35 * step(u, 0.25, -0.1)
        d = smax(np.abs(sheet) * 0.75 - thick, (np.abs(s) - w) * 0.85, 0.35)
        d = smax(d, (np.maximum(-u - 0.1, u - 1.0)) * 9.8, 0.4)
        return join(d, cone(x, a - (0.2, 0.4, 1.0), a + d_ear * 1.2 - front, 1.7, 1.1), k=0.9)

    def ear_c(v, n):
        u, s, f = ear_uv(v)
        inner = (step(n @ front, 0.0, 0.5) * step(u, 0.0, 0.15))[:, None]
        ridge = (0.5 + 0.5 * np.cos(u * 42 + (s / 2.4) ** 2 * 1.5))[:, None] * step(np.abs(s), 2.6, 1.6)[:, None]
        edge = step(np.abs(s), 2.0, 3.0)[:, None]
        return FUR * 0.75 * (1 - inner) + (PINK * 0.62 * (0.55 + 0.6 * ridge) * (1 - 0.45 * edge)) * inner
    piece("Ear", ear, (2, -1, 1), (13, 13, 15.5), 0.17, 290, 1.15, ear_c, 0.65, bumps=0.12)

    # ---- foot with five hooked toes, thin leg
    def foot(x):
        d = join(cone(x, HIP + (1.5, -0.4, 0), KNEE, 1.1, 0.62), cone(x, KNEE, ANKLE, 0.62, 0.42), blob(x, ANKLE, 0.55), k=0.5)
        for i in range(5):
            s = (i - 2) * 0.52
            k1, k2 = ANKLE + (-1.2, s, 0.1), ANKLE + (-2.0, s * 1.35, -0.7)
            d = join(d, cone(x, ANKLE + (-0.2, s * 0.5, 0), k1, 0.34, 0.25), cone(x, k1, k2, 0.24, 0.07), k=0.15)
        return d

    def foot_c(v, n):
        c = step(v[:, 0], ANKLE[0] - 1.1, ANKLE[0] - 1.5)[:, None]
        return SKIN * 1.15 * (1 - c) + VEIN * 0.7 * c
    piece("Foot", foot, (-17, -1, -4), (-5, 7, 2), 0.13, 190, 1.0, foot_c, 0.6)

    # ---- arm and fingers: swept tubes, then the membrane as one sheet
    arm, lines = wing_tubes()
    for name, (pts, rad, seg, per, share) in {"Arm": (arm[0], arm[1], 7, 10, 1.0), **{k: (p, r, 5, 8, 0.8) for k, (p, r) in lines.items()}}.items():
        lv, lt = sweep(pts, rad, seg)
        hv, ht = sweep(*finer(pts, rad, per), 20)
        hn = normals(hv, ht)
        hairy = step(np.linalg.norm(hv - SHOULDER, axis=1), 16, 7) if name == "Arm" else np.zeros(len(hv))
        hv = hv + hn * (0.05 * fbm(hv / 0.7, 3, 8) + 0.30 * hairy * tufts(hv, 1.2, 9)[0])[:, None]
        tone = (0.8 + 0.5 * noise(hv / 2.0, 9))[:, None]
        out.append(Part(name, hv, ht, (SKIN * 1.35 * (1 - hairy[:, None]) + FUR * 0.9 * hairy[:, None]) * tone, 0.6, share=share,
                        fur=hairy, low=(lv, lt), flow=hv * A(2.6, 0.5, 2.6)))
    out.append(Part("Thumb", *thumb(), SKIN * 0.8, 0.45, 24, 1.0))
    lv, lt, uv, _ = membrane(1)
    hv, ht, _, rib = membrane(9)
    vein = veins(hv)
    hn = normals(hv, ht)
    fold = 0.16 * np.sin(rib * 46) * np.exp(-vein * 2)
    hv2 = hv + hn * (0.22 * vein + 0.10 * fold + 0.07 * fbm(hv / 1.8, 3, 12))[:, None]
    near_body = step(np.abs(hv[:, 1]), 11, 4)[:, None]
    thin = step(fbm(hv / 7, 3, 15), -0.5, 0.6)[:, None]
    c = (WING * (1 - thin) + WING_L * thin) * (1 - 0.35 * near_body)
    c = c * (1 - 0.72 * vein[:, None]) + VEIN * 0.72 * vein[:, None]
    out.append(Part("Membrane", hv2, ht, c, 0.74 + 0.1 * near_body[:, 0], low=(lv, lt), uv=uv, share=0.95))
    return out


def thumb():
    return surface(lambda x: tube(x, A(WRIST, WRIST + (2.2, -0.6, 0.5), WRIST + (3.6, -1.0, -0.6)), (0.75, 0.42, 0.06), k=0.2), WRIST - (2, 3, 3), WRIST + (5, 2, 3), 0.1)


def wing_tubes():
    arm = np.array([SHOULDER - (0.5, 1.4, 0), SHOULDER, (SHOULDER + ELBOW) / 2, ELBOW, ELBOW * 0.6 + WRIST * 0.4, WRIST, WRIST + (0.4, 0.8, 0)])
    lines = {}
    for k, (a, b, c) in FINGERS.items():
        m = 1.0 if k == "f3" else 0.85
        lines[k] = (np.array([a, (a + b) / 2, b, (b + c) / 2, c]), np.array([0.62, 0.40, 0.46, 0.30, 0.10]) * m)
    return (arm, np.array([1.9, 1.6, 1.15, 0.95, 0.80, 0.85, 0.5])), lines


def finer(pts, rad, per):
    t = np.linspace(0, len(pts) - 1, (len(pts) - 1) * per + 1)
    i = np.arange(len(pts))
    return np.stack([np.interp(t, i, pts[:, k]) for k in range(3)], 1), np.interp(t, i, rad)


def sweep(pts, rad, seg):
    """Closed tube along the points; every ring stands across the run"""
    d = np.gradient(pts, axis=0)
    d = unit(d)
    s = unit(np.cross(d, Z))
    u = np.cross(s, d)
    a = np.arange(seg) * 2 * np.pi / seg
    ring = pts[:, None] + rad[:, None, None] * (np.cos(a)[None, :, None] * s[:, None] + np.sin(a)[None, :, None] * u[:, None])
    m = len(pts)
    v = np.concatenate([ring.reshape(-1, 3), pts[:1], pts[-1:]])
    tri = []
    for i in range(m - 1):
        for j in range(seg):
            k = (j + 1) % seg
            a0, a1, b0, b1 = i * seg + j, i * seg + k, (i + 1) * seg + j, (i + 1) * seg + k
            tri += [(a0, b0, a1), (a1, b0, b1)]
    for j in range(seg):
        k = (j + 1) % seg
        tri += [(m * seg, j, k), (m * seg + 1, (m - 1) * seg + k, (m - 1) * seg + j)]
    tri = np.array(tri)
    p = v[tri]
    if np.einsum("ij,ij->i", p[:, 0] - v.mean(0), np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])).sum() < 0:
        tri = tri[:, ::-1]
    return v, tri


def along(pts, t):
    t = np.clip(t, 0, 1) * (len(pts) - 1)
    return np.stack([np.interp(t, np.arange(len(pts)), np.asarray(pts)[:, k]) for k in range(3)], -1)


def membrane(fine):
    """The sheet between the bones as grids: front edge, three panels, tail. Returns points, triangles, flat UVs and a fold coordinate"""
    vs, ts, rb, at = [], [], [], 0

    def grid(f, nu, nv):
        nonlocal at
        nu, nv = nu * fine, nv * fine
        u, w = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
        p, r = f(u.ravel(), w.ravel())
        i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
        a = (i * (nv + 1) + j).ravel() + at
        b, c, d = a + 1, a + nv + 1, a + nv + 2
        ts.append(np.concatenate([np.stack([a, c, b], 1), np.stack([b, c, d], 1)]))
        vs.append(p)
        rb.append(r)
        at += len(p)

    def fan(k1, k2, scallop):
        def f(u, w):
            e = u * (1 - scallop * 4 * w * (1 - w) * u)
            p = along(FINGERS[k1], e) * (1 - w[:, None]) + along(FINGERS[k2], e) * w[:, None]
            return p - Z * (1.6 * np.sin(np.pi * w) * np.sin(np.pi * np.clip(e, 0, 1)) ** 0.7)[:, None], w * 2
        return f

    arm = [WRIST, ELBOW, SHOULDER - (1.5, 0.6, 0.6)]
    flank = [SHOULDER - (1.5, 0.6, 0.6), A(-4, 4.0, -0.2), ANKLE]

    def big(u, w):
        """u from the arm to the trailing edge, w from the little finger to the body"""
        top, f5, side = along(arm, w), along(FINGERS["f5"], u), along(flank, u)
        tip, foot = FINGERS["f5"][2], ANKLE
        edge = tip * (1 - w[:, None]) + foot * w[:, None] + A(5.5, 0, 0) * (4 * w * (1 - w))[:, None]
        ruled = top * (1 - u[:, None]) + edge * u[:, None] + f5 * (1 - w[:, None]) + side * w[:, None]
        corner = (WRIST * (1 - w[:, None]) + arm[-1] * w[:, None]) * (1 - u[:, None]) + (tip * (1 - w[:, None]) + foot * w[:, None]) * u[:, None]
        return ruled - corner - Z * (2.4 * np.sin(np.pi * u) * np.sin(np.pi * w))[:, None], w * 3.5

    def prop(u, w):
        a = along(arm, w)
        b = along([WRIST, WRIST * 0.5 + A(6.0, 4.0, 1.6) * 0.5 - (1.5, 0, 0), A(6.0, 3.6, 1.6)], w)
        return a * (1 - u[:, None]) + b * u[:, None] - Z * (0.8 * np.sin(np.pi * u) * np.sin(np.pi * w))[:, None], w * 2

    def tail(u, w):
        a = along([HIP * (1, 0, 1), HIP, KNEE, ANKLE], w)
        b = along([TAIL, TAIL * 0.5 + ANKLE * 0.5 + (0.9, 0, 0), ANKLE], w)
        return a * (1 - u[:, None]) + b * u[:, None], w
    grid(fan("f3", "f4", 0.20), 7, 4)
    grid(fan("f4", "f5", 0.22), 7, 4)
    grid(big, 7, 8)                                        # as many steps along the shared finger and arm as the neighbours
    grid(prop, 2, 8)
    grid(tail, 2, 4)
    v, t = np.concatenate(vs), np.concatenate(ts)
    keep = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1) > 1e-6
    t = t[keep]
    up = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])[:, 2] < 0
    t[up] = t[up][:, ::-1]
    # weld the seams of neighbouring panels, so the light does not break there
    _, first, same = np.unique(np.round(v * 200).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    same = same.ravel()
    v, t, r = v[first], same[t], np.concatenate(rb)[first]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    uv = v[t][:, :, :2] / 70 + 0.2
    return v, t, uv, r


def veins(v):
    """Branching veins drawn in the wing's plane, 0..1 on every point"""
    rnd = np.random.default_rng(5)
    segs = []

    def grow(p, ang, length, w, depth):
        for _ in range(int(length / 1.6)):
            ang += rnd.normal(0, 0.16)
            q = p + 1.6 * A(math.cos(ang), math.sin(ang))
            segs.append((p, q, w))
            p = q
            if depth and rnd.random() < 0.34:
                grow(p, ang + rnd.choice((-1, 1)) * rnd.uniform(0.5, 0.95), length * 0.5, w * 0.68, depth - 1)
    at = lambda a, b, t: (a * (1 - t) + b * t)[:2]  # noqa: E731
    for (a, b, t, ang, ln) in ((SHOULDER, ELBOW, 0.2, 2.75, 15), (SHOULDER, ELBOW, 0.75, 2.6, 13), (ELBOW, WRIST, 0.1, 2.9, 15), (ELBOW, WRIST, 0.45, 3.0, 16),
                               (ELBOW, WRIST, 0.8, 3.2, 19), (*FINGERS["f4"][:2], 0.15, 2.45, 17), (*FINGERS["f4"][:2], 0.7, 2.9, 12), (*FINGERS["f3"][:2], 0.15, 2.0, 24),
                               (*FINGERS["f3"][:2], 0.55, 2.35, 18), (*FINGERS["f3"][1:], 0.1, 2.75, 12), (*FINGERS["f5"][:2], 0.6, 3.5, 12), (ELBOW, WRIST, 0.5, 5.2, 9)):
        grow(at(a, b, t), ang, ln, 0.30, 2)
    d = np.zeros(len(v))
    p = v[:, :2]
    for a, b, w in segs:
        box = (np.abs(p - (a + b) / 2) < 2.2).all(1)
        q, ab = p[box] - a, b - a
        t = np.clip(q @ ab / (ab @ ab), 0, 1)
        r = np.linalg.norm(q - t[:, None] * ab, axis=1)
        d[box] = np.maximum(d[box], step(r, w * 1.9, w * 0.5) * (0.45 + 1.8 * w))
    return np.clip(d, 0, 1)


# =====================================================================================================================
# 2. Rig and weights
# =====================================================================================================================
def wing_bones():
    b = [("arm", "body", SHOULDER, ELBOW), ("fore", "arm", ELBOW, WRIST), ("thumb", "fore", WRIST, WRIST + (3, -1, 0))]
    for k, (p, q, r) in FINGERS.items():
        b += [(k + "a", "fore", p, q), (k + "b", k + "a", q, r)]
    mid = lambda *p: np.mean(p, 0)  # noqa: E731
    b += [("web1", "f4a", mid(FINGERS["f3"][1], FINGERS["f4"][1], FINGERS["f4"][2]), None), ("web2", "f5a", mid(FINGERS["f4"][1], FINGERS["f5"][1], FINGERS["f5"][2]), None),
          ("web3", "arm", mid(ELBOW, FINGERS["f5"][2], A(-6, 5, 0)), None)]
    b += [("leg", "body", HIP, ANKLE), ("foot", "leg", ANKLE, TOES)]
    return [(n, p, h, h + A(-4, 0, 0) if t is None else t) for n, p, h, t in b]


def rig():
    b = [("root", None, (0, 0, 0), (0, 6, 0)), ("body", "root", (0, 0, 0), (5, 0, 0)), ("head", "body", (6.2, 0, 1.6), (12, 0, 2)), ("jaw", "head", JAW, (13, 0, -0.6)),
         ("tail", "body", (-8, 0, -0.5), TAIL)]
    for s, f in (("L", 1), ("R", -1)):
        m = A(1, f, 1)
        b += [("eye_" + s, "head", EYE * m, (EYE + (1.5, 0, 0)) * m), ("ear_" + s, "head", A(8.2, 2.6, 4.6) * m, A(7.5, 4.8, 8.6) * m), ("eartip_" + s, "ear_" + s, A(7.5, 4.8, 8.6) * m, A(6.6, 7.4, 13.2) * m)]
        for n, p, h, t in wing_bones():
            b.append((n + "_" + s, p if p == "body" else p + "_" + s, h * m, t * m))
    return Rig(b)


def ray(k, u, w, out):
    q = step(u, 0.42, 0.58) * w
    out[k + "b"] = out.get(k + "b", 0) + q
    out[k + "a"] = out.get(k + "a", 0) + w - q


def membrane_weights(v):
    """From the distance to the bones in the wing's plane, so every panel is carried by the two bones at its sides"""
    segs = {"arm": (SHOULDER, ELBOW), "fore": (ELBOW, WRIST), "leg": (HIP, ANKLE), "body": (A(6, 2.6, 0), A(-8, 2.0, 0)), "tail": (A(-8, 0, 0), TAIL)}
    for k, (a, b, c) in FINGERS.items():
        segs[k + "a"], segs[k + "b"] = (a, b), (b, c)
    w = {}
    for k, (a, b) in segs.items():
        a, b, p = a[:2], b[:2], v[:, :2]
        t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        w[k] = 1 / (np.linalg.norm(p - a - t[:, None] * (b - a), axis=1) + 0.25) ** 2.2
    # only neighbours carry a panel: what lies beyond the next finger counts for nothing
    total = sum(w.values())
    w = {k: np.where(x < total * 0.06, 0, x) for k, x in w.items()}
    total = sum(w.values())
    w = {k: x / total for k, x in w.items()}
    free = 1 - np.max(list(w.values()), 0)
    heads = {n: h for n, p, h, t in wing_bones()}
    for k, r in (("web1", 9.0), ("web2", 8.5), ("web3", 10.0)):
        q = 0.75 * step(np.linalg.norm((v - heads[k])[:, :2], axis=1), r, 0) * step(free, 0.08, 0.45)
        w = {n: x * (1 - q) for n, x in w.items()}
        w[k] = q
    return w


def tube_weights(chain):
    def f(v):
        d = []
        for _, a, b in chain:
            t = np.clip((v - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            d.append(1 / (np.linalg.norm(v - a - t[:, None] * (b - a), axis=1) + 0.15) ** 4)
        return {n: x for (n, _, _), x in zip(chain, d)}
    return f


def instances(p):
    one = np.eye(4)
    sided = lambda f, s: lambda v: {(k if k in ("body", "head", "tail", "jaw") else k + "_" + s): x for k, x in f(v).items()}  # noqa: E731

    def body_w(v):
        h = step(v[:, 0], 5.0, 8.2)
        return {"head": h + 1e-3, "body": 1 - h + 1e-3}

    def ear_w(v):
        q = step((v - A(8.2, 2.6, 4.6)) @ unit(A(-1.6, 4.8, 8.6)), 2.5, 6.5)
        return {"ear": 1 - q + 1e-3, "eartip": q + 1e-3}

    def foot_w(v):
        a, b = step(v[:, 0], ANKLE[0] + 0.5, ANKLE[0] - 0.5), step(v[:, 0], HIP[0] + 0.2, HIP[0] + 1.2)
        return {"foot": a + 1e-3, "leg": np.maximum(1 - a - b, 0) + 1e-3, "body": b + 1e-3}
    inst = [(p["Body"], one, body_w), (p["Jaw"], one, "jaw")]
    arm = tube_weights([("body", SHOULDER - (2, 2.2, 0), SHOULDER - (0.6, 0.8, 0)), ("arm", SHOULDER, ELBOW), ("fore", ELBOW, WRIST)])
    for s, m in (("L", one), ("R", FLIP)):
        inst += [(p["Fangs"], m, "head"), (p["Eye"], m, "eye_" + s), (p["Ear"], m, sided(ear_w, s)), (p["Foot"], m, sided(foot_w, s)), (p["Arm"], m, sided(arm, s)),
                 (p["Thumb"], m, "thumb_" + s), (p["Membrane"], m, sided(membrane_weights, s))]
        for k, (a, b, c) in FINGERS.items():
            inst.append((p[k], m, sided(tube_weights([(k + "a", a, b), (k + "b", b, c)]), s)))
    return inst


# =====================================================================================================================
# 3. Clips. Wing turns are written for the left wing and mirrored.
# =====================================================================================================================
MIRROR = np.diag((1.0, -1.0, 1.0))
ONE = np.eye(3)
BONES = {n: (p, h, t) for n, p, h, t in wing_bones()}


def from_dirs(dirs):
    """Local turns of the left wing from the wanted direction of each bone in the body's axes (smallest turns, then around the bone)"""
    world, loc = {"body": ONE}, {}
    for n, p, h, t in wing_bones():
        if n in dirs:
            d, spin = dirs[n] if isinstance(dirs[n], tuple) and np.ndim(dirs[n][0]) else (dirs[n], 0)
            world[n] = rot(d, spin) @ aim(t - h, d)
        else:
            world[n] = world[p]
        loc[n] = world[p].T @ world[n]
    return loc


# asleep: elbows at the flanks, wrists crossed under the chin, the fingers fan out over the belly like the staves of a barrel (body axes: +X is towards the head)
WRAP = from_dirs({
    "arm": (-8.5, 4.4, 0.6), "fore": (13.0, -8.6, -9.4), "thumb": (2, -0.5, 1),
    "f3a": ((-14.0, -1.5, -0.8), -80), "f3b": ((13.0, 0.8, -1.2), -80), "f4a": ((-13.5, 2.2, 0.3), -60), "f4b": ((-3.5, -8.0, 0.3), -60),
    "f5a": ((-12.0, 5.5, 2.0), -30), "f5b": ((-4.5, -8.0, -2.0), -30), "leg": (-5.5, -0.6, 0.3), "foot": (-2.2, 0.1, -0.1)})
# dead: wings half folded, hanging from the shoulders
SLACK = from_dirs({
    "arm": (-6.0, 8.0, 1.8), "fore": (9.5, 8.0, 1.0), "thumb": (2, 0.5, -0.8), "f3a": (-12.0, 8.5, 0.4), "f3b": (-14.0, 3.0, -1.2), "f4a": (-12.0, 4.0, 0.2),
    "f4b": (-12.0, 1.0, -0.8), "f5a": (-11.0, 1.0, 0.2), "f5b": (-10.0, -0.5, -0.8), "leg": (-4.0, 2.2, -1.2), "foot": (-1.0, 0.3, -1.6)})


def clips(rg, _):
    made = {}

    def pose_of(shift=(0, 0, 0), turn=ONE, head=ONE, jaw=0.0, ears=(0, 0), wings=(None, None), tail=0.0, lids=0.0):
        p = {"body": (turn, np.asarray(shift, float), 1.0), "head": (head, np.zeros(3), 1.0), "jaw": (euler(0, -jaw, 0), np.zeros(3), 1.0),
             "tail": (euler(0, tail, 0), np.zeros(3), 1.0)}
        for i, s in enumerate(("L", "R")):
            f = lambda r: r if s == "L" else MIRROR @ r @ MIRROR  # noqa: B023, E731
            p["eye_" + s] = (f(rot(Z, 180 * lids)), np.zeros(3), 1.0)
            e = ears[i] if np.ndim(ears[0]) else ears
            p["ear_" + s] = (f(euler(e[1], e[0], 0)), np.zeros(3), 1.0)
            p["eartip_" + s] = (f(euler(e[1] * 0.8, e[0] * 1.3, 0)), np.zeros(3), 1.0)
            for n, v in (wings[i] or {}).items():
                r, sh = v if isinstance(v, tuple) else (v, np.zeros(3))
                p[n + "_" + s] = (f(r), np.asarray(sh, float) * (1, 1 if s == "L" else -1, 1), 1.0)
        return p

    def mix(a, b, t):
        """Between two sets of local turns (missing = rest)"""
        get = lambda d, n: d[n][0] if isinstance(d.get(n), tuple) else d.get(n, ONE)  # noqa: E731
        sh = lambda d, n: np.asarray(d[n][1]) if isinstance(d.get(n), tuple) else np.zeros(3)  # noqa: E731
        return {n: (blend_rot(get(a, n), get(b, n), t), sh(a, n) * (1 - t) + sh(b, n) * t) for n in BONES}

    def wing(flap, sweep_=0.0, fold=0.0, curl=0.0, twist=0.0, lag=(0, 0), belly=(0, 0, 0), leg=0.0):
        """flap: shoulder up(+)/down(-); fold 0..1 closes elbow, wrist and fingers; lag: extra bend of forearm and fingers; belly: the skin's bulge"""
        w = {"arm": rot(X, flap) @ rot(Y, twist) @ rot(Z, sweep_ - 18 * fold), "fore": rot(X, lag[0]) @ rot(Z, 48 * fold), "thumb": ONE}
        for k, c, d in (("f3", 1.0, 1.0), ("f4", 0.75, 0.9), ("f5", 0.45, 0.6)):
            w[k + "a"] = rot(X, lag[1] * d + curl) @ rot(Z, 62 * fold * c)
            w[k + "b"] = rot(X, lag[1] * 0.8 * d + curl * 1.3) @ rot(Z, 34 * fold * c)
        for k, b in zip(("web1", "web2", "web3"), belly):
            w[k] = (ONE, A(0, 0, b))
        w["leg"] = euler(0, leg, 0)
        w["foot"] = euler(0, leg * 0.6, 0)
        return w

    # asleep, head down: the feet stay on the same spot, the body swings under them like a small pendulum
    n, out = 90, []
    feet = A(-15.2, 0, -1.6)
    for f in range(n + 1):
        u = 2 * math.pi * (f % n) / n
        breath = step((f % n) / n, 0, 0.4) if f % n < 0.4 * n else 1 - step((f % n) / n, 0.45, 1.0)
        turn = euler(2.2 * math.sin(u), 0, 0) @ euler(0, -90 + 1.6 * math.sin(u + 0.8), 0)
        w = mix(WRAP, wing(0), 0.012 + 0.012 * breath)
        for k, b in (("web1", 0.2), ("web2", 0.35), ("web3", 0.4)):
            w[k] = (w[k][0], A(0, 0, -b * breath))
        twitch = [float(tl(f, (a, 0), (a + 2, 1, "o"), (a + 4, -0.4), (a + 7, 0))) for a in (36, 41)]
        out.append(pose_of(A(0, 0, 22) - turn @ feet, turn, euler(0, -28 + 2 * math.sin(u + 0.5), 5 * math.sin(u)), 2,
                           [(-14 - 16 * twitch[0], 6 + 8 * twitch[0]), (-14, 6 + 10 * twitch[1])], (w, w), 25, 1.0))
    made["Sleep"] = out

    # flying: two beats of 0.45 s, quick strong stroke down, folded recovery up; the wingtips and the skin trail behind
    n, beat = 27, 13.5

    def stroke(u):
        """Shoulder angle of one beat: down in the first 52%"""
        u = u % 1.0
        return 46 - 82 * step(u, 0.0, 0.52) if u < 0.52 else -36 + 82 * step(u, 0.52, 1.0)
    flap = np.array([stroke(f / beat) for f in range(n)])
    speed = np.array([(stroke((f + 0.5) / beat) - stroke((f - 0.5) / beat)) for f in range(n)])
    fore, tips, skin = spring(flap, 5.0, 0.55, True) - flap, spring(flap, 3.4, 0.6, True) - flap, spring(speed, 4.5, 0.5, True)
    bob = np.array([2.6 * math.sin(2 * math.pi * (f / beat) - 1.1) + 0.5 * math.sin(math.pi * 2 * f / n) for f in range(n)])
    soft = spring(bob, 3.5, 0.3, True) - bob
    out = []
    for f in range(n + 1):
        i = f % n
        u = (i / beat) % 1.0
        fold = 0.62 * math.sin(math.pi * min(max((u - 0.46) / 0.54, 0), 1)) ** 1.5
        drift = math.sin(2 * math.pi * i / n)
        ws = []
        for s in (1, -1):
            ws.append(wing(flap[i] + 2.5 * drift * s, 9 * math.cos(2 * math.pi * u + 0.4), fold, twist=-10 * np.clip(speed[i] / 12, -1, 1),
                           lag=(np.clip(fore[i] * 0.42, -24, 24), np.clip(tips[i] * 0.22, -16, 16)), belly=np.clip(-skin[i] * A(0.16, 0.20, 0.15), -2.6, 2.6),
                           leg=8 + 6 * math.sin(2 * math.pi * u + 1)))
        pitch = 14 + 4.5 * math.sin(2 * math.pi * u + 0.6)
        out.append(pose_of((0.7 * math.sin(2 * math.pi * u), 0.4 * drift, bob[i]), euler(2.0 * drift, pitch, 0), euler(0, -pitch * 0.8 + soft[i] * 0.8, 2.0 * drift),
                           5 + 4 * max(0, math.sin(2 * math.pi * i / n + 0.5)), [(soft[i] * 4 - 4, soft[i] * 1.5 + 3 * drift * k) for k in (1, -1)], ws, 6 * math.sin(2 * math.pi * u + 2)))
    made["Fly"] = out

    # bite: flares the wings back with the feet coming up, snaps forward, the jaws close at frame 10 (0.33 s)
    n, out = 18, []
    key = lambda f, *k: float(tl(f, *k))  # noqa: E731
    up = np.array([key(f, (0, flap[0]), (5, 58, "o"), (6, 60), (9, -30, "i"), (12, -44), (18, flap[0])) for f in range(n + 1)])
    v_up = np.gradient(up)
    l1, l2 = (spring(up, 5.0, 0.55) - up), (spring(up, 3.4, 0.6) - up)
    l1 *= [key(f, (12, 1), (18, 0)) for f in range(n + 1)]
    l2 *= [key(f, (12, 1), (18, 0)) for f in range(n + 1)]
    for f in range(n + 1):
        kick = key(f, (0, 0), (5, 1, "o"), (9, 1.15), (13, 0.3), (18, 0))
        fold = key(f, (0, 0), (5, 0.12), (10, 0.30), (14, 0.35), (18, 0))
        w = wing(up[f], key(f, (0, 9), (5, 24), (10, -24), (18, 9)), fold, curl=key(f, (0, 0), (5, 8), (9, -6), (13, -10), (18, 0)), twist=key(f, (0, 0), (5, 14), (10, -14), (18, 0)),
                 lag=(np.clip(l1[f] * 0.42 + fore[0] * 0.42 * key(f, (0, 1), (4, 0), (12, 0), (18, 1)), -28, 28),
                      np.clip(l2[f] * 0.22 + tips[0] * 0.22 * key(f, (0, 1), (4, 0), (12, 0), (18, 1)), -18, 18)),
                 belly=np.clip(-v_up[f] * A(0.16, 0.2, 0.15), -3, 3) * key(f, (0, 0), (2, 1), (15, 1), (18, 0)), leg=8 + 92 * kick + 6 * math.sin(1) * key(f, (0, 1), (4, 0), (14, 0), (18, 1)))
        w["foot"] = euler(0, 30 * kick - 45 * key(f, (7, 0), (10, 1, "i"), (14, 0)), 0)
        pitch = key(f, (0, 14 + 4.5 * math.sin(0.6)), (5, 50, "o"), (7, 46), (10, -6, "i"), (12, -10), (18, 14 + 4.5 * math.sin(0.6)))
        at = (key(f, (0, 0), (5, -7, "o"), (7, -8), (10, 13, "i"), (12, 12), (18, 0)), 0, key(f, (0, bob[0]), (5, 4), (10, -2, "i"), (13, -3), (18, bob[0])))
        head = key(f, (0, -pitch * 0.8 if f == 0 else -14), (5, -26), (7, -30), (10, 16, "i"), (12, 8), (18, -(14 + 4.5 * math.sin(0.6)) * 0.8 + soft[0] * 0.8))
        bite = key(f, (0, 5 + 4 * math.sin(0.5)), (3, 14), (7, 48), (9, 50), (10, 2, "i"), (12, 12), (18, 5 + 4 * math.sin(0.5)))
        ear = key(f, (0, soft[0] * 4 - 4), (5, 16), (10, -42, "i"), (14, 8), (18, soft[0] * 4 - 4))
        out.append(pose_of(at, euler(0, pitch, 0), euler(0, head, 0), bite, (ear, 4), (w, w), key(f, (0, 6 * math.sin(2)), (5, 45), (10, 25), (18, 6 * math.sin(2)))))
    made["Attack"] = out

    # a hit: knocked round and up on one side, wings thrown open, catches itself
    n, out = 9, []
    for f in range(n + 1):
        k = key(f, (0, 0), (2, 1, "o"), (4, 0.75), (6, -0.18), (9, 0))
        q = max(k, 0)
        base = wing(flap[0], 9, 0)
        ws = [mix(wing(flap[0] * (1 - q) + 62 * q, 9 + 18 * q, 0.15 * q, curl=14 * q, belly=(2 * k, 2.4 * k, 1.5 * k)), SLACK, 0.12 * q),
              mix(wing(flap[0] * (1 - q) - 34 * q, 9 - 12 * q, 0.45 * q, curl=-10 * q, belly=(-2 * k, -2 * k, -1.5 * k)), SLACK, 0.35 * q)] if f not in (0, n) else [base, base]
        pitch0 = 14 + 4.5 * math.sin(0.6)
        out.append(pose_of((-6 * k, -2.5 * k, bob[0] + 2.5 * k), euler(-58 * k, pitch0 + 26 * k, -22 * k), euler(14 * k, -pitch0 * 0.8 + soft[0] * 0.8 + 20 * k, 16 * k), 7 + 30 * q,
                           (soft[0] * 4 - 4 - 34 * k, 10 * k), ws, 6 * math.sin(2) + 25 * k))
    made["Hit"] = out

    # death: one last jerk, the wings give way one after the other, it turns over on its back and stays limp (the code lets it fall)
    n, out = 24, []
    for f in range(n + 1):
        jerk = key(f, (0, 0), (2, 1, "o"), (6, 0))
        ws = []
        for j in (0, 1):
            q = key(f, (3 + 2 * j, 0), (14 + 2 * j, 1.08), (19 + j, 0.96), (23, 1))
            w = wing(flap[0] * (1 - q) + 24 * jerk * (1 - 2 * j), 9 * (1 - q), 0.0, curl=10 * jerk)
            w = mix(w, SLACK, min(q, 1.0)) if q <= 1 else mix(SLACK, w, 1 - q)
            flutter = key(f, (5, 0), (9, 1), (18, 0)) * math.sin(f * 1.9 + j)
            for k in ("web1", "web2", "web3"):
                w[k] = (w[k][0], A(0, 0, 1.4 * flutter))
            ws.append(w)
        roll = key(f, (0, 0), (2, -16, "o"), (16, 156), (20, 178), (24, 172))
        out.append(pose_of((0, 0, key(f, (0, bob[0]), (2, 2, "o"), (14, 0))), euler(roll, key(f, (0, 14 + 4.5 * math.sin(0.6)), (3, 34), (16, -8), (24, 2)), key(f, (0, 0), (20, 24))),
                           euler(key(f, (4, 0), (18, 12)), key(f, (0, -13), (3, 24), (12, -30), (18, 22), (24, 14)), key(f, (4, 0), (20, -26))),
                           key(f, (0, 7), (3, 40), (12, 16), (24, 24)), [(key(f, (0, -4), (3, -30), (12, 18), (19, 72), (24, 64)), key(f, (4, 0), (20, 8 - 14 * j))) for j in (0, 1)],
                           ws, key(f, (0, 6 * math.sin(2)), (3, 30), (16, -15), (24, -8)), key(f, (12, 0), (17, 1))))
    made["Death"] = out
    return made


def sheets(ob, acts):
    at = lambda n, *fs: [(frozen(ob, acts.get(n), f), yaw) for f, yaw in fs]  # noqa: E731
    look = os.path.join(WORK, "look_bat_")
    kw = dict(floor=False)
    picture(look + "model.png", [at(None, (0, -70), (0, 150))], 0, (112, 62), (1600, 450), look=35, **kw)
    picture(look + "near.png", [at("Fly", (3, -55), (3, 10)), at("Sleep", (0, 70), (0, 180))], 3, (46, 38), (1500, 1240), look=12, **kw)
    picture(look + "clips1.png", [at("Fly", *[(f, -65) for f in (0, 3, 5)]), at("Fly", *[(f, -65) for f in (7, 9, 11)])], 0, (112, 74), (1500, 660), look=14, **kw)
    picture(look + "clips2.png", [at("Attack", *[(f, -40) for f in (2, 5, 8, 10, 13)]), at("Hit", *[(f, -60) for f in (1, 2, 4)]) + at("Death", (3, -60), (8, -60)),
                                  at("Death", *[(f, -60) for f in (12, 16, 20, 24)]) + at("Sleep", (40, 30))], 0, (100, 84), (1900, 960), look=16, **kw)


def main():
    scene()
    if "mesh" in sys.argv:
        make_mesh("MineBat", parts(), instances, (0.45, 0.18), extrude=0.45)
    if "anim" in sys.argv:
        rg = rig()
        make_anim("MineBat", rg, clips(rg, None), sheets)
