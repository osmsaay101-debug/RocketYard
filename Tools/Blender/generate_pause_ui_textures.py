"""
Generates bespoke Concept C Hurda-Pop UI textures for the modern Rocket Yard ESC/Pause Menu:
  - SourceArt/UI/Theme/ConceptC/T_UI_PauseCardBg.png (760x520 RGBA)
  - SourceArt/UI/Theme/ConceptC/T_UI_PauseDivider.png (512x16 RGBA)
"""

import os
import zlib
import struct
import numpy as np

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
UI_DIR = os.path.join(_RY_ROOT, "SourceArt", r"UI\Theme\ConceptC")
os.makedirs(UI_DIR, exist_ok=True)


def write_png_rgba(filepath, arr):
    h, w, c = arr.shape
    assert c == 4
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(filepath, "wb") as f:
        f.write(png)
    print(f"[PNG_OK] {filepath} ({w}x{h})")


def gen_pause_card_bg():
    w, h = 760, 520
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    # Chamfered industrial plate mask (18px corner bevel)
    chamfer = 18.0
    d_tl = xx + yy
    d_tr = (w - 1 - xx) + yy
    d_bl = xx + (h - 1 - yy)
    d_br = (w - 1 - xx) + (h - 1 - yy)
    inside = (d_tl >= chamfer) & (d_tr >= chamfer) & (d_bl >= chamfer) & (d_br >= chamfer)

    img = np.zeros((h, w, 4), dtype=np.uint8)

    # Brushed gunmetal steel gradient + subtle blueprint grid
    grad = np.clip(1.0 - 0.22 * (yy / h) - 0.08 * np.abs(xx / w - 0.5), 0.72, 1.05)
    noise = (np.sin(yy * 1.3) * 0.015 + np.sin(xx * 0.08) * 0.015)
    base_r = np.clip((26.0 * grad + noise * 40.0), 0, 255).astype(np.uint8)
    base_g = np.clip((30.0 * grad + noise * 40.0), 0, 255).astype(np.uint8)
    base_b = np.clip((35.0 * grad + noise * 45.0), 0, 255).astype(np.uint8)

    img[inside, 0] = base_r[inside]
    img[inside, 1] = base_g[inside]
    img[inside, 2] = base_b[inside]
    img[inside, 3] = 246

    # Subtle blueprint grid inside right pane (x > 250, y > 76)
    grid_mask = inside & (xx > 252) & (xx < w - 16) & (yy > 78) & (yy < h - 18) & (((xx.astype(int) % 32) == 0) | ((yy.astype(int) % 32) == 0))
    img[grid_mask, 0] = np.minimum(255, img[grid_mask, 0].astype(int) + 12)
    img[grid_mask, 1] = np.minimum(255, img[grid_mask, 1].astype(int) + 22)
    img[grid_mask, 2] = np.minimum(255, img[grid_mask, 2].astype(int) + 26)

    # Left navigation rail darker recessed panel (x = 14..242, y = 76..h-16)
    rail = inside & (xx >= 14) & (xx <= 242) & (yy >= 76) & (yy <= h - 16)
    img[rail] = [18, 21, 25, 248]

    # Top header band (y = 8..68) with dark industrial steel + hazard caution stripe strip (y = 62..72)
    header = inside & (yy >= 8) & (yy <= 64)
    img[header] = [20, 23, 28, 252]

    hazard = inside & (yy >= 64) & (yy <= 73) & (xx >= 10) & (xx <= w - 10)
    stripe = (((xx + yy) / 14.0).astype(int) % 2) == 0
    img[hazard & stripe] = [212, 158, 36, 255]
    img[hazard & ~stripe] = [24, 22, 20, 255]

    # Outer brass/gold bevel frame (4px) + dark outer outline (2px)
    edge_dist = np.minimum(
        np.minimum(xx, w - 1 - xx),
        np.minimum(yy, h - 1 - yy),
    )
    chamf_dist = np.minimum(np.minimum(d_tl, d_tr), np.minimum(d_bl, d_br)) - chamfer
    border_d = np.minimum(edge_dist, chamf_dist * 0.707)
    brass_rim = inside & (border_d >= 2.0) & (border_d <= 6.5)
    dark_rim = inside & (border_d < 2.0)
    img[brass_rim] = [194, 144, 48, 255]
    img[dark_rim] = [14, 12, 12, 255]

    # Vertical brass/teal separator between left nav rail & right panel (x = 243..246)
    vsep = inside & (xx >= 243) & (xx <= 245) & (yy >= 76) & (yy <= h - 16)
    img[vsep] = [56, 138, 148, 200]

    # Corner brass rivets
    rivets = [(26, 26), (w - 26, 26), (26, h - 26), (w - 26, h - 26), (244, 26), (244, h - 26)]
    for rx, ry in rivets:
        rd = np.sqrt((xx - rx) ** 2 + (yy - ry) ** 2)
        img[rd <= 7.5] = [18, 16, 14, 255]
        img[rd <= 5.5] = [208, 160, 62, 255]
        img[(rd <= 2.2) & (xx < rx) & (yy < ry)] = [248, 224, 152, 255]

    write_png_rgba(os.path.join(UI_DIR, "T_UI_PauseCardBg.png"), img)


def gen_pause_divider():
    w, h = 512, 16
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.zeros((h, w, 4), dtype=np.uint8)
    cx, cy = w * 0.5, h * 0.5
    fade = np.clip(1.0 - np.abs(xx - cx) / (w * 0.48), 0.0, 1.0)
    line = np.abs(yy - cy) <= 1.2
    img[line, 0] = 204
    img[line, 1] = 154
    img[line, 2] = 52
    img[line, 3] = (fade[line] * 220).astype(np.uint8)
    # Center diamond pip
    dia = (np.abs(xx - cx) + np.abs(yy - cy)) <= 5.5
    img[dia] = [56, 198, 208, 255]
    write_png_rgba(os.path.join(UI_DIR, "T_UI_PauseDivider.png"), img)


if __name__ == "__main__":
    gen_pause_card_bg()
    gen_pause_divider()
    print("[PAUSE_UI_PNGS_OK]")
