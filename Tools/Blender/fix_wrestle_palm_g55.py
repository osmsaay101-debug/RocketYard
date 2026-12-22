"""G-55: the palms of the arm wrestling arms lie on a piece of the sheet that is no skin on Koca's texture; paint skin there.
  blender -b --factory-startup -P Tools/Blender/fix_wrestle_palm_g55.py -- [look]
"""
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "SourceArt/Art/Characters/G50/Textures/T_Koca_WrestleArms_%s.png")
LOOK = "look" in sys.argv


def load(k):
    im = bpy.data.images.load(TEX % k)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def save(k, a):
    im = bpy.data.images.new("o" + k, a.shape[1], a.shape[0], alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw, im.file_format = TEX % k, "PNG"
    im.save()


def fill(mask, uv, n):
    p = uv * n - .5
    lo, hi = np.floor(p.min(0)).astype(int), np.ceil(p.max(0)).astype(int) + 1
    x, y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
    (ax, ay), (bx, by), (cx, cy) = p
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-9:
        return
    u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
    v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
    e = 0.02
    ok = (u > -e) & (v > -e) & (u + v < 1 + e)
    mask[y[ok] % n, x[ok] % n] = True


T = {k: load(k) for k in ("BC", "N", "ORM")}
N = T["BC"].shape[0]
STEP = {k: N // a.shape[0] for k, a in T.items()}
ORM = T["ORM"].repeat(STEP["ORM"], 0).repeat(STEP["ORM"], 1)
print("PALM sizes", {k: a.shape for k, a in T.items()})
bad, good = np.zeros((N, N), bool), np.zeros((N, N), bool)
for f in ("Clasp", "Grip", "Open"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, "SourceArt/Art/Characters/Rigged/SK_ArmW_%s.fbx" % f))
    for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
        me = ob.data
        me.calc_loop_triangles()
        uv = np.array([d.uv for d in me.uv_layers.active.data])
        tri = np.array([t.loops for t in me.loop_triangles])
        vi = np.array([t.vertices for t in me.loop_triangles])
        P = uv[tri]
        mid = P.mean(1)
        px = (mid * N).astype(int) % N
        orm = ORM[px[:, 1], px[:, 0]]
        bc = T["BC"][px[:, 1], px[:, 0], :3]
        names = {g.index: g.name for g in ob.vertex_groups}
        hand = np.array([any("Hand" in names[g.group] and g.weight > .4 for g in v.groups) for v in me.vertices])[vi].any(1)
        isbad = hand & (orm[:, 3] < .5)                     # alpha = bare skin
        print("PALM", f, "tris", len(tri), "hand", hand.sum(), "no skin", isbad.sum(), "uv", mid[isbad].min(0) if isbad.any() else "", mid[isbad].max(0) if isbad.any() else "",
              "alpha range", orm[:, 3].min(), orm[:, 3].max(), "hand skin", np.median(bc[hand & ~isbad], 0), "bad col", np.median(bc[isbad], 0) if isbad.any() else "")
        for t in np.where(isbad)[0]:
            fill(bad, P[t], N)
        for t in np.where(~isbad)[0]:
            fill(good, P[t], N)
both = bad & good
print("PALM texels: palm %d, other %d, shared %d" % (bad.sum(), good.sum(), both.sum()))
if not LOOK and bad.any():
    grow = bad.copy()
    for _ in range(6):                                       # past the edge, so smaller mips do not bleed
        g = grow.copy()
        for s, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            g |= np.roll(grow, s, ax)
        grow = g
    grow &= ~(good & ~bad)
    skin = good & (ORM[..., 3] > .9)
    rng = np.random.default_rng(5)
    noise = np.zeros((N, N), np.float32)
    for c in (8, 32, 128):                                   # soft blotches, like the rest of the skin
        s = rng.standard_normal((c, c)).astype(np.float32)
        i = np.linspace(0, c, N, endpoint=False)
        a = i.astype(int)
        w = (i - a) ** 2 * (3 - 2 * (i - a))
        r = s[a] * (1 - w)[:, None] + s[(a + 1) % c] * w[:, None]
        noise += (r[:, a] * (1 - w) + r[:, (a + 1) % c] * w) / 3
    for k, a in T.items():
        q = STEP[k]
        m = np.median(a[skin[::q, ::q]], 0)
        if k == "N":
            m[:3] = .5, .5, 1
        a[grow[::q, ::q]] = m
        if k == "BC":
            a[grow, :3] *= 1 + .035 * noise[grow][:, None]
        np.clip(a, 0, 1, out=a)
        save(k, a)
    print("PALM painted", grow.sum())
