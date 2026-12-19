"""
Shared parts of the mine and rocket silo models (G-37). Parts, bake and export come from build_roadside_g36_common.py,
only the folders differ: SourceArt/Art/MainIsland/Mine (FBX, boxes_g37.json) and its Textures.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402,F401
import bpy  # noqa: E402
import build_roadside_g36_common as road  # noqa: E402
import dorm_detail_kit as kit  # noqa: E402
from build_roadside_g36_common import PI, Paint, Parts, quad, text_png, tint  # noqa: E402,F401
from dorm_detail_kit import lin, shoot, style  # noqa: E402,F401
from mathutils import Euler, Matrix, Vector  # noqa: E402,F401

OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "MainIsland", "Mine")
TEX = os.path.join(OUT, "Textures")
WORK = os.environ.get("DORM_PREVIEW") or os.path.join(kit.ROOT, "Saved", "MinePreview")
road.OUT, road.TEX, road.WORK = OUT, TEX, WORK
kit.OUT, kit.TEX, kit.PREVIEW = WORK, TEX, WORK
for d in (OUT, TEX, WORK):
    os.makedirs(d, exist_ok=True)

# old mine timber: dark, damp, greyed; the iron is brown with rust
style("mine_wood", like="wood_weathered", a="#7E6448", b="#523F2D", under="#A88A63", wear=0.6, rough=0.88, dust=0.35, grime=0.7)
style("mine_wood_dark", like="wood_dark", a="#624933", b="#3C2D20", under="#93744F", wear=0.5, rough=0.88, dust=0.3, grime=0.7)
style("mine_cut", like="wood_pale", a="#A98A5E", b="#7C6040", under="#C9AB7C", wear=0.4, rough=0.86, grime=0.6)
style("mine_iron", like="steel_rusty", a="#544137", b="#6E452B", rust=0.72, dust=0.25, edge=0.006)
style("mine_iron_dark", like="steel_rusty", a="#3B3430", b="#4E3527", rust=0.5, dust=0.2, edge=0.006)
style("rail_worn", like="steel", a="#8A8885", b="#6E6760", rough=0.36, rust=0.45, metal=0.85, dust=0.1)


def boxes(name):
    """Collision boxes written by Parts.solid()/export(), kept apart from the roadside file"""
    return json.load(open(os.path.join(OUT, name))) if os.path.exists(os.path.join(OUT, name)) else {}


def write_boxes(parts):
    p = os.path.join(OUT, "boxes_g37.json")
    d = boxes("boxes_g37.json")
    d.update(parts.boxes)
    json.dump(d, open(p, "w"), indent=0)
    old = os.path.join(OUT, "boxes_g36.json")                                      # the shared export() writes this name
    if os.path.exists(old):
        os.remove(old)


def rnd(*k):
    """A steady random number 0..1 from any numbers"""
    x = math.sin(sum((i + 1) * 12.9898 * float(v) for i, v in enumerate(k)) + 4.137) * 43758.5453
    return x - math.floor(x)
