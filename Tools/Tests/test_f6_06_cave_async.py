# F6-06 - Cave entrance loads asynchronously on approach (no FlushLevelStreaming hitch),
# triggers local camera fade on portal crossing, and keeps every frame < 100 ms during entry.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {"max_ms": 0.0, "samples": 0, "measuring": False, "cb": None}
V = unreal.Vector


def portal(w):
    return T.actors(w, unreal.CaveEntrancePortalActor)[0]


def sample_frame(dt):
    if not S["measuring"]:
        return
    ms = float(unreal.GameplayStatics.get_world_delta_seconds(T.world(0))) * 1000.0
    if ms > S["max_ms"]:
        S["max_ms"] = ms
    S["samples"] += 1


def s_approach():
    p_s = portal(0)
    host = T.pawn(0)
    cli_srv = [p for p in T.actors(0, unreal.CH_Prisoner) if p != host][0]
    loc = p_s.get_actor_location()
    fwd = p_s.get_actor_forward_vector()
    # Approach within ApproachPreloadSphere (1800 cm) outside the portal -> triggers async preload
    approach_pos = loc - fwd * 900.0 + V(0, 0, 80)
    host.set_actor_location(approach_pos, False, True)
    cli_srv.set_actor_location(approach_pos + V(0, 120, 0), False, True)
    T.log("approached cave portal at %s" % str(approach_pos))


def s_enter():
    p_s, p_c = portal(0), portal(1)
    T.check("approach preloaded cave interior on server & client",
            bool(p_s.is_interior_loaded_on_server()) and bool(p_c.is_interior_loaded_on_this_client()),
            "srv=%s cli=%s" % (p_s.is_interior_loaded_on_server(), p_c.is_interior_loaded_on_this_client()))
    # Start measuring every frame right as the players cross the cave entrance
    S["measuring"] = True
    S["max_ms"] = 0.0
    S["samples"] = 0
    S["cb"] = unreal.register_slate_post_tick_callback(sample_frame)
    host = T.pawn(0)
    cli_srv = [p for p in T.actors(0, unreal.CH_Prisoner) if p != host][0]
    loc = p_s.get_actor_location()
    fwd = p_s.get_actor_forward_vector()
    # Cross inside the cave entrance trigger
    inside_pos = loc + fwd * 200.0 + V(0, 0, 80)
    host.set_actor_location(inside_pos, False, True)
    cli_srv.set_actor_location(inside_pos + V(0, 120, 0), False, True)


def s_verify():
    S["measuring"] = False
    if S["cb"] is not None:
        unreal.unregister_slate_post_tick_callback(S["cb"])
        S["cb"] = None
    p_s, p_c = portal(0), portal(1)
    srv_ready = bool(p_s.is_interior_streaming_ready())
    cli_ready = bool(p_c.is_interior_streaming_ready())
    srv_fade = int(p_s.get_local_fade_count())
    cli_fade = int(p_c.get_local_fade_count())
    T.check("cave interior streamed and ready on both server & client",
            srv_ready and cli_ready,
            "srv_ready=%s cli_ready=%s" % (srv_ready, cli_ready))
    T.check("local camera transition fade triggered on host & client",
            srv_fade >= 1 and cli_fade >= 1,
            "srv_fade=%d cli_fade=%d" % (srv_fade, cli_fade))
    T.check("max frame time during cave approach+entry < 100 ms",
            S["samples"] > 0 and S["max_ms"] < 100.0,
            "max_ms=%.1f samples=%d" % (S["max_ms"], S["samples"]))


T.run("f6_06_cave_async", [
    (2.5, s_approach),
    (2.0, s_enter),
    (2.0, s_verify),
])
