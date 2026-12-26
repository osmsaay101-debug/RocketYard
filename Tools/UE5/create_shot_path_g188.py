"""
G-188: M_Sports_ShotPath, the clear bar that shows the way of a shot: unlit, see-through, brighter at its edge, with light bands running along it. As bright
by day as by night (EyeAdaptationInverse). And DT_SportsMatch from its CSV.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/create_shot_path_g188.py"
"""
import os

import unreal

EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
FOLDER, NAME = "/Game/Art/DormIsland/Materials", "M_Sports_ShotPath"
path = FOLDER + "/" + NAME
if EAL.does_asset_exist(path):
    # COMP_Sports keeps it loaded: its nodes cannot be taken out here
    raise SystemExit("delete Content/Art/DormIsland/Materials/%s.uasset first" % NAME)
m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("two_sided", True)


def node(cls, x, y, **props):
    e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, b, pin="", out=""):
    if not MEL.connect_material_expressions(a, out, b, pin):
        unreal.log_error("G-188: no link %s.%s -> %s.%s" % (a.get_class().get_name(), out, b.get_class().get_name(), pin))


color = node("VectorParameter", -900, 0, parameter_name="Color", default_value=unreal.LinearColor(1, .93, .74, 1))
code = node("Custom", -500, 0, code="float band = 0.5 + 0.5 * sin((UV.x * 2.2 - T * 1.6) * 6.2832);\nreturn saturate(A * Opacity * lerp(0.75, 1.25, band * step(0.001, UV.x)));",
            output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1)
pins = []
for n in ("UV", "T", "A", "Opacity"):
    c = unreal.CustomInput()
    c.set_editor_property("input_name", n)
    pins.append(c)
code.set_editor_property("inputs", pins)
link(node("TextureCoordinate", -900, 200), code, "UV")
link(node("Time", -900, 300), code, "T")
link(node("VertexColor", -900, 400), code, "A", "A")
link(node("ScalarParameter", -900, 550, parameter_name="Opacity", default_value=.6), code, "Opacity")
eye = node("EyeAdaptationInverse", -400, -200)
glow = node("Multiply", -650, -200, const_b=float(1.0))
link(color, glow, "A")
one = node("Constant", -650, -60, r=1.0)
names = [str(n) for n in MEL.get_material_expression_input_names(eye)]
unreal.log_warning("VV eye pins %s" % names)
link(glow, eye, names[0])
link(one, eye, names[1])
MEL.connect_material_property(eye, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
MEL.connect_material_property(code, "", unreal.MaterialProperty.MP_OPACITY)
MEL.recompile_material(m)
unreal.log_warning("VV %s saved %s" % (NAME, EAL.save_loaded_asset(m, False)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "import_sports_match_g179.py"), encoding="utf-8").read())
