"""
G-100: the banknote and the four soft drinks of the club ship (Tools/Blender/build_club_props_g100.py) -> /Game/Art/Ships/Club.

  props     textures, MI_Club_Drinks (on M_Dorm_Baked), M_Club_Glass, M_Club_Bill, the seven meshes with far versions

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_club_g100.py props"        (before import_club_table_g100.py)

The meshes have no collision: the drinks are aimed at through boxes of AClubStage. `_Liquid` belongs 1 cm over the glass's origin.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import import_ship_interiors_g09 as old  # noqa: E402  (task, subsystem, lods)

EAL, MEL, TOOLS, P = old.EAL, old.MEL, old.TOOLS, unreal.MaterialProperty
SRC, DEST = old.ROOT + "SourceArt/Art/Ships/G100/", "/Game/Art/Ships/Club"
# mesh: far versions (share of the triangles, screen size). The note is 56 triangles: it stays as it is
FAR = ((1.0, 1.0), (0.5, 0.09), (0.22, 0.03))
MESHES = {"SM_Club_Bill": None, "SM_Club_Drink_Soda": FAR, "SM_Club_Drink_Ayran": FAR, "SM_Club_Drink_Salgam": FAR, "SM_Club_Drink_Limonata": FAR,
          "SM_Club_Drink_Salgam_Liquid": ((1.0, 1.0), (0.4, 0.05)), "SM_Club_Drink_Limonata_Liquid": ((1.0, 1.0), (0.4, 0.05))}


def log(m):
    unreal.log_warning("VV [G100] " + m)


def check(ok, what):
    if not ok:
        log("FAILED " + what)
    return ok


def save(path):
    check(EAL.save_asset(path, only_if_is_dirty=False), "to save " + path)


def textures():
    out = {}
    for s in ("Drinks", "Bill"):
        for k in ("BC", "N", "ORM"):
            n = "T_Club_%s_%s" % (s, k)
            t = old.task(SRC + "Textures/%s.png" % n, DEST + "/Textures", n) if os.path.exists(SRC + "Textures/%s.png" % n) else None
            if not check(t, "texture " + n):
                continue
            t.set_editor_property("compression_settings", {"BC": unreal.TextureCompressionSettings.TC_DEFAULT, "N": unreal.TextureCompressionSettings.TC_NORMALMAP,
                                                           "ORM": unreal.TextureCompressionSettings.TC_MASKS}[k])
            t.set_editor_property("srgb", k == "BC")
            save(DEST + "/Textures/" + n)
            out[s, k] = t
            log("texture %s %d" % (n, t.blueprint_get_size_x()))
    return out


def fresh_material(name, **props):
    m = TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in props.items():
        m.set_editor_property(k, v)
    return m


def link(m, a, out, target, pin=""):
    """To a pin of another node, or to a property of the material."""
    ok = MEL.connect_material_property(a, out, target) if isinstance(target, unreal.MaterialProperty) else MEL.connect_material_expressions(a, out, target, pin)
    check(ok, "link in %s: %s.%s -> %s.%s" % (m.get_name(), a.get_name(), out, target, pin))


def number(m, v, x, y, name=None):
    n = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter if name else unreal.MaterialExpressionConstant, x, y)
    if name:
        n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value" if name else "r", v)
    return n


def drinks_material(tex):
    path = DEST + "/MI_Club_Drinks"
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_Club_Drinks", DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    parent = unreal.load_asset(old.PARENT)
    check(parent, "parent " + old.PARENT)
    MEL.set_material_instance_parent(mi, parent)
    for k in ("BC", "N", "ORM"):
        if ("Drinks", k) in tex:
            MEL.set_material_instance_texture_parameter_value(mi, k, tex["Drinks", k])
            got = MEL.get_material_instance_texture_parameter_value(mi, k)
            check(got == tex["Drinks", k], "parameter %s of MI_Club_Drinks" % k)
    MEL.update_material_instance(mi)
    save(path)
    return mi


def glass_material():
    """Thin in the middle, denser at the edge, one side, no refraction: only the few pixels of a glass are drawn twice."""
    if EAL.does_asset_exist(DEST + "/M_Club_Glass"):   # emptying a graph that is in use brings the editor down: delete the asset by hand to build it anew
        return unreal.load_asset(DEST + "/M_Club_Glass")
    m = fresh_material("M_Club_Glass", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=False,
                       translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    c = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -600, -200)
    c.set_editor_property("parameter_name", "Tint")
    c.set_editor_property("default_value", unreal.LinearColor(0.10, 0.15, 0.16, 1.0))
    link(m, c, "", P.MP_BASE_COLOR)
    link(m, number(m, 0.06, -600, 0), "", P.MP_ROUGHNESS)
    link(m, number(m, 0.6, -600, 80), "", P.MP_SPECULAR)
    f = MEL.create_material_expression(m, unreal.MaterialExpressionFresnel, -600, 200)
    f.set_editor_property("exponent", 3.0)
    f.set_editor_property("base_reflect_fraction", 0.02)
    mix = MEL.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -300, 200)
    link(m, number(m, 0.06, -600, 350, "Middle"), "", mix, "A")
    link(m, number(m, 0.55, -600, 430, "Edge"), "", mix, "B")
    link(m, f, "", mix, "Alpha")
    link(m, mix, "", P.MP_OPACITY)
    MEL.recompile_material(m)
    save(DEST + "/M_Club_Glass")
    return m


def bill_material(tex):
    """A master of its own: the notes on the stage are instances of one mesh, and M_Dorm_Baked is not made for that."""
    if EAL.does_asset_exist(DEST + "/M_Club_Bill"):   # emptying a graph that is in use brings the editor down: delete the asset by hand to build it anew
        return unreal.load_asset(DEST + "/M_Club_Bill")
    m = fresh_material("M_Club_Bill", used_with_instanced_static_meshes=True, two_sided=False)
    for i, (k, kind, prop) in enumerate((("BC", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, P.MP_BASE_COLOR), ("N", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, P.MP_NORMAL),
                                         ("ORM", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, P.MP_ROUGHNESS))):
        if ("Bill", k) not in tex:
            continue
        n = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -600, 260 * i)
        n.set_editor_property("parameter_name", k)
        n.set_editor_property("texture", tex["Bill", k])
        n.set_editor_property("sampler_type", kind)
        link(m, n, "G" if k == "ORM" else "RGB", prop)
    MEL.recompile_material(m)
    check(m.get_editor_property("used_with_instanced_static_meshes"), "instances for M_Club_Bill")
    save(DEST + "/M_Club_Bill")
    return m


def import_options():
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    return o


def do_props():
    tex = textures()
    looks = {"ClubBaked": drinks_material(tex), "ClubGlass": glass_material(), "ClubBill": bill_material(tex)}
    sm = old.subsystem()
    for n, far in MESHES.items():
        path = DEST + "/" + n
        if not check(os.path.exists(SRC + n + ".fbx"), "no file " + n):
            continue
        if EAL.does_asset_exist(path):                                  # the old slots and far versions would stay
            was = unreal.load_asset(path)
            sm.remove_lods(was)
            was.set_editor_property("static_materials", [])
        mesh = old.task(SRC + n + ".fbx", DEST, n, import_options())
        if not check(mesh, "mesh " + n):
            continue
        for i, s in enumerate(mesh.static_materials):
            slot = next((k for k in looks if str(s.material_slot_name).startswith(k)), None)
            if check(slot, "slot %s of %s" % (s.material_slot_name, n)):
                mesh.set_material(i, looks[slot])
        nan = sm.get_nanite_settings(mesh)
        if nan.enabled:
            nan.enabled = False
            sm.set_nanite_settings(mesh, nan)
        if far:
            old.lods(sm, mesh, far)
            check(sm.get_lod_count(mesh) == len(far), "far versions of " + n)
        sm.remove_collisions(mesh)
        save(path)
        b = mesh.get_bounding_box()
        size = [b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z]
        check(5.0 < max(size) < 24.0, "size of %s: %s" % (n, size))
        check(n == "SM_Club_Bill" or abs(b.min.z) < 0.1, "%s does not stand on its origin: %.2f" % (n, b.min.z))
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f, tris %s, nanite %s, %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], sm.get_nanite_settings(mesh).enabled,
            [(str(s.material_slot_name), s.material_interface.get_name() if s.material_interface else None) for s in mesh.static_materials]))


STEPS = {"props": do_props}
if __name__ == "__main__":
    for a in [q for q in sys.argv[1:] if q in STEPS] or ["props"]:
        try:
            STEPS[a]()
            log("step %s done" % a)
        except Exception as e:                                          # noqa: BLE001
            log("FAILED step %s: %r" % (a, e))
            raise
