"""
G-93: the fishing gauge's frame and needle in the colours of the shared screen style (RYStyle), over the brass ones.
Same size, centre and pivot as before (Tools/Blender/build_fishing_reel_and_drops.py), so nothing else changes.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/make_fish_dial_g93.py"
"""
import math
import os
import struct
import tempfile
import zlib

import unreal

BODY, RIM, LINE = (22, 27, 34, 235), (70, 82, 98, 255), (48, 58, 72, 255)
TICK, GOOD, WHITE, ACCENT = (160, 172, 188, 255), (92, 200, 130, 255), (241, 245, 249, 255), (255, 106, 26, 255)
NONE = (0, 0, 0, 0)
UE_DIR = "/Game/UI/Theme/ConceptC"


def frame(x, y):
    dx, dy = x - 256.0, y - 244.0
    d = math.hypot(dx, dy)
    inside = (dy <= 34 and 112 <= d <= 232) or (abs(dx) <= 232 and -4 <= dy <= 34 and d >= 76) or (d <= 78 and dy <= 34)
    if not inside:
        return NONE
    if d >= 225 and dy <= 0 or dy >= 29 or (dy > 0 and abs(dx) >= 225):
        return RIM
    if dy <= 6 and 128 <= d <= 148:                                                     # the scale
        at = math.atan2(-dy, dx)
        for step in range(13):
            off = at - math.pi * (1.0 - step / 12.0)
            off = abs(math.atan2(math.sin(off), math.cos(off)))
            major = step % 3 == 0
            if off <= (0.018 if major else 0.010) and (major or 132 <= d <= 144):
                return GOOD if step in (4, 8) else TICK
    if dy <= 24 and (112 <= d <= 117 or 72 <= d <= 78):
        return LINE
    return BODY


def needle(x, y):
    dx, d = abs(x - 32.0), math.hypot(x - 32.0, y - 218.0)
    if d <= 17.5:
        return BODY if d <= 8.5 else RIM
    if d <= 20:
        return BODY
    half = 9.0 * (1.0 - min(max((218.0 - y) / 196.0, 0.0), 1.0)) + 1.5
    if 22 <= y <= 228 and dx <= half:
        return ACCENT if y <= 68 else WHITE
    return BODY if 18 <= y <= 232 and dx <= half + 2.5 else NONE


def write_png(path, w, h, pixel, n=3):
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            s = [pixel(x + (i + 0.5) / n - 0.5, y + (j + 0.5) / n - 0.5) for i in range(n) for j in range(n)]
            a = sum(c[3] for c in s)
            rows += bytes([round(sum(c[k] * c[3] for c in s) / a) if a else 0 for k in range(3)] + [round(a / len(s))])

    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


out = tempfile.mkdtemp()
for name, w, h, pixel in (("T_UI_FishDialFrame", 512, 288, frame), ("T_UI_FishDialNeedle", 64, 256, needle)):
    old = unreal.load_asset("%s/%s" % (UE_DIR, name))
    keep = {p: old.get_editor_property(p) for p in ("compression_settings", "lod_group", "mip_gen_settings", "srgb", "never_stream")}
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = os.path.join(out, name + ".png"), UE_DIR, name
    task.replace_existing, task.automated, task.save = True, True, False
    write_png(task.filename, w, h, pixel)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    new = unreal.load_asset("%s/%s" % (UE_DIR, name))
    for p, v in keep.items():
        new.set_editor_property(p, v)
    unreal.log_warning("DIAL %s %dx%d saved=%s" % (name, new.blueprint_get_size_x(), new.blueprint_get_size_y(), unreal.EditorAssetLibrary.save_loaded_asset(new, False)))
