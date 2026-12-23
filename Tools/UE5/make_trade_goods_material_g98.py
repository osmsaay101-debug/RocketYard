"""
G-98: what the trade window needs to show the goods (ATradeGoodsStage):
  M_UI_TradeGoods  one part of the stage's picture on a card. Texture "PreviewRT" (RGB = light, A = depth in cm), vector "Part" (left, top, width, height)
  TC_TradeStudio   a plain photo studio that the metals mirror; painted here, no file from outside

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/make_trade_goods_material_g98.py"
"""
import math
import os
import struct

import unreal

UI = "/Game/UI/Theme/IronBrass"
Assets = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
Tools = unreal.AssetToolsHelpers.get_asset_tools()

# Every texel under the card's pixel, weighted by its distance: a tent as wide as the picture is shrunk, never less than 1.5 texels.
# The colour is brought into 0..1 first and only covered texels count, so the edge is smooth and has no dark or bright rim.
# Its brightest channel is bent, not each on its own: gold stays gold when it is bright, only a real glint turns white.
# What has no depth but shines (glass, a glow in front of nothing) covers as much as it is bright.
CODE = """
float2 Size;
Tex.GetDimensions(Size.x, Size.y);
float2 Lo = Part.xy * Size;
float2 Hi = Lo + Part.zw * Size;
float2 At = lerp(Lo, Hi, UV);
float Reach = 1.5 * clamp(max(length(ddx(At)), length(ddy(At))), 1.0, 2.5);
int2 From = int2(floor(At - Reach));
int2 To = int2(floor(At + Reach));
float3 Sum = 0;
float Cover = 0;
float All = 1e-5;
[loop] for (int y = From.y; y <= To.y; ++y)
{
	[loop] for (int x = From.x; x <= To.x; ++x)
	{
		float2 Off = abs(float2(x, y) + 0.5 - At) / Reach;
		float W = max(0.0, 1.0 - Off.x) * max(0.0, 1.0 - Off.y);
		All += W;
		if (W <= 0.0 || x < Lo.x || y < Lo.y || x >= Hi.x || y >= Hi.y)
		{
			continue;
		}
		float4 Texel = Tex.Load(int3(x, y, 0));
		float3 C = max(Texel.rgb, 0.0) * Exposure;
		float Top = max(C.r, max(C.g, max(C.b, 1e-4)));
		float Shown = Top < 0.55 ? Top : 1.0 - 0.45 * exp((0.55 - Top) / 0.45);
		C = lerp(C * (Shown / Top), Shown, 0.7 * saturate((Top - 1.2) / 3.0));
		float Solid = Texel.a > 1.0 && Texel.a < 7000.0 ? 1.0 : 0.0;
		float A = max(Solid, max(C.r, max(C.g, C.b)));
		Sum += W * (Solid > 0.5 ? C : C / max(A, 1e-4)) * A;
		Cover += W * A;
	}
}
return float4(Sum / max(Cover, 1e-4), Cover / All);
"""


def make_material():
    path = UI + "/M_UI_TradeGoods"
    mat = Assets.load_asset(path) if Assets.does_asset_exist(path) else Tools.create_asset("M_UI_TradeGoods", UI, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    for prop, value in (("material_domain", unreal.MaterialDomain.MD_UI), ("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)):
        if mat.get_editor_property(prop) != value:                         # setting one compiles the material, now half made
            mat.set_editor_property(prop, value)

    def node(kind, x, y, **props):
        n = MEL.create_material_expression(mat, kind, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    tex = node(unreal.MaterialExpressionTextureObjectParameter, -800, -100, parameter_name="PreviewRT", sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
               texture=unreal.load_asset("/Engine/EngineResources/Black"))
    uv = node(unreal.MaterialExpressionTextureCoordinate, -800, 80)
    part = node(unreal.MaterialExpressionVectorParameter, -800, 180, parameter_name="Part", default_value=unreal.LinearColor(0, 0, 1, 1))
    xyzw = node(unreal.MaterialExpressionAppendVector, -600, 200)
    expo = node(unreal.MaterialExpressionScalarParameter, -800, 380, parameter_name="Exposure", default_value=1.0)
    code = node(unreal.MaterialExpressionCustom, -360, 0, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4, code=CODE.strip(), description="TradeGoods")
    pins = []
    for name in ("Tex", "UV", "Part", "Exposure"):
        p = unreal.CustomInput()
        p.set_editor_property("input_name", name)
        pins.append(p)
    code.set_editor_property("inputs", pins)
    links = [MEL.connect_material_expressions(a, out, b, pin) for a, out, b, pin in (
        (tex, "", code, "Tex"), (uv, "", code, "UV"), (part, "", xyzw, "A"), (part, "A", xyzw, "B"), (xyzw, "", code, "Part"), (expo, "", code, "Exposure"))]
    rgb = node(unreal.MaterialExpressionComponentMask, -140, -40, r=True, g=True, b=True, a=False)
    a = node(unreal.MaterialExpressionComponentMask, -140, 80, r=False, g=False, b=False, a=True)
    links += [MEL.connect_material_expressions(code, "", rgb, ""), MEL.connect_material_expressions(code, "", a, "")]
    links += [MEL.connect_material_property(rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR), MEL.connect_material_property(a, "", unreal.MaterialProperty.MP_OPACITY)]
    assert all(links), links
    MEL.recompile_material(mat)
    Assets.save_asset(path, only_if_is_dirty=False)
    unreal.log_warning("VV %s saved" % path)


def soft(v, half, edge):
    """1 inside +-half, 0 outside, with a soft edge"""
    t = min(1.0, max(0.0, (half + edge - abs(v)) / edge))
    return t * t * (3 - 2 * t)


# The camera looks along +X, right is +Y: (azimuth, height) of the middle, half width, half height (degrees), colour
PANELS = (
    ((-145, 38), (30, 20), (2.3, 2.2, 2.0)),       # the big one, on our left and above
    ((140, 15), (9, 38), (1.5, 1.65, 1.85)),         # a cool strip on our right
    ((42, 40), (14, 24), (4.6, 3.5, 2.1)),         # warm, behind the thing on the right: its edge
    ((-50, 30), (12, 28), (2.0, 1.85, 1.65)),        # and on the left
)


def studio(azimuth, height):
    up = math.sin(math.radians(height))
    c = [0.30 + 0.45 * max(0.0, up) - 0.20 * max(0.0, -up)] * 3
    c = [c[0] * 1.0, c[1] * 0.98, c[2] * 0.95] if up < 0 else c
    for (az, h), (hw, hh), col in PANELS:
        k = soft((azimuth - az + 180) % 360 - 180, hw, 6) * soft(height - h, hh, 6)
        c = [a + b * k for a, b in zip(c, col)]
    return c


def make_studio(turn=0.0):
    w, h = 512, 256
    path = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "TC_TradeStudio.hdr"
    with open(path, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n" % (h, w))
        for y in range(h):
            for x in range(w):
                rgb = studio((x + 0.5) / w * 360 - 180 + turn, 90 - (y + 0.5) / h * 180)
                m, e = math.frexp(max(rgb))
                f.write(struct.pack("4B", *[min(255, int(v / max(rgb) * m * 256)) for v in rgb], e + 128))
    task = unreal.AssetImportTask()
    for k, v in dict(filename=path, destination_path=UI, destination_name="TC_TradeStudio", replace_existing=True, automated=True, save=False).items():
        task.set_editor_property(k, v)
    Tools.import_asset_tasks([task])
    tex = Assets.load_asset(UI + "/TC_TradeStudio")
    assert isinstance(tex, unreal.TextureCube), tex
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_ANGULAR)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_HDR_COMPRESSED)
    tex.set_editor_property("max_texture_size", 128)
    tex.set_editor_property("never_stream", True)
    Assets.save_asset(UI + "/TC_TradeStudio", only_if_is_dirty=False)
    os.remove(path)
    unreal.log_warning("VV TC_TradeStudio saved")


make_material()
make_studio()
