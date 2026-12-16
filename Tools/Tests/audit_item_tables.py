# Rocket Yard - F4-12 ItemId <-> DataTable / Boat Alias audit script.
# Scans every ItemId assigned in Source/RocketYard/**/*.cpp and verifies that:
#  1) Every contraband item has a direct or aliased buyer in DT_NightBoats.csv (or is a BlackMarket / RocketPart item).
#  2) Every boat item in DT_NightBoats.csv has at least one direct or aliased source in Source/.
# Run: python Tools/Tests/audit_item_tables.py

import csv, glob, os, re, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.path.join(REPO, "Content", "Data")
SRC_DIR = os.path.join(REPO, "Source", "RocketYard")

def read_csv_ids(filename, col):
    ids = set()
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        return ids
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            val = (row.get(col) or "").strip()
            if val:
                ids.add(val)
    return ids

def read_boat_items():
    items = set()
    path = os.path.join(DATA_DIR, "DT_NightBoats.csv")
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            raw = row.get("ItemBuyPrices") or ""
            for m in re.finditer(r"\(([A-Za-z0-9_]+),\s*\d+\)", raw):
                items.add(m.group(1))
    return items

def read_boat_aliases():
    aliases = {}
    path = os.path.join(SRC_DIR, "AI_And_Events", "PirateBoatBase.cpp")
    text = open(path, encoding="utf-8", errors="ignore").read()
    for m in re.finditer(r'FName\(TEXT\("([A-Za-z0-9_]+)"\)\)\s*,\s*FName\(TEXT\("([A-Za-z0-9_]+)"\)\)', text):
        aliases[m.group(1)] = m.group(2)
    return aliases

def scan_source_item_ids():
    ids = set()
    pattern = re.compile(r'\.ItemId\s*=\s*FName\(TEXT\("([A-Za-z0-9_]+)"\)\)')
    for path in glob.glob(os.path.join(SRC_DIR, "**", "*.cpp"), recursive=True):
        if "RYTestLibrary" in path:
            continue
        text = open(path, encoding="utf-8", errors="ignore").read()
        for m in pattern.finditer(text):
            ids.add(m.group(1))
    return ids

def main():
    quota_ids = read_csv_ids("DT_DailyQuotas.csv", "ResourceId")
    bm_ids = read_csv_ids("DT_BlackMarket.csv", "ItemId")
    rocket_ids = read_csv_ids("DT_RocketParts.csv", "PartId")
    boat_items = read_boat_items()
    aliases = read_boat_aliases()
    src_ids = scan_source_item_ids()

    # Known non-boat utility/material/food/flavor items crafted or consumed in-game
    known_non_boat = {
        "IronOre", "Iron", "MetalSupport", "Tallow", "FishMeat", "CookedFish", "StuffedFish",
        "OldBoot", "YellowBoot", "FakeContraband", "FoolsDiamond", "CaveDust", "HeliumCanister",
        "SF6Canister", "RubberChicken", "ToiletPlunger", "PrisonRadio",
        "Corn", "Crop", "Mackerel", "Snapper", "TestGold",
    }
    known_all = quota_ids | bm_ids | rocket_ids | boat_items | set(aliases.keys()) | known_non_boat

    missing_in_tables = sorted(src_ids - known_all)

    # Every boat headline item must have at least one source in code (direct or via alias)
    aliased_targets = set(aliases.values())
    orphan_boat_items = sorted(b for b in boat_items if (b not in src_ids and b not in aliased_targets))

    print("Source ItemIds:", len(src_ids))
    print("Boat items:", sorted(boat_items))
    print("Boat aliases:", aliases)
    print("Missing in tables:", missing_in_tables)
    print("Orphan boat items (no source):", orphan_boat_items)

    if missing_in_tables or orphan_boat_items:
        print("AUDIT FAIL")
        return 1
    print("AUDIT PASS")
    return 0

if __name__ == "__main__":
    sys.exit(main())
