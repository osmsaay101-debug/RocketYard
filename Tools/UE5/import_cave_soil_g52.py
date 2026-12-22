"""
G-52: the material of the whole diggable mine, /Game/Art/DailyCave/M_CaveDig, and M_SoilChip for the clods that fly.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_soil_g52.py [tex] [check]"

"tex" brings the pictures in again (made by Tools/Blender/generate_cave_soil_textures_g52.py), otherwise only when they are missing. Built before = only the text
of the shader changes, because C++ holds the material and its nodes must not be deleted then.

M_CaveDig: vertex colour R = 1 earth that can be dug, 0 black rock; G = 1 cut by the pick; B = height over the floor / 400 cm. "Tint" colours the rock only.
Its pictures are placed by world position on the side the surface faces, chosen for each pixel, so neither UVs nor tangents are needed and no triangle edge shows.
Six pictures at most, four on most pixels: rock and earth are only both read along their border.
"""
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
SRC, DEST = ROOT + "SourceArt/Art/DailyCave/Textures/", "/Game/Art/DailyCave"
CAVE, MACRO = "/Game/Art/Cave/Textures/T_CaveRock_2K_", "/Game/Art/DormIsland/Textures/T_Dorm_Macro"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
TC = unreal.TextureCompressionSettings
TEX = {"T_CaveSoil_BC": (True, TC.TC_BC7), "T_CaveSoil_N": (False, TC.TC_NORMALMAP), "T_CaveSoil_Cut": (False, TC.TC_BC7)}

DIG = """
#define SS View.MaterialTextureBilinearWrapedSampler
#define R01(v,a,b) saturate(((v)-(a))/((b)-(a)))
#define GREY(c) dot(c, float3(0.35, 0.45, 0.2))
float3 N0 = normalize(VN), DX = ddx(P), DY = ddy(P);
// the side the picture comes from: noise frays the line between two sides
float3 w = abs(N0) + (Near.rgr - 0.5) * 0.10;
float2 uv, gx, gy; float3 T, B;
if (w.z >= w.x && w.z >= w.y) { uv = P.xy; gx = DX.xy; gy = DY.xy; T = float3(1, 0, 0); B = float3(0, 1, 0); }
else if (w.x >= w.y) { uv = float2(P.y, -P.z); gx = float2(DX.y, -DX.z); gy = float2(DY.y, -DY.z); T = float3(0, 1, 0); B = float3(0, 0, -1); }
else { uv = float2(P.x + 137.0, -P.z); gx = float2(DX.x, -DX.z); gy = float2(DY.x, -DY.z); T = float3(1, 0, 0); B = float3(0, 0, -1); }
uv += 24.0 * sin(uv.yx * float2(0.0093, 0.0081) + float2(P.z, P.y) * 0.003); // the repeat never sits on a straight grid
float R = saturate(VC.r), k = 0.0, edge = 0.0, hs = 0.5;
float3 col = 0, soil = 0; float2 n = 0, nr = 0; float3 off = 0;
float ro = 0.6, sp = 0.4, occ = 1.0;
[branch] if (R > 0.004)
{
    // earth is laid on from 26 sides instead of 6, so that it is not combed long on slanting walls; the rock keeps its beds level
    // (grain that changes with each frame, which the anti-aliasing melts into a soft passage from one side to the next)
    float2 px = Parameters.SvPosition.xy + 5.588238 * View.StateFrameIndexMod8;
    float gr = frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715)))) - 0.5;
    float3 f = round((N0 + (Near.rgr - 0.5) * 0.16) * 1.25 + gr * 0.14), d = normalize(f);
    float3 st = abs(d.z) > 0.9 ? float3(1, 0, 0) : normalize(float3(-d.y, d.x, 0)), sb = cross(st, d);
    sb *= sb.z > 0.0 ? -1.0 : 1.0;
    float2 rv = uv, rx = gx, ry = gy;
    uv = float2(dot(P, st), dot(P, sb)) + f.xy * float2(71.0, 113.0) + f.z * 47.0;
    uv += 9.0 * sin(uv.yx * float2(0.0093, 0.0081));
    gx = float2(dot(DX, st), dot(DX, sb)); gy = float2(dot(DY, st), dot(DY, sb));
    float4 s = So_BC.SampleGrad(SS, uv / 220.0, gx / 220.0, gy / 220.0);
    n = UnpackNormalMap(So_N.SampleGrad(SS, uv / 220.0, gx / 220.0, gy / 220.0)).xy;
    hs = s.a;
    // seen along the wall every mark looks like a hair: there the relief gets weaker
    float flat = lerp(0.22, 1.0, R01(abs(dot(N0, Parameters.CameraVector)), 0.15, 0.72));
    n *= flat;
    float t = R + ((hs - 0.45) * 1.3 + (Near.g - 0.45) * 0.9) * 4.0 * R * (1.0 - R);
    k = saturate((t - 0.5) * 6.0 + 0.5);
    edge = saturate(1.0 - abs(t - 0.42) * 4.0) * step(R, 0.999);
    soil = s.rgb;
    // beds of other earth on the walls, lumps of light and dark everywhere
    float z = P.z + (Far.g - 0.5) * 150.0, bed = sin(z * 0.029) + 0.7 * sin(z * 0.071 + 1.3), wall = saturate(1.35 - abs(N0.z) * 1.4);
    soil *= lerp(1.0, float3(0.74, 0.72, 0.72), R01(bed, 0.55, 0.95) * wall);
    soil *= lerp(1.0, float3(1.20, 1.15, 1.08), R01(-bed, 0.75, 1.15) * wall);
    soil *= lerp(float3(0.80, 0.79, 0.79), float3(1.15, 1.12, 1.08), saturate(Far.r * 0.6 + Near.g * 0.6 - 0.1));
    // trodden floor: paler and flatter
    float trod = R01(N0.z, 0.55, 0.85) * (1.0 - R01(VC.b, 0.04, 0.16));
    soil = lerp(soil, (GREY(soil) * 0.5 + 0.045) * float3(1.16, 0.97, 0.78), trod * 0.55);
    n *= 1.0 - 0.35 * trod;
    ro = 0.95; sp = 0.18; occ = lerp(0.45, 1.0, R01(hs, 0.05, 0.55));
    float g = saturate(VC.g * 2.2 - 0.6 + (hs - 0.45) * 0.9);
    [branch] if (g > 0.004)
    {
        float3 c = So_C.SampleGrad(SS, uv / 150.0, gx / 150.0, gy / 150.0).rgb;
        c = lerp(float3(0.5, 0.5, 0.55), c, flat);
        soil *= lerp(1.0, float3(0.72, 0.68, 0.65) * lerp(0.66, 1.20, c.b), g);
        n = lerp(n, n * 0.55 + (c.rg * 2.0 - 1.0) * 0.95, g);
        ro = lerp(ro, 0.62 + 0.22 * hs, g); sp = lerp(sp, 0.36, g);
    }
    off = st * n.x + sb * n.y;
    uv = rv; gx = rx; gy = ry;
}
[branch] if (k < 0.996)
{
    float3 r = Rk_D.SampleGrad(SS, uv / 260.0, gx / 260.0, gy / 260.0).rgb;
    nr = UnpackNormalMap(Rk_N.SampleGrad(SS, uv / 260.0, gx / 260.0, gy / 260.0)).xy;
    float g = GREY(r);
    col = lerp(g.xxx, r, 0.25) * float3(0.70, 0.88, 1.16) * lerp(0.62, 1.10, Near.g) * Tint.rgb;
    col *= 1.0 - 0.55 * edge;                                         // the earth casts a shadow on the rock beside it
    nr *= 1.25;
}
Rough = lerp(lerp(0.50, 0.70, Near.r), ro, k);
Spec = lerp(0.42, sp, k);
Occ = lerp(1.0 - 0.5 * edge, occ, k);
Normal = normalize(N0 + lerp(T * nr.x + B * nr.y, off, k));
return lerp(col, soil, k);
"""
CHIP = """
float g = dot(BC.rgb, float3(0.35, 0.45, 0.2));
Rough = 0.88;
return lerp(BC.rgb, g * float3(1.30, 0.94, 0.66), 0.35) * float3(0.92, 0.88, 0.84) * lerp(0.7, 1.1, BC.a) * Color.rgb;
"""


def log(m):
    unreal.log_warning("VV [G52] " + m)


def textures(again):
    for n, (srgb, how) in TEX.items():
        path = DEST + "/" + n
        if EAL.does_asset_exist(path) and not again:
            continue
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = SRC + n + ".png", DEST, n
        t.replace_existing = t.automated = True
        t.save = False
        TOOLS.import_asset_tasks([t])
        a = unreal.load_asset(path)
        a.set_editor_property("srgb", srgb)
        a.set_editor_property("compression_settings", how)
        a.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if how == TC.TC_NORMALMAP else unreal.TextureGroup.TEXTUREGROUP_WORLD)
        EAL.save_asset(path, only_if_is_dirty=False)
        log("texture %s %dx%d" % (n, a.blueprint_get_size_x(), a.blueprint_get_size_y()))


class Graph:
    def __init__(self, name, code, **props):
        self.path, self.y, self.code = DEST + "/" + name, -700, code
        self.new = not EAL.does_asset_exist(self.path)
        self.m = TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew()) if self.new else unreal.load_asset(self.path)
        for k, v in props.items():
            self.m.set_editor_property(k, v)

    def node(self, cls, *links, **props):
        n = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -1100 + 220 * min(len(links), 3), self.y)
        self.y += 130
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, n, pin), (cls, pin)
        return n

    def custom(self, outs, *links):
        c = self.node("Custom", code=self.code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description="CaveDig")
        ins, extra = [], []
        for name, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        for name, n in outs:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n))
            extra.append(o)
        c.set_editor_property("additional_outputs", extra)
        for name, src, out in links:
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(unreal.MaterialProperty, "MP_" + prop)), prop

    def save(self):
        if not self.new:
            MEL.get_material_property_input_node(self.m, unreal.MaterialProperty.MP_BASE_COLOR).set_editor_property("code", self.code)
        MEL.recompile_material(self.m)
        EAL.save_asset(self.path, only_if_is_dirty=False)
        log(self.path + (" built" if self.new else " mended"))


KIND = unreal.MaterialSamplerType


def dig():
    g = Graph("M_CaveDig", DIG, two_sided=True, tangent_space_normal=False)
    if g.new:
        def obj(p, k):
            return g.node("TextureObject", texture=unreal.load_asset(p), sampler_type=k)
        wp = g.node("WorldPosition")

        def mask(**k):
            return g.node("ComponentMask", ("", wp, ""), **{**dict(r=False, g=False, b=False, a=False), **k})
        x, y, z = mask(r=True), mask(g=True), mask(b=True)

        def lin(a, b, f, d):                                                          # (a + b * f) / d
            return g.node("Divide", ("A", g.node("Add", ("A", a, ""), ("B", g.node("Multiply", ("A", b, ""), const_b=f), "")), ""), const_b=d)

        def macro(d):
            uv = g.node("AppendVector", ("A", lin(x, z, 0.7, d), ""), ("B", lin(y, z, 0.4, d), ""))
            return g.node("TextureSample", ("UVs", uv, ""), texture=unreal.load_asset(MACRO), sampler_type=KIND.SAMPLERTYPE_MASKS, sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        c = g.custom((("Normal", 3), ("Rough", 1), ("Spec", 1), ("Occ", 1)),
                     ("So_BC", obj(DEST + "/T_CaveSoil_BC", KIND.SAMPLERTYPE_COLOR), ""), ("So_N", obj(DEST + "/T_CaveSoil_N", KIND.SAMPLERTYPE_NORMAL), ""),
                     ("So_C", obj(DEST + "/T_CaveSoil_Cut", KIND.SAMPLERTYPE_LINEAR_COLOR), ""),
                     ("Rk_D", obj(CAVE + "D", KIND.SAMPLERTYPE_COLOR), ""), ("Rk_N", obj(CAVE + "N", KIND.SAMPLERTYPE_NORMAL), ""),
                     ("Far", macro(2300.0), "RGB"), ("Near", macro(610.0), "RGB"), ("VN", g.node("VertexNormalWS"), ""), ("P", wp, ""), ("VC", g.node("VertexColor"), ""),
                     ("Tint", g.node("VectorParameter", parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1)), ""))
        for prop, out in (("BASE_COLOR", "return"), ("NORMAL", "Normal"), ("ROUGHNESS", "Rough"), ("SPECULAR", "Spec"), ("AMBIENT_OCCLUSION", "Occ")):
            g.out(c, prop, out)
    g.save()


def chip():
    g = Graph("M_SoilChip", CHIP, used_with_instanced_static_meshes=True, used_with_niagara_mesh_particles=True)
    if g.new:
        uv = g.node("Multiply", ("A", g.node("TextureCoordinate"), ""), ("B", g.node("ScalarParameter", parameter_name="Scale", default_value=0.5), ""))
        bc = g.node("TextureSample", ("UVs", uv, ""), texture=unreal.load_asset(DEST + "/T_CaveSoil_BC"), sampler_type=KIND.SAMPLERTYPE_COLOR)
        n = g.node("TextureSample", ("UVs", uv, ""), texture=unreal.load_asset(DEST + "/T_CaveSoil_N"), sampler_type=KIND.SAMPLERTYPE_NORMAL)
        c = g.custom((("Rough", 1),), ("BC", bc, "RGBA"), ("Color", g.node("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(1, 1, 1, 1)), ""))
        g.out(c, "BASE_COLOR", "return")
        g.out(c, "ROUGHNESS", "Rough")
        g.out(n, "NORMAL", "RGB")
    g.save()


def check():
    for p in (DEST + "/M_CaveDig", DEST + "/M_SoilChip", "/Game/Art/Cave/Materials/M_LabCave_Rock", "/Game/Art/Cave/Materials/M_Cave_PBRRock"):
        m = unreal.load_asset(p)
        MEL.recompile_material(m)
        s = MEL.get_statistics(m)
        log("%s: pixel %d vertex %d samplers %d samples %d parameters %s" % (p.split("/")[-1], s.num_pixel_shader_instructions, s.num_vertex_shader_instructions, s.num_samplers, s.num_pixel_texture_samples,
                                                                          [str(n) for n in MEL.get_vector_parameter_names(m)]))


if __name__ == "__main__":
    if sys.argv[1:] != ["check"]:
        textures("tex" in sys.argv)
        dig()
        chip()
    if "check" in sys.argv:
        check()
