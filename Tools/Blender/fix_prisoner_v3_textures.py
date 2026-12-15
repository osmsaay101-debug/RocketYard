"""
Cleans up the AI-generated prisoner V3 textures (T_SK_Prisoner_V3_BaseColor / Normal / ORM).

The atlas has thousands of tiny UV islands sitting on pure black with no padding, so every island edge and
every mip level pulled black onto the character: dark jagged seams around the eyes, brows, hat and sleeves.
The generator also smeared colour across material borders (cap black on the forehead, jumpsuit orange on the
neck, white flecks on the cuffs and shoes, red flecks in the eyes) and painted the cap crown as grey camo.
The roughness channel averaged 0.35, which made the whole prisoner look like wet plastic.

  1. Maps every texel to its point on the mesh and cleans the colours there, in 3D, where neighbouring UV
     islands really are neighbours: a fleck of one material inside another (with that material in bulk close
     by, so mouth lines and pupils stay) takes the colour around it, and the cap crown is repainted dark.
  2. Pads every island from its real UV footprint: empty texels take the colour of the nearest painted texels
     (32 px), and whatever is still empty is filled smoothly from coarser levels, so mips never see black.
  3. Flattens the normal map (see NORMAL_STRENGTH).
  4. Rebuilds roughness per material: cloth matte, skin satin, eye whites glossy, dark leather/hair in between,
     keeping the original's fine variation. Metallic is cleared (nothing on him is bare metal).

The untouched originals are kept in Tools/Blender/SourceTextures and are always the input, so the script can
be re-run safely.

  blender -b --factory-startup -P Tools/Blender/fix_prisoner_v3_textures.py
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


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    raw = {}
    for name in NAMES:
        src = os.path.join(RAW_DIR, f"T_SK_Prisoner_V3_{name}_Raw.png")
        if not os.path.exists(src):
            shutil.copyfile(os.path.join(TEX_DIR, f"T_SK_Prisoner_V3_{name}.png"), src)
        raw[name] = load(src)

    size = raw["BaseColor"].shape[0]
    pos, nor, bone, covered, bones = surface_maps(size)
    print(f"[TEX] UV footprint {covered.mean() * 100:.1f}% of the atlas")
    base = raw["BaseColor"].copy()
    base[covered] = clean_in_3d(raw["BaseColor"][covered], pos[covered], nor[covered], bone[covered], bones)
    # Only the real footprint is kept; the generator's own padding carried the smeared colours (and filtering
    # reads it at every island edge), so everything outside is grown again from the cleaned texels.
    valid = covered
    base, normal, orm = pad_islands([base, raw["Normal"], raw["ORM"]], valid)
    # Padding a normal map by averaging shortens the vectors; put them back to unit length
    n = normal / 127.5 - 1.0
    n[..., :2] *= NORMAL_STRENGTH
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    normal = (n + 1.0) * 127.5
    orm = rebuild_roughness(base, orm)

    save(base, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_BaseColor.png"))
    save(normal, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_Normal.png"))
    save(orm, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_ORM.png"))
    print(f"[TEX] roughness mean {orm[..., 1][valid].mean() / 255:.2f} (was {raw['ORM'][..., 1][valid].mean() / 255:.2f})")


main()
