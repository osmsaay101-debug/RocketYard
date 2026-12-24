"""
G-125: the new hut of the dorm's canteen (ADormCanteen puts it together; it is not in the map).

  import          textures, materials and meshes from SourceArt/Art/DormIsland/Canteen (made by Tools/Blender/build_dorm_canteen_g125.py)
                  only=SM_Kantin_Hut,..   just those meshes;  no names: everything
  shine           only how bright things are (inside=, goods=, lamps=, glow=)
  look out=C:/..  pictures by day and by night, the ground under it and what else stands there; nothing is saved
                  shots=whole,customer,..

What the class tells the meshes (custom primitive data): hut and goods 1 = open (1) or shut (0); shutter 0 = cm it is raised; chain 0 = cm it has run.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_dorm_canteen_g125.py import"
"""
import json
import os
import sys
import traceback

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as g36  # noqa: E402

V, R, M, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary
EAL, MEL, TSC = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.TextureCompressionSettings
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
DEST = "/Game/Art/DormIsland/Canteen"
SPOT = (10640.0, -17400.0, 441.0)                                                  # ADormCanteen::Spot
FLOOR = (-115, 225, 205)                                                           # back, front and half the width of what stands on the ground, cm
PRODUCTS = ("Samsun", "Maltepe", "RoketGold", "Mentol", "Kola", "Gazoz", "Enerji", "Rulo")      # rows of DT_Canteen
SHINE = {"MI_Kantin_Hut": {"LampLight": float(opt.get("lamps", 1.0))}, "MI_Kantin_Inside": {"SelfLight": float(opt.get("inside", 1.05))},
         "MI_Kantin_Goods": {"SelfLight": float(opt.get("goods", 1.15))}, "MI_Kantin_OldGoods": {"SelfLight": float(opt.get("goods", 1.15))}, "MI_Kantin_Glow": {"Glow": float(opt.get("glow", 1.3))}}

g36.SRC, g36.DEST, g36.MATS, g36.TEXS, g36.SETS = g36.ROOT + "SourceArt/Art/DormIsland/Canteen/", DEST, DEST, DEST, ()
g36.MESHES = {"SM_Kantin_Hut": (DEST, ((1.0, 1.0), (0.5, 0.45), (0.2, 0.20), (0.07, 0.08)), None), "SM_Kantin_Goods": (DEST, ((1.0, 1.0), (0.5, 0.50), (0.2, 0.25)), None),
              "SM_Kantin_Shutter": (DEST, ((1.0, 1.0), (0.4, 0.35), (0.12, 0.12)), None), "SM_Kantin_Chain": (DEST, ((1.0, 1.0), (0.45, 0.30), (0.2, 0.15)), None)}
g36.OTHER = {"M_KantinHut": DEST + "/MI_Kantin_Hut", "M_KantinInside": DEST + "/MI_Kantin_Inside", "M_Kantin_Glow": DEST + "/MI_Kantin_Glow", "M_Kantin_Glass": DEST + "/M_Kantin_Glass",
             "M_KantinGoods": DEST + "/MI_Kantin_Goods", "M_CanteenGoods": DEST + "/MI_Kantin_OldGoods"}
OWN = {"SM_Kantin_Shutter": "M_Kantin_Shutter", "SM_Kantin_Chain": "M_Kantin_Chain"}    # they share the pictures of the hut


def say(m):
    unreal.log_warning("VV " + m)


class InPlace:
    """The canteen's class holds the meshes: they are written over and never deleted (deleting them stops the editor)"""

    def __getattr__(self, name):
        return (lambda path: True) if name == "delete_asset" else getattr(unreal.EditorAssetLibrary, name)


# -- materials -------------------------------------------------------------------------------------------------------
# Light of the three lamps over the counter (while it is open) and of the one over the back door (always), reckoned in the hut's own
# space instead of lights in the level. The shades let it go down only, the counter keeps it off the wall below.
LAMPS = """
const float3 At[4] = { float3(93, -80, 207), float3(93, 0, 207), float3(93, 80, 207), float3(-113, 0, 202) };
float Sum = 0;
for (int i = 0; i < 4; i++)
{
    float3 D = At[i] - P;
    float R2 = dot(D, D), Rl = 1.0 / sqrt(R2);
    float Down = smoothstep(0.02, 0.45, D.z * Rl);
    float Lit = saturate(dot(N, D) * Rl * 0.9 + 0.1) * Down * 5200.0 / (R2 + 900.0);
    if (i < 3) Lit *= Open * (P.x > 30 ? 1.0 : 0.0) * (P.z > 101 || P.x > 95 ? 1.0 : 0.0);
    else Lit *= (P.x < -92 ? 0.55 : 0.0);
    Sum += Lit;
}
float Up = saturate(0.35 - 0.65 * N.z) * smoothstep(185, 90, abs(P.y)) * smoothstep(55, 70, P.x) * smoothstep(165, 130, P.x) * smoothstep(185, 205, P.z) * smoothstep(262, 235, P.z);
return Sum + Open * Up * 0.16;
"""
# How far a point of the chain moves when the loop runs on by S: UV1 = (along the loop, out from its middle), UV2.x = across; cm. The import turns V round.
RUN = """
const float Gap = %(gap).4f, Strand = %(strand).4f, Two = %(link).4f;
float S = frac(-Run / Two) * Two;
float3 At[2];
for (int i = 0; i < 2; i++)
{
    float T = Loop.x + (i == 0 ? 0.0 : S), O = Gap + 1.0 - Loop.y, Bow = 3.14159265 * Gap;
    if (T < Strand) At[i] = float3(0, -O, -T);
    else if (T < Strand + Bow) { float A = (T - Strand) / Gap; At[i] = float3(0, -O * cos(A), -Strand - O * sin(A)); }
    else At[i] = float3(0, O, -Strand + (T - Strand - Bow));
}
return At[1] - At[0];
"""


def scalar(g, name, value, data=None):
    more = dict(use_custom_primitive_data=True, primitive_data_index=data) if data is not None else {}
    return g.node("ScalarParameter", parameter_name=name, default_value=value, **more)


def mul(g, a, b, pa="", pb=""):
    return g.node("Multiply", ("A", a, pa), ("B", b, pb))


def custom(g, code, size, **inputs):
    n = g.node("Custom", code=code, output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size))
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    n.set_editor_property("inputs", pins)
    for name, (src, out) in inputs.items():
        assert MEL.connect_material_expressions(src, out, n, name), name
    return n


def baked(g, t):
    """Base colour, normal, rough and metal from a baked set; returns the colour"""
    bc, n, orm = g.tex("BC", t["BC"], "COLOR"), g.tex("N", t["N"], "NORMAL"), g.tex("ORM", t["ORM"], "MASKS")
    g.out(bc, "BASE_COLOR", "RGB")
    g.out(n, "NORMAL", "RGB")
    g.out(orm, "AMBIENT_OCCLUSION", "R")
    g.out(orm, "ROUGHNESS", "G")
    g.out(mul(g, orm, scalar(g, "Metal", 0.45), "B"), "METALLIC")                    # there is hardly anything to be reflected here: bare metal would be black in the shade
    return bc


def turned(g, src, a, b):
    """A direction from one space into another: WORLD, LOCAL"""
    return g.node("Transform", ("", src, ""), transform_source_type=getattr(unreal.MaterialVectorCoordTransformSource, "TRANSFORMSOURCE_" + a),
                  transform_type=getattr(unreal.MaterialVectorCoordTransform, "TRANSFORM_" + b))


def make(name, work, **props):
    """The class holds the meshes and they hold their materials: emptying a material that is there stops the editor. To make one anew delete its file first."""
    if EAL.does_asset_exist(DEST + "/" + name):
        return unreal.load_asset(DEST + "/" + name)
    g = g36.Graph(name, **props)
    work(g)
    say("made " + name)
    return g.save()


def materials(tex, light):
    colour = lambda g, n, *c: g.node("VectorParameter", parameter_name=n, default_value=unreal.LinearColor(*c, 1.0))

    # At night no light reaches the front, and the shutter is what everybody sees then: a trace of blue so that it is not a black hole
    dusk = lambda g: mul(g, colour(g, "DuskColour", 0.42, 0.62, 1.0), scalar(g, "Dusk", 0.09))

    def outside(g):
        bc = baked(g, tex["KantinHut"])
        n = turned(g, g.node("PixelNormalWS"), "WORLD", "LOCAL")
        lit = custom(g, LAMPS, 1, P=(g.node("LocalPosition"), ""), N=(n, ""), Open=(scalar(g, "Open", 0.0, 1), ""))
        lamp = mul(g, mul(g, colour(g, "LampColour", 1.0, 0.72, 0.42), lit), scalar(g, "LampLight", 1.0))
        g.out(mul(g, bc, g.node("Add", ("A", lamp, ""), ("B", dusk(g), "")), "RGB"), "EMISSIVE_COLOR")

    def inside(g):                                                                 # the light of its own lamps is baked: picture x light
        bc = baked(g, tex["KantinInside"])
        own = mul(g, scalar(g, "Open", 0.0, 1), scalar(g, "SelfLight", 0.95))
        g.out(mul(g, mul(g, bc, g.tex("Light", light, "COLOR"), "RGB", "RGB"), own), "EMISSIVE_COLOR")

    def goods(g):                                                                  # the same, with the light in the colours of the vertices
        bc = baked(g, tex["KantinGoods"])
        own = mul(g, scalar(g, "Open", 0.0, 1), scalar(g, "SelfLight", 1.15))
        v = g.node("Power", ("Base", g.node("VertexColor"), ""), const_exponent=2.2)
        g.out(mul(g, mul(g, bc, v, "RGB"), own), "EMISSIVE_COLOR")

    def glow(g):                                                                   # where a face lies in the UVs says what it is: see glow() in the Blender script
        code = """
float K = UV.x > 0.5 ? 1.0 : Open;
float V = 1.0 - UV.y;
float3 C = V < 0.33 ? Warm : (V < 0.67 ? Cool : float3(0, 0, 0));
return C * K * Glow;"""
        uv = g.node("TextureCoordinate")
        g.out(custom(g, code, 3, UV=(uv, ""), Open=(scalar(g, "Open", 0.0, 1), ""), Warm=(colour(g, "Warm", 1.0, 0.52, 0.17), ""), Cool=(colour(g, "Cool", 0.62, 0.85, 1.0), ""), Glow=(scalar(g, "Glow", 1.6), "")), "EMISSIVE_COLOR")
        g.out(custom(g, "return 1.0 - UV.y > 0.67 ? float3(0.10, 0.09, 0.08) : float3(0.62, 0.56, 0.44);", 3, UV=(uv, "")), "BASE_COLOR")
        g.out(g.node("Constant", r=0.35), "ROUGHNESS")

    def glass(g):                                                                  # two slanting streaks
        code = "float D = UV.x + UV.y * 1.1; return 0.045 + 0.10 * (smoothstep(0.60, 0.64, D) - smoothstep(0.92, 0.96, D)) + 0.07 * (smoothstep(1.02, 1.04, D) - smoothstep(1.10, 1.12, D));"
        open_ = scalar(g, "Open", 0.0, 1)
        g.out(custom(g, code, 1, UV=(g.node("TextureCoordinate"), "")), "OPACITY")
        g.out(mul(g, colour(g, "Tint", 0.55, 0.72, 0.80), open_), "EMISSIVE_COLOR")

    def shutter(g):                                                                # what is above the edge of its box is rolled up in there
        g.out(mul(g, baked(g, tex["KantinHut"]), dusk(g), "RGB"), "EMISSIVE_COLOR")
        g.out(custom(g, "return P.z + Raised > 0.0 ? 0.0 : 1.0;", 1, P=(g.node("LocalPosition"), ""), Raised=(scalar(g, "Raised", 0.0, 0), "")), "OPACITY_MASK")

    def chain(g):
        g.out(mul(g, baked(g, tex["KantinHut"]), colour(g, "Light", 0.40, 0.31, 0.21), "RGB"), "EMISSIVE_COLOR")      # it hangs in the light of the bulbs
        way = custom(g, RUN % json.load(open(g36.SRC + "chain_g125.json")), 3, Loop=(g.node("TextureCoordinate", coordinate_index=1), ""), Run=(scalar(g, "Run", 0.0, 0), ""))
        g.out(turned(g, way, "LOCAL", "WORLD"), "WORLD_POSITION_OFFSET")

    G = g36.instance
    G("MI_Kantin_Hut", make("M_Kantin_Outside", outside), tex["KantinHut"], SHINE["MI_Kantin_Hut"])
    G("MI_Kantin_Inside", make("M_Kantin_Inside", inside), {**tex["KantinInside"], "Light": light}, SHINE["MI_Kantin_Inside"])
    lit = make("M_Kantin_Goods", goods)
    G("MI_Kantin_Goods", lit, tex["KantinGoods"], SHINE["MI_Kantin_Goods"])
    G("MI_Kantin_OldGoods", lit, {k: unreal.load_asset("%s/T_CanteenGoods_%s" % (DEST, k)) for k in ("BC", "N", "ORM")}, SHINE["MI_Kantin_OldGoods"])
    G("MI_Kantin_Glow", make("M_Kantin_Glow", glow), {}, SHINE["MI_Kantin_Glow"])
    make("M_Kantin_Glass", glass, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    make("M_Kantin_Shutter", shutter, blend_mode=unreal.BlendMode.BLEND_MASKED)
    make("M_Kantin_Chain", chain)


def do_import():
    g36.EAL = InPlace()
    only = opt["only"].split(",") if "only" in opt else list(g36.MESHES)
    if "only" not in opt or "tex" in opt:
        tex = {}
        for n in ("KantinHut", "KantinInside", "KantinGoods"):
            tex[n] = {}
            for k in ("BC", "N", "ORM"):
                t = tex[n][k] = g36.texture("T_%s_%s" % (n, k))
                if n == "KantinInside" and k != "BC":                              # seen from two metres and more
                    t.set_editor_property("max_texture_size", 2048)
                    EAL.save_loaded_asset(t, False)
        light = g36.task(g36.SRC + "Textures/T_KantinInside_L.png", DEST, "T_KantinInside_L")
        light.set_editor_property("compression_settings", TSC.TC_BC7)              # soft ramps, no blocks
        light.set_editor_property("srgb", True)
        EAL.save_loaded_asset(light, False)
        materials(tex, light)
    g36.do_import(only)
    sm = g36.editor()
    for n in only:
        mesh = unreal.load_asset(DEST + "/" + n)
        slots = [str(m.material_slot_name) for m in mesh.static_materials]
        if n in OWN:
            mesh.set_material(0, unreal.load_asset(DEST + "/" + OWN[n]))
        if n == "SM_Kantin_Chain":                                                 # its UVs are centimetres along the loop
            s = sm.get_lod_build_settings(mesh, 0)
            s.set_editor_property("use_full_precision_u_vs", True)
            sm.set_lod_build_settings(mesh, 0, s)
        for lod in range(sm.get_lod_count(mesh)):
            for i in range(mesh.get_num_sections(lod)):
                if n == "SM_Kantin_Chain" or slots[sm.get_lod_material_slot(mesh, lod, i)] in ("M_Kantin_Glow", "M_Kantin_Glass"):
                    sm.enable_section_cast_shadow(mesh, False, lod, i)
        if n == "SM_Kantin_Chain":
            mesh.set_editor_property("positive_bounds_extension", V(0, 0, 8))
            mesh.set_editor_property("negative_bounds_extension", V(0, 0, 8))
        EAL.save_loaded_asset(mesh, False)
        g36.describe(n, mesh, sm)


def shine(save):
    for name, its in SHINE.items():
        mi = unreal.load_asset(DEST + "/" + name)
        for k, v in its.items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, v)
        MEL.update_material_instance(mi)
        if save:
            say("%s %s, saved %s" % (name, its, EAL.save_loaded_asset(mi, False)))


# -- pictures --------------------------------------------------------------------------------------------------------
def ground(world, name, x0, x1, half, ignore):
    zs = {}
    for i in range(7):
        for j in range(-3, 4):
            x, y = SPOT[0] + x0 + (x1 - x0) * i / 6, SPOT[1] + half * j / 3
            h = unreal.SystemLibrary.line_trace_single(world, V(x, y, 760), V(x, y, 0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
            if h:
                zs[(round(x), round(y))] = (h.to_tuple()[4].z, h.to_tuple()[9].get_actor_label() if h.to_tuple()[9] else "?")
    z = [v[0] for v in zs.values()]
    say("%s: ground %.1f..%.1f (%d points) on %s; the hut stands at %.0f" % (name, min(z), max(z), len(z), sorted({v[1] for v in zs.values()}), SPOT[2]) if z else name + ": NO GROUND FOUND")


def look(world, out):
    A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    hut = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.DormCanteen"), V(*SPOT), R())
    parts = {c.get_name(): c for c in hut.get_components_by_class(unreal.PrimitiveComponent)}
    places = json.load(open(g36.SRC + "places_g125.json"))
    if opt.get("alone"):
        parts["Keeper"].set_visibility(False)

    def state(up, chained, lift=-1):
        said = hut.debug_picture(up, chained, None, 0.5)
        for i, name in enumerate(PRODUCTS):                                        # the table may still have the old places
            p, on = places[name], 1.0 if i == lift else 0.0
            c = parts["Product_%d" % i]
            c.set_relative_location(V(p[0] + 5 * on, p[1], p[2] + 2.5 * on), False, False)
            c.set_custom_primitive_data_float(0, on)
        if opt.get("raise") and up >= 1:                                                       # another height than the class has
            parts["Shutter"].set_relative_location(V(56, 0, 206 + float(opt["raise"])), False, False)
            parts["Shutter"].set_custom_primitive_data_float(0, float(opt["raise"]))
        return said
    say(state(1, 0))
    o, e = hut.get_actor_bounds(False)
    say("the canteen reaches x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (o.x - e.x - SPOT[0], o.x + e.x - SPOT[0], o.y - e.y - SPOT[1], o.y + e.y - SPOT[1], o.z - e.z - SPOT[2], o.z + e.z - SPOT[2]))
    for a in A.get_all_level_actors():                                             # does anything else stand in it?
        o, e = a.get_actor_bounds(False)
        p, q = hut.get_actor_bounds(False)
        if a != hut and max(e.x, e.y) < 1500 and e.x > 0 and all(abs(getattr(o, k) - getattr(p, k)) < getattr(e, k) + getattr(q, k) for k in "xyz"):
            say("the hut's box touches the box of %s (%s)" % (a.get_actor_label(), a.get_class().get_name()))
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.InstancedFoliageActor):
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            for i in range(c.get_instance_count() if c.static_mesh else 0):
                p = c.get_instance_transform(i, True).translation
                if FLOOR[0] - 45 < p.x - SPOT[0] < FLOOR[1] + 45 and abs(p.y - SPOT[1]) < FLOOR[2] + 45 and abs(p.z - SPOT[2]) < 300:
                    say("a plant close by: %s at %.0f %.0f" % (c.static_mesh.get_name(), p.x - SPOT[0], p.y - SPOT[1]))
    if any(k in opt for k in ("inside", "goods", "lamps", "glow")):
        shine(False)
    fill = A.spawn_actor_from_class(unreal.DirectionalLight, V(*SPOT), R(pitch=-25, yaw=165))    # without a window the sky hardly lights anything; only for the pictures
    fill.set_actor_label("OnlyForThePictures")
    fill.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    fill.light_component.set_cast_shadows(False)
    fill.light_component.set_editor_property("atmosphere_sun_light", False)
    cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1440, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    # name: eye, looks at, fov, night, shutter, keeper at the chain, lifted product
    shots = {
        "whole": ((760, -330, 172), (60, 0, 165), 60, 0, 1, 0, -1), "customer": ((190, 0, 180), (50, 0, 142), 90, 0, 1, 0, -1), "front": ((420, 60, 172), (60, 0, 175), 85, 0, 1, 0, -1),
        "left": ((165, 95, 180), (40, -30, 130), 80, 0, 1, 0, 1), "right": ((165, -95, 180), (40, 30, 130), 80, 0, 1, 0, 4), "goods_r": ((150, -50, 172), (42, -50, 122), 55, 0, 1, 0, -1), "goods_l": ((150, 50, 172), (42, 50, 122), 55, 0, 1, 0, -1),
        "inside_r": ((100, 60, 175), (-80, -110, 140), 80, 0, 1, 1, -1), "inside_l": ((100, -60, 175), (-80, 100, 130), 80, 0, 1, 0, -1), "yard": ((640, 1500, 187), (0, 0, 150), 75, 0, 1, 0, -1),
        "side_l": ((230, 480, 172), (0, 60, 125), 70, 0, 1, 0, -1), "side_r": ((230, -480, 172), (0, -60, 125), 70, 0, 1, 0, -1), "back": ((-480, -380, 200), (0, 0, 130), 70, 0, 1, 0, -1), "back2": ((-480, 380, 260), (0, 0, 150), 70, 0, 1, 0, -1),
        "step": ((420, 260, 90), (160, 0, 20), 65, 0, 1, 0, -1), "half": ((330, -60, 172), (50, 20, 160), 80, 0, 0.5, 1, -1), "shut": ((420, -150, 172), (60, 0, 165), 80, 0, 0, 1, -1), "chain": ((120, 60, 165), (42, 104, 160), 50, 0, 0.7, 1, -1),
        "night_whole": ((760, -330, 172), (60, 0, 165), 60, 1, 0, 1, -1), "night_front": ((420, -60, 172), (60, 0, 165), 85, 1, 0, 1, -1), "night_back": ((-480, -380, 200), (0, 0, 130), 70, 1, 0, 1, -1), "night_open": ((560, -250, 172), (60, 0, 165), 65, 1, 1, 0, -1),
        "top": ((60, 0, 1500), (61, 0, 0), 60, 0, 1, 0, -1)}
    was = None
    for name in opt["shots"].split(",") if "shots" in opt else shots:
        at, to, fov, night, up, chained, lift = shots[name]
        state(up, chained, lift)
        if night != was:
            was = night
            for a in A.get_all_level_actors():                                     # as IslandAtmosphereController has them in the morning and at night
                if a == fill:
                    a.light_component.set_intensity(0.0 if night else float(opt.get("fill", 1.1)))
                elif isinstance(a, unreal.DirectionalLight):
                    moon = a.actor_has_tag("MoonLight")
                    a.light_component.set_intensity((1.55 if moon else 0.0) if night else (0.0 if moon else 3.8))
                    a.set_actor_rotation((R(pitch=-44, yaw=130) if moon else R(pitch=16, yaw=25)) if night else R(pitch=-40, yaw=-100), False)
                if isinstance(a, unreal.SkyLight):
                    a.light_component.set_intensity(0.26 if night else 0.9)
                    a.light_component.recapture_sky()
        at, to = [V(*[s + d for s, d in zip(SPOT, p)]) for p in (at, to)]
        cap.set_actor_location_and_rotation(at, M.find_look_at_rotation(at, to), False, False)
        c.fov_angle = fov
        for _ in range(6):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            c.capture_scene()
        RL.export_render_target(world, rt, out, name + ".png")
        say("picture " + name)
    ground(world, "under the hut", -105, 100, 150, [hut])                          # the world answers traces only after it has been drawn
    ground(world, "under the step", 100, 225, 137, [hut])


def main():
    modes = sys.argv[1:]
    if "shine" in modes:
        return shine(True)
    if "import" in modes:
        try:
            do_import()
        except Exception:
            say("import FAILED: " + traceback.format_exc())
    if "look" in modes:
        unreal.EditorLoadingAndSavingUtils.load_map(g36.MAP)
        look(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), opt["out"])


main()
