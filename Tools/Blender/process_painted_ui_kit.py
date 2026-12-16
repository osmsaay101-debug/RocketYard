"""
Chroma-key (#FF00FF) alpha matting, despill, tight crop, and resize for the 6 hand-painted
Hurda-Pop UI Sprite Kit assets -> saves crisp RGBA PNGs into SourceArt/UI/Theme/ConceptC/.
Uses Blender's bundled image loader + numpy.
"""

import os
import zlib
import struct
import bpy
import numpy as np

ART_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
UI_DIR = os.path.join(_RY_ROOT, "SourceArt", r"UI\Theme\ConceptC")
os.makedirs(UI_DIR, exist_ok=True)

JOBS = [
    ("ui_panel_9slice_frame_1797103968835.jpg",        ["T_UI_RivetedPanel.png"],                  (512, 512)),
    ("inventory_slot_box_sprite_v2_1797104004300.jpg", ["T_UI_SlotNormal.png", "T_UI_SlotLegal.png"], (256, 256)),
    ("hotbar_slot_active_sprite_v3_1797104001903.jpg", ["T_UI_SlotActive.png"],                    (256, 256)),
    ("contraband_pocket_slot_scaled_1797103992858.jpg",["T_UI_PocketContraband.png"],              (256, 256)),
    ("ui_button_plaque_sprite_1797103965808.jpg",      ["T_UI_PaintedButton.png"],                 (512, 160)),
    ("circular_hud_bezel_ring_v2_1797104047800.jpg",   ["T_HUD_RingFrame.png"],                    (256, 256)),
]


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
    print(f"[PAINTED_PNG_OK] {filepath} ({w}x{h})")


def resize_bilinear(rgba, out_w, out_h):
    in_h, in_w, _ = rgba.shape
    ys = np.linspace(0, in_h - 1, out_h, dtype=np.float32)
    xs = np.linspace(0, in_w - 1, out_w, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.minimum(y0 + 1, in_h - 1)
    x1 = np.minimum(x0 + 1, in_w - 1)
    wy = (ys - y0)[:, None, None]
    wx = (xs - x0)[None, :, None]

    top = rgba[y0][:, x0] * (1.0 - wx) + rgba[y0][:, x1] * wx
    bot = rgba[y1][:, x0] * (1.0 - wx) + rgba[y1][:, x1] * wx
    return top * (1.0 - wy) + bot * wy


def process_one(src_name, dst_names, target_size):
    src_path = os.path.join(ART_DIR, src_name)
    if not os.path.exists(src_path):
        raise RuntimeError(f"Missing generated sprite: {src_path}")

    img = bpy.data.images.load(src_path)
    w, h = img.size[0], img.size[1]
    px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(img)

    # Flip vertically (Blender images are bottom-up)
    px = px[::-1, :, :].copy()

    r, g, b = px[:, :, 0], px[:, :, 1], px[:, :, 2]
    # Magenta chroma key metric: pure #FF00FF has min(r,b)-g = 1.0
    mag = np.minimum(r, b) - g

    # Smooth alpha matte
    alpha = np.clip((0.34 - mag) / (0.34 - 0.11), 0.0, 1.0)

    # Despill residual magenta tint on semi-transparent & rim pixels
    spill = np.maximum(0.0, mag - 0.04)
    r = np.clip(r - spill * 0.90, 0.0, 1.0)
    b = np.clip(b - spill * 0.90, 0.0, 1.0)

    rgba = np.stack([r, g, b, alpha], axis=-1)

    # Tight crop to foreground bounding box
    mask = alpha > 0.25
    ys_idx, xs_idx = np.where(mask)
    if len(ys_idx) > 0:
        y_min, y_max = max(0, int(ys_idx.min()) - 2), min(h, int(ys_idx.max()) + 3)
        x_min, x_max = max(0, int(xs_idx.min()) - 2), min(w, int(xs_idx.max()) + 3)
        rgba = rgba[y_min:y_max, x_min:x_max, :]

    out_w, out_h = target_size
    resized = resize_bilinear(rgba, out_w, out_h)
    # Premultiply-clean zeroing for fully transparent pixels
    resized[resized[:, :, 3] < 0.02, :3] = 0.0
    out_u8 = np.clip(resized * 255.0 + 0.5, 0, 255).astype(np.uint8)

    for dst in dst_names:
        write_png_rgba(os.path.join(UI_DIR, dst), out_u8)


if __name__ == "__main__":
    for src, dsts, sz in JOBS:
        process_one(src, dsts, sz)
    print("[ALL_PAINTED_SPRITES_PROCESSED]")
