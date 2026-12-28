"""
G-253: the trunks were pitch black in the shade. The three trees stood in each other while their picture was baked, so the shade channel
(ORM red) of half the bark came out as 0 and no light of the sky reached it. This lifts the bark's shade to what an open trunk has and
keeps its cracks; leaves, colours and roughness stay as they are.

  blender --background --factory-startup --python Tools/Blender/fix_bark_shade_g253.py        then import the ORM pictures again
"""
import os

import bpy
import numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ART = os.path.join(ROOT, "SourceArt", "Art")
SETS = {
    "MainIsland/Nature/Textures/T_Nature_Forest_ORM.png": ["MainIsland/Nature/SM_Nature_Tree%s.fbx" % k for k in "ABC"],
    "DormIsland/Textures/T_Dorm_SeaTree_ORM.png": ["DormIsland/SM_Dorm_SeaTree.fbx"],
}
OPEN, LEAST = 0.84, 0.5                                                            # the usual shade of a free trunk, and the darkest crack


def wood(me):
    """faces of trunk, branches and twigs: every piece with 12 triangles or more"""
    par = list(range(len(me.vertices)))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for e in me.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            par[a] = b
    n = {}
    for p in me.polygons:
        k = find(p.vertices[0])
        n[k] = n.get(k, 0) + len(p.vertices) - 2
    return [p for p in me.polygons if n[find(p.vertices[0])] >= 12]


def blur(a, r):
    for ax in (0, 1):
        c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], mode="wrap"), axis=ax, dtype="f8")
        k = a.shape[ax]
        a = (np.take(c, range(2 * r + 1, 2 * r + 1 + k), ax) - np.take(c, range(0, k), ax)) / (2 * r + 1)
    return a


for pic, meshes in SETS.items():
    path = os.path.join(ART, pic)
    mask = None
    for fbx in meshes:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ART, fbx))
        me = next(o for o in bpy.data.objects if o.type == "MESH").data
        im = bpy.data.images.load(path)
        im.colorspace_settings.name = "Non-Color"
        w, h = im.size
        mask = np.zeros((h, w), bool) if mask is None else mask
        uv = me.uv_layers[0].data
        for p in wood(me):
            q = np.array([uv[i].uv for i in p.loop_indices]) * (w, h)
            x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 3, 0)
            x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 4, (w, h))
            X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            c = q.mean(0)
            inside = np.ones(X.shape, bool)
            for a, b in zip(q, np.roll(q, -1, 0)):
                nrm = np.array((b[1] - a[1], a[0] - b[0]))
                nrm = nrm / (np.linalg.norm(nrm) + 1e-9)
                nrm = -nrm if (c - a) @ nrm < 0 else nrm
                inside &= (X - a[0]) * nrm[0] + (Y - a[1]) * nrm[1] > -3.0
            mask[y0:y1, x0:x1] |= inside
    px = np.array(im.pixels[:], dtype="f4").reshape(h, w, 4)
    red = px[..., 0]
    near = blur(red * mask, 12) / np.maximum(blur(mask.astype("f8"), 12), 1e-3)
    new = np.clip(red + np.maximum(0.0, OPEN - near), LEAST, 1.0)
    print("SHADE %s bark %.0f%% of the picture, black before %.0f%%, mean %.2f -> %.2f" % (os.path.basename(pic), 100 * mask.mean(), 100 * (red[mask] < 0.15).mean(), red[mask].mean(), new[mask].mean()))
    px[..., 0] = np.where(mask, new, red)
    im.pixels = px.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
