"""
G-83: what the soil vacuum's pull looks like: the air in front of its mouth and the lumps that fly in.

  SM_SoilVacuum_Air    open funnel along +X: at x 0 the mouth (26 x 9 cm), at x 100 a circle of radius 30; two shells, one in the other
                       U once around, V 0 at the mouth .. 1 at the wall; vertex colour R = 1 on the inner shell
  SM_SoilVacuum_Clod   a lump of earth, about 4 cm; vertex colour R = 0 in its dents .. 1 on its bumps
  T_SoilVacuum_Air     tiles both ways, V along the stream: R streaks of air, G billows of dust, B grains

  blender --background --factory-startup --python Tools/Blender/build_soil_vacuum_fx_g83.py

Files go to SourceArt/Art/Tools/SoilVacuum/FX; Tools/UE5/build_soil_vacuum_fx_g83.py takes them in and makes the materials. Lengths in cm.
"""
import math
import os
import struct
import zlib

import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "SourceArt", "Art", "Tools", "SoilVacuum", "FX")
os.makedirs(OUT, exist_ok=True)
N, TAU = 512, 2 * math.pi


# -- texture -----------------------------------------------------------------------------------------------------------
def png(name, a):
    a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w, _ = a.shape
    raw = b"".join(b"\0" + a[y].tobytes() for y in range(h))
    part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(os.path.join(OUT, name + ".png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))


def tile(seed, fu, fv):
    """noise that tiles, about fu bumps across and fv along; middle 0, spread 1"""
    r = np.random.default_rng(seed).normal(size=(N, N))
    k = np.fft.fftfreq(N) * N
    f = np.fft.ifft2(np.fft.fft2(r) * np.exp(-(k[None, :] / fu) ** 2 - (k[:, None] / fv) ** 2)).real
    return (f - f.mean()) / f.std()


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grains(seed, count):
    """round grains, drawn a little long by their speed"""
    rng, a = np.random.default_rng(seed), np.zeros((N, N))
    y, x = np.mgrid[0:N, 0:N]
    for _ in range(count):
        u, v, r = rng.random() * N, rng.random() * N, 1.6 + 3.4 * rng.random() ** 2.5
        dx, dy = (x - u + N / 2) % N - N / 2, (y - v + N / 2) % N - N / 2
        a = np.maximum(a, step(1 - np.sqrt((dx / r) ** 2 + (dy / (r * rng.uniform(1.5, 2.6))) ** 2), 0.0, 0.55) * rng.uniform(0.55, 1.0))
    return a


def texture():
    streak = 0.75 * tile(1, 34, 2.2) + 0.45 * tile(2, 80, 4.0) + 0.45 * tile(3, 9, 1.6)
    billow = 0.85 * tile(4, 7, 4.5) + 0.45 * tile(5, 17, 11) + 0.25 * tile(6, 42, 26)
    png("T_SoilVacuum_Air", np.stack([step(streak, -0.6, 2.4), 0.5 + 0.21 * billow, grains(7, 420)], -1))


# -- meshes ------------------------------------------------------------------------------------------------------------
def save(name, pts, faces, uvs, cols, smooth_under=180.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([[c / 100 for c in p] for p in pts], [], faces)
    uv, col = me.uv_layers.new(name="UVMap"), me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    for i, (t, c) in enumerate(zip(uvs, cols)):
        uv.data[i].uv = (t[0], 1 - t[1])                                                   # Unreal counts V from the top
        col.data[i].color = (*c, 1.0)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(smooth_under))
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.get("fx") or bpy.data.materials.new("fx"))
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    ob.modifiers.new("t", "TRIANGULATE").keep_custom_normals = True
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR")
    a = np.array(pts)
    print("VV", name, "tris", sum(len(f) - 2 for f in faces), "from", np.round(a.min(0), 2), "to", np.round(a.max(0), 2))


def air():
    pts, faces, uvs, cols = [], [], [], []
    round_, rings = 20, (0.0, 0.10, 0.26, 0.48, 0.74, 1.0)
    for shell, (size, first) in enumerate(((1.0, 0.0), (0.60, 0.0))):
        base = len(pts)
        for s in rings:
            for i in range(round_ + 1):                                                    # the last one lies on the first: U runs 0 .. 1
                a, k = TAU * i / round_, s ** 1.12                                         # the funnel opens a little like a trumpet
                pts.append((100 * s, size * math.cos(a) * (13 + 17 * k), size * math.sin(a) * (4.5 + 25.5 * k)))
        for r in range(len(rings) - 1):
            for i in range(round_):
                q = [(r, i), (r + 1, i), (r + 1, i + 1), (r, i + 1)]
                faces.append([base + a * (round_ + 1) + b for a, b in q])
                uvs += [(b / round_, rings[a]) for a, b in q]
                cols += [(float(shell), 0.0, 0.0)] * 4
    save("SM_SoilVacuum_Air", pts, faces, uvs, cols)


def clod():
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0)
    me = bpy.context.object.data
    pts, dent = [], []
    for v in me.vertices:
        d = v.co.normalized()
        big, small = noise.noise(d * 1.15 + Vector((3.1, 7.7, 1.9))), noise.noise(d * 2.9 + Vector((11.0, 2.0, 5.0)))
        r = 1.0 + 0.55 * big + 0.42 * small
        for n, cut in (((0.6, -0.5, 0.62), 0.80), ((-0.75, 0.3, 0.2), 0.84), ((0.1, 0.4, -0.9), 0.78)):     # broken faces
            c = d.dot(Vector(n).normalized())
            if c > 0:
                r = min(r, cut / c)
        pts.append(d * r)
        dent.append(small + 0.6 * big)
    a = np.array([tuple(p) for p in pts]) * (1.12, 0.94, 0.84)
    a = (a - (a.max(0) + a.min(0)) / 2) * 4.2 / (a.max(0) - a.min(0)).max()
    dent = np.interp(dent, (np.percentile(dent, 8), np.percentile(dent, 85)), (0, 1))
    faces, uvs, cols = [tuple(p.vertices) for p in me.polygons], [], []
    for f in faces:                                                                        # box mapping: one tile of the soil picture = 12 cm
        n = np.cross(a[f[1]] - a[f[0]], a[f[2]] - a[f[0]])
        k = int(np.abs(n).argmax())
        for i in f:
            uvs.append(tuple(np.delete(a[i], k) / 12 + (0.17 * k, 0.41 * k)))
            cols.append((float(dent[i]), 0.0, 0.0))
    bpy.data.objects.remove(bpy.context.object)
    save("SM_SoilVacuum_Clod", a.tolist(), faces, uvs, cols, 38.0)


texture()
air()
clod()
