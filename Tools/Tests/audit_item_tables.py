# Rocket Yard - F4-12, G-98: do the items of the code and the tables fit together? Plain Python, no Unreal.
#  1) Every item id that the code gives out is known: a quota resource, a thing of DT_TradeGoods, or on the list below.
#  2) Every kind of contraband that a prisoner can find has a price in DT_TradeGoods, and everything with a price can be found.
#  3) Each of those is worth more to at least one night boat (a BoatId of DT_NightBoats), each night boat has favourites.
#  4) Everything the black market sells has a row in DT_TradeGoods (its name and model in the window).
#  5) Every model in DT_TradeGoods is on disk.
# Run: python Tools/Tests/audit_item_tables.py
import csv
import glob
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(REPO, "Content", "Data")
SRC = os.path.join(REPO, "Source", "RocketYard")

# Tools, food and junk: nobody trades with them
NOT_TRADED = {
    "IronOre", "Iron", "MetalSupport", "Tallow", "FishMeat", "CookedFish", "OldBoot", "YellowBoot", "FakeContraband", "CaveDust",
    "HeliumCanister", "SF6Canister", "RubberChicken", "ToiletPlunger", "PrisonRadio", "Corn", "Crop", "Mackerel", "Snapper", "TestGold",
}
# Contraband of the labyrinth mine alone, which is not on the island's map: without a row a trader pays its BaseValue
OFF_THE_MAP = {"PirateCoin", "WardenMiniStatue"}
# In DT_BlackMarket, but the window has not offered it for long: a thing without a row in DT_TradeGoods is left out
NOT_ON_THE_COUNTER = {"OxygenTank"}


def rows(name):
    with open(os.path.join(DATA, name + ".csv"), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def ids(name, column, keep=lambda r: True):
    return {r[column].strip() for r in rows(name) if keep(r) and r[column].strip() not in ("", "None")}


def is_contraband(row):
    return row["Category"].strip() == "Contraband"


def scan_code():
    """(all item ids that the code writes into an item, those among them that it calls contraband)"""
    every, contraband = set(), set()
    for path in glob.glob(os.path.join(SRC, "**", "*.cpp"), recursive=True):
        if "RYTestLibrary" in path:
            continue
        with open(path, encoding="utf-8", errors="ignore") as f:
            lines = f.read().split("\n")
        for i, line in enumerate(lines):
            m = re.match(r"\s*(\w+)\.ItemId\s*=\s*(.*)", line)
            if not m:
                continue
            found = set(re.findall(r'TEXT\("(\w+)"\)', m.group(2)))
            every |= found
            # the category of the same item: a few lines below, else the last one above it in the same function
            category = re.compile(r"\s*%s\.Category\s*=\s*(.*)" % m.group(1))
            top = max([j for j in range(i) if lines[j].startswith("}")] + [0])
            below = [c.group(1) for c in map(category.match, lines[i + 1:i + 5]) if c]
            above = [c.group(1) for c in map(category.match, lines[top:i]) if c]
            if "EItemCategory::Contraband" in (below[:1] or above[-1:] or [""])[0]:
                contraband |= found
    return every, contraband


def main():
    fails = []

    def check(name, wrong, detail=""):
        print("%s  %s%s" % ("FAIL" if wrong else "PASS", name, ": %s" % sorted(wrong) if wrong else detail))
        if wrong:
            fails.append(name)

    goods = {r["---"]: r for r in rows("DT_TradeGoods")}
    value = {i: int(r["Value"]) for i, r in goods.items()}
    priced = {i for i, v in value.items() if v > 0}
    buyers = {i: {b: int(p) for b, p in re.findall(r"\((\w+),\s*(\d+)\)", r["BuyerPrices"])} for i, r in goods.items()}
    models = {i: re.findall(r"/Game/([\w/]+)", r["Models"]) for i, r in goods.items()}
    boats = ids("DT_NightBoats", "BoatId")
    for_sale = ids("DT_BlackMarket", "ItemId") | ids("DT_RocketParts", "PartId")

    code, code_contraband = scan_code()
    found = code_contraband | ids("DT_CaveLuck", "ItemId", is_contraband) | ids("DT_WorkDrops", "ItemId", is_contraband) \
        | ids("DT_LabyrinthLoot", "ItemId", lambda r: r["LootKind"].strip() == "Contraband")
    likes = {b: sorted(i for i in priced if b in buyers[i]) for b in sorted(boats)}

    print("Items in the code: %d; contraband that can be found: %s" % (len(code), sorted(found)))
    check("every item of the code is known", code - ids("DT_DailyQuotas", "ResourceId") - for_sale - set(goods) - NOT_TRADED)
    check("all contraband has a price in DT_TradeGoods", found - priced - OFF_THE_MAP, " (not on the map, sold at its BaseValue: %s)" % sorted(found & OFF_THE_MAP))
    check("everything with a price can be found", priced - found)
    check("every buyer is a BoatId of DT_NightBoats", {b for p in buyers.values() for b in p} - boats)
    check("a buyer on the list pays more than the plain value", {"%s for %s" % (b, i) for i in priced for b, p in buyers[i].items() if p <= value[i]})
    check("some night boat pays more for each of them", {i for i in priced if not buyers[i]})
    check("every night boat has at least three favourites", {b for b in likes if len(likes[b]) < 3}, " (%s)" % ", ".join("%s %d" % (b, len(l)) for b, l in likes.items()))
    check("everything the black market sells has a row in DT_TradeGoods", for_sale - set(goods) - NOT_ON_THE_COUNTER, " (left out of the window: %s)" % sorted(for_sale - set(goods)))
    check("every thing has a model", {i for i in models if not models[i]})
    check("every model is on disk", {m for l in models.values() for m in l if not os.path.exists(os.path.join(REPO, "Content", m + ".uasset"))})

    print("AUDIT %s" % ("FAIL (%d)" % len(fails) if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
