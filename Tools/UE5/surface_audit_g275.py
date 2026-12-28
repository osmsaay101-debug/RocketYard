# Rocket Yard - G-275: faults in materials and textures, found without looking.
#   UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -nullrhi -script=<this file>
# - meshes with an empty slot or an engine material
# - normal maps read as colour, masks and data read as colour, textures without small versions (they flicker far away)
# - faces whose picture is pulled into a line (no area in UV space)
# Writes Saved/WalkAudit/surface.json
import unreal, json, os, collections, traceback
OUT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "WalkAudit/"; os.makedirs(OUT, exist_ok=True)
def log(s): unreal.log_warning("VV " + s)
def last(v): return str(v).split(".")[-1].split(":")[0]
reg = unreal.AssetRegistryHelpers.get_asset_registry()
def assets(cls):
    f = unreal.ARFilter(class_paths=[unreal.TopLevelAssetPath("/Script/Engine", cls)], package_paths=["/Game"], recursive_paths=True)
    return [a for a in reg.get_assets(f) if not str(a.package_name).startswith(("/Game/Developers", "/Game/__External"))]
res = collections.defaultdict(list)
def used(path):
    o = unreal.AssetRegistryDependencyOptions(); o.include_hard_package_references = True; o.include_soft_package_references = True
    return len(reg.get_referencers(path, o) or [])
try:
    for a in assets("Texture2D"):
        p = str(a.package_name); t = a.get_asset(); n = p.split("/")[-1]; low = n.lower()
        if not t: continue
        srgb = t.get_editor_property("srgb"); comp = last(t.get_editor_property("compression_settings")); mip = last(t.get_editor_property("mip_gen_settings")); g = last(t.get_editor_property("lod_group"))
        x, y = t.blueprint_get_size_x(), t.blueprint_get_size_y()
        if "/UI/" in p or "UI" in g: continue
        if low.endswith(("_n", "_nrm", "_normal", "_nor")) and (srgb or "NORMALMAP" not in comp): res["normal"].append([p, srgb, comp, used(p)])
        if low.endswith(("_orm", "_mrao", "_rma", "_mask", "_r", "_rough", "_roughness", "_ao", "_m", "_metallic", "_height", "_h", "_data")) and srgb: res["data_as_colour"].append([p, comp, used(p)])
        if (x & (x - 1) or y & (y - 1)) and x > 32: res["no_mips_size"].append([p, x, y, used(p)])
        elif "NO_MIPMAPS" in mip and x > 64: res["no_mips"].append([p, x, y, used(p)])
    log("textures " + str({k: len(v) for k, v in res.items()}))
    PM = getattr(unreal, "ProceduralMeshLibrary", None); log("mesh reader " + str(PM))
    for a in assets("StaticMesh"):
        p = str(a.package_name); m = a.get_asset()
        if not m: continue
        slots = m.get_editor_property("static_materials"); bad = []
        for i, s in enumerate(slots):
            mi = s.get_editor_property("material_interface")
            if mi is None or mi.get_path_name().startswith("/Engine/"): bad.append([i, mi.get_name() if mi else "EMPTY"])
        if bad: res["material"].append([p, bad, used(p)])
        tr = m.get_num_triangles(0)
        if not PM or tr > 250000: continue
        for sec in range(m.get_num_sections(0)):
            try: v, t, nn, uv, tg = PM.get_section_from_static_mesh(m, 0, sec)
            except Exception: res["unreadable"].append(p); break
            if not len(uv): continue
            pts = [(q.x, q.y, q.z) for q in v]; u = [(q.x, q.y) for q in uv]; t = list(t); whole = line = 0.0; dens = []
            for i in range(0, len(t) - 2, 3):
                A, B, Cc = pts[t[i]], pts[t[i + 1]], pts[t[i + 2]]; a1 = [B[k] - A[k] for k in range(3)]; b1 = [Cc[k] - A[k] for k in range(3)]
                ar = 0.5 * ((a1[1] * b1[2] - a1[2] * b1[1]) ** 2 + (a1[2] * b1[0] - a1[0] * b1[2]) ** 2 + (a1[0] * b1[1] - a1[1] * b1[0]) ** 2) ** 0.5
                U, Vv, Q = u[t[i]], u[t[i + 1]], u[t[i + 2]]; ua = 0.5 * abs((Vv[0] - U[0]) * (Q[1] - U[1]) - (Vv[1] - U[1]) * (Q[0] - U[0]))
                whole += ar
                if ar > 1e-3 and ua < ar * 1e-9: line += ar
            if whole > 400 and line / whole > 0.03: res["pulled"].append([p, sec, round(line / whole, 3), round(whole / 1e4, 2), used(p)])
    json.dump(res, open(OUT + "surface.json", "w"), indent=0)
    log("DONE " + str({k: len(v) for k, v in res.items()}))
except Exception: log("FAILED " + traceback.format_exc().replace("\n", " | "))
