"""F2-13: raised cell numbers 01-08 that replace the dorm's TextRender cell numbers.

  SM_CellNumber_01.fbx ... SM_CellNumber_08.fbx  (Content/Art/DormIsland)

Each is the two digits as a solid, slightly bevelled mesh, 22 cm tall, 2 cm deep, in Blender's built-in font
(DejaVu, free licence). It faces +X and reads along +Y (the same as SM_CellNumberPlaque, which it sits on),
origin centred on the digits with the back face at X = 0, so it goes flush onto the plaque or the wall.
Material slot M_CellPlaque_Mustard: the plaque's own rim colour, so the existing material is reused on import.

Run: blender -b -P Tools/Blender/build_cell_number_signs.py
"""

import math
import os

import bpy

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "DormIsland")
HEIGHT_M = 0.22
DEPTH_M = 0.02


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)


def mustard():
    m = bpy.data.materials.new("M_CellPlaque_Mustard")
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.86, 0.68, 0.16, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.30
    bsdf.inputs["Roughness"].default_value = 0.55
    return m


def build(number):
    fresh()
    mat = mustard()
    bpy.ops.object.text_add(location=(0, 0, 0))
    txt = bpy.context.active_object
    txt.data.body = "%02d" % number
    txt.data.align_x = "CENTER"
    txt.data.align_y = "CENTER"
    txt.data.size = 1.0
    txt.data.offset = 0.035        # thicker strokes: reads from across the yard
    txt.data.space_character = 1.05
    txt.data.extrude = 0.05
    txt.data.bevel_depth = 0.012
    txt.data.bevel_resolution = 1
    # lie in X-Y facing +Z, reading +X  ->  face +X, read +Y, up +Z
    txt.rotation_euler = (math.radians(90), 0.0, math.radians(90))
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.active_object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # scale to the wanted height and depth, then put the back face at X = 0 and centre Y/Z on the origin
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    s = HEIGHT_M / (max(zs) - min(zs))
    sx = DEPTH_M / (max(xs) - min(xs))
    cy, cz = (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2
    for v in obj.data.vertices:
        v.co.x = (v.co.x - min(xs)) * sx
        v.co.y = (v.co.y - cy) * s
        v.co.z = (v.co.z - cz) * s
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    obj.name = "SM_CellNumber_%02d" % number

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out = os.path.join(OUT_DIR, obj.name + ".fbx")
    bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"MESH"}, axis_forward="-Y", axis_up="Z",
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE")
    d = obj.dimensions
    print("[CELL_NUMBER_OK] %s dims=(%.3f, %.3f, %.3f) faces=%d" % (obj.name, d.x, d.y, d.z, len(obj.data.polygons)))


def run():
    for n in range(1, 9):
        build(n)


if __name__ == "__main__":
    run()
