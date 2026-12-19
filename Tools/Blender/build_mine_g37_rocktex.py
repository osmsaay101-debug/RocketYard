"""
Seamless rock of the mine (G-37): broken, chiselled rock in level beds, with cracks, pick marks and rusty seeps.
Writes T_Mine_Rock_BC / _N / _ORM (4 m per tile, row 0 = bottom, beds stay level) to SourceArt/Art/MainIsland/Mine/Textures.

  blender --background --factory-startup --python Tools/Blender/build_mine_g37_rocktex.py      (TERRAIN_TEX=512: quick)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import dorm_detail_kit as kit  # noqa: E402
from build_dorm_fields_g27 import blur, fnoise, hexc, lerp, save_png, sm  # noqa: E402
from build_dorm_terrain_tex_g29 import SIZE, fnoise_stretched, grid, match, worley_a  # noqa: E402

OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "MainIsland", "Mine", "Textures")
S, TILE = SIZE, 4.0
PX = TILE / S


def planes(cx, cy, seed, tilt, step, warp):
    """Every cell is a flat break with its own tilt and depth -> height, distance to the cell border (m), number per cell"""
    f1, f2, ident, sx, sy = worley_a(S, cx, cy, seed, warp)
    a, b, c = ident * 997.0 % 1.0 - 0.5, ident * 7919.0 % 1.0 - 0.5, ident * 104729.0 % 1.0 - 0.5
    return (tilt * (a * sx + b * 1.4 * sy) * TILE + step * c).astype(np.float32), (f2 - f1) * TILE, ident


def rock():
    X, Y = grid(S)
    w = lambda k, seed: (k * fnoise(S, 1.3, 2, 40, seed), k * fnoise(S, 1.3, 2, 40, seed + 1))
    # level beds of uneven thickness
    wav = 0.020 * fnoise(S, 1.8, 1, 7, 3) + 0.0035 * fnoise(S, 1.1, 8, 90, 4)
    rng = np.random.default_rng(12)
    edges = np.cumsum(rng.uniform(0.5, 1.6, 11))
    edges = edges / edges[-1]
    yw = (Y + wav) % 1.0
    bed = np.searchsorted(edges, yw).clip(0, 10)
    lo = np.concatenate([[0], edges[:-1]])[bed]
    db = np.minimum(yw - lo, edges[bed] - yw) * TILE
    bed_h, bed_t = rng.normal(0, 0.022, 11)[bed], rng.normal(0, 1, 11)[bed]
    open_ = (rng.random(11) > 0.35)[bed] * sm(fnoise(S, 1.0, 1, 12, 5), -0.9, 0.4)
    # big breaks, smaller chips on them
    h1, d1, i1 = planes(5, 9, 21, 0.42, 0.085, w(0.10, 22))
    h2, d2, i2 = planes(15, 24, 31, 0.46, 0.022, w(0.09, 32))
    h3, d3, i3 = planes(48, 70, 41, 0.34, 0.0035, w(0.10, 42))
    h = h1 + h2 * (0.4 + 0.6 * sm(fnoise(S, 1, 2, 12, 51), -0.6, 0.6)) + h3 * 0.8 * sm(fnoise(S, 1, 2, 14, 52), -0.5, 0.9) + bed_h
    ridge = 1 - np.abs(fnoise(S, 1.5, 3, 60, 13))
    h = h + 0.008 * ridge + 0.0035 * fnoise(S, 1.2, 8, 200, 14) + 0.0011 * fnoise(S, 0.5, 120, 1024, 15)
    lam = fnoise_stretched(S, 0.8, (0, 4), (30, 160), 37)
    h = h + 0.0012 * lam
    # cracks: along some breaks and under the beds
    on = sm(fnoise(S, 1.0, 2, 14, 16), 0.0, 0.8)
    crack = np.maximum(np.exp(-(d1 / 0.013) ** 2) * on, np.exp(-(db / 0.010) ** 2) * open_)
    veins = np.abs(fnoise(S, 1.5, 2, 60, 17))
    hair = np.exp(-(veins / 0.022) ** 2) * sm(fnoise(S, 1.0, 2, 10, 18), 0.3, 1.0)
    h = h - 0.030 * crack - 0.006 * hair - 0.014 * np.exp(-(db / 0.03) ** 2) * open_
    # pick marks: short slanting grooves in patches
    u = (X * 5 + Y * 21 + 0.10 * fnoise(S, 1.2, 2, 20, 61)) * 2
    v = X * 9 - Y * 2 + 0.5 * (np.floor(u) * 0.618 % 1.0)
    pick = np.exp(-(((u % 1.0) - 0.5) / 0.13) ** 2) * sm(np.sin(math.pi * (v % 1.0)), 0.25, 0.9) * sm(fnoise(S, 1.0, 1, 6, 62), 0.55, 1.1) * (1 - crack)
    h = h - 0.009 * pick
    # colour: cold grey-brown, every break its own tone, chips pale, seeps rusty
    tone = 0.5 + 0.5 * np.tanh(0.9 * (i1 - 0.5) * 2 + 0.6 * (i2 - 0.5) + 0.35 * bed_t + 0.45 * fnoise(S, 1.0, 2, 40, 24))
    col = lerp(hexc("#6A625B"), hexc("#9D958A"), tone)
    col = lerp(col, np.broadcast_to(hexc("#8D7157"), col.shape), 0.40 * sm(fnoise(S, 1.1, 1, 14, 25) + 0.3 * bed_t, 0.1, 1.4))
    col = lerp(col, np.broadcast_to(hexc("#5F666B"), col.shape), 0.40 * sm(fnoise(S, 1.1, 1, 14, 26), 0.3, 1.5))
    col = col * (1 + 0.07 * fnoise(S, 0.4, 60, 900, 27) + 0.05 * lam + 0.05 * (i3 - 0.5))[..., None]
    sharp = np.clip((h - blur(h, max(1, 5 * S / 2048))) / 0.006, -1, 1)
    col = lerp(col, np.broadcast_to(hexc("#BDB3A4"), col.shape), 0.55 * sm(sharp, 0.25, 0.95))
    col = lerp(col, np.broadcast_to(hexc("#B4A998"), col.shape), 0.35 * pick)
    col = lerp(col, np.broadcast_to(hexc("#352E29"), col.shape), np.clip(0.85 * crack + 0.65 * hair, 0, 0.92))
    seep = sm(fnoise_stretched(S, 1.0, (3, 40), (0, 2.2), 23), 0.9, 2.1) * sm(fnoise(S, 1.0, 1, 8, 28), 0.2, 1.0)
    col = lerp(col, col * hexc("#D08A52") * 1.25, 0.55 * seep)
    spark = (np.random.default_rng(6).random((S, S)) > 0.9993) * 1.0
    col = np.clip(col + (blur(spark.astype(np.float32), 0.7) * 1.2)[..., None], 0, 1)
    occ = np.clip((blur(h, 12 * S / 2048) - h) / 0.030, 0, 1)
    col = match(col * (1 - 0.45 * occ)[..., None], "#857B70", 0.9)
    rough = 0.84 + 0.05 * fnoise(S, 0.6, 4, 200, 36) + 0.08 * crack - 0.07 * sm(sharp, 0.3, 1) - 0.08 * seep
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * PX)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * PX)
    ln = np.sqrt(dx * dx + dy * dy + 1)
    nrm = np.stack([-dx / ln, dy / ln, 1 / ln], -1) * 0.5 + 0.5                     # DirectX
    ao = 1 - np.clip(occ, 0, 1) * 0.75
    hh = np.clip((h - np.percentile(h, 1)) / (np.percentile(h, 99) - np.percentile(h, 1)), 0, 1)
    save_png("T_Mine_Rock_BC", np.clip(col, 0, 1), True, OUT)
    save_png("T_Mine_Rock_N", nrm, False, OUT)
    save_png("T_Mine_Rock_ORM", np.stack([ao, np.clip(rough, 0.05, 1), hh], -1), False, OUT)      # blue = height
    lit = np.clip(col, 0, 1) * np.clip(0.8 + 1.2 * (nrm[..., :1] - 0.5) - 1.0 * (nrm[..., 1:2] - 0.5), 0, 1.4) * ao[..., None]
    save_png("tile2x2_MineRock", np.tile(lit, (2, 2, 1))[::2, ::2], True, kit.PREVIEW)
    print("[MINE] rock tile, mean", [round(float(x), 4) for x in (np.clip(col, 0, 1) ** 2.2).reshape(-1, 3).mean(0)])


if __name__ == "__main__":
    rock()
