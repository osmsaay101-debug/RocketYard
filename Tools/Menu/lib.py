import math
def floor(x, y, top=1500, low=-400):
    h = unreal.SystemLibrary.line_trace_single(world(), V(x, y, top), V(x, y, low), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z if h and h.to_tuple()[0] else -999
def now(*f):                       # steps known only now, before the rest
    rest, S["todo"] = S["todo"], []
    for g in f: g()
    S["todo"] += rest
def sit(at, yaw, look, anim="Rigged/Anim_Prisoner_V3_Sit_Bar", start=0.0, lift=14):
    a = person(at, yaw, anim, look, 0, start)
    def fit():
        k = a.skeletal_mesh_component
        names = [str(k.get_bone_name(i)) for i in range(k.get_num_bones())]
        hip = [n for n in names if "hip" in n.lower() or "pelvis" in n.lower()][0]
        h = k.get_socket_location(hip); log("hip %s %s at %s" % (hip, h, at))
        a.add_actor_world_offset(V(0, 0, at[2] + lift - h.z), False, True)
    S["todo"].insert(0, (0.6, fit, ())); return a
def frame(P, yaw, fwd, right, up, fov=60, tilt=0.0):
    """camera so that P stands fwd in front and right of the middle"""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    at = (P[0] - fwd * c + right * s, P[1] - fwd * s - right * c, P[2] + up)
    return at, (at[0] + 1000 * c, at[1] + 1000 * s, at[2] + 1000 * math.tan(math.radians(tilt))), fov
S["men"] = []
def friends(n=3):
    G.set_force_disable_splitscreen(world(), True)
    S["men"] = []
    for i in range(1, n + 1):
        c = G.create_player(world(), -1, True); log("player %s" % c)
def gather():
    for i in range(1, 4):
        c = G.get_player_controller(world(), i)
        if c and c.get_controlled_pawn():
            p = c.get_controlled_pawn(); c.set_ignore_move_input(True); p.set_actor_enable_collision(False)
            p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_NONE); p.character_movement.set_component_tick_enabled(False)
            p.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True); S["men"].append(p)
    unreal.WidgetLayoutLibrary.remove_all_widgets(world()); log("%d men" % len(S["men"]))
def pose(i, at, yaw, anim, start=0.0, hip=None):
    G.get_player_controller(world(), i + 1).set_control_rotation(R(roll=0, pitch=0, yaw=yaw))
    p = S["men"][i]; p.set_actor_location_and_rotation(V(at[0], at[1], at[2] + 92), R(roll=0, pitch=0, yaw=yaw), False, True)
    k = p.mesh; k.play_animation(unreal.load_asset("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_" + anim), True); k.set_position(start, False)
    if hip is not None:
        def fit():
            h = k.get_socket_location("Hips"); p.add_actor_world_offset(V(at[0] - h.x, at[1] - h.y, at[2] + hip - h.z), False, True)
        S["todo"].insert(0, (0.5, fit, ()))
def onesun():
    for a in G.get_all_actors_of_class(world(), unreal.IslandAtmosphereController): a.celestial_sun.static_mesh_component.set_visibility(False, True); a.celestial_sun.static_mesh_component.set_cull_distance(1.0)
EX, EY, EZ = 19450, -14730, 155
def bench(dx=-420):
    for i, (st, a) in enumerate(((0.0, 86), (1.4, 97), (2.6, 90))): pose(i, (EX + dx - i * 95, EY - 6, EZ), a, "Sit_Bar", st, 36)
def rk(x, y, z): return one(unreal.RocketSiteBase).get_actor_transform().transform_location(V(x, y, z)).to_tuple()
def lookers():
    for i, (x, y, st) in enumerate(((-760, -700, 0), (-840, -590, 1.2), (-930, -480, 2))):
        w = rk(x, y, 300); z = floor(w[0], w[1], w[2], -400); log("ground %s" % z)
        c = rk(0, 0, 0); pose(i, (w[0], w[1], z), math.degrees(math.atan2(c[1] - w[1], c[0] - w[0])), "Idle", st)
def decksit():
    for i, (a, st) in enumerate(((216, 0.0), (225, 1.4), (239, 2.6))):
        q = math.radians(a); w = rk(452 * math.cos(q), 452 * math.sin(q), 675); c = rk(0, 0, 675)
        pose(i, w, math.degrees(math.atan2(w[1] - c[1], w[0] - c[0])), "Sit_Bar", st, 30)
def grade(on, con=1.12, sat=1.12, gain=1.0, foc=0, fst=2.8):
    c=S["cam"].camera_component; p=unreal.PostProcessSettings()
    if on:
        for k,v in dict(color_contrast=unreal.Vector4(con,con,con,1),color_saturation=unreal.Vector4(sat,sat,sat,1),color_gain=unreal.Vector4(gain,gain,gain,1),vignette_intensity=.55,bloom_intensity=.9).items():
            p.set_editor_property("override_"+k,True); p.set_editor_property(k,v)
        if foc:
            for k,v in dict(depth_of_field_focal_distance=foc,depth_of_field_fstop=fst).items(): p.set_editor_property("override_"+k,True); p.set_editor_property(k,v)
    c.set_editor_property("post_process_settings",p); c.set_editor_property("post_process_blend_weight",1.0)
