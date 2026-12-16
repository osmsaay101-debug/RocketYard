# F5-11: one unlit glow material for the night boats' identity lights (colour and strength are parameters).
import unreal
PATH = "/Game/Art/Ships/Shared"
NAME = "M_BoatGlow"
full = PATH + "/" + NAME
mel = unreal.MaterialEditingLibrary
if unreal.EditorAssetLibrary.does_asset_exist(full):
    unreal.EditorAssetLibrary.delete_asset(full)
tools = unreal.AssetToolsHelpers.get_asset_tools()
m = tools.create_asset(NAME, PATH, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
col = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -600, 0)
col.set_editor_property("parameter_name", "Color")
col.set_editor_property("default_value", unreal.LinearColor(1.0, 0.6, 0.2, 1.0))
glow = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 200)
glow.set_editor_property("parameter_name", "Glow")
glow.set_editor_property("default_value", 12.0)
mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 100)
mel.connect_material_expressions(col, "", mul, "A")
mel.connect_material_expressions(glow, "", mul, "B")
mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(m)
ok = unreal.EditorAssetLibrary.save_asset(full)
unreal.log_warning("F511MAT saved=%s params=%s" % (ok, [str(x) for x in mel.get_vector_parameter_names(m)] + [str(x) for x in mel.get_scalar_parameter_names(m)]))
