"""G-163: writes the belly measures of the fish models (SourceArt/Art/Fishing/G163/cavities.json, from build_fish_species_g163.py)
into Content/Data/DT_SeaCatch.csv. Plain Python; import the table afterwards (import_tables_g153.py only=DT_SeaCatch)."""
import csv
import io
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TABLE = os.path.join(ROOT, "Content", "Data", "DT_SeaCatch.csv")
MODEL = {"Mackerel": "MackerelB", "Snapper": "SnapperB"}

with io.open(os.path.join(ROOT, "SourceArt", "Art", "Fishing", "G163", "cavities.json"), encoding="utf-8") as f:
    bellies = json.load(f)
with io.open(TABLE, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.reader(f))
col = {name: i for i, name in enumerate(rows[0])}
for r in rows[1:]:
    b = bellies.get(MODEL.get(r[0], r[0])) if r else None
    if b:
        c = b["cavity"]
        r[col["BellyAt"]] = "(X=%g,Y=0,Z=%g)" % (c["centre"][0], c["lip_z"])
        r[col["BellyHalfLength"]], r[col["BellyHalfWidth"]], r[col["BellyDepth"]] = ("%g" % c[k] for k in ("half_length", "half_width", "depth"))
        r[col["CutLine"]] = "(%s)" % ",".join("(X=%g,Y=%g)" % tuple(p) for p in sorted(b["belly_line"]))
        print(r[0], r[col["BellyAt"]], r[col["BellyHalfLength"]], r[col["BellyHalfWidth"]])
with io.open(TABLE, "w", encoding="utf-8", newline="") as f:
    csv.writer(f, lineterminator="\n").writerows(rows)
