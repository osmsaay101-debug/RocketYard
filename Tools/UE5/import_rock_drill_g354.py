"""
G-354: imports the runaway drill, its bit, the handle of its cord, the two halves of the hard stone and the crack that glows round it
(Tools/Blender/build_rock_drill_g354.py), and makes the crack's material.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_rock_drill_g354.py"

/Game/Art/Props/Drill/SM_Drill_<Name>, materials: instances of M_Goods_Baked, M_Drill_Crack (Reveal 0..1 = how far round the stone it has run).
The tables: import_tables_g238.py only=DT_RockDrill,DT_CaveOddities
"""
import os
import sys

import unreal

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_bag_shop_g238 as shop  # noqa: E402

DRILL = ("Art/Props/Drill/", "/Game/Art/Props/Drill", "Drill_")
shop.THINGS = {"RockDrill": (DRILL, (0.10, 0.07, 0.03), 0.05, False), "RockDrill_Bit": (DRILL, (0.08, 0.08, 0.09), 0.04, False), "RockDrill_Cord": (DRILL, (0.08, 0.05, 0.03), 0.05, False),
               "HardStone_L": (DRILL, (0.03, 0.035, 0.045), 0.03, True), "HardStone_R": (DRILL, (0.03, 0.035, 0.045), 0.03, True)}
EAL, MEL, TOOLS = shop.EAL, shop.MEL, shop.TOOLS
want = [a for a in sys.argv[1:] if a in shop.THINGS or a == "Crack"] or list(shop.THINGS) + ["Crack"]


def crack_material():
    name, dest = "M_Drill_Crack", DRILL[1] + "/Materials"
    path = dest + "/" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = TOOLS.create_asset(name, dest, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    node = lambda c, x, y, **kw: [e := MEL.create_material_expression(m, c, x, y), [e.set_editor_property(k, v) for k, v in kw.items()]][0]
    uv = node(unreal.MaterialExpressionTextureCoordinate, -1200, 0)
    clock = node(unreal.MaterialExpressionTime, -1200, 300)
    reveal = node(unreal.MaterialExpressionScalarParameter, -1200, 150, parameter_name="Reveal", default_value=0.3)
    heat = node(unreal.MaterialExpressionScalarParameter, -1200, 420, parameter_name="Heat", default_value=0.0)
    color = node(unreal.MaterialExpressionVectorParameter, -1200, 520, parameter_name="Color", default_value=unreal.LinearColor(1.0, 0.42, 0.08, 1))
    code = node(unreal.MaterialExpressionCustom, -700, 100, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4, description="Crack")
    pins = []
    for n in ("UV", "Reveal", "Heat", "Color", "Clock"):
        pins.append(unreal.CustomInput())
        pins[-1].set_editor_property("input_name", n)
    code.set_editor_property("inputs", pins)
    code.set_editor_property("code", "\n".join((
        "float Left = Reveal - UV.x;",                                                             # > 0: the crack is here already
        "float Tip = exp(-max(Left, 0.0) * 14.0);",
        "float Beat = 0.82 + 0.18 * sin(Clock * 3.1 + UV.x * 20.0);",
        "float3 C = lerp(Color.rgb, float3(1.0, 0.86, 0.55), saturate(Tip * (0.35 + Heat)));",
        "return float4(C * (2.2 * Beat + Tip * (1.5 + 9.0 * Heat)), Left > 0.0 ? 1.0 : 0.0);")))
    for source, pin in ((uv, "UV"), (reveal, "Reveal"), (heat, "Heat"), (color, "Color"), (clock, "Clock")):
        shop.need(MEL.connect_material_expressions(source, "", code, pin), "pin " + pin)
    rgb = node(unreal.MaterialExpressionComponentMask, -400, 50, r=True, g=True, b=True, a=False)
    a = node(unreal.MaterialExpressionComponentMask, -400, 200, r=False, g=False, b=False, a=True)
    for part, prop in ((rgb, unreal.MaterialProperty.MP_EMISSIVE_COLOR), (a, unreal.MaterialProperty.MP_OPACITY_MASK)):
        shop.need(MEL.connect_material_expressions(code, "", part, ""), "part")
        shop.need(MEL.connect_material_property(part, "", prop), "property")
    MEL.recompile_material(m)
    shop.log("%s saved %s" % (name, EAL.save_loaded_asset(m, False)))
    return m


for name in want:
    if name != "Crack":
        shop.model(name, shop.material(name, True))
        continue
    glow = crack_material()
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    mesh = shop.task(shop.ROOT + DRILL[0] + "SM_Drill_HardStone_Crack.fbx", DRILL[1], "SM_Drill_HardStone_Crack", o)
    if mesh:
        mesh.set_material(0, glow)
        (unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)).remove_collisions(mesh)
        b = mesh.get_bounding_box()
        shop.log("crack %s..%s saved %s" % ([round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()], EAL.save_loaded_asset(mesh, False)))
shop.log("RESULT %s %s" % ("FAIL" if shop.BAD else "PASS", shop.BAD))
