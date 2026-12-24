"""
G-129: makes the editor page's pictures from what dorm_layout_g129.py look saw from above (Saved/DormEditor/raw).
A part is cut out where its own normals are not black. Runs in Blender's python, which has numpy and OpenImageIO:

  "<Blender>/<version>/python/bin/python.exe" -I Tools/DormEditor/pictures.py
"""
import glob
import os

import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))
RAW, IMG = os.path.join(HERE, "..", "..", "Saved", "DormEditor", "raw"), os.path.join(HERE, "img")


def load(path):
    raw = oiio.ImageSpec()
    raw.attribute("oiio:UnassociatedAlpha", 1)                              # else the colours of what has no alpha are lost
    b = oiio.ImageBuf(path, 0, 0, raw)
    return b.get_pixels(oiio.UINT8).astype(np.float32)[..., :3]


def save(path, a, quality=None):
    a = np.ascontiguousarray(np.clip(a + 0.5, 0, 255).astype(np.uint8))
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT8)
    spec.attribute("oiio:UnassociatedAlpha", 1)
    if quality:
        spec.attribute("Compression", "jpeg:%d" % quality)
    out = oiio.ImageOutput.create(path)
    out.open(path, spec)
    out.write_image(a)
    out.close()
    print(os.path.basename(path), a.shape, os.path.getsize(path) // 1024, "KB")


os.makedirs(IMG, exist_ok=True)
save(os.path.join(IMG, "yard.jpg"), load(os.path.join(RAW, "yard.png")), 84)
for cut in sorted(glob.glob(os.path.join(RAW, "*_cut.png"))):
    seen = (load(cut).max(-1) > 6).astype(np.float32)
    soft = sum(np.roll(seen, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9        # a softer edge
    rgb = load(cut.replace("_cut.png", ".png"))
    save(os.path.join(IMG, os.path.basename(cut).replace("_cut.png", ".png")), np.dstack([rgb, 255 * np.clip(soft * 1.5 - 0.25, 0, 1)]))
