"""
G-157: /Game/Art/DailyCave/M_RockVein, the one material of all cracks on the stones of the mine (ADailyCave lays them there as one mesh per stone).

Vertex colour: red = the vein, it glows and breathes within a burnt rim; green = the pale broken edge of a dark crack; neither = the dark inside of a crack.
Everything is pulled a little towards the eye along the line of sight, so that a coarser LOD of the stone does not cover it. No translucency, no texture.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_rock_vein_g157.py"
"""
import unreal

DEST, NAME = "/Game/Art/DailyCave", "M_RockVein"
EAL, MEL, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
CODE = """
float hot = smoothstep(0.38, 0.72, Crack.r);
float3 fire = GlowColor.rgb * lerp(float3(1.0, 0.18, 0.02), float3(1.0, 0.62, 0.35), smoothstep(0.72, 1.0, Crack.r));
Glowing = fire * (Glow * 0.5 * hot * (0.80 + 0.20 * sin(Seconds * 4.4)));
Rough = 0.95;
return lerp(float3(0.012, 0.010, 0.008), float3(0.40, 0.34, 0.25), Crack.g) * (1.0 - 0.9 * saturate(Crack.r * 1.2));
"""


def node(m, cls, x, y, **props):
    n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def build():
    path = DEST + "/" + NAME
    if EAL.does_asset_exist(path):                                                 # clearing the nodes of a material in use crashes: change only the code
        m = unreal.load_asset(path)
        MEL.get_material_property_input_node(m, P.MP_BASE_COLOR).set_editor_property("code", CODE)
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, DEST, unreal.Material, unreal.MaterialFactoryNew())
        m.set_editor_property("two_sided", True)
        n = {"Crack": node(m, "VertexColor", -800, -200),
             "Glow": node(m, "ScalarParameter", -800, 0, parameter_name="Glow", default_value=5.0),
             "GlowColor": node(m, "VectorParameter", -800, 120, parameter_name="GlowColor", default_value=unreal.LinearColor(1.0, 0.42, 0.09, 1.0)),
             "Seconds": node(m, "Time", -800, 330)}
        F = unreal.CustomMaterialOutputType
        c = node(m, "Custom", -350, 0, code=CODE, output_type=F.CMOT_FLOAT3, description="RockVein")
        ins, outs = [], []
        for k in n:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", k)
            ins.append(i)
        for k, t in (("Rough", F.CMOT_FLOAT1), ("Glowing", F.CMOT_FLOAT3)):
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", k)
            o.set_editor_property("output_type", t)
            outs.append(o)
        c.set_editor_property("inputs", ins)
        c.set_editor_property("additional_outputs", outs)
        for k, x in n.items():
            assert MEL.connect_material_expressions(x, "", c, k), k
        for out, prop in (("return", P.MP_BASE_COLOR), ("Rough", P.MP_ROUGHNESS), ("Glowing", P.MP_EMISSIVE_COLOR)):
            assert MEL.connect_material_property(c, out, prop), out
        assert MEL.connect_material_property(node(m, "Constant", -350, 300, r=0.1), "", P.MP_SPECULAR)
        eye, here = node(m, "CameraPositionWS", -800, 500), node(m, "WorldPosition", -800, 620)
        way, pull = node(m, "Subtract", -560, 540), node(m, "Multiply", -350, 540, const_b=0.012)
        assert MEL.connect_material_expressions(eye, "", way, "A") and MEL.connect_material_expressions(here, "", way, "B")
        assert MEL.connect_material_expressions(way, "", pull, "A")
        assert MEL.connect_material_property(pull, "", P.MP_WORLD_POSITION_OFFSET)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    unreal.log_warning("VV [G157] %s saved, %d pixel instructions, %d textures" % (path, s.num_pixel_shader_instructions, s.num_samplers))


build()
