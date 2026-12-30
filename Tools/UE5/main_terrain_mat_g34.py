"""G-34: M_Main_Terrain, the one shader of the main island's ground (used by place_main_nature_g34.py).

Everything is placed by world position, so no UVs are needed and the pieces meet without a seam. The mask says where grass,
trodden earth and rock are; sand is what is left, wet sand comes from the height. Rock is read from two sides (its beds
stay level), flat rock turns into scree. Static switches drop the textures a piece of ground does not need.
"""
import unreal

import place_dorm_island_g29 as g29
import place_dorm_west_g27 as base
import shore_waves_g271 as shore

MEL = unreal.MaterialEditingLibrary
TILES = {"Gr": "IslandGrass", "Di": "Dirt", "Sa": "BeachSand", "We": "WetSand", "Sc": "Dirt", "Rx": "Volcano", "Ry": "Volcano"}
# mean brightness, how much brighter means higher, roughness (measured from the dorm pictures; grass made duller)
RELIEF = {"IslandGrass": (0.2317, 0.16, 0.85), "Dirt": (0.2194, 0.40, 0.93), "BeachSand": (0.5398, 0.50, 0.90), "WetSand": (0.1563, 0.33, 0.35), "Volcano": (0.2085, 0.26, 0.85)}
SIZE = {"TURF": 260.0, "DIRT": 240.0, "SAND": 250.0, "SCREE": 190.0, "CLIFF": 430.0}                # cm per tile
# slot -> static switches (sand, rock, only rock)
SLOTS = {"MI_MainIsland_Beach": (1, 0, 0), "MI_MainIsland_Grass": (0, 0, 0), "MI_MainIsland_DirtRoad": (0, 0, 0), "MI_MainIsland_CliffFoot": (1, 1, 0),
         "MI_MainIsland_VolcanoRock": (0, 1, 1)}

CODE = """
#define SS View.MaterialTextureBilinearWrapedSampler
#define R01(v,a,b) saturate(((v)-(a))/((b)-(a)))
// one layer: its relief is read from how bright it is (no third texture), and far away only its colour is read
#define LAYER(T,uv,gx,gy) { T##c = T##_BC.SampleGrad(SS, uv, gx, gy).rgb; \\
    T##o = float2(0.92 + clamp((dot(T##c, float3(0.35, 0.45, 0.2)) / T##_AV - 1.0) * T##_UP, -0.4, 0.08), T##_RO); [branch] if (Fine > 0.0) { \\
    T##n = UnpackNormalMap(T##_N.SampleGrad(SS, uv, gx, gy)).xy * Fine; } }
// G-338: the same rock five times as big over it, so that the mountain has beds and breaks from far away and does not repeat near by
#define BIG(T,uv,gx,gy,w) { bigc += w * T##_BC.SampleGrad(SS, (uv) * 0.19 + 0.37, (gx) * 0.19, (gy) * 0.19).rgb; [branch] if (Dist < 24000.0) \\
    bign += w * UnpackNormalMap(T##_N.SampleGrad(SS, (uv) * 0.19 + 0.37, (gx) * 0.19, (gy) * 0.19)).xy; }
#define EMPTY(T) float3 T##c = 0; float2 T##n = 0, T##o = float2(0.92, 0.88);
""" + shore.STEPS + """float3 N0 = normalize(VN), DX = ddx(P), DY = ddy(P);
float Fine = 1.0 - smoothstep(2000.0, 3600.0, Dist), Z = P.z;
float3 col = 0, off = 0; float rough = 0.9, ao = 1, spec = 0.1, k = 0;
EMPTY(Gr) EMPTY(Di) EMPTY(Sa) EMPTY(We) EMPTY(Sc) EMPTY(Rx) EMPTY(Ry)
float3 rc = 0, rn = 0; float rr = 1, ra = 1, wetr = 0;
[branch] if (UseRock > 0.5 && (OnlyRock > 0.5 || M.b > 0.03))
{
    float side = saturate((abs(N0.x) - abs(N0.y)) * 4.0 + 0.5), v = (Far.r * 70.0 - Z) / CLIFF;       // the beds rise and sink
    float2 bx = float2(-DX.z, -DY.z) / CLIFF;
    [branch] if (side > 0.0) LAYER(Rx, float2(P.y / CLIFF, v), float2(DX.y / CLIFF, bx.x), float2(DY.y / CLIFF, bx.y))
    [branch] if (side < 1.0) LAYER(Ry, float2(P.x / CLIFF, v), float2(DX.x / CLIFF, bx.x), float2(DY.x / CLIFF, bx.y))
    float3 bigc = 0; float2 bign = 0;
    [branch] if (side > 0.0) BIG(Rx, float2(P.y / CLIFF, v), float2(DX.y / CLIFF, bx.x), float2(DY.y / CLIFF, bx.y), side)
    [branch] if (side < 1.0) BIG(Ry, float2(P.x / CLIFF, v), float2(DX.x / CLIFF, bx.x), float2(DY.x / CLIFF, bx.y), (1.0 - side))
    float2 ro = lerp(Ryo, Rxo, side);
    rc = lerp(Ryc, Rxc, side);
    rn = lerp(float3(Ryn.x, 0, -Ryn.y), float3(0, Rxn.x, -Rxn.y), side) * 1.15;
    rn += lerp(float3(bign.x, 0, -bign.y), float3(0, bign.x, -bign.y), side) * lerp(1.25, 0.65, Fine);
    float bigg = dot(bigc, float3(0.35, 0.45, 0.2)) / Rx_AV;
    rc *= lerp(1.0, clamp(bigg, 0.35, 1.9), lerp(0.95, 0.55, Fine));
    k = OnlyRock > 0.5 ? 1.0 : saturate((M.b + (ro.x - 0.75) * 0.8 - 0.5) * 3.2 + 0.5);
    float grey = dot(rc, float3(0.35, 0.45, 0.2));
    rc = lerp(rc, grey * float3(1.02, 1.0, 0.98), 0.45);
    float3 black = float3(0.36, 0.35, 0.36), ochre = float3(1.12, 0.78, 0.50), plain = float3(0.62, 0.59, 0.58);
    float3 tone = lerp(plain, black, R01(Band.r, 0.52, 0.66));
    rc *= lerp(tone, ochre, 0.60 * R01(Band.g + (Near.b - 0.5) * 0.25, 0.60, 0.74));
    rr = ro.y; ra = ro.x;
    float top = N0.z + (Near.g - 0.5) * 0.30;
    [branch] if (top > 0.78)
    {
        LAYER(Sc, P.xy / SCREE, DX.xy / SCREE, DY.xy / SCREE)
        float flat_ = R01(top + (Sco.x - 0.75) * 0.35, 0.87, 0.95);
        float3 sc = dot(Scc, float3(0.35, 0.45, 0.2)) * lerp(float3(0.74, 0.70, 0.69), float3(1.12, 0.86, 0.64), R01(Far.g, 0.50, 0.75));
        sc = lerp(sc, dot(Scc, float3(0.35, 0.45, 0.2)) * float3(0.62, 0.74, 0.34), 0.8 * R01(Near.b + (Sco.x - 0.75) * 0.6, 0.50, 0.66) * R01(Z, 250.0, 500.0));   // moss on the shelves
        rc = lerp(rc, sc, flat_); rn = lerp(rn, float3(Scn * 1.2, 0), flat_); rr = lerp(rr, Sco.y, flat_); ra = lerp(ra, Sco.x, flat_);
    }
    rc *= lerp(0.42, 1.0, R01(Hollow, 0.15, 0.70)) * lerp(1.0, 1.18, R01(Hollow, 0.82, 1.0)) * lerp(1.0, 0.72, R01(Far.r, 0.40, 0.80));
    wetr = 1.0 - R01(Z + (Near.r - 0.5) * 60.0, 90.0, 170.0);
    rc *= lerp(1.0, float3(0.45, 0.46, 0.40), wetr);
    rr *= 1.0 - 0.5 * wetr;
}
[branch] if (OnlyRock < 0.5 && k < 0.999)
{
    float green = 1.0;
    [branch] if (UseSand < 0.5 || M.r > 0.13)
    {
        float lean = M.g + (Near.b - 0.5) * 0.35, bare = 0.0;
        [branch] if (lean > 0.118)
        {
            LAYER(Di, P.xy / DIRT, DX.xy / DIRT, DY.xy / DIRT)
            bare = saturate((lean + (Dio.x - 0.75) * 0.9 - 0.5) * 3.2 + 0.5);
        }
        [branch] if (bare < 0.999) LAYER(Gr, P.xy / TURF, DX.xy / TURF, DY.xy / TURF)
        Grc = lerp(Grc, dot(Grc, float3(0.35, 0.45, 0.2)) * float3(1.02, 1.12, 0.62), 0.22);          // less neon
        float3 lawn = Grc * float3(0.90, 0.66, 0.98);
        lawn = lerp(lawn, Grc * float3(1.10, 0.76, 0.90), 0.75 * R01(Far.g, 0.52, 0.80));        // sunburnt patches
        lawn = lerp(lawn, Grc * float3(0.56, 0.50, 0.66), 0.70 * R01(Near.r, 0.50, 0.85));       // lush dark ones
        float3 soil = Dic * lerp(float3(0.86, 0.80, 0.76), float3(1.10, 1.05, 1.0), Near.g);
        soil = lerp(soil, dot(soil, float3(0.35, 0.45, 0.2)) * float3(1.10, 0.99, 0.86), 0.62);
        col = lerp(lawn, soil, bare);
        off = float3(lerp(Grn, Din * 1.1, bare), 0);
        rough = lerp(Gro.y, Dio.y, bare);
        ao = lerp(Gro.x, Dio.x, bare);
        spec = lerp(0.03, 0.10, bare);
        col *= 1.0 - 0.22 * saturate(1.0 - abs(bare - 0.45) * 2.6);                             // a thin dark rim where the turf ends
        green = saturate((M.r + (Gro.x - 0.75) * 0.9 - 0.5) * 3.5 + 0.5);
    }
    else green = 0.0;
    [branch] if (UseSand > 0.5 && green < 0.999)
    {
        LAYER(Sa, P.xy / SAND, DX.xy / SAND, DY.xy / SAND)
        float wet = saturate(1.0 - R01(Z + (Near.r - 0.5) * 55.0 + (Sao.x - 0.75) * 40.0, 96.0, 142.0));
        [branch] if (wet > 0.0) LAYER(We, P.xy / SAND, DX.xy / SAND, DY.xy / SAND)
        float3 dry = Sac * lerp(float3(0.88, 0.86, 0.84), float3(1.04, 1.03, 1.02), Far.r);
        col = lerp(lerp(dry, Wec, wet), col, green);
        off = lerp(float3(lerp(San, Wen, wet), 0), off, green);
        rough = lerp(lerp(Sao.y, Weo.y, wet), rough, green);
        ao = lerp(lerp(Sao.x, Weo.x, wet), ao, green);
        spec = lerp(lerp(0.08, 0.35, wet), spec, green);
    }
    col *= lerp(1.0, float3(0.74, 0.75, 0.70), R01(Far.r, 0.42, 0.80));                          // big soft patches hide the tiles
}
col = lerp(col, rc, k); off = lerp(off, rn, k); rough = lerp(rough, rr, k); ao = lerp(ao, ra, k); spec = lerp(spec, 0.15 + 0.25 * wetr, k);
[branch] if (UseSand > 0.5 && Z < 250.0 && k < 0.95)                                            // G-271: the waves
{
    """ + shore.WAVE + "#define ON (1.0 - k)\n" + shore.SAND + """
}
Normal = normalize(N0 + off);
Rough = rough; Occ = ao; Spec = spec;
return col;
"""


def picture(tile, t):
    return unreal.load_asset("/Game/Art/MainIsland/Nature/Textures/T_Main_Volcano_" + t if tile == "Volcano" else "%s/T_Dorm_%s_%s" % (base.TEXS, tile, t))


def code():
    return "".join("#define %s_AV %.4f\n#define %s_UP %.3f\n#define %s_RO %.2f\n" % (k, RELIEF[t][0], k, RELIEF[t][1], k, RELIEF[t][2]) for k, t in TILES.items()) + "".join(
        "#define %s %.1f\n" % q for q in SIZE.items()) + CODE


def renew(path):
    """The built material keeps its nodes: only the text and the rock's pictures change"""
    m = unreal.load_asset(path)
    c = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    c.set_editor_property("code", code())
    names = [str(n) for n in MEL.get_material_expression_input_names(c)]
    for name, n in zip(names, MEL.get_inputs_for_material_expression(m, c)):
        if name[:3] in ("Rx_", "Ry_"):
            n.set_editor_property("texture", picture("Volcano", name[3:]))
    MEL.recompile_material(m)
    base.EAL.save_asset(path, only_if_is_dirty=False)


def build(mats, texs):
    """mats: folder of the material and its instances; texs: folder of the mask"""
    keep, base.MATS = base.MATS, mats
    g = g29.G("M_Main_Terrain")
    base.MATS = keep
    g.m.set_editor_property("tangent_space_normal", False)
    xy, z = g.pos()
    comp = {}
    for k, r, gr in (("x", True, False), ("y", False, True)):
        comp[k] = g.node("ComponentMask", r=r, g=gr, b=False, a=False)
        g.link(xy, comp[k])

    def pair(a, b, size):
        n = g.node("AppendVector")
        g.link(a, n, "A")
        g.link(b, n, "B")
        return g.op("Divide", n, size) if size else n
    inp = []

    for short, tile in TILES.items():
        for t in ("BC", "N"):
            n = g.node("TextureObject", -900, texture=picture(tile, t), sampler_type=getattr(
                unreal.MaterialSamplerType, "SAMPLERTYPE_" + {"BC": "COLOR", "N": "NORMAL"}[t]))
            inp.append(("%s_%s" % (short, t), n, ""))

    def grey(name, tex, uv):
        n = g.node("TextureSampleParameter2D", -900, parameter_name=name, texture=unreal.load_asset(tex), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
                   sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        g.link(uv, n, "UVs")
        inp.append((name, n, "RGB"))
    macro = base.TEXS + "/T_Dorm_Macro"
    x0, x1, y0, y1 = -12200.0, 5600.0, -17200.0, 15200.0
    grey("M", texs + "/T_Main_GroundMask", g.op("Divide", g.op("Subtract", xy, g.node("Constant2Vector", r=x0, g=y0)), g.node("Constant2Vector", r=x1 - x0, g=y1 - y0)))
    grey("Far", macro, g.op("Divide", xy, 2130.0))
    grey("Near", macro, g.op("Divide", xy, 570.0))
    along = g.op("Divide", g.op("Add", comp["x"], comp["y"]), 5200.0)
    grey("Band", macro, pair(along, g.op("Divide", z, 1150.0), None))
    vn, vc = g.node("VertexNormalWS"), g.node("VertexColor")
    p3, dist = g.node("AppendVector"), g.node("PixelDepth")
    g.link(xy, p3, "A")
    g.link(z, p3, "B")
    inp += [("VN", vn, ""), ("P", p3, ""), ("Dist", dist, ""), ("Hollow", vc, "R")]
    for name in ("UseSand", "UseRock", "OnlyRock"):
        s = g.node("StaticSwitchParameter", parameter_name=name, default_value=False)
        g.link(g.val(1.0), s, "True")
        g.link(g.val(0.0), s, "False")
        inp.append((name, s, ""))
    inp += shore.add_inputs(g)
    c = g.node("Custom", -100, code=code(), output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description="MainTerrain")
    ins = []
    for name, _, _ in inp:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        ins.append(i)
    c.set_editor_property("inputs", ins)
    outs = []
    for name, t in (("Normal", "CMOT_FLOAT3"), ("Rough", "CMOT_FLOAT1"), ("Occ", "CMOT_FLOAT1"), ("Spec", "CMOT_FLOAT1")):
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", name)
        o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, t))
        outs.append(o)
    c.set_editor_property("additional_outputs", outs)
    for name, n, out in inp:
        g.link(n, c, name, out)
    g.out(c, "BASE_COLOR", "return")
    g.out(c, "NORMAL", "Normal")
    g.out(c, "ROUGHNESS", "Rough")
    g.out(c, "SPECULAR", "Spec")
    g.out(c, "AMBIENT_OCCLUSION", "Occ")
    g.save()
    for name, flags in SLOTS.items():
        path = mats + "/" + name
        mi = unreal.load_asset(path) if base.EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, mats, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, g.m)
        for k, v in zip(("UseSand", "UseRock", "OnlyRock"), flags):
            MEL.set_material_instance_static_switch_parameter_value(mi, k, bool(v))
        MEL.update_material_instance(mi)
        base.EAL.save_asset(path, only_if_is_dirty=False)
