# G-248: the pictures of RYKit hold a shadow that fills them up to their square edge; behind the round corners of a plate it looked like a second, grey
# box. M_UI_Kit draws only the thing itself: everything less than about three quarters solid is left out. It holds for new pictures too.
#   run: UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="Tools/UE5/cut_kit_shadow_g248.py" -nullrhi
import unreal

MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
DEST = "/Game/UI/Theme/Kit"
mat = unreal.load_asset(DEST + "/M_UI_Kit")
MEL.delete_all_material_expressions(mat)
tex = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -900, 0)
tex.set_editor_property("parameter_name", "Picture")
tex.set_editor_property("texture", unreal.load_asset(DEST + "/T_Kit_BtnNavy"))
tint = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -600, 260)
cut = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -560, 140)
cut.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
pin = unreal.CustomInput()
pin.set_editor_property("input_name", "A")
cut.set_editor_property("inputs", [pin])
cut.set_editor_property("code", "return saturate((A - 0.72) / 0.26);")
rgb = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, 0)
alpha = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, 200)
ok = [MEL.connect_material_expressions(tex, "RGB", rgb, "A"), MEL.connect_material_expressions(tint, "", rgb, "B"), MEL.connect_material_expressions(tex, "A", cut, "A"),
      MEL.connect_material_expressions(cut, "", alpha, "A"), MEL.connect_material_expressions(tint, "A", alpha, "B"),
      MEL.connect_material_property(rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR), MEL.connect_material_property(alpha, "", unreal.MaterialProperty.MP_OPACITY)]
MEL.recompile_material(mat)
unreal.log_warning("VV M_UI_Kit %s %s" % (ok, EAL.save_loaded_asset(mat, False)))
