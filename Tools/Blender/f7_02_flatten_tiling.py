# F7-02 - takes the "smeared paint" look out of tiling textures (corrugated sheets, cave metals, rust): the soft blotches
# become two or three flat colours with clean edges (style guide B), the fine structure (corrugation, grain) stays.
#   blender -b --python Tools/Blender/f7_02_flatten_tiling.py -- <repo root> [--dry]
# Per texture, all blurs wrap around (FFT), so the texture still tiles:
#   S      = colour blurred at size/128               (what each area is painted with)
#   k-means on S (K colours)                          -> label per pixel, cleaned by a blurred one-hot vote
#   flat   = cluster colour of the label              (hard-edged patches, no smear)
#   detail = (L / L blurred at size/32) ^ 0.6         (corrugation, grain: kept, softened)
#   out    = flat * detail
# Overwrites the SourceArt PNG (the original stays in git history); writes <repo>/Saved/AssetAudit/f7_02_flatten.txt
# with the smear measure before and after: the spread of the colour blurred at size/128 inside each patch, as a share
# of the spread between patches (0 = flat patches).
import bpy, os, sys
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT = argv[0]
DRY = "--dry" in argv
SA = os.path.join(ROOT, "SourceArt", "Art")
# corrugated sheets: the ridges run up the texture (light and dark columns). The ridge shading (the mean brightness of
# each column) is divided out first, so the patches follow the paint and rust and not the ridges; it comes back as an
# even pattern, the same in every row, at half strength.
CORRUGATED = {"T_Dorm_CorrugatedOrg_BC", "T_Dorm_CorrugatedTeal_BC", "T_Dorm_CorrugatedYellow_BC"}
# striped cloth: every row becomes the mean row (the stripes stay exact, the stains go); no patches
STRIPES = {"T_Dorm_Mattress_BC"}
# texture: number of flat colours
TARGETS = {
    "DormIsland/Textures/T_Dorm_CorrugatedOrg_BC.png": 2,
    "DormIsland/Textures/T_Dorm_CorrugatedTeal_BC.png": 2,
    "DormIsland/Textures/T_Dorm_CorrugatedYellow_BC.png": 2,
    "DormIsland/Textures/T_Dorm_RustyIron_BC.png": 2,
    "DormIsland/Textures/T_Dorm_DirtySteel_BC.png": 2,
    "CaveProps/Textures/T_Cave_DirtySteel_BaseColor.png": 2,
    "CaveProps/Textures/T_Cave_GasTank_BaseColor.png": 3,
    "CaveProps/Textures/T_Cave_OilCan_BaseColor.png": 2,
    "CaveProps/Textures/T_Cave_RedMetal_BaseColor.png": 2,
    "CaveProps/Textures/T_Cave_TealMetal_BaseColor.png": 2,
    "CaveProps/Textures/T_Cave_Gold_BaseColor.png": 2,
    "CaveProps/Textures/T_Cave_IronOre_BaseColor.png": 2,
    "WorkZones/Textures/T_Work_RedBarnWood_BC.png": 2,
    "DormIsland/Textures/T_Dorm_ConcretePeeling_BC.png": 2,
    "DormIsland/Textures/T_Dorm_EnamelSink_BC.png": 2,
    "DormIsland/Textures/T_Dorm_Galvanized_BC.png": 3,
    "DormIsland/Textures/T_Dorm_Mattress_BC.png": 2,
    "DormIsland/Textures/T_Nature_Bark_BC.png": 3,
}


def gauss(a, sigma, sigma_x=None):
    """wrap-around gaussian blur over the first two axes (sigma_x: a different width across the rows)"""
    h, w = a.shape[:2]
    sx = sigma if sigma_x is None else sigma_x
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    k = np.exp(-2.0 * (np.pi ** 2) * ((sx ** 2) * fx ** 2 + (sigma ** 2) * fy ** 2))
    if a.ndim == 2:
        return np.real(np.fft.ifft2(np.fft.fft2(a) * k)).astype(np.float32)
    return np.stack([gauss(a[..., i], sigma, sigma_x) for i in range(a.shape[2])], -1)


def to_lin(s):
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def to_srgb(l):
    l = np.clip(l, 0.0, 1.0)
    return np.where(l <= 0.0031308, l * 12.92, 1.055 * np.power(l, 1.0 / 2.4) - 0.055)


def kmeans(x, k, iters=25):
    rng = np.random.default_rng(7)
    lum = x.sum(1)
    c = np.stack([x[np.argsort(lum)[int((i + 0.5) / k * len(x))]] for i in range(k)])  # spread by brightness
    for _ in range(iters):
        d = ((x[:, None, :] - c[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        c = np.stack([x[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
    return c


def smear(S, lab, c):
    within = np.mean([S[lab == i].std(0).mean() for i in range(len(c)) if (lab == i).sum() > 50])
    between = np.std(c, 0).mean() + 1e-4
    return float(within / between)


lines = []
for rel, k in TARGETS.items():
    path = os.path.join(SA, rel)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    bpy.data.images.remove(img)
    rgb = to_lin(px[..., :3])
    if os.path.splitext(os.path.basename(rel))[0] in STRIPES:
        out_lin = np.broadcast_to(rgb.mean(0, keepdims=True), rgb.shape)
        out = px.copy()
        out[..., :3] = to_srgb(out_lin)
        spread_b = float(gauss(rgb, w / 128.0).std(0).mean())
        lines.append("%s %dx%d, stripes: every row = the mean row, stain spread down the columns %.3f -> 0.000" % (rel, w, h, spread_b))
        print(lines[-1])
        if not DRY:
            o = bpy.data.images.new("t", w, h, alpha=True)
            o.pixels.foreach_set(out.astype(np.float32).ravel())
            o.filepath_raw = path
            o.file_format = "PNG"
            o.save()
            bpy.data.images.remove(o)
        continue
    corr = os.path.splitext(os.path.basename(rel))[0] in CORRUGATED
    L0 = (rgb * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1)
    ridge = None
    if corr:
        profile = L0.mean(0, keepdims=True)                     # ridge shading per column, rust averaged out
        ridge = np.clip(profile / np.maximum(gauss(profile, 1.0, w / 10.0), 1e-4), 0.2, 5.0)
        rgb = rgb / ridge[..., None]                            # paint and rust without the ridge light
    S = gauss(rgb, w / 128.0)
    sub = S.reshape(-1, 3)[:: max(1, (w * h) // 40000)]
    c = kmeans(sub, k)
    d = ((S[..., None, :] - c[None, None]) ** 2).sum(-1)
    lab0 = d.argmin(-1)
    before = smear(S, lab0, c)
    vote = gauss(np.stack([(lab0 == i).astype(np.float32) for i in range(k)], -1), w / 256.0)
    lab = vote.argmax(-1)
    # each patch's colour is the mean of the ORIGINAL pixels in it (not of the blurred image)
    c2 = np.stack([rgb[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
    flat = c2[lab]
    L = (rgb * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1)
    if corr:
        detail = np.broadcast_to(np.power(ridge, 0.5), L.shape)
    else:
        detail = np.power(np.clip(L / np.maximum(gauss(L, w / 32.0), 1e-4), 0.2, 5.0), 0.6)
    out_lin = flat * detail[..., None]
    out = px.copy()
    out[..., :3] = to_srgb(out_lin)
    S2 = gauss(out_lin, w / 128.0)
    after = smear(S2, lab, c2)
    shares = ", ".join("%.0f%%" % (100.0 * (lab == i).mean()) for i in range(k))
    lines.append("%s %dx%d, %d colours (%s), smear %.2f -> %.2f" % (rel, w, h, k, shares, before, after))
    print(lines[-1])
    if not DRY:
        o = bpy.data.images.new("t", w, h, alpha=True)
        o.pixels.foreach_set(out.astype(np.float32).ravel())
        o.filepath_raw = path
        o.file_format = "PNG"
        o.save()
        bpy.data.images.remove(o)
os.makedirs(os.path.join(ROOT, "Saved", "AssetAudit"), exist_ok=True)
open(os.path.join(ROOT, "Saved", "AssetAudit", "f7_02_flatten%s.txt" % ("_dry" if DRY else "")), "w").write("\n".join(lines) + "\n")
