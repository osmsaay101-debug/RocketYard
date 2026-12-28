# G-215: brings the pieces made by Tools/Blender/make_ui_kit_g215.py into /Game/UI/Theme/Kit (RYKit in the code).
#   run: UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_ui_kit_g215.py <folder with the pictures>"
import glob
import os
import sys

import unreal

DEST = "/Game/UI/Theme/Kit"
LARGE = ("Wood", "Table", "Bag", "Panel", "Ring", "Post")  # a quarter of the memory; the small ones stay as they are
for path in sorted(glob.glob(sys.argv[1] + "/T_Kit_*.png")):
    name = os.path.basename(path)[:-4]
    task = unreal.AssetImportTask()
    for key, value in (("filename", path), ("destination_path", DEST), ("destination_name", name), ("automated", True), ("replace_existing", True), ("save", False)):
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = unreal.load_asset("%s/%s" % (DEST, name))
    packed = name[6:] in LARGE or name.startswith("T_Kit_Plank") or name.startswith("T_Kit_Tool_")
    for key, value in (("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI), ("never_stream", True), ("srgb", True), ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                       ("compression_settings", unreal.TextureCompressionSettings.TC_BC7 if packed else unreal.TextureCompressionSettings.TC_EDITOR_ICON)):
        texture.set_editor_property(key, value)
    unreal.log_warning("VV %s %s" % (name, unreal.EditorAssetLibrary.save_loaded_asset(texture, False)))

# Slate draws the corners of a stretched texture as large as the texture is; those of a material as large as the brush says.
# So everything that is stretched (RYKit::Box) goes through one plain material, with an instance for each picture
STRETCHED = ("Key", "KeyLit", "KeyOff", "KeyWide", "KeyWideLit", "BtnNavy", "BtnOrange", "BtnRed", "BtnYellow", "BtnGreen", "BtnDark", "Panel", "Plate", "Blank", "Tape", "Tag", "TagString")
MEL, EAL, TOOLS = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
if not EAL.does_asset_exist(DEST + "/M_UI_Kit"):                             # G-248: after making it anew run cut_kit_shadow_g248.py, it cuts the shadow
    mat = TOOLS.create_asset("M_UI_Kit", DEST, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    tex = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, 0)
    tex.set_editor_property("parameter_name", "Picture")
    tex.set_editor_property("texture", unreal.load_asset(DEST + "/T_Kit_BtnNavy"))
    tint = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -600, 260)
    for channel, tint_channel, out, y in (("RGB", "", unreal.MaterialProperty.MP_EMISSIVE_COLOR, 0), ("A", "A", unreal.MaterialProperty.MP_OPACITY, 200)):
        product = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, y)
        ok = [MEL.connect_material_expressions(tex, channel, product, "A"), MEL.connect_material_expressions(tint, tint_channel, product, "B"),
              MEL.connect_material_property(product, "", out)]
        unreal.log_warning("VV M_UI_Kit %s %s" % (channel, ok))
    MEL.recompile_material(mat)
    unreal.log_warning("VV M_UI_Kit %s" % EAL.save_loaded_asset(mat, False))
for name in STRETCHED:
    if not EAL.does_asset_exist("%s/MI_Kit_%s" % (DEST, name)):
        mi = TOOLS.create_asset("MI_Kit_" + name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, unreal.load_asset(DEST + "/M_UI_Kit"))
        MEL.set_material_instance_texture_parameter_value(mi, "Picture", unreal.load_asset("%s/T_Kit_%s" % (DEST, name)))
        unreal.log_warning("VV MI_Kit_%s %s" % (name, EAL.save_loaded_asset(mi, False)))

# G-243: the ring round a held key fills without steps: the empty ring (first cell of T_Kit_Ring) with the full one (last cell) cut to "Share"
if not EAL.does_asset_exist(DEST + "/M_UI_KitRing"):
    mat = TOOLS.create_asset("M_UI_KitRing", DEST, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    tex = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureObject, -900, 0)
    tex.set_editor_property("texture", unreal.load_asset(DEST + "/T_Kit_Ring"))
    uv = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -900, 160)
    share = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, 280)
    share.set_editor_property("parameter_name", "Share")
    ring = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -560, 0)
    ring.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for name in ("Atlas", "At", "Share"):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    ring.set_editor_property("inputs", pins)
    ring.set_editor_property("code", """float2 Cell = float2(0.125, 0.25);
float2 In = clamp(At, 0.004, 0.996);
float4 Bare = Texture2DSampleLevel(Atlas, AtlasSampler, In * Cell, 0);
float4 Full = Texture2DSampleLevel(Atlas, AtlasSampler, (In + float2(7, 3)) * Cell, 0);
float2 Q = At - 0.5;
float Turn = frac(atan2(Q.x, -Q.y) / 6.2831853 + 1.0);
float Cut = Share >= 0.999 ? 1.0 : Share <= 0.0 ? 0.0 : saturate((Share - Turn) * 220.0 + 0.5) * saturate(Share * 60.0);
return lerp(Bare, Full, Cut);""")
    tint = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -560, 300)
    alpha = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -300, 200)
    colour = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -300, 0)
    for mask, on in ((colour, "rgb"), (alpha, "a")):
        for channel in "rgba":
            mask.set_editor_property(channel, channel in on)
    faded = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -80, 220)
    ok = [MEL.connect_material_expressions(tex, "", ring, "Atlas"), MEL.connect_material_expressions(uv, "", ring, "At"), MEL.connect_material_expressions(share, "", ring, "Share"),
          MEL.connect_material_expressions(ring, "", colour, ""), MEL.connect_material_expressions(ring, "", alpha, ""), MEL.connect_material_expressions(alpha, "", faded, "A"),
          MEL.connect_material_expressions(tint, "A", faded, "B"), MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR), MEL.connect_material_property(faded, "", unreal.MaterialProperty.MP_OPACITY)]
    MEL.recompile_material(mat)
    unreal.log_warning("VV M_UI_KitRing %s %s" % (ok, EAL.save_loaded_asset(mat, False)))
