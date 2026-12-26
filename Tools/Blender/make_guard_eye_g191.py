"""
G-191: the guard's eye beside the energy bar (UWBP_GuardEye), drawn by code: a torn photo with a hole, and what moves in and on it.

  blender -b --factory-startup --python Tools/Blender/make_guard_eye_g191.py

Writes SourceArt/UI/Scrap/T_Scrap_Eye*.png and T_Scrap_Iris.png; Tools/UE5/import_scrap_ui_g154.py brings them in. Every number is in the
photo's own pixels (176 x 112); the pictures are written twice as large. T_Scrap_EyeLids holds LID_N frames, shut to wide open, of the skin
about the eye: both lids meet in the corners in every frame, and its skin is the photo's own, so no seam shows.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_scrap_ui_g154 as G                                              # its brushes

OUT_SCALE, FINE = 2, 3
G.S = OUT_SCALE * FINE
S = G.S
INK, rgb, smooth, noise, over, stroke = G.INK, G.rgb, G.smooth, G.noise, G.over, G.stroke
W, H, CX, CY, HALF = 176, 112, 92.0, 65.0, 49.0
LID_N, LID_COLS = 24, 6
LID_BOX = (32, 32, 120, 64)                                                 # x, y, wide, high: the part of the photo the lid frames cover
BROW_BOX = (36, 24, 116, 30)
SKIN, DARK = rgb("#C08A63"), rgb("#5B3423")


def save(name, img):
    G.S = FINE
    G.save(name, img)
    G.S = S


def u_of(x):
    return np.clip((x - CX) / HALF, -1, 1)


def corner_y(u):
    return CY + 1.5 - 1.6 * u                                               # the outer corner (right) a little higher


def shape(u, p, lean):
    v = np.clip(u - lean * (1 - u * u), -1, 1)
    return np.clip(1 - np.abs(v) ** p, 0, 1)


def upper(u, o):
    return corner_y(u) + (10.0 + (-23.0 - 10.0) * o) * shape(u, 2.3, -0.10) ** 0.92


def lower(u, o):
    return corner_y(u) + (10.6 + 4.6 * o) * shape(u, 2.5, 0.10)


def crease(u, o):
    return corner_y(u) - 2.0 - (20.5 + 5.0 * o) * shape(u, 2.1, -0.08) ** 0.9


def face(x, y):
    """The skin of the whole photo, without anything that moves"""
    h, w = x.shape
    big, fine = noise(h, w, 22 * S, 30 * S, 3), noise(h, w, 1.5 * S, 1.5 * S, 2)
    light = 1.0 + 0.08 * (big - 0.5) + 0.05 * (fine - 0.5)
    light -= 0.34 * smooth(30, 0, y - 20)                                                                       # the cap's shadow
    light -= 0.26 * smooth(1.5, 0.0, np.hypot((x - 34) / 24, (y - 58) / 26))                                    # the hollow at the nose
    light -= 0.10 * smooth(1.35, 0.4, np.hypot((x - CX) / 62, (y - CY) / 34))                                   # the socket
    light += 0.09 * smooth(1.2, 0.0, np.hypot((x - 112) / 42, (y - 100) / 14))                                  # the cheekbone
    col = SKIN * light[..., None]
    red = smooth(1.3, 0.2, np.hypot((x - 100) / 60, (y - 98) / 18))[..., None]
    col = col * (1 - 0.10 * red) + rgb("#C96F55") * 0.10 * red
    img = np.dstack([col, np.ones((h, w))])
    for pts, a in ((((143, 60), (152, 55), (160, 53)), 0.45), (((144, 66), (154, 66), (162, 68)), 0.5), (((143, 71), (151, 75), (157, 80)), 0.4)):
        stroke(img, DARK, pts, 0.75, a, 0.15)                                                                   # crow's feet
    return img[..., :3]


def main():
    x, y = G.canvas(W, H)
    skin = np.clip(face(x, y), 0, 1)
    dots = (1 - 0.045 * (0.5 + 0.5 * np.cos((x + y) * 2 * np.pi / 3.4) * np.cos((x - y) * 2 * np.pi / 3.4)))[..., None]
    u = u_of(x)
    beside = np.maximum(np.abs(x - CX) - HALF, 0)
    hole = np.minimum(y - upper(u, 1.0), lower(u, 1.0) - y) - beside * 3

    # the photo
    img = np.zeros((H * S, W * S, 4))
    d = G.torn_rect(x, y, W, H, 7, 2.2, 13)
    over(img, np.zeros(3), G.blur(np.roll((d > 0).astype(float), 3 * S, 0), 2 * S) * 0.5)
    over(img, rgb("#F1EBDD") * (0.9 + 0.1 * noise(H * S, W * S, 3 * S, 3 * S)[..., None]), smooth(-0.4, 0.4, d))
    print_ = d - 2.6 * (0.5 + noise(H * S, W * S, 6 * S, 6 * S, 2))
    keep = smooth(-0.4, 0.4, print_)
    over(img, skin * dots, keep)
    peak = 21 + 4.5 * np.cos((x - 92) / 58)
    navy = rgb("#25345A") * (0.80 + 0.45 * smooth(0, 1, (y - 6) / 18.0) * smooth(90, 10, np.abs(x - 78)))[..., None]
    over(img, DARK * 0.6, 0.55 * smooth(5.5, 0, y - peak) * keep)
    over(img, navy * dots, smooth(0.4, -0.4, y - peak) * keep)
    over(img, INK, smooth(1.3, 0.5, np.abs(y - peak)) * keep)
    over(img, rgb("#D9AE35"), smooth(1.5, 0.8, np.abs(y - peak + 7)) * keep)
    over(img, rgb("#8A6716"), smooth(0.7, 0.2, np.abs(y - peak + 5.6)) * keep)
    whole = img[..., 3].copy()
    img[..., 3] = whole * (1 - smooth(-3.4, -2.4, hole))                                                        # a little wider than the widest eye
    save("T_Scrap_EyePhoto", img)

    # the ball, with the pink corner at the nose
    ball = np.zeros((H * S, W * S, 4))
    inside = smooth(-5, -4, hole)
    r = np.hypot((x - CX) / HALF, (y - CY + 2) / 30)
    over(ball, np.array([0.95, 0.92, 0.86]) * (1.0 - 0.30 * smooth(0.45, 1.15, r))[..., None], inside)
    pink = np.hypot((x - 45.5) / 7.5, (y - corner_y(-0.95)) / 6.0)
    over(ball, rgb("#CE7F72"), smooth(1.0, 0.75, pink) * inside)
    over(ball, rgb("#E9A99C"), 0.7 * smooth(0.45, 0.2, np.hypot((x - 46.0) / 7.5, (y - corner_y(-0.95) + 1) / 6.0)) * inside)
    save("T_Scrap_EyeBall", ball)

    veins = np.zeros_like(ball)
    rng = np.random.default_rng(191)
    for i in range(12):
        side = 1 if i % 2 else -1
        p = np.array([CX + side * 47.0, CY + rng.uniform(-12, 11)])
        pts, a = [tuple(p)], np.pi if side > 0 else 0.0
        a += rng.uniform(-0.3, 0.3)
        for _ in range(5):
            a += rng.uniform(-0.55, 0.55)
            p = p + np.array([np.cos(a), np.sin(a) * 0.7]) * rng.uniform(3.0, 5.0)
            pts.append(tuple(p))
        stroke(veins, rgb("#C4382C"), pts, 0.62, 0.8, 0.12)
        q = np.array(pts[2])
        stroke(veins, rgb("#C4382C"), [tuple(q), tuple(q + (-side * 4, rng.uniform(-4, 4))), tuple(q + (-side * 7, rng.uniform(-6, 6)))], 0.45, 0.7, 0.1)
    over(veins, rgb("#D8574A"), 0.22 * smooth(0.55, 1.1, r) * (1 - veins[..., 3]))
    veins[..., 3] *= inside
    save("T_Scrap_EyeVeins", veins)

    # the iris, the pupil and the light in it: each its own picture, 48 x 48, the pupil grows and shrinks
    ix, iy = G.canvas(48, 48)
    rr, ang = np.hypot(ix - 24, iy - 24), np.arctan2(iy - 24, ix - 24)
    iris = np.zeros((48 * S, 48 * S, 4))
    over(iris, rgb("#14303A"), smooth(0.6, -0.6, rr - 17.5))
    ray = 0.5 + 0.22 * np.sin(ang * 31 + 2.0 * np.sin(ang * 5)) + 0.18 * np.sin(ang * 53 + 1.3) + 0.14 * np.sin(ang * 17 + 0.5)
    low = 0.72 + 0.42 * smooth(8, 36, iy)
    col = rgb("#2F7F84") * (1 - ray[..., None]) + rgb("#86C6B4") * ray[..., None]
    col = col * (1 - 0.45 * smooth(12.0, 17.0, rr))[..., None] * low[..., None]
    amber = smooth(9.5, 5.5, rr)[..., None]
    over(iris, col * (1 - 0.55 * amber) + rgb("#A9793A") * 0.55 * amber, smooth(0.7, -0.7, rr - 16.0))
    save("T_Scrap_Iris", iris)
    pupil = np.zeros_like(iris)
    over(pupil, rgb("#0B0908"), smooth(0.7, -0.7, rr - 16.0))                                                   # drawn at the iris' size, scaled down
    save("T_Scrap_EyePupil", pupil)
    glint = np.zeros_like(iris)
    over(glint, np.ones(3), 0.95 * smooth(1.0, 0.8, np.hypot((ix - 18.0) / 3.6, (iy - 16.5) / 3.0)))
    over(glint, np.ones(3), 0.45 * smooth(1.0, 0.7, np.hypot((ix - 29.5) / 1.9, (iy - 31.0) / 1.6)))
    save("T_Scrap_EyeGlint", glint)

    # the lids, shut to wide open
    bx, by, bw, bh = LID_BOX
    cut = (slice(by * S, (by + bh) * S), slice(bx * S, (bx + bw) * S))
    lx, ly, ls, ld, lu, lside, lhole = x[cut], y[cut], skin[cut], dots[cut], u[cut], beside[cut], hole[cut]
    rows = (LID_N + LID_COLS - 1) // LID_COLS
    sheet = np.zeros((rows * bh * S, LID_COLS * bw * S, 4))
    soft = smooth(0, 5, np.minimum(np.minimum(lx - bx, bx + bw - lx), np.minimum(ly - by, by + bh - ly)))       # fades into the photo
    taper = np.clip(1 - np.abs(lu) ** 3, 0, 1)
    for f in range(LID_N):
        o = f / (LID_N - 1)
        up, low_, fold = upper(lu, o), lower(lu, o), crease(lu, o)
        gap = np.minimum(ly - up, low_ - ly) - lside * 3
        part = np.zeros((bh * S, bw * S, 4))
        over(part, ls, soft)
        t = np.clip((ly - fold) / np.maximum(up - fold, 0.5), 0, 1.2)                                           # 0 at the crease .. 1 at the lashes
        on_lid = smooth(-0.5, 0.5, ly - fold) * smooth(0.5, -0.5, ly - up) * (lside <= 0) * smooth(0, 0.12, taper)
        over(part, ls * (0.90 + 0.30 * np.sin(np.pi * np.clip(t, 0, 1) ** 0.8) - 0.16 * t)[..., None], on_lid * soft)
        over(part, DARK, 0.22 * smooth(4.5, 0, np.abs(ly - fold + 2.0)) * (ly < fold) * taper * soft)
        over(part, DARK, 0.80 * smooth(1.15, 0.35, np.abs(ly - fold)) * smooth(0.0, 0.35, taper) * soft)         # the crease
        bag = low_ + 6.5 * smooth(0, 0.5, taper)
        over(part, DARK, 0.20 * smooth(0, 6.0, ly - low_) * smooth(0.6, -0.6, ly - bag) * taper * soft)
        over(part, DARK, 0.42 * smooth(0.9, 0.2, np.abs(ly - bag)) * smooth(0.1, 0.6, taper) * soft)             # the bag under it
        over(part, DARK, 0.20 * smooth(0.8, 0.2, np.abs(ly - bag - 4.5)) * smooth(0.4, 0.9, taper) * soft)
        part[..., :3] *= ld
        # the eye itself is open: only the shadow of the upper lid lies on it
        see = smooth(-0.45, 0.45, gap)
        shade = 0.55 * smooth(9.0, 0.0, ly - up) + 0.18 * smooth(4.0, 0.0, low_ - ly)
        a = part[..., 3] * (1 - see) + np.clip(shade, 0, 1) * see
        part[..., :3] = part[..., :3] * (1 - see[..., None]) + rgb("#2A1712") * see[..., None]
        part[..., 3] = a
        wide = 0.55 + 1.75 * taper ** 0.7
        over(part, INK, smooth(0.45, -0.45, np.abs(ly - up + 0.4 * wide) - wide * 0.78) * (lside <= 0))          # the upper lashes
        over(part, DARK * 0.55, 0.9 * smooth(0.4, -0.4, np.abs(ly - low_) - 0.35 - 0.45 * taper) * (lside <= 0) * smooth(0.0, 0.1, o + 0.05))
        r_, c_ = divmod(f, LID_COLS)
        sheet[r_ * bh * S:(r_ + 1) * bh * S, c_ * bw * S:(c_ + 1) * bw * S] = part
    save("T_Scrap_EyeLids", sheet)

    # the brow, hair by hair
    bx, by, bw, bh = BROW_BOX
    brow = np.zeros((bh * S, bw * S, 4))
    rng = np.random.default_rng(7)
    spine = lambda t: np.array([8 + 98 * t, 19.0 - 9.5 * np.sin(np.pi * np.clip(t * 0.80 + 0.10, 0, 1)) + 5.0 * t * t])
    body = [tuple(spine(t)) for t in np.linspace(0.03, 0.94, 12)]
    stroke(brow, rgb("#2E1C13"), body, 3.3, 0.92, 0.5)
    yy, xx = np.mgrid[0:bh * S, 0:bw * S] / S + 0.5 / S
    for i in range(230):
        t = rng.uniform(0.0, 0.97)
        p = spine(t) + np.array([0, rng.uniform(-3.0, 3.2) * (1 - 0.65 * t)])
        a = np.radians(-62 + 72 * t + rng.uniform(-14, 14))                                                     # upright at the nose, lying at the end
        q = p + np.array([np.cos(a), np.sin(a)]) * rng.uniform(3.6, 6.0) * (1 - 0.25 * t)
        ab = q - p
        k = np.clip(((xx - p[0]) * ab[0] + (yy - p[1]) * ab[1]) / (ab @ ab), 0, 1)
        dist = np.hypot(xx - p[0] - k * ab[0], yy - p[1] - k * ab[1]) - 0.62 * (1 - 0.8 * k)
        over(brow, (rgb("#24150E"), rgb("#3C2618"), rgb("#54371F"))[int(rng.integers(0, 3))], smooth(0.25, -0.25, dist) * 0.95)
    save("T_Scrap_EyeBrow", brow)
    print("VV guard's eye written")


if __name__ == "__main__":
    main()
