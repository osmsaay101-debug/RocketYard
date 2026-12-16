"""Generate crisp 9-slice Hurda-Pop / Scrapyard DIY UI textures (Riveted Steel Panel, Scrap Button, Gauge Bar)."""

import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"UI\Theme")
os.makedirs(OUT_DIR, exist_ok=True)


def add_metal_grain(arr, strength=7.0, seed=42):
    rng = np.random.default_rng(seed)
    h, w, _ = arr.shape
    noise = rng.normal(0.0, strength, (h, w, 1))
    # Subtle horizontal brushed steel streaks
    streaks = rng.normal(0.0, strength * 0.45, (h, 1, 1))
    rgb = np.clip(arr[:, :, :3].astype(np.float32) + noise + streaks, 0, 255).astype(np.uint8)
    arr[:, :, :3] = rgb
    return arr


def draw_rivet(draw, cx, cy, r=10):
    # Subtle rust shadow ring
    draw.ellipse((cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3), fill=(90, 56, 38, 175))
    # Outer bolt dark rim
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(22, 26, 30, 255))
    # Metallic bolt head
    draw.ellipse((cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2), fill=(116, 126, 134, 255))
    # Top-left specular glint
    draw.ellipse((cx - r + 4, cy - r + 3, cx - 1, cy - 1), fill=(215, 224, 232, 235))
    # Screw slot
    draw.line((cx - r + 4, cy + 1, cx + r - 4, cy - 1), fill=(36, 40, 44, 220), width=2)


def make_scrap_panel():
    W, H = 512, 512
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Outer drop shadow / welded dark steel rim
    d.rounded_rectangle((6, 6, W - 7, H - 7), radius=26, fill=(10, 14, 18, 245))
    # Rocket-Teal painted metal border (#3E9B95)
    d.rounded_rectangle((12, 12, W - 13, H - 13), radius=22, fill=(62, 155, 149, 245))
    # Dark beveled recess rim
    d.rounded_rectangle((18, 18, W - 19, H - 19), radius=18, fill=(14, 19, 24, 240))
    # Main brushed dark slate-steel body (#1B242C)
    d.rounded_rectangle((22, 22, W - 23, H - 23), radius=16, fill=(24, 33, 41, 228))

    # Top subtle Mustard-Yellow (#E2B82E) industrial accent bar
    d.rounded_rectangle((46, 22, W - 47, 30), radius=4, fill=(226, 184, 46, 225))
    # Diagonal hazard notches on top bar
    for x in range(56, W - 64, 24):
        d.polygon([(x, 22), (x + 10, 22), (x + 4, 30), (x - 6, 30)], fill=(24, 30, 36, 220))

    # Chunky Mustard-Yellow corner brackets
    ycol = (226, 184, 46, 255)
    b_len = 36
    b_th = 6
    # Top-left
    d.rectangle((14, 14, 14 + b_len, 14 + b_th), fill=ycol)
    d.rectangle((14, 14, 14 + b_th, 14 + b_len), fill=ycol)
    # Top-right
    d.rectangle((W - 14 - b_len, 14, W - 14, 14 + b_th), fill=ycol)
    d.rectangle((W - 14 - b_th, 14, W - 14, 14 + b_len), fill=ycol)
    # Bottom-left
    d.rectangle((14, H - 14 - b_th, 14 + b_len, H - 14), fill=ycol)
    d.rectangle((14, H - 14 - b_len, 14 + b_th, H - 14), fill=ycol)
    # Bottom-right
    d.rectangle((W - 14 - b_len, H - 14 - b_th, W - 14, H - 14), fill=ycol)
    d.rectangle((W - 14 - b_th, H - 14 - b_len, W - 14, H - 14), fill=ycol)

    # 4 corner bolts / rivets
    for cx, cy in ((38, 38), (W - 39, 38), (38, H - 39), (W - 39, H - 39)):
        draw_rivet(d, cx, cy, r=8)

    arr = np.array(img)
    # Apply subtle brushed metal grain only where alpha > 120
    mask = arr[:, :, 3] > 120
    grained = add_metal_grain(arr.copy(), strength=5.0, seed=101)
    arr[mask] = grained[mask]
    out_path = os.path.join(OUT_DIR, "T_UI_ScrapPanel.png")
    Image.fromarray(arr).save(out_path)
    print(f"[UI_TEX_OK] {out_path}")


def make_scrap_button():
    W, H = 512, 192
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Neutral bright white-silver beveled plate so UE5 Button tint colors it vibrantly!
    d.rounded_rectangle((4, 4, W - 5, H - 5), radius=20, fill=(32, 36, 40, 255))
    d.rounded_rectangle((10, 10, W - 11, H - 11), radius=16, fill=(228, 232, 236, 255))
    # Top bright bevel highlight
    d.rounded_rectangle((16, 14, W - 17, 36), radius=8, fill=(252, 254, 255, 210))
    # Bottom shadow bevel
    d.rounded_rectangle((16, H - 34, W - 17, H - 14), radius=8, fill=(155, 162, 168, 215))

    # Left & right industrial rivets
    for cx, cy in ((32, H // 2), (W - 33, H // 2)):
        draw_rivet(d, cx, cy, r=9)

    arr = np.array(img)
    mask = arr[:, :, 3] > 120
    grained = add_metal_grain(arr.copy(), strength=6.0, seed=202)
    arr[mask] = grained[mask]
    out_path = os.path.join(OUT_DIR, "T_UI_ScrapButton.png")
    Image.fromarray(arr).save(out_path)
    print(f"[UI_TEX_OK] {out_path}")


def make_scrap_bar_bg():
    W, H = 512, 96
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle((2, 2, W - 3, H - 3), radius=14, fill=(10, 14, 18, 255))
    d.rounded_rectangle((6, 6, W - 7, H - 7), radius=11, fill=(58, 68, 76, 255))
    d.rounded_rectangle((10, 10, W - 11, H - 11), radius=8, fill=(18, 24, 30, 245))
    # Subtle gauge tick marks
    for x in range(40, W - 40, 48):
        d.line((x, 12, x, 24), fill=(90, 104, 114, 140), width=2)

    out_path = os.path.join(OUT_DIR, "T_UI_ScrapBarBg.png")
    img.save(out_path)
    print(f"[UI_TEX_OK] {out_path}")


if __name__ == "__main__":
    make_scrap_panel()
    make_scrap_button()
    make_scrap_bar_bg()
