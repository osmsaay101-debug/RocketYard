"""
Cleans up the AI-generated prisoner V3 textures (T_SK_Prisoner_V3_BaseColor / Normal / ORM).

The atlas has thousands of tiny UV islands sitting on pure black with no padding, so every island edge and
every mip level pulled black onto the character: dark jagged seams around the eyes, brows, hat and sleeves.
The roughness channel averaged 0.35, which made the whole prisoner look like wet plastic.

  1. Pads every island: empty texels take the colour of the nearest painted texels (32 px), and whatever is
     still empty is filled smoothly from coarser levels, so mips never see black.
  2. Flattens the normal map (see NORMAL_STRENGTH).
  3. Rebuilds roughness per material: cloth matte, skin satin, eye whites glossy, dark leather/hair in between,
     keeping the original's fine variation. Metallic is cleared (nothing on him is bare metal).

The untouched originals are kept in Tools/Blender/SourceTextures and are always the input, so the script can
be re-run safely.

  blender -b --factory-startup -P Tools/Blender/fix_prisoner_v3_textures.py
"""

import os
import shutil

import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TEX_DIR = os.path.join(ROOT, "Content", "Art", "Characters", "Textures")
RAW_DIR = os.path.join(ROOT, "Tools", "Blender", "SourceTextures")
# The generated normal map was baked per island with tangents that do not line up across island borders, so
# every island lit differently (blotchy patches around the eyes, brows and collar). The sculpt already carries
# the folds and stitching, so the map is flattened; set PRISONER_NORMAL_STRENGTH to bring some of it back.
NORMAL_STRENGTH = float(os.environ.get("PRISONER_NORMAL_STRENGTH", "0.0"))
NAMES = ("BaseColor", "Normal", "ORM")


def load(path):
    image = bpy.data.images.load(path, check_existing=False)
    image.colorspace_settings.name = "Non-Color"
    w, h = image.size
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(h, w, image.channels)[::-1, :, :3]
    bpy.data.images.remove(image)
    return pixels * 255.0


def save(pixels, path):
    h, w = pixels.shape[:2]
    image = bpy.data.images.new("out", w, h, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    rgba = np.concatenate([np.clip(pixels, 0, 255)[::-1] / 255.0, np.ones((h, w, 1), np.float32)], axis=2)
    image.pixels[:] = rgba.astype(np.float32).ravel()
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def neighbours_sum(a):
    """Sum over the 8 neighbours (zero outside the image)."""
    p = np.pad(a, [(1, 1), (1, 1)] + [(0, 0)] * (a.ndim - 2))
    h, w = a.shape[:2]
    total = np.zeros_like(a)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            if dy == 1 and dx == 1:
                continue
            total += p[dy:dy + h, dx:dx + w]
    return total


def pad_islands(images, valid, grow=32):
    """Grows every island outward by averaging painted neighbours, then fills the rest from coarser levels."""
    filled = valid.copy()
    images = [img * filled[..., None] for img in images]
    for _ in range(grow):
        weight = neighbours_sum(filled.astype(np.float32))
        ring = (~filled) & (weight > 0)
        if not ring.any():
            break
        for i, img in enumerate(images):
            avg = neighbours_sum(img) / np.maximum(weight, 1e-6)[..., None]
            img[ring] = avg[ring]
        filled |= ring
    return [push_pull(img, filled) for img in images]


def push_pull(img, known):
    """Fills unknown texels with a smooth blend of the known ones around them (coarse-to-fine)."""
    if known.all() or min(img.shape[:2]) <= 1:
        return img
    h, w = img.shape[:2]
    weight = known.astype(np.float32)
    small_w = weight.reshape(h // 2, 2, w // 2, 2).sum(axis=(1, 3))
    small = (img * weight[..., None]).reshape(h // 2, 2, w // 2, 2, -1).sum(axis=(1, 3)) / np.maximum(small_w, 1e-6)[..., None]
    small = push_pull(small, small_w > 0)
    up = np.repeat(np.repeat(small, 2, axis=0), 2, axis=1)
    out = img.copy()
    out[~known] = up[~known]
    return out


def blur(a, radius):
    for _ in range(radius):
        a = (a + neighbours_sum(a)) / 9.0
    return a


def rebuild_roughness(base, orm):
    r, g, b = base[..., 0], base[..., 1], base[..., 2]
    hi, lo = base.max(axis=2), base.min(axis=2)
    rough = np.full(r.shape, 0.75, np.float32)                                   # anything else: worn cloth
    rough[(r > 150) & (r - b > 100) & (g < 150)] = 0.86                          # orange jumpsuit
    rough[(r > 140) & (r > g) & (g > b) & (r - b > 20) & (r - b < 110) & (g > 95)] = 0.56   # skin
    rough[hi < 70] = 0.62                                                         # dark leather, belt, hair, shoes
    rough[(lo > 200) & (hi - lo < 30)] = 0.32                                     # eye whites, white stripes
    rough = blur(rough, 2)                                                        # no hard steps between materials
    detail = (orm[..., 1] - np.median(orm[..., 1])) / 255.0 * 0.6
    out = orm.copy()
    out[..., 1] = np.clip(rough + detail, 0.25, 0.95) * 255.0
    out[..., 2] = 0.0
    return out


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    raw = {}
    for name in NAMES:
        src = os.path.join(RAW_DIR, f"T_SK_Prisoner_V3_{name}_Raw.png")
        if not os.path.exists(src):
            shutil.copyfile(os.path.join(TEX_DIR, f"T_SK_Prisoner_V3_{name}.png"), src)
        raw[name] = load(src)

    valid = raw["BaseColor"].max(axis=2) > 1.0
    print(f"[TEX] painted texels {valid.mean() * 100:.1f}%")
    base, normal, orm = pad_islands([raw["BaseColor"], raw["Normal"], raw["ORM"]], valid)
    # Padding a normal map by averaging shortens the vectors; put them back to unit length
    n = normal / 127.5 - 1.0
    n[..., :2] *= NORMAL_STRENGTH
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    normal = (n + 1.0) * 127.5
    orm = rebuild_roughness(base, orm)

    save(base, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_BaseColor.png"))
    save(normal, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_Normal.png"))
    save(orm, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_ORM.png"))
    print(f"[TEX] roughness mean {orm[..., 1][valid].mean() / 255:.2f} (was {raw['ORM'][..., 1][valid].mean() / 255:.2f})")


main()
