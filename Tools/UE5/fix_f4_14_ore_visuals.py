"""
F4-14:
1. Replace blurry blue-striped T_OreCrystal.png with a crisp stylized low-poly faceted
   ore/crystal texture (512x512, Style B palette from docs/STIL_REHBERI.md) and reimport
   into /Game/Art/Textures/T_OreCrystal.
2. Add subtle emissive + metallic glint to /Game/Art/Materials/M_Ore_Tex so embedded ore
   veins read clearly in the dark mine.
3. Ensure /Game/Art/MineElevator/SM_MineTimber_Lamp's lantern glass/flame material has
   strong warm emissive glow (replacing the up-to-243 per-cell UPointLightComponents
   removed from AVoxelMineGrid).
"""
import math
import os
import random
import struct
import zlib
import unreal

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ORE_PNG = os.path.join(REPO, "SourceArt", "Art", "Textures", "T_OreCrystal.png")


def write_png_rgb(path, width, height, rgb_bytes):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter type 0
        raw.extend(rgb_bytes[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def generate_stylized_ore_texture(path, size=512):
    """Generate a seamless tileable stylized low-poly faceted rock + glowing ore crystal texture."""
    rng = random.Random(4214)

    # Tileable Voronoi cell seeds in [0, 1) x [0, 1)
    # Mix of dark slate rock cells (#585E63..#6B7175), metallic iron facets (#7C8790..#9BA6B0),
    # and crisp crystal ore pockets (bright mineral cyan-blue & warm gold highlights)
    rock_palette = [
        (82, 87, 92),
        (94, 100, 106),
        (107, 113, 117),  # STIL_REHBERI kaya #6B7175
        (72, 77, 82),
    ]
    iron_palette = [
        (124, 135, 144),  # STIL_REHBERI metal #7C8790
        (146, 158, 168),
        (108, 118, 128),
    ]
    crystal_palette = [
        (78, 210, 232),   # crisp faceted mineral cyan
        (110, 232, 248),  # bright crystal highlight
        (46, 164, 198),   # deeper crystal facet
        (232, 186, 74),   # metallic gold ore glint
    ]

    num_cells = 64
    seeds = []
    for i in range(num_cells):
        sx = rng.random()
        sy = rng.random()
        r = rng.random()
        if r < 0.30:
            col = rng.choice(crystal_palette)
            kind = "crystal"
        elif r < 0.58:
            col = rng.choice(iron_palette)
            kind = "iron"
        else:
            col = rng.choice(rock_palette)
            kind = "rock"
        # Slight per-facet normal tilt for crisp low-poly shading
        shade = rng.uniform(0.88, 1.12)
        col = tuple(max(0, min(255, int(c * shade))) for c in col)
        seeds.append((sx, sy, col, kind))

    buf = bytearray(size * size * 3)
    inv = 1.0 / float(size)
    for py in range(size):
        v = py * inv
        row_off = py * size * 3
        for px in range(size):
            u = px * inv
            d1 = 1e9
            d2 = 1e9
            best_col = (107, 113, 117)
            best_kind = "rock"
            for sx, sy, col, kind in seeds:
                dx = abs(u - sx)
                if dx > 0.5:
                    dx = 1.0 - dx
                dy = abs(v - sy)
                if dy > 0.5:
                    dy = 1.0 - dy
                d = dx * dx + dy * dy
                if d < d1:
                    d2 = d1
                    d1 = d
                    best_col = col
                    best_kind = kind
                elif d < d2:
                    d2 = d
            # Crisp low-poly facet bevel at cell borders
            edge = math.sqrt(d2) - math.sqrt(d1)
            if edge < 0.009:
                # Subtle dark bevel seam for rock/iron, bright ridge for crystal
                factor = 1.18 if best_kind == "crystal" else 0.72
            elif edge < 0.018:
                factor = 1.08 if best_kind == "crystal" else 0.92
            else:
                factor = 1.0
            idx = row_off + px * 3
            buf[idx]     = max(0, min(255, int(best_col[0] * factor)))
            buf[idx + 1] = max(0, min(255, int(best_col[1] * factor)))
            buf[idx + 2] = max(0, min(255, int(best_col[2] * factor)))

    write_png_rgb(path, size, size, buf)
    unreal.log(f"F4_14 generated stylized ore texture: {path} ({size}x{size})")


def reimport_ore_texture():
    task = unreal.AssetImportTask()
    task.filename = ORE_PNG
    task.destination_path = "/Game/Art/Textures"
    task.destination_name = "T_OreCrystal"
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.EditorAssetLibrary.load_asset("/Game/Art/Textures/T_OreCrystal")
    if tex:
        unreal.EditorAssetLibrary.save_loaded_asset(tex, only_if_is_dirty=False)
        unreal.log("F4_14 reimported /Game/Art/Textures/T_OreCrystal successfully")
    return tex


def update_ore_material(tex):
    mat = unreal.EditorAssetLibrary.load_asset("/Game/Art/Materials/M_Ore_Tex")
    if not mat or not tex:
        return
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    tex_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, -100)
    tex_node.texture = tex
    mel.connect_material_property(tex_node, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    # Subtle emissive glint (0.28x BaseColor) so ore veins read cleanly in the dark mine
    em_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, 120)
    em_const = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -340, 200)
    em_const.set_editor_property("r", 0.28)
    mel.connect_material_expressions(tex_node, "RGB", em_mul, "A")
    mel.connect_material_expressions(em_const, "", em_mul, "B")
    mel.connect_material_property(em_mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, -20)
    met.set_editor_property("r", 0.45)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, 40)
    rough.set_editor_property("r", 0.35)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat, only_if_is_dirty=False)
    unreal.log("F4_14 updated /Game/Art/Materials/M_Ore_Tex with faceted ore texture + emissive glint")


def boost_mine_lamp_emissive():
    """Ensure SM_MineTimber_Lamp has a warm glowing emissive material (replaces per-cell PointLights)."""
    lamp_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/MineElevator/SM_MineTimber_Lamp")
    if not lamp_mesh:
        unreal.log_warning("F4_14 SM_MineTimber_Lamp not found")
        return

    # Create or update dedicated warm emissive lantern material
    mat_path = "/Game/Art/MineElevator/M_MineLamp_Emissive"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat:
        factory = unreal.MaterialFactoryNew()
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "M_MineLamp_Emissive", "/Game/Art/MineElevator", unreal.Material, factory
        )
    if mat:
        mel = unreal.MaterialEditingLibrary
        mel.delete_all_material_expressions(mat)
        base = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -320, -80)
        base.set_editor_property("constant", unreal.LinearColor(1.0, 0.72, 0.30, 1.0))
        mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)

        em_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -120, 80)
        em_str = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 140)
        em_str.set_editor_property("r", 6.5)
        mel.connect_material_expressions(base, "", em_mul, "A")
        mel.connect_material_expressions(em_str, "", em_mul, "B")
        mel.connect_material_property(em_mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

        rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, -10)
        rough.set_editor_property("r", 0.25)
        mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat, only_if_is_dirty=False)

        # Assign to glass/glow slot (or last slot if multi-slot) on SM_MineTimber_Lamp
        mats = lamp_mesh.get_editor_property("static_materials")
        target_slot = max(0, len(mats) - 1)
        for i, sm in enumerate(mats):
            sname = str(sm.get_editor_property("material_slot_name")).lower()
            if any(k in sname for k in ["glass", "glow", "lamp", "light", "flame", "emissive"]):
                target_slot = i
                break
        lamp_mesh.set_material(target_slot, mat)
        unreal.EditorAssetLibrary.save_loaded_asset(lamp_mesh, only_if_is_dirty=False)
        unreal.log(f"F4_14 assigned M_MineLamp_Emissive to SM_MineTimber_Lamp slot {target_slot} (total slots={len(mats)})")


generate_stylized_ore_texture(ORE_PNG, 512)
tex = reimport_ore_texture()
update_ore_material(tex)
boost_mine_lamp_emissive()
unreal.log("F4_14_ASSETS_DONE")
