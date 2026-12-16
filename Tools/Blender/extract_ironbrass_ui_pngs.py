"""
Extracts all 26 AAA weathered Iron & Brass UI plates + 3D-shaded stylized icons
from flat #FF00FF magenta sheets with zero pink fringe (chroma-key + despill + tight crop).
Runs inside Blender (--background --python) using bpy.data.images + numpy + zlib (zero external deps).
Saves clean RGBA PNGs to Content/UI/Theme/IronBrass/.
"""

import os
import zlib
import struct
import bpy
import numpy as np

ART_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"UI\Theme\IronBrass")
os.makedirs(OUT_DIR, exist_ok=True)


def load_rgb_np(filepath):
    """Loads JPEG/PNG via Blender as top-down (H, W, 3) float32 in [0..255]."""
    img = bpy.data.images.load(filepath, check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    arr = px.reshape((h, w, 4))[::-1, :, :3] * 255.0  # flip Y to top-down
    return arr


def write_png_rgba(filepath, arr_u8):
    h, w, c = arr_u8.shape
    assert c == 4
    raw = b"".join(b"\x00" + arr_u8[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(filepath, "wb") as f:
        f.write(png)
    print(f"[IB_PNG_OK] {os.path.basename(filepath)} ({w}x{h})")


def resize_rgba_np(arr_u8, new_w, new_h):
    """Clean premultiplied-alpha bilinear/box resize in NumPy (zero dark/pink edge halos)."""
    h, w, _ = arr_u8.shape
    if w == new_w and h == new_h:
        return arr_u8
    f = arr_u8.astype(np.float32)
    a = f[:, :, 3:4] / 255.0
    pm = np.concatenate([f[:, :, :3] * a, f[:, :, 3:4]], axis=-1)

    ys = np.linspace(0.0, h - 1.0, new_h, dtype=np.float32)
    xs = np.linspace(0.0, w - 1.0, new_w, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)
    wy = (ys - y0)[:, None, None]
    wx = (xs - x0)[None, :, None]

    top = pm[y0[:, None], x0[None, :]] * (1.0 - wx) + pm[y0[:, None], x1[None, :]] * wx
    bot = pm[y1[:, None], x0[None, :]] * (1.0 - wx) + pm[y1[:, None], x1[None, :]] * wx
    out_pm = top * (1.0 - wy) + bot * wy

    out_a = out_pm[:, :, 3:4]
    safe_a = np.maximum(out_a / 255.0, 1e-5)
    out_rgb = np.where(out_a > 2.0, np.clip(out_pm[:, :, :3] / safe_a, 0.0, 255.0), 0.0)
    out_a = np.where(out_a > 2.0, np.clip(out_a, 0.0, 255.0), 0.0)
    return np.concatenate([out_rgb, out_a], axis=-1).astype(np.uint8)


def key_magenta_rgba(rgb_f32, low_thresh=38.0, high_thresh=115.0):
    """Converts flat #FF00FF magenta background (and interior holes) to crisp alpha with despill."""
    r, g, b = rgb_f32[:, :, 0], rgb_f32[:, :, 1], rgb_f32[:, :, 2]
    magenta_score = np.minimum(r, b) - g

    alpha = 1.0 - np.clip((magenta_score - low_thresh) / (high_thresh - low_thresh), 0.0, 1.0)

    # Despill magenta tint from semi-transparent anti-aliased edge pixels
    spill = np.maximum(0.0, magenta_score - 10.0)
    edge_mask = (alpha > 0.0) & (alpha < 0.995)
    r_out = np.where(edge_mask, np.clip(r - spill * 0.90, 0.0, 255.0), r)
    b_out = np.where(edge_mask, np.clip(b - spill * 0.90, 0.0, 255.0), b)
    g_out = g

    zero_mask = alpha <= 0.02
    r_out = np.where(zero_mask, 0.0, r_out)
    g_out = np.where(zero_mask, 0.0, g_out)
    b_out = np.where(zero_mask, 0.0, b_out)
    a_out = np.where(zero_mask, 0.0, np.clip(alpha * 255.0, 0.0, 255.0))

    return np.stack([r_out, g_out, b_out, a_out], axis=-1).astype(np.uint8)


def tight_crop(arr_u8, pad=0):
    ys, xs = np.where(arr_u8[:, :, 3] > 28)
    if len(xs) == 0:
        return arr_u8
    h, w, _ = arr_u8.shape
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(w, int(xs.max()) + 1 + pad)
    y1 = min(h, int(ys.max()) + 1 + pad)
    return arr_u8[y0:y1, x0:x1]


def fit_centered_square(arr_u8, size=256, margin_frac=0.06):
    cropped = tight_crop(arr_u8, pad=2)
    ch, cw, _ = cropped.shape
    target = int(size * (1.0 - 2.0 * margin_frac))
    scale = min(target / max(1, cw), target / max(1, ch))
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = resize_rgba_np(cropped, nw, nh)
    canvas = np.zeros((size, size, 4), dtype=np.uint8)
    ox = (size - nw) // 2
    oy = (size - nh) // 2
    canvas[oy:oy + nh, ox:ox + nw] = resized
    return canvas


def save_png(arr_u8, name):
    write_png_rgba(os.path.join(OUT_DIR, f"{name}.png"), arr_u8)


def run():
    # 1. Main Panel Frame (9-slice ready)
    p_frame = tight_crop(key_magenta_rgba(load_rgb_np(os.path.join(ART_DIR, "weathered_iron_panel_frame_1797145200608.jpg"))), pad=0)
    save_png(resize_rgba_np(p_frame, 512, 320), "T_UI_IB_PanelFrame")

    # 2. Three 1:1 Square Slot Tiles
    for fname, out_name in [
        ("iron_inventory_slot_1797145201457.jpg", "T_UI_IB_SlotNormal"),
        ("hotbar_slot_active_1797145202689.jpg", "T_UI_IB_SlotActive"),
        ("contraband_inventory_slot_1797145202257.jpg", "T_UI_IB_SlotSecret"),
    ]:
        sq = tight_crop(key_magenta_rgba(load_rgb_np(os.path.join(ART_DIR, fname))), pad=0)
        save_png(resize_rgba_np(sq, 256, 256), out_name)

    # 3. Two Header Strips (top = Steel, bottom = Crimson)
    hdr = load_rgb_np(os.path.join(ART_DIR, "ui_header_strips_magenta_1797145690751.jpg"))
    hh, hw, _ = hdr.shape
    steel_bar = tight_crop(key_magenta_rgba(hdr[:hh // 2, :]), pad=0)
    crimson_bar = tight_crop(key_magenta_rgba(hdr[hh // 2:, :]), pad=0)
    save_png(resize_rgba_np(steel_bar, 512, 64), "T_UI_IB_HeaderSteel")
    save_png(resize_rgba_np(crimson_bar, 512, 64), "T_UI_IB_HeaderCrimson")

    # 4. Two Accessory Plates (left = [E] Brass Keycap, right = Trapezoid Tab Plate)
    acc = load_rgb_np(os.path.join(ART_DIR, "ui_accessory_plates_magenta_1797145688576.jpg"))
    ah, aw, _ = acc.shape
    split_x = int(aw * 0.38)
    key_e = tight_crop(key_magenta_rgba(acc[:, :split_x]), pad=0)
    tab_p = tight_crop(key_magenta_rgba(acc[:, split_x:]), pad=0)
    save_png(resize_rgba_np(key_e, 128, 128), "T_UI_IB_KeycapE")
    save_png(resize_rgba_np(tab_p, 256, 80), "T_UI_IB_TabPlate")

    # 5. 3x3 Tools & HUD Icon Sheet
    tools = load_rgb_np(os.path.join(ART_DIR, "game_ui_icons_3x3_sheet_1797145691054.jpg"))
    th, tw, _ = tools.shape
    tool_names = [
        ["T_Icon_IB_PickAxe", "T_Icon_IB_Axe", "T_Icon_IB_FishingRod"],
        ["T_Icon_IB_Flashlight", "T_Icon_IB_Backpack", "T_Icon_IB_Heart"],
        ["T_Icon_IB_Bolt", "T_Icon_IB_Safe", "T_Icon_IB_Coins"],
    ]
    cw, ch = tw / 3.0, th / 3.0
    for r_idx in range(3):
        for c_idx in range(3):
            cell = tools[int(r_idx * ch):int((r_idx + 1) * ch), int(c_idx * cw):int((c_idx + 1) * cw)]
            save_png(fit_centered_square(key_magenta_rgba(cell), size=256, margin_frac=0.06), tool_names[r_idx][c_idx])

    # 6. 3x3 Inventory Items Icon Sheet
    items = load_rgb_np(os.path.join(ART_DIR, "inventory_icons_3x3_sheet_1797145692329.jpg"))
    ih, iw, _ = items.shape
    item_names = [
        ["T_Icon_IB_Wood", "T_Icon_IB_Stone", "T_Icon_IB_Hay"],
        ["T_Icon_IB_Fish", "T_Icon_IB_IronOre", "T_Icon_IB_MetalIngot"],
        ["T_Icon_IB_Tallow", "T_Icon_IB_GoldNecklace", "T_Icon_IB_YellowBoot"],
    ]
    cw, ch = iw / 3.0, ih / 3.0
    for r_idx in range(3):
        for c_idx in range(3):
            cell = items[int(r_idx * ch):int((r_idx + 1) * ch), int(c_idx * cw):int((c_idx + 1) * cw)]
            save_png(fit_centered_square(key_magenta_rgba(cell), size=256, margin_frac=0.06), item_names[r_idx][c_idx])

    print("[IRONBRASS_EXTRACT_ALL_OK]")


if __name__ == "__main__":
    run()
