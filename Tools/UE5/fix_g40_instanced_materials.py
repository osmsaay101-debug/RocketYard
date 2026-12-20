"""G-40: turns on "Used with Instanced Static Meshes" on the given base materials and saves them.
Without the saved flag the editor repairs it silently in memory, but the game draws the grey default material."""
import sys
import unreal

for path in sys.argv[1:]:
    mat = unreal.load_asset(path)
    if not isinstance(mat, unreal.Material):
        unreal.log_warning("VV skipped (not a material) %s" % path)
        continue
    if mat.get_editor_property("used_with_instanced_static_meshes"):
        unreal.log_warning("VV ok already %s" % path)
        continue
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    unreal.MaterialEditingLibrary.recompile_material(mat)
    unreal.log_warning("VV set %s saved=%s" % (path, unreal.EditorAssetLibrary.save_loaded_asset(mat)))
