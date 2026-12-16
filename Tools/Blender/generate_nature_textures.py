"""
Rocket Yard - High-Craft 1024px Stylized Coastal Nature PBR Texture Generator
Generates 18 rich hand-painted stylized PBR maps (BaseColor, Normal, Roughness) for Dorm Island:
  1. T_Nature_CliffRock   (stratified coastal limestone/slate with crevices & mossy patches)
  2. T_Nature_Bark        (deeply fissured warm oak/coastal tree bark)
  3. T_Nature_PalmTrunk   (ringed fibrous curved palm bark)
  4. T_Nature_Foliage     (rich multi-tone painterly leafy canopy clusters)
  5. T_Nature_PalmFrond   (feathery tropical palm leaf blades with central rib & warm tips)
  6. T_Nature_Bush        (lush coastal scrub foliage & wild grass)
"""

import os
import math
import numpy as np
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
TEX_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\DormIsland\Textures")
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
        acc += amp * value_noise(size, g, g, seed=seed + i * 19)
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


def height_to_normal(h, strength=3.0):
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
    print(f"[NAT TEX] Saved {filename}")


def gen_cliff_rock():
    n_broad = fbm(S, (4, 8, 16, 32), seed=1001)
    n_fine = fbm(S, (32, 64, 128), seed=1002)
    # Sedimentary strata layers warped organically
    yy, xx = np.mgrid[0:S, 0:S]
    strata = 0.5 + 0.5 * np.sin((yy / S) * math.pi * 2.0 * 7.0 + n_broad * 4.5)
    crevice = np.clip(1.0 - np.abs(fbm(S, (6, 12, 24), seed=1003) - 0.5) * 28.0, 0.0, 1.0)
    moss = np.clip((fbm(S, (4, 8, 16), seed=1004) - 0.58) * 3.2, 0.0, 1.0)

    c_dark = hex_rgb("#484642")
    c_mid = hex_rgb("#6E6A60")
    c_warm = hex_rgb("#8F8676")
    c_moss = hex_rgb("#4C6642")

    col = mix_col(c_dark, c_mid, strata * 0.55 + n_broad * 0.45)
    col = mix_col(col, c_warm, np.clip((n_fine * strata - 0.35) * 2.0, 0.0, 0.65))
    col = mix_col(col, c_dark * 0.52, crevice * 0.85)
    col = mix_col(col, c_moss, moss * 0.62)

    height = strata * 0.45 + n_broad * 0.30 + n_fine * 0.25 - crevice * 0.55
    rough = np.clip(0.74 + (1.0 - n_fine) * 0.20 + moss * 0.10, 0.62, 0.96)
    save_png(col, "T_Nature_CliffRock_BC.png", True)
    save_png(height_to_normal(height, 4.2), "T_Nature_CliffRock_N.png", False)
    save_png(rough, "T_Nature_CliffRock_R.png", False)


def gen_tree_bark():
    fissure = value_noise(S, 36, 6, seed=1101) * 0.6 + value_noise(S, 72, 12, seed=1102) * 0.4
    n = fbm(S, (8, 16, 32), seed=1103)
    ridge = np.clip((fissure - 0.38) * 2.4, 0.0, 1.0)

    c_deep = hex_rgb("#352418")
    c_mid = hex_rgb("#5E422C")
    c_hi = hex_rgb("#7C5B3E")
    c_moss = hex_rgb("#495E38")

    col = mix_col(c_deep, c_mid, ridge)
    col = mix_col(col, c_hi, np.clip((ridge * n - 0.35) * 2.5, 0.0, 0.7))
    col = mix_col(col, c_moss, np.clip((n - 0.66) * 3.0, 0.0, 0.45))

    height = ridge * 0.75 + n * 0.25
    rough = np.clip(0.78 + (1.0 - ridge) * 0.16, 0.68, 0.96)
    save_png(col, "T_Nature_Bark_BC.png", True)
    save_png(height_to_normal(height, 4.5), "T_Nature_Bark_N.png", False)
    save_png(rough, "T_Nature_Bark_R.png", False)


def gen_palm_trunk():
    yy, xx = np.mgrid[0:S, 0:S]
    n = fbm(S, (6, 12, 24, 48), seed=1201)
    # Horizontal ringed fibrous palm bark segments
    rings = 0.5 + 0.5 * np.sin((yy / S) * math.pi * 2.0 * 18.0 + n * 1.8)
    fibers = value_noise(S, 48, 8, seed=1202)

    c_ring_dark = hex_rgb("#4A3624")
    c_tan = hex_rgb("#8B6D4E")
    c_bleach = hex_rgb("#A68C6B")

    col = mix_col(c_ring_dark, c_tan, rings * 0.75 + fibers * 0.25)
    col = mix_col(col, c_bleach, np.clip((rings * n - 0.40) * 2.2, 0.0, 0.6))

    height = rings * 0.65 + fibers * 0.25 + n * 0.1
    rough = np.clip(0.80 + (1.0 - rings) * 0.15, 0.70, 0.96)
    save_png(col, "T_Nature_PalmTrunk_BC.png", True)
    save_png(height_to_normal(height, 3.8), "T_Nature_PalmTrunk_N.png", False)
    save_png(rough, "T_Nature_PalmTrunk_R.png", False)


def gen_foliage():
    n_broad = fbm(S, (4, 8, 16), seed=1301)
    leaf_clump = fbm(S, (16, 32, 64, 128), seed=1302)
    speckle = value_noise(S, 96, 96, seed=1303)

    c_shadow = hex_rgb("#224228")
    c_mid = hex_rgb("#386B38")
    c_bright = hex_rgb("#5C8E42")
    c_sun = hex_rgb("#84A64B")

    col = mix_col(c_shadow, c_mid, np.clip(leaf_clump * 1.35 - 0.15, 0.0, 1.0))
    col = mix_col(col, c_bright, np.clip((n_broad * 0.6 + leaf_clump * 0.5 - 0.45) * 2.5, 0.0, 0.85))
    col = mix_col(col, c_sun, np.clip((speckle * leaf_clump - 0.50) * 3.0, 0.0, 0.55))

    height = leaf_clump * 0.7 + speckle * 0.3
    rough = np.clip(0.62 + (1.0 - leaf_clump) * 0.26, 0.52, 0.90)
    save_png(col, "T_Nature_Foliage_BC.png", True)
    save_png(height_to_normal(height, 3.5), "T_Nature_Foliage_N.png", False)
    save_png(rough, "T_Nature_Foliage_R.png", False)


def gen_palm_frond():
    yy, xx = np.mgrid[0:S, 0:S]
    n = fbm(S, (6, 12, 24, 48), seed=1401)
    # Feathery angled palm leaflet striations radiating from center rib
    u = (xx / S) * 2.0 - 1.0
    v = yy / S
    veins = 0.5 + 0.5 * np.sin((np.abs(u) * 26.0 + v * 14.0) * math.pi + n * 1.4)
    center_rib = np.exp(-((u * 14.0) ** 2))

    c_deep = hex_rgb("#265938")
    c_lush = hex_rgb("#428446")
    c_gold = hex_rgb("#7FA146")
    c_rib = hex_rgb("#6F8A40")

    col = mix_col(c_deep, c_lush, veins * 0.75 + n * 0.25)
    col = mix_col(col, c_gold, np.clip((v * 0.7 + n * 0.4 - 0.50) * 2.0, 0.0, 0.7))
    col = mix_col(col, c_rib, center_rib * 0.85)

    height = veins * 0.65 + center_rib * 0.35
    rough = np.clip(0.55 + (1.0 - veins) * 0.25, 0.46, 0.86)
    save_png(col, "T_Nature_PalmFrond_BC.png", True)
    save_png(height_to_normal(height, 3.2), "T_Nature_PalmFrond_N.png", False)
    save_png(rough, "T_Nature_PalmFrond_R.png", False)


if __name__ == "__main__":
    print("=== Generating 1024px Stylized Coastal Nature PBR Textures ===")
    gen_cliff_rock()
    gen_tree_bark()
    gen_palm_trunk()
    gen_foliage()
    gen_palm_frond()
    print("=== ALL 15 NATURE PBR MAPS GENERATED ===")
