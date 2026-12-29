"""G-297: the stars, and the sea and the glowing rim of the earth that a passenger of the rocket sees.

  blender -b --factory-startup -P Tools/Blender/build_sky_g297.py

SourceArt/Art/MapOverhaul/Sky/SM_Sky_StarDome.fbx   small cards on a ball round the eye. UV0: the picture of the star, UV1: (how much of a cross, how bright),
                                                    colour: tint, alpha: when it twinkles
SourceArt/Art/VFX/Rocket/SM_RocketFarSea.fbx        flat as far as SeaFlat, then it falls like a ball
SourceArt/Art/VFX/Rocket/SM_RocketHaze.fbx          a band of a ball of 1 m round the eye: the air over the rim
"""
import math
import os
import random

import bpy
from mathutils import Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FLAT, BEND = 2250.0, 400000.0           # m; SeaFlat, SeaBend
MASK_FROM, REACH = 1400.0, 125000.0
DOME = 450.0                            # m
R = random.Random(297)


def mesh(name, verts, faces, uvs=(), colours=None, smooth=True):
    m = bpy.data.meshes.new(name)
    m.from_pydata(verts, [], faces)
    for i, uv in enumerate(uvs):
        layer = m.uv_layers.new(name="UV%d" % i)
        for loop in m.loops:
            layer.data[loop.index].uv = uv[loop.vertex_index]
    if colours:
        layer = m.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        for loop in m.loops:
            layer.data[loop.index].color_srgb = colours[loop.vertex_index]
    m.polygons.foreach_set("use_smooth", [smooth] * len(m.polygons))
    m.materials.append(bpy.data.materials.get("Sky") or bpy.data.materials.new("Sky"))
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def save(o, folder):
    out = os.path.join(ROOT, "SourceArt", "Art", *folder.split("/"))
    os.makedirs(out, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, o.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False, colors_type="LINEAR", add_leaf_bones=False)
    print("SKY", o.name, len(o.data.vertices), "verts", [round(x, 1) for x in o.dimensions])


# ---------------------------------------------------------------- stars
TINTS = [((0.70, 0.80, 1.00), 30), ((0.86, 0.92, 1.00), 34), ((1.00, 0.98, 0.93), 20), ((1.00, 0.88, 0.70), 11), ((1.00, 0.72, 0.52), 5)]
# how many, half the card in degrees, brightness, cross
SORTS = [(2300, (0.085, 0.12), (0.10, 0.30), 0.0), (900, (0.13, 0.19), (0.25, 0.55), 0.0), (260, (0.22, 0.34), (0.45, 0.80), 0.25), (46, (0.55, 0.95), (0.80, 1.0), 1.0)]
POLE = Vector((0.45, -0.62, 0.64)).normalized()      # the milky way goes round it


def place(band):
    while True:
        d = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized()
        if d.z < -0.36:
            continue
        off = d.dot(POLE)
        # clumps, so that they do not look sown
        clump = 0.5 + 0.5 * math.sin(d.x * 7.1 + 2.0 * math.sin(d.y * 5.3)) * math.sin(d.z * 6.7 + 1.7 * math.sin(d.x * 4.1))
        if R.random() < (math.exp(-(off / 0.13) ** 2) if band else 0.45 + 0.55 * clump):
            return d


def stars():
    verts, faces, uv0, uv1, cols = [], [], [], [], []
    for kind, (count, size, bright, cross) in enumerate(SORTS):
        for i in range(count):
            d = place(band=kind == 0 and i % 5 < 3 or kind == 1 and i % 5 == 0)
            side = d.cross(Vector((0, 0, 1)))
            side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
            up = side.cross(d).normalized()
            a = R.uniform(-0.18, 0.18) if cross else R.uniform(0, math.pi)
            side, up = side * math.cos(a) + up * math.sin(a), up * math.cos(a) - side * math.sin(a)
            half = DOME * math.radians(R.uniform(*size))
            tint = R.choices([t for t, _ in TINTS], [w for _, w in TINTS])[0]
            b, when = R.uniform(*bright), R.random()
            n = len(verts)
            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                verts.append(d * DOME + side * (x * half) + up * (y * half))
                uv0.append((x * 0.5 + 0.5, y * 0.5 + 0.5))
                uv1.append((cross, b))
                cols.append((*tint, when))
            faces.append((n, n + 1, n + 2, n + 3))
    return mesh("SM_Sky_StarDome", verts, faces, (uv0, uv1), cols, smooth=False)


# ---------------------------------------------------------------- sea and air
def rings(radii, height, segments, name):
    verts = [(r * math.cos(2 * math.pi * s / segments), r * math.sin(2 * math.pi * s / segments), height(r)) for r in radii for s in range(segments)]
    faces = [(k * segments + s, (k + 1) * segments + s, (k + 1) * segments + (s + 1) % segments, k * segments + (s + 1) % segments)
             for k in range(len(radii) - 1) for s in range(segments)]
    return mesh(name, verts, faces, ([(0.0, 0.0)] * len(verts),))


def sea():
    radii = [MASK_FROM, 1800.0, FLAT]
    while radii[-1] < REACH:
        radii.append(radii[-1] + max(250.0, (radii[-1] - FLAT) * 0.09))
    return rings(radii, lambda r: -max(0.0, r - FLAT) ** 2 / (2 * BEND), 256, "SM_RocketFarSea")


def haze():
    # from 26 degrees under the eye's level to 40 over it, seen from inside
    bands = [math.radians(-26 + 66 * i / 16) for i in range(17)]
    verts = [(1.0 * math.cos(b) * math.cos(2 * math.pi * s / 96), 1.0 * math.cos(b) * math.sin(2 * math.pi * s / 96), 1.0 * math.sin(b)) for b in bands for s in range(96)]
    faces = [(k * 96 + s, (k + 1) * 96 + s, (k + 1) * 96 + (s + 1) % 96, k * 96 + (s + 1) % 96) for k in range(16) for s in range(96)]
    return mesh("SM_RocketHaze", verts, faces, ([(0.0, 0.0)] * len(verts),))


bpy.ops.wm.read_factory_settings(use_empty=True)
save(stars(), "MapOverhaul/Sky")
save(sea(), "VFX/Rocket")
save(haze(), "VFX/Rocket")
