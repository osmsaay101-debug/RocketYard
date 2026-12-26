"""G-171: which ground of the main island a guard can walk on. Changes nothing.

A flood from the road guard's post over a 1 m grid, step by step like he walks: floor under the next square (at most 52 degrees, no jump), and
his body swept there from knee height up. Writes the squares and the open steps between them as JSON; Tools/UE5/plan_guard_ways_g171.py
makes the places and ways of DT_GuardWays from that.

  ... -run=pythonscript -script="Tools/UE5/probe_guard_ways_g171.py <out.json>"
"""
import json
import sys
import time
import unreal

OUT = sys.argv[1]
STEP, X0, Y0, NX, NY = 100, -12000, -16500, 174, 202
STARTS = [(-1800, -6800), (-1800, -8400), (-4200, -6400), (-1800, -3800)]  # his post and his round, on the road
RADIUS, HALF, LIFT = 42.0, 62.0, 112.0          # the body from 50 cm (he steps over 55) to his head
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
unreal.AutomationLibrary.finish_loading_before_screenshot()     # the meshes have no collision before they are compiled
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
say = lambda m: unreal.log_warning("VV " + m)
V, SL, NONE = unreal.Vector, unreal.SystemLibrary, unreal.DrawDebugTrace.NONE
people = [a for a in actors if isinstance(a, unreal.Character)]


def floor(x, y, z, up, down):
    r = SL.line_trace_single_by_profile(world, V(x, y, z + up), V(x, y, z - down), "Pawn", False, people, NONE, True)
    if not r:
        return None
    t = r.to_tuple()
    return (t[4].z, t[6].z, t[9].get_actor_label() if t[9] else "?") if t[0] and not t[1] else None


def blocked(a, b, radius=RADIUS):
    return SL.capsule_trace_single_by_profile(world, V(a[0], a[1], a[2] + LIFT), V(b[0], b[1], b[2] + LIFT), radius, HALF, "Pawn", False, people, NONE, True) is not None


t0 = time.time()
at = lambda c: (X0 + c[0] * STEP, Y0 + c[1] * STEP)
f = None
for sx, sy in STARTS:
    first = (round((sx - X0) / STEP), round((sy - Y0) / STEP))
    f = floor(at(first)[0], at(first)[1], 600, 250, 500)
    say("start %s floor %s" % (at(first), f))
    if f:
        break
    for up in (5000, 1500, 900, 700, 550):                      # what is there, from above
        r = SL.line_trace_single(world, V(sx, sy, up), V(sx, sy, -300), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], NONE, False)
        say("  down from %d: %s" % (up, "nothing" if not r else "z %.0f %s" % (r.to_tuple()[4].z, r.to_tuple()[9])))
if not f:
    raise SystemExit("no ground at the start")
Z, OPEN, NAME, todo = {first: f[0]}, {}, {first: f[2]}, [first]
while todo:
    c = todo.pop()
    x, y = at(c)
    z, bits = Z[c], 0
    for d, (dx, dy) in enumerate(DIRS):
        n = (c[0] + dx, c[1] + dy)
        if not (0 <= n[0] < NX and 0 <= n[1] < NY):
            continue
        nx, ny = at(n)
        far = STEP * (dx * dx + dy * dy) ** 0.5
        g = floor(nx, ny, z, 58 + far * 1.0, 58 + far * 1.0)
        if g is None or g[1] < 0.62 or g[0] < 30.0:       # too steep, or on the sea bed
            continue
        if abs(g[0] - z) > 55.0:                          # a slope, or a wall between the two?
            m = floor((x + nx) / 2, (y + ny) / 2, (z + g[0]) / 2, 90, 90)
            if m is None or abs(m[0] - (z + g[0]) / 2) > 40.0:
                continue
        if n in Z and abs(Z[n] - g[0]) > 60.0:            # another floor over or under the one already known
            continue
        if blocked((x, y, z), (nx, ny, g[0])):
            continue
        bits |= 1 << d
        if n not in Z:
            Z[n], NAME[n] = g[0], g[2]
            todo.append(n)
    OPEN[c] = bits
say("squares %d in %.0f s" % (len(Z), time.time() - t0))
cells = []
for c, z in Z.items():
    x, y = at(c)
    cells.append([c[0], c[1], round(z), OPEN.get(c, 0), 0 if blocked((x, y, z), (x, y, z + 1), 110.0) else 1])
things = {"trees": [], "plots": [], "other": []}
for a in actors:
    n, p = a.get_class().get_name(), a.get_actor_location()
    if n == "ChoppableTree":
        things["trees"].append([round(p.x), round(p.y), round(p.z)])
    elif n == "DenseCornfieldManager":
        o, e = a.get_actor_bounds(False)
        things["plots"].append([round(o.x), round(o.y), round(e.x), round(e.y)])
    elif n == "StaticMeshActor" and a.static_mesh_component.static_mesh and any(k in a.get_actor_label() for k in ("Pier", "Shack", "Hut", "Camp", "Farm", "Gate", "Portal", "Road")):
        o, e = a.get_actor_bounds(True)
        things["other"].append([a.get_actor_label(), round(o.x), round(o.y), round(o.z), round(e.x), round(e.y), round(e.z)])
json.dump({"step": STEP, "x0": X0, "y0": Y0, "nx": NX, "ny": NY, "cells": cells, "things": things}, open(OUT, "w"))
for name, x, y in (("farm", -6780, -11800), ("logging", -1500, -3000), ("pier shore", -8600, -7000), ("mine entrance", -1800, 2700), ("crossing", -2600, -5200),
                   ("bridge check", 3730, -14345), ("road south", -1800, -8400), ("road west", -4200, -6400), ("farm rack", -4387, -9536), ("fish rack", -9400, -6330)):
    c = (round((x - X0) / STEP), round((y - Y0) / STEP))
    near = [(abs(n[0] - c[0]) + abs(n[1] - c[1]), n) for n in Z if abs(n[0] - c[0]) < 8 and abs(n[1] - c[1]) < 8]
    say("%s: %s" % (name, "square %s, floor %.0f on %s" % (at(min(near)[1]), Z[min(near)[1]], NAME[min(near)[1]]) if near else "NOT REACHED"))
say("written %s after %.0f s" % (OUT, time.time() - t0))
