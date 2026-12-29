# G-172: what a normal player earns, what the escape costs and how long that takes. Plain Python, no Unreal.
#   python Tools/Tests/economy_g172.py                 the tables of this work tree
#   python Tools/Tests/economy_g172.py --data DIR      other CSVs (without DT_Economy.csv: the rules from before G-172)
#   python Tools/Tests/economy_g172.py --set DaySeconds=1200 PartsPerNight=4   tries other numbers of DT_Economy
#   python Tools/Tests/economy_g172.py --check         also ends with code 1 when a goal is missed
# The numbers of the game come from Content/Data/*.csv. The seconds per action (TIMES) are ESTIMATES made from the code (swing, stamina,
# walking pace, distances), not measured with players: compare team sizes and jobs with them, do not read them as a promise.
import csv
import functools
import math
import os
import random
import re
import sys

once = functools.lru_cache(maxsize=None)  # nothing here changes while the script runs
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARGS = sys.argv[1:]
DATA = ARGS[ARGS.index("--data") + 1] if "--data" in ARGS else os.path.join(ROOT, "Content", "Data")
TEAMS = (1, 2, 3, 4, 5, 6, 7, 8)
SHOWN = (1, 2, 4, 6, 8)

# How a normal player spends his time (seconds)
TIMES = {
    "busy": 0.75,        # part of the day he really works; the rest goes into ways, guards, the bridge and nonsense
    "side_finds": 0.6,   # while he works for the quota he finds this part of what he finds when he looks for finds only
    "blow": 1.0,         # one axe blow in a row: stamina gives no more (7 of 100 per blow, 18 come back per second)
    "tree_rest": 6.5,    # the tree falls (1.9), he looks what was in it and goes to the next one
    "log": 5.0,          # one log to the quota box: pick up, tuktuk, 115 m
    "cob": 2.6,          # pull one cob and go to the next stalk
    "cob_way": 16.0,     # one basket to the tuktuk or the box, shared by the cobs in it
    "weed": 22.0,        # look for one plant between the rows and pull it
    "bite": 6.0, "fight": 10.5, "land": 4.6, "open": 7.0,  # one fish (G-177: 7 + 15 + 5 before, a catch 28 % faster); opening it is an
                                                           # average: only the heavy ones are opened
    "mine_solo": 17 * 60.0,  # all of the mine's soil alone (about 900 blows), and what comes out of it carried to the cart
    "stone": 9.0,        # one stone of the quota
    "assembly": 80.0,    # fit one rocket part; one after the other, there is one bench
    "launch": 240.0,     # chairs in, everybody seated, count down
    "rounds": 2.0,       # so often a day he brings a full bag over the bridge
    "crossing": 150.0,   # morning: from the cell to the silo
}
# G-227: stones with a find in one day's mine by players, the mean of 48 mines (test RocketYard.MinePlan prints it): silver, gold, diamond, emerald
MINE_BEDS = {1: (7.0, 4.9, 1.3, 1.4), 2: (7.9, 5.4, 1.4, 1.2), 3: (8.8, 6.0, 1.6, 1.1), 4: (10.1, 7.4, 1.8, 1.5), 6: (12.0, 8.6, 1.8, 1.3), 8: (13.6, 10.4, 2.0, 1.5)}
PEELED = 0.85      # G-228: not every crystal comes out whole
HAGGLE = 1.02      # he asks for a little more and now and then he gets it
LOST = 0.10        # taken by guards, X-ray and the mole
POCKET = {1: 0.15, 2: 0.30}  # this part of his finds he keeps for himself (0.35 in a bigger team), the rest goes into the vault
CASINO_NIGHT = 40  # what a night on the casino ship costs him


def table(name):
    path = os.path.join(DATA, name + ".csv")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return {r[0]: dict(zip(rows[0][1:], r[1:])) for r in rows[1:] if r}


def numbers(text):
    return [float(x) for x in text.strip("()\" ").split(",") if x.strip()]


def half_up(x):
    return math.floor(x + 0.5)  # as FMath::RoundToInt


GOODS, UPGRADES, PARTS = table("DT_TradeGoods"), table("DT_ToolUpgrades"), table("DT_RocketParts")
SHOP, CANTEEN, QUOTAS = table("DT_BlackMarket"), table("DT_Canteen"), table("DT_DailyQuotas")
SEA, GEMS, LUCK = table("DT_SeaCatch"), table("DT_FishGems"), table("DT_CaveLuck")
CAVE, CAVE_DAYS, CAVE_TEAM, ODD = table("DT_DailyCave")["Default"], table("DT_CaveDays"), table("DT_CaveTeam"), table("DT_CaveOddities")
DAY_SCALE = table("DT_QuotaDayScaling")["Default"]
ECO = table("DT_Economy").get("Default")
OLD = ECO is None
if "--set" in ARGS and not OLD:
    ECO.update(a.split("=", 1) for a in ARGS[ARGS.index("--set") + 1:] if "=" in a)
if OLD:  # what stood in the code before G-172
    ECO = dict(DaySeconds=720, EveningSeconds=60, NightSeconds=420, PriceStep=1, QuotaGoodPay=0, QuotaNightPay=150, StagesFirstNight=0, StagesMoreEachNight=0,
               WeedPlants=42, WeedRegrowSeconds=85, WeedPurpleShare=0.30, WeedGoldShare=0.15, CaveStoneCoins=12,
               TeamFactors="(%s)" % ",".join(str(0.5 if n == 1 else 0.35 + 0.15 * n) for n in TEAMS))
# G-204: 1 + 0.65 x (prisoners - 1); a table from before has one number for each size
FACTOR = {n: 1 + float(ECO["MorePerPrisoner"]) * (n - 1) for n in TEAMS} if "MorePerPrisoner" in ECO else dict(zip(TEAMS, numbers(ECO["TeamFactors"])))
QUOTA_FACTOR = dict(zip(TEAMS, numbers(DAY_SCALE["TeamFactors"])))  # G-289
TOP = len(UPGRADES)  # the best level of a tool: 4 since G-203
DAY, EVENING, NIGHT = (float(ECO[k]) for k in ("DaySeconds", "EveningSeconds", "NightSeconds"))
CYCLE = DAY + EVENING + NIGHT
TRADERS = {k: float(r["SpawnWeight"]) for k, r in table("DT_NightBoats").items() if float(r["SpawnWeight"]) > 0}
with open(os.path.join(ROOT, "Source", "RocketYard", "Core", "GM_PrisonIsland.h"), encoding="utf-8-sig") as header:
    WEIGHTS = dict(re.findall(r"float (\w+SpawnWeight) = ([\d.]+)f;", header.read()))
CASINO_WEIGHT = float(WEIGHTS["CasinoSpawnWeight"])


@once
def price(item, buyers):
    """The best price tonight, without haggling"""
    row = GOODS[item]
    value = float(row["Value"])
    special = {}
    for pair in row["BuyerPrices"].replace("(", "").split(")"):
        bits = [b for b in pair.split(",") if b.strip()]
        if len(bits) == 2:
            special[bits[0].strip()] = float(bits[1])
    return max([special.get(b, value) for b in buyers] or [0.0])


@once
def usual_price(item):
    """The mean over the traders of an evening with one trader, and of one with two"""
    total = sum(TRADERS.values())
    one = sum(w * price(item, (b,)) for b, w in TRADERS.items()) / total
    two = sum(w * TRADERS[c] / (total - w) * price(item, (b, c)) for b, w in TRADERS.items() for c in TRADERS if c != b) / total
    return (one + two) / 2


def worth(finds):
    return sum(n * usual_price(i) for i, n in finds.items())


@once
def upgrade(level, column):
    return float(UPGRADES[sorted(UPGRADES)[level - 1]][column])


# ---------------------------------------------------------------------------------------------------------------------- the four jobs
@once
def wood(level):
    """Seconds per tree, finds per tree"""
    blows = math.ceil(8 / upgrade(level, "ChopPower") - 1e-6)
    return blows * TIMES["blow"] + TIMES["tree_rest"], {}  # G-211: only wood


@once
def weed():
    gold, purple = float(ECO["WeedGoldShare"]), float(ECO["WeedPurpleShare"])
    return TIMES["weed"], {"Weed_Gold": gold, "Weed_Purple": purple, "Weed_Green": 1 - gold - purple}


def weed_per_day():
    """As many plants as there are: those of the morning and those that grow again while somebody comes by"""
    return float(ECO["WeedPlants"]) * (1 + DAY * 0.85 / float(ECO["WeedRegrowSeconds"]))


@once
def gems_per_fish(kind):
    """FRYSeaCatch::RollGems, with the bell of RollKg"""
    row = SEA[kind]
    least, most, spread = float(row.get("LeastGems") or 0), float(row["MostGems"]), float(row.get("Spread") or 0.25)
    if least > 0:
        return (least + most) / 2
    mean, weight = 0.0, 0.0
    for i in range(-300, 301):
        x = i / 75.0
        w = math.exp(-x * x / 2)
        ratio = min(2.0, max(0.55, math.exp(x * spread)))
        chance = 1.0 if ratio > 1 else 0.0  # G-196
        mean += w * chance * min(most, 3 if ratio >= 1.6 else 2 if ratio >= 1.3 else 1)
        weight += w
    return mean / weight


@once
def fish(level):
    """Seconds per catch, finds per catch, quota pieces per catch"""
    rare = 0.10 + upgrade(level, "RareMore")
    junk = 0.20 * (1 - rare)
    share, quota, gems = {}, 0.0, 0.0
    for tier, part in (("Rare", rare), ("Common", 1 - rare - junk)):
        kinds = [k for k, r in SEA.items() if r["Tier"] == tier]
        total = sum(float(SEA[k]["Share"]) for k in kinds)
        for k in kinds:
            share[k] = part * float(SEA[k]["Share"]) / total
    for k, s in share.items():
        gems += s * gems_per_fish(k)
        quota += s * float(SEA[k]["QuotaValue"])
    all_gems = sum(float(r["Share"]) for r in GEMS.values())
    seconds = TIMES["bite"] + TIMES["fight"] / upgrade(level, "ReelPace") + TIMES["land"] + TIMES["open"]
    return seconds, {k: gems * float(r["Share"]) / all_gems for k, r in GEMS.items()}, quota


@once
def mine_row(n):
    return max((r for r in CAVE_TEAM.values() if int(r["Players"]) <= n), key=lambda r: int(r["Players"]))


@once
def mine_seconds(n):
    """All of the soil, in seconds of one prisoner"""
    part = {1: 0.7, 2: 0.8, 3: 0.92}                          # few prisoners leave the poor corners alone
    def soil(r):
        return float(r["LineLength"]) * float(r["SoilDepth"]) * part.get(int(r["Players"]), 0.96) / float(r["DigRadius"]) ** 2
    return TIMES["mine_solo"] * soil(mine_row(n)) / soil(mine_row(1))


@once
def mine(n):
    """What one day's mine holds: finds, coins the scale pays for odd things"""
    row = mine_row(n)
    players = int(row["Players"])
    finds = {LUCK[k]["ItemId"]: v for k, v in zip(("Silver", "Gold", "Diamond", "Emerald"), MINE_BEDS[players])}
    for k, r in LUCK.items():
        if r["bPeel"] == "True":
            finds[r["ItemId"]] *= PEELED
    finds[LUCK["Silver"]["ItemId"]] += 0.6                    # two old carts or chests
    odd = float(row["BuriedFinds"])
    usual = [float(r["Value"]) for k, r in ODD.items() if float(r["Value"]) > 0 and k != CAVE["LastPrize"]]
    return finds, odd * sum(usual) / len(usual), float(ODD[CAVE["LastPrize"]]["Value"])


# ---------------------------------------------------------------------------------------------------------------------- quota and costs
@once
def quota(n, day, level):
    days = numbers(DAY_SCALE["FirstDays"])
    more = days[day - 1] if day <= len(days) else min(float(DAY_SCALE["MaxMultiplier"]), days[-1] + (day - len(days)) * float(DAY_SCALE["LaterDayStep"]))
    tools = 1 + max(0, level + 1 - int(DAY_SCALE["ToolsFromLevel"])) * float(DAY_SCALE["ToolLevelStep"])
    return {r["ResourceId"]: max(1, half_up(float(r["BaseTargetAmount"]) * QUOTA_FACTOR[n] * more * tools)) for r in QUOTAS.values()}


@once
def quota_seconds(n, day, level):
    """Seconds of one prisoner for each of the four"""
    wanted = quota(n, day, level)
    basket = upgrade(level, "BasketCorn")
    seconds, _, pieces = fish(level)
    return {"Wood": wanted["Wood"] * (TIMES["log"] + wood(level)[0] / 3), "Stone": wanted["Stone"] * TIMES["stone"],
            "Hay": wanted["Hay"] * (TIMES["cob"] + TIMES["cob_way"] / basket), "Fish": wanted["Fish"] * (seconds - TIMES["open"]) / pieces}


@once
def rocket(n):
    step = max(1.0, float(ECO["PriceStep"]))
    part = [float(p["CoinCost"]) * (1.0 if OLD else FACTOR[n]) for p in sorted(PARTS.values(), key=lambda p: int(p["Number"]))]
    return [max(step, half_up(p / step) * step) for p in part]


@once
def wishes():
    """What he buys for himself, in this order (two tools he likes)"""
    p = [float(UPGRADES[k]["Price"]) for k in sorted(UPGRADES)]
    return [("tool", p[1]), ("tool", p[1]), ("bag", float(SHOP["XRayProofBag"]["CoinPrice"])), ("tool", p[2]), ("tool", p[2])] + [("tool", x) for x in p[3:4] * 2]


# ---------------------------------------------------------------------------------------------------------------------- one game
def boats(rng, day, last):
    """AGM_PrisonIsland::PickNightBoats (G-287). last: the night each boat came last"""
    first, every = int(ECO["FirstBoatNight"]), int(ECO["MarketEveryNights"])
    if day < first:
        return []
    market = (day - first) % every == 0
    pool = dict(TRADERS) if market else dict(TRADERS, Casino=CASINO_WEIGHT)
    got = ["Market"] if market else []
    while len(got) < 2:
        fresh = {k: w for k, w in pool.items() if last.get(k, 0) != day - 1 or day == 1} or pool
        weight = [w * (day - last.get(k, 0)) ** 2 for k, w in fresh.items()]
        pick = rng.choices(list(fresh), weight)[0]
        got.append(pick)
        pool.pop(pick)
        if pick == "Casino": pool.pop("Dancer", None)
        if pick == "Dancer": pool.pop("Casino", None)
    for k in got: last[k] = day
    return got


def carried(finds, n, slots, buyers):
    """G-305: a bag takes few pieces: the dearest go over the bridge, in so many rounds a day"""
    room, out = n * slots * TIMES["rounds"], {}
    for k in sorted(finds, key=lambda k: -price(k, buyers)):
        out[k] = min(finds[k], room)
        room -= out[k]
    return out


def play(n, rng, skill=1.0):
    parts, owned, vault, fitted = rocket(n), 0, 0.0, 0
    pocket, wish, tools = 0.0, list(wishes()), 0
    bag, bag_price = 1, [float(UPGRADES[k]["Price"]) for k in sorted(UPGRADES)]
    came, kept = {}, {}
    log = []
    for day in range(1, 40):
        level = 1 + (tools + 1) // 2  # two tools, one after the other
        # morning: the parts bought last night are fitted by one prisoner
        busy = DAY * TIMES["busy"] * skill
        fit = (owned - fitted) * TIMES["assembly"]
        if owned == len(parts):
            return ((day - 1) * CYCLE + TIMES["crossing"] + fit + TIMES["launch"]) / 60, log
        fitted = owned
        team = n * busy - fit
        need = quota_seconds(n, day, level)
        spent = min(team, sum(need.values()))
        filled = spent / sum(need.values())
        finds = {}
        def add(more, times):
            for k, v in more.items(): finds[k] = finds.get(k, 0) + v * times
        coins = 0.0
        # the mine holds so much a day; the quota's stone comes out on the way
        dug = min(1.0, (team - spent + need["Stone"] * filled) / mine_seconds(n) * (0.75 if n < 4 else 0.9))
        in_mine, odd, last = mine(n)
        add(in_mine, dug)
        coins += odd * dug + (last if dug >= 0.9 else 0) + quota(n, day, level)["Stone"] * filled * float(ECO["CaveStoneCoins"]) * float(CAVE["CartValueFactor"])
        left = max(0.0, team - spent - max(0.0, dug * mine_seconds(n) - need["Stone"] * filled))
        # the field: as many plants as there are
        seconds, found = weed()
        plants = min(weed_per_day(), left * 0.6 / seconds + need["Hay"] * filled * TIMES["side_finds"] / seconds)
        add(found, plants)
        left = max(0.0, left - max(0.0, plants * seconds - need["Hay"] * filled * TIMES["side_finds"]))
        # the rest of the day half in the wood, half at the sea; both give finds during the quota's work too
        seconds, found = wood(level)
        add(found, (left / 2 + need["Wood"] * filled * TIMES["side_finds"]) / seconds)
        seconds, found, _ = fish(level)
        add(found, (left / 2 + need["Fish"] * filled * TIMES["side_finds"]) / seconds)
        # evening and night
        pay = 4 * float(ECO["QuotaGoodPay"]) * filled + (float(ECO["QuotaNightPay"]) if filled >= 1 else 0)
        tonight = boats(rng, day, came)
        buyers = tuple(b for b in tonight if b in TRADERS)
        slots = int(upgrade(bag, "BagSlots"))
        for k, v in carried(finds, n, slots, tuple(TRADERS)).items(): kept[k] = kept.get(k, 0) + v  # they lie in his cell until a boat comes
        finds, kept = (kept, {}) if buyers else ({}, kept)
        sold = sum(v * price(k, buyers) for k, v in finds.items()) * HAGGLE * (1 - LOST)
        own = POCKET.get(n, 0.35)
        vault += coins + sold * (1 - own)
        pocket += pay + sold * own / n - 25 - (CASINO_NIGHT if "Casino" in tonight else 0)
        while bag < TOP and day > 1 and pocket >= bag_price[bag]:
            pocket -= bag_price[bag]
            bag += 1
        while wish and pocket >= wish[0][1]:
            kind, cost = wish.pop(0)
            pocket -= cost
            tools += 1 if kind == "tool" else 0
        if not wish:  # nothing left he wants: it goes into the vault too
            vault += max(0.0, pocket - 100) * n
            pocket = min(pocket, 100)
        if "Market" in tonight:
            stages = owned // 3 + 1 if OLD else int(float(ECO["StagesFirstNight"])) + (day - 1) * int(float(ECO["StagesMoreEachNight"]))
            seat = float(SHOP["RocketChair"]["CoinPrice"])
            top = min(len(parts), 3 * stages, owned + int(ECO["PartsPerNight"]))
            while owned < top and vault >= parts[owned] + (n * seat if owned == len(parts) - 1 else 0):
                vault -= parts[owned]
                owned += 1
        log.append(dict(day=day, team=n, level=level, quota=filled, quota_part=spent / team, dug=dug, coins=coins, sold=sold, pay=pay * n, vault=vault, owned=owned, boats=tonight))
    return 40 * CYCLE / 60, log


def first_upgrade(n):
    """Minute in which the first better tool can be paid: the quickest goods of the quota first, everybody at another one"""
    cost = float(UPGRADES[sorted(UPGRADES)[1]]["Price"])
    each = float(ECO["QuotaGoodPay"])
    if each <= 0:
        return (DAY + EVENING) / 60 + 3  # after the first sale at night
    need = sorted(quota_seconds(n, 1, 1).values())
    hands = [0.0] * n
    done = []
    for i, seconds in enumerate(need):
        k = max(1, n // 4)  # prisoners at one good
        hands.sort()
        end = hands[0] + seconds / k
        for j in range(min(k, n)): hands[j] = end
        done.append(end)
    done.sort()
    k = math.ceil(cost / each - 1e-6)
    return (done[k - 1] / 0.8 + 45) / 60 if k <= len(done) else (DAY + EVENING) / 60 + 3


# ---------------------------------------------------------------------------------------------------------------------- the report
def clock(minutes):
    return "%d:%02d" % (minutes // 60, minutes % 60)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    misses = []
    def goal(ok, text):
        if not ok: misses.append(text)
    print("Data: %s%s" % (DATA, "  (rules from before G-172)" if OLD else ""))
    print("Day %.0f + evening %.0f + night %.0f min = %.0f min" % (DAY / 60, EVENING / 60, NIGHT / 60, CYCLE / 60))

    print("\nIncome of one prisoner per hour of pure work, usual prices ($)")
    print("  %-34s %8s %8s %8s %12s" % ("", "level 1", "level 3", "level %d" % TOP, "finds/h (1)"))
    rate = {}
    for name, job in (("wood", wood), ("fish", lambda l: fish(l)[:2])):
        r = [(3600 / job(l)[0] * worth(job(l)[1]), 3600 / job(l)[0] * sum(job(l)[1].values())) for l in (1, 3, TOP)]
        rate[name] = r[0][0]
        print("  %-34s %8.0f %8.0f %8.0f %12.1f" % (name + " (endless)", r[0][0], r[1][0], r[2][0], r[0][1]))
    seconds, found = weed()
    per_day = weed_per_day()
    rate["field"] = 3600 * worth(found) * min(1 / seconds, per_day / (DAY * TIMES["busy"]))
    print("  %-34s %8.0f %35.1f" % ("field, one prisoner all day", rate["field"], 3600 * min(1 / seconds, per_day / (DAY * TIMES["busy"]))))
    print("  %-34s %8.0f per plant, %.0f plants a day, %.0f a day for the whole team" % ("", worth(found), per_day, per_day * worth(found)))
    print("  mine, the whole of it in one day:")
    for n in SHOWN:
        finds, odd, last = mine(n)
        whole = worth(finds) + odd + last
        rate["mine %d" % n] = whole / mine_seconds(n) * 3600
        print("    %d players: %5.0f finds + %4.0f odd things + %4.0f last prize = %5.0f in %3.0f min of one prisoner = %5.0f per hour" % (n, worth(finds), odd, last, whole, mine_seconds(n) / 60, rate["mine %d" % n]))

    print("\nEscape: 12 parts and one chair for everybody ($)")
    for n in SHOWN:
        cost = rocket(n)
        chairs = n * float(SHOP["RocketChair"]["CoinPrice"])
        print("  %d players: x%.2f  stages %s = %5.0f + chairs %4.0f = %5.0f, %5.0f each" % (n, 1.0 if OLD else FACTOR[n], "+".join("%.0f" % sum(cost[i:i + 3]) for i in range(0, 12, 3)), sum(cost), chairs, sum(cost) + chairs, (sum(cost) + chairs) / n))

    print("\nQuota of day 1, 2, 3, 5 and the part of the team's work it takes")
    for n in SHOWN:
        bits = []
        for d in (1, 2, 3, 5):
            q = quota(n, d, min(3, 1 + d // 2))
            bits.append("%s %2.0f%%" % ("/".join(str(v) for v in q.values()), 100 * sum(quota_seconds(n, d, min(3, 1 + d // 2)).values()) / (n * DAY * TIMES["busy"])))
        print("  %d players: %s" % (n, "  ".join(bits)))

    print("\nWhole game (3000 games each: other boats every time; slow = 25% less work, quick = 20% more)")
    print("  %-9s %8s %8s %8s %22s %10s %10s" % ("", "quick", "usual", "slow", "usual: 10%..90%", "1st tool", "launch day"))
    for n in SHOWN:
        out = {}
        for name, skill in (("quick", 1.2), ("usual", 1.0), ("slow", 0.75)):
            rng = random.Random(172)
            out[name] = sorted(play(n, rng, skill)[0] for _ in range(3000 if name == "usual" else 1000))
        u = out["usual"]
        mean = sum(u) / len(u)
        first = first_upgrade(n)
        print("  %d players %8s %8s %8s %22s %8.0f m %10.1f" % (n, clock(sum(out["quick"]) / 1000), clock(mean), clock(sum(out["slow"]) / 1000), clock(u[len(u) // 10]) + " .. " + clock(u[len(u) * 9 // 10]), first, mean * 60 / CYCLE + 1))
        goal(165 <= mean <= 225, "%d players: %s instead of about three hours" % (n, clock(mean)))
        goal(first <= 20, "%d players: first upgrade after %.0f min" % (n, first))
    jobs = [rate[k] for k in ("fish", "field", "mine 4")]  # G-211: the wood gives the quota only
    goal(max(jobs) <= 1.6 * min(jobs), "one job pays %.1f times as much as another" % (max(jobs) / min(jobs)))

    if "--days" in ARGS:
        for n in SHOWN:
            print("\n%d players, one game" % n)
            for d in play(n, random.Random(3))[1]:
                print("  day %(day)d level %(level)d quota %(quota).2f (%(quota_part).2f of the work) mine %(dug).2f coins %(coins)5.0f sold %(sold)5.0f pay %(pay)4.0f vault %(vault)5.0f parts %(owned)2d %(boats)s" % d)

    print("\n" + ("All goals met" if not misses else "Missed: " + "; ".join(misses)))
    return 1 if misses and "--check" in ARGS else 0


if __name__ == "__main__":
    sys.exit(main())
