"""Generate stylized Hurda-Pop RGBA HUD textures for Concept C + Concept A Overhaul:
  - T_UI_RivetedPanel.png   (256x96 dark riveted scrap-iron panel)
  - T_UI_HazardStamp.png    (384x72 crimson hazard-striped alert stamp)
  - T_UI_KeycapE.png        (64x64 mustard-gold riveted [E] keycap badge)
  - T_Icon_Backpack.png     (128x128 prison backpack icon for [TAB])
  - T_Icon_Tallow.png       (128x128 glowing tallow/oil jar icon for 'Ic Yagi')
  - T_Icon_Heart.png        (64x64 bright green health heart icon)
  - T_Icon_Bolt.png         (64x64 bright yellow stamina lightning icon)

Run via Blender bundled Python:
  blender --background --python Tools/Blender/generate_hud_overhaul_textures.py
"""

import os
import struct
import zlib
import numpy as np

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"UI\Theme\ConceptC")
os.makedirs(OUT_DIR, exist_ok=True)


def write_png_rgba(path: str, rgba: np.ndarray) -> None:
    h, w, c = rgba.shape
    assert c == 4 and rgba.dtype == np.uint8
    raw = np.zeros((h, w * 4 + 1), dtype=np.uint8)
    raw[:, 1:] = rgba.reshape(h, w * 4)
    compressed = zlib.compress(raw.tobytes(), level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b""))


def rounded_rect_sdf(w: int, h: int, pad: float, radius: float):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    cx = (w - 1) * 0.5
    cy = (h - 1) * 0.5
    hx = cx - pad - radius
    hy = cy - pad - radius
    dx = np.maximum(np.abs(x - cx) - hx, 0.0)
    dy = np.maximum(np.abs(y - cy) - hy, 0.0)
    dist = np.sqrt(dx * dx + dy * dy) - radius
    return x, y, dist


def add_rivets(rgb: np.ndarray, positions, r: float = 3.2):
    h, w, _ = rgb.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for rx, ry in positions:
        d = np.sqrt((xx - rx) ** 2 + (yy - ry) ** 2)
        d_hi = np.sqrt((xx - (rx - 0.8)) ** 2 + (yy - (ry - 0.8)) ** 2)
        outer = np.clip(1.0 - (d - r), 0.0, 1.0)[..., None]
        col = np.where(d_hi[..., None] < r * 0.65, np.array([0.58, 0.62, 0.65], dtype=np.float32),
                       np.array([0.24, 0.26, 0.28], dtype=np.float32))
        ring = np.clip(1.0 - np.abs(d - r) * 0.9, 0.0, 1.0)[..., None]
        rgb[:] = rgb * (1.0 - outer) + col * outer
        rgb[:] = rgb * (1.0 - ring * 0.55)


def make_riveted_panel():
    w, h = 256, 96
    x, y, dist = rounded_rect_sdf(w, h, pad=3.0, radius=12.0)
    alpha = np.clip(1.0 - dist * 0.9, 0.0, 1.0)

    grad_y = 1.0 - (y / float(h)) * 0.22
    bg = np.zeros((h, w, 3), dtype=np.float32)
    bg[..., 0] = 0.13 * grad_y
    bg[..., 1] = 0.12 * grad_y
    bg[..., 2] = 0.11 * grad_y

    # Metallic outer bezel & inner bevel
    rim_mask = np.clip(1.0 - np.abs(dist + 2.5) * 0.55, 0.0, 1.0)[..., None]
    bg = bg * (1.0 - rim_mask) + np.array([0.40, 0.43, 0.45], dtype=np.float32) * rim_mask
    top_hi = np.clip(1.0 - np.abs(y - 5.0) * 0.7, 0.0, 1.0) * np.clip(1.0 - np.maximum(dist + 4.0, 0.0), 0.0, 1.0)
    bg += top_hi[..., None] * 0.12

    add_rivets(bg, [(14, 14), (w - 15, 14), (14, h - 15), (w - 15, h - 15)], r=3.3)

    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(bg * 255.0, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(alpha * 242.0, 0, 255).astype(np.uint8)
    write_png_rgba(os.path.join(OUT_DIR, "T_UI_RivetedPanel.png"), out)


def make_hazard_stamp():
    w, h = 384, 72
    x, y, dist = rounded_rect_sdf(w, h, pad=2.5, radius=10.0)
    alpha = np.clip(1.0 - dist * 0.9, 0.0, 1.0)

    bg = np.tile(np.array([0.24, 0.06, 0.05], dtype=np.float32), (h, w, 1))
    # Top & bottom diagonal hazard stripe bands (10px thick)
    stripe_zone = (y < 14.0) | (y > h - 15.0)
    diag = (((x + y) % 24.0) < 12.0)
    stripe_col = np.where(diag[..., None], np.array([0.78, 0.17, 0.14], dtype=np.float32),
                          np.array([0.11, 0.05, 0.05], dtype=np.float32))
    bg = np.where(stripe_zone[..., None], stripe_col, bg)

    rim = np.clip(1.0 - np.abs(dist + 2.0) * 0.65, 0.0, 1.0)[..., None]
    bg = bg * (1.0 - rim) + np.array([0.55, 0.22, 0.18], dtype=np.float32) * rim
    add_rivets(bg, [(12, 12), (w - 13, 12), (12, h - 13), (w - 13, h - 13)], r=2.8)

    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(bg * 255.0, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(alpha * 245.0, 0, 255).astype(np.uint8)
    write_png_rgba(os.path.join(OUT_DIR, "T_UI_HazardStamp.png"), out)


def make_keycap_e():
    w, h = 64, 64
    x, y, dist = rounded_rect_sdf(w, h, pad=2.5, radius=8.0)
    alpha = np.clip(1.0 - dist * 0.9, 0.0, 1.0)

    grad = 1.0 - (y / float(h)) * 0.18
    bg = np.zeros((h, w, 3), dtype=np.float32)
    bg[..., 0] = 0.88 * grad
    bg[..., 1] = 0.69 * grad
    bg[..., 2] = 0.18 * grad

    rim = np.clip(1.0 - np.abs(dist + 2.0) * 0.6, 0.0, 1.0)[..., None]
    bg = bg * (1.0 - rim) + np.array([0.22, 0.19, 0.14], dtype=np.float32) * rim
    add_rivets(bg, [(10, 10), (w - 11, 10), (10, h - 11), (w - 11, h - 11)], r=2.0)

    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(bg * 255.0, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    write_png_rgba(os.path.join(OUT_DIR, "T_UI_KeycapE.png"), out)


def make_heart_icon():
    w, h = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    px = (xx - 31.5) / 21.0
    py = -(yy - 33.5) / 21.0
    # Heart implicit curve: (x^2 + y^2 - 1)^3 - x^2 * y^3 <= 0
    val = (px * px + (py - 0.18 * np.sqrt(np.abs(px))) ** 2 - 0.72)
    fill = np.clip(1.0 - val * 5.0, 0.0, 1.0)
    outline = np.clip(1.0 - (val - 0.14) * 6.0, 0.0, 1.0)

    col = np.zeros((h, w, 3), dtype=np.float32)
    bright = np.array([0.22, 0.88, 0.36], dtype=np.float32)
    dark_out = np.array([0.07, 0.22, 0.10], dtype=np.float32)
    shine = np.clip(1.0 - np.sqrt((px + 0.32) ** 2 + (py - 0.35) ** 2) * 3.0, 0.0, 1.0)[..., None] * 0.45
    col = dark_out * (1.0 - fill[..., None]) + (bright + shine) * fill[..., None]

    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(col * 255.0, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(outline * 255.0, 0, 255).astype(np.uint8)
    write_png_rgba(os.path.join(OUT_DIR, "T_Icon_Heart.png"), out)


def make_bolt_icon():
    w, h = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - 31.5) / 31.5
    ny = (yy - 31.5) / 31.5

    # Upper slanted triangle: (-0.08, -0.78) -> (0.36, -0.78) -> (0.04, 0.02) -> (-0.42, 0.05)
    # Lower slanted triangle: (-0.08, -0.08) -> (0.42, -0.05) -> (-0.18, 0.80) -> (-0.05, 0.08)
    def tri_mask(x0, y0, x1, y1, x2, y2):
        d1 = (nx - x1) * (y0 - y1) - (x0 - x1) * (ny - y1)
        d2 = (nx - x2) * (y1 - y2) - (x1 - x2) * (ny - y2)
        d3 = (nx - x0) * (y2 - y0) - (x2 - x0) * (ny - y0)
        return np.clip(np.minimum(np.minimum(d1, d2), d3) * 18.0 + 0.5, 0.0, 1.0)

    def quad_mask(pts):
        m1 = tri_mask(*pts[0], *pts[1], *pts[2])
        m2 = tri_mask(*pts[0], *pts[2], *pts[3])
        return np.maximum(m1, m2)

    m_top = quad_mask([(-0.02, -0.76), (0.36, -0.76), (0.05, 0.02), (-0.38, 0.04)])
    m_bot = quad_mask([(-0.08, -0.10), (0.40, -0.06), (-0.16, 0.78), (-0.02, 0.02)])
    fill = np.maximum(m_top, m_bot)

    out_top = quad_mask([(-0.06, -0.84), (0.46, -0.84), (0.12, 0.06), (-0.48, 0.09)])
    out_bot = quad_mask([(-0.14, -0.16), (0.50, -0.10), (-0.22, 0.86), (-0.06, 0.06)])
    outline = np.maximum(out_top, out_bot)

    col = np.array([0.20, 0.16, 0.05], dtype=np.float32) * (1.0 - fill[..., None]) + \
          np.array([0.98, 0.82, 0.18], dtype=np.float32) * fill[..., None]

    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(col * 255.0, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(outline * 255.0, 0, 255).astype(np.uint8)
    write_png_rgba(os.path.join(OUT_DIR, "T_Icon_Bolt.png"), out)


def make_backpack_icon():
    w, h = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgba = np.zeros((h, w, 4), dtype=np.float32)

    def paint_rrect(x0, y0, x1, y1, rad, fill_col, rim_col=(0.14, 0.12, 0.10), rim_w=3.5):
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        hx, hy = (x1 - x0) * 0.5 - rad, (y1 - y0) * 0.5 - rad
        dx = np.maximum(np.abs(xx - cx) - hx, 0.0)
        dy = np.maximum(np.abs(yy - cy) - hy, 0.0)
        d = np.sqrt(dx * dx + dy * dy) - rad
        m_out = np.clip(1.0 - (d - rim_w), 0.0, 1.0)
        m_in = np.clip(1.0 - d, 0.0, 1.0)
        layer_rgb = np.where(m_in[..., None] > 0.5, np.array(fill_col, dtype=np.float32), np.array(rim_col, dtype=np.float32))
        rgba[..., :3] = rgba[..., :3] * (1.0 - m_out[..., None]) + layer_rgb * m_out[..., None]
        rgba[..., 3] = np.maximum(rgba[..., 3], m_out)

    # Top handle loop
    paint_rrect(46, 14, 82, 34, 8.0, (0.35, 0.25, 0.17))
    paint_rrect(54, 21, 74, 32, 4.0, (0.0, 0.0, 0.0))
    # Clear inside hole of handle
    hx_in = (xx > 54) & (xx < 74) & (yy > 21) & (yy < 29)
    rgba[hx_in] = 0.0

    # Main olive-gray canvas pack body
    paint_rrect(26, 28, 102, 112, 16.0, (0.43, 0.45, 0.42))
    # Top folded flap
    paint_rrect(25, 28, 103, 66, 14.0, (0.50, 0.52, 0.48))
    # Front zippered cargo pocket
    paint_rrect(36, 72, 92, 106, 9.0, (0.37, 0.39, 0.36))
    # Twin leather straps & mustard brass buckles
    paint_rrect(40, 44, 50, 74, 3.0, (0.48, 0.30, 0.16))
    paint_rrect(78, 44, 88, 74, 3.0, (0.48, 0.30, 0.16))
    paint_rrect(38, 57, 52, 66, 2.0, (0.88, 0.70, 0.20))
    paint_rrect(76, 57, 90, 66, 2.0, (0.88, 0.70, 0.20))

    write_png_rgba(os.path.join(OUT_DIR, "T_Icon_Backpack.png"), np.clip(rgba * 255.0, 0, 255).astype(np.uint8))


def make_tallow_icon():
    """Stylized Hurda-Pop 'Ic Yagi' glowing tallow oil jar + wick flame."""
    w, h = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgba = np.zeros((h, w, 4), dtype=np.float32)

    def paint_rrect(x0, y0, x1, y1, rad, fill_col, rim_col=(0.18, 0.12, 0.07), rim_w=3.5):
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        hx, hy = (x1 - x0) * 0.5 - rad, (y1 - y0) * 0.5 - rad
        dx = np.maximum(np.abs(xx - cx) - hx, 0.0)
        dy = np.maximum(np.abs(yy - cy) - hy, 0.0)
        d = np.sqrt(dx * dx + dy * dy) - rad
        m_out = np.clip(1.0 - (d - rim_w), 0.0, 1.0)
        m_in = np.clip(1.0 - d, 0.0, 1.0)
        layer_rgb = np.where(m_in[..., None] > 0.5, np.array(fill_col, dtype=np.float32), np.array(rim_col, dtype=np.float32))
        rgba[..., :3] = rgba[..., :3] * (1.0 - m_out[..., None]) + layer_rgb * m_out[..., None]
        rgba[..., 3] = np.maximum(rgba[..., 3], m_out)

    # Glass/ceramic oil jar body filled with creamy-golden tallow fat
    paint_rrect(32, 46, 96, 114, 18.0, (0.94, 0.78, 0.36))
    # Darker warm band on bottom half of jar
    bottom_band = (yy > 82) & (rgba[..., 3] > 0.5)
    rgba[..., :3][bottom_band] *= 0.85
    # Jar neck & metal collar
    paint_rrect(42, 36, 86, 52, 6.0, (0.45, 0.48, 0.50))
    # Specular gloss highlight left side of jar
    paint_rrect(42, 58, 50, 96, 4.0, (1.0, 0.96, 0.78), rim_w=0.0)

    # Flame teardrop rising from wick (top center)
    fx = (xx - 64.0) / 14.0
    fy = (yy - 24.0) / 18.0
    flame_d = np.sqrt((fx / np.clip(1.0 - fy * 0.45, 0.25, 1.6)) ** 2 + fy ** 2)
    f_out = np.clip(1.0 - (flame_d - 0.95) * 4.5, 0.0, 1.0)
    f_in = np.clip(1.0 - (flame_d - 0.55) * 5.0, 0.0, 1.0)
    flame_rgb = np.array([0.96, 0.52, 0.12], dtype=np.float32) * (1.0 - f_in[..., None]) + \
                np.array([1.0, 0.92, 0.38], dtype=np.float32) * f_in[..., None]
    rgba[..., :3] = rgba[..., :3] * (1.0 - f_out[..., None]) + flame_rgb * f_out[..., None]
    rgba[..., 3] = np.maximum(rgba[..., 3], f_out)

    write_png_rgba(os.path.join(OUT_DIR, "T_Icon_Tallow.png"), np.clip(rgba * 255.0, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    make_riveted_panel()
    make_hazard_stamp()
    make_keycap_e()
    make_heart_icon()
    make_bolt_icon()
    make_backpack_icon()
    make_tallow_icon()
    print(f"[HUD_OVERHAUL_TEX_OK] Generated 7 UI RGBA PNGs in {OUT_DIR}")
