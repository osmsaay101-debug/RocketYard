# F7-01 - takes the light out of the AI-made texture atlases (style guide: baked light, shadow and glare fight the game's
# own night and flashlight light) and writes an ORM for the ships that have none.
#   blender -b --python Tools/Blender/f7_01_delight_atlases.py -- <repo root> [--dry]
# For each BaseColor (in SourceArt, overwritten; the original stays in git history):
#   L      = luminance (linear); blurs count only painted pixels (not the gaps between UV islands)
#   local  = L blurred at size/80 (the shading inside a UV island + the island's albedo)
#   wide   = L blurred at size/8  (what the area should average to)
#   L'     = L * (wide / local)^K, glare above the 97th percentile softly compressed
#   colour = colour * L' / L
# The shading taken out (local / wide) becomes the AO channel of the new ORMs: AO only darkens indirect light, so the
# shadow is drawn once, by the game. Writes <repo>/Saved/AssetAudit/f7_01_delight.txt with the brightness spread
# (std of luminance, the style guide measure) before and after.
import bpy, os, sys
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT = argv[0]
DRY = "--dry" in argv
SA = os.path.join(ROOT, "SourceArt", "Art")
K = 1.0
TARGETS = [
    "Rocket/Textures/T_SM_Rocket_BaseColor.png",
    "Rocket/Textures/T_SM_Rocket_Stage1_Frame_BaseColor.png",
    "Rocket/Textures/T_SM_Rocket_Stage2_Hull_BaseColor.png",
    "Rocket/Interior/Textures/T_SM_Cabin_Chair_BaseColor.png",
    "Rocket/Interior/Textures/T_SM_Cabin_Chair_Blue_BaseColor.png",
    "Rocket/Interior/Textures/T_SM_Cabin_Chair_Green_BaseColor.png",
    "Rocket/Interior/Textures/T_SM_Cabin_ControlConsole_BaseColor.png",
    "Props/Textures/T_SM_Toilet_Chair_BaseColor.png",
    "Tools/Textures/T_SM_Tool_FishingRod_BaseColor.png",
    "Tools/Textures/T_SM_Tool_Flashlight_BaseColor.png",
    "Tools/Textures/T_SM_Tool_Hoe_BaseColor.png",
    "Tools/Textures/T_SM_Tool_PickAxe_BaseColor.png",
    "Ships/Boat_Antique/Textures/T_SM_Boat_Antique_BaseColor.png",
    "Ships/Boat_BlackMarket/Textures/T_SM_Boat_BlackMarket_BaseColor.png",
    "Ships/Boat_Casino/Textures/T_SM_Boat_Casino_BaseColor.png",
    "Ships/Boat_Rich/Textures/T_SM_Boat_Rich_BaseColor.png",
    "Ships/Boat_StripClub/Textures/T_Boat_StripClub_BC.png",
    "Ships/Boat_Weed/Textures/T_SM_Boat_Weed_BaseColor.png",
    "Ships/GuardShip/Textures/T_SM_Boat_GuardShip_BaseColor.png",
    "Characters/Textures/T_SK_Guard_V3_BaseColor.png",
]
# ships with BaseColor + Normal only: an ORM is written next to the BaseColor
ORM_FOR = {"Antique", "Casino", "Rich", "Weed", "GuardShip"}


def box_blur(a, r, axis):
    if r < 1:
        return a
    c = np.cumsum(a, axis=axis, dtype=np.float64)
    n = a.shape[axis]
    pad = [(0, 0)] * a.ndim
    pad[axis] = (1, 0)
    c = np.pad(c, pad)
    idx = np.arange(n)
    lo = np.clip(idx - r, 0, n)
    hi = np.clip(idx + r + 1, 0, n)
    s = np.take(c, hi, axis=axis) - np.take(c, lo, axis=axis)
    shape = [1] * a.ndim
    shape[axis] = n
    return (s / (hi - lo).reshape(shape)).astype(np.float32)


def blur(a, sigma):
    # three box passes ~ a gaussian of this sigma
    r = max(1, int(round(np.sqrt(12.0 * sigma * sigma / 3.0 + 1.0) / 2.0)))
    for _ in range(3):
        a = box_blur(box_blur(a, r, 0), r, 1)
    return a


def to_lin(s):
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def to_srgb(l):
    l = np.clip(l, 0.0, 1.0)
    return np.where(l <= 0.0031308, l * 12.92, 1.055 * np.power(l, 1.0 / 2.4) - 0.055)


def save(px, w, h, path, name):
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(px.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


lines = []
for rel in TARGETS:
    path = os.path.join(SA, rel)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    bpy.data.images.remove(img)
    rgb = to_lin(px[..., :3])
    L = (rgb * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1)
    s_before = float(np.std(to_srgb(L)))
    # blurs only over painted pixels: the empty (black or transparent) gaps between UV islands would darken the
    # island edges and the edges would come out lit
    m = ((L > 0.002) & (px[..., 3] > 0.5)).astype(np.float32)
    local = np.maximum(blur(L * m, w / 80.0) / np.maximum(blur(m, w / 80.0), 1e-3), 1e-4)
    wide = np.maximum(blur(L * m, w / 8.0) / np.maximum(blur(m, w / 8.0), 1e-3), 1e-4)
    shade = np.clip(local / wide, 0.05, 20.0)
    L2 = L * np.power(1.0 / shade, K)
    knee = float(np.percentile(L2[m > 0], 97.0)) if m.any() else 1.0
    over = L2 > knee
    L2[over] = knee + (L2[over] - knee) * 0.35
    rgb2 = np.where(m[..., None] > 0, rgb * (L2 / np.maximum(L, 1e-4))[..., None], rgb)
    out = px.copy()
    out[..., :3] = to_srgb(rgb2)
    L3 = (to_lin(out[..., :3]) * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1)
    s_after = float(np.std(to_srgb(L3)))
    lines.append("%s %dx%d brightness spread %.3f -> %.3f" % (rel, w, h, s_before, s_after))
    if not DRY:
        save(out, w, h, path, "bc")
    ship = rel.split("/")[1].replace("Boat_", "") if rel.startswith("Ships/") else ""
    if ship in ORM_FOR:
        ao = np.clip(np.power(np.clip(shade, 0.0, 1.0), 0.6), 0.55, 1.0)
        glare = np.clip((L - knee) / max(1e-3, 1.0 - knee), 0.0, 1.0)
        rough = np.clip(0.78 - 0.3 * blur(glare, w / 256.0), 0.4, 0.9)
        orm = np.stack([ao, rough, np.zeros_like(ao), np.ones_like(ao)], -1)
        orm_path = path.replace("_BaseColor.png", "_ORM.png")
        lines.append("  ORM %s (ao mean %.2f, roughness mean %.2f)" % (os.path.basename(orm_path), ao.mean(), rough.mean()))
        if not DRY:
            save(orm, w, h, orm_path, "orm")   # data, not colour: the values are stored as they are
    print(lines[-1])
os.makedirs(os.path.join(ROOT, "Saved", "AssetAudit"), exist_ok=True)
open(os.path.join(ROOT, "Saved", "AssetAudit", "f7_01_delight%s.txt" % ("_dry" if DRY else "")), "w").write("\n".join(lines) + "\n")
