"""
G-122: the tall floodlight masts of the dorm yard (models: Tools/Blender/build_dorm_yardmast_g122.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/place_dorm_yardmast_g122.py <step>"
  import   materials (glass, beam, haze), textures, meshes; "import light" only the glass and the beams
  mats     only the three light materials, with the numbers below
  look     what stands round the places of the masts; changes nothing
  map      puts the masts in place of the old lamp posts of G-27 and saves the map
Every step can run again. IslandAtmosphereController switches everything with the tag NightLamp: off by day, on at night.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_dorm_west_g27 as west

EAL, MEL, V = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.Vector
DEST, MATS = west.DEST, west.MATS
NAME = "SM_Dorm_YardMast"
OLD = ("G27_Light_YardLamp1", "G27_Light_YardLamp2")
FAR = ("WorkFish_Light_ArchL", "Farm_Detailed_SecretLight")     # lamps of the main island that cannot be made out from 160 m (the sawmill and the mine can)
WARM = (1.0, 0.83, 0.60, 1.0)

# where the lamps look (yaw), the light on the ground
MASTS = [
    dict(at=(13290, -14270, 446), yaw=219),                  # north-east corner of the concrete, over yard and gate
    dict(at=(11010, -16270, 446), yaw=46),                   # south-west corner, over yard and house front
    dict(at=(8915, -16480, 442), yaw=4, lumens=6200.0, radius=3800.0),   # west wall, over pitch and court
]
LAMP, PITCH = (0.0, 125.5, 938.4), -44.0                      # from the Blender script; the lamps look along the mast's +Y
LIGHT = dict(lumens=5200.0, radius=3600.0, cone=64.0, inner=26.0, draw=9000.0, fade=1500.0, shadows=True, spec=0.20)

GLASS = """
float2 p = (UV - 0.5) * float2(0.545, 0.385);
float bulb = length(float2(max(abs(p.x) - 0.10, 0.0), p.y));
float hot = exp(-bulb * bulb * 700.0);
float2 facet = abs(frac(UV * float2(9.0, 6.0)) - 0.5);
float ribs = lerp(0.72, 1.0, smoothstep(0.47, 0.30, max(facet.x, facet.y)));
float rim = saturate(min(min(UV.x, 1.0 - UV.x) * 9.0, min(UV.y, 1.0 - UV.y) * 7.0));
Day = lerp(0.10, 0.34, ribs * rim) + 0.25 * step(bulb, 0.020);
return Colour * Power * (Glow * ribs * (0.45 + 0.55 * rim) + Core * hot);
"""
BEAM = """
float along = pow(saturate(UV.y), 2.4);                          // the import turns V round: 1 at the pane, 0 at the end of the beam
float edge = pow(saturate(abs(dot(normalize(N), Cam))), 1.7);
float rays = 0.86 + 0.14 * sin(UV.x * 6.2832 * 7.0 + 1.3) * sin(UV.x * 6.2832 * 3.0);
float close = saturate((Depth - 120.0) / 500.0);
return Colour * Power * Strength * along * edge * rays * close;
"""
HAZE = """
float r = length(UV - 0.5) * 2.0;
float f = pow(saturate(1.0 - r), 3.4) * smoothstep(0.02, 0.5, dot(normalize(N), Cam));
return Colour * Power * Strength * f;
"""
SHINE = """
return Colour * Power * Strength * pow(saturate(UV.y), 1.6) * (1.0 - 0.45 * pow(abs(UV.x * 2.0 - 1.0), 2.0));
"""


def log(m):
    unreal.log_warning("VV " + m)


# -- materials -------------------------------------------------------------------------------------------------------
def material(name, code, scalars, inputs, additive, day=False):
    path = MATS + "/" + name
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())
    y = [-600]

    def node(cls, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -700, y[0])
        y[0] += 110
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n
    if additive:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
    src = {"UV": node("TextureCoordinate"), "Colour": node("VectorParameter", parameter_name="Colour", default_value=unreal.LinearColor(*WARM)),
           "Power": node("ScalarParameter", parameter_name="Power", default_value=1.0, use_custom_primitive_data=True, primitive_data_index=0)}
    for k, v in scalars.items():
        src[k] = node("ScalarParameter", parameter_name=k, default_value=v)
    for k, cls in inputs.items():
        src[k] = node(cls)
    c = node("Custom", code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description=name)
    ins = []
    for k in src:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", k)
        ins.append(i)
    c.set_editor_property("inputs", ins)
    if day:
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", "Day")
        o.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
        c.set_editor_property("additional_outputs", [o])
    for k, n in src.items():
        assert MEL.connect_material_expressions(n, "RGB" if k == "Colour" else "", c, k), k
    P = unreal.MaterialProperty
    if day:
        assert MEL.connect_material_property(c, "return", P.MP_EMISSIVE_COLOR) and MEL.connect_material_property(c, "Day", P.MP_BASE_COLOR)
        r = node("Constant", r=0.16)
        assert MEL.connect_material_property(r, "", P.MP_ROUGHNESS)
    elif name.endswith("Beam"):
        fade = node("DepthFade", fade_distance_default=60.0)
        mul = node("Multiply")
        assert MEL.connect_material_expressions(c, "", mul, "A") and MEL.connect_material_expressions(fade, "", mul, "B")
        assert MEL.connect_material_property(mul, "", P.MP_EMISSIVE_COLOR)
    else:
        assert MEL.connect_material_property(c, "", P.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    return m


def do_mats():
    cam = {"N": "VertexNormalWS", "Cam": "CameraVectorWS"}
    return {
        "M_Glass": material("M_Dorm_YardMast_Glass", GLASS, {"Glow": 5.0, "Core": 40.0}, {}, False, True),
        "M_Beam": material("M_Dorm_YardMast_Beam", BEAM, {"Strength": 0.15}, dict(cam, Depth="PixelDepth"), True),
        "M_Haze": material("M_Dorm_YardMast_Haze", HAZE, {"Strength": 0.8}, cam, True),
        "M_Shine": material("M_Dorm_YardMast_Shine", SHINE, {"Strength": 1.6}, {}, True),
    }


def import_mast():
    west.LAYOUT["meshes"] = {NAME: {"collision": "none"}}
    west.do_import([NAME])
    # what you can bump into: foot, pole with cabinet, ladder; nobody reaches the head
    mesh = unreal.load_asset(DEST + "/" + NAME)
    body, agg, elems = mesh.get_editor_property("body_setup"), unreal.KAggregateGeom(), []
    for x, y, z, sx, sy, sz in ((0, 0, 14, 98, 98, 44), (0, 0, 500, 30, 30, 960), (26, 0, 162, 26, 38, 60), (0, -36, 640, 44, 6, 770)):
        b = unreal.KBoxElem()
        b.set_editor_property("center", V(x, y, z))
        for k, v in (("x", sx), ("y", sy), ("z", sz)):
            b.set_editor_property(k, float(v))
        elems.append(b)
    agg.set_editor_property("box_elems", elems)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    EAL.save_asset(DEST + "/" + NAME, only_if_is_dirty=False)
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    log("%s: %d boxes to bump into" % (NAME, sm.get_simple_collision_count(mesh)))

def do_import():
    mats = do_mats()
    if "light" not in sys.argv:
        import_mast()
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n in (NAME + "_Glass", NAME + "_Beam"):
        t, o = unreal.AssetImportTask(), unreal.FbxImportUI()
        t.filename, t.destination_path, t.destination_name = west.SRC + n + ".fbx", DEST, n
        t.replace_existing = t.automated = True
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        o.static_mesh_import_data.combine_meshes = True
        o.static_mesh_import_data.generate_lightmap_u_vs = False
        o.static_mesh_import_data.auto_generate_collision = False
        t.options = o
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        mesh = unreal.load_asset(DEST + "/" + n)
        for i, m in enumerate(mesh.static_materials):
            mesh.set_material(i, mats[str(m.material_slot_name)])
        sm.remove_collisions(mesh)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, slots %s" % (n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [str(m.material_slot_name) for m in mesh.static_materials]))


# -- map -------------------------------------------------------------------------------------------------------------
def do_look():
    sub, world = west.load()
    for i, q in enumerate(MASTS):
        x, y, z = q["at"]
        hits = [unreal.SystemLibrary.line_trace_single(world, V(x + u, y + v, z + 1500), V(x + u, y + v, z - 300), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
                for u in (-49, 0, 49) for v in (-49, 0, 49)]
        hits = [(h[0] if isinstance(h, tuple) else h) for h in hits]
        log("mast %d ground %s" % (i, [("%.0f" % h.to_tuple()[4].z, h.to_tuple()[9].get_actor_label() if h.to_tuple()[9] else "?") if h else None for h in hits]))
        for a in sub.get_all_level_actors():
            if isinstance(a, (unreal.StaticMeshActor, unreal.SkeletalMeshActor)):
                o, e = a.get_actor_bounds(False)
                if abs(o.x - x) < e.x + 110 and abs(o.y - y) < e.y + 110 and o.z + e.z > z + 12 and o.z - e.z < z + 1100 and e.x + e.y < 3000:
                    log("   near %s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (a.get_actor_label(), o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.Light) and not isinstance(a, unreal.DirectionalLight) and a.get_outermost().get_name().endswith("Map_Island_Main"):
            k, p = a.light_component, a.get_actor_location()
            log("light %-34s %6.0f m from the yard, radius %5.0f, drawn within %6.0f, shadows %s" % (
                a.get_actor_label(), p.distance(V(12000, -16000, 500)) / 100, k.get_editor_property("attenuation_radius") if hasattr(k, "attenuation_radius") else 0,
                k.get_editor_property("max_draw_distance"), k.get_editor_property("cast_shadows")))


def do_map():
    sub, world = west.load()
    old = [a for a in sub.get_all_level_actors() if a.get_actor_label() in OLD or a.get_actor_label().endswith("_Dorm_Yard_LampPost") or a.get_actor_label().startswith("G122_")]
    for a in old:
        sub.destroy_actor(a)
    for i, q in enumerate(MASTS):
        turn = q["yaw"] - 90.0
        xf = unreal.Transform(V(*q["at"]), unreal.Rotator(0.0, 0.0, turn), V(1, 1, 1))
        for part in ("", "_Glass", "_Beam"):
            a = sub.spawn_actor_from_class(unreal.StaticMeshActor, V(*q["at"]), unreal.Rotator(0.0, 0.0, turn))
            a.set_actor_label("G122_%d_YardMast%s" % (i + 1, part))
            a.set_folder_path("DormIsland/West")
            k = a.static_mesh_component
            k.set_static_mesh(unreal.load_asset(DEST + "/" + NAME + part))
            k.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
            if part:
                a.set_editor_property("tags", ["NightLamp"] + (["NightLampBeam"] if part == "_Beam" else []))
                k.set_collision_profile_name("NoCollision")
                k.set_editor_property("cast_shadow", False)
                k.set_editor_property("affect_distance_field_lighting", False)
                k.set_default_custom_primitive_data_float(0, 1.0)
        p = xf.transform_location(V(*LAMP))
        a = sub.spawn_actor_from_class(unreal.SpotLight, p, unreal.Rotator(0.0, PITCH, q["yaw"]))
        a.set_actor_label("G122_%d_Light_YardMast" % (i + 1))
        a.set_folder_path("DormIsland/West")
        a.set_editor_property("tags", ["NightLamp"])
        k = a.light_component
        k.set_mobility(unreal.ComponentMobility.MOVABLE)
        k.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        k.set_intensity(q.get("lumens", LIGHT["lumens"]))
        k.set_light_color(unreal.LinearColor(*WARM))
        k.set_attenuation_radius(q.get("radius", LIGHT["radius"]))
        k.set_outer_cone_angle(LIGHT["cone"])
        k.set_inner_cone_angle(LIGHT["inner"])
        k.set_cast_shadows(LIGHT["shadows"])
        k.set_editor_property("source_radius", 25.0)
        k.set_editor_property("shadow_resolution_scale", 0.5)  # a third of a millisecond cheaper, and softer
        k.set_editor_property("max_draw_distance", LIGHT["draw"])
        k.set_editor_property("max_distance_fade_range", LIGHT["fade"])
        log("mast %d at %s, lamp %.0f %.0f %.0f" % (i + 1, q["at"], p.x, p.y, p.z))
    for a in sub.get_all_level_actors():                     # keeps the lights drawn at once under 20 (F7-07): these were drawn from everywhere
        if a.get_actor_label() in FAR:
            a.light_component.set_editor_property("max_draw_distance", 16000.0)
            a.light_component.set_editor_property("max_distance_fade_range", 3000.0)
    log("taken out %s; map saved %s" % ([a for a in OLD], unreal.EditorLoadingAndSavingUtils.save_map(world, west.MAP)))


if __name__ == "__main__":
    {"import": do_import, "mats": do_mats, "look": do_look, "map": do_map}[next(a for a in sys.argv[1:] if a in ("import", "mats", "look", "map"))]()
