# F7-05 - every static mesh over 5,000 triangles that has a single LOD gets 3 more, built by the engine's mesh
# reduction (50 / 25 / 12 % of the triangles at screen size 0.5 / 0.25 / 0.1). Skeletal meshes over the limit get
# 2 generated LODs. Run with --check to only report. Writes Saved/AssetAudit/f7_05_<check|apply>.txt.
# Mesh reduction needs the full editor (in a commandlet the mesh editor subsystems are missing):
#   UnrealEditor.exe RocketYard.uproject "-ExecCmds=py <abs>/Tools/UE5/f7_05_auto_lods.py [--check] --quit" -unattended -RenderOffscreen -nosplash -nosound
import os, sys, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
CHECK = "--check" in " ".join(sys.argv)
LIMIT = 5000
EAL = unreal.EditorAssetLibrary
SMS = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
SKS = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)


def lod_options():
    o = unreal.StaticMeshReductionOptions()
    o.set_editor_property("auto_compute_lod_screen_size", False)
    settings = []
    for pct, screen in ((1.0, 1.0), (0.5, 0.5), (0.25, 0.25), (0.12, 0.1)):
        s = unreal.StaticMeshReductionSettings()
        s.set_editor_property("percent_triangles", pct)
        s.set_editor_property("screen_size", screen)
        settings.append(s)
    o.set_editor_property("reduction_settings", settings)
    return o


def static_tris(mesh):
    try:
        return mesh.get_num_triangles(0)
    except Exception:
        return SMS.get_number_verts(mesh, 0)  # fallback: about one triangle per vertex


reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)
lines, missing, changed, big = [], [], 0, 0
for a in reg.get_assets_by_path("/Game", recursive=True):
    cls = str(a.asset_class_path.asset_name)
    if cls not in ("StaticMesh", "SkeletalMesh"):
        continue
    path = str(a.package_name)
    mesh = EAL.load_asset(path)
    if cls == "StaticMesh":
        tris = static_tris(mesh)
        lods = mesh.get_num_lods()
        nanite = mesh.get_editor_property("nanite_settings").get_editor_property("enabled")
    else:
        # no triangle count is exposed for skeletal meshes: a closed skinned mesh has about as many triangles as vertices
        tris = SKS.get_num_verts(mesh, 0)
        lods = SKS.get_lod_count(mesh)
        nanite = False
    if tris <= LIMIT:
        continue
    big += 1
    ok = lods > 1 or nanite
    if not ok and not CHECK:
        if cls == "StaticMesh":
            n = SMS.set_lods_with_notification(mesh, lod_options(), False)
        else:
            n = SKS.regenerate_lod(mesh, 3, False, False)
            n = 3 if n else 0
        if n and n > 1:
            EAL.save_asset(path, only_if_is_dirty=False)
            changed += 1
            ok = True
            lods = n
    lines.append("%s %s %s tris=%d lods=%d nanite=%s" % ("OK  " if ok else "MISS", cls, path, tris, lods, nanite))
    if not ok:
        missing.append(path)
lines.insert(0, "meshes over %d triangles: %d, LODs added now: %d, still without LOD or Nanite: %d" % (LIMIT, big, changed, len(missing)))
lines.append("RESULT %s" % ("PASS" if not missing else "FAIL"))
out = os.path.join(ROOT, "Saved", "AssetAudit", "f7_05_%s.txt" % ("check" if CHECK else "apply"))
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines) + "\n")
if "--quit" in " ".join(sys.argv):
    unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
