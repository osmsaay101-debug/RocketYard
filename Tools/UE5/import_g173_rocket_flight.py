"""
G-173: what the rocket's flight needs. Can run again. Not with -nullrhi: that hides errors in materials.
  /Game/Data/DT_RocketFlight                 from Content/Data/DT_RocketFlight.csv
  /Game/Art/VFX/Rocket/M_RocketSmoke         the smoke of G-126 for big puffs far away: unlit (the code gives each puff its light), softer edges
  /Game/Art/VFX/Rocket/M_RocketFarSea        the colour of the island's sea without its waves, for the sea a passenger sees from high above
"""
import os
import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
DEST, SMOKE = "/Game/Art/VFX/Rocket", "/Game/Art/VFX/Smoke/M_SmokePuff"

# as in import_smoke_g126.py, but a puff of 20 m is soft over metres where it meets the rock, and it gives way before the eye
SHARED = """
float cm = min(length(SY), length(SZ)) * 100.0;
return float4(Opacity, floor(Puff + 0.5), saturate(Age), clamp(cm * 0.25, 0.8, 150.0));
"""
# the tint is light: over 1 it glows. What looks up is brighter than what looks down
LOOK = """
float t = D.z * 1.6 - 0.30;
float left = smoothstep(t - 0.30, t + 0.30, Last);
float near = smoothstep(NearFade.x, NearFade.y, Depth);
Alpha = saturate(D.x * Smoke.r * left * near);
float2 n = (Smoke.gb * 2.0 - 1.0) * Relief;
Normal = normalize(float3(n, sqrt(saturate(1.0 - dot(n, n))) + 0.05));
float up = mul(Normal, Parameters.TangentToWorld).z;
return max(Tint, 0.0) * Bright * lerp(1.0, 0.80, Smoke.r * Smoke.r) * lerp(0.52, 1.14, saturate(0.5 + 0.5 * up));
"""
CODES = {"Shared": SHARED, "Look": LOOK}
START = {"Bright": 1.0, "NearFade": unreal.LinearColor(40.0, 220.0, 0.0, 0.0)}


def say(m):
    unreal.log_warning("VV [G173] " + m)


def do_table():
    path = "/Game/Data/DT_RocketFlight"
    dt = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
    if not dt:
        factory = unreal.DataTableFactory()
        factory.struct = unreal.load_object(None, "/Script/RocketYard.RocketFlightRow")
        dt = TOOLS.create_asset("DT_RocketFlight", "/Game/Data", unreal.DataTable, factory)
    csv = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data", "DT_RocketFlight.csv")
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, csv)
    saved = EAL.save_loaded_asset(dt, False)
    say("DT_RocketFlight ok=%s saved=%s rows=%s climb=%s" % (ok, saved, unreal.DataTableFunctionLibrary.get_data_table_row_names(dt),
                                                              unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "ClimbSeconds")))


def do_smoke():
    path = DEST + "/M_RocketSmoke"
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else EAL.duplicate_asset(SMOKE, path)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    left, look, seen = dict(CODES), None, set()
    todo = [MEL.get_material_property_input_node(m, p) for p in (P.MP_BASE_COLOR, P.MP_EMISSIVE_COLOR, P.MP_OPACITY)]
    while todo:
        n = todo.pop()
        if not n or n.get_name() in seen:
            continue
        seen.add(n.get_name())
        if isinstance(n, unreal.MaterialExpressionCustom):
            title = n.get_editor_property("description")
            if title in left:
                n.set_editor_property("code", left.pop(title))
            look = n if title == "Look" else look
        if isinstance(n, unreal.MaterialExpressionParameter) and str(n.get_editor_property("parameter_name")) in START:
            n.set_editor_property("default_value", START[str(n.get_editor_property("parameter_name"))])
        todo += list(MEL.get_inputs_for_material_expression(m, n))
    assert not left and look, "not found in the material: %s" % sorted(left)
    assert MEL.connect_material_property(look, "return", P.MP_EMISSIVE_COLOR), "emissive"
    finish(m, path)


def do_sea():
    path = DEST + "/M_RocketFarSea"
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        m = TOOLS.create_asset("M_RocketFarSea", DEST, unreal.Material, unreal.MaterialFactoryNew())
    # the constants of M_Map_StylizedOcean (rebuild_map_overhaul_v2.py)
    colour = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 0)
    colour.set_editor_property("constant", unreal.LinearColor(0.03, 0.24, 0.36, 1.0))
    assert MEL.connect_material_property(colour, "", P.MP_BASE_COLOR)
    for i, (prop, v) in enumerate(((P.MP_ROUGHNESS, 0.14), (P.MP_SPECULAR, 0.78))):
        n = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 160 + 100 * i)
        n.set_editor_property("r", v)
        assert MEL.connect_material_property(n, "", prop)
    finish(m, path)


def finish(m, path):
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    say("%s: pixel %d, vertex %d instructions, %d texture samples a pixel" % (path, s.num_pixel_shader_instructions, s.num_vertex_shader_instructions, s.num_pixel_texture_samples))


do_table()
do_smoke()
do_sea()
say("done")
