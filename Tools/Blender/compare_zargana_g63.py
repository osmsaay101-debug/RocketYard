"""G-63: how far the concept's outline is from the old model's -> prints the overlap and the widths, writes Saved/G63/fark_on.png, fark_yan.png
  blender -b --factory-startup -P Tools/Blender/compare_zargana_g63.py
Grey: both. Red: only the old model. Blue: only the new one."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from character_kit_g50 import *  # noqa
S, ST = os.path.join(ROOT, "Saved", "G63"), .003


def points(f):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f)
    ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    me = ob.data
    me.calc_loop_triangles()
    P = np.array([(ob.matrix_world @ v.co)[:] for v in me.vertices], F) - A(.0325, 0, 0)
    a = P[np.array([t.vertices[:] for t in me.loop_triangles])]
    ar = norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]))
    r = np.random.default_rng(1)
    i = r.choice(len(a), 1500000, p=ar / ar.sum())
    u, v = r.random((2, len(i), 1)).astype(F)
    m = u + v > 1
    u, v = np.where(m, 1 - u, u), np.where(m, 1 - v, v)
    return a[i, 0] + u * (a[i, 1] - a[i, 0]) + v * (a[i, 2] - a[i, 0])


def mask(Q, ax):
    m = np.zeros((640, 700), bool)
    x, z = ((Q[:, ax] + 1.05) / ST).astype(int), ((Q[:, 2] + .03) / ST).astype(int)
    ok = (x >= 0) & (x < 700) & (z >= 0) & (z < 640)
    m[z[ok], x[ok]] = True
    return m


old, new = points(os.path.join(RIGGED, "SK_Prisoner_V3_Clean.fbx")), points(os.path.join(OUT, "SK_Zargana.fbx"))
print("[CMP] height %.3f -> %.3f, reach %.3f -> %.3f" % (old[:, 2].max(), new[:, 2].max(), np.abs(old[:, 0]).max(), np.abs(new[:, 0]).max()))
for n, ax in (("on", 0), ("yan", 1)):
    a, b = mask(old, ax), mask(new, ax)
    im = np.full((640, 700, 3), .16, F)
    im[a & b], im[a & ~b], im[b & ~a] = .62, (.85, .15, .12), (.15, .40, .95)
    save_png(im, os.path.join(S, "fark_%s.png" % n))
    print("[CMP] %s overlap %.3f, only old %.3f, only new %.3f" % (n, (a & b).sum() / (a | b).sum(), (a & ~b).sum() / a.sum(), (b & ~a).sum() / a.sum()))
for z in (.10, .20, .40, .60, .78, .94, 1.30, 1.42, 1.50, 1.58, 1.70):
    w = [[np.ptp(q[k, 0]) * 100, np.ptp(q[k, 1]) * 100] for q in (old, new) for k in [(np.abs(q[:, 2] - z) < .005) & (np.abs(q[:, 0]) < .31)]]
    print("[CMP] z %.2f  width %.1f -> %.1f cm   depth %.1f -> %.1f cm" % (z, w[0][0], w[1][0], w[0][1], w[1][1]))
