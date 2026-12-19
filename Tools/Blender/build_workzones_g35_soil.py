"""
G-35, the ploughed field of the farm.

  blender.exe --background --factory-startup --python build_workzones_g35_soil.py -- [Tile] [Field] [tex=512]

  Tile   T_Farm_Soil_{BC,N,ORM}: 3.6 m square, four furrows (one every 0.9 m in v, crest in the middle of each, v = k/4 is a valley),
         running along u. Clods, stones, stubble and straw are real pieces baked onto a plane; the picture repeats both ways.
  Field  SM_Farm_OrganicSoilField: furrows along Unreal's x that follow the ground (SOIL file), in world coordinates, no collision.
         Every furrow takes one of the four rows of the picture and starts somewhere else, so nothing repeats in a grid.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workzones_g35_kit import *

SOIL = os.path.join(FARM, "farm_soil_layout.json")  # ground heights every 0.5 m and the cells of the old field
W, PITCH = 3.6, 0.9

style("earth", kind="plain", a="#5B4834", b="#3C2F22", under="#7A6348", wear=0.0, rough=0.97, bump=0.0, dust=0.0, streaks=0.0, grime=0.5)
style("clod", like="earth", a="#6A5139", b="#46341F")
style("clod_dry", like="earth", a="#83694C", b="#5E4830")
style("pebble", kind="plain", a="#8B8375", b="#645D52", under="#A59D8E", wear=0.2, rough=0.9, bump=0.2, dust=0.0, streaks=0.0)
style("stubble", like="straw", a="#B89C5E", b="#8A7040")
style("sprout", kind="plain", a="#5F7A35", b="#445C28", under="#7F9A4C", wear=0.0, rough=0.8, bump=0.1, dust=0.0, streaks=0.0)


def wrapped(f):
    """Noise that repeats every W in x and y: points on two circles in four dimensions are not at hand, so four copies are blended."""
    def g(x, y):
        u, v = (x / W) % 1.0, (y / W) % 1.0
        X, Y = u * W, v * W
        return (f(X, Y) * (1 - u) + f(X - W, Y) * u) * (1 - v) + (f(X, Y - W) * (1 - u) + f(X - W, Y - W) * u) * v
    return g


def Tile(tex):
    a = Zone("SM_SoilTile", 41, FARM)
    n = 220
    crumb = wrapped(lambda x, y: 0.020 * noise.noise((x * 9, y * 9, 1)) + 0.016 * noise.noise((x * 24, y * 24, 5)) + 0.010 * noise.noise((x * 60, y * 60, 9)))
    crack = wrapped(lambda x, y: noise.voronoi((x * 5.5, y * 5.5, 2))[0][0])

    def ground(u, v):
        x, y = u * W * 1.1 - 0.05 * W, v * W * 1.1 - 0.05 * W
        valley = 0.5 + 0.5 * math.cos(2 * PI * y / PITCH)
        return x, y, crumb(x, y) * (1.0 - 0.45 * valley) + 0.010 * crack(x, y)
    t = bmesh.new()
    g = [[t.verts.new(ground(i / n, j / n)) for i in range(n + 1)] for j in range(n + 1)]
    for j in range(n):
        for i in range(n):
            t.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])).smooth = True
    with a.raw_normals():
        a.add(t, "earth")

    def spots(x, y, r):  # the copies that make the picture repeat
        for dx in (-W, 0, W):
            for dy in (-W, 0, W):
                if -0.15 - r < x + dx < W + 0.15 + r and -0.15 - r < y + dy < W + 0.15 + r:
                    yield dx, dy

    def scatter(num, r0, r1, mat, where, flat=0.65, sink=0.3, sub=1):
        for _ in range(num):
            x, y = a.u(0, W), a.u(0, W)
            c = 0.5 - 0.5 * math.cos(2 * PI * y / PITCH)  # 1 on the crest
            if a.rng.random() > where(c):
                continue
            r = r0 + (r1 - r0) * a.rng.random() ** 2.2
            sd, rz, sc = a.u(0, 99), a.u(0, 6.28), (a.u(0.8, 1.35), a.u(0.7, 1.1), flat * a.u(0.8, 1.2))
            for dx, dy in spots(x, y, r):
                t = bmesh.new()
                bmesh.ops.create_icosphere(t, subdivisions=sub + 1, radius=r)
                for v in t.verts:
                    v.co *= 1 + 0.60 * noise.noise(v.co / r * 1.3 + Vector((sd, 0, 0))) + 0.34 * noise.noise(v.co / r * 2.8 + Vector((sd, 5, 0)))
                    v.co = Vector((v.co.x * sc[0], v.co.y * sc[1], v.co.z * sc[2]))
                a.add(t, mat, (x + dx, y + dy, r * flat * (1 - 2 * sink) * 0.5 + 0.004), (0, 0, rz), smooth=True)
    scatter(620, 0.016, 0.058, "clod", lambda c: 0.35 + 0.65 * c, sub=2)
    scatter(330, 0.012, 0.042, "clod_dry", lambda c: 0.2 + 0.8 * c, sub=2)
    scatter(2600, 0.007, 0.018, "clod", lambda c: 0.75, sub=0)
    scatter(1200, 0.006, 0.015, "clod_dry", lambda c: 0.75, sub=0)
    scatter(60, 0.012, 0.032, "pebble", lambda c: 0.8, flat=0.6)

    def strips(num, L0, L1, w, mat, where, up=0.0):
        S = []
        for _ in range(num):
            x, y = a.u(0, W), a.u(0, W)
            if a.rng.random() > where(0.5 - 0.5 * math.cos(2 * PI * y / PITCH)):
                continue
            g, L, b, h = a.u(0, 6.28), a.u(L0, L1), a.u(-0.5, 0.5), a.u(0.018, 0.04)
            P = [Vector((x, y, h)), Vector((x + 0.5 * L * math.cos(g), y + 0.5 * L * math.sin(g), h + up + a.u(0, 0.012))), Vector((x + L * math.cos(g + b * 0.5), y + L * math.sin(g + b * 0.5), h * 0.8 + 2 * up))]
            for dx, dy in spots(x, y, L):
                S.append([p + Vector((dx, dy, 0)) for p in P])
        t, co = bmesh.new(), {}
        for P in S:
            d = (P[2] - P[0]).normalized()
            s = Vector((-d.y, d.x, 0)) * w * a.u(0.6, 1.3) * 0.5
            A = [(t.verts.new(p - s), t.verts.new(p + s + Vector((0, 0, 0.002)))) for p in P]
            sd = a.u(0, 9)
            for k, (p, q) in enumerate(A):
                co[p], co[q] = (sd + k * 0.1, 0, sd), (sd + k * 0.1, w, sd)
            for (p, q), (r, s_) in zip(A, A[1:]):
                t.faces.new((p, r, s_, q))
        with a.raw_normals():
            a.add(t, mat, pc=lambda v: co[v])
    strips(380, 0.05, 0.20, 0.006, "stubble", lambda c: 0.95 - 0.6 * c)
    strips(60, 0.10, 0.26, 0.014, "stubble", lambda c: 0.8 - 0.3 * c)  # dry corn leaves
    strips(46, 0.05, 0.10, 0.010, "sprout", lambda c: 0.5 + 0.5 * c, up=0.02)

    # high-poly -> plane
    import numpy as np
    sc = bpy.context.scene
    me = bpy.data.meshes.new("high")
    a.bm.to_mesh(me)
    hi = bpy.data.objects.new("high", me)
    sc.collection.objects.link(hi)
    for m in a.mats:
        me.materials.append(kit._material(m))
    bpy.ops.mesh.primitive_plane_add(size=W, location=(W / 2, W / 2, 0))
    lo = bpy.context.object
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples = 16
    r = sc.render.bake
    r.use_selected_to_active, r.cage_extrusion, r.max_ray_distance, r.margin = True, 0.30, 0.6, 0
    tm = bpy.data.materials.new("t")
    tm.use_nodes = True
    lo.data.materials.append(tm)
    hi.select_set(True)
    lo.select_set(True)
    bpy.context.view_layer.objects.active = lo

    def bake(kind, socket=None):
        im = bpy.data.images.new("b", tex, tex)
        im.colorspace_settings.name = "sRGB" if socket == "Base Color" else "Non-Color"
        node = tm.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = im
        tm.node_tree.nodes.active = node
        undo = []
        if socket:
            for m in me.materials:
                nt = m.node_tree
                bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
                out = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL")
                em = nt.nodes.new("ShaderNodeEmission")
                s = bs.inputs[socket]
                if s.is_linked:
                    nt.links.new(s.links[0].from_socket, em.inputs[0])
                nt.links.new(em.outputs[0], out.inputs[0])
                undo.append((nt, em, bs, out))
        if kind == "NORMAL":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", normal_r="POS_X", normal_g="NEG_Y", normal_b="POS_Z", use_selected_to_active=True, cage_extrusion=0.30, max_ray_distance=0.6)
        else:
            bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.30, max_ray_distance=0.6)
        for nt, em, bs, out in undo:
            nt.nodes.remove(em)
            nt.links.new(bs.outputs[0], out.inputs[0])
        x = np.empty(tex * tex * 4, np.float32)
        im.pixels.foreach_get(x)
        return x.reshape(tex, tex, 4)
    bc, rough, nrm, ao = bake("EMIT", "Base Color"), bake("EMIT", "Roughness"), bake("NORMAL"), bake("AO")
    v = (np.arange(tex) + 0.5) / tex
    valley = (0.5 + 0.5 * np.cos(2 * np.pi * v * W / PITCH))[:, None]  # damp and dark at the bottom
    bc[:, :, :3] *= (0.74 + 0.5 * ao[:, :, :1]) * (1.0 - 0.30 * valley[:, :, None] ** 1.5)
    grey = bc[:, :, :3] @ np.array([0.3, 0.6, 0.1], np.float32)
    bc[:, :, :3] = (bc[:, :, :3] * 0.70 + grey[:, :, None] * 0.30) * 1.06  # the sun of the island is warm: less red in the picture
    orm = np.ones_like(bc)
    orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = ao[:, :, 0], np.clip(rough[:, :, 0] - 0.10 * valley, 0, 1), 0.0
    for k, x, cs in (("BC", bc, "sRGB"), ("N", nrm, "Non-Color"), ("ORM", orm, "Non-Color")):
        im = bpy.data.images.new("T_Farm_Soil_" + k, tex, tex)
        im.colorspace_settings.name = cs
        x[:, :, 3] = 1.0
        im.pixels.foreach_set(np.clip(x, 0, 1).ravel())
        im.filepath_raw = os.path.join(kit.TEX, "T_Farm_Soil_%s.png" % k)
        im.file_format = "PNG"
        im.save()
    print("[KIT] soil tile: %d high faces, mean colour %s" % (len(me.polygons), [round(float(c), 3) for c in bc[:, :, :3].mean((0, 1))]))


def Field(tex):
    """Blender y = -Unreal y. Rows run along x, one every 0.9 m."""
    a = Zone("SM_Farm_OrganicSoilField", 42, FARM)
    S = json.load(open(SOIL))
    G, x0, y0, st = S["z"], S["x0"], S["y0"], S["step"]
    cells = {(int(i), int(j)) for i, j in S["cells"]}  # squares of 2 m, lower corner / 2, in Blender axes

    def gz(x, y):
        i, j = (x - x0) / st, (-y - y0) / st
        i, j = max(0.0, min(len(G) - 1.001, i)), max(0.0, min(len(G[0]) - 1.001, j))
        p, q = int(i), int(j)
        f, h = i - p, j - q
        v = [G[p][q], G[p + 1][q], G[p][q + 1], G[p + 1][q + 1]]
        if None in v:
            return None
        return v[0] * (1 - f) * (1 - h) + v[1] * f * (1 - h) + v[2] * (1 - f) * h + v[3] * f * h

    def inside(x, y):
        """About the distance to the edge of the field, in metres (negative outside)."""
        best = 9.0
        for k in range(12):
            g = 2 * PI * k / 12
            for r in (0.5, 1.0, 1.5):
                if (math.floor((x + r * math.cos(g)) / 2), math.floor((y + r * math.sin(g)) / 2)) not in cells:
                    best = min(best, r)
                    break
        return best - 0.5 if (math.floor(x / 2), math.floor(y / 2)) in cells else -1.0
    xs = [-94.0 + 0.8 * i for i in range(61)]
    ys = [88.0 + PITCH * j for j in range(58)]
    prof = [(0.0, 0.0), (0.22, 0.045), (0.40, 0.125), (0.60, 0.13), (0.78, 0.05), (1.0, 0.0)]  # across one furrow: place, height
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for yb in ys:
        row, start, ph = a.rng.randrange(4), a.rng.random(), a.u(0, 9)
        flip = a.rng.random() < 0.5
        grid = []
        for x in xs:
            col = []
            wob = 0.07 * noise.noise((x * 0.35, 0.0, 3.0))  # neighbours share the same sway, so the valleys meet
            for f, h in prof:
                y = yb + f * PITCH + wob
                z, e = gz(x, y), inside(x, y)
                if z is None:
                    col.append(None)
                    continue
                k = max(0.0, min(1.0, e / 0.8))
                hh = h * (0.82 + 0.5 * noise.noise((x * 0.6, ph, f))) * k + (0.022 if e > 0.15 else -0.06)
                col.append((bm.verts.new((x, y, z + hh)), (x / W + start, (row + (1 - f if flip else f)) / 4), e))
            grid.append(col)
        for A, B in zip(grid, grid[1:]):
            for j in range(len(prof) - 1):
                q = (A[j], B[j], B[j + 1], A[j + 1])
                if None in q or max(p[2] for p in q) < 0:
                    continue
                f = bm.faces.new([p[0] for p in q])
                f.smooth = True
                for l, p in zip(f.loops, q):
                    l[uvl].uv = p[1] if not flip else (-p[1][0], p[1][1])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # one smooth surface across the furrows: the valley points of neighbours get the same normal
    me = bpy.data.meshes.new(a.name)
    bm.to_mesh(me)
    bm.normal_update()
    acc = {}
    for v in bm.verts:
        k = (round(v.co.x, 3), round(v.co.y, 3))
        acc[k] = acc.get(k, Vector()) + v.normal
    nr = [acc[(round(v.co.x, 3), round(v.co.y, 3))].normalized() for v in bm.verts]
    bm.free()
    me.normals_split_custom_set_from_vertices(nr)
    a.bm.free()
    ob = bpy.data.objects.new(a.name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.new("M_Farm_SoilFurrow"))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    a.export(ob)
    P = [v.co for v in me.vertices]
    print("[KIT] %s: %d tris, size %s..%s, normals up %.2f" % (a.name, sum(len(p.vertices) - 2 for p in me.polygons), [round(min(p[i] for p in P), 2) for i in range(3)],
                                                             [round(max(p[i] for p in P), 2) for i in range(3)], min(n.z for n in nr)))
    m = me.materials[0]
    m.use_nodes = True
    bs = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    for k, s in (("BC", "Base Color"),):
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(kit.TEX, "T_Farm_Soil_%s.png" % k))
        m.node_tree.links.new(t.outputs[0], bs.inputs[s])
    bs.inputs["Roughness"].default_value = 0.95
    look("Farm_Soil_near", (-60, 105, 6.6), (-63, 110, 4.6), 24)
    look("Farm_Soil_far", (-44, 90, 16), (-66, 112, 4.5), 24)


if __name__ == "__main__":
    run(dict(Tile=(Tile, 2048), Field=(Field, 2048)))
