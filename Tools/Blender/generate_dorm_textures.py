"""
Rocket Yard - Procedural Stylized Hand-Painted PBR Texture Generator (Hurda-Pop)
Runs inside Blender's Python (uses built-in numpy + bpy.data.images).
Generates 1024x1024 BaseColor, Normal, and Roughness PNGs for Dorm Island:
  - ConcreteWall   (weathered cracked prison concrete with grime & water streaks)
  - ConcreteFloor  (dark stained concrete slabs with expansion joints & oil spots)
  - RustyIron      (pitted dark rusty iron with orange oxidation streaks)
  - DirtySteel     (scratched brushed slate steel with rivets & rust edges)
  - CorrugatedTeal (fluted corrugated metal painted Rocket Teal #3E9B95 with chipped rust)
  - CorrugatedOrg  (fluted corrugated metal painted Corrugated Orange #D96B27 with rust)
  - Galvanized     (mottled spangled zinc bucket metal with dents & rust drip)
  - WoodWorn       (weathered timber planks with dark grain & nail spots)
  - Mattress       (stained aged prisoner striped mattress fabric)
  - EnamelSink     (chipped stained off-white porcelain/enamel with rust rim spots)
"""

import os
import math
import numpy as np
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
TEX_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\DormIsland\Textures")
os.makedirs(TEX_DIR, exist_ok=True)
SIZE = 512  # Crisp 512px stylized indie textures (fast build, clean tiling, small LFS footprint)


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float32) / 255.0


def value_noise(size, grid, seed=0):
    """Tileable smooth 2D value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    base = rng.random((grid, grid), dtype=np.float32)
    y = np.linspace(0, grid, size, endpoint=False)
    x = np.linspace(0, grid, size, endpoint=False)
    xi = np.floor(x).astype(int) % grid
    yi = np.floor(y).astype(int) % grid
    xf = x - np.floor(x)
    yf = y - np.floor(y)
    # Smoothstep
    u = xf * xf * (3.0 - 2.0 * xf)
    v = yf * yf * (3.0 - 2.0 * yf)
    x1 = (xi + 1) % grid
    y1 = (yi + 1) % grid

    c00 = base[np.ix_(yi, xi)]
    c10 = base[np.ix_(yi, x1)]
    c01 = base[np.ix_(y1, xi)]
    c11 = base[np.ix_(y1, x1)]
    top = c00 * (1.0 - u[None, :]) + c10 * u[None, :]
    bot = c01 * (1.0 - u[None, :]) + c11 * u[None, :]
    return top * (1.0 - v[:, None]) + bot * v[:, None]


def fbm(size, octaves=(4, 8, 16, 32, 64), seed=0):
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    total = 0.0
    for i, g in enumerate(octaves):
        acc += amp * value_noise(size, g, seed=seed + i * 17)
        total += amp
        amp *= 0.5
    return acc / total


def streaky_noise(size, gx, gy, seed=0):
    """Vertical or horizontal streaky noise (rust drips, wood grain, grime)."""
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
    top = c00 * (1.0 - u[None, :]) + c10 * u[None, :]
    bot = c01 * (1.0 - u[None, :]) + c11 * u[None, :]
    return top * (1.0 - v[:, None]) + bot * v[:, None]


def height_to_normal(h, strength=2.5):
    """Convert scalar heightmap [0,1] to tangent-space RGB normal map [0,1]."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    dz = np.ones_like(h)
    length = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
    nx = (-dx / length) * 0.5 + 0.5
    ny = (dy / length) * 0.5 + 0.5
    nz = (dz / length) * 0.5 + 0.5
    return np.stack([nx, ny, nz], axis=-1)


def save_png(arr, filename, is_srgb=True):
    """Save (H, W, 3) or (H, W) float32 [0..1] array as PNG via Blender."""
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        rgba = np.stack([arr, arr, arr, np.ones_like(arr)], axis=-1)
    else:
        rgba = np.concatenate([arr, np.ones((h, w, 1), dtype=np.float32)], axis=-1)
    rgba = np.clip(rgba, 0.0, 1.0)
    # Blender image pixels are bottom-to-top and must be float32
    rgba = np.ascontiguousarray(np.flipud(rgba), dtype=np.float32)

    img = bpy.data.images.new(name=filename, width=w, height=h, alpha=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    out_path = os.path.join(TEX_DIR, filename)
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"[TEX] Saved {out_path}")


def mix_col(c1, c2, t):
    if c1.ndim == 1:
        c1 = c1[None, None, :]
    if c2.ndim == 1:
        c2 = c2[None, None, :]
    t = np.clip(t, 0.0, 1.0)[..., None]
    return c1 * (1.0 - t) + c2 * t


def gen_concrete_wall():
    """Realistic 1024px poured/plastered weathered prison concrete (no artificial repeating grid)."""
    S = 1024
    n_broad = fbm(S, (2, 4, 8, 16), seed=111)
    n_fine = fbm(S, (16, 32, 64, 128), seed=112)
    streaks = streaky_noise(S, 24, 3, seed=113)
    # Subtle hairline cracks (organic, sparse)
    c1 = np.abs(fbm(S, (4, 8, 16, 32), seed=114) - 0.5)
    c_mask = (fbm(S, (2, 4), seed=115) > 0.56).astype(np.float32)
    cracks = np.clip(1.0 - c1 * 52.0, 0.0, 1.0) * c_mask

    # Subtle vertical rain-stain gradient & mineral variation
    base = hex_rgb("#827F77")
    dark = hex_rgb("#5D5B55")
    light = hex_rgb("#9B988F")
    damp = hex_rgb("#4B4A45")
    rust = hex_rgb("#6E4F3C")

    col = mix_col(dark, light, n_broad * 0.65 + n_fine * 0.35)
    col = mix_col(col, damp, np.clip((streaks - 0.62) * 1.9, 0.0, 0.42))
    col = mix_col(col, rust, np.clip((streaks * n_broad - 0.52) * 2.2, 0.0, 0.28))
    col = mix_col(col, damp * 0.72, cracks * 0.75)

    height = n_broad * 0.35 + n_fine * 0.35 - cracks * 0.50
    rough = np.clip(0.76 + (1.0 - n_fine) * 0.16 + cracks * 0.10, 0.62, 0.96)
    save_png(col, "T_Dorm_ConcreteWall_BC.png", True)
    save_png(height_to_normal(height, 2.6), "T_Dorm_ConcreteWall_N.png", False)
    save_png(rough, "T_Dorm_ConcreteWall_R.png", False)


def gen_concrete_peeling():
    """Realistic 1024px aged concrete with peeled/crumbled plaster patches exposing raw brick & aggregate."""
    S = 1024
    n_broad = fbm(S, (2, 4, 8, 16), seed=131)
    n_fine = fbm(S, (16, 32, 64, 128), seed=132)
    streaks = streaky_noise(S, 20, 3, seed=133)

    # Organic peeling plaster mask: ~22% of surface has plaster flaked off
    peel_field = fbm(S, (3, 6, 12, 24), seed=134)
    peel_raw = np.clip((peel_field - 0.59) * 14.0, 0.0, 1.0)
    # Crisp raised crumbling edge right around the peel boundary
    peel_edge = np.clip(1.0 - np.abs(peel_field - 0.61) * 42.0, 0.0, 1.0)

    # Underlying exposed aged brickwork / rough dark concrete mortar
    yy, xx = np.mgrid[0:S, 0:S]
    row = yy // 42
    bx = (xx + (row % 2) * 48) % 96
    by = yy % 42
    mortar = ((bx < 6) | (by < 6)).astype(np.float32)
    brick_var = value_noise(S, 16, seed=135)

    # Plaster colors
    plaster_dark = hex_rgb("#65635C")
    plaster_light = hex_rgb("#96938A")
    plaster_edge_col = hex_rgb("#ACA99E")  # Pale dusty fractured plaster lip
    # Exposed raw brick / aggregate colors
    brick_a = hex_rgb("#6B4A3E")
    brick_b = hex_rgb("#543E36")
    mortar_col = hex_rgb("#484641")

    plaster_col = mix_col(plaster_dark, plaster_light, n_broad * 0.6 + n_fine * 0.4)
    plaster_col = mix_col(plaster_col, hex_rgb("#4D4B45"), np.clip((streaks - 0.60) * 2.0, 0.0, 0.45))

    under_col = mix_col(brick_b, brick_a, brick_var * 0.7 + n_fine * 0.3)
    under_col = mix_col(under_col, mortar_col, mortar * 0.85)

    col = mix_col(plaster_col, under_col, peel_raw)
    col = mix_col(col, plaster_edge_col, peel_edge * 0.65)

    # Height: plaster sits HIGHER than exposed brick; crumbling rim pops in normal map!
    plaster_h = 0.72 + n_fine * 0.16 + peel_edge * 0.12
    under_h = 0.28 + n_fine * 0.22 - mortar * 0.20
    height = plaster_h * (1.0 - peel_raw) + under_h * peel_raw

    rough = np.clip(0.78 + peel_raw * 0.14 + (1.0 - n_fine) * 0.10, 0.66, 0.97)
    save_png(col, "T_Dorm_ConcretePeeling_BC.png", True)
    save_png(height_to_normal(height, 4.2), "T_Dorm_ConcretePeeling_N.png", False)
    save_png(rough, "T_Dorm_ConcretePeeling_R.png", False)


def gen_concrete_floor():
    """Realistic 1024px large-scale poured concrete yard slab with organic cracks & subtle dust/oil."""
    S = 1024
    n_broad = fbm(S, (2, 4, 8, 16), seed=211)
    n_fine = fbm(S, (16, 32, 64, 128), seed=212)
    oil = fbm(S, (3, 6, 12), seed=213)
    dust = fbm(S, (2, 5, 10), seed=214)

    # Subtle large concrete slab expansion seams (only 2x2 across whole 1024px tile)
    yy, xx = np.mgrid[0:S, 0:S]
    joint = ((xx < 4) | (yy < 4)).astype(np.float32)

    # Organic sparse cracks
    c1 = np.abs(fbm(S, (3, 6, 12, 24), seed=215) - 0.5)
    c_mask = (fbm(S, (2, 4), seed=216) > 0.54).astype(np.float32)
    cracks = np.clip(1.0 - c1 * 44.0, 0.0, 1.0) * c_mask

    c_dark = hex_rgb("#54524C")
    c_mid = hex_rgb("#737068")
    c_dust = hex_rgb("#908B7E")
    c_oil = hex_rgb("#3C3A35")

    col = mix_col(c_dark, c_mid, n_broad * 0.6 + n_fine * 0.4)
    col = mix_col(col, c_dust, np.clip((dust - 0.56) * 2.2, 0.0, 0.45))
    col = mix_col(col, c_oil, np.clip((oil - 0.65) * 2.6, 0.0, 0.45))
    col = mix_col(col, c_dark * 0.62, np.clip(joint * 0.65 + cracks * 0.72, 0.0, 1.0))

    height = n_broad * 0.30 + n_fine * 0.30 - joint * 0.35 - cracks * 0.48
    rough = np.clip(0.82 - np.clip((oil - 0.65) * 1.8, 0.0, 0.28) + n_fine * 0.12, 0.52, 0.96)
    save_png(col, "T_Dorm_ConcreteFloor_BC.png", True)
    save_png(height_to_normal(height, 2.8), "T_Dorm_ConcreteFloor_N.png", False)
    save_png(rough, "T_Dorm_ConcreteFloor_R.png", False)


def gen_rusty_iron():
    n = fbm(SIZE, (4, 8, 16, 32, 64), seed=301)
    streaks = streaky_noise(SIZE, 24, 6, seed=302)
    c_iron = hex_rgb("#473B35")
    c_rust1 = hex_rgb("#7A4528")
    c_rust2 = hex_rgb("#A65B2B")
    c_metal = hex_rgb("#65686B")

    col = mix_col(c_iron, c_metal, n * 0.55)
    rust_mask = np.clip((n * 0.6 + streaks * 0.6 - 0.42) * 2.5, 0.0, 1.0)
    col = mix_col(col, c_rust1, rust_mask * 0.85)
    col = mix_col(col, c_rust2, np.clip((rust_mask - 0.55) * 2.2, 0.0, 0.8))

    height = n * 0.6 + rust_mask * 0.25
    rough = np.clip(0.52 + rust_mask * 0.38, 0.42, 0.92)
    save_png(col, "T_Dorm_RustyIron_BC.png", True)
    save_png(height_to_normal(height, 2.8), "T_Dorm_RustyIron_N.png", False)
    save_png(rough, "T_Dorm_RustyIron_R.png", False)


def gen_dirty_steel():
    n = fbm(SIZE, (4, 8, 16, 32), seed=401)
    scratch = streaky_noise(SIZE, 6, 48, seed=402)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    # Panel seam + rivets near edges
    seam = ((xx < 4) | (yy < 4)).astype(np.float32)

    c_steel = hex_rgb("#6F7679")
    c_dark = hex_rgb("#4E5457")
    c_hi = hex_rgb("#8C9498")
    c_rust = hex_rgb("#7B4B32")

    col = mix_col(c_dark, c_hi, n * 0.6 + scratch * 0.35)
    col = mix_col(col, c_rust, np.clip((n - 0.64) * 3.0, 0.0, 0.55) + seam * 0.45)

    height = n * 0.35 + scratch * 0.2 - seam * 0.35
    rough = np.clip(0.46 + (1.0 - scratch) * 0.22 + np.clip((n - 0.6) * 1.5, 0.0, 0.28), 0.38, 0.86)
    save_png(col, "T_Dorm_DirtySteel_BC.png", True)
    save_png(height_to_normal(height, 2.2), "T_Dorm_DirtySteel_N.png", False)
    save_png(rough, "T_Dorm_DirtySteel_R.png", False)


def gen_corrugated(prefix, paint_hex, seed):
    n = fbm(SIZE, (4, 8, 16, 32), seed=seed)
    streaks = streaky_noise(SIZE, 28, 6, seed=seed + 1)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    wave = 0.5 + 0.5 * np.sin((xx / SIZE) * math.pi * 2.0 * 14.0)

    c_paint = hex_rgb(paint_hex)
    c_faded = np.clip(c_paint * 1.18 + 0.04, 0.0, 1.0)
    c_rust = hex_rgb("#6E3E26")
    c_grime = hex_rgb("#3C3A36")

    col = mix_col(c_paint * 0.78, c_faded, wave * 0.45 + n * 0.45)
    rust_m = np.clip((n * 0.55 + streaks * 0.65 - 0.56) * 3.2, 0.0, 1.0)
    col = mix_col(col, c_rust, rust_m * 0.88)
    col = mix_col(col, c_grime, (1.0 - wave) * 0.22)

    height = wave * 0.75 + n * 0.2
    rough = np.clip(0.55 + rust_m * 0.35 + (1.0 - wave) * 0.1, 0.45, 0.94)
    save_png(col, f"T_Dorm_{prefix}_BC.png", True)
    save_png(height_to_normal(height, 4.0), f"T_Dorm_{prefix}_N.png", False)
    save_png(rough, f"T_Dorm_{prefix}_R.png", False)


def gen_galvanized():
    n1 = fbm(SIZE, (8, 16, 32, 64), seed=601)
    spangle = value_noise(SIZE, 24, seed=602)
    drip = streaky_noise(SIZE, 20, 4, seed=603)

    c_zinc = hex_rgb("#8B9296")
    c_dark = hex_rgb("#5F666A")
    c_hi = hex_rgb("#ADB5B8")
    c_rust = hex_rgb("#7C472B")

    col = mix_col(c_dark, c_hi, spangle * 0.5 + n1 * 0.5)
    rust_m = np.clip((drip * 0.7 + n1 * 0.4 - 0.66) * 3.2, 0.0, 0.85)
    col = mix_col(col, c_rust, rust_m)

    height = spangle * 0.2 + n1 * 0.35
    rough = np.clip(0.36 + n1 * 0.22 + rust_m * 0.42, 0.30, 0.88)
    save_png(col, "T_Dorm_Galvanized_BC.png", True)
    save_png(height_to_normal(height, 1.8), "T_Dorm_Galvanized_N.png", False)
    save_png(rough, "T_Dorm_Galvanized_R.png", False)


def gen_wood_worn():
    grain = streaky_noise(SIZE, 6, 48, seed=701)
    n = fbm(SIZE, (4, 8, 16, 32), seed=702)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    plank_gap = ((yy % (SIZE // 6)) < 4).astype(np.float32)

    c_wood1 = hex_rgb("#7C5A3C")
    c_wood2 = hex_rgb("#543B25")
    c_worn = hex_rgb("#9B7A58")

    col = mix_col(c_wood2, c_worn, grain * 0.65 + n * 0.35)
    col = mix_col(col, c_wood2 * 0.45, plank_gap * 0.85)

    height = grain * 0.4 + n * 0.25 - plank_gap * 0.55
    rough = np.clip(0.75 + (1.0 - grain) * 0.18, 0.65, 0.95)
    save_png(col, "T_Dorm_WoodWorn_BC.png", True)
    save_png(height_to_normal(height, 2.6), "T_Dorm_WoodWorn_N.png", False)
    save_png(rough, "T_Dorm_WoodWorn_R.png", False)


def gen_mattress():
    n = fbm(SIZE, (4, 8, 16, 32), seed=801)
    stain = fbm(SIZE, (3, 6, 12), seed=802)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    stripe = ((xx % 32) < 10).astype(np.float32)

    c_cream = hex_rgb("#C2BBA8")
    c_stripe = hex_rgb("#688084")
    c_stain = hex_rgb("#8C7D60")

    col = mix_col(c_cream, c_stripe, stripe * 0.55)
    col = mix_col(col, c_stain, np.clip((stain - 0.52) * 2.5, 0.0, 0.7))
    col = col * (0.86 + n[..., None] * 0.22)

    height = n * 0.45 + stripe * 0.1
    rough = np.clip(0.84 + n * 0.12, 0.78, 0.96)
    save_png(col, "T_Dorm_Mattress_BC.png", True)
    save_png(height_to_normal(height, 1.8), "T_Dorm_Mattress_N.png", False)
    save_png(rough, "T_Dorm_Mattress_R.png", False)


def gen_enamel_sink():
    n = fbm(SIZE, (4, 8, 16, 32), seed=901)
    drip = streaky_noise(SIZE, 20, 6, seed=902)

    c_enamel = hex_rgb("#C4C7C0")
    c_grime = hex_rgb("#8E9187")
    c_rust = hex_rgb("#7A492D")

    col = mix_col(c_grime, c_enamel, n * 0.75 + 0.2)
    chip = np.clip((drip * 0.6 + n * 0.5 - 0.70) * 4.0, 0.0, 0.85)
    col = mix_col(col, c_rust, chip)

    height = n * 0.2 - chip * 0.35
    rough = np.clip(0.32 + (1.0 - n) * 0.18 + chip * 0.48, 0.26, 0.88)
    save_png(col, "T_Dorm_EnamelSink_BC.png", True)
    save_png(height_to_normal(height, 1.8), "T_Dorm_EnamelSink_N.png", False)
    save_png(rough, "T_Dorm_EnamelSink_R.png", False)


if __name__ == "__main__":
    print("=== Generating Hurda-Pop PBR Textures ===")
    gen_concrete_wall()
    gen_concrete_peeling()
    gen_concrete_floor()
    gen_rusty_iron()
    gen_dirty_steel()
    gen_corrugated("CorrugatedTeal", "#3E9B95", 501)
    gen_corrugated("CorrugatedOrg", "#D96B27", 511)
    gen_corrugated("CorrugatedYellow", "#E2B82E", 521)
    gen_galvanized()
    gen_wood_worn()
    gen_mattress()
    gen_enamel_sink()
    print("=== ALL 33 PBR TEXTURE MAPS GENERATED ===")
