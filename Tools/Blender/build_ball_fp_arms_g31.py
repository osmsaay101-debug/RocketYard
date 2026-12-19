"""G-31: SM_Prisoner_V3_FPArms_Ball, both arms closed around the basketball for the owner's first-person view.

The arms are cut from the body posed at the gathered frame of Anim_Prisoner_V3_BallThrow. Origin = the ball's centre,
facing -Y in Blender (the exporter settings are those of the other first-person arms, so the importer turns it alike).

Run: blender -b -P Tools/Blender/build_ball_fp_arms_g31.py [-- preview.png]
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_prisoner_v3_carry_shove import RIG_DIR, bone  # noqa: E402
from build_prisoner_v3_tool_hold import apply_pose, load_with_clip  # noqa: E402

NAME, FRAME, RADIUS = "SM_Prisoner_V3_FPArms_Ball", 2, 0.12

arm, poses = load_with_clip("BallThrow")
apply_pose(arm, poses[FRAME])
mesh = next(o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.vertices) > 1000)

# the ball lies against both palms and the fingers
pts = []
for side in ("Left", "Right"):
    for f in ("Index", "Middle", "Ring"):
        pts.append(arm.matrix_world @ bone(arm, side + "Hand" + f + "2").head)
mid = sum(pts, Vector()) / len(pts)
palms = [arm.matrix_world @ bone(arm, s + "HandMiddle1").head for s in ("Left", "Right")]
print("[FPBALL] palms %s apart %.3f, finger middle %s" % ([tuple(round(v, 3) for v in p) for p in palms], (palms[0] - palms[1]).length, tuple(round(v, 3) for v in mid)))
wrists = [arm.matrix_world @ bone(arm, s + "Hand").head for s in ("Left", "Right")]
centre = mid * 0.5 + (palms[0] + palms[1]) * 0.25 + Vector((0, 0, 0.0))

baked = bpy.data.meshes.new_from_object(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
rest_x = [abs(v.co.x) for v in mesh.data.vertices]
baked.transform(mesh.matrix_world)
obj = bpy.data.objects.new(NAME, baked)
bpy.context.collection.objects.link(obj)
bm = bmesh.new()
bm.from_mesh(baked)
bm.verts.ensure_lookup_table()
bmesh.ops.delete(bm, geom=[v for i, v in enumerate(bm.verts) if rest_x[i] < 0.27], context="VERTS")
# centre the ball so that no hand vertex reaches into it: push it out of the skin step by step
for _ in range(200):
    near = sorted(((v.co - centre).length, v.co) for v in bm.verts)[:1] if False else [min(bm.verts, key=lambda v: (v.co - centre).length_squared)]
    d = (near[0].co - centre).length
    if d >= RADIUS - 0.004:
        break
    centre += (centre - near[0].co).normalized() * 0.002
print("[FPBALL] centre %s, nearest skin %.3f, wrists %s" % (tuple(round(v, 3) for v in centre), d, [tuple(round(v, 3) for v in w) for w in wrists]))
for s, side in ((1, "Left"), (-1, "Right")):  # sleeves run on past the elbow, out of the picture
    elbow = arm.matrix_world @ bone(arm, side + "ForeArm").head
    back = Vector((elbow.x * 0.25, 0.75, -0.65)).normalized() * 0.45
    edge = [e for e in bm.edges if e.is_boundary and e.verts[0].co.x * elbow.x > 0]
    ends = bmesh.ops.extrude_edge_only(bm, edges=edge)["geom"]
    bmesh.ops.translate(bm, vec=back, verts=[g for g in ends if isinstance(g, bmesh.types.BMVert)])
bmesh.ops.translate(bm, vec=-centre, verts=list(bm.verts))
bm.to_mesh(baked)
bm.free()
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
path = os.path.join(RIG_DIR, NAME + ".fbx")
bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                         axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", path_mode="STRIP")
print("[FPBALL] %s %d verts" % (path, len(baked.vertices)))

out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else ""
if out:
    scene = bpy.context.scene
    for o in list(scene.objects):
        o.hide_render = o is not obj
    bpy.ops.mesh.primitive_uv_sphere_add(radius=RADIUS, segments=48, ring_count=24)
    ball = bpy.context.object
    m = bpy.data.materials.new("ball")
    m.diffuse_color = (0.75, 0.3, 0.08, 1)
    ball.data.materials.append(m)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    cam.data.angle, cam.data.clip_start = math.radians(90), 0.01
    cam.location = (0, 0.52, 0.23)  # the game's eye: 52 cm behind and 23 cm above the ball
    cam.rotation_euler = (math.radians(90), 0, math.radians(180) + math.radians(180))
    cam.rotation_euler = (math.radians(90), 0, math.radians(180))
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
