"""Generate seamless tileable 1024x1024 Hurda-Pop volcanic mine soil PBR textures:
  - T_MineSoil_BaseColor.png
  - T_MineSoil_Normal.png
  - T_MineSoil_Roughness.png

Run via Blender's bundled Python:
  blender --background --python Tools/Blender/generate_mine_soil_textures.py
"""

import os
import struct
import zlib
import numpy as np

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator\Textures")
os.makedirs(OUT_DIR, exist_ok=True)


def write_png_rgb(path: str, rgb_uint8: np.ndarray) -> None:
    """Write an HxWx3 uint8 array to a valid RGB PNG using stdlib zlib."""
    h, w, c = rgb_uint8.shape
    assert c == 3 and rgb_uint8.dtype == np.uint8

    # Prefix each scanline with filter byte 0 (None)
    raw = np.zeros((h, w * 3 + 1), dtype=np.uint8)
    raw[:, 1:] = rgb_uint8.reshape(h, w * 3)
    compressed = zlib.compress(raw.tobytes(), level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png_bytes)


def tileable_value_noise(size: int, grid: int, rng: np.random.Generator) -> np.ndarray:
    """Bilinearly upsampled periodic 2D grid noise (seamlessly tiles on [0, size))."""
    base = rng.random((grid, grid), dtype=np.float32)
    coords = np.linspace(0.0, float(grid), size, endpoint=False, dtype=np.float32)
    ix0 = np.floor(coords).astype(np.int32) % grid
    ix1 = (ix0 + 1) % grid
    fx = coords - np.floor(coords)
    # Quintic smoothstep for organic transitions without grid artifacts
    sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)

    wx0 = base[ix0[:, None], ix0[None, :]]
    wx1 = base[ix0[:, None], ix1[None, :]]
    wy0 = base[ix1[:, None], ix0[None, :]]
    wy1 = base[ix1[:, None], ix1[None, :]]

    row0 = wx0 * (1.0 - sx[None, :]) + wx1 * sx[None, :]
    row1 = wy0 * (1.0 - sx[None, :]) + wy1 * sx[None, :]
    return row0 * (1.0 - sx[:, None]) + row1 * sx[:, None]


def tileable_voronoi_pebbles(size: int, cells: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Periodic Voronoi distance & cell-height field for stylized rocky soil clods/pebbles."""
    pts_y = rng.random((cells, cells), dtype=np.float32)
    pts_x = rng.random((cells, cells), dtype=np.float32)

    gy, gx = np.meshgrid(
        np.linspace(0.0, float(cells), size, endpoint=False, dtype=np.float32),
        np.linspace(0.0, float(cells), size, endpoint=False, dtype=np.float32),
        indexing="ij",
    )
    ci = np.floor(gy).astype(np.int32)
    cj = np.floor(gx).astype(np.int32)
    fy = gy - ci
    fx = gx - cj

    d1 = np.full((size, size), 1e6, dtype=np.float32)
    d2 = np.full((size, size), 1e6, dtype=np.float32)
    cell_shade = rng.random((cells, cells), dtype=np.float32)
    winner_shade = np.zeros((size, size), dtype=np.float32)

    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ni = (ci + dy) % cells
            nj = (cj + dx) % cells
            py = dy + pts_y[ni, nj]
            px = dx + pts_x[ni, nj]
            dist = np.sqrt((fy - py) ** 2 + (fx - px) ** 2)
            closer1 = dist < d1
            d2 = np.where(closer1, d1, np.minimum(d2, dist))
            d1 = np.where(closer1, dist, d1)
            winner_shade = np.where(closer1, cell_shade[ni, nj], winner_shade)

    # Rounded pebble dome & mortar crevice mask
    edge = np.clip((d2 - d1) * 2.2, 0.0, 1.0)
    pebble_height = np.sqrt(edge) * np.clip(1.0 - d1 * 0.55, 0.0, 1.0)
    return pebble_height, winner_shade


def generate():
    size = 1024
    rng = np.random.default_rng(7712)

    # Multi-octave fBm heightfield (100% periodic)
    fbm = np.zeros((size, size), dtype=np.float32)
    amp = 0.50
    for grid in (6, 12, 24, 48, 96, 192):
        fbm += tileable_value_noise(size, grid, rng) * amp
        amp *= 0.52
    fbm = (fbm - fbm.min()) / max(1e-5, (fbm.max() - fbm.min()))

    # Embedded stylized volcanic pebbles & strata clods
    peb_big, peb_big_id = tileable_voronoi_pebbles(size, 10, rng)
    peb_small, peb_small_id = tileable_voronoi_pebbles(size, 24, rng)

    pebble_mask = np.clip((fbm - 0.42) * 2.6, 0.0, 1.0) * 0.65 + np.clip(peb_big - 0.45, 0.0, 1.0) * 0.55
    pebble_mask = np.clip(pebble_mask, 0.0, 1.0)

    # Combined continuous height for crisp normal map
    height = (
        fbm * 0.58
        + peb_big * 0.27
        + peb_small * 0.15
    )

    # Rich Hurda-Pop volcanic earth palette (linear-friendly warm umber, clay ochre, charcoal rock)
    col_crevice = np.array([0.11, 0.075, 0.055], dtype=np.float32)
    col_earth   = np.array([0.30, 0.20, 0.13], dtype=np.float32)
    col_ochre   = np.array([0.48, 0.32, 0.18], dtype=np.float32)
    col_rock    = np.array([0.23, 0.21, 0.20], dtype=np.float32)

    # Base earth blend from low crevice -> mid umber -> warm ochre strata
    t_mid = np.clip(height * 1.45, 0.0, 1.0)[..., None]
    t_hi  = np.clip((fbm - 0.52) * 2.1, 0.0, 1.0)[..., None]
    base_rgb = col_crevice * (1.0 - t_mid) + col_earth * t_mid
    base_rgb = base_rgb * (1.0 - t_hi * 0.65) + col_ochre * (t_hi * 0.65)

    # Blend rocky clods / gravel patches with subtle per-pebble tint variation
    stone_var = (0.82 + 0.36 * peb_big_id)[..., None]
    stone_mix = (pebble_mask * np.clip(peb_small * 1.4, 0.25, 1.0))[..., None] * 0.68
    base_rgb = base_rgb * (1.0 - stone_mix) + (col_rock * stone_var) * stone_mix

    # Micro grit speckle
    grit = tileable_value_noise(size, 256, rng)[..., None]
    base_rgb = np.clip(base_rgb * (0.88 + 0.24 * grit), 0.0, 1.0)
    # Gamma encode sRGB ~2.2 so UE5 sRGB texture matches intended albedo
    base_srgb = np.clip(np.power(base_rgb, 1.0 / 2.2) * 255.0, 0, 255).astype(np.uint8)
    write_png_rgb(os.path.join(OUT_DIR, "T_MineSoil_BaseColor.png"), base_srgb)

    # Tangent-space Normal Map (periodic central differences)
    strength = 7.5
    dh_dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dh_dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dh_dx
    ny = -dh_dy
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    norm_rgb = np.stack([(nx * inv_len) * 0.5 + 0.5, (ny * inv_len) * 0.5 + 0.5, (nz * inv_len) * 0.5 + 0.5], axis=-1)
    norm_u8 = np.clip(norm_rgb * 255.0, 0, 255).astype(np.uint8)
    write_png_rgb(os.path.join(OUT_DIR, "T_MineSoil_Normal.png"), norm_u8)

    # Roughness Map (0.76 on exposed pebbles -> 0.96 inside damp earthen crevices)
    rough = 0.95 - pebble_mask * 0.16 - peb_big * 0.05 + (1.0 - fbm) * 0.04
    rough_u8 = np.clip(rough * 255.0, 185, 248).astype(np.uint8)
    rough_rgb = np.repeat(rough_u8[..., None], 3, axis=2)
    write_png_rgb(os.path.join(OUT_DIR, "T_MineSoil_Roughness.png"), rough_rgb)

    print(f"[SOIL_TEX_OK] Generated 3x {size}x{size} seamless soil PBR PNGs in {OUT_DIR}")


if __name__ == "__main__":
    generate()
