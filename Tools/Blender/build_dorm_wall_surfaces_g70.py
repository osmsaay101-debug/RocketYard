"""
G-70: the two repeating surfaces of the concrete wall round the dorm island, drawn with the tools of build_dorm_surfaces_g47.py.

  T_DormB_Wall     3.0 m  concrete cast against rough boards: grain, ridges between the boards, bubbles, rain, lime   BC  N  ORH
  T_DormB_Gravel   1.5 m  concrete broken open: stones in grey sand                                                   BC  N  ORH

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_wall_surfaces_g70.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_dorm_surfaces_g47 import F, band, blur, cells, cracks, flat, mix, patchy, rgb, rng, runs, save, step  # noqa: E402


def wall():
    n, m, k = 2048, 3.0, 22
    y, x = np.mgrid[0:n, 0:n].astype(F)
    fine, mid, slow = band(n, 260, 1000, 901, 0.1), band(n, 30, 250, 902, 0.8), band(n, 3, 12, 903, 0.7)
    # boards of uneven width, each with its own tone and depth; two lengths in a row, joints staggered
    r = rng(904)
    w = 0.75 + 0.5 * r.random(k)
    top = np.concatenate([[0], np.cumsum(w) / w.sum()]) * n
    yy = y + (band(n, 2, 14, 905) - 0.5) * 5
    row = np.clip(np.searchsorted(top, yy % n, side="right") - 1, 0, k - 1)
    start = (r.random(k) * n)[row]
    u = ((x - start) % n) / n
    part = (u > (0.38 + 0.25 * r.random(k))[row]).astype(int)
    look = r.random((k * 2, 3)).astype(F)[row * 2 + part]
    d = np.minimum(yy % n - top[row], top[row + 1] - yy % n) * (m / n)                          # metres to the edge of the board
    grain = band(n, 60, 900, 906, 0.5, ax=0.05, ay=1.0)
    knots, _ = patchy(n, 907, 13, 0.018, 0.03)
    tone = 0.86 + 0.24 * look[..., 0]
    col = flat(n, rgb("#A19D92")) * tone[..., None] * (1 + (look[..., 1:2] - 0.5) * np.array([0.05, 0.0, -0.06], F))
    col *= (0.93 + 0.14 * slow[..., None]) * (0.93 + 0.14 * mid[..., None]) * (0.92 + 0.16 * grain[..., None]) * (0.95 + 0.10 * fine[..., None])
    h = look[..., 2] * 0.0040 + grain * 0.0013 + mid * 0.0012 + fine * 0.0003 - knots * 0.0010
    col *= 1 - knots[..., None] * 0.12
    # cement squeezed out between the boards, broken off here and there
    ridge = step(-d, -0.0055, -0.0012) * step(band(n, 8, 60, 908, 0.7, ax=1.0, ay=0.2), 0.30, 0.55)
    gap = step(-d, -0.0050, -0.0010) * (1 - ridge)
    col = mix(col, rgb("#B8B4A8"), ridge * 0.45)
    col *= 1 - gap[..., None] * 0.35
    h += ridge * 0.0045 - gap * 0.0016
    # air bubbles, small ones everywhere and larger ones in swarms
    f1, _, idn = cells(n, 120, 909)
    q = rng(910).random((120 * 120, 2)).astype(F)[idn]
    size = 0.05 + 0.17 * q[..., 0] ** 3
    hole = step(-f1, -size, -size * 0.7) * (q[..., 1] > 0.62 - 0.25 * step(band(n, 2, 7, 911), 0.5, 0.8))
    col *= 1 - hole[..., None] * 0.55
    h -= hole * 0.0040
    # honeycomb where the concrete was not tamped
    nest, _ = patchy(n, 912, 7, 0.030, 0.05)
    f1, _, _ = cells(n, 210, 914, (band(n, 80, 400, 915) - 0.5) * 9, (band(n, 80, 400, 916) - 0.5) * 9)
    pit = nest * step(f1, 0.42, 0.62)
    col *= 1 - pit[..., None] * 0.50
    h -= pit * 0.0050 + nest * 0.0010
    # rain: broad dark sheets, thin runs, and white lime that bled out of the cracks
    sheet = blur(band(n, 14, 200, 920, 0.6, ax=1.0, ay=0.02), 1.0, 40)
    sheet = step(sheet, 0.52, 0.78) * step(band(n, 2, 7, 921, 0.6), 0.30, 0.85)
    drip = runs(n, 80, 922, 700, 6)
    col = mix(col, rgb("#57534A"), np.clip(sheet * 0.36 + drip * 0.34, 0, 0.62))
    ck = cracks(n, 12, 923, 46, 1.25, 0.6)
    lime = np.clip(blur(np.roll(ck, 22, 0), 2.5, 26) * 2.2, 0, 1) * step(band(n, 3, 9, 924), 0.62, 0.85) + runs(n, 9, 925, 420, 9) * 0.6
    col = mix(col, rgb("#D3CEBF"), np.clip(lime, 0, 1) * 0.42)
    col *= 1 - ck[..., None] * 0.66
    h -= ck * 0.0028
    # small spalls
    chip, sd = patchy(n, 930, 18, 0.026, 0.012)
    col = mix(col, rgb("#827B6E") * (0.75 + 0.45 * fine[..., None]), chip * 0.85)
    col *= 1 - np.clip(blur(1 - chip, 2.0) * chip, 0, 1)[..., None] * 0.5
    h -= chip * (0.0035 + 0.0025 * mid)
    save("Wall", col, h, np.clip(0.88 + (fine - 0.5) * 0.08 - sheet * 0.08 - lime * 0.05, 0, 1), m)


def gravel():
    n, m = 1024, 1.5
    fine, mid = band(n, 150, 500, 941, 0.2), band(n, 16, 150, 942, 0.8)
    col = flat(n, rgb("#8A8375")) * (0.70 + 0.40 * mid[..., None]) * (0.80 + 0.40 * fine[..., None])
    h = mid * 0.0070 + fine * 0.0012
    pal = np.stack([rgb(c) for c in ("#A89F8E", "#6F6A61", "#8B7A66", "#B9B3A5", "#7D6656", "#5D5B57")])
    for k, seed, r0 in ((34, 943, 0.44), (74, 944, 0.42)):
        f1, _, idn = cells(n, k, seed, (band(n, 40, 200, seed + 20) - 0.5) * 9, (band(n, 40, 200, seed + 21) - 0.5) * 9)
        q = rng(seed + 1).random((k * k, 4)).astype(F)[idn]
        rad = r0 * (0.55 + 0.6 * q[..., 0])
        on = step(-f1, -rad, -rad + 0.09) * (q[..., 1] > 0.28)
        dome = np.sqrt(np.clip(1 - (f1 / rad) ** 2, 0, 1)) * on
        col = mix(col, pal[(q[..., 2] * 6).astype(int) % 6] * (0.80 + 0.3 * fine[..., None]) * (0.85 + 0.25 * q[..., 3:4]), on * 0.92)
        edge = step(-np.abs(f1 - rad), -0.10, -0.01) * (q[..., 1] > 0.28)
        col *= 1 - edge[..., None] * 0.38
        h = h * (1 - on * 0.5) + dome * 0.30 / k * (0.6 + 0.5 * q[..., 3])
    save("Gravel", col, h, 0.94, m)


if __name__ == "__main__":
    wall()
    gravel()
    print("[G70] surfaces done")
