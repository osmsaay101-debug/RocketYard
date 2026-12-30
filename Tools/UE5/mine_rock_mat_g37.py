"""G-37: the rock, floor and soil of the mine (used by import_mine_g37.py). One shader text, four materials written over the old ones.

Pictures are placed by world position from three sides, so nothing stretches and pieces meet without a seam. Vertex colour:
R = open to hollow, G = dry to wet, B = rock to trodden floor; meshes without colours (the dug walls) are white = bare dry rock.
"""
import unreal

MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
DORM, MINE = "/Game/Art/DormIsland/Textures/", "/Game/Art/MainIsland/Mine/Textures/"
# path: defines (SOIL: earth on all sides; TONE: colour of the rock; FLOOR: reads the floor and damp from the vertex colour)
MATERIALS = {
    "/Game/Art/Cave/Materials/M_Cave_PBRRock": dict(SOIL=0, FLOOR=1, TONE=(1.32, 1.26, 1.20), DUST=0.35),
    "/Game/Art/Cave/Materials/M_Cave_PBRBedrock": dict(SOIL=0, FLOOR=0, TONE=(0.50, 0.50, 0.54), DUST=0.0),
    "/Game/Art/MineElevator/M_MineSoil_PBR": dict(SOIL=1, FLOOR=0, TONE=(1.0, 0.96, 0.90), DUST=0.0),
    "/Game/Art/MineElevator/M_OreNode_Rock": dict(SOIL=0, FLOOR=0, TONE=(0.95, 0.93, 0.93), DUST=0.2),
}
CODE = """
#define SS View.MaterialTextureBilinearWrapedSampler
#define R01(v,a,b) saturate(((v)-(a))/((b)-(a)))
#define GREY(c) dot(c, float3(0.35, 0.45, 0.2))
float3 N0 = normalize(VN), DX = ddx(P), DY = ddy(P);
float Fine = 1.0 - smoothstep(1800.0, 3200.0, Dist);
// some meshes have smeared normals: the sides are chosen by the real face
float3 Nf = normalize(cross(DY, DX));
Nf *= dot(Nf, N0) < 0.0 ? -1.0 : 1.0;
float3 w = pow(abs(normalize(N0 * 0.4 + Nf * 0.6)), 6.0);
w /= w.x + w.y + w.z;
w = saturate((w - 0.12) * 1.5);
w /= max(w.x + w.y + w.z, 0.001);
float3 col = 0, off = 0; float3 orm = float3(1, 0.88, 0.5);
#if SOIL
#define TILE 230.0
#define BC_ So_BC
#define N_ So_N
#else
#define TILE 400.0
#define BC_ Rk_BC
#define N_ Rk_N
#endif
float rise = (Far.r - 0.4) * 30.0;                                   // the beds rise and sink
float3 o3 = 0;
[branch] if (w.x > 0.0)
{
    float2 uv = float2(P.y, rise - P.z) / TILE, gx = float2(DX.y, -DX.z) / TILE, gy = float2(DY.y, -DY.z) / TILE;
    col += BC_.SampleGrad(SS, uv, gx, gy).rgb * w.x;
    [branch] if (Fine > 0.0) { float2 n = UnpackNormalMap(N_.SampleGrad(SS, uv, gx, gy)).xy; off += float3(0, n.x, -n.y) * w.x; }
#if !SOIL
    o3 += Rk_O.SampleGrad(SS, uv, gx, gy).rgb * w.x;
#endif
}
[branch] if (w.y > 0.0)
{
    float2 uv = float2(P.x + 137.0, rise - P.z) / TILE, gx = float2(DX.x, -DX.z) / TILE, gy = float2(DY.x, -DY.z) / TILE;
    col += BC_.SampleGrad(SS, uv, gx, gy).rgb * w.y;
    [branch] if (Fine > 0.0) { float2 n = UnpackNormalMap(N_.SampleGrad(SS, uv, gx, gy)).xy; off += float3(n.x, 0, -n.y) * w.y; }
#if !SOIL
    o3 += Rk_O.SampleGrad(SS, uv, gx, gy).rgb * w.y;
#endif
}
float fl = 0;
#if FLOOR
fl = saturate((1.0 - VC.b) * 1.35);
#endif
[branch] if (w.z > 0.0 && fl < 0.999)
{
    float2 uv = P.xy / TILE, gx = DX.xy / TILE, gy = DY.xy / TILE;
    col += BC_.SampleGrad(SS, uv, gx, gy).rgb * w.z;
    [branch] if (Fine > 0.0) { float2 n = UnpackNormalMap(N_.SampleGrad(SS, uv, gx, gy)).xy; off += float3(n, 0) * w.z; }
#if !SOIL
    o3 += Rk_O.SampleGrad(SS, uv, gx, gy).rgb * w.z;
#endif
}
off *= Fine;
float spec = 0.22;
#if SOIL
float sg = GREY(col);
col = lerp(col, sg * float3(1.12, 0.98, 0.84), 0.45) * float3(0.98, 0.90, 0.84);
col *= lerp(float3(1.12, 1.02, 0.92), float3(0.74, 0.74, 0.78), R01(Near.g, 0.35, 0.75));      // bands of other earth
col *= lerp(1.0, 0.80, R01(Band.r, 0.50, 0.62));
orm = float3(0.95, 0.94 - 0.25 * R01(Near.r, 0.6, 0.9), 0.5);
#else
orm = fl < 0.999 ? o3 / max(w.x + w.y + w.z * (fl < 0.999), 0.001) : orm;
#endif
col *= TONE;
#if !SOIL
col *= lerp(1.0, float3(1.10, 0.90, 0.70), 0.75 * R01(Band.g, 0.56, 0.72));                   // an ochre bed now and then
col *= lerp(1.0, 0.66, R01(Band.r, 0.54, 0.66));                                                 // and a dark one
col *= lerp(0.86, 1.12, Near.g);
#endif
float hollow = 1.0, wet = 0.0;
#if FLOOR
hollow = VC.r;
wet = saturate((1.0 - VC.g) * 1.2 + (Near.b - 0.45) * 0.9 - 0.25);
[branch] if (fl > 0.001)
{
    float2 uv = P.xy / 240.0, gx = DX.xy / 240.0, gy = DY.xy / 240.0;
    float3 e = So_BC.SampleGrad(SS, uv, gx, gy).rgb;
    float2 n = 0;
    [branch] if (Fine > 0.0) n = UnpackNormalMap(So_N.SampleGrad(SS, uv, gx, gy)).xy * Fine;
    float g = GREY(e);
    e = lerp(e, g * float3(1.04, 0.98, 0.92), 0.70) * lerp(0.62, 0.92, Near.g);
    float up = (orm.z - 0.5) * 0.9 + (Far.g - 0.45) * 0.8;                                      // rock shows through where it stands higher
    float k = saturate(fl * 1.6 - 0.25 - max(0.0, up) * 1.2);
    k = fl > 0.999 ? 1.0 : k;
    float pud = R01(Far.b + (g - 0.22) * 0.9, 0.62, 0.70) * fl;                                  // puddles
    e *= lerp(1.0, 0.42, pud);
    col = lerp(col, e, k);
    off = lerp(off, float3(n * (1.0 - pud) * 1.1, 0), k);
    orm = lerp(orm, float3(1, lerp(0.93, 0.17, pud), 0.5), k);
    spec = lerp(spec, 0.30, pud * k);
    wet *= 1.0 - k;
    N0 = normalize(lerp(N0, float3(0, 0, 1), pud * k * 0.8));
}
#endif
#if !SOIL
float dust = DUST * R01(N0.z + (orm.z - 0.5) * 0.4, 0.55, 0.95) * (1.0 - fl);
col = lerp(col, GREY(col) * float3(1.30, 1.16, 1.00), dust);
#endif
col *= lerp(0.46, 1.0, R01(hollow, 0.10, 0.62)) * lerp(1.0, 1.12, R01(hollow, 0.85, 1.0));
col *= lerp(1.0, float3(0.60, 0.62, 0.64), wet);
Rough = lerp(orm.y, 0.22, wet * 0.85);
Occ = lerp(0.55, 1.0, orm.x) * lerp(0.6, 1.0, hollow);
Spec = lerp(spec, 0.42, wet);
Normal = normalize(N0 + off * 1.1);
return col;
"""


def shift(m, wp):
    """World position minus the vector "TexShift": a rock that moves (ACaveSecretDoor) takes its picture along"""
    p = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -1750, -760)
    p.set_editor_property("parameter_name", "TexShift")
    p.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
    n = MEL.create_material_expression(m, unreal.MaterialExpressionSubtract, -1600, -860)
    assert MEL.connect_material_expressions(wp, "", n, "A") and MEL.connect_material_expressions(p, "", n, "B")
    return n


def add_shift(path):
    """The same for a material that was built before: everything that read the world position reads the shifted one"""
    m = unreal.load_asset(path)
    if "TexShift" in [str(n) for n in MEL.get_vector_parameter_names(m)]:
        return m
    todo, seen, users = [MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)], set(), []
    wp = None
    while todo:
        n = todo.pop()
        if not n or n.get_name() in seen:
            continue
        seen.add(n.get_name())
        for i, q in enumerate(MEL.get_inputs_for_material_expression(m, n)):
            if q and isinstance(q, unreal.MaterialExpressionWorldPosition):
                wp = q
                users.append((n, str(MEL.get_material_expression_input_names(n)[i])))
            else:
                todo.append(q)
    new = shift(m, wp)
    for n, pin in users:
        assert MEL.connect_material_expressions(new, "", n, "" if isinstance(n, unreal.MaterialExpressionComponentMask) else pin), (n.get_name(), pin)
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    unreal.log_warning("VV [G49] TexShift goes into %s" % [(n.get_name(), q) for n, q in users])
    return m


def build(path):
    d = MATERIALS[path]
    m = unreal.load_asset(path)
    head = "".join("#define %s %s\n" % (k, "float3(%.3f, %.3f, %.3f)" % v if isinstance(v, tuple) else v) for k, v in d.items())
    c = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    if c and isinstance(c, unreal.MaterialExpressionCustom):                       # built before: only the text changes
        c.set_editor_property("code", head + CODE)
        MEL.recompile_material(m)
        EAL.save_asset(path, only_if_is_dirty=False)
        return m
    # the old nodes stay, cut off: C++ holds some of these materials, and their nodes cannot be deleted while it does
    m.set_editor_property("tangent_space_normal", False)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    y = [-900]

    def node(cls, x=-700, **p):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y[0])
        y[0] += 130
        for k, v in p.items():
            n.set_editor_property(k, v)
        return n

    def link(a, b, pin="", out=""):
        assert MEL.connect_material_expressions(a, out, b, pin), (a.get_name(), b.get_name(), pin)
    inp = []
    tex = [("So_BC", DORM + "T_Dorm_Dirt_BC", "COLOR"), ("So_N", DORM + "T_Dorm_Dirt_N", "NORMAL")]
    if not d["SOIL"]:
        tex = [("Rk_BC", MINE + "T_Mine_Rock_BC", "COLOR"), ("Rk_N", MINE + "T_Mine_Rock_N", "NORMAL"), ("Rk_O", MINE + "T_Mine_Rock_ORM", "MASKS")] + (tex if d["FLOOR"] else [])
    for n, t, k in tex:
        inp.append((n, node("TextureObject", texture=unreal.load_asset(t), sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + k)), ""))
    wp = shift(m, node("WorldPosition", -1900))

    def mask(r, g, b):
        c = node("ComponentMask", -1350, r=r, g=g, b=b, a=False)
        link(wp, c)
        return c

    def op(kind, a, b):
        n = node(kind, -1150)
        link(a, n, "A")
        if hasattr(b, "get_name"):
            link(b, n, "B")
        else:
            n.set_editor_property("const_b", float(b))
        return n

    def pair(a, b):
        n = node("AppendVector", -1050)
        link(a, n, "A")
        link(b, n, "B")
        return n
    x, yy, z = mask(True, False, False), mask(False, True, False), mask(False, False, True)
    along = op("Add", x, op("Multiply", yy, 0.8))

    def macro(name, uv):
        n = node("TextureSample", texture=unreal.load_asset(DORM + "T_Dorm_Macro"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
                 sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        link(uv, n, "UVs")
        inp.append((name, n, "RGB"))
    macro("Far", pair(op("Divide", op("Add", x, op("Multiply", z, 0.7)), 1900.0), op("Divide", op("Add", yy, op("Multiply", z, 0.4)), 1900.0)))
    macro("Near", pair(op("Divide", along, 610.0), op("Divide", op("Add", z, op("Multiply", op("Subtract", yy, x), 0.5)), 610.0)))
    macro("Band", pair(op("Divide", along, 4200.0), op("Divide", z, 760.0)))
    inp += [("VN", node("VertexNormalWS"), ""), ("P", wp, ""), ("Dist", node("PixelDepth"), "")]
    if d["FLOOR"]:
        inp.append(("VC", node("VertexColor"), ""))
    c = node("Custom", -300, code=head + CODE, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description="MineRock")
    ins = []
    for n, _, _ in inp:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", n)
        ins.append(i)
    c.set_editor_property("inputs", ins)
    outs = []
    for n, t in (("Normal", "CMOT_FLOAT3"), ("Rough", "CMOT_FLOAT1"), ("Occ", "CMOT_FLOAT1"), ("Spec", "CMOT_FLOAT1")):
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", n)
        o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, t))
        outs.append(o)
    c.set_editor_property("additional_outputs", outs)
    for n, src, out in inp:
        link(src, c, n, out)
    for prop, out in (("BASE_COLOR", "return"), ("NORMAL", "Normal"), ("ROUGHNESS", "Rough"), ("SPECULAR", "Spec"), ("AMBIENT_OCCLUSION", "Occ")):
        assert MEL.connect_material_property(c, out, getattr(unreal.MaterialProperty, "MP_" + prop)), prop
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    return m


def build_all():
    for p in MATERIALS:
        if not EAL.does_asset_exist(p):                                            # deleted since
            continue
        build(p)
        unreal.log_warning("VV [G37] material " + p)
