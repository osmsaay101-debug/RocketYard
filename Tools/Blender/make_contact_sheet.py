"""Tiles PIE screenshots into one contact sheet (crops the game viewport out of the editor window).

blender -b -P Tools/Blender/make_contact_sheet.py -- <out.png> <columns> <scale> <img1.png> [img2.png ...]
Each tile gets its file name's label burned in as a dark bar (no font needed: labels go to <out>.txt).
"""
import bpy, sys, os
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
out, cols, scale, files = os.path.abspath(args[0]), int(args[1]), float(args[2]), args[3:]
# Game viewport inside the 1280x720 editor screenshot (below the toolbar, left of the outliner)
X0, X1, Y0, Y1 = 8, 1016, 138, 680


def load(path):
    img = bpy.data.images.load(os.path.abspath(path))
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]  # top row first
    bpy.data.images.remove(img)
    if w >= X1 and h >= Y1:
        px = px[Y0:Y1, X0:X1]
    step = max(1, int(round(1.0 / scale)))
    return px[::step, ::step]


tiles = [load(f) for f in files]
th = max(t.shape[0] for t in tiles)
tw = max(t.shape[1] for t in tiles)
rows = (len(tiles) + cols - 1) // cols
gap = 6
sheet = np.ones(((th + gap) * rows + gap, (tw + gap) * cols + gap, 4), dtype=np.float32) * 0.12
sheet[..., 3] = 1.0
for i, t in enumerate(tiles):
    r, c = divmod(i, cols)
    y, x = gap + r * (th + gap), gap + c * (tw + gap)
    sheet[y:y + t.shape[0], x:x + t.shape[1]] = t
H, W = sheet.shape[:2]
img = bpy.data.images.new("sheet", W, H, alpha=True)
img.pixels = sheet[::-1].ravel()
img.filepath_raw = out
img.file_format = "PNG"
img.save()
with open(os.path.splitext(out)[0] + ".txt", "w", encoding="utf-8") as f:
    for i, p in enumerate(files):
        r, c = divmod(i, cols)
        f.write("row %d col %d: %s\n" % (r + 1, c + 1, os.path.basename(p)))
print("SHEET", out, W, H)
