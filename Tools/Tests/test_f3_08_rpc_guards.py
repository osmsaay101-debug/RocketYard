# F3-08 - after CH_Prisoner was split into components, the moved server RPCs still refuse bad requests. The CLIENT
# sends each request the way a modified client could (through its own prisoner's components); the server's copy of
# that prisoner must not change: carrying from too far or a non-carryable actor, an out-of-range tool slot, an
# upgrade without materials or for a tool that does not exist, and a burst of swings inside the swing cooldown.
import os, sys, math, json, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
TRACE = getattr(unreal.TraceTypeQuery, "ECC_VISIBILITY", None) or unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
S = {"drive": None, "sprint": False, "seg": None, "samples": {}, "states": {0: [], 1: []}, "frames": 0, "clock": 0.0}


SUBJECT, VIEWER = 1, 0  # the client's prisoner is driven, the host watches it


def host_in(k):
    """The driven (client's) prisoner as seen in world k."""
    me = T.pawn(SUBJECT)
    if k == SUBJECT:
        return me
    name = me.player_state.get_player_name() if me and me.player_state else None
    for a in T.actors(k, unreal.CH_Prisoner):
        if a != T.pawn(k) and a.player_state and a.player_state.get_player_name() == name:
            return a
    return None


def anim(k):
    p = host_in(k)
    return p.mesh.get_anim_instance() if p else None


def trace(w, a, b, ignore):
    hit = unreal.SystemLibrary.line_trace_single(w, a, b, TRACE, False, ignore, unreal.DrawDebugTrace.NONE, True)
    if hit and hit.to_tuple()[0]:
        return hit.to_tuple()
    return None


def ground_z(w, x, y, z_from, ignore):
    h = trace(w, unreal.Vector(x, y, z_from + 300), unreal.Vector(x, y, z_from - 1500), ignore)
    return h[4].z if h else None  # impact point


CLIENT = 1


def me():
    return T.pawn(CLIENT)


def server_copy():
    return host_in(0)


def tools(p):
    return p.get_tools_component()


def send(comp, command):
    """Calls the RPC on the client's component, outside the script guard, like a key press would."""
    unreal.RYTestLibrary.call_later(comp, command, 0.0)


def s_setup():
    S["near"] = None
    p = server_copy()
    loc = p.get_actor_location()
    fwd = p.get_actor_forward_vector()
    mesh = unreal.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")
    for key, dist in (("near", 110.0), ("far", 900.0)):
        a = unreal.RYTestLibrary.spawn_actor_for_test(p, unreal.ItemPickupActor, loc + fwd * dist + unreal.Vector(0, 0, 20), unreal.Rotator(0, 0, 0))
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            c.set_static_mesh(mesh)
        S[key + "_server"] = a
    T.log("spawned test items at 110 and 900 cm in front of the client's prisoner")


def client_copy(server_actor):
    loc = server_actor.get_actor_location()
    best = None
    for a in T.actors(CLIENT, unreal.ItemPickupActor):
        d = (a.get_actor_location() - loc).length()
        if d < 60 and (best is None or d < best[0]):
            best = (d, a)
    return best[1] if best else None


def carried():
    return server_copy().get_carry_component().get_carried_actor()


def s_carry_far():
    far = client_copy(S["far_server"])
    T.check("client sees the far test item", far is not None, "")
    if far:
        send(me().get_carry_component(), "Server_AttachCarriedActor %s" % far.get_path_name())


def check_not_carried(what):
    def go():
        c = carried()
        T.check("server refuses to carry %s" % what, c is None, "carried=%s" % (c.get_name() if c else None))
    return go


def s_carry_guard():
    guards = T.actors(CLIENT, unreal.AI_GuardPatrol)
    if guards:
        send(me().get_carry_component(), "Server_AttachCarriedActor %s" % guards[0].get_path_name())


def s_carry_near():
    near = client_copy(S["near_server"])
    T.check("client sees the near test item", near is not None, "")
    if near:
        send(me().get_carry_component(), "Server_AttachCarriedActor %s" % near.get_path_name())


def check_carried():
    c = carried()
    T.check("server carries a nearby carryable item (normal use still works)", c is not None and c == S["near_server"], "carried=%s" % (c.get_name() if c else None))
    cc = me().get_carry_component().get_carried_actor()
    T.check("the client sees it carried too", cc is not None, "client carried=%s" % (cc.get_name() if cc else None))
    send(me().get_carry_component(), "Server_DropCarriedActor")


def slot():
    return tools(server_copy()).get_editor_property("equipped_tool_slot")


def s_slot(n):
    def go():
        send(tools(me()), "Server_EquipToolSlot %d" % n)
    return go


def check_slot(n, want):
    def go():
        T.check("tool slot %d (no such tool) does no harm on the server" % n, slot() == want, "server slot=%s" % slot())
    return go


def s_upgrade(i):
    def go():
        S["lv_before"] = [server_copy().get_tool_level(k) for k in range(4)]
        send(tools(me()), "Server_UpgradeTool %d" % i)
    return go


def check_upgrade(i):
    def go():
        lv = [server_copy().get_tool_level(k) for k in range(4)]
        T.check("upgrade of tool %d refused (no materials / no such tool)" % i, lv == S["lv_before"], "levels %s -> %s" % (S["lv_before"], lv))
    return go


def stamina():
    return server_copy().get_stamina_component().get_current_stamina()


def s_swings(n):
    def go():
        S["st_before"] = stamina()
        for _ in range(n):
            send(tools(me()), "Server_SwingTool")
    return go


def measure_swings(n):
    def go():
        d = S["st_before"] - stamina()
        S["drop_%d" % n] = d
        T.log("%d swing request(s) in one frame: server stamina %.1f -> %.1f (drop %.1f)" % (n, S["st_before"], stamina(), d))
    return go


def check_swings():
    d1, d5 = S.get("drop_1", 0.0), S.get("drop_5", 0.0)
    T.check("one swing costs stamina on the server", d1 > 0.5, "drop %.1f" % d1)
    T.check("five swing requests in one frame count as one (swing cooldown)", 0.5 < d5 < 1.5 * d1, "one: %.1f, five: %.1f" % (d1, d5))


# G-176: contraband is not carried past the bars in the hands, and nothing leaves the bag of somebody who is knocked down
def s_carry_contraband():
    S["near_server"].set_editor_property("is_contraband", True)
    S["near_server"].set_actor_location(server_copy().get_actor_location() + server_copy().get_actor_forward_vector() * 110.0, False, True)


def s_send_contraband():
    near = min(T.actors(CLIENT, unreal.ItemPickupActor), key=lambda a: (a.get_actor_location() - me().get_actor_location()).length())
    send(me().get_carry_component(), "Server_AttachCarriedActor %s" % near.get_path_name())


def bag():
    return [str(i.item_id) for i in server_copy().get_stash_component().get_editor_property("secret_stash")]


def s_tased():
    it = unreal.InventoryItemData()
    for key, value in (("item_id", "Diamond"), ("display_name", "Elmas"), ("category", unreal.ItemCategory.CONTRABAND), ("quantity", 1)):
        it.set_editor_property(key, value)
    server_copy().get_stash_component().add_contraband_item(it)
    server_copy().apply_taser_stun(2.0)


def s_drop_from_bag():
    slot_of = [i.slot_index for i in server_copy().get_stash_component().get_editor_property("secret_stash") if str(i.item_id) == "Diamond"]
    S["dropped"] = slot_of[0]
    send(me().get_stash_component(), "Server_DropItemFromSlot %d 1" % slot_of[0])


def check_bag(has, what):
    def go():
        T.check(what, ("Diamond" in bag()) == has, str(bag()))
    return go


steps = [(3.0, s_setup), (1.5, s_carry_far), (1.0, check_not_carried("an item 9 m away")),
         (0.0, s_carry_guard), (1.0, check_not_carried("a guard (not carryable)")),
         (0.0, s_carry_near), (1.0, check_carried), (1.0, s_slot(99)), (0.8, check_slot(99, 1)), (0.0, s_slot(-5)), (0.8, check_slot(-5, 0)),
         (0.0, s_upgrade(0)), (0.8, check_upgrade(0)), (0.0, s_upgrade(7)), (0.8, check_upgrade(7)),
         (0.0, s_slot(1)), (3.0, s_swings(1)), (0.25, measure_swings(1)), (3.0, s_swings(5)), (0.25, measure_swings(5)), (0.0, check_swings),
         (0.0, s_carry_contraband), (1.0, s_send_contraband), (1.0, check_not_carried("contraband")),
         (0.0, s_tased), (0.6, s_drop_from_bag), (0.8, check_bag(True, "knocked down he cannot throw it out of his bag")),
         (8.0, s_drop_from_bag), (1.0, check_bag(False, "standing again he can (normal use still works)"))]

T.run("f3_08_rpc_guards", steps)
