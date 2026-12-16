"""
Generates ultra-clean, realistic Industrial Steel & Frosted Glass UI assets matching Concept 2
(rocket_yard_hud_inventory_mockup_1797104401346.jpg) pixel-for-pixel:
  - T_UI_C2_SteelPanel.png    (256x256 9-slice brushed gunmetal frame + thin bevel + 4 tiny corner hex screws)
  - T_UI_C2_TealHeader.png    (512x48 sleek dark cyan-teal Legal Basket header with 2px cyan bottom line)
  - T_UI_C2_CrimsonHeader.png (512x48 muted crimson diagonal-striped Secret Stash header with 2px red bottom line)
  - T_UI_C2_SubFrame.png      (256x256 9-slice subtle 1px metallic inner sub-panel frame with tiny corner rivets)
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
    print(f"[C2_PNG_OK] {filepath} ({w}x{h})")


def rounded_rect_sdf(xx, yy, w, h, r):
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    hx, hy = cx - r, cy - r
    qx = np.abs(xx - cx) - hx
    qy = np.abs(yy - cy) - hy
    return np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2) + np.minimum(np.maximum(qx, qy), 0.0) - r


def draw_screw(img, xx, yy, cx, cy, rad=4.2):
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    img[d <= rad + 1.2] = [18, 22, 26, 255]
    img[d <= rad] = [104, 116, 126, 255]
    img[(d <= rad * 0.65) & (xx < cx) & (yy < cy)] = [152, 166, 178, 255]
    # tiny hex slot
    slot = (d <= rad * 0.55) & (np.abs((xx - cx) - (yy - cy)) <= 0.9)
    img[slot] = [34, 40, 46, 255]


def gen_steel_panel():
    w, h = 256, 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rng = np.random.default_rng(42)
    # Subtle horizontal brushed-steel micro-grain
    grain = rng.normal(0.0, 2.2, (h, 1)).astype(np.float32) + rng.normal(0.0, 1.0, (h, w)).astype(np.float32)

    sdf = rounded_rect_sdf(xx, yy, w, h, 12.0)
    img = np.zeros((h, w, 4), dtype=np.uint8)

    inside = sdf <= 0.0
    # Outer metallic rim (6px) vs translucent dark frosted-slate interior
    rim = inside & (sdf > -7.0)
    inner = inside & (sdf <= -7.0)

    # Interior: dark slate (#1B2127) @ alpha 228
    img[inner, 0] = np.clip(27 + grain[inner] * 0.5, 0, 255).astype(np.uint8)
    img[inner, 1] = np.clip(33 + grain[inner] * 0.5, 0, 255).astype(np.uint8)
    img[inner, 2] = np.clip(39 + grain[inner] * 0.5, 0, 255).astype(np.uint8)
    img[inner, 3] = 228

    # Brushed gunmetal rim (#434D56 with top sheen)
    sheen = np.clip(1.0 - (yy / h) * 0.25, 0.72, 1.05)
    img[rim, 0] = np.clip(68 * sheen[rim] + grain[rim], 0, 255).astype(np.uint8)
    img[rim, 1] = np.clip(78 * sheen[rim] + grain[rim], 0, 255).astype(np.uint8)
    img[rim, 2] = np.clip(88 * sheen[rim] + grain[rim], 0, 255).astype(np.uint8)
    img[rim, 3] = 250

    # Crisp 1.5px dark outer border & 1.5px bright top/left bevel highlight & 1px inner groove
    outer_dark = inside & (sdf > -1.8)
    top_hi = inside & (sdf <= -1.8) & (sdf > -3.2) & ((yy < 16) | (xx < 16))
    inner_groove = inside & (sdf <= -6.2) & (sdf > -7.8)
    img[outer_dark] = [16, 20, 24, 255]
    img[top_hi] = [118, 132, 144, 255]
    img[inner_groove] = [20, 25, 30, 255]

    # Anti-alias outer edge
    aa = (sdf > -0.8) & (sdf < 0.8)
    img[aa, 3] = np.clip((0.8 - sdf[aa]) / 1.6 * 255.0, 0, 255).astype(np.uint8)

    # 4 subtle corner hex screws
    for sx, sy in [(14, 14), (w - 15, 14), (14, h - 15), (w - 15, h - 15)]:
        draw_screw(img, xx, yy, sx, sy, 3.8)

    write_png_rgba(os.path.join(UI_DIR, "T_UI_C2_SteelPanel.png"), img)


def gen_sub_frame():
    w, h = 256, 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sdf = rounded_rect_sdf(xx, yy, w, h, 8.0)
    img = np.zeros((h, w, 4), dtype=np.uint8)
    inside = sdf <= 0.0
    img[inside] = [22, 27, 33, 212]
    border = inside & (sdf > -2.0)
    img[border] = [74, 86, 98, 235]
    for sx, sy in [(10, 10), (w - 11, 10), (10, h - 11), (w - 11, h - 11)]:
        draw_screw(img, xx, yy, sx, sy, 2.8)
    write_png_rgba(os.path.join(UI_DIR, "T_UI_C2_SubFrame.png"), img)


def gen_teal_header():
    w, h = 512, 44
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.zeros((h, w, 4), dtype=np.uint8)
    # Sleek dark cyan-teal metallic gradient
    t = yy / (h - 1)
    r = np.clip(24 + 14 * (1.0 - t), 0, 255).astype(np.uint8)
    g = np.clip(64 + 28 * (1.0 - t), 0, 255).astype(np.uint8)
    b = np.clip(76 + 30 * (1.0 - t), 0, 255).astype(np.uint8)
    img[:, :, 0] = r
    img[:, :, 1] = g
    img[:, :, 2] = b
    img[:, :, 3] = 238
    # Crisp 2px bright cyan bottom accent line + 1px top highlight
    img[h - 2:, :] = [56, 203, 212, 255]
    img[0:1, :] = [88, 178, 188, 180]
    write_png_rgba(os.path.join(UI_DIR, "T_UI_C2_TealHeader.png"), img)


def gen_crimson_header():
    w, h = 512, 44
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.zeros((h, w, 4), dtype=np.uint8)
    # Muted crimson with subtle diagonal hazard stripes matching Concept 2 SECRET STASH
    stripe = (((xx + yy) / 16.0).astype(int) % 2) == 0
    img[stripe] = [126, 36, 40, 240]
    img[~stripe] = [94, 26, 30, 240]
    # Crisp 2px crimson-red bottom accent line + 1px top highlight
    img[h - 2:, :] = [212, 58, 62, 255]
    img[0:1, :] = [176, 64, 68, 190]
    write_png_rgba(os.path.join(UI_DIR, "T_UI_C2_CrimsonHeader.png"), img)


if __name__ == "__main__":
    gen_steel_panel()
    gen_sub_frame()
    gen_teal_header()
    gen_crimson_header()
    print("[C2_ASSETS_PNG_OK]")
