"""Model a chunky Hurda-Pop hanging mine oil lantern SM_MineTimber_Lamp.fbx.
Origin (0, 0, 0) is at the top suspension hook so placing it on the overhead beam (Z=+84cm)
hangs it cleanly downward (-0.34m) without blocking walking players.

Material slots:
  0: M_Lamp_Iron (dark wrought iron hook, hood, cage, reservoir)
  1: M_Lamp_Glow (warm amber glass chimney)

Run: blender --background --python Tools/Blender/build_mine_timber_lamp.py
"""

import math
import os
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_PATH = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator\SM_MineTimber_Lamp.fbx")


def make_mat(name, rgba, metallic=0.6, roughness=0.45, emission=None, em_strength=3.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = em_strength
    return mat


def add_cyl(name, loc, radius, depth, mat, verts=14, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    return o


def add_cone(name, loc, r1, r2, depth, mat, verts=14):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    return o


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    mat_iron = make_mat("M_Lamp_Iron", (0.16, 0.14, 0.13, 1.0), metallic=0.78, roughness=0.52)
    mat_glow = make_mat("M_Lamp_Glow", (1.00, 0.72, 0.25, 1.0), metallic=0.0, roughness=0.2,
                        emission=(1.00, 0.65, 0.18, 1.0), em_strength=4.2)

    parts = []
    # Top suspension ring & hanger stem (at Z = -0.02 .. -0.08)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.026, minor_radius=0.007, location=(0.0, 0.0, -0.022),
                                     rotation=(math.radians(90.0), 0.0, 0.0), major_segments=16, minor_segments=8)
    ring = bpy.context.active_object
    ring.name = "HookRing"
    ring.data.materials.append(mat_iron)
    parts.append(ring)

    parts.append(add_cyl("Stem", (0.0, 0.0, -0.06), 0.012, 0.04, mat_iron, verts=10))
    # Conical hood cap (Z = -0.08 .. -0.14)
    parts.append(add_cone("HoodCap", (0.0, 0.0, -0.11), 0.115, 0.036, 0.06, mat_iron, verts=12))
    parts.append(add_cyl("HoodRim", (0.0, 0.0, -0.142), 0.120, 0.014, mat_iron, verts=12))

    # Glowing glass chimney (Z = -0.14 .. -0.27)
    parts.append(add_cyl("GlassChimney", (0.0, 0.0, -0.205), 0.062, 0.125, mat_glow, verts=12))

    # Oil reservoir bowl at bottom (Z = -0.27 .. -0.34)
    parts.append(add_cyl("OilBowlTop", (0.0, 0.0, -0.282), 0.095, 0.026, mat_iron, verts=12))
    parts.append(add_cone("OilBowlBot", (0.0, 0.0, -0.318), 0.055, 0.095, 0.046, mat_iron, verts=12))

    # 4 protective vertical cage guard bars
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        gx = math.cos(ang) * 0.092
        gy = math.sin(ang) * 0.092
        parts.append(add_cyl(f"GuardBar_{i}", (gx, gy, -0.212), 0.009, 0.145, mat_iron, verts=8))

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    lamp = bpy.context.active_object
    lamp.name = "SM_MineTimber_Lamp"

    sc.cursor.location = (0.0, 0.0, 0.0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    bpy.ops.export_scene.fbx(
        filepath=OUT_PATH,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    print(f"[LAMP_EXPORTED] {OUT_PATH} verts={len(lamp.data.vertices)} faces={len(lamp.data.polygons)}")


if __name__ == "__main__":
    build()
