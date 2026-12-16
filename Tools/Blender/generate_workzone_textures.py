"""
Rocket Yard - 1024px Hand-Painted Stylized PBR Texture Generator for Main Island Work Zones
Generates 18 PBR maps (BaseColor, Normal, Roughness) into SourceArt/Art/WorkZones/Textures/:
  1. T_Work_TilledSoil   (moist dark plowed soil furrows with pebbles)
  2. T_Work_HayStraw     (golden woven/pressed straw fibers for hay bales)
  3. T_Work_CropGreen    (lush leafy vegetable/corn crop foliage)
  4. T_Work_CutLogEnd    (concentric tree growth rings & radial drying cracks)
  5. T_Work_RedBarnWood  (peeling faded Stop-Red painted barn siding planks)
  6. T_Work_FishNet      (weathered maritime rope & fishing net weave)
"""

import os
import math
import numpy as np
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
TEX_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\WorkZones\Textures")
os.makedirs(TEX_DIR, exist_ok=True)
S = 1024


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float32) / 255.0


def value_noise(size, gx, gy=None, seed=0):
    if gy is None:
        gy = gx
    rng = np.random.default_rng(seed)
    base = rng.random((gy, gx), dtype=np.float32)
    y = np.linspace(0, gy, size, endpoint=False)
    x = np.linspace(0, gx, size, endpoint=False)
    xi = np.floor(x).astype(int) % gx
    yi = np.floor(y).astype(int) % gy
    xf = x - np.floor(x)
    yf = y - np.floor(y)
    u = xf * xf * (3.0 - 2.0 * xf)
    v = yf * yf * (3.0 - 2.0 * yf)
    x1 = (xi + 1) % gx
    y1 = (yi + 1) % gy
    c00 = base[np.ix_(yi, xi)]
    c10 = base[np.ix_(yi, x1)]
    c01 = base[np.ix_(y1, xi)]
    c11 = base[np.ix_(y1, x1)]
    return (c00 * (1.0 - u[None, :]) + c10 * u[None, :]) * (1.0 - v[:, None]) + (c01 * (1.0 - u[None, :]) + c11 * u[None, :]) * v[:, None]


def fbm(size, octaves=(4, 8, 16, 32, 64), seed=0):
    acc = np.zeros((size, size), dtype=np.float32)
    amp, tot = 0.5, 0.0
    for i, g in enumerate(octaves):
        acc += amp * value_noise(size, g, g, seed=seed + i * 23)
        tot += amp
        amp *= 0.5
    return acc / tot


def mix_col(c1, c2, t):
    if c1.ndim == 1:
        c1 = c1[None, None, :]
    if c2.ndim == 1:
        c2 = c2[None, None, :]
    t = np.clip(t, 0.0, 1.0)[..., None]
    return c1 * (1.0 - t) + c2 * t


def height_to_normal(h, strength=3.4):
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    dz = np.ones_like(h)
    ln = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
    return np.stack([(-dx / ln) * 0.5 + 0.5, (dy / ln) * 0.5 + 0.5, (dz / ln) * 0.5 + 0.5], axis=-1)


def save_png(arr, filename, is_srgb=True):
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        rgba = np.stack([arr, arr, arr, np.ones_like(arr, dtype=np.float32)], axis=-1)
    else:
        rgba = np.concatenate([arr, np.ones((h, w, 1), dtype=np.float32)], axis=-1)
    rgba = np.ascontiguousarray(np.clip(np.flipud(rgba), 0.0, 1.0), dtype=np.float32)
    img = bpy.data.images.new(name=filename, width=w, height=h, alpha=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    out_path = os.path.join(TEX_DIR, filename)
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"[WORK TEX] Saved {filename}")


def gen_tilled_soil():
    yy, xx = np.mgrid[0:S, 0:S]
    n = fbm(S, (8, 16, 32, 64, 128), seed=2101)
    furrow = 0.5 + 0.5 * np.sin((yy / S) * math.pi * 2.0 * 10.0 + n * 1.6)
    pebble = (value_noise(S, 96, 96, seed=2102) > 0.86).astype(np.float32)

    c_wet = hex_rgb("#2C1D13")
    c_mid = hex_rgb("#4E3522")
    c_dry = hex_rgb("#735338")
    c_peb = hex_rgb("#7E776B")

    col = mix_col(c_wet, c_mid, furrow * 0.75 + n * 0.25)
    col = mix_col(col, c_dry, np.clip((furrow * n - 0.35) * 2.4, 0.0, 0.7))
    col = mix_col(col, c_peb, pebble * 0.65)

    height = furrow * 0.65 + n * 0.30 + pebble * 0.15
    rough = np.clip(0.80 + (1.0 - furrow) * 0.14, 0.72, 0.96)
    save_png(col, "T_Work_TilledSoil_BC.png", True)
    save_png(height_to_normal(height, 4.2), "T_Work_TilledSoil_N.png", False)
    save_png(rough, "T_Work_TilledSoil_R.png", False)


def gen_hay_straw():
    s1 = value_noise(S, 64, 8, seed=2201)
    s2 = value_noise(S, 12, 64, seed=2202)
    n = fbm(S, (8, 16, 32, 64), seed=2203)
    fibers = np.maximum(s1, s2 * 0.85)

    c_dark = hex_rgb("#8F6E2A")
    c_gold = hex_rgb("#D8B044")
    c_pale = hex_rgb("#EBD27A")

    col = mix_col(c_dark, c_gold, fibers * 0.75 + n * 0.25)
    col = mix_col(col, c_pale, np.clip((fibers - 0.65) * 2.8, 0.0, 0.75))

    height = fibers * 0.75 + n * 0.25
    rough = np.clip(0.84 + (1.0 - fibers) * 0.12, 0.78, 0.96)
    save_png(col, "T_Work_HayStraw_BC.png", True)
    save_png(height_to_normal(height, 3.8), "T_Work_HayStraw_N.png", False)
    save_png(rough, "T_Work_HayStraw_R.png", False)


def gen_crop_green():
    n = fbm(S, (8, 16, 32, 64), seed=2301)
    veins = value_noise(S, 32, 8, seed=2302)
    c_deep = hex_rgb("#265224")
    c_mid = hex_rgb("#488836")
    c_sun = hex_rgb("#88B446")

    col = mix_col(c_deep, c_mid, n * 0.7 + veins * 0.3)
    col = mix_col(col, c_sun, np.clip((veins * n - 0.35) * 2.5, 0.0, 0.75))

    height = veins * 0.55 + n * 0.45
    rough = np.clip(0.58 + (1.0 - n) * 0.24, 0.48, 0.88)
    save_png(col, "T_Work_CropGreen_BC.png", True)
    save_png(height_to_normal(height, 2.8), "T_Work_CropGreen_N.png", False)
    save_png(rough, "T_Work_CropGreen_R.png", False)


def gen_cut_log_end():
    yy, xx = np.mgrid[0:S, 0:S]
    u = (xx / S) * 2.0 - 1.0
    v = (yy / S) * 2.0 - 1.0
    r = np.sqrt(u * u + v * v)
    ang = np.arctan2(v, u)
    n = fbm(S, (4, 8, 16, 32), seed=2401)
    rings = 0.5 + 0.5 * np.sin((r * 22.0 + n * 1.4) * math.pi)
    crack = np.clip(1.0 - np.abs(np.sin(ang * 3.0 + n * 1.5)) * 28.0, 0.0, 1.0) * (r > 0.15) * (r < 0.85)

    c_heart = hex_rgb("#96683C")
    c_sap = hex_rgb("#C99E6A")
    c_ring = hex_rgb("#684525")

    col = mix_col(c_heart, c_sap, np.clip(r * 0.9, 0.0, 1.0))
    col = mix_col(col, c_ring, (1.0 - rings) * 0.45 + crack * 0.80)

    height = rings * 0.45 + n * 0.35 - crack * 0.60
    rough = np.clip(0.74 + (1.0 - rings) * 0.16, 0.65, 0.94)
    save_png(col, "T_Work_CutLogEnd_BC.png", True)
    save_png(height_to_normal(height, 3.0), "T_Work_CutLogEnd_N.png", False)
    save_png(rough, "T_Work_CutLogEnd_R.png", False)


def gen_red_barn_wood():
    grain = value_noise(S, 8, 56, seed=2501)
    n = fbm(S, (4, 8, 16, 32), seed=2502)
    yy, xx = np.mgrid[0:S, 0:S]
    gap = ((xx % (S // 8)) < 5).astype(np.float32)
    peel = np.clip((n - 0.58) * 3.8, 0.0, 1.0)

    c_red1 = hex_rgb("#A6332A")
    c_red2 = hex_rgb("#7A241E")
    c_wood = hex_rgb("#7C6855")

    col = mix_col(c_red2, c_red1, grain * 0.65 + n * 0.35)
    col = mix_col(col, c_wood, peel * 0.85)
    col = mix_col(col, hex_rgb("#2C1C16"), gap * 0.90)

    height = grain * 0.35 + (1.0 - peel) * 0.25 - gap * 0.65
    rough = np.clip(0.72 + peel * 0.18 + (1.0 - grain) * 0.10, 0.64, 0.96)
    save_png(col, "T_Work_RedBarnWood_BC.png", True)
    save_png(height_to_normal(height, 3.4), "T_Work_RedBarnWood_N.png", False)
    save_png(rough, "T_Work_RedBarnWood_R.png", False)


def gen_fish_net():
    yy, xx = np.mgrid[0:S, 0:S]
    n = fbm(S, (6, 12, 24), seed=2601)
    d1 = np.abs(np.sin(((xx + yy) / S) * math.pi * 18.0 + n * 1.2))
    d2 = np.abs(np.sin(((xx - yy) / S) * math.pi * 18.0 - n * 1.2))
    cord = np.clip(1.0 - np.minimum(d1, d2) * 5.0, 0.0, 1.0)

    c_bg = hex_rgb("#3F4A48")
    c_rope = hex_rgb("#B29E78")
    c_damp = hex_rgb("#685F4B")

    col = mix_col(c_bg, c_damp, n * 0.6)
    col = mix_col(col, c_rope, cord * 0.92)

    height = cord * 0.80 + n * 0.20
    rough = np.clip(0.84 - cord * 0.10, 0.72, 0.96)
    save_png(col, "T_Work_FishNet_BC.png", True)
    save_png(height_to_normal(height, 4.0), "T_Work_FishNet_N.png", False)
    save_png(rough, "T_Work_FishNet_R.png", False)


if __name__ == "__main__":
    print("=== Generating 18 Work Zone 1024px PBR Textures ===")
    gen_tilled_soil()
    gen_hay_straw()
    gen_crop_green()
    gen_cut_log_end()
    gen_red_barn_wood()
    gen_fish_net()
    print("=== ALL 18 WORK ZONE PBR MAPS GENERATED ===")
