"""G-171: Content/Data/DT_GuardWays.csv from what Tools/UE5/probe_guard_ways_g171.py measured. Plain Python, no Unreal.

  python Tools/UE5/plan_guard_ways_g171.py <ways.json> Content/Data/DT_GuardWays.csv [Content/Data/DT_GuardPosts.csv]

1. For each work place: some spots around it to stand at, where a man has room. For each break: one spot.
2. The way from every spot to every other over the squares (not close to walls), its corners become places too.
3. Two places are joined when every square under the straight line between them is walkable, unless there is a way nearly as short already.
"""
import heapq
import json
import math
import sys

SRC, OUT = sys.argv[1], sys.argv[2]
D = json.load(open(SRC))
STEP, X0, Y0 = D["step"], D["x0"], D["y0"]
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
C = {(c[0], c[1]): (c[2], c[3], c[4]) for c in D["cells"]}      # height, open steps, room for 110 cm around

# name, middle, radius of the work place, how many spots, squares of room around a spot, height above or below the middle
AREAS = [("Farm", -6780, -11400, 2600, 7, 2, 700), ("Logging", -1500, -3000, 2600, 7, 2, 700), ("PierShore", -8700, -6900, 2300, 7, 2, 700),
         ("MineEntrance", -1800, 2400, 2600, 6, 1, 300)]     # a ramp, 5 m wide: not the slopes above it
BREAKS = [("Crossing", -2600, -5200), ("RoadSouth", -1800, -8400), ("RoadWest", -4200, -6400), ("StationHead", -1800, 800), ("BridgeRoad", 1200, -13600), ("FarmRoad", -4400, -9600)]

pos = lambda c: (X0 + c[0] * STEP, Y0 + c[1] * STEP)
cell = lambda x, y: (round((x - X0) / STEP), round((y - Y0) / STEP))
dist = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1]) * STEP


def step_open(a, b):
    """One square on, and it can be walked both ways"""
    d = DIRS.index((b[0] - a[0], b[1] - a[1]))
    return a in C and b in C and C[a][1] >> d & 1 and C[b][1] >> (d + 4) % 8 & 1


# how much room: squares to the next one without any
room = {}
todo = [(0, c) for c in C if not C[c][2] or C[c][1] != 255]
heapq.heapify(todo)
while todo:
    r, c = heapq.heappop(todo)
    if c in room:
        continue
    room[c] = r
    for dx, dy in DIRS:
        n = (c[0] + dx, c[1] + dy)
        if n in C and n not in room:
            heapq.heappush(todo, (r + math.hypot(dx, dy), n))


def nearest(x, y, least_room, far=1500):
    m = cell(x, y)
    best = [(dist(m, c), c) for c in C if room[c] >= least_room and dist(m, c) < far]
    return min(best)[1] if best else None


def straight(a, b):
    """All the squares under the line, and the ones beside it"""
    n = max(abs(a[0] - b[0]), abs(a[1] - b[1]))
    last = a
    for i in range(1, n + 1):
        c = (round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n))
        if c != last and (not step_open(last, c) or not C[c][2]):
            return False
        last = c
    return True


def way(a, goals, first=False):
    """Shortest ways from a to all goals (or to the first one only); squares near a wall cost more"""
    cost, before, todo, left = {a: 0.0}, {}, [(0.0, a)], set(goals)
    while todo and left:
        k, c = heapq.heappop(todo)
        if k > cost[c]:
            continue
        if first and c in left:
            goals = [c]
            break
        left.discard(c)
        for dx, dy in DIRS:
            n = (c[0] + dx, c[1] + dy)
            if n in C and step_open(c, n):
                by = k + math.hypot(dx, dy) * (1.0 + (3.0 if room[n] < 1 else 0.8 if room[n] < 2 else 0.0))
                if by < cost.get(n, 1e9):
                    cost[n], before[n] = by, c
                    heapq.heappush(todo, (by, n))
    out = {}
    for g in goals:
        if g in cost:
            p = [g]
            while p[-1] != a:
                p.append(before[p[-1]])
            out[g] = p[::-1]
    return out


def corners(path):
    out, i = [path[0]], 0
    while i < len(path) - 1:
        j = len(path) - 1
        while j > i + 1 and not straight(path[i], path[j]):
            j -= 1
        out.append(path[j])
        i = j
    return out


places, breaks, areas = [], [], []                       # squares; squares; (name, middle, radius)
for name, x, y, radius, many, least, height in AREAS:
    m = nearest(x, y, 0)
    if m is None:
        print("AREA", name, "has no ground near its middle")
        continue
    inside = [c for c in C if dist(c, m) < radius - 200 and room[c] >= least and abs(C[c][0] - C[m][0]) < height]
    picked = []
    while inside and len(picked) < many:                 # each one as far as possible from those before
        best = max(inside, key=lambda c: min([dist(c, p) for p in picked] or [-dist(c, m)]))
        if picked and min(dist(best, p) for p in picked) < 500:
            break
        picked.append(best)
    print("AREA %-13s middle %s z %d, %d spots of %d squares" % (name, pos(m), C[m][0], len(picked), len(inside)))
    areas.append((name, m, radius))
    places += [p for p in picked if p not in places]
for name, x, y in BREAKS:
    b = nearest(x, y, 1.5)
    print("BREAK %-12s %s" % (name, pos(b) if b else "NO GROUND"))
    if b and b not in places:
        places.append(b)
    if b:
        breaks.append(b)

# drop what cannot be reached from the first break
reach = way(breaks[0], places)
for p in [p for p in places if p not in reach]:
    print("NOT REACHED", pos(p))
places = [p for p in places if p in reach]
breaks = [b for b in breaks if b in reach]
named = len(places)
for i, a in enumerate(list(places)):
    for p in way(a, places[i + 1:named]).values():
        for c in corners(p)[1:-1]:
            if min(dist(c, q) for q in places) > 250:
                places.append(c)

# the ways, short ones first
pairs = sorted((dist(a, b), i, j) for i, a in enumerate(places) for j, b in enumerate(places) if i < j)
links = {i: {} for i in range(len(places))}


def around(i, j, most):
    cost, todo = {i: 0.0}, [(0.0, i)]
    while todo:
        k, a = heapq.heappop(todo)
        if a == j:
            return True
        if k > cost[a]:
            continue
        for b, l in links[a].items():
            if k + l <= most and k + l < cost.get(b, 1e9):
                cost[b] = k + l
                heapq.heappush(todo, (k + l, b))
    return False


for d, i, j in pairs:
    if d < 4500 and not around(i, j, d * 1.08) and straight(places[i], places[j]) and straight(places[j], places[i]):
        links[i][j] = links[j][i] = d

def piece(i):
    seen, todo = {i}, [i]
    while todo:
        for b in links[todo.pop()]:
            if b not in seen:
                seen.add(b)
                todo.append(b)
    return seen


# whatever still hangs in pieces is joined by the corners of its shortest way to the rest
seen = piece(0)
for i in range(len(places)):
    if i not in seen:
        for p in way(places[i], [places[k] for k in seen], True).values():
            turns = corners(p)
            for a, b in zip(turns, turns[1:]):
                for c in (a, b):
                    if c not in places:
                        places.append(c)
                        links[len(places) - 1] = {}
                j, k = places.index(a), places.index(b)
                links[j][k] = links[k][j] = dist(a, b)
        seen = piece(0)
print("%d places, %d ways, %d in one piece, longest way %d cm" % (len(places), sum(map(len, links.values())) // 2, len(seen), max([l for v in links.values() for l in v.values()] or [0])))
for i in range(len(places)):
    if i not in seen:
        print("CUT OFF", pos(places[i]), "a break" if places[i] in breaks else "")

name_of = lambda i: "P%02d" % i
with open(OUT, "w", newline="\r\n", encoding="utf-8") as f:
    f.write("---,Location,Ways,bBreak,Radius\n")
    for n, m, r in areas:
        f.write('%s,"(X=%d,Y=%d,Z=%d)",(),False,%d\n' % (n, *pos(m), C[m][0], r))
    for i, c in enumerate(places):
        if i in seen:
            f.write('%s,"(X=%d,Y=%d,Z=%d)",%s,%s,0\n' % (name_of(i), *pos(c), C[c][0],
                '"(' + ",".join('""%s""' % name_of(j) for j in sorted(links[i]) if j > i) + ')"' if any(j > i for j in links[i]) else "()", c in breaks))
print("written", OUT)
for n, m, r in areas:                                    # does every work place have a break far enough away?
    b = [b for b in breaks if dist(b, m) - 0 >= 3500 and places.index(b) in seen]
    print("%-13s breaks at least 35 m from its middle: %s" % (n, [pos(x) for x in b]))

# G-337: who looks after what, Content/Data/DT_GuardPosts.csv (third argument). A point is (x, y): the nearest square with room for him is taken.
# "around <work place>" = the spots of that work place, once around it. The evening's way ends where he stays until the night begins.
if len(sys.argv) > 3:
    SPOTS = {n: [p for p in places[:named] if dist(p, m) < r and p not in breaks] for n, m, r in areas}

    def around_it(name):
        m = next(m for n, m, r in areas if n == name)
        far = [p for p in SPOTS[name] if dist(p, m) > 600]
        return sorted(far, key=lambda p: math.atan2(p[1] - m[1], p[0] - m[0]))

    BEATS = [
        # name, work places, day, evening, night, break, visit, break seconds
        ("Farm", ["Farm"], ["Farm", (-4700, -9700)], [(-7400, -12000), (-5000, -10300), (-2000, -8600), (0, -12000), (1200, -13600)],
         ["Farm", (-3700, -8900), (-1800, -8400)], (-3700, -9900)),
        ("Pier", ["PierShore"], ["PierShore", (-6300, -6100)], [(-9300, -6200), (-7000, -6000), (-4200, -6400)],
         ["PierShore", (-5500, -7700), (-4200, -6400)], (-5000, -7200)),
        ("Works", ["Logging", "MineEntrance"], ["Logging", (-1800, 300), (-1800, 1500), (-1900, 100), (-2600, -5200)], [(-1800, 900), (-1700, -3000), (-2600, -5200)],
         ["Logging", (-1800, 300), (-1800, 2400), (-1900, 100), (-2600, -5200)], (-1900, -200)),
    ]

    def points(todo):
        out = []
        for p in todo:
            for c in around_it(p) if isinstance(p, str) else [nearest(p[0], p[1], 1.0) or nearest(p[0], p[1], 0.0)]:
                if c and c in reach_all and (not out or dist(out[-1], c) > 250):
                    out.append(c)
                elif c not in reach_all:
                    print("  NOT REACHED", p, c and pos(c))
        return out

    spot = lambda c: "(X=%d,Y=%d,Z=%d)" % (*pos(c), C[c][0])
    some = [nearest(p[0], p[1], 1.0) or nearest(p[0], p[1], 0.0) for b in BEATS for t in (*b[2:5], [b[5]]) for p in t if not isinstance(p, str)]
    reach_all = set(way(breaks[0], [c for c in some if c])) | set(places) | {breaks[0]}
    with open(sys.argv[3], "w", newline="\r\n", encoding="utf-8") as f:
        f.write("---,Areas,Day,Evening,Night,Break,VisitSeconds,BreakSeconds\n")
        for name, works, day, evening, night, rest in BEATS:
            rows = [points(t) for t in (day, evening, night)]
            for what, r in zip(("day", "evening", "night"), rows):
                closed = r + r[:1] if what != "evening" else r
                print("BEAT %-6s %-8s %2d points, %4.0f m" % (name, what, len(r), sum(dist(a, b) for a, b in zip(closed, closed[1:])) / 100))
            f.write('%s,"(%s)",%s,"%s","(X=28,Y=42)","(X=22,Y=34)"\n' % (name, ",".join('""%s""' % w for w in works),
                    ",".join('"(' + ",".join(spot(c) for c in r) + ')"' for r in rows), spot(points([rest])[0])))
    print("written", sys.argv[3])
