"""
Repaints the prisoner V3 (the generated SK_Prisoner_V3_Clean model) with clean colours, keeping its detail.

The generated texture smeared colours across material borders (cap black on the forehead and the hair under
the brim, orange on the neck, white flecks on the cuffs and boots, red in the eyes, grey camo on the crown) and
its thousands of UV islands sat on unpadded black. The mesh has a few folded "fins" (under the brim, in the
cuffs) where neighbouring faces point almost opposite ways.

  1. Mesh: smooths only the folded fins (and their 1-ring) until no edge folds over 80 degrees; every other
     vertex keeps its place, weights and UVs are untouched. Writes SK_Prisoner_V3_Clean.fbx back.
  2. Maps every texel to its point on the mesh and reads the materials there, in 3D: flecks of one material
     inside another take the colour around them, the cap edge, brim underside, collar, cuffs, boots and crown
     are fixed (the cleanup that used to live in fix_prisoner_v3_textures.py), then small leftover islands of
     a material are voted away.
  3. Repaints each material with one clean colour per body part (cap black/white, eye white, hair, skin,
     jumpsuit, shirt stripes, belt, buckle, boots), keeping the original's light and dark detail (folds,
     stitches, wrinkles) as a gentle brightness variation, plus an ambient-occlusion bake of the mesh.
  4. Pads every island from its real UV footprint so mips never see black; flat normal map; roughness per
     material, no metal.

The untouched original textures are kept in Tools/Blender/SourceTextures and are always the input.

  blender -b --factory-startup -P Tools/Blender/repaint_prisoner_v3.py
  PRISONER_MESH=0   skips step 1 (keeps the FBX as it is)
"""

import os
import shutil

import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TEX_DIR = os.path.join(ROOT, "Content", "Art", "Characters", "Textures")
MESH_FBX = os.path.join(ROOT, "Content", "Art", "Characters", "Rigged", "SK_Prisoner_V3_Clean.fbx")
RAW_DIR = os.path.join(ROOT, "Tools", "Blender", "SourceTextures")
# The generated normal map was baked per island with tangents that do not line up across island borders, so
# every island lit differently (blotchy patches around the eyes, brows and collar). The sculpt already carries
# the folds and stitching, so the map is flattened; set PRISONER_NORMAL_STRENGTH to bring some of it back.
NORMAL_STRENGTH = float(os.environ.get("PRISONER_NORMAL_STRENGTH", "0.0"))
NAMES = ("BaseColor", "Normal", "ORM")
def load(path):
    image = bpy.data.images.load(path, check_existing=False)
    image.colorspace_settings.name = "Non-Color"
    w, h = image.size
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(h, w, image.channels)[::-1, :, :3]
    bpy.data.images.remove(image)
    return pixels * 255.0


def save(pixels, path):
    h, w = pixels.shape[:2]
    image = bpy.data.images.new("out", w, h, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    rgba = np.concatenate([np.clip(pixels, 0, 255)[::-1] / 255.0, np.ones((h, w, 1), np.float32)], axis=2)
    image.pixels[:] = rgba.astype(np.float32).ravel()
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def neighbours_sum(a):
    """Sum over the 8 neighbours (zero outside the image)."""
    p = np.pad(a, [(1, 1), (1, 1)] + [(0, 0)] * (a.ndim - 2))
    h, w = a.shape[:2]
    total = np.zeros_like(a)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            if dy == 1 and dx == 1:
                continue
            total += p[dy:dy + h, dx:dx + w]
    return total


def pad_islands(images, valid, grow=32):
    """Grows every island outward by averaging painted neighbours, then fills the rest from coarser levels."""
    filled = valid.copy()
    images = [img * filled[..., None] for img in images]
    for _ in range(grow):
        weight = neighbours_sum(filled.astype(np.float32))
        ring = (~filled) & (weight > 0)
        if not ring.any():
            break
        for i, img in enumerate(images):
            avg = neighbours_sum(img) / np.maximum(weight, 1e-6)[..., None]
            img[ring] = avg[ring]
        filled |= ring
    return [push_pull(img, filled) for img in images]


def push_pull(img, known):
    """Fills unknown texels with a smooth blend of the known ones around them (coarse-to-fine)."""
    if known.all() or min(img.shape[:2]) <= 1:
        return img
    h, w = img.shape[:2]
    weight = known.astype(np.float32)
    small_w = weight.reshape(h // 2, 2, w // 2, 2).sum(axis=(1, 3))
    small = (img * weight[..., None]).reshape(h // 2, 2, w // 2, 2, -1).sum(axis=(1, 3)) / np.maximum(small_w, 1e-6)[..., None]
    small = push_pull(small, small_w > 0)
    up = np.repeat(np.repeat(small, 2, axis=0), 2, axis=1)
    out = img.copy()
    out[~known] = up[~known]
    return out


def surface_maps(size):
    """Rasterises the UV layout: for every covered texel its 3D position, face normal and main bone."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=MESH_FBX)
    obj = next(o for o in bpy.data.objects if o.type == "MESH")
    mesh = obj.data
    mesh.calc_loop_triangles()
    co = np.array([v.co[:] for v in mesh.vertices], np.float32)
    uv = np.zeros((len(mesh.loops), 2), np.float32)
    mesh.uv_layers.active.data.foreach_get("uv", uv.ravel())
    loops = np.array([t.loops[:] for t in mesh.loop_triangles])
    verts = np.array([t.vertices[:] for t in mesh.loop_triangles])
    normals = np.array([t.normal[:] for t in mesh.loop_triangles], np.float32)
    bones = [g.name.split(":")[-1] for g in obj.vertex_groups]
    vbone = np.array([max(v.groups, key=lambda g: g.weight).group for v in mesh.vertices])
    pos = np.zeros((size, size, 3), np.float32)
    nor = np.zeros((size, size, 3), np.float32)
    bone = np.full((size, size), -1, np.int16)
    covered = np.zeros((size, size), bool)
    for tri_uv, tri_v, n in zip(uv[loops] * size, verts, normals):
        lo, hi = np.floor(tri_uv.min(0)).astype(int), np.ceil(tri_uv.max(0)).astype(int)
        lo, hi = np.maximum(lo, 0), np.minimum(hi, size - 1)
        if (hi < lo).any():
            continue
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1) + 0.5, np.arange(lo[1], hi[1] + 1) + 0.5)
        a, b, c = tri_uv
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
        l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
        l3 = 1.0 - l1 - l2
        tol = -0.6 / max(1.0, abs(d) ** 0.5)  # count texels the triangle edge only touches
        inside = (l1 >= tol) & (l2 >= tol) & (l3 >= tol)
        if not inside.any():
            continue
        row = size - 1 - (ys[inside] - 0.5).astype(int)
        col = (xs[inside] - 0.5).astype(int)
        pos[row, col] = np.stack([l1[inside], l2[inside], l3[inside]], 1) @ co[tri_v]
        nor[row, col] = n
        bone[row, col] = vbone[tri_v[0]]
        covered[row, col] = True
    return pos, nor, bone, covered, bones


DARK, WHITE, ORANGE, BROWN, SKIN = range(5)


def material_of(c):
    r, g, b = c[:, 0], c[:, 1], c[:, 2]
    hi, lo = c.max(1), c.min(1)
    lab = np.full(len(c), SKIN, np.int64)
    lab[(hi < 140) & (r - b > 20)] = BROWN
    lab[(r - b > 85) & (r > 120) & (g < r * 0.75)] = ORANGE
    lab[(lo > 165) & (hi - lo < 40)] = WHITE
    lab[(hi - lo < 28) & (hi >= 150)] = WHITE    # greys: the cap's stripes and their stains blend through them
    lab[(hi - lo < 28) & (hi < 150)] = DARK
    lab[hi < 80] = DARK
    return lab


def neighbourhood(keys, values, cells, reach):
    """Sums values over every occupied cell within `reach` cells (per axis) of each cell. keys: sorted unique."""
    total = np.zeros_like(values)
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            for dz in range(-reach, reach + 1):
                k = keys + (dx * cells[1] + dy) * cells[2] * 6 + dz * 6
                i = np.searchsorted(keys, k).clip(0, len(keys) - 1)
                hit = keys[i] == k
                total[hit] += values[i[hit]]
    return total


def grid(pos, nor, cell):
    vox = np.floor((pos - pos.min(0)) / cell).astype(np.int64) + 8
    cells = vox.max(0) + 9
    axis = np.abs(nor).argmax(1)
    side = axis * 2 + (nor[np.arange(len(nor)), axis] > 0)  # surfaces facing apart stay apart (cap brim / brow)
    key = ((vox[:, 0] * cells[1] + vox[:, 1]) * cells[2] + vox[:, 2]) * 6 + side
    keys, idx = np.unique(key, return_inverse=True)
    return keys, idx, cells


def clean_in_3d(colour, pos, nor, bone, bones):
    """Repaints flecks of one material sitting inside another, judged on the mesh surface."""
    lab = material_of(colour)
    keys, idx, cells = grid(pos, nor, 0.005)
    count = np.zeros((len(keys), 5))
    np.add.at(count, (idx, lab), 1)
    paint = np.zeros((len(keys), 5, 3))
    np.add.at(paint, (idx, lab), colour)
    near = neighbourhood(keys, count, cells, 1)[idx]            # about 1.5 cm around the texel
    near_paint = neighbourhood(keys, paint, cells, 1)[idx]
    wkeys, widx, wcells = grid(pos, nor, 0.01)
    wcount = np.zeros((len(wkeys), 5))
    np.add.at(wcount, (widx, lab), 1)
    wide = neighbourhood(wkeys, wcount, wcells, 3)[widx]        # about 7 cm around it
    lkeys, lidx, lcells = grid(pos, np.zeros_like(nor), 0.01)  # any facing: thin spikes have no neighbours of their own
    lcount = np.zeros((len(lkeys), 5))
    np.add.at(lcount, (lidx, lab), 1)
    lpaint = np.zeros((len(lkeys), 5, 3))
    np.add.at(lpaint, (lidx, lab), colour)
    loose = neighbourhood(lkeys, lcount, lcells, 2)[lidx]
    loose_paint = neighbourhood(lkeys, lpaint, lcells, 2)[lidx]
    rows = np.arange(len(lab))
    own = near[rows, lab] / near.sum(1)
    major = near.argmax(1)
    fleck = (own < 0.35) & (near[rows, major] / near.sum(1) > 0.6) & (near.sum(1) >= 12)
    # The fleck's colour has to exist in bulk next door (smeared over from there), so drawn lines such as
    # the mouth stay; white flecks are generator noise wherever they are.
    fleck &= (wide[rows, lab] / wide.sum(1) > 0.10) | (lab == WHITE)
    for a in range(5):
        for b in range(5):
            n = (fleck & (lab == a) & (major == b)).sum()
            if n:
                print(f"[TEX]   {'DARK WHITE ORANGE BROWN SKIN'.split()[a]} -> {'DARK WHITE ORANGE BROWN SKIN'.split()[b]}: {n}")
    out = colour.copy()
    out[fleck] = near_paint[rows, major][fleck] / near[rows, major][fleck, None]
    print(f"[TEX] {fleck.sum()} flecked texels repainted ({fleck.mean() * 100:.2f}% of the surface)")

    def repaint(sel, exclude, why, any_facing=False):
        """Gives the selected texels the colour of the commonest nearby material that is not in exclude; with
        any_facing, texels with none on their own side take it from surfaces facing any way."""
        for counts, paints in ((near, near_paint), (loose, loose_paint))[:2 if any_facing else 1]:
            allowed = counts.copy()
            allowed[:, list(exclude)] = 0
            to = allowed.argmax(1)
            now = sel & (allowed[rows, to] > 0)
            out[now] = paints[rows, to][now] / counts[rows, to][now, None]
            print(f"[TEX] {why}{' (any facing)' if counts is loose else ''}: {now.sum()} texels")
            sel = sel & ~now

    def edge_line(sel, inside, from_top, axis=2, slice_h=0.003, through=False):
        """Around an axis (z: head and neck, x: arms), per direction, where a solid band of `inside` materials
        starts when walking along the axis from its top (or bottom), or with through=True where that band ends
        again. Returns that position for every texel."""
        other = [i for i in range(3) if i != axis]
        rel = pos[:, other] - pos[sel][:, other].mean(0)
        radial = (nor[:, other] * rel).sum(1) / np.maximum(np.linalg.norm(rel, axis=1), 1e-6)
        sel = sel & (radial > 0.3)
        az = ((np.degrees(np.arctan2(rel[:, 0], -rel[:, 1])) + 180) // 4).astype(int) % 90
        line = np.full(90, np.nan)
        for a in range(90):
            m = sel & (az == a)
            if m.sum() < 30:
                continue
            z, ins = pos[m, axis], np.isin(lab[m], inside)
            edges = np.arange(z.max(), z.min(), -slice_h) if from_top else np.arange(z.min(), z.max(), slice_h)
            run, solid = 0, False
            for e in edges:
                band = (z <= e) & (z > e - slice_h) if from_top else (z >= e) & (z < e + slice_h)
                if not band.any():
                    continue
                hit = (ins[band].mean() > 0.75) != solid
                run = run + 1 if hit else 0
                if run == 1:
                    start = e
                if run == 3:
                    if solid or not through:
                        line[a] = start
                        break
                    solid, run = True, 0
        good = ~np.isnan(line)
        line = np.interp(np.arange(90), np.arange(90)[good], line[good], period=90)
        line = np.median(np.stack([np.roll(line, k) for k in range(-3, 4)]), 0)  # no single-column spikes
        return line[az], sel

    # Cap edge: the generator scattered cap black and white over the forehead and hair just under it. The brim
    # stands off the head, so a cap-coloured texel at the same distance from the head's axis as the skin or hair
    # beside it is lying on the forehead / hair. Only the band under the cap (pupils and brows sit lower).
    head = bone == bones.index("Head")
    top = pos[head, 2].max()
    rel = pos[:, :2] - pos[head, :2].mean(0)
    radius = np.linalg.norm(rel, axis=1)
    cell = ((np.degrees(np.arctan2(rel[:, 0], -rel[:, 1])) + 180) // 3).astype(np.int64) * 1000 + (pos[:, 2] // 0.005).astype(np.int64)
    band = head & (pos[:, 2] > top - 0.27) & (pos[:, 2] < top - 0.14)
    ref = band & np.isin(lab, (SKIN, BROWN))
    cells, inv = np.unique(cell[band], return_inverse=True)
    ref_r = np.full(len(cells), np.nan)
    ref_cells = np.searchsorted(cells, cell[ref])
    for c in np.unique(ref_cells):  # median radius of skin / hair per cell
        ref_r[c] = np.median(radius[ref][ref_cells == c])
    local_r = np.full(len(lab), np.nan)
    local_r[band] = ref_r[inv]
    on_head = band & np.isin(lab, (DARK, WHITE)) & (radius < local_r + 0.022)
    repaint(on_head, (DARK, WHITE), "cap colour on the forehead and hair under the brim", any_facing=True)
    # ...and the other way round: skin and hair painted on the underside of the brim (seen from below it is a
    # ragged line). Down-facing surfaces above the brows belong to the cap.
    under_brim = head & (nor[:, 2] < -0.35) & (pos[:, 2] > top - 0.215) & np.isin(lab, (SKIN, BROWN))
    repaint(under_brim, (SKIN, BROWN, ORANGE), "skin and hair on the underside of the brim", any_facing=True)
    # Collar: jumpsuit orange smeared up the neck
    neckish = np.isin(bone, [bones.index(n) for n in ("Head", "Neck", "Spine2", "LeftShoulder", "RightShoulder")])
    neckish &= pos[:, 2] > pos[bone == bones.index("Neck"), 2].min() - 0.08
    collar_line, outward = edge_line(neckish, (ORANGE,), from_top=True)
    repaint(outward & (lab == ORANGE) & (pos[:, 2] > collar_line + 0.004) & (pos[:, 2] < collar_line + 0.07),
            (ORANGE,), "jumpsuit colour above the collar")
    # Sleeve openings: arm skin and white noise over the cuff, cuff orange over the arm
    for side, sign in (("Left", 1.0), ("Right", -1.0)):
        arm = np.isin(bone, [bones.index(side + n) for n in ("Arm", "ForeArm")]) & (pos[:, 0] * sign > 0)
        cuff, outward = edge_line(arm, (ORANGE,), from_top=sign > 0, axis=0)
        past = (pos[:, 0] - cuff) * sign
        repaint(outward & (lab == ORANGE) & (past > 0.004) & (past < 0.06), (ORANGE,), f"{side} sleeve colour on the arm")
        repaint(outward & np.isin(lab, (SKIN, WHITE)) & (past < -0.004) & (past > -0.035), (SKIN, WHITE, DARK, BROWN),
                f"{side} arm colour on the cuff")
    # Boots: orange, white and skin flecks from the generator
    feet = np.isin(bone, [i for i, n in enumerate(bones) if "Foot" in n or "Toe" in n])
    repaint(feet & np.isin(lab, (ORANGE, WHITE, SKIN)) & (own < 0.6) & (near[:, DARK] + near[:, BROWN] > near.sum(1) * 0.5),
            (ORANGE, WHITE, SKIN), "flecks on the boots")
    # Cap crown: generated as grey camo; the cap's dark cloth with a trace of the old shading
    head = bone == bones.index("Head")
    crown = head & (nor[:, 2] > 0.55) & (pos[:, 2] > pos[head, 2].max() - 0.06)
    cap_dark = colour[head & (lab == DARK) & (pos[:, 2] > pos[head, 2].max() - 0.2)].mean(0)
    shade = colour[crown].mean(1, keepdims=True)
    out[crown] = cap_dark + (shade - shade.mean()) * 0.03
    print(f"[TEX] cap crown repainted: {crown.sum()} texels")
    return out


def dilate(mask, steps):
    for _ in range(steps):
        mask = mask | (neighbours_sum(mask.astype(np.float32)) > 0)
    return mask


def blur(a, radius):
    for _ in range(radius):
        a = (a + neighbours_sum(a)) / 9.0
    return a


def rebuild_roughness(base, orm):
    r, g, b = base[..., 0], base[..., 1], base[..., 2]
    hi, lo = base.max(axis=2), base.min(axis=2)
    rough = np.full(r.shape, 0.75, np.float32)                                   # anything else: worn cloth
    rough[(r > 150) & (r - b > 100) & (g < 150)] = 0.86                          # orange jumpsuit
    rough[(r > 140) & (r > g) & (g > b) & (r - b > 20) & (r - b < 110) & (g > 95)] = 0.56   # skin
    rough[hi < 70] = 0.62                                                         # dark leather, belt, hair, shoes
    rough[(lo > 200) & (hi - lo < 30)] = 0.32                                     # eye whites, white stripes
    rough = blur(rough, 2)                                                        # no hard steps between materials
    detail = (orm[..., 1] - np.median(orm[..., 1])) / 255.0 * 0.6
    out = orm.copy()
    out[..., 1] = np.clip(rough + detail, 0.25, 0.95) * 255.0
    out[..., 2] = 0.0
    return out


# ----------------------------------------------------------------------------------------------- 1. mesh folds

def fix_folds(max_fold_dot=0.15, rounds=20):
    """Smooths vertices on edges whose two faces fold back on each other (fins), with their 1-ring half as hard."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=MESH_FBX)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    obj = next(o for o in bpy.data.objects if o.type == "MESH")
    me = obj.data
    me.calc_loop_triangles()
    co = np.array([v.co[:] for v in me.vertices])
    edges = np.array([e.vertices[:] for e in me.edges])
    tris = np.array([t.vertices[:] for t in me.loop_triangles])
    n = len(co)

    def laplacian(p):
        acc, cnt = np.zeros_like(p), np.zeros(n)
        np.add.at(acc, edges[:, 0], p[edges[:, 1]])
        np.add.at(acc, edges[:, 1], p[edges[:, 0]])
        np.add.at(cnt, edges[:, 0], 1)
        np.add.at(cnt, edges[:, 1], 1)
        return acc / np.maximum(cnt, 1)[:, None] - p

    def folded(p):
        fn = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        e = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
        f = np.tile(np.arange(len(tris)), 3)
        order = np.lexsort((e[:, 1], e[:, 0]))
        e, f = e[order], f[order]
        pair = np.nonzero((e[1:] == e[:-1]).all(1))[0]
        bad = np.zeros(n, bool)
        bad[e[pair][(fn[f[pair]] * fn[f[pair + 1]]).sum(1) < max_fold_dot].ravel()] = True
        return bad

    p = co.copy()
    first = folded(p).sum()
    for _ in range(rounds):
        bad = folded(p)
        if not bad.any():
            break
        w = bad.astype(float)
        ring = np.zeros(n)
        np.add.at(ring, edges[:, 0], w[edges[:, 1]])
        np.add.at(ring, edges[:, 1], w[edges[:, 0]])
        w = np.maximum(w, 0.5 * (ring > 0))[:, None]
        for _ in range(3):
            p = p + 0.6 * w * laplacian(p)
    moved = np.linalg.norm(p - co, axis=1)
    print(f"[MESH] folded vertices {first} -> {folded(p).sum()}; moved {(moved > 1e-4).sum()} of {n}, at most {moved.max() * 100:.1f} cm")
    for v, c in zip(me.vertices, p):
        v.co = c
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=MESH_FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=False,
                             add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z",
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", path_mode="STRIP")


# ----------------------------------------------------------------------------------------------- 3. repaint

def srgb255(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


PALETTE = {
    "suit": srgb255("#E46A1E"), "skin": srgb255("#F1BE98"), "hair": srgb255("#6A3B1F"),
    "cap_black": srgb255("#2A2A2A"), "cap_white": srgb255("#ECE9E1"), "eye": srgb255("#F7F6F2"),
    "pupil": srgb255("#24170F"), "shirt_black": srgb255("#262626"), "shirt_white": srgb255("#ECECE8"),
    "belt": srgb255("#5B3720"), "buckle": srgb255("#C99B45"), "boot": srgb255("#3B3936"), "boot_brown": srgb255("#4A3A2E"),
    "dark": srgb255("#2E2A27"), "light": srgb255("#E6E4DE"),
}


def vote(lab, pos, nor, rounds=2):
    """Small leftover islands of one material take the material that surrounds them."""
    keys, idx, cells = grid(pos, nor, 0.005)
    for _ in range(rounds):
        count = np.zeros((len(keys), 5))
        np.add.at(count, (idx, lab), 1)
        near = neighbourhood(keys, count, cells, 1)[idx]
        tot = near.sum(1)
        own = near[np.arange(len(lab)), lab] / tot
        major = near.argmax(1)
        flip = (own < 0.3) & (near[np.arange(len(lab)), major] / tot > 0.55) & (tot >= 10)
        lab = np.where(flip, major, lab)
    return lab


def paint_regions(colour, raw, pos, nor, bone, bones):
    """One clean colour per material and body part, with the original's brightness detail kept gently."""
    lab = vote(material_of(colour), pos, nor)
    names = np.array(bones)[bone]
    head = np.isin(names, ["Head", "HeadTop_End"])
    feet = np.char.find(names.astype(str), "Foot") >= 0
    feet |= np.char.find(names.astype(str), "Toe") >= 0
    torso = np.isin(names, ["Spine", "Spine1", "Spine2"])
    z = pos[:, 2]
    rows = np.arange(len(lab))
    cap_low = 1.52  # below this on the head, white is the eyes and black the pupils / mouth
    face = head & (z < cap_low) & (pos[:, 1] < -0.10)

    # The badge: orange flecks inside the white plate
    wkeys, widx, wcells = grid(pos, nor, 0.01)
    wc = np.zeros((len(wkeys), 5))
    np.add.at(wc, (widx, lab), 1)
    wide = neighbourhood(wkeys, wc, wcells, 1)[widx]
    lab = np.where(torso & (lab == ORANGE) & (wide[:, WHITE] / wide.sum(1) > 0.45), WHITE, lab)

    # Cap black / white left on the forehead and the hair fringe under the brim. Per direction round the head,
    # the cap is the solid cap-coloured band from the top down; below its lower edge (and above the brows),
    # cap colours go to the skin or hair around them (taken from surfaces facing any way: the fringe is spiky).
    capish = np.isin(lab, (DARK, WHITE))
    rel = pos[:, :2] - pos[head, :2].mean(0)
    az = ((np.degrees(np.arctan2(rel[:, 0], -rel[:, 1])) + 180) // 10).astype(int) % 36
    line = np.full(36, np.nan)
    for a in range(36):
        m = head & (az == a)
        if m.sum() < 50:
            continue
        top = z[m].max()
        solid, run, start = False, 0, None
        for e in np.arange(top, cap_low, -0.005):
            band = m & (z <= e) & (z > e - 0.005)
            if not band.any():
                continue
            hit = (capish[band].mean() > 0.8) if not solid else (capish[band].mean() < 0.85)
            run = run + 1 if hit else 0
            if run == 1:
                start = e
            if run == 2:
                if solid:
                    line[a] = start
                    break
                solid, run = True, 0
    good = ~np.isnan(line)
    if good.any():
        line = np.interp(np.arange(36), np.nonzero(good)[0], line[good], period=36)
    else:
        line[:] = cap_low
    under = head & capish & (z < line[az] - 0.003) & (z >= cap_low)
    lkeys, lidx, lcells = grid(pos, np.zeros_like(nor), 0.01)
    lc = np.zeros((len(lkeys), 5))
    np.add.at(lc, (lidx, lab), 1)
    loose = neighbourhood(lkeys, lc, lcells, 2)[lidx]
    lab = np.where(under, np.where(loose[:, BROWN] > loose[:, SKIN], BROWN, SKIN), lab)
    print(f"[PAINT] cap colours under the cap's lower edge: {under.sum()} texels")

    # The hair fringe tucked under the brim was painted cap black. Per direction round the head: the brim's
    # underside faces down at height z_brim and reaches out to r_edge; cap-coloured surfaces at or below it that
    # do not face down and sit well inside the brim's edge are the fringe.
    capish = np.isin(lab, (DARK, WHITE))
    r = np.linalg.norm(rel, axis=1)
    fringe = np.zeros(len(lab), bool)
    for a in range(36):
        m = head & (az == a) & capish
        down = m & (nor[:, 2] < -0.6) & (z > cap_low)
        if down.sum() < 30:
            continue
        z_brim = np.median(z[down])
        r_edge = np.percentile(r[m & (np.abs(z - z_brim) < 0.015)], 95)
        fringe |= m & (z < z_brim + 0.008) & (nor[:, 2] > -0.45) & (r < r_edge - 0.02) & (z >= cap_low - 0.04)
    lab = np.where(fringe, np.where(loose[:, BROWN] >= loose[:, SKIN] * 0.5, BROWN, SKIN), lab)
    print(f"[PAINT] hair fringe under the brim: {fringe.sum()} texels")
    # Round the sides and back the fringe is spiky geometry poking out under the cap band: the skin-coloured
    # spikes between cap-coloured ones are hair (the forehead, under the brim, stays skin)
    lc = np.zeros((len(lkeys), 5))
    np.add.at(lc, (lidx, lab), 1)
    loose = neighbourhood(lkeys, lc, lcells, 1)[lidx]
    side = np.abs(az - 18) > 4
    spikes = head & side & (lab == SKIN) & (z > cap_low) & (z > line[az] - 0.03) & (loose[:, DARK] + loose[:, WHITE] > 0)
    lab = np.where(spikes, BROWN, lab)
    print(f"[PAINT] skin-coloured fringe spikes under the cap band: {spikes.sum()} texels")
    shin = np.isin(names, ["LeftLeg", "RightLeg"]) & (z < 0.22)       # the boot tops ride on the shin bones
    belt_band = (z > 0.60) & (z < 0.72) & ~head & ~feet
    key = np.full(len(lab), "skin", object)
    key[lab == ORANGE] = "suit"
    key[lab == BROWN] = "belt"
    key[(lab == BROWN) & head] = "hair"
    key[(lab == BROWN) & (feet | shin)] = "boot_brown"
    key[lab == DARK] = "shirt_black"
    key[(lab == DARK) & head] = "cap_black"
    key[(lab == DARK) & head & (z < cap_low)] = "hair"   # dark hair at the nape...
    key[(lab == DARK) & face & (z < 1.475)] = "pupil"    # ...pupils and the mouth line on the face; the brows
    key[(lab == DARK) & face & (z >= 1.475)] = "hair"    # above the eyes are hair
    key[(lab == DARK) & (feet | shin)] = "boot"
    key[np.isin(lab, (DARK, BROWN)) & belt_band] = "belt"
    key[lab == WHITE] = "shirt_white"
    key[(lab == WHITE) & head] = "cap_white"
    key[(lab == WHITE) & head & (z < cap_low)] = "skin"
    key[(lab == WHITE) & face] = "eye"
    key[(lab == WHITE) & feet] = "light"
    # the name badge: its plate reads as pale skin; nothing on the chest is skin
    key[(key == "skin") & torso & (z < 1.10) & (pos[:, 1] < -0.03)] = "shirt_white"
    # the buckle: a yellow patch on the belt line (reads as skin or orange to the material rules)
    r, g, b = raw[:, 0], raw[:, 1], raw[:, 2]
    gold = (r > 140) & (g > 95) & (b < 110) & (r - b > 60) & (g > r * 0.62) & (r - g < 75) & belt_band
    gold &= (pos[:, 1] < 0.0) & (np.abs(pos[:, 0] - 0.033) < 0.12)
    key[gold] = "buckle"

    # brightness detail: the texel's luminance against the local average (5 cm) of texels of the same colour and
    # the same original material (a dark-brown belt texel is compared with dark-brown ones), clamped
    lum = colour @ np.array([0.30, 0.59, 0.11], np.float32)
    keys, idx, cells = grid(pos, nor, 0.01)
    kinds, kid = np.unique(np.char.add(key.astype(str), lab.astype(str)), return_inverse=True)
    s = np.zeros((len(keys), len(kinds)))
    c = np.zeros((len(keys), len(kinds)))
    np.add.at(s, (idx, kid), lum)
    np.add.at(c, (idx, kid), 1)
    mean = neighbourhood(keys, s, cells, 2)[idx][rows, kid] / np.maximum(neighbourhood(keys, c, cells, 2)[idx][rows, kid], 1)
    detail = np.clip(1.0 + 0.65 * (lum / np.maximum(mean, 1.0) - 1.0), 0.78, 1.20)
    out = np.stack([PALETTE[k] for k in key.astype(str)]) * detail[:, None]
    # skin keeps most of its own hue (the pink nose, cheeks and ears), it was never smeared once cleaned
    skin = key == "skin"
    out[skin] = 0.35 * out[skin] + 0.65 * colour[skin]
    for k in np.unique(key.astype(str)):
        print(f"[PAINT] {k}: {(key == k).sum()} texels")
    return out


def bake_ao(size, samples=64, distance=0.08):
    """Ambient occlusion of the mesh in its own UVs, so folds, cuffs and the brim read with depth."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=MESH_FBX)
    obj = next(o for o in bpy.data.objects if o.type == "MESH")
    for o in [o for o in bpy.data.objects if o is not obj]:
        bpy.data.objects.remove(o, do_unlink=True)
    img = bpy.data.images.new("ao", size, size, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    mat = bpy.data.materials.new("ao")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.nodes.active = node
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = distance
    with bpy.context.temp_override(active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
        bpy.ops.object.bake(type="AO", margin=4, use_clear=True)
    ao = np.array(img.pixels[:], np.float32).reshape(size, size, 4)[::-1, :, 0]
    return ao


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    raw = {}
    for name in NAMES:
        src = os.path.join(RAW_DIR, f"T_SK_Prisoner_V3_{name}_Raw.png")
        if not os.path.exists(src):
            shutil.copyfile(os.path.join(TEX_DIR, f"T_SK_Prisoner_V3_{name}.png"), src)
        raw[name] = load(src)
    if os.environ.get("PRISONER_MESH", "1") != "0":
        fix_folds()

    size = raw["BaseColor"].shape[0]
    ao = bake_ao(size)
    pos, nor, bone, covered, bones = surface_maps(size)
    print(f"[TEX] UV footprint {covered.mean() * 100:.1f}% of the atlas")
    base = raw["BaseColor"].copy()
    cleaned = clean_in_3d(raw["BaseColor"][covered], pos[covered], nor[covered], bone[covered], bones)
    painted = paint_regions(cleaned, raw["BaseColor"][covered], pos[covered], nor[covered], bone[covered], bones)
    shade = 0.62 + 0.38 * np.clip(ao[covered] * 1.1, 0, 1)
    base[covered] = painted * shade[:, None]
    valid = covered
    base, normal, orm = pad_islands([base, raw["Normal"], raw["ORM"]], valid)
    # Padding a normal map by averaging shortens the vectors; put them back to unit length
    n = normal / 127.5 - 1.0
    n[..., :2] *= NORMAL_STRENGTH
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    normal = (n + 1.0) * 127.5
    orm = rebuild_roughness(base / np.maximum(shade.mean(), 0.5), orm)

    save(base, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_BaseColor.png"))
    save(normal, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_Normal.png"))
    save(orm, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_ORM.png"))
    print(f"[TEX] roughness mean {orm[..., 1][valid].mean() / 255:.2f}, ao mean {ao[covered].mean():.2f}")


main()
