"""
G-85: pictures of the cut corn in the field itself. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_corn_cut_g85.py out=C:/... [only=a,b]"
"""
import math
import sys
import time

import unreal

# With quit=1 it closes the editor it runs in (UnrealEditor.exe ... -ExecCmds="py ... quit=1" -RenderOffscreen): the burst (n) needs that, Niagara does not run in a commandlet.
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], opt.get("only", "")
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
FARM = "/Game/Art/MapOverhaul/Farm/"
CUT = 22.8
log = lambda s: unreal.log_warning("VV " + str(s))
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
field = next(a for a in A.get_all_level_actors() if isinstance(a, unreal.DenseCornfieldManager))
O = field.get_actor_location()
ism = field.get_components_by_class(unreal.InstancedStaticMeshComponent)
log("field at %s, step %s, instances %s" % (O.to_tuple(), field.get_editor_property("stalk_spacing"), [(c.get_name(), c.get_instance_count()) for c in ism]))
MESH = {n: unreal.load_asset(FARM + "SM_Farm_" + n) for n in ("DenseCornCluster", "CornStubble", "CornCutTop")}
S = unreal.SystemLibrary


def ground(x, y):
    hit = S.line_trace_single(world, V(x, y, O.z + 900), V(x, y, O.z - 900), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else O.z


def put(mesh, x, y, yaw, sx, sz, lift=0.0, turn=None):
    a = A.spawn_actor_from_class(unreal.StaticMeshActor, V(x, y, ground(x, y) - 4 + lift), turn or R(0, 0, yaw))
    a.set_mobility(unreal.ComponentMobility.MOVABLE)
    a.static_mesh_component.set_static_mesh(MESH[mesh])
    a.set_actor_enable_collision(False)                                                           # or the next trace for the ground ends on its leaves
    a.set_actor_scale3d(V(sx, sx, sz))
    return a


rnd = unreal.RandomStream(initial_seed=7)
f = lambda lo, hi: M.random_float_in_range_from_stream(rnd, lo, hi)
others = [a.get_actor_location() for a in A.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor)]
spots = [(x, y) for x in range(-1300, 1301, 100) for y in range(-1500, 1501, 100)]
free = lambda s: min(math.hypot(p.x - O.x - s[0], p.y - O.y - s[1]) for p in others)            # far from crates and barrels
CX, CY = max(spots, key=free)
log("place %s, nearest thing %d cm" % ((CX, CY), free((CX, CY))))
CX, CY = O.x + CX, O.y + CY
STEP = 140
cut, all_ = [], []
for i in range(-6, 7):
    for j in range(-6, 7):
        x, y = CX + i * STEP + f(-38, 38), CY + j * STEP + f(-38, 38)
        one = (x, y, f(0, 360), f(1.12, 1.42), f(0.72, 0.86))
        swath = -2 <= i <= 1 and j <= 1                                                          # a lane cut into the field towards +y
        (cut if swath else all_).append(one)
for q in all_:
    put("DenseCornCluster", *q)
for q in cut:
    put("CornStubble", *q)
tops = []


def quat(axis, deg):
    h = math.radians(deg) / 2
    return unreal.Quat(axis[0] * math.sin(h), axis[1] * math.sin(h), axis[2] * math.sin(h), math.cos(h))


def lay(a, x, y, yaw, sx, sz, way, angle=86.0, down=1.0):
    """as RYMowing::ToppledAt in CornfieldMowing.cpp lays it down"""
    off = (way - yaw + 180) % 360 - 180
    quarter = round(off / 90)
    w = (math.cos(math.radians(way)), math.sin(math.radians(way)))
    turn = M.multiply_quat_quat(quat((-w[1], w[0], 0), angle * down), M.multiply_quat_quat(quat((0, 0, 1), (off - quarter * 90) * down), quat((0, 0, 1), yaw)))
    size = [sx, sx, sz]
    size[quarter % 2] *= 1 - 0.6 * down
    foot = V(x - w[0] * 26 * down, y - w[1] * 26 * down, ground(x, y) - 4 + 14 + 9 * down)
    low = MESH["CornCutTop"].get_bounding_box().min.z * size[2]
    a.set_actor_transform(X(foot - M.quat_rotate_vector(turn, V(0, 0, low)), M.quat_rotator(turn), V(*size)), False, True)


for k, q in enumerate(cut):                                                                      # what fell last still lies there, away from him to the left
    if k % 4 == 1:
        a = put("CornCutTop", *q)
        lay(a, *q, 130 + f(-35, 35))
        tops.append(a)
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1280, 760, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt


def shot(name, eye, to, fov=75):
    if ONLY and name[0] not in ONLY.split(","):
        return
    c.fov_angle = fov
    cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, to), False, False)
    for _ in range(8):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(12):
        c.capture_scene()
    RL.export_render_target(world, rt, OUT, name + ".png")


def at(x, y, up):
    return V(CX + x, CY + y, ground(CX + x, CY + y) + up)


shot("a_lane", at(-60, -760, 168), at(-60, 0, 40), 80)                                           # as he sees it himself
q = min(cut, key=lambda t: abs(t[0] - CX - 140) + abs(t[1] - CY + 650))      # where the sun reaches the ground
g = ground(q[0], q[1])
shot("b_stubble", V(q[0] - 70, q[1] - 120, g + 120), V(q[0], q[1], g + 8), 55)
shot("c_face", V(q[0] - 20, q[1] - 62, g + 62), V(q[0] + 10, q[1], g + 10), 50)
e = (CX - 60, CY + 1.62 * STEP)                                                                  # stubble right beside standing corn
shot("d_edge", V(e[0], e[1] - 330, ground(*e) + 150), V(e[0], e[1] + 40, ground(*e) + 50), 70)
t = tops[len(tops) // 2]
p = t.get_actor_location()
shot("e_lying", V(p.x - 210, p.y - 150, p.z + 130), V(p.x, p.y + 70, p.z + 8), 70)
k = min(range(len(cut)), key=lambda i: abs(cut[i][0] - CX - 40) + abs(cut[i][1] - CY + 700) + (0 if i % 4 == 1 else 9999))
q = cut[k]                                                                                       # the cut ends of what lies, seen from its feet
g = ground(q[0], q[1])
shot("h_ends", V(q[0] + 95, q[1] - 85, g + 75), V(q[0] - 10, q[1] + 15, g + 18), 60)

# one cluster while it is cut: the burst and the fall as the game plays them (CornfieldMowing.cpp: PlayCut, ToppledAt)
ns = unreal.load_asset("/Game/FX/NS_Sickle_CornCut")
if ns and (not ONLY or "n" in ONLY.split(",")):
    q = min(cut, key=lambda t: abs(t[0] - CX - 140) + abs(t[1] - CY + 420))
    for a in tops:
        if (a.get_actor_location() - V(q[0], q[1], a.get_actor_location().z)).length() < 300:
            a.static_mesh_component.set_visibility(False)
    g, way = ground(q[0], q[1]), 60.0
    top = put("CornCutTop", *q)
    n = unreal.NiagaraFunctionLibrary.spawn_system_at_location(world, ns, V(q[0], q[1], g - 4 + 45), R(0, 0, 0), V(1, 1, 1), False, False, unreal.NCPoolMethod.NONE, False)
    t0 = time.time()
    while not n.is_active() and time.time() - t0 < 60:                                           # it may have to be compiled first
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        n.activate(True)
        time.sleep(0.2)
    n.set_variable_vec3("Dir", V(math.cos(math.radians(way)), math.sin(math.radians(way)), 0))
    n.set_variable_float("Amount", 1.0)
    age = 0.0
    for t in (0.1, 0.4, 0.9, 1.3, 1.75):
        steps = round((t - age) * 60)
        n.advance_simulation(steps, 1 / 60)
        age = t
        down = min(1.0, (t / 0.62) ** 2.1)
        lay(top, *q, way, 86 * down, down)
        log("burst at %.2f s: active %s" % (t, n.is_active()))
        shot("n_burst_%03d" % round(t * 100), V(q[0] - 300, q[1] - 70, g + 158), V(q[0], q[1] + 25, g + 62), 62)
        shot("n_near_%03d" % round(t * 100), V(q[0] - 30, q[1] - 185, g + 150), V(q[0] + 15, q[1], g + 45), 70)
unreal.load_module("StaticMeshEditor")
SM = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
for m in ("DenseCornCluster", "CornStubble", "CornCutTop"):
    log("%s screens %s" % (m, [round(v, 3) for v in SM.get_lod_screen_sizes(MESH[m])]))
for m in (FARM + "Materials/M_Farm_CornCut", FARM + "Materials/M_Farm_CornGreen_Wind", "/Game/FX/M_Sickle_Burst"):
    if unreal.EditorAssetLibrary.does_asset_exist(m):
        st = unreal.MaterialEditingLibrary.get_statistics(unreal.load_asset(m))
        log("%s pixel %s vertex %s samplers %s" % (m.rsplit("/", 1)[1], st.num_pixel_shader_instructions, st.num_vertex_shader_instructions, st.num_samplers))
# the standing cluster against stubble and top put together: the swap must not be seen
pair = [(-150, "whole"), (150, "parts")]
for a in A.get_all_level_actors():
    if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh in MESH.values():
        a.set_actor_hidden_in_game(True)
        a.static_mesh_component.set_visibility(False)
for dx, what in pair:
    if what == "whole":
        put("DenseCornCluster", CX + dx, CY, 30, 1.27, 0.79)
    else:
        put("CornStubble", CX + dx, CY, 30, 1.27, 0.79)
        put("CornCutTop", CX + dx, CY, 30, 1.27, 0.79, CUT * 0.79)
shot("f_swap", at(0, -420, 140), at(0, 0, 105), 72)
shot("g_far", at(0, -1500, 170), at(0, 0, 100), 40)
# leaves close up: what fell beside a standing cluster, from two sides, and its top upright beside it
if not ONLY or "p" in ONLY.split(","):
    for a in A.get_all_level_actors():
        if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh in MESH.values():
            a.static_mesh_component.set_visibility(False)
    put("DenseCornCluster", CX - 130, CY, 30, 1.27, 0.79)
    put("CornStubble", CX + 90, CY, 30, 1.27, 0.79)
    t = put("CornCutTop", CX + 90, CY, 30, 1.27, 0.79)
    g = ground(CX, CY)
    t.set_actor_location(V(CX + 90, CY, g - 4 + CUT * 0.79), False, False)
    shot("p_upright_a", V(CX - 20, CY - 235, g + 125), V(CX - 20, CY, g + 110), 78)
    shot("p_upright_b", V(CX - 20, CY + 235, g + 125), V(CX - 20, CY, g + 110), 78)
    lay(t, CX + 40, CY, 30, 1.27, 0.79, 90.0)
    shot("p_lying_a", V(CX - 70, CY + 60, g + 105), V(CX + 35, CY + 110, g + 25), 70)
    shot("p_lying_b", V(CX + 135, CY + 140, g + 100), V(CX + 30, CY + 95, g + 25), 70)
    shot("p_lying_c", V(CX + 100, CY + 20, g + 62), V(CX + 40, CY + 100, g + 28), 62)
if opt.get("quit"):
    log("pictures taken")
    unreal.SystemLibrary.quit_editor()
