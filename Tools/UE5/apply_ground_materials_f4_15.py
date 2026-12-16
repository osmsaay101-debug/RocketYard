"""F4-15: import the regenerated ground textures and rebuild the ground materials with a two-scale blend.

Textures (Tools/Textures/gen_ground_textures_f4_15.py) are re-imported over the existing assets (same names, so nothing
that uses them has to change); T_Ground_MacroNoise is new.
Materials, rebuilt in place (meshes keep their slots):
  M_Grass_Tex, M_Sand_Tex  detail texture read in world space (7 m), no mesh UVs, so no seams and no grid of UV
                           tiles; times a large-scale tone from T_Ground_MacroNoise (53 m). No normal map (style B).
                           Grass also drifts towards the darker foliage green where the macro noise is low.
  M_Wood_Tex               plank texture on the mesh UVs as before (planks follow the boards), times the macro tone.
  M_Map_Grass, M_Map_Beach the main island's ground (SM_MainIsland_V2): their samples were on stretched mesh UVs
                           (streaks); now read in world space (10 m) and times the macro tone. Wired around the
                           existing samples (deleting expressions asserts on these materials).
  M_Farm_CornGreen/Gold    were missing the InstancedStaticMeshes usage, so the farm's corn rendered with the
                           default material in game; flag set.
  M_Farm_SoilFurrow        furrow texture kept (the rows are the field), its contrast halved towards the soil
                           colour, times the macro tone; normal map at half strength.
Run as a commandlet: UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=<abs path>
"""
import os
import unreal

MEL = unreal.MaterialEditingLibrary
TEX_DIR = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Art", "Textures")
DETAIL_M = 700.0      # world size of one detail tile (cm)
MACRO_M = 5300.0      # world size of one macro tile (cm); not a multiple of the detail size


def log(m):
    unreal.log_warning("VV [F4-15] " + m)


def lin(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def import_textures():
    tasks = []
    for name in ("T_Grass_Stylized", "T_Foliage_Detailed", "T_Wood_Planks", "T_Sand_Stylized", "T_Ground_MacroNoise"):
        t = unreal.AssetImportTask()
        t.filename = os.path.join(TEX_DIR, name + ".png")
        t.destination_path = "/Game/Art/Textures"
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = True
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    n = unreal.EditorAssetLibrary.load_asset("/Game/Art/Textures/T_Ground_MacroNoise")
    n.set_editor_property("srgb", False)
    n.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
    unreal.EditorAssetLibrary.save_asset(n.get_path_name())
    log("textures imported")


class G:
    """Small helper to place and wire material expressions."""

    def __init__(self, mat, clear=True):
        self.m = mat
        if clear:
            MEL.delete_all_material_expressions(mat)
        self.x = -1600

    def n(self, cls, **props):
        e = MEL.create_material_expression(self.m, cls, self.x, 0)
        self.x += 120
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def c(self, a, b, out="", inp=""):
        assert MEL.connect_material_expressions(a, out, b, inp), (a, out, b, inp)

    def const(self, v):
        return self.n(unreal.MaterialExpressionConstant, r=v)

    def const3(self, rgb):
        return self.n(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))

    def tex(self, path, uv=None, sampler=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR):
        t = self.n(unreal.MaterialExpressionTextureSample, texture=unreal.EditorAssetLibrary.load_asset(path), sampler_type=sampler)
        if uv is not None:
            self.c(uv, t, "", "UVs")
        return t

    def op(self, cls, a, b, ain="A", bin_="B", aout="", bout="", **props):
        e = self.n(cls, **props)
        self.c(a, e, aout, ain)
        if b is not None:
            self.c(b, e, bout, bin_)
        return e

    def world_uv(self, size):
        wp = self.n(unreal.MaterialExpressionWorldPosition)
        xy = self.n(unreal.MaterialExpressionComponentMask, r=True, g=True, b=False, a=False)
        self.c(wp, xy)
        return self.op(unreal.MaterialExpressionDivide, xy, self.const(size))

    def macro_tone(self, lo, hi):
        """lerp(lo, hi, macro noise) and the noise itself."""
        noise = self.tex("/Game/Art/Textures/T_Ground_MacroNoise", self.world_uv(MACRO_M), unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        l = self.n(unreal.MaterialExpressionLinearInterpolate)
        self.c(self.const(lo), l, "", "A")
        self.c(self.const(hi), l, "", "B")
        self.c(noise, l, "R", "Alpha")
        return l, noise

    def finish(self, base, rough, normal=None):
        assert MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
        assert MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
        if normal is not None:
            assert MEL.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
        MEL.layout_material_expressions(self.m)
        MEL.recompile_material(self.m)
        n_err = len(MEL.get_material_compile_errors(self.m)) if hasattr(MEL, "get_material_compile_errors") else -1
        log("%s compile errors: %d" % (self.m.get_name(), n_err))
        unreal.EditorAssetLibrary.save_asset(self.m.get_path_name(), only_if_is_dirty=False)
        log("%s rebuilt (%d expressions)" % (self.m.get_name(), MEL.get_num_material_expressions(self.m)))


def world_ground(path, tex_path, lo, hi, dark_hex=None, dark_amount=0.0, roughness=0.9):
    g = G(unreal.EditorAssetLibrary.load_asset(path))
    detail = g.tex(tex_path, g.world_uv(DETAIL_M))
    tone, noise = g.macro_tone(lo, hi)
    base = g.op(unreal.MaterialExpressionMultiply, detail, tone, aout="RGB")
    if dark_hex:
        # where the macro noise is low, drift towards a darker palette colour
        inv = g.op(unreal.MaterialExpressionOneMinus, noise, None, ain="", aout="R")
        amt = g.op(unreal.MaterialExpressionMultiply, inv, g.const(dark_amount))
        l = g.n(unreal.MaterialExpressionLinearInterpolate)
        g.c(base, l, "", "A")
        g.c(g.const3(lin(dark_hex)), l, "", "B")
        g.c(amt, l, "", "Alpha")
        base = l
    g.finish(base, g.const(roughness))


def wood():
    g = G(unreal.EditorAssetLibrary.load_asset("/Game/Art/Materials/M_Wood_Tex"))
    uv = g.n(unreal.MaterialExpressionTextureCoordinate, u_tiling=1.5, v_tiling=1.5)
    t = g.tex("/Game/Art/Textures/T_Wood_Planks", uv)
    tone, _ = g.macro_tone(0.9, 1.08)
    g.finish(g.op(unreal.MaterialExpressionMultiply, t, tone, aout="RGB"), g.const(0.78))


def soil():
    # DeleteAllMaterialExpressions / DeleteMaterialExpression assert (!IsRooted) on this material, so its three texture samples are kept and
    # the new nodes are wired around them. Running this twice would stack a second tone: it checks for that first.
    mat = unreal.EditorAssetLibrary.load_asset("/Game/Art/MapOverhaul/Farm/Materials/M_Farm_SoilFurrow")
    P = unreal.MaterialProperty
    bc = MEL.get_material_property_input_node(mat, P.MP_BASE_COLOR)
    nrm = MEL.get_material_property_input_node(mat, P.MP_NORMAL)
    rough = MEL.get_material_property_input_node(mat, P.MP_ROUGHNESS)
    if not isinstance(bc, unreal.MaterialExpressionTextureSample):
        # a previous run: base = Multiply(Lerp(sample, soil colour), tone); normal = Lerp(flat, sample)
        bc = MEL.get_inputs_for_material_expression(mat, MEL.get_inputs_for_material_expression(mat, bc)[0])[0]
        nrm = MEL.get_inputs_for_material_expression(mat, nrm)[1]
        # deleting expressions of this material asserts too: the old nodes are left unconnected (not compiled)
        log("M_Farm_SoilFurrow: previous tone nodes bypassed (samples %s, %s)" % (bc.get_name(), nrm.get_name()))
    g = G(mat, clear=False)
    l = g.n(unreal.MaterialExpressionLinearInterpolate)
    g.c(bc, l, "RGB", "A")
    g.c(g.const3(lin("#553822")), l, "", "B")
    g.c(g.const(0.5), l, "", "Alpha")
    tone, _ = g.macro_tone(0.86, 1.12)
    base = g.op(unreal.MaterialExpressionMultiply, l, tone)
    flat = g.n(unreal.MaterialExpressionLinearInterpolate)
    g.c(g.const3([0.0, 0.0, 1.0]), flat, "", "A")
    g.c(nrm, flat, "RGB", "B")
    g.c(g.const(0.5), flat, "", "Alpha")
    g.finish(base, rough, flat)


def map_ground(path, size, lo, hi):
    mat = unreal.EditorAssetLibrary.load_asset(path)
    P = unreal.MaterialProperty
    bc = MEL.get_material_property_input_node(mat, P.MP_BASE_COLOR)
    nrm = MEL.get_material_property_input_node(mat, P.MP_NORMAL)
    rough = MEL.get_material_property_input_node(mat, P.MP_ROUGHNESS)
    if not isinstance(bc, unreal.MaterialExpressionTextureSample):
        bc = MEL.get_inputs_for_material_expression(mat, bc)[0]      # a previous run: Multiply(sample, tone)
        log("%s: previous tone bypassed" % mat.get_name())
    g = G(mat, clear=False)
    uv = g.world_uv(size)
    for smp in (bc, nrm, rough):
        g.c(uv, smp, "", "UVs")
    tone, _ = g.macro_tone(lo, hi)
    g.finish(g.op(unreal.MaterialExpressionMultiply, bc, tone, aout="RGB"), rough, nrm)


def ism_usage(path):
    mat = unreal.EditorAssetLibrary.load_asset(path)
    if not mat.get_editor_property("used_with_instanced_static_meshes"):
        mat.set_editor_property("used_with_instanced_static_meshes", True)
        MEL.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    log("%s used_with_instanced_static_meshes=%s" % (mat.get_name(), mat.get_editor_property("used_with_instanced_static_meshes")))


import_textures()
world_ground("/Game/Art/Materials/M_Grass_Tex", "/Game/Art/Textures/T_Grass_Stylized", 0.84, 1.12, "#267A2E", 0.3)
world_ground("/Game/Art/Materials/M_Sand_Tex", "/Game/Art/Textures/T_Sand_Stylized", 0.9, 1.06)
wood()
soil()
map_ground("/Game/Art/MapOverhaul/Materials/M_Map_Grass", 1000.0, 0.84, 1.12)
map_ground("/Game/Art/MapOverhaul/Materials/M_Map_Beach", 900.0, 0.92, 1.06)
ism_usage("/Game/Art/MapOverhaul/Farm/Materials/M_Farm_CornGreen")
ism_usage("/Game/Art/MapOverhaul/Farm/Materials/M_Farm_CornGold")
log("done")
