# G-102: writes Source/RocketYard/WorkStations/GoodsShapes.h - how the goods look from below and from above, so that the tuktuk's bed can
# stow them with nothing hanging in the air (TuktukStow.cpp). Run it again when a model, Size or MeshTurn of DT_CaveOddities changes:
#   UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="<this file>" -unattended -nosplash -nullrhi
import csv, io, math, os, re
import unreal

CELL = 2.0      # cm; TuktukStow::Cell
FINE = 4        # samples per cell and direction
STEP = 0.25     # cm per number; 255 = nothing there
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
OUT = os.path.join(ROOT, "Source/RocketYard/WorkStations/GoodsShapes.h")


def numbers(text):
    return [float(x) for x in re.findall(r"=(-?[\d.]+)", text)]


def axes(pitch, yaw, roll):
    """The three rows of FRotationMatrix"""
    p, y, r = (math.radians(a) for a in (pitch, yaw, roll))
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return ((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp), (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))


def in_body(verts, box, size, turn):
    """ACaveOddity::ShowMesh for Kind = Loot; z from the underside of the body"""
    rows = axes(*turn)
    turned = lambda v: tuple(sum(v[k] * rows[k][a] for k in range(3)) for a in range(3))
    lo, hi = box
    corners = [turned((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    a = [min(c[k] for c in corners) for k in range(3)]
    b = [max(c[k] for c in corners) for k in range(3)]
    mid = [(a[k] + b[k]) * 0.5 for k in range(3)]
    span = [hi[k] - lo[k] for k in range(3)]
    slanted = turn[0] != 0.0
    fit = max(size) / max(1.0, math.hypot(span[0], span[2]) if slanted else max(span))
    if slanted:
        long = size.index(max(size))
        move = [-mid[k] * fit if k == long else 0.0 for k in range(3)]
        move[2] += size[2] * 0.5
    else:
        move = [-mid[0] * fit, -mid[1] * fit, -a[2] * fit]
    return [tuple(q * fit + m for q, m in zip(turned(v), move)) for v in verts]


def heights(verts, tris):
    reach = [max(abs(v[k]) for v in verts) for k in (0, 1)]
    nx, ny = (max(1, math.ceil((2.0 * r - 0.6) / CELL)) for r in reach)
    low, high = [None] * (nx * ny), [None] * (nx * ny)
    d = CELL / FINE
    x0, y0 = -nx * CELL * 0.5 + d * 0.5, -ny * CELL * 0.5 + d * 0.5
    for i in range(0, len(tris), 3):
        a, b, c = (verts[tris[i + k]] for k in range(3))
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        for ix in range(max(0, math.ceil((min(a[0], b[0], c[0]) - x0) / d)), min(nx * FINE - 1, math.floor((max(a[0], b[0], c[0]) - x0) / d)) + 1):
            x = x0 + ix * d
            for iy in range(max(0, math.ceil((min(a[1], b[1], c[1]) - y0) / d)), min(ny * FINE - 1, math.floor((max(a[1], b[1], c[1]) - y0) / d)) + 1):
                y = y0 + iy * d
                u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / det
                w = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / det
                if u < -1e-6 or w < -1e-6 or u + w > 1.000001:
                    continue
                z = a[2] + u * (b[2] - a[2]) + w * (c[2] - a[2])
                k = (ix // FINE) * ny + iy // FINE
                low[k] = z if low[k] is None else min(low[k], z)
                high[k] = z if high[k] is None else max(high[k], z)
    return nx, ny, low, high


def text(values):
    out = [255 if v is None else max(0, min(254, round(v / STEP))) for v in values]
    return "\n".join("\t\t" + ",".join(str(v) for v in out[i:i + 64]) + "," for i in range(0, len(out), 64))


def main():
    with io.open(os.path.join(ROOT, "Content/Data/DT_CaveOddities.csv"), encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["Kind"] == "Loot" and r["---"] != "LootFind"]  # every ore of LootFind has a model of its own
    same, data, table = {}, [], []
    for r in rows:
        key = (r["Mesh"], r["Size"], r["MeshTurn"])
        if key not in same:
            mesh = unreal.load_asset(r["Mesh"].split(".")[0])
            verts, tris = [], []
            for section in range(mesh.get_num_sections(0)):
                v, t = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, section)[:2]
                tris += [i + len(verts) for i in t]
                verts += [(p.x, p.y, p.z) for p in v]
            b = mesh.get_bounding_box()
            nx, ny, low, high = heights(in_body(verts, ((b.min.x, b.min.y, b.min.z), (b.max.x, b.max.y, b.max.z)), numbers(r["Size"]), numbers(r["MeshTurn"])), tris)
            name = r["---"].replace("Goods_", "").replace("Loot", "")
            data.append("\tinline const uint8 %sLow[] = {\n%s\n\t};\n\tinline const uint8 %sHigh[] = {\n%s\n\t};" % (name, text(low), name, text(high)))
            same[key] = (name, nx, ny)
            unreal.log_warning("VV %s %d x %d cells, from %.2f to %.2f cm" % (name, nx, ny, min(v for v in low if v is not None), max(v for v in high if v is not None)))
        table.append('\t\t{ TEXT("%s"), %d, %d, %sLow, %sHigh },' % (r["---"], same[key][1], same[key][2], same[key][0], same[key][0]))
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("// G-102: the goods from below and from above, in cells of 2 cm (along X, in it along Y), in quarters of a centimetre from the underside of\n"
                "// their body; 255 = nothing there. Written by Tools/UE5/bake_goods_shapes_g102.py from the models of DT_CaveOddities. Do not edit\n"
                "#pragma once\n\n#include \"CoreMinimal.h\"\n\nnamespace GoodsShapes\n{\n" + "\n".join(data) +
                "\n\n\tstruct FBaked { const TCHAR* Row; int32 X, Y; const uint8* Low; const uint8* High; };\n\tinline const FBaked All[] = {\n" + "\n".join(table) + "\n\t};\n}\n")
    unreal.log_warning("VV written %d kinds, %d bytes" % (len(table), os.path.getsize(OUT)))


main()
