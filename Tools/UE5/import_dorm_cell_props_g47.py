"""
G-47: the furniture and the lived-in things of the dorm cells, from SourceArt/Art/DormIsland to /Game/Art/DormIsland (no map is opened or saved).

  (no word)  textures, materials, meshes with LODs and simple collision
  check      sizes, triangles, LODs, collision, slots
  mats       also makes the two small materials again
  names      only those meshes, for example SM_PrisonBed SM_Dorm_CellDecor

Baked sets use M_Dorm_Baked (G-27). New: M_Dorm_CellBulb (slot "Bulb" of SM_Dorm_CellLamp, scalar "Glow", 0 = off, 1 = on) and M_Dorm_TapWater.
G-57: M_Dorm_ToiletPaper draws the roll and the sheet and gives them their size: scalars Radius and Length (cm), Wrap (1 = the sheet
starts on the roll), Swing (0..1, how much the sheet flutters), Fade (1 = whole, 0 = gone).
G-60: M_Dorm_EscapePoster rolls the big poster up under its lath (scalar Roll, 0 = hangs, 1 = rolled up); M_Dorm_RadioDial is the
scale of the radio (slot "Dial", scalar "Glow", 1 = the radio plays).
G-64: M_Dorm_MirrorGlass lies over the glass of the sink's mirror and shows what ADormMirror draws.
G-62: the number signs (build_dorm_cell_signs_g62.py) keep their old names, also the two materials the map lays over them.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_dorm_cell_props_g47.py"
"""
import sys

import unreal

SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/DormIsland/"
DEST = "/Game/Art/DormIsland"
MATS, TEXS = DEST + "/Materials", DEST + "/Textures"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
# name: LODs (part of the triangles, screen size), collision boxes in the file
MESHES = {
    "SM_PrisonBed": (((1.0, 1.0), (0.45, 0.34), (0.16, 0.14), (0.05, 0.05)), 3),
    "SM_PrisonSinkMirror": (((1.0, 1.0), (0.45, 0.30), (0.16, 0.13), (0.05, 0.05)), 4),
    "SM_ToiletBucket": (((1.0, 1.0), (0.45, 0.12), (0.15, 0.05)), 1),
    "SM_WallTPDispenser": (((1.0, 1.0), (0.40, 0.09), (0.12, 0.04)), 1),
    "SM_Dorm_CellLamp": (((1.0, 1.0), (0.45, 0.10), (0.15, 0.04)), 0),
    "SM_Dorm_CellLampCord": (((1.0, 1.0), (0.40, 0.20)), 0),
    "SM_Dorm_TapWater": (((1.0, 1.0),), 0),
    "SM_Dorm_CellDecor": (((1.0, 1.0), (0.50, 0.72), (0.22, 0.48)), 0),                      # cells 1-4 and the corridor
    "SM_Dorm_CellDecorB": (((1.0, 1.0), (0.50, 0.72), (0.22, 0.48)), 5),                     # cells 5-8
    "SM_Dorm_EscapePoster": (((1.0, 1.0),), 0),
    "SM_PrisonRadio": (((1.0, 1.0), (0.45, 0.10), (0.15, 0.04)), 1),
    "SM_Dorm_MainDoor_L": (((1.0, 1.0), (0.45, 0.35), (0.15, 0.12)), 1),
    "SM_Dorm_MainDoor_R": (((1.0, 1.0), (0.45, 0.35), (0.15, 0.12)), 1),
    "SM_Dorm_MainDoor_Lock": (((1.0, 1.0), (0.40, 0.15)), 0),
    "SM_CellNumberPlaque": (((1.0, 1.0), (0.45, 0.20), (0.15, 0.07)), 1),                      # G-62: the signs over the cells
    **{"SM_CellNumber_%02d" % n: (((1.0, 1.0), (0.40, 0.14), (0.12, 0.05)), 0) for n in range(1, 9)},
    "SM_Dorm_PaperRoll": (((1.0, 1.0),), 0),
    "SM_Dorm_PaperSheet": (((1.0, 1.0),), 0),
}
BRIGHT = {"WallTPDispenser": 0.72}
SHARED = {"SM_Dorm_MainDoor_L": "Dorm_MainDoor", "SM_Dorm_MainDoor_R": "Dorm_MainDoor", "SM_Dorm_MainDoor_Lock": "Dorm_MainDoor",
          "SM_CellNumberPlaque": "Dorm_CellSign", **{"SM_CellNumber_%02d" % n: "Dorm_CellSign" for n in range(1, 9)}}   # one set for several meshes


def log(m):
    unreal.log_warning("VV [G47] " + m)


def task(filename, folder, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, folder, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(folder + "/" + name)
    if not a:
        log("FAILED %s" % name)
    return a


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def baked_set(short):
    """T_<short>_BC/_N/_ORM and MI_<short>"""
    path, tex = MATS + "/MI_" + short, {}
    for k in ("BC", "N", "ORM"):
        t = tex[k] = task(SRC + "Textures/T_%s_%s.png" % (short, k), TEXS, "T_%s_%s" % (short, k))
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", {"BC": unreal.TextureCompressionSettings.TC_DEFAULT, "N": unreal.TextureCompressionSettings.TC_NORMALMAP,
                                                       "ORM": unreal.TextureCompressionSettings.TC_MASKS}[k])
        if k == "ORM":
            t.set_editor_property("max_texture_size", 1024)                       # wear and shine do not need the full size
        save(t)
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_" + short, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(MATS + "/M_Dorm_Baked"))
    for k, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.set_material_instance_scalar_parameter_value(mi, "Brightness", BRIGHT.get(short, 1.0))
    MEL.update_material_instance(mi)
    save(mi)
    return mi


# -- two small materials ---------------------------------------------------------------------------------------------
def new_material(name):
    path = MATS + "/" + name
    if EAL.does_asset_exist(path):                                                 # clearing the nodes of a material in use crashes: start clean, the path stays
        EAL.delete_asset(path)
    return TOOLS.create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())


def node(m, cls, x, y, **props):
    n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def out(n, prop, pin=""):
    assert MEL.connect_material_property(n, pin, getattr(unreal.MaterialProperty, "MP_" + prop)), prop


def custom(m, x, y, code, inputs, kind):
    c = node(m, "Custom", x, y, code=code, output_type=kind)
    ins = []
    for k in inputs:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", k)
        ins.append(i)
    c.set_editor_property("inputs", ins)
    for k, src in inputs.items():
        assert MEL.connect_material_expressions(src, "", c, k), k
    return c


def bulb():
    m = new_material("M_Dorm_CellBulb")
    F = unreal.CustomMaterialOutputType
    glow = node(m, "ScalarParameter", -700, 0, parameter_name="Glow", default_value=0.0)
    col = node(m, "VectorParameter", -700, 120, parameter_name="GlowColor", default_value=unreal.LinearColor(1.0, 0.60, 0.27, 1.0))
    power = node(m, "ScalarParameter", -700, 320, parameter_name="GlowStrength", default_value=14.0)
    uv = node(m, "TextureCoordinate", -700, 420)
    # brightest in the middle where the wire is; when it is off the glass is grey and dusty
    out(custom(m, -300, 0, "float b = 0.45 + 0.55 * exp(-pow((UV.y - 0.62) * 4.0, 2.0)); return Col.rgb * (Glow * Power * b);", {"Glow": glow, "Col": col, "Power": power, "UV": uv}, F.CMOT_FLOAT3), "EMISSIVE_COLOR")
    out(custom(m, -300, 250, "float w = exp(-pow((UV.y - 0.60) * 14.0, 2.0)); return lerp(float3(0.42, 0.39, 0.33), float3(0.16, 0.10, 0.05), w * 0.7) * lerp(1.0, 0.55, smoothstep(0.8, 1.0, UV.y));", {"UV": uv}, F.CMOT_FLOAT3), "BASE_COLOR")
    out(node(m, "Constant", -300, 420, r=0.16), "ROUGHNESS")
    MEL.recompile_material(m)
    save(m)
    return m


def water():
    m = new_material("M_Dorm_TapWater")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    m.set_editor_property("two_sided", False)
    F = unreal.CustomMaterialOutputType
    uv, t = node(m, "TextureCoordinate", -800, 0), node(m, "Time", -800, 120)
    # V 0..1 is the stream (it runs down), above 1 is the splash ring (it runs outwards and fades)
    wave = custom(m, -500, 0, """
float a = UV.x * 6.2832;
float s = saturate((UV.y - 1.0) * 2.0);
float v = UV.y < 1.0 ? UV.y * UV.y * 5.0 + UV.y * 9.0 - T * 11.0 : (UV.y - 1.0) * 26.0 - T * 13.0;
float w = 0.5 + 0.5 * sin(v * 2.3 + 1.4 * sin(a + v * 0.7)) * cos(v * 0.9 + a);
return float2(w, UV.y < 1.0 ? 1.0 : (1.0 - s) * (1.0 - s) * 0.55);""", {"UV": uv, "T": t}, F.CMOT_FLOAT2)
    tint = node(m, "VectorParameter", -500, 250, parameter_name="Tint", default_value=unreal.LinearColor(0.62, 0.74, 0.78, 1.0))
    out(custom(m, -200, 0, "return Tint.rgb * (0.55 + 0.75 * W.x);", {"Tint": tint, "W": wave}, F.CMOT_FLOAT3), "BASE_COLOR")
    out(custom(m, -200, 120, "return Tint.rgb * (0.010 + 0.030 * W.x * W.x);", {"Tint": tint, "W": wave}, F.CMOT_FLOAT3), "EMISSIVE_COLOR")
    out(custom(m, -200, 240, "return saturate(0.26 + 0.55 * W.x * W.x) * W.y;", {"W": wave}, F.CMOT_FLOAT1), "OPACITY")
    out(node(m, "Constant", -200, 360, r=0.08), "ROUGHNESS")
    MEL.recompile_material(m)
    save(m)
    return m


# What both the points and the picture need: the shape of the hanging sheet, noise, and the height of the embossed paper (cm in, 0..1 out)
PAPER_LIB = """
struct FPaper
{
    float H(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17.0; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
    float N(float3 x)
    {
        float3 i = floor(x), f = frac(x); f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(lerp(H(i), H(i + float3(1,0,0)), f.x), lerp(H(i + float3(0,1,0)), H(i + float3(1,1,0)), f.x), f.y),
                    lerp(lerp(H(i + float3(0,0,1)), H(i + float3(1,0,1)), f.x), lerp(H(i + float3(0,1,1)), H(i + float3(1,1,1)), f.x), f.y), f.z);
    }
    // how far the sheet hangs in front of the roll, s cm below it
    float Bulge(float s, float L, float T, float W)
    {
        return 0.55 * sin(s * 0.12 + 0.6) * smoothstep(0.0, 12.0, s) + 1.7 * exp((s - L) / 4.0) * saturate(s / 5.0) + W * sin(T * 8.0 - s * 0.12) * s * 0.032;
    }
    float Emboss(float2 p)
    {
        float2 g = p / 0.9167;
        float2 a = frac(g) - 0.5, b = frac(g + 0.5) - 0.5;
        return smoothstep(0.10, 0.0, min(dot(a, a), dot(b, b)) - 0.02);
    }
};
FPaper P;
"""


def paper():
    m = new_material("M_Dorm_ToiletPaper")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("tangent_space_normal", False)
    F = unreal.CustomMaterialOutputType
    num = lambda name, y, v: node(m, "ScalarParameter", -1100, y, parameter_name=name, default_value=v)
    A, B = node(m, "TextureCoordinate", -1100, 0, coordinate_index=0), node(m, "TextureCoordinate", -1100, 100, coordinate_index=1)
    R, L, W, Wrap, Fade = num("Radius", 200, 5.2), num("Length", 300, 3.5), num("Swing", 400, 0.0), num("Wrap", 500, 1.0), num("Fade", 600, 1.0)
    T, Pos = node(m, "Time", -1100, 700), node(m, "PreSkinnedPosition", -1100, 800)
    # kind K, and for paper: C = (across, along) in cm, along counted from the torn end so the print moves with the paper
    # (the FBX import turns V upside down)
    head = PAPER_LIB + """
A.y = 1.0 - A.y;
B.y = 1.0 - B.y;
float K = floor(B.x + 0.5);
float Ang = A.x * 6.2831853;
float S = max(B.y, 0.0) * L;
float2 C = K < 0.5 ? float2(A.x, L - S) : float2(A.y, A.x * 33.0);
float Rad = K < 3.5 ? lerp(1.8, R, B.y) : 1.8;
"""
    pins = {"A": A, "B": B, "R": R, "L": L}
    out(custom(m, -600, 900, PAPER_LIB + """
B.y = 1.0 - B.y;
float K = floor(B.x + 0.5);
float3 To = Pos;
if (K < 0.5)
{
    float Q = max(-B.y, 0.0) * Wrap, S = max(B.y, 0.0) * L, Out = R + 0.08;
    To = B.y < 0.0 ? float3(Out * cos(Q), Pos.y, Out * sin(Q)) : float3(Out + P.Bulge(S, L, T, W), Pos.y, -S);
}
else if (K < 3.5)
{
    To.xz = Pos.xz / max(length(Pos.xz), 0.001) * lerp(1.8, R, B.y);
}
return TransformLocalVectorToWorld(Parameters, To - Pos);""", {"B": B, "R": R, "L": L, "W": W, "Wrap": Wrap, "T": T, "Pos": Pos}, F.CMOT_FLOAT3), "WORLD_POSITION_OFFSET")
    out(custom(m, -600, 0, head + """
float3 Around = float3(cos(Ang), sin(Ang), 0.0);
if (K > 3.5)
{
    // grey-brown card, wound at a slant, with scraps of the last glued layer
    float Fibre = P.N(float3(Around.xy * 9.0, A.y * 2.5)) * 0.6 + P.N(float3(Around.xy * 31.0, A.y * 11.0)) * 0.4;
    float3 Col = lerp(float3(0.150, 0.098, 0.056), float3(0.270, 0.185, 0.112), Fibre);
    float Seam = abs(frac(A.y / 7.5 + A.x) - 0.5);
    Col *= lerp(0.55, 1.0, smoothstep(0.0, 0.018, Seam));
    float Scrap = smoothstep(0.60, 0.66, P.N(float3(Around.xy * 3.2 + 7.0, A.y * 0.9)) + 0.10 * Fibre);
    if (K < 4.5) Col = lerp(Col, float3(0.50, 0.475, 0.40), Scrap * 0.85);
    return Col * (K > 4.5 && K < 5.5 ? 0.45 : 1.0);
}
float3 Paper = float3(0.560, 0.532, 0.462);
if (K > 1.5)
{
    // the layers on the side, wound as a spiral: only as fine as the picture can show
    float Turns = Rad * 7.0 - A.x;
    float Line = lerp(0.5 + 0.5 * cos(Turns * 6.2831853), 0.5, saturate(fwidth(Rad * 7.0) * 1.6));
    float Uneven = P.N(float3(Rad * 5.0, Around.xy * 1.3));
    return Paper * lerp(0.62, 0.98, Line * 0.55 + Uneven * 0.45) * lerp(0.6, 1.0, saturate((Rad - 1.8) * 1.4));
}
float3 At = K < 0.5 ? float3(C * 0.45, 3.0) : float3(Around.xy * 2.2, C.x * 0.45);
float Dirt = smoothstep(0.55, 0.85, P.N(At) * 0.7 + P.N(At * 3.1) * 0.3);
float3 Col = lerp(Paper, float3(0.400, 0.335, 0.235), Dirt * 0.42) * lerp(0.86, 1.0, P.Emboss(C));
Col *= lerp(0.93, 1.03, P.N(K < 0.5 ? float3(C * 6.0, 1.0) : float3(Around.xy * 30.0, C.x * 6.0)));
// the line it is meant to tear along, every 11 cm
float D = abs(frac(C.y / 11.0 + 0.5) - 0.5) * 11.0;
return Col * lerp(0.68, 1.0, saturate(max(smoothstep(0.03, 0.10, D), step(0.62, frac(C.x * 2.4)))));""", pins, F.CMOT_FLOAT3), "BASE_COLOR")
    out(custom(m, -600, 300, head + """
float3 Nrm;
float3 Up, Side = float3(0.0, 1.0, 0.0);
if (K < 0.5)
{
    float Q = max(-B.y, 0.0) * Wrap;
    float Slope = B.y < 0.0 ? 0.0 : (P.Bulge(S + 0.05, L, T, W) - P.Bulge(max(S - 0.05, 0.0), L, T, W)) * 10.0;
    Nrm = B.y < 0.0 ? float3(cos(Q), 0.0, sin(Q)) : normalize(float3(1.0, 0.0, Slope));
    Up = float3(-Nrm.z, 0.0, Nrm.x);
}
else if (K < 1.5 || (K > 3.5 && K < 5.5))
{
    Nrm = float3(cos(Ang), 0.0, sin(Ang)) * (K > 4.5 ? -1.0 : 1.0);
    Up = float3(-Nrm.z, 0.0, Nrm.x);
}
else
{
    Nrm = float3(0.0, K < 2.5 || (K > 5.5 && K < 6.5) ? -1.0 : 1.0, 0.0);
    Up = float3(cos(Ang), 0.0, sin(Ang));
    Nrm = normalize(Nrm + Up * 0.22 * (P.N(float3(Rad * 6.0, cos(Ang) * 1.5, sin(Ang) * 1.5)) - 0.5));
}
if (K < 1.5)
{
    float Fine = saturate(1.0 - fwidth(C.x) * 4.0);
    float E = P.Emboss(C);
    Nrm = normalize(Nrm - 0.42 * Fine * (Side * -(P.Emboss(C + float2(0.05, 0.0)) - E) + Up * (P.Emboss(C + float2(0.0, 0.05)) - E)));
}
Nrm = normalize(TransformLocalVectorToWorld(Parameters, Nrm));
return K < 0.5 && dot(Nrm, Parameters.CameraVector) < 0.0 ? -Nrm : Nrm; // the sheet is seen from both sides""", dict(pins, W=W, Wrap=Wrap, T=T), F.CMOT_FLOAT3), "NORMAL")
    # little teeth at the torn end; a piece that was torn off goes in flecks
    out(custom(m, -600, 600, head + """
if (K > 0.5) return 1.0;
float Teeth = 0.10 + 0.22 * abs(frac(C.x * 2.4) - 0.5) * 2.0 + 0.25 * P.N(float3(C.x * 0.9, 2.0, 5.0));
float Fleck = P.N(float3(C * 3.0, 9.0)) * 0.7 + P.N(float3(C * 11.0, 4.0)) * 0.3;
return C.y < Teeth && B.y > 0.0 ? 0.0 : (Fade > 0.995 || Fleck < lerp(0.12, 0.88, Fade) ? 1.0 : 0.0);""", dict(pins, Fade=Fade), F.CMOT_FLOAT1), "OPACITY_MASK")
    out(node(m, "Constant", -300, 700, r=0.93), "ROUGHNESS")
    out(node(m, "Constant", -300, 760, r=0.25), "SPECULAR")
    MEL.recompile_material(m)
    save(m)
    return m


def picture(name, m, x, y, uv=None):
    t = task(SRC + "Textures/" + name + ".png", TEXS, name)
    t.set_editor_property("srgb", True)
    save(t)
    n = node(m, "TextureSampleParameter2D", x, y, parameter_name="Picture", texture=t)
    if uv:
        assert MEL.connect_material_expressions(uv, "", n, "UVs")
    return n


# the poster of the way out: how far down (cm) a point of the sheet lies, and where the wound part has it
ROLL = """
const float H = 218.0, Top = 225.0, Core = 1.5, Thick = 0.13, Pi = 3.14159265;
float K = floor(B.x + 0.5);
float S = A.y * H;
float Hang = lerp(H, 7.5, saturate(Roll));
float Q = max(S - Hang, 0.0);
float R = sqrt(Core * Core + (H - Hang) * Thick / Pi);
float Rho = sqrt(max(R * R - Q * Thick / Pi, Core * Core));
float Ang = 2.0 * Pi * (R - Rho) / Thick;
"""


def poster():
    m = new_material("M_Dorm_EscapePoster")
    m.set_editor_property("two_sided", True)
    m.set_editor_property("tangent_space_normal", False)
    F = unreal.CustomMaterialOutputType
    A, B = node(m, "TextureCoordinate", -1100, 0, coordinate_index=0), node(m, "TextureCoordinate", -1100, 100, coordinate_index=1)
    R = node(m, "ScalarParameter", -1100, 200, parameter_name="Roll", default_value=0.0)
    Side, Pos, VN = node(m, "TwoSidedSign", -1100, 300), node(m, "PreSkinnedPosition", -1100, 400), node(m, "VertexNormalWS", -1100, 500)
    pic = picture("T_Dorm_EscapePoster_BC", m, -900, -200)
    pins = {"A": A, "B": B, "Roll": R}
    out(custom(m, -600, 900, ROLL + """
float3 To = Pos;
if (K < 0.5)
{
    To.z = Top - min(S, Hang);
    // it does not lie quite flat: a little air behind the lower half
    To.x += 0.9 * sin(saturate(S / H) * Pi) * (1.0 - saturate(Roll * 3.0));
    if (S > Hang) To.xz = float2(1.2 + R, Top - Hang) + Rho * float2(-cos(Ang), -sin(Ang));
}
return TransformLocalVectorToWorld(Parameters, To - Pos);""", dict(pins, Pos=Pos), F.CMOT_FLOAT3), "WORLD_POSITION_OFFSET")
    out(custom(m, -600, 0, ROLL + """
if (K > 2.5) return float3(0.235, 0.165, 0.095);
if (K > 1.5) return float3(0.30, 0.27, 0.23);
float Fine = frac(sin(dot(floor(A * float2(3.0, 260.0)), float2(12.99, 78.23))) * 43758.5);
if (K > 0.5) return lerp(float3(0.150, 0.085, 0.042), float3(0.215, 0.130, 0.068), Fine);
float3 Back = float3(0.52, 0.46, 0.35) * (0.93 + 0.07 * Fine);
return Side > 0.0 ? Pic : lerp(Back, Pic, 0.10);""", dict(pins, Side=Side, Pic=pic), F.CMOT_FLOAT3), "BASE_COLOR")
    out(custom(m, -600, 400, ROLL + """
if (K > 0.5) return VN;
// folds of the sheet: it was carried here folded twice down and once across
float2 D = float2((A.x - 0.5) * 144.0, min(abs(A.y - 0.338), abs(A.y - 0.676)) * H);
float Tilt = exp(-abs(D.y) * 0.9) * 0.22 * sign(A.y - (A.y < 0.507 ? 0.338 : 0.676));
float Lean = exp(-abs(D.x) * 0.9) * 0.20 * sign(D.x) + 0.05 * sin(A.x * 9.0 + A.y * 5.0);
float3 N = S > Hang ? float3(cos(Ang), 0.0, sin(Ang)) : float3(1.0, 0.0, 0.0);
N = normalize(N + float3(-N.z, 0.0, N.x) * Tilt + float3(0.0, 1.0, 0.0) * Lean);
N = normalize(TransformLocalVectorToWorld(Parameters, N));
return dot(N, Parameters.CameraVector) < 0.0 ? -N : N;""", dict(pins, VN=VN), F.CMOT_FLOAT3), "NORMAL")
    out(node(m, "Constant", -300, 700, r=0.78), "ROUGHNESS")
    out(node(m, "Constant", -300, 760, r=0.30), "SPECULAR")
    MEL.recompile_material(m)
    save(m)
    return m


def mirror():
    """G-64, over the glass of the mirror: Reflection is the picture of ADormMirror, Amount 0..1 fades it in; dirt and cracks stay visible."""
    m = new_material("M_Dorm_MirrorGlass")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("use_translucency_vertex_fog", False)
    F = unreal.CustomMaterialOutputType
    # on the glass the plane's U runs to the left and its V upwards
    uv = node(m, "TextureCoordinate", -1300, 0)
    turned = [custom(m, -1080, 200 * i, code, {"P": uv}, F.CMOT_FLOAT2) for i, code in enumerate(("return float2(P.x, 1.0 - P.y);", "return 1.0 - P.xy;"))]
    glass = picture("T_Dorm_MirrorGlass_BC", m, -800, 300, turned[1])
    seen = node(m, "TextureSampleParameter2D", -800, 0, parameter_name="Reflection", texture=unreal.load_asset("/Engine/EngineResources/DefaultTexture"),
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    assert MEL.connect_material_expressions(turned[0], "", seen, "UVs")
    much = node(m, "ScalarParameter", -800, 600, parameter_name="Amount", default_value=0.0)
    pins = {"Seen": seen, "Glass": glass, "Much": much}
    out(custom(m, -350, 0, "return Seen * float3(0.88, 0.92, 0.90) * saturate(0.45 + 0.8 * Glass.g);", pins, F.CMOT_FLOAT3), "EMISSIVE_COLOR")
    out(custom(m, -350, 400, "return Much * smoothstep(0.16, 0.40, Glass.g) * 0.94;", pins, F.CMOT_FLOAT1), "OPACITY")
    MEL.recompile_material(m)
    save(m)
    return m


def dial():
    m = new_material("M_Dorm_RadioDial")
    pic, g = picture("T_PrisonRadio_Dial", m, -900, 0), node(m, "ScalarParameter", -900, 300, parameter_name="Glow", default_value=0.0)
    out(custom(m, -500, 0, "return Pic * lerp(0.62, 0.80, G);", {"Pic": pic, "G": g}, unreal.CustomMaterialOutputType.CMOT_FLOAT3), "BASE_COLOR")
    out(custom(m, -500, 200, "return Pic * float3(1.0, 0.72, 0.36) * G * 2.2;", {"Pic": pic, "G": g}, unreal.CustomMaterialOutputType.CMOT_FLOAT3), "EMISSIVE_COLOR")
    out(node(m, "Constant", -300, 400, r=0.18), "ROUGHNESS")
    MEL.recompile_material(m)
    save(m)
    return m


def signs():
    """The map lays these two over the number meshes (iron on the sign, mustard inside the cell): both draw the baked set now, so the map stays as it is."""
    for name in ("M_CellNumber_DarkIron", "M_CellPlaque_Mustard"):
        if EAL.does_asset_exist(DEST + "/" + name):
            EAL.delete_asset(DEST + "/" + name)
        m = TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
        for i, (k, kind) in enumerate((("BC", "COLOR"), ("N", "NORMAL"), ("ORM", "MASKS"))):
            t = node(m, "TextureSampleParameter2D", -600, 300 * i, parameter_name=k, texture=unreal.load_asset(TEXS + "/T_Dorm_CellSign_" + k), sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))
            for pin, prop in {"BC": (("RGB", "BASE_COLOR"),), "N": (("RGB", "NORMAL"),), "ORM": (("R", "AMBIENT_OCCLUSION"), ("G", "ROUGHNESS"), ("B", "METALLIC"))}[k]:
                out(t, prop, pin)
        MEL.recompile_material(m)
        save(m)


# meshes without a baked set
OWN = {"SM_Dorm_EscapePoster": ("M_Dorm_EscapePoster", poster), "SM_Dorm_TapWater": ("M_Dorm_TapWater", water), "SM_Dorm_PaperRoll": ("M_Dorm_ToiletPaper", paper), "SM_Dorm_PaperSheet": ("M_Dorm_ToiletPaper", paper)}


MADE = {}


def small(name, make):
    """Made once; the word mats makes it again (once a run: two meshes may share it)."""
    if name not in MADE:
        MADE[name] = make() if "mats" in sys.argv or not EAL.does_asset_exist(MATS + "/" + name) else unreal.load_asset(MATS + "/" + name)
    return MADE[name]


def shared(short):
    """One baked set for several meshes, brought in once a run."""
    if short not in MADE:
        MADE[short] = baked_set(short)
    return MADE[short]


# -- meshes ----------------------------------------------------------------------------------------------------------
def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import(only):
    sm = editor()
    for n, (lods, boxes) in MESHES.items():
        if only and n not in only:
            continue
        mats = {"Bulb": small("M_Dorm_CellBulb", bulb)} if n == "SM_Dorm_CellLamp" else {"Dial": small("M_Dorm_RadioDial", dial)} if n == "SM_PrisonRadio" else {}
        first = small(*OWN[n]) if n in OWN else shared(SHARED[n]) if n in SHARED else baked_set(n[3:])
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx = True, False, boxes > 0, True
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if EAL.does_asset_exist(DEST + "/" + n):                                   # a clean start: an import over a mesh keeps old slots and hulls; the map finds it again by its path
            EAL.delete_asset(DEST + "/" + n)
        mesh = task(SRC + n + ".fbx", DEST, n, o)
        slots = [str(s.material_slot_name) for s in mesh.static_materials]
        for i, s in enumerate(slots):
            mesh.set_material(i, mats.get(s, first))
        if len(lods) > 1:
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
            sm.set_lods(mesh, opt)
            sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        if not boxes:
            sm.remove_collisions(mesh)
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        save(mesh)
    if not only or any(n.startswith("SM_CellNumber") for n in only):
        signs()
    if not only or "SM_PrisonSinkMirror" in only:
        mirror()
    check(only)


def check(only):
    sm = editor()
    for n, (_, boxes) in MESHES.items():
        if only and n not in only:
            continue
        mesh = unreal.load_asset(DEST + "/" + n)
        b = mesh.get_bounding_box()
        tris = [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))]
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s hulls %d+%d of %d slots %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, tris, sm.get_convex_collision_count(mesh), sm.get_simple_collision_count(mesh), boxes,
            ["%s=%s" % (s.material_slot_name, s.material_interface.get_name() if s.material_interface else None) for s in mesh.static_materials]))


words = [w for w in sys.argv[1:] if "=" not in w]
names = [w for w in words if w in MESHES]
mirror() if words == ["mirror"] else check(names) if "check" in words else do_import(names)
