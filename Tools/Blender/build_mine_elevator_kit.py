"""Build the complete Hurda-Pop Mine Elevator & Modular 1-Floor Wooden Shaft Kit in Blender:
1. SM_MineElevator_Cage.fbx   (User's Tripo Concept A cage scaled 3.6x -> 2.56x2.56x3.60m, open front facing +X)
2. SM_MineWinch_Frame.fbx     (Overhead A-frame gantry + Rocket Teal oil-barrel counterweight + axle brackets)
3. SM_MineWinch_Pulley.fbx    (Separate spoked iron pulley wheel + gear, spins around local Y axle)
4. SM_MineWinch_Cable.fbx     (Unit 1.0m downward steel cable, Z in [-1, 0], stretches dynamically)
5. SM_ShaftTimber_Post.fbx    (1 vertical corner timber post, 5.0m tall, iron straps)
6. SM_ShaftTimber_Beam.fbx    (1 horizontal wooden crossbeam, 3.4m long, iron end brackets)
7. SM_ShaftTimber_XBrace.fbx  (1 diagonal X-brace timber unit with center iron gusset)
8. SM_ShaftTimber_Ladder.fbx  (1 vertical wooden shaft safety ladder, 5.0m tall)

Run: blender -b -P build_mine_elevator_kit.py
"""

import math
import os
import bpy
from mathutils import Vector

TRIPO_CAGE_FBX = r"C:\Users\Taha\Downloads\Compressed\8809867d-d207-4200-93d9-a459ba83dc87\tripo_convert_fe8b406a-5055-457e-84ab-bf9c46e95e17.fbx"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")
PREVIEW_PATH = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\mine_elevator_kit_preview.png"

os.makedirs(OUT_DIR, exist_ok=True)


def make_mat(name, rgba, metallic=0.1, roughness=0.72):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def add_box(name, loc, dim, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = dim
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    return o


def add_cyl(name, loc, radius, depth, mat, rot=(0.0, 0.0, 0.0), verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    return o


def join_and_export(parts, name, out_path):
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    # Pivot stays at world origin (0,0,0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    print(f"[KIT_OK] {name} -> {out_path} ({len(obj.data.polygons)} faces)")
    return obj


def process_tripo_cage():
    """Scale user's Tripo Concept A cage to 3.6m tall, center bottom at (0,0,0), orient open entrance to +X."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.cursor.location = (0.0, 0.0, 0.0)

    bpy.ops.import_scene.fbx(filepath=TRIPO_CAGE_FBX)
    cage = next(o for o in scene.objects if o.type == "MESH")
    cage.name = "SM_MineElevator_Cage"

    # Find which of the 4 sides (+X, -X, +Y, -Y) has the FEWEST mid-height wall vertices (= the open entrance!)
    verts_w = [cage.matrix_world @ v.co for v in cage.data.vertices]
    cx = 0.5 * (min(v.x for v in verts_w) + max(v.x for v in verts_w))
    cy = 0.5 * (min(v.y for v in verts_w) + max(v.y for v in verts_w))
    min_z = min(v.z for v in verts_w)
    max_z = max(v.z for v in verts_w)
    h = max_z - min_z

    # Count vertices in the central window of each side (z between 0.20*h and 0.60*h)
    counts = {"+X": 0, "-X": 0, "+Y": 0, "-Y": 0}
    for v in verts_w:
        if min_z + 0.18 * h <= v.z <= min_z + 0.58 * h:
            dx, dy = v.x - cx, v.y - cy
            if abs(dx) > 0.22 and abs(dy) < 0.18:
                counts["+X" if dx > 0 else "-X"] += 1
            elif abs(dy) > 0.22 and abs(dx) < 0.18:
                counts["+Y" if dy > 0 else "-Y"] += 1

    open_side = min(counts, key=counts.get)
    # Rotate so open_side faces +X (UE5 forward!)
    rot_map = {"+X": 0.0, "-X": 180.0, "+Y": -90.0, "-Y": 90.0}
    yaw_deg = rot_map[open_side]
    print(f"[CAGE_OPEN_SIDE] counts={counts} -> open={open_side}, applying yaw={yaw_deg} deg so entrance faces +X")

    # Center bottom at (0,0,0), rotate entrance to +X, scale 3.6x (~2.56m wide, 3.60m total height)
    cage.location = (-cx, -cy, -min_z)
    bpy.context.view_layer.objects.active = cage
    cage.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    cage.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    cage.scale = (3.6, 3.6, 3.6)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    out_path = os.path.join(OUT_DIR, "SM_MineElevator_Cage.fbx")
    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    zs = [(cage.matrix_world @ v.co).z for v in cage.data.vertices]
    xs = [(cage.matrix_world @ v.co).x for v in cage.data.vertices]
    print(f"[KIT_OK] SM_MineElevator_Cage -> {out_path} W={max(xs)-min(xs):.2f}m H={max(zs)-min(zs):.2f}m")


def build_procedural_pieces():
    # Shared Hurda-Pop palette
    def make_palette():
        return {
            "wood":   make_mat("M_Shaft_Timber",    (0.32, 0.21, 0.12, 1.0), metallic=0.02, roughness=0.82),
            "wood2":  make_mat("M_Shaft_TimberDk",  (0.22, 0.14, 0.08, 1.0), metallic=0.02, roughness=0.85),
            "iron":   make_mat("M_Shaft_RustyIron", (0.26, 0.19, 0.15, 1.0), metallic=0.65, roughness=0.62),
            "steel":  make_mat("M_Shaft_Steel",     (0.35, 0.38, 0.40, 1.0), metallic=0.80, roughness=0.45),
            "teal":   make_mat("M_Shaft_TealDrum",  (0.16, 0.46, 0.43, 1.0), metallic=0.35, roughness=0.58),
            "yellow": make_mat("M_Shaft_Hazard",    (0.84, 0.64, 0.12, 1.0), metallic=0.10, roughness=0.52),
        }

    def fresh():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        sc.cursor.location = (0.0, 0.0, 0.0)
        return make_palette()

    # 1) SM_MineWinch_Frame (Overhead timber A-frame + turquoise oil-barrel counterweight + axle brackets)
    P = fresh()
    parts = []
    # Two stout A-frame timber sides at Y = -1.75m and Y = +1.75m, rising to Z = 2.4m
    for sy in (-1.75, 1.75):
        parts.append(add_box(f"Base_{sy}", (0.0, sy, 0.12), (2.8, 0.26, 0.24), P["wood2"]))
        parts.append(add_box(f"LegF_{sy}", (0.70, sy, 1.25), (0.24, 0.24, 2.50), P["wood"], rot=(0.0, math.radians(-24.0), 0.0)))
        parts.append(add_box(f"LegB_{sy}", (-0.70, sy, 1.25), (0.24, 0.24, 2.50), P["wood"], rot=(0.0, math.radians(24.0), 0.0)))
        parts.append(add_box(f"Bracket_{sy}", (0.0, sy, 2.35), (0.56, 0.34, 0.42), P["iron"]))
        parts.append(add_box(f"FootF_{sy}", (1.25, sy, 0.22), (0.36, 0.34, 0.28), P["iron"]))
        parts.append(add_box(f"FootB_{sy}", (-1.25, sy, 0.22), (0.36, 0.34, 0.28), P["iron"]))
    # Top steel main axle shaft (at Z = 2.35m, spanning Y = -1.95..+1.95)
    parts.append(add_cyl("MainAxle", (0.0, 0.0, 2.35), 0.09, 3.95, P["steel"], rot=(math.radians(90.0), 0.0, 0.0)))
    # Top wooden header beams
    parts.append(add_box("TopBeamF", (0.35, 0.0, 2.15), (0.22, 3.70, 0.22), P["wood2"]))
    parts.append(add_box("TopBeamB", (-0.35, 0.0, 2.15), (0.22, 3.70, 0.22), P["wood2"]))
    # Turquoise oil-barrel counterweight / winch drum housing on -X side
    parts.append(add_cyl("TealDrum", (-1.05, 0.0, 0.78), 0.42, 1.25, P["teal"], rot=(math.radians(90.0), 0.0, 0.0), verts=20))
    for dy in (-0.42, 0.0, 0.42):
        parts.append(add_cyl(f"DrumRib_{dy}", (-1.05, dy, 0.78), 0.445, 0.07, P["iron"], rot=(math.radians(90.0), 0.0, 0.0), verts=20))
    # Mustard hazard warning plates on top beam
    parts.append(add_box("HazardPlate", (0.47, 0.0, 2.15), (0.04, 1.20, 0.16), P["yellow"]))
    join_and_export(parts, "SM_MineWinch_Frame", os.path.join(OUT_DIR, "SM_MineWinch_Frame.fbx"))

    # 2) SM_MineWinch_Pulley (Spoked iron pulley wheel + gear, centered at (0,0,0), spins around Y!)
    P = fresh()
    parts = []
    # Main pulley drum + side flanges (axis along Y)
    parts.append(add_cyl("PulleyHub", (0.0, 0.0, 0.0), 0.34, 0.42, P["steel"], rot=(math.radians(90.0), 0.0, 0.0), verts=24))
    for sy in (-0.24, 0.24):
        parts.append(add_cyl(f"Flange_{sy}", (0.0, sy, 0.0), 0.62, 0.07, P["iron"], rot=(math.radians(90.0), 0.0, 0.0), verts=24))
    # 6 chunky spokes + gear teeth on the side so spinning is SUPER visible!
    for i in range(6):
        ang = math.radians(i * 60.0)
        parts.append(add_box(f"Spoke_{i}", (math.cos(ang) * 0.30, 0.30, math.sin(ang) * 0.30), (0.52, 0.08, 0.10), P["yellow"], rot=(0.0, -ang, 0.0)))
    for i in range(12):
        ang = math.radians(i * 30.0)
        parts.append(add_box(f"GearTooth_{i}", (math.cos(ang) * 0.64, -0.34, math.sin(ang) * 0.64), (0.14, 0.12, 0.10), P["iron"], rot=(0.0, -ang, 0.0)))
    parts.append(add_cyl("GearDisc", (0.0, -0.34, 0.0), 0.58, 0.10, P["steel"], rot=(math.radians(90.0), 0.0, 0.0), verts=24))
    join_and_export(parts, "SM_MineWinch_Pulley", os.path.join(OUT_DIR, "SM_MineWinch_Pulley.fbx"))

    # 3) SM_MineWinch_Cable (1.0m unit braided steel cable from Z=0 down to Z=-1.0m)
    P = fresh()
    parts = [add_cyl("CableCore", (0.0, 0.0, -0.5), 0.045, 1.0, P["steel"], verts=12)]
    join_and_export(parts, "SM_MineWinch_Cable", os.path.join(OUT_DIR, "SM_MineWinch_Cable.fbx"))

    # 4) SM_ShaftTimber_Post (1 vertical corner wooden post, 5.0m tall, iron straps)
    P = fresh()
    parts = [
        add_box("PostTimber", (0.0, 0.0, 2.5), (0.24, 0.24, 5.0), P["wood"]),
        add_box("StrapBot",   (0.0, 0.0, 0.25), (0.27, 0.27, 0.20), P["iron"]),
        add_box("StrapMid",   (0.0, 0.0, 2.50), (0.27, 0.27, 0.18), P["iron"]),
        add_box("StrapTop",   (0.0, 0.0, 4.75), (0.27, 0.27, 0.20), P["iron"]),
    ]
    join_and_export(parts, "SM_ShaftTimber_Post", os.path.join(OUT_DIR, "SM_ShaftTimber_Post.fbx"))

    # 5) SM_ShaftTimber_Beam (1 horizontal wooden crossbeam, 3.4m long along Y, iron end plates)
    P = fresh()
    parts = [
        add_box("BeamTimber", (0.0, 0.0, 0.0), (0.22, 3.40, 0.22), P["wood2"]),
        add_box("EndL",       (0.0, -1.55, 0.0), (0.26, 0.24, 0.26), P["iron"]),
        add_box("EndR",       (0.0,  1.55, 0.0), (0.26, 0.24, 0.26), P["iron"]),
    ]
    join_and_export(parts, "SM_ShaftTimber_Beam", os.path.join(OUT_DIR, "SM_ShaftTimber_Beam.fbx"))

    # 6) SM_ShaftTimber_XBrace (1 diagonal X-brace timber unit spanning 3.1m wide x 4.6m tall in YZ plane)
    P = fresh()
    diag_len = math.hypot(3.10, 4.50)
    ang = math.atan2(3.10, 4.50)
    parts = [
        add_box("DiagA", (-0.04, 0.0, 0.0), (0.12, 0.16, diag_len), P["wood"], rot=(ang, 0.0, 0.0)),
        add_box("DiagB", ( 0.04, 0.0, 0.0), (0.12, 0.16, diag_len), P["wood"], rot=(-ang, 0.0, 0.0)),
        add_box("CenterPlate", (0.0, 0.0, 0.0), (0.22, 0.34, 0.34), P["iron"]),
    ]
    join_and_export(parts, "SM_ShaftTimber_XBrace", os.path.join(OUT_DIR, "SM_ShaftTimber_XBrace.fbx"))

    # 7) SM_ShaftTimber_Ladder (1 wooden safety ladder, 5.0m tall, 0.68m wide, pivot at bottom center)
    P = fresh()
    parts = [
        add_box("RailL", (0.0, -0.32, 2.5), (0.08, 0.08, 5.0), P["wood2"]),
        add_box("RailR", (0.0,  0.32, 2.5), (0.08, 0.08, 5.0), P["wood2"]),
    ]
    for i in range(14):
        rz = 0.25 + i * 0.35
        parts.append(add_cyl(f"Rung_{i}", (0.0, 0.0, rz), 0.028, 0.64, P["wood"], rot=(math.radians(90.0), 0.0, 0.0), verts=10))
    join_and_export(parts, "SM_ShaftTimber_Ladder", os.path.join(OUT_DIR, "SM_ShaftTimber_Ladder.fbx"))


def run():
    process_tripo_cage()
    build_procedural_pieces()
    print("[ELEVATOR_KIT_DONE] All 8 meshes exported cleanly!")


if __name__ == "__main__":
    run()
