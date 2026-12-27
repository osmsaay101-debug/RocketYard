"""
G-224: the inside of a pocket, for the search at the X-ray (AXRaySearch).

  blender --background --factory-startup --python Tools/Blender/build_pocket_g224.py -- [--tex=1024]

SM_PocketInside  a cloth bag round its origin, where the eye is; +X to the outer cloth. The goods lie in a plane 34 cm ahead, 40 x 25 cm of it.
                 The game lights it (M_PocketCloth: the detector's lamp shines through). Baked sheet T_PocketInside.
SM_GoodsWrap     a cloth tied up at two corners that holds several goods: about 1 cm in radius, the game makes it as big as the bundle. T_GoodsWrap
Built several times as big, for the cloth of the kit has the weave of furniture.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from dorm_detail_kit import Asset, shoot, style

TEXS = next((int(x[6:]) for x in sys.argv if x.startswith("--tex=")), 1024)


def styles():
    style("lining", like="cloth_canvas", a="#B7A684", b="#97876A", under="#D3C6A8", wear=.30, rough=.95, bump=.35)
    style("hem", like="cloth_canvas", a="#8F7E5F", b="#75664B", under="#B4A587", wear=.45, rough=.95, bump=.35)
    style("thread", like="rope", a="#D8CDB0", b="#B7AA8A", under="#E8DFC8", wear=.1, rough=.95, bump=.2)
    style("wrap", like="cloth_canvas", a="#8E3B30", b="#6F2D26", under="#B4675A", wear=.35, rough=.95, bump=.35)


def ship(ob, k, name):
    """Back to its real size and out"""
    me = ob.data
    for v in me.vertices:
        v.co /= k
    fbx = os.path.join(kit.OUT, name + ".fbx")
    if os.path.exists(fbx):
        os.remove(fbx)
    ob.location = (0, 0, 0)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    co = [v.co for v in me.vertices]
    print("[G224] %s %d tris, cm %s..%s" % (name, sum(len(p.vertices) - 2 for p in me.polygons), [round(100 * min(c[j] for c in co), 2) for j in range(3)], [round(100 * max(c[j] for c in co), 2) for j in range(3)]))


def bag(y, z):
    """The outer cloth: how far ahead (cm) it is at a place across; it comes back to the eye at the sides, below and above"""
    u, v = y / 31.0, z / 20.0
    r = (abs(u) ** 3.2 + abs(v) ** 3.2) ** (1 / 3.2)
    x = 41.0 - 3.0 * r * r
    # folds: long ones from the lower corners, small ones along the seam at the bottom, soft waves everywhere
    for cy, cz, a, w, h in ((-30, -20, .62, 5.2, 1.5), (30, -20, 2.52, 5.6, 1.4), (-31, 12, -.35, 6.0, .9), (31, 14, 3.45, 6.4, .9), (4, -21, 1.35, 4.2, .9), (-12, -21, 1.75, 4.0, .8)):
        dy, dz = y - cy, z - cz
        along, off = dy * math.cos(a) + dz * math.sin(a), -dy * math.sin(a) + dz * math.cos(a)
        fade = max(0.0, 1.0 - along / 40.0) if along > -4 else 0.0
        x -= h * fade * math.exp(-(off / (1.0 + .10 * max(along, 0))) ** 2 / (w * .35))
    x += .35 * math.sin(y * .33 + 1.3 * math.sin(z * .21)) + .25 * math.sin(z * .45 + y * .12)
    x -= .55 * math.exp(-((z + 19) / 2.6) ** 2) * math.sin(y * 1.15)
    return x


def pocket():
    k = 6.0
    a = Asset("SM_PocketInside", seed=224)
    styles()
    cm = .01 * k
    t = bmesh.new()
    # rings from the middle of the outer cloth to its rim, round the corner and back past the eye
    n, rows = 96, []
    outer = [i / 22 for i in range(1, 23)]
    centre = t.verts.new(Vector((bag(0, 0), 0, 0)) * cm)

    def rim(w, r):
        c, s = math.cos(w), math.sin(w)
        q = (abs(c) ** 3.2 + abs(s) ** 3.2) ** (-1 / 3.2)
        return 31.0 * c * q * r, 20.0 * s * q * r

    for r in outer:
        row = []
        for i in range(n):
            y, z = rim(2 * math.pi * i / n, r)
            row.append(t.verts.new(Vector((bag(y, z), y, z)) * cm))
        rows.append(row)
    for j in range(1, 15):
        f = j / 14
        row = []
        for i in range(n):
            w = 2 * math.pi * i / n
            y, z = rim(w, 1.0)
            grow = 1.0 + .10 * math.sin(min(f * 2.2, 1.0) * math.pi / 2) - .55 * max(0.0, f - .55) / .45
            crease = .020 * math.sin(i * .55 + 2.0 * f) * math.sin(math.pi * f) + .012 * math.sin(i * 1.27 + 5 * f)
            row.append(t.verts.new(Vector((bag(y, z) - 58.0 * f, y * (grow + crease), z * (grow + crease))) * cm))
        rows.append(row)
    for i in range(n):
        t.faces.new((centre, rows[0][i], rows[0][(i + 1) % n])).smooth = True
    for A, B in zip(rows, rows[1:]):
        for i in range(n):
            t.faces.new((A[i], B[i], B[(i + 1) % n], A[(i + 1) % n])).smooth = True
    t.faces.new(rows[-1])
    a.add(t, "lining")

    def on(y, z, off=.35):
        return Vector((bag(y, z) - off, y, z)) * cm

    # the seam that goes round, a turned-in edge with stitches; a patch sewn on inside
    path = [on(*rim(2 * math.pi * i / 72, .955), off=.15) for i in range(72)]
    a.tube(path, .75 * cm, "hem", segs=8, closed=True)
    for i in range(110):
        w = 2 * math.pi * i / 110
        p, q = on(*rim(w, .895), off=.18), on(*rim(w + .030, .895), off=.18)
        a.tube([p, (p + q) / 2 - Vector((.22 * cm, 0, 0)), q], .17 * cm, "thread", segs=5)
    cy, cz, hw, hh = 13.0, -5.0, 6.2, 5.0
    t, g = bmesh.new(), []
    for i in range(13):
        row = []
        for j in range(11):
            y, z = cy + hw * (i / 6 - 1) + .25 * math.sin(j * 1.1), cz + hh * (j / 5 - 1) + .25 * math.sin(i * .9)
            edge = max(abs(i / 6 - 1), abs(j / 5 - 1)) > .99
            row.append(t.verts.new(on(y, z, off=.02 if edge else .32)))
        g.append(row)
    for i in range(12):
        for j in range(10):
            t.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1])).smooth = True
    a.add(t, "hem")
    for s in (-1, 1):
        for i in range(7):
            y = cy + hw * .84 * (i / 3 - 1)
            a.tube([on(y - .55, cz + s * hh * .82, .4), on(y, cz + s * hh * .82, .62), on(y + .55, cz + s * hh * .82, .4)], .16 * cm, "thread", segs=5)
        for i in range(6):
            z = cz + hh * .80 * (i / 2.5 - 1)
            a.tube([on(cy + s * hw * .86, z - .5, .4), on(cy + s * hw * .86, z, .62), on(cy + s * hw * .86, z + .5, .4)], .16 * cm, "thread", segs=5)
    ob = a.finish(tex=TEXS, preview=False)
    # one looks at it from inside
    b = bmesh.new()
    b.from_mesh(ob.data)
    big = [f for f in b.faces if len(f.verts) > 3 and (f.calc_center_median().x < .30 * k or f.calc_area() > (1.2 * cm) ** 2)] + [f for f in b.faces if f.calc_center_median().yz.length < .02 * k]
    big = list(set(big))
    wrong = [f for f in big if f.normal.dot(f.calc_center_median()) > 0]
    print("[G224] turned", len(wrong), "of", len(big), [m and m.name for m in ob.data.materials])
    if wrong:
        bmesh.ops.reverse_faces(b, faces=wrong)
    b.to_mesh(ob.data)
    b.free()
    ship(ob, k, "SM_PocketInside")


def wrap():
    k = 60.0                                                                              # 1 cm in the game: 0.6 m here
    a = Asset("SM_GoodsWrap", seed=225)
    styles()
    cm = .01 * k
    t, rows, n = bmesh.new(), [], 40
    for j in range(13):
        f = j / 12
        row = []
        for i in range(n):
            w = 2 * math.pi * i / n
            down = math.radians(-90 + 118 * f)
            r = 1.02 * math.cos(down) * (1 + .05 * f * math.sin(5 * w + 1) + .035 * f * math.sin(9 * w))
            z = .80 * math.sin(down) + .10 * f ** 3 * math.sin(4 * w + .8) + .28 * f ** 5 * abs(math.cos(w - math.pi / 2)) ** 6
            row.append(t.verts.new(Vector((r * math.cos(w) * .86, r * math.sin(w), z - .10)) * cm))
        rows.append(row)
    for A, B in zip(rows[1:], rows[2:]):
        for i in range(n):
            t.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i])).smooth = True
    t.faces.new(rows[1])
    for v in rows[0]:
        t.verts.remove(v)
    a.add(t, "wrap")
    top = [Vector((x, y, z)) * cm for x, y, z in ((r * math.cos(w) * .84, r * math.sin(w), .26 + .10 * math.sin(4 * w + .8) + .26 * abs(math.cos(w - math.pi / 2)) ** 6) for w, r in ((2 * math.pi * i / 40, .93 + .04 * math.sin(5 * 2 * math.pi * i / 40 + 1)) for i in range(40)))]
    a.tube(top, .055 * cm, "wrap", segs=6, closed=True)
    for s in (-1, 1):                                                                     # the ears of the knots
        for q in (-1, 1):
            a.sphere(.15 * cm, Vector((.06 * q, s * 1.02, .60)) * cm, "wrap", scale=(.55, 1.5, .8), rot=(s * (.5 + .5 * q), .4 * q, 0), u=12, v=8)
        a.sphere(.13 * cm, Vector((0, s * .93, .50)) * cm, "wrap", u=12, v=8)
    ship(a.finish(tex=512, preview=False), k, "SM_GoodsWrap")


pocket()
wrap()
