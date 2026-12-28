"""G-271: small waves that come slowly to the beaches, run up the sand and slide back. No mesh and nothing see-through is added: the sea and the sand
work out the same wave from T_ShoreMap (how far the water line is) and the clock, so the line where they meet is not seen.

  sea    M_Map_StylizedOcean: over shallow ground it shows the sand below, crests come in, break and leave foam
  sand   SAND is put at the end of M_Main_Terrain (main_terrain_mat_g34.py) and M_Dorm_Terrain (place_dorm_island_g29.py)

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [tex] [sea] [main] [dorm]"

The numbers to turn: PERIOD seconds between two waves, LENGTH cm between two crests, REACH cm a wave runs up a flat beach, HEIGHT cm of a crest.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SHORE = "/Game/Art/MainIsland/Shore"
NUMBERS = {"PERIOD": 7.5, "LENGTH": 560.0, "REACH": 230.0, "HEIGHT": 15.0, "SEA": 65.0, "MAP_X": -15500.0, "MAP_Y": -22500.0, "MAP_SIZE": 39936.0}

# stands before every branch: how fast the foam texture runs over the screen
STEPS = "float2 FX = ddx(P.xy) / 300.0, FY = ddy(P.xy) / 300.0;\n"
# D: cm to the water line (+ at sea). G2: which way the sea is. Run: how far up the sand the water is now. X: cm behind its edge. Lace: foam
WAVE = "".join("#define %s %.1f\n" % q for q in NUMBERS.items()) + """
#define SC View.MaterialTextureBilinearClampedSampler
#define SW View.MaterialTextureBilinearWrapedSampler
float2 MapUV = (P.xy - float2(MAP_X, MAP_Y)) / MAP_SIZE;
float4 Map = ShoreMap.SampleLevel(SC, MapUV, 0);
float D = Map.r, Run = 0, Behind = -1e4, Fleck = 1, Lace = 0, Edge = 0, Crest = 0, Slope = 0, Beat = 0;
float2 G2 = 0;
[branch] if (D < 1700.0 && D > -420.0)
{
    float e = 70.0 / MAP_SIZE;
    G2 = float2(ShoreMap.SampleLevel(SC, MapUV + float2(e, 0), 0).r - ShoreMap.SampleLevel(SC, MapUV - float2(e, 0), 0).r,
                ShoreMap.SampleLevel(SC, MapUV + float2(0, e), 0).r - ShoreMap.SampleLevel(SC, MapUV - float2(0, e), 0).r) / 140.0;
    float2 q = P.xy * 0.001;                                                  // two slow noises, 0..1; a texture would show its blocks here
    float wide = 0.5 + 0.25 * (sin(q.x * 1.1 + 1.4 * sin(q.y * 0.9 + 0.7)) + sin(q.y * 1.3 - q.x * 0.6 + 1.1 * sin(q.x * 0.8)));
    float mid = 0.5 + 0.25 * (sin(q.x * 5.3 + 1.5 * sin(q.y * 3.1)) + sin(q.y * 6.1 - q.x * 2.7 + 1.2 * sin(q.x * 3.7 + 2.0)));
    float when = T / PERIOD + wide * 1.1 + mid * 0.07;                       // not everywhere at the same moment
    Beat = frac(when);
    float most = REACH * Map.b * (0.30 + 1.25 * saturate(mid * 1.5 - 0.25));
    Run = most * (Beat < 0.34 ? sin(Beat / 0.34 * 1.5708) : 0.5 + 0.5 * cos((Beat - 0.34) / 0.66 * 3.1416));

    // the foam goes up and down with the water
    float2 fuv = (P.xy + G2 * Run * 0.8 + float2(sin(T * 0.21), cos(T * 0.17)) * 14.0) / 300.0;
    float4 foam = ShoreFoam.SampleGrad(SW, fuv, FX, FY);
    Behind = D + Run + (foam.b - 0.5) * 46.0;
    Fleck = 0.80 + 0.20 * foam.g;
    float fresh = 1.0 - 0.75 * smoothstep(0.30, 1.0, Beat), flat_ = lerp(0.35, 1.0, Map.b);
    float trail = 0.85 * exp(-max(Behind, 0.0) / 110.0) * fresh;
    float edge = exp(-abs(Behind - 5.0) / 7.0) * (0.35 + 0.65 * fresh);

    // the crest: steep towards the land, a long back towards the sea
    float f = frac(D / LENGTH + when), ahead = smoothstep(0.80, 1.0, f), back = 1.0 - smoothstep(0.0, 0.45, f);
    float size = smoothstep(1650.0, 700.0, D) * smoothstep(-10.0, 90.0, D) * (0.35 + 1.1 * saturate(mid * 1.6 - 0.3)) * flat_;
    float u = saturate((f - 0.80) / 0.20), w = saturate(f / 0.45);
    Slope = size * HEIGHT / LENGTH * (f > 0.80 ? 6.0 * u * (1.0 - u) / 0.20 : -6.0 * w * (1.0 - w) / 0.45);
    Crest = size * max(ahead * ahead, back * back);
    float breaks = smoothstep(620.0, 130.0, D) * size;
    float white = max(smoothstep(0.90, 0.99, f), 1.0 - smoothstep(0.0, 0.24, f)) * breaks;
    float net = foam.r * 0.72 + foam.g * 0.28;
    #define SPREAD(a) smoothstep(1.0 - (a), 1.24 - (a), net + (a) * 0.35)
    float rest = 0.42 * exp(-max(D, 0.0) / 190.0) * flat_;                     // what still floats there from the wave before
    Lace = saturate(max(SPREAD(max(trail, rest)) * 0.80, SPREAD(white * 0.90) * 0.92));
    Edge = edge * (0.55 + 0.45 * foam.g) * smoothstep(8.0, 40.0, Run) * Map.b;
    float collar = exp(-max(Map.a, 0.0) / 38.0) * (0.55 + 0.45 * sin(when * 6.2832)) * (1.0 - Map.b * 0.6);   // round the rocks
    Lace = max(Lace, SPREAD(collar * 0.9) * 0.75);
}
"""

SEA = STEPS + WAVE + """
float3 far_ = float3(0.03, 0.24, 0.36), col = far_;
float2 lean = Ripple.xy;
Rough = 0.14; Spec = 0.78;
[branch] if (D < 1700.0)
{
    float deep = max(-Map.g, 0.0), near = 1.0 - smoothstep(900.0, 1700.0, D);
    float3 down = refract(-Cam, float3(0, 0, 1), 0.75);
    float2 at = (P.xy + down.xy / max(-down.z, 0.45) * deep + lean * min(deep, 60.0) * 0.5) / 250.0;
    float3 sand = Sand.SampleGrad(SW, at, FX * 1.2, FY * 1.2).rgb * lerp(0.55, 1.0, Map.b);
    float clear = exp(-deep / 62.0) * near;
    float3 light = lerp(float3(0.070, 0.40, 0.43), far_, saturate(smoothstep(50.0, 260.0, deep) + 1.0 - near));
    col = lerp(light, sand * lerp(float3(1, 1, 1), float3(0.62, 1.05, 1.02), saturate(deep / 40.0)), clear);
    col += Crest * near * float3(0.012, 0.060, 0.058);                                          // light through the crest
    lean = lean * lerp(1.0, 0.35, clear) - G2 * Slope * 1.8
         + G2 * 0.30 * Map.b * (1.0 - smoothstep(0.0, 110.0, D));                              // at the edge it lies as the sand does
    float white = saturate(max(Lace, Edge));
    col = lerp(col, float3(0.82, 0.86, 0.86) * Fleck, white);
    Rough = lerp(lerp(0.14, 0.10, clear), 0.75, white * white);
    Spec = lerp(lerp(0.78, 0.50, clear), 0.25, white);
}
Normal = normalize(float3(lean, 1.0));
[branch] if (D < 1700.0)
{
    float3 to = reflect(-Cam, Normal);                                                          // the back of a wave must not mirror what is under the sea
    to.z = 0.5 * (to.z + sqrt(to.z * to.z + 0.02));
    Normal = normalize(Cam + normalize(to));
}
return col;
"""

# col, off (the lean of the surface), rough, ao, spec are there; ON says where it is sand
SAND = """
{
    float under = smoothstep(-3.0, 3.0, Behind) * ON;                                            // a thin sheet of water
    float damp = smoothstep(-150.0, -20.0, D + REACH * Map.b * 0.75) * ON;                       // sand that waves come to
    col *= lerp(1.0, 0.80, damp);
    rough = lerp(rough, 0.30, damp * 0.8 * (1.0 - 0.55 * Beat));
    float sheet = saturate(Behind / 260.0);
    col = lerp(col, lerp(col * 0.86, float3(0.070, 0.40, 0.43), sheet * 0.14), under);
    off *= lerp(1.0, 0.25, under);
    rough = lerp(rough, 0.10, under);
    spec = lerp(lerp(spec, 0.40, damp), 0.50, under);
    float white = saturate(max(Lace * under, Edge * step(-12.0, Behind))) * ON;
    col = lerp(col, float3(0.82, 0.86, 0.86) * Fleck, white);
    rough = lerp(rough, 0.75, white);
    spec = lerp(spec, 0.25, white);
    ao = lerp(ao, 1.0, max(under, white));
}
"""


def textures():
    """the two texture objects a custom node reads: (input name, asset, how it is sampled)"""
    return (("ShoreMap", SHORE + "/T_ShoreMap", "LINEAR_COLOR"), ("ShoreFoam", SHORE + "/T_ShoreFoam", "MASKS"))


def add_inputs(g):
    """for the custom node of a graph of place_dorm_west_g27: what WAVE needs besides P"""
    out = [(n, g.node("TextureObject", -900, texture=unreal.load_asset(p), sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + s)), "")
           for n, p, s in textures()]
    return out + [("T", g.node("Time"), "")]


def custom(g, code, inputs, outputs):
    c = g.node("Custom", -100, code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ins, outs = [], []
    for name, _, _ in inputs:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        ins.append(i)
    for name, size in outputs:
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", name)
        o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size))
        outs.append(o)
    c.set_editor_property("inputs", ins)
    c.set_editor_property("additional_outputs", outs)
    for name, n, out in inputs:
        g.link(n, c, name, out)
    return c


def do_tex():
    src = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Art/MainIsland/Shore/"
    T, A, M = unreal.TextureCompressionSettings, unreal.TextureAddress, unreal.TextureMipGenSettings
    for name, ext, kind, wrap, mips in (("T_ShoreMap", ".exr", T.TC_HDR, A.TA_CLAMP, M.TMGS_NO_MIPMAPS), ("T_ShoreFoam", ".png", T.TC_MASKS, A.TA_WRAP, M.TMGS_FROM_TEXTURE_GROUP)):
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = src + name + ext, SHORE, name
        t.replace_existing = t.automated = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        x = unreal.load_asset(SHORE + "/" + name)
        for k, v in (("srgb", False), ("compression_settings", kind), ("address_x", wrap), ("address_y", wrap), ("mip_gen_settings", mips)):
            x.set_editor_property(k, v)
        if ext == ".exr":
            x.set_editor_property("never_stream", True)
        unreal.EditorAssetLibrary.save_asset(SHORE + "/" + name, only_if_is_dirty=False)
        unreal.log_warning("VV %s %dx%d" % (name, x.blueprint_get_size_x(), x.blueprint_get_size_y()))


def do_sea():
    import place_dorm_island_g29 as isle
    import place_dorm_west_g27 as base
    keep, base.MATS = base.MATS, "/Game/Art/MapOverhaul/Materials"
    g = isle.G("M_Map_StylizedOcean")
    base.MATS = keep
    g.m.set_editor_property("tangent_space_normal", False)
    uv = g.node("TextureCoordinate", u_tiling=180.0, v_tiling=180.0)
    pan = g.node("Panner", speed_x=0.025, speed_y=0.018)
    g.link(uv, pan, "Coordinate")
    ripple = g.node("TextureSample", texture=unreal.load_asset("/Game/Art/MapOverhaul/Textures/T_Map_Water_Normal"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    g.link(pan, ripple, "UVs")
    xy, z = g.pos()
    p = g.node("AppendVector")
    g.link(xy, p, "A")
    g.link(z, p, "B")
    sand = g.node("TextureObject", -900, texture=unreal.load_asset(base.TEXS + "/T_Dorm_WetSand_BC"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    c = custom(g, SEA, [("P", p, ""), ("Ripple", ripple, "RGB"), ("Cam", g.node("CameraVectorWS"), ""), ("Sand", sand, "")] + add_inputs(g),
               (("Normal", 3), ("Rough", 1), ("Spec", 1)))
    for prop, out in (("BASE_COLOR", "return"), ("NORMAL", "Normal"), ("ROUGHNESS", "Rough"), ("SPECULAR", "Spec")):
        g.out(c, prop, out)
    g.save()


def do_main():
    import main_terrain_mat_g34
    main_terrain_mat_g34.build("/Game/Art/MainIsland/Nature/Materials", "/Game/Art/MainIsland/Nature/Textures")


def do_dorm():
    import place_dorm_island_g29
    place_dorm_island_g29.do_terrain()


if __name__ == "__main__":
    for step in [a for a in sys.argv[1:] if a in ("tex", "sea", "main", "dorm")] or ["tex", "sea", "main", "dorm"]:
        {"tex": do_tex, "sea": do_sea, "main": do_main, "dorm": do_dorm}[step]()
