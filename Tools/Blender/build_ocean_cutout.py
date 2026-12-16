"""Build SM_Ocean_WithMineCutout.fbx: 4500m x 4500m ocean plane at Z=0 with a clean rectangular cutout
hidden strictly inside the North Volcano mountain (X in [-32m, -4m], Y in [22m, 52m]) so the 9x9x3
underground mine beneath Room 1 has ZERO ocean water overlap!
Run: blender -b -P build_ocean_cutout.py
"""

import os
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_FBX = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator\SM_Ocean_WithMineCutout.fbx")
os.makedirs(os.path.dirname(OUT_FBX), exist_ok=True)


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    # Blender FBX export (-Y forward) negates Y in UE5 (Y_UE5 = -Y_Blender)!
    # Target UE5 mine dry cutout: X in [-3400, -200] cm (-34..-2m), Y in [+2000, +5400] cm (+20..+54m)
    # -> In Blender space: X in [-34, -2], Y in [-54, -20]!
    E = 2250.0
    hx0, hx1 = -34.0, -2.0
    hy0, hy1 = -54.0, -20.0

    rects = [
        # (x0, x1, y0, y1)
        (-E,   E,  -E,  hy0),  # South ocean (covers entire island south of volcano!)
        (-E,   E,  hy1,  E),   # North ocean (north of volcano)
        (-E,  hx0, hy0, hy1),  # West strip beside volcano
        (hx1,  E,  hy0, hy1),  # East strip beside volcano
    ]

    mesh = bpy.data.meshes.new("SM_Ocean_WithMineCutout")
    verts = []
    faces = []
    uvs = []
    for x0, x1, y0, y1 in rects:
        base = len(verts)
        verts.extend([(x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)])
        faces.append((base, base + 1, base + 2, base + 3))
        # Tile UVs cleanly matching original ocean scale
        uvs.extend([
            ((x0 + E) / (2 * E), (y0 + E) / (2 * E)),
            ((x1 + E) / (2 * E), (y0 + E) / (2 * E)),
            ((x1 + E) / (2 * E), (y1 + E) / (2 * E)),
            ((x0 + E) / (2 * E), (y1 + E) / (2 * E)),
        ])

    mesh.from_pydata(verts, [], faces)
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v_idx = mesh.loops[loop_idx].vertex_index
            uv_layer.data[loop_idx].uv = uvs[v_idx]
    mesh.update()

    obj = bpy.data.objects.new("SM_Ocean_WithMineCutout", mesh)
    bpy.context.collection.objects.link(obj)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.export_scene.fbx(
        filepath=OUT_FBX, use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE",
    )
    print(f"[OCEAN_CUTOUT_OK] {OUT_FBX} (4500m ocean with hidden 28x30m volcano mine dry cutout!)")


if __name__ == "__main__":
    run()
