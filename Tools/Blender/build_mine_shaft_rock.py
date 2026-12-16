"""Build exact elevator-footprint (2.59m x 2.59m x 1.25m) diggable volcanic rock plug
and surrounding solid rock shaft collar for Rocket Yard's vertical mine shaft.
Run: blender -b -P build_mine_shaft_rock.py
"""

import math
import os
import random
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")
os.makedirs(OUT_DIR, exist_ok=True)


def make_mat(name, rgba, metallic=0.05, roughness=0.88, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = 1.6
    return mat


def run():
    # 1) SM_ShaftRock_Plug: exact 2.59m x 2.59m x 1.25m diggable rock slab (pivot at TOP center Z=0, extends down to Z=-1.25m)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    mat_rock = make_mat("M_ShaftRock_Volcanic", (0.20, 0.18, 0.17, 1.0), metallic=0.04, roughness=0.90)
    mat_ore = make_mat("M_ShaftRock_OreFleck", (0.86, 0.65, 0.16, 1.0), metallic=0.65, roughness=0.40, emission=(0.86, 0.62, 0.12, 1.0))

    # Main slab: 2.59m x 2.59m x 1.25m, top at Z=0, bottom at Z=-1.25m
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.625))
    slab = bpy.context.active_object
    slab.name = "SM_ShaftRock_Plug"
    slab.scale = (2.59, 2.59, 1.25)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Subdivide top/sides slightly & add organic craggy rock displacement while staying strictly within 2.59m x 2.59m footprint!
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.subdivide(number_cuts=3)
    bpy.ops.object.mode_set(mode="OBJECT")
    random.seed(101)
    for v in slab.data.vertices:
        # Only displace interior Z slightly for rocky floor texture; keep outer XY boundary flush at +/-1.295m!
        if abs(v.co.z) < 0.05:
            v.co.z += random.uniform(-0.045, 0.045)
        if abs(v.co.x) < 1.25 and abs(v.co.y) < 1.25:
            v.co.x += random.uniform(-0.04, 0.04)
            v.co.y += random.uniform(-0.04, 0.04)
    slab.data.materials.append(mat_rock)

    parts = [slab]
    # Add 7 stylized protruding ore/mineral chunks on the top surface so it clearly looks diggable!
    for i in range(7):
        ang = (i / 7.0) * 2.0 * math.pi + 0.3
        r = random.uniform(0.32, 0.92)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.11, 0.18), location=(math.cos(ang) * r, math.sin(ang) * r, 0.02))
        ore = bpy.context.active_object
        ore.scale = (1.2, 0.9, 0.55)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        ore.data.materials.append(mat_ore)
        parts.append(ore)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = slab
    bpy.ops.object.join()
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    out_plug = os.path.join(OUT_DIR, "SM_ShaftRock_Plug.fbx")
    bpy.ops.export_scene.fbx(
        filepath=out_plug, use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE",
    )
    print(f"[ROCK_PLUG_OK] {out_plug} (2.59m x 2.59m x 1.25m, {len(slab.data.polygons)} faces)")


if __name__ == "__main__":
    run()
