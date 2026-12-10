"""Import farming SFX, remove old K1_WorkNode_Farming popup, and populate Map_Island_Main farm with 28 interactive AFarmCropPlot patches!"""

import json
import math
import os
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
AUDIO_DIR = os.path.join(unreal.Paths.project_content_dir(), "Audio", "Environment")
AUDIO_UE = "/Game/Audio/Environment"
H_JSON = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\terrain_v2_heights.json"
SFX_NAMES = ("SFX_Farm_Hoe", "SFX_Mole_Pop", "SFX_Mole_Whack")


class HeightSampler:
    def __init__(self, path):
        with open(path, "r") as f:
            d = json.load(f)
        self.x0, self.x1, self.nx = d["x_min"], d["x_max"], d["nx"]
        self.y0, self.y1, self.ny = d["y_min"], d["y_max"], d["ny"]
        self.z = d["z"]

    def z_cm(self, x_cm, y_cm):
        xm, ym = x_cm / 100.0, y_cm / 100.0
        fx = (xm - self.x0) / (self.x1 - self.x0) * (self.nx - 1)
        fy = (ym - self.y0) / (self.y1 - self.y0) * (self.ny - 1)
        i = max(0, min(self.nx - 2, int(math.floor(fx))))
        j = max(0, min(self.ny - 2, int(math.floor(fy))))
        tx = max(0.0, min(1.0, fx - i))
        ty = max(0.0, min(1.0, fy - j))
        zm = (self.z[j][i] * (1 - tx) + self.z[j][i + 1] * tx) * (1 - ty) + \
             (self.z[j + 1][i] * (1 - tx) + self.z[j + 1][i + 1] * tx) * ty
        return zm * 100.0


def import_farm_sfx():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []
    for name in SFX_NAMES:
        p = os.path.join(AUDIO_DIR, f"{name}.wav")
        if os.path.exists(p):
            t = unreal.AssetImportTask()
            t.filename = p
            t.destination_path = AUDIO_UE
            t.destination_name = name
            t.replace_existing = True
            t.automated = True
            t.save = False
            tasks.append(t)
    if tasks:
        asset_tools.import_asset_tasks(tasks)
    for name in SFX_NAMES:
        sw = unreal.EditorAssetLibrary.load_asset(f"{AUDIO_UE}/{name}")
        if sw:
            sw.set_editor_property("looping", False)
            unreal.EditorAssetLibrary.save_asset(sw.get_path_name(), only_if_is_dirty=False)
    print(f"[FARM_SFX] Imported {len(SFX_NAMES)} farm sound effects!")


def run():
    import_farm_sfx()
    hs = HeightSampler(H_JSON)

    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")

    plot_cls = unreal.load_class(None, "/Script/RocketYard.FarmCropPlot")
    if not plot_cls:
        raise RuntimeError("Failed to load /Script/RocketYard.FarmCropPlot")

    hoe_sfx = unreal.EditorAssetLibrary.load_asset(f"{AUDIO_UE}/SFX_Farm_Hoe")
    pumpkin_sm = unreal.EditorAssetLibrary.load_asset("/Game/Art/MapOverhaul/Farm/SM_Farm_PumpkinPatch")

    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        outer_name = a.get_outer().get_outer().get_name() if a.get_outer() and a.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue
        lbl = a.get_actor_label()
        if lbl == "K1_WorkNode_Farming" or "WorkNode_Farm" in lbl or lbl.startswith("FarmPlot_"):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
            print(f"[FARM] Removed old actor: {lbl}")

    # 28 well-spaced harvestable crop plots inside the SW Farm (keeping Shed, Scarecrow, WaterTank & Secret Clearing clear!)
    avoid = [
        (-4150.0, -9450.0, 520.0),   # Farm Shed
        (-4050.0, -11050.0, 420.0),  # Hay & Cart
        (-5550.0, -10800.0, 240.0),  # Scarecrow
        (-4300.0, -11650.0, 380.0),  # Water Tank
        (-6800.0, -11800.0, 620.0),  # Secret Clearing
    ]

    spawned = 0
    idx = 0
    for gx in range(-6000, -4550, 290):
        for gy in range(-11150, -9600, 290):
            # Subtle organic jitter so plots look like a real Hurda-Pop garden
            px = float(gx) + (((idx * 37) % 60) - 30)
            py = float(gy) + (((idx * 53) % 60) - 30)
            idx += 1

            # Skip if too close to buildings / scarecrow / secret clearing
            if any(math.hypot(px - ax, py - ay) < ar for ax, ay, ar in avoid):
                continue

            pz = hs.z_cm(px, py)
            if pz < 120.0:
                continue

            yaw = float((idx * 41) % 360)
            plot = unreal.EditorLevelLibrary.spawn_actor_from_class(
                plot_cls, unreal.Vector(px, py, pz + 2.0), unreal.Rotator(0.0, 0.0, yaw)
            )
            spawned += 1
            plot.set_actor_label(f"FarmPlot_{spawned:02d}")
            plot.set_folder_path("WorkZones/Farm/Plots")

            cm = plot.get_editor_property("crop_mesh")
            if cm and pumpkin_sm:
                cm.set_static_mesh(pumpkin_sm)
                sc = 0.72 + (spawned % 4) * 0.09
                cm.set_relative_scale3d(unreal.Vector(sc, sc, sc))
            if hoe_sfx:
                plot.set_editor_property("hoe_sound", hoe_sfx)

            if spawned >= 28:
                break
        if spawned >= 28:
            break

    ok1 = level_sys.save_all_dirty_levels()
    ok2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[FARM_DONE] removed={removed} spawned_plots={spawned} saved=({ok1},{ok2})")


if __name__ == "__main__":
    run()
