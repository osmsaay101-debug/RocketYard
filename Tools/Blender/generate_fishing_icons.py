"""Generate stylized Hurda-Pop 128x128 RGBA inventory icons for YellowBoot and GoldNecklace:
  - SourceArt/UI/Theme/ConceptC/T_Icon_YellowBoot.png
  - SourceArt/UI/Theme/ConceptC/T_Icon_GoldNecklace.png

Run via Blender bundled Python:
  blender --background --python Tools/Blender/generate_fishing_icons.py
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
    raw = np.zeros((h, w * 4 + 1), dtype=np.uint8)
    raw[:, 1:] = rgba.reshape(h, w * 4)
    compressed = zlib.compress(raw.tobytes(), level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b""))


def make_yellow_boot_icon():
    w, h = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgba = np.zeros((h, w, 4), dtype=np.float32)

    def paint_rrect(x0, y0, x1, y1, rad, fill_col, rim_col=(0.14, 0.11, 0.06), rim_w=3.5):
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

    # Boot shaft + foot + sole
    paint_rrect(32, 20, 74, 96, 12.0, (0.94, 0.74, 0.16))
    paint_rrect(32, 70, 108, 102, 14.0, (0.94, 0.74, 0.16))
    paint_rrect(30, 18, 76, 30, 6.0, (0.80, 0.58, 0.12))   # top cuff
    paint_rrect(30, 96, 110, 110, 5.0, (0.16, 0.16, 0.18))  # dark rubber sole
    paint_rrect(40, 36, 48, 78, 3.0, (1.00, 0.90, 0.45), rim_w=0.0)  # highlight

    write_png_rgba(os.path.join(OUT_DIR, "T_Icon_YellowBoot.png"), np.clip(rgba * 255.0, 0, 255).astype(np.uint8))


def make_gold_necklace_icon():
    w, h = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgba = np.zeros((h, w, 4), dtype=np.float32)

    # Gold chain oval ring centered at (64, 52)
    cx, cy = 64.0, 52.0
    ell = np.sqrt(((xx - cx) / 34.0) ** 2 + ((yy - cy) / 36.0) ** 2)
    ring_d = np.abs(ell - 1.0) * 34.0
    m_out = np.clip(1.0 - (ring_d - 7.5), 0.0, 1.0)
    m_in = np.clip(1.0 - (ring_d - 4.2), 0.0, 1.0)
    ring_rgb = np.where(m_in[..., None] > 0.5, np.array([0.96, 0.78, 0.20], dtype=np.float32),
                        np.array([0.22, 0.15, 0.04], dtype=np.float32))
    rgba[..., :3] = ring_rgb * m_out[..., None]
    rgba[..., 3] = m_out

    # Hanging gold medallion at (64, 96) with ruby center
    dm = np.sqrt((xx - 64.0) ** 2 + (yy - 96.0) ** 2)
    med_out = np.clip(1.0 - (dm - 22.0), 0.0, 1.0)
    med_in = np.clip(1.0 - (dm - 18.0), 0.0, 1.0)
    med_rgb = np.where(med_in[..., None] > 0.5, np.array([0.98, 0.80, 0.22], dtype=np.float32),
                       np.array([0.22, 0.15, 0.04], dtype=np.float32))
    rgba[..., :3] = rgba[..., :3] * (1.0 - med_out[..., None]) + med_rgb * med_out[..., None]
    rgba[..., 3] = np.maximum(rgba[..., 3], med_out)

    ruby_in = np.clip(1.0 - (dm - 10.5), 0.0, 1.0)
    rgba[..., :3] = rgba[..., :3] * (1.0 - ruby_in[..., None]) + np.array([0.92, 0.12, 0.18], dtype=np.float32) * ruby_in[..., None]

    write_png_rgba(os.path.join(OUT_DIR, "T_Icon_GoldNecklace.png"), np.clip(rgba * 255.0, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    make_yellow_boot_icon()
    make_gold_necklace_icon()
    print(f"[FISHING_ICONS_OK] Generated boot & necklace icons in {OUT_DIR}")
