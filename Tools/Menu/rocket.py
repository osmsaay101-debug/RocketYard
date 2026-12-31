# G-357: the rocket in its cave, the camera glides round in one loop of 16 s (G-283 stood still)
# env MENU_FRAMES = pictures to take (510 = the loop and its 30 to blend), MENU_STEP = film frames from one to the next (60 = eight looks along the way)
exec(open(S0 + "/lib.py", encoding="utf-8").read())
LOOP, STEP = 480, int(os.environ.get("MENU_STEP", 1))
_shot = shot
def rk(x, y, z):                 # rocket space, not that of the actor
    return [c for c in one(unreal.RocketSiteBase).get_components_by_class(unreal.SceneComponent) if c.get_name() == "PadRoot"][0].get_world_transform().transform_location(V(x, y, z)).to_tuple()
def way(k):
    """camera at film frame k: angle round the rocket, distance, height; where it looks. Only cosines: the camera rests softly at both
    ends of its way, and the film starts over during such a rest, because the player's picture holds there for about 0.2 s"""
    w = 2 * math.pi * k / LOOP; c1, c2 = math.cos(w), math.cos(2 * w)
    a = 160 - 13 * c1; r = 945 - 35 * c2; z = 60 - 60 * c1; t = 5; h = 468 - 14 * c1    # t: how far right of the middle the rocket stands clear of the menu's logo and boards
    q = math.radians(a); p = q + math.pi + math.radians(t); c = (r * math.cos(q), r * math.sin(q))
    return rk(c[0], c[1], z), rk(c[0] + r * math.cos(p), c[1] + r * math.sin(p), h), 73
def lantern(k):                   # the lantern on the post swings: its light and the shadows move; once round in 4 s
    k /= 30.0; a = 2 * math.pi * k / 4; s = 26 * math.sin(a); f = 1 + .05 * math.sin(2 * math.pi * k * 3.5) + .04 * math.sin(2 * math.pi * k * 5.25)
    S["lamp"].set_actor_location(V(*rk(-335 + s * .7, 335 + s * .7, 225 - 4 * math.cos(2 * a))), False, True); S["lamp"].point_light_component.set_intensity(3800 * f)
def shot(n):
    k = int(n[-4:]) * STEP; lantern(k); eye(*way(k - 30)); _shot(n)          # loop.py starts the film at picture 30
def lamp():
    a = L.spawn_actor_for_test(pc().get_controlled_pawn(), unreal.PointLight, V(*rk(-335, 335, 225)), R()); c = a.point_light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE); c.set_light_color(unreal.LinearColor(1, .62, .3)); c.set_attenuation_radius(1500); c.set_cast_shadows(True); c.set_intensity(3800); S["lamp"] = a
add(0, lambda: L.call_later(pc(), "Server_AdminAction CompleteRocket", 0.0)); add(4, grade, True, 1.04, 1.08)
add(0, preset, "AUTO_RUNTIME"); add(0, night); add(12, onesun); add(0.5, lamp)
add(0, lambda: unreal.WidgetLayoutLibrary.remove_all_widgets(world()))
add(0, lambda: now(lambda: filming("Rocket", *way(-30), frames=int(os.environ.get("MENU_FRAMES", 510)), settle=4)))
