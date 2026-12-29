"""
G-277: dark patches with a hard, jagged edge on the tree trunks. G-253 took the wrong shade (trees standing in each other while baked) out
of the ORM pictures, but the same shade is also multiplied into the colour. This takes it out there as well: the colour is divided by the
old shade and multiplied by the repaired one. Leaves stay as they are. Reads the pictures as they were before from git, so it may be run again.

  blender --background --factory-startup --python Tools/Blender/fix_bark_colour_g277.py       then import the BC pictures again
"""
import os
import subprocess
import tempfile

import bpy
import numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
BEFORE = "8024262a"                                                               # G-253 is in this one, its parent has the old shade
SETS = {"MainIsland/Nature/Textures/T_Nature_Forest": 0.28, "DormIsland/Textures/T_Dorm_SeaTree": 0.24}   # how dark the bake paints a black shade, measured at the edges


def load(path):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    return im, np.array(im.pixels[:], dtype="f4").reshape(h, w, 4)


def from_git(rev, path):
    raw = subprocess.run(["git", "show", "%s:SourceArt/Art/%s" % (rev, path)], cwd=ROOT, capture_output=True, check=True).stdout
    raw = subprocess.run(["git", "lfs", "smudge"], cwd=ROOT, input=raw, capture_output=True, check=True).stdout
    out = os.path.join(tempfile.mkdtemp(), os.path.basename(path))
    open(out, "wb").write(raw)
    return load(out)[1]


for name, dark in SETS.items():
    old, new = from_git(BEFORE + "^", name + "_ORM.png")[..., 0], from_git(BEFORE, name + "_ORM.png")[..., 0]
    px = from_git(BEFORE, name + "_BC.png")
    c = px[..., :3]
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    bark = np.abs(new - old) > 0.02
    near = bark.copy()                                                            # the painted rim around each piece, else small pictures get dark seams
    for _ in range(14):
        near = near | np.roll(near, 1, 0) | np.roll(near, -1, 0) | np.roll(near, 1, 1) | np.roll(near, -1, 1)
    new = np.where(near & ~bark & (old < 0.6) & (c[..., 1] < c[..., 0] * 1.08), 0.84, new)
    lin = np.clip(lin * ((dark + (1 - dark) * new) / (dark + (1 - dark) * old))[..., None], 0, 1)
    y = lin.mean(-1)
    lin = np.where((bark & (y > 0.2))[..., None], lin * ((0.2 + 0.25 * (y - 0.2)) / np.maximum(y, 1e-4))[..., None], lin)      # a few tips were never dark
    px[..., :3] = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    path = os.path.join(ROOT, "SourceArt", "Art", name + "_BC.png")
    im, _ = load(path)
    im.pixels = px.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    print("BARK", name, "%.0f%% of the picture changed" % (100 * bark.mean()))
