"""F2-12: lantern post for the night guide lights.

  SM_NightGuide_LanternPost.fbx  (Content/Art/Lighting)

A 2.6 m wooden post with an iron arm and a hanging lantern. The lantern glass is its own material slot ("Glow"),
so in the game it gets a bright emissive material and reads as a light without a light component.
Slots: Wood, Metal, Glow. Origin at the foot of the post; the arm points along +X.

Run: blender -b -P Tools/Blender/build_night_guide_lantern.py
"""

import os

import bpy

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "Lighting")


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)


def mat(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = color
    return m


def box(parts, loc, size, material):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    parts.append(o)


def run():
    fresh()
    wood = mat("Wood", (0.30, 0.20, 0.12, 1.0))
    metal = mat("Metal", (0.10, 0.10, 0.10, 1.0))
    glow = mat("Glow", (1.0, 0.65, 0.30, 1.0))
    parts = []
    box(parts, (0, 0, 0.03), (0.30, 0.30, 0.06), metal)          # foot plate
    box(parts, (0, 0, 1.32), (0.12, 0.12, 2.56), wood)           # post
    box(parts, (0, 0, 2.62), (0.16, 0.16, 0.05), metal)          # cap
    box(parts, (0.28, 0, 2.48), (0.58, 0.05, 0.05), metal)       # arm
    box(parts, (0.12, 0, 2.34), (0.04, 0.04, 0.26), metal)       # brace
    box(parts, (0.50, 0, 2.40), (0.02, 0.02, 0.12), metal)       # hook
    # lantern: cap, glass, bottom and four corner bars
    box(parts, (0.50, 0, 2.33), (0.22, 0.22, 0.04), metal)
    box(parts, (0.50, 0, 2.19), (0.16, 0.16, 0.24), glow)
    box(parts, (0.50, 0, 2.055), (0.20, 0.20, 0.03), metal)
    for dx in (-0.085, 0.085):
        for dy in (-0.085, 0.085):
            box(parts, (0.50 + dx, dy, 2.19), (0.02, 0.02, 0.27), metal)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = "SM_NightGuide_LanternPost"
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT_DIR, obj.name + ".fbx"), use_selection=True, object_types={"MESH"},
                             axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE")
    d = obj.dimensions
    print("[LANTERN_OK] %s dims=(%.2f, %.2f, %.2f) slots=%s" % (obj.name, d.x, d.y, d.z, [m.name for m in obj.data.materials]))


if __name__ == "__main__":
    run()
