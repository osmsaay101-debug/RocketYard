"""
G-281: SM_Nature_SiloMouth, the rock round the tunnel's end in the rocket's shaft. The front of SM_Cave_SecretPassage stood there as a flat pale board with
edges as thin as paper; this grows out of the shaft's own wall, covers it, and lines the last two metres of the tunnel.

  blender --background --factory-startup --python Tools/Blender/build_silo_mouth_g281.py

The solid and its triangles are made as in build_mine_mouth_g261.py: metres on Unreal's axes, zero is the zero of the level, no UVs needed (the volcano's
material lies by world position). Then: Tools/UE5/place_silo_g281.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mine_mouth_g261 as rock  # noqa: E402
from build_mine_mouth_g261 import at, blur, bpy, crags, load, noise, np, soften, step, surface, tree, Vector  # noqa: E402

NAME = "SM_Nature_SiloMouth"
MX, FLOOR, FRONT = -18.6, 1.2, 92.35                                                # middle of the tunnel's end, its floor, where the old front stands (y)
ARCH = [(-1.30, 0.03), (1.30, 0.03), (1.44, 1.3), (1.20, 2.40), (0.55, 2.98), (-0.50, 3.05), (-1.15, 2.45), (-1.42, 1.3)]   # build_secret_passage_g49.py
BOX = ((-28.5, -8.0), (86.0, 95.5), (0.6, 15.0))
LINING = 2.35                                                                       # metres into the tunnel
LODS = (11000, 3000, 900)
CELL = rock.CELL


def outside(x, z):
    """distance from the arch, below zero inside; the floor does not count"""
    pts = [(a + MX, b + FLOOR if b > 0.1 else FLOOR - 3) for a, b in ARCH]
    d = np.full(np.broadcast(x, z).shape, -99.0)
    for (xa, za), (xb, zb) in zip(pts, pts[1:] + pts[:1]):
        n = math.hypot(xb - xa, zb - za)
        d = np.maximum(d, ((x - xa) * (zb - za) - (z - za) * (xb - xa)) / n)
    return d


def shell(board, ground, axes):
    """How far each point of the grid lies outside the tunnel's own rock (below zero: in the way). The tunnel is crooked, ARCH alone misses it by up to a hand"""
    turn, ys = np.linspace(-math.pi, math.pi, 145), axes[1]
    cx, cz = MX, FLOOR + 1.5
    far = np.full((len(turn), len(ys)), np.nan)
    for i, a in enumerate(turn):
        for j, y in enumerate(ys):
            hit = board.ray_cast(Vector((cx, min(y, FRONT - 0.12), cz)), Vector((math.cos(a), 0, math.sin(a))), 4.0)
            if hit[0]:
                far[i, j] = hit[3]
    # the island's own ground hangs a little below the tunnel's ceiling, a sheet across the way at y 90.57: the lining goes under that too
    for i, a in enumerate(turn):
        for rho in np.arange(0.9, 2.2, 0.03) if math.sin(a) > 0.2 else ():
            hit = ground.ray_cast(Vector((cx + rho * math.cos(a), 91.2, cz + rho * math.sin(a))), Vector((0, -1, 0)), 1.0)
            if hit[0]:
                far[i] = np.fmin(far[i], rho + np.maximum(0, np.abs(ys - hit[0].y) - 0.2) * 0.6)
                break
    x, z = np.meshgrid(axes[0], axes[2], indexing="ij")
    a, rho = np.arctan2(z - cz, x - cx), np.hypot(x - cx, z - cz)
    plain = outside(x, z)
    out = np.empty((len(axes[0]), len(ys), len(axes[2])))
    low = step(FLOOR + 0.2, FLOOR + 0.9, z)
    for j in range(len(ys)):
        ok = ~np.isnan(far[:, j])
        real = rho - np.interp(a, turn[ok], far[ok, j]) if ok.sum() > 40 else plain
        out[:, j, :] = plain * (1 - low) + real * low
        if j % 4 == 0:
            print("[SILO] tunnel at y %.2f: %d of %d rays, differs from ARCH by %.2f..%.2f near the wall" % (ys[j], ok.sum(), len(turn), *np.percentile((real - plain)[(abs(plain) < 0.3) & (low > 0.9)], (2, 98))))
    return out


def main():
    shaft = tree(load("Nature/SM_Nature_Volcano.fbx"), load("Nature/SM_MainIsland_V2.fbx"))
    board = tree(load("Mine/SM_Cave_SecretPassage.fbx", (-18.0, 80.35, 1.2), -90))
    axes = [np.arange(a, b, CELL) for a, b in BOX]
    x, z = np.meshgrid(axes[0], axes[2], indexing="ij")
    wall, old = np.full(x.shape, 86.0), np.full(x.shape, -99.0)
    for i, a in enumerate(axes[0]):
        for j, b in enumerate(axes[2]):
            for field, t in ((wall, shaft), (old, board)):
                hit = t.ray_cast(Vector((a, 97.0, max(b, FLOOR + 0.25))), Vector((0, -1, 0)), 12.0)
                if hit[0]:
                    field[i, j] = hit[0].y
    flat, s = np.zeros_like(x), np.abs(x - MX - 0.6)
    arch = outside(x, z)
    print("[SILO] wall y %.1f..%.1f, old front y %.1f, x %.1f..%.1f, up to z %.1f" % (wall.min(), wall.max(), old.max(), x[old > 91].min(), x[old > 91].max(), z[old > 91].max()))
    # the face: over the old front it stands before it, further out it sinks into the shaft's wall
    big = noise((x, z, flat), (4.5, 3.6, 1.0), 6)
    reach = np.maximum((s + 0.7 * big - 4.8) / 3.6, (z + 0.9 * big - 9.4) / 3.2)
    c = step(1.0, 0.0, reach)
    q = (x + 0.5 * noise((x, z, flat), 2.5, 7), z + 0.5 * noise((x, z, flat), 2.5, 8), flat)
    t = z / 1.7 + 0.35 * big + 0.02 * (x - MX)
    beds = step(0.55, 0.95, t - np.floor(t)) - (t - np.floor(t)) + 0.2                 # beds of old lava, as on the volcano
    broken = 0.30 * big + 0.55 * crags(q, (2.2, 1.6, 9.0), 13, 1.3) + 0.26 * crags(q, (0.95, 0.65, 9.0), 27, 1.3) + 0.35 * beds
    broken = np.clip(soften(broken), -0.45, 0.75) * step(0.0, 0.9, arch)
    brow = 0.35 * step(1.6, 0.2, arch) * step(FLOOR + 1.6, FLOOR + 3.4, z)              # it hangs a little over the way
    face = soften(wall) * (1 - c) + (FRONT + 0.55 + brow + broken) * c - 0.9 * (1 - c) ** 2 + 0.4 * broken * (1 - c)
    face = np.maximum(face, np.where((old > 91) & (arch > -0.3), old + 0.14, -99.0))
    X, Y, Z = np.meshgrid(*axes, indexing="ij")
    d = (Y - face[:, None, :]) * 0.85
    # it stands a hand before the tunnel's rock, runs back into it at its inner end, and opens only in front of the old board
    deep = FRONT - LINING
    flare = 0.60 * step(FRONT + 0.2, FRONT + 1.3, Y) - 0.17 + 0.32 * step(deep + 0.45, deep + 0.05, Y) + 0.05 * noise((X, Y, Z), 0.9, 41) * step(deep + 0.5, FRONT, Y)
    way = flare - shell(board, shaft, axes)
    inner = way > d - 0.03
    d = np.maximum(d, way)

    pts, quads = surface(axes, d)
    m = pts[quads].mean(1)
    back = at(np.repeat(wall[:, None, :], len(axes[1]), 1), axes, m)                    # the shaft's wall there
    w = at(inner.astype(float), axes, m) > 0.5
    hidden = (m[:, 2] < FLOOR - 0.25) | (m[:, 1] < back - 0.7) & ~w | w & (m[:, 1] < FRONT - LINING) | (m[:, 1] < BOX[1][0] + 0.3)
    quads = quads[~hidden]
    used = np.unique(quads)
    index = np.full(len(pts), -1)
    index[used] = np.arange(len(used))
    me = bpy.data.meshes.new("raw")
    me.from_pydata((pts[used] * [1, -1, 1]).tolist(), [], index[quads][:, ::-1].tolist())
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    left, pieces = set(bm.verts), []
    while left:
        todo, piece = [left.pop()], []
        while todo:
            v = todo.pop()
            piece.append(v)
            for e in v.link_edges:
                o = e.other_vert(v)
                if o in left:
                    left.discard(o)
                    todo.append(o)
        pieces.append(piece)
    pieces.sort(key=len)
    print("[SILO] pieces", [len(p) for p in pieces][-5:])
    bmesh.ops.delete(bm, geom=[v for p in pieces[:-1] for v in p], context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    grad = [np.gradient(d, CELL, axis=k) for k in range(3)]
    full = blur((d < 0).astype(float), 4)
    for lod, count in enumerate(LODS):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        ob = bpy.data.objects.new(NAME, me.copy())
        bpy.context.scene.collection.objects.link(ob)
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio = min(1.0, count / len(me.polygons))
        ob.data = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        k = ob.data
        k.name = NAME
        v = np.array([p.co[:] for p in k.vertices]) * [1, -1, 1]
        n = np.stack([at(g, axes, v) for g in grad], 1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        hollow = np.clip(0.76 - (at(full, axes, v) - 0.47) * 1.6, 0.0, 1.0)              # 0 in a cleft, 1 on an edge
        k.materials.clear()
        k.materials.append(bpy.data.materials.get(rock.SLOT) or bpy.data.materials.new(rock.SLOT))
        k.polygons.foreach_set("use_smooth", np.ones(len(k.polygons), bool))
        idx = np.empty(len(k.loops), int)
        k.loops.foreach_get("vertex_index", idx)
        uv = k.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", (v[idx][:, [0, 2]] / 4.0).astype(np.float32).ravel())
        rgba = np.ones((len(idx), 4), np.float32)
        rgba[:, 0] = hollow[idx]
        k.color_attributes.new("Col", "BYTE_COLOR", "CORNER").data.foreach_set("color", rgba.ravel())
        k.normals_split_custom_set((n[idx] * [1, -1, 1]).tolist())
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        path = os.path.join(rock.OUT, NAME + ".fbx") if lod == 0 else os.path.join(rock.OUT, "LOD", "%s_LOD%d.fbx" % (NAME, lod))
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                                 colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        print("[SILO] LOD %d: %d tris, %s .. %s, hollow mean %.2f" % (lod, len(k.polygons), v.min(0).round(2), v.max(0).round(2), hollow.mean()))


main()
