"""
Build SM_Boat_Casino_Games.fbx in the EXACT local coordinate space of SM_Boat_Casino.fbx
(so placing it at the exact same Transform & 3.20x scale as Dorm_Boat_Casino_CoveN seats every
single game flush to the millimeter on the 6 casino tables + rear VIP cashier counter!):

  - Table 1 (Port Front, X=+1.30, Y=-0.52): Blackjack (21) — emerald felt, gold trim, card shoe, cards, chip stacks, tray
  - Table 2 (Port Mid,   X=+0.22, Y=-0.52): Roulette — detailed brass/mahogany roulette wheel, red/black/green pockets, turret, ball, betting mat & rake
  - Table 3 (Port Aft,   X=-0.48, Y=-0.52): Texas Hold'em Poker — oval emerald felt, brass cup holders, dealer button, community cards, 4 player hands & chips
  - Table 4 (Stbd Front, X=+1.30, Y=+0.52): 3 Vintage Slot Machines — crimson/brass cabinets, glowing 3-reel windows, pull levers, coin trays, jackpot domes
  - Table 5 (Stbd Mid,   X=+0.22, Y=+0.52): Craps / Barbut — mahogany bumper rails, felt layout, brass dice cup, stylized ivory/crimson dice, chips
  - Table 6 (Stbd Aft,   X=-0.48, Y=+0.52): Wheel of Fortune — tall ornate brass stand + 16-wedge colorful prize wheel, brass pegs, top pointer, prize chips
  - Rear Counter (X=-1.88, Y=0.00):         VIP Chip Cashier Cage & Bar — brass teller arch, cash register, gold coin/chip stacks, bottles
  - Ceiling (Z=1.42):                       3 Ornate Brass & Emerald Casino Lamp Chandeliers

Output:
  - SourceArt/Art/Ships/Boat_Casino/SM_Boat_Casino_Games.fbx
"""
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_FBX = os.path.join(_RY_ROOT, "SourceArt", r"Art\Ships\Boat_Casino\SM_Boat_Casino_Games.fbx")
Z_TABLE = 0.792   # Exact measured table-top surface in SM_Boat_Casino raw meters (at 3.2x -> 253.4cm)


def get_or_make_mat(name, color, metallic=0.0, roughness=0.5, em_color=None, em_str=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if em_color is not None and em_str > 0.0:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = em_color
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = em_str
    return m


def create_casino_materials():
    return {
        "felt":      get_or_make_mat("MI_Casino_EmeraldFelt", (0.03, 0.28, 0.12, 1.0), 0.0, 0.88),
        "wood":      get_or_make_mat("MI_Casino_Mahogany",    (0.22, 0.08, 0.04, 1.0), 0.0, 0.38),
        "brass":     get_or_make_mat("MI_Casino_Brass",       (0.82, 0.62, 0.20, 1.0), 0.92, 0.24),
        "chrome":    get_or_make_mat("MI_Casino_Chrome",      (0.90, 0.92, 0.96, 1.0), 1.0,  0.10),
        "iron":      get_or_make_mat("MI_Casino_DarkIron",    (0.06, 0.06, 0.07, 1.0), 0.80, 0.45),
        "crimson":   get_or_make_mat("MI_Casino_Crimson",     (0.62, 0.04, 0.06, 1.0), 0.05, 0.40),
        "ivory":     get_or_make_mat("MI_Casino_Ivory",       (0.95, 0.93, 0.86, 1.0), 0.0,  0.30),
        "chip_blue": get_or_make_mat("MI_Casino_ChipBlue",    (0.08, 0.26, 0.78, 1.0), 0.05, 0.35),
        "chip_gold": get_or_make_mat("MI_Casino_ChipGold",    (0.94, 0.74, 0.14, 1.0), 0.75, 0.25),
        "glow_gold": get_or_make_mat("MI_Casino_GlowGold",    (1.0, 0.80, 0.30, 1.0), 0.0, 0.2, (1.0, 0.76, 0.24, 1.0), 3.0),
        "glow_reel": get_or_make_mat("MI_Casino_GlowReel",    (0.98, 0.96, 0.84, 1.0), 0.0, 0.2, (1.0, 0.95, 0.78, 1.0), 2.2),
        "glow_red":  get_or_make_mat("MI_Casino_GlowRed",     (1.0, 0.18, 0.16, 1.0), 0.0, 0.2, (1.0, 0.16, 0.12, 1.0), 3.2),
        "emerald_g": get_or_make_mat("MI_Casino_LampEmerald", (0.10, 0.78, 0.32, 1.0), 0.0, 0.2, (0.08, 0.65, 0.26, 1.0), 2.0),
    }


class Builder:
    def __init__(self, mats):
        self.mats = mats
        self.order = list(mats.keys())
        self.idx = {k: i for i, k in enumerate(self.order)}
        self.bm = bmesh.new()

    def _paint(self, ret, key, smooth=False):
        mi = self.idx[key]
        faces = set()
        for v in ret.get("verts", []):
            for f in v.link_faces:
                faces.add(f)
        for f in faces:
            f.material_index = mi
            f.smooth = smooth

    def box(self, c, sz, key, rot=(0.0, 0.0, 0.0), smooth=False):
        m = (Matrix.Translation(Vector(c))
             @ Matrix.Rotation(rot[2], 4, 'Z')
             @ Matrix.Rotation(rot[1], 4, 'Y')
             @ Matrix.Rotation(rot[0], 4, 'X')
             @ Matrix.Diagonal((sz[0], sz[1], sz[2], 1.0)))
        self._paint(bmesh.ops.create_cube(self.bm, size=1.0, matrix=m), key, smooth)

    def cyl(self, c, r, h, key, seg=18, r2=None, rot=(0.0, 0.0, 0.0), smooth=True):
        m = (Matrix.Translation(Vector(c))
             @ Matrix.Rotation(rot[2], 4, 'Z')
             @ Matrix.Rotation(rot[1], 4, 'Y')
             @ Matrix.Rotation(rot[0], 4, 'X'))
        ret = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=seg,
            radius1=r, radius2=(r if r2 is None else r2), depth=h, matrix=m
        )
        self._paint(ret, key, smooth)

    def sph(self, c, r, key, u=12, v=8, smooth=True):
        m = Matrix.Translation(Vector(c))
        self._paint(bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=r, matrix=m), key, smooth)

    def chip_stack(self, x, y, z, count, key):
        h = count * 0.0045
        self.cyl((x, y, z + h * 0.5), 0.015, h, key, seg=12)
        self.cyl((x, y, z + h + 0.0006), 0.011, 0.0012, "ivory", seg=10)

    def card(self, x, y, z, yaw=0.0, face_up=True):
        self.box((x, y, z + 0.0015), (0.032, 0.046, 0.0022), "ivory" if face_up else "crimson", rot=(0, 0, yaw))
        if face_up:
            self.box((x, y, z + 0.0028), (0.012, 0.016, 0.0008), "crimson", rot=(0, 0, yaw))

    def finish(self, name):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        for k in self.order:
            obj.data.materials.append(self.mats[k])
        return obj


# ---------------------------------------------------------------------------
# 1. Blackjack (21) Table — Port Front (X=+1.30, Y=-0.52)
# ---------------------------------------------------------------------------
def build_blackjack(b, cx, cy, z):
    # Emerald felt mat + antique brass frame
    b.box((cx, cy, z + 0.006), (0.78, 0.42, 0.012), "wood")
    b.box((cx, cy, z + 0.013), (0.73, 0.37, 0.005), "felt")
    b.box((cx, cy + 0.19, z + 0.017), (0.75, 0.014, 0.010), "brass")
    b.box((cx, cy - 0.19, z + 0.017), (0.75, 0.014, 0.010), "brass")
    # Dealer angled card shoe (mahogany + brass lip + deck inside)
    b.box((cx - 0.25, cy - 0.09, z + 0.042), (0.11, 0.065, 0.055), "wood", rot=(0, 0.18, 0.35))
    b.box((cx - 0.22, cy - 0.08, z + 0.044), (0.04, 0.052, 0.042), "ivory", rot=(0, 0.18, 0.35))
    # Dealer brass chip rack (4 neat rows of chips)
    b.box((cx, cy - 0.11, z + 0.024), (0.24, 0.075, 0.020), "wood")
    for i, ck in enumerate(["crimson", "chip_blue", "chip_gold", "ivory"]):
        b.cyl((cx - 0.075 + i * 0.05, cy - 0.11, z + 0.036), 0.016, 0.042, ck, seg=12, rot=(0, math.pi / 2, 0))
    # 3 Player betting spots with fanned cards & chip stacks
    for px in (cx - 0.20, cx, cx + 0.20):
        b.cyl((px, cy + 0.09, z + 0.016), 0.036, 0.002, "brass", seg=16)
        b.card(px - 0.015, cy + 0.04, z + 0.016, yaw=0.18, face_up=True)
        b.card(px + 0.015, cy + 0.045, z + 0.018, yaw=-0.12, face_up=True)
        b.chip_stack(px + 0.06, cy + 0.10, z + 0.016, 6, "crimson")
        b.chip_stack(px + 0.095, cy + 0.09, z + 0.016, 4, "chip_gold")
    # Dealer cards
    b.card(cx - 0.02, cy - 0.03, z + 0.016, yaw=0.05, face_up=True)
    b.card(cx + 0.025, cy - 0.03, z + 0.016, yaw=-0.04, face_up=False)


# ---------------------------------------------------------------------------
# 2. Roulette Table — Port Mid (X=+0.22, Y=-0.52)
# ---------------------------------------------------------------------------
def build_roulette(b, cx, cy, z):
    # Felt betting table mat
    b.box((cx, cy, z + 0.006), (0.64, 0.42, 0.012), "wood")
    b.box((cx, cy, z + 0.013), (0.59, 0.37, 0.005), "felt")
    # Ornate Roulette Wheel on left half of table
    wx, wy = cx - 0.14, cy
    b.cyl((wx, wy, z + 0.038), 0.145, 0.052, "wood", seg=28)           # Outer mahogany bowl
    b.cyl((wx, wy, z + 0.066), 0.148, 0.010, "brass", seg=28)          # Brass bowl rim
    b.cyl((wx, wy, z + 0.044), 0.112, 0.032, "iron", seg=24)           # Inner wheel bed
    # 16 alternating crimson/iron/emerald numbered pockets
    for k in range(16):
        ang = 2.0 * math.pi * k / 16.0
        px = wx + 0.088 * math.cos(ang)
        py = wy + 0.088 * math.sin(ang)
        pk = "felt" if k == 0 else ("crimson" if k % 2 == 1 else "iron")
        b.box((px, py, z + 0.062), (0.028, 0.018, 0.010), pk, rot=(0, 0, ang))
    # Center brass turret & 4 spinner crossbars
    b.cyl((wx, wy, z + 0.078), 0.038, 0.045, "brass", seg=16, r2=0.014)
    b.sph((wx, wy, z + 0.106), 0.016, "brass")
    for k in range(4):
        ang = k * math.pi / 2.0
        b.cyl((wx + 0.032 * math.cos(ang), wy + 0.032 * math.sin(ang), z + 0.092),
              0.005, 0.060, "brass", seg=8, rot=(0, math.pi / 2, ang))
    # Ivory roulette ball resting in the track
    b.sph((wx + 0.118, wy + 0.02, z + 0.066), 0.009, "ivory")
    # Red/Black betting grid squares on right half + chip stacks + croupier rake
    for row in range(3):
        for col in range(5):
            gx = cx + 0.05 + col * 0.046
            gy = cy - 0.08 + row * 0.08
            gk = "crimson" if (row + col) % 2 == 0 else "iron"
            b.box((gx, gy, z + 0.0165), (0.038, 0.062, 0.003), gk)
    b.chip_stack(cx + 0.14, cy + 0.00, z + 0.018, 7, "chip_gold")
    b.chip_stack(cx + 0.22, cy - 0.08, z + 0.018, 5, "chip_blue")
    b.chip_stack(cx + 0.10, cy + 0.08, z + 0.018, 6, "crimson")
    # Croupier brass/wood rake resting on table edge
    b.cyl((cx + 0.12, cy + 0.16, z + 0.022), 0.005, 0.28, "wood", seg=8, rot=(0, math.pi / 2, 0.12))
    b.box((cx - 0.02, cy + 0.145, z + 0.024), (0.012, 0.065, 0.022), "brass", rot=(0, 0, 0.12))


# ---------------------------------------------------------------------------
# 3. Texas Hold'em Poker Table — Port Aft (X=-0.48, Y=-0.52)
# ---------------------------------------------------------------------------
def build_poker(b, cx, cy, z):
    # Padded mahogany rail + emerald felt
    b.box((cx, cy, z + 0.010), (0.56, 0.42, 0.018), "wood")
    b.box((cx, cy, z + 0.020), (0.50, 0.36, 0.006), "felt")
    # 4 Brass cup holders in corners
    for dx in (-0.23, 0.23):
        for dy in (-0.16, 0.16):
            b.cyl((cx + dx, cy + dy, z + 0.023), 0.022, 0.012, "brass", seg=14)
            b.cyl((cx + dx, cy + dy, z + 0.025), 0.016, 0.011, "iron", seg=12)
    # 5 Community cards in the center (Flop, Turn, River) + center pot chips
    for i in range(5):
        b.card(cx - 0.08 + i * 0.040, cy, z + 0.023, yaw=0.03 * (i - 2), face_up=True)
    b.chip_stack(cx - 0.03, cy - 0.06, z + 0.023, 8, "chip_gold")
    b.chip_stack(cx + 0.02, cy - 0.055, z + 0.023, 6, "crimson")
    b.chip_stack(cx + 0.06, cy - 0.065, z + 0.023, 5, "chip_blue")
    # White Dealer Button
    b.cyl((cx - 0.14, cy + 0.05, z + 0.025), 0.018, 0.006, "ivory", seg=14)
    # 4 Player hands & personal chip stacks
    for px, py, yaw in [(cx - 0.14, cy + 0.11, 0.1), (cx + 0.14, cy + 0.11, -0.1),
                        (cx - 0.14, cy - 0.11, 3.0), (cx + 0.14, cy - 0.11, -3.0)]:
        b.card(px - 0.016, py, z + 0.023, yaw=yaw, face_up=False)
        b.card(px + 0.016, py, z + 0.025, yaw=yaw + 0.15, face_up=False)
        b.chip_stack(px + 0.055, py, z + 0.023, 5, "chip_blue")


# ---------------------------------------------------------------------------
# 4. 3 Vintage Slot Machines — Starboard Front (X=+1.30, Y=+0.52, facing -Y aisle!)
# ---------------------------------------------------------------------------
def build_slot_machines(b, cx, cy, z):
    for sx in (cx - 0.25, cx, cx + 0.25):
        # Vintage crimson & antique-brass cabinet sitting on table (h = 0.36m raw -> 1.15m in UE!)
        b.box((sx, cy + 0.03, z + 0.16), (0.20, 0.18, 0.32), "crimson")
        b.box((sx, cy + 0.03, z + 0.015), (0.22, 0.20, 0.03), "brass")       # Brass base plinth
        b.box((sx, cy + 0.03, z + 0.325), (0.21, 0.19, 0.022), "brass")      # Top brass crown
        # Glowing backlit 3-reel window facing -Y (aisle)
        b.box((sx, cy - 0.062, z + 0.19), (0.15, 0.014, 0.095), "brass")     # Window bezel
        b.box((sx, cy - 0.068, z + 0.19), (0.135, 0.010, 0.080), "glow_reel")
        # 3 Reel dividers + red 7 symbols
        for rx in (-0.044, 0.0, 0.044):
            b.box((sx + rx, cy - 0.074, z + 0.19), (0.024, 0.006, 0.032), "glow_red")
        # Glowing upper marquee sign
        b.box((sx, cy - 0.064, z + 0.28), (0.15, 0.012, 0.042), "glow_gold")
        # Chrome coin payout tray at bottom front
        b.box((sx, cy - 0.082, z + 0.062), (0.14, 0.055, 0.036), "chrome")
        b.box((sx, cy - 0.086, z + 0.056), (0.11, 0.032, 0.012), "chip_gold")  # Gold coins in tray!
        # Classic side pull-lever arm (chrome shaft + crimson ball knob!)
        b.cyl((sx + 0.112, cy + 0.01, z + 0.15), 0.016, 0.024, "brass", seg=12, rot=(0, math.pi / 2, 0))
        b.cyl((sx + 0.126, cy - 0.01, z + 0.22), 0.008, 0.15, "chrome", seg=10, rot=(0.24, 0.0, 0.0))
        b.sph((sx + 0.126, cy - 0.03, z + 0.30), 0.022, "crimson")
        # Glowing jackpot dome light on top
        b.cyl((sx, cy + 0.02, z + 0.352), 0.028, 0.038, "glow_gold", seg=14, r2=0.020)


# ---------------------------------------------------------------------------
# 5. Craps / Barbut Dice Table — Starboard Mid (X=+0.22, Y=+0.52)
# ---------------------------------------------------------------------------
def build_craps(b, cx, cy, z):
    # Walled mahogany dice pit (4 raised bumper rails around emerald felt!)
    b.box((cx, cy, z + 0.008), (0.62, 0.42, 0.016), "felt")
    b.box((cx, cy - 0.20, z + 0.042), (0.64, 0.032, 0.075), "wood")
    b.box((cx, cy + 0.20, z + 0.042), (0.64, 0.032, 0.075), "wood")
    b.box((cx - 0.305, cy, z + 0.042), (0.032, 0.42, 0.075), "wood")
    b.box((cx + 0.305, cy, z + 0.042), (0.032, 0.42, 0.075), "wood")
    # Brass top rail trim
    b.box((cx, cy - 0.20, z + 0.082), (0.65, 0.036, 0.010), "brass")
    b.box((cx, cy + 0.20, z + 0.082), (0.65, 0.036, 0.010), "brass")
    # Pass-line gold stripes on felt
    b.box((cx, cy - 0.12, z + 0.017), (0.52, 0.010, 0.002), "brass")
    b.box((cx, cy + 0.12, z + 0.017), (0.52, 0.010, 0.002), "brass")
    # Two stylized ivory casino dice with crimson pips + brass dice shaker cup!
    for dx, dy, yaw in [(cx - 0.05, cy + 0.01, 0.45), (cx + 0.04, cy - 0.03, -0.62)]:
        b.box((dx, dy, z + 0.032), (0.032, 0.032, 0.032), "ivory", rot=(0, 0, yaw))
        b.sph((dx, dy, z + 0.049), 0.005, "crimson")
    b.cyl((cx + 0.18, cy + 0.02, z + 0.055), 0.032, 0.078, "brass", seg=16, r2=0.042)
    b.chip_stack(cx - 0.18, cy - 0.05, z + 0.016, 7, "crimson")
    b.chip_stack(cx - 0.14, cy + 0.04, z + 0.016, 6, "chip_gold")


# ---------------------------------------------------------------------------
# 6. Wheel of Fortune (Çarkıfelek) — Starboard Aft (X=-0.48, Y=+0.52, facing -Y!)
# ---------------------------------------------------------------------------
def build_wheel_of_fortune(b, cx, cy, z):
    # Betting table mat + chips
    b.box((cx, cy, z + 0.008), (0.54, 0.40, 0.014), "wood")
    b.box((cx, cy, z + 0.016), (0.49, 0.35, 0.004), "felt")
    # Tall ornate brass A-frame pedestal supporting big vertical prize wheel!
    wy = cy + 0.07
    wz = z + 0.29
    b.cyl((cx, wy, z + 0.028), 0.11, 0.022, "brass", seg=18)
    b.cyl((cx, wy, z + 0.16), 0.026, 0.26, "brass", seg=14)
    # Big vertical prize wheel (radius 0.21m -> 67cm radius = 1.34m diameter in UE!) facing -Y
    b.cyl((cx, wy - 0.02, wz), 0.215, 0.028, "wood", seg=32, rot=(math.pi / 2, 0, 0))
    b.cyl((cx, wy - 0.02, wz), 0.222, 0.014, "brass", seg=32, rot=(math.pi / 2, 0, 0))
    # 16 colorful pie wedges + brass rim pegs around the wheel face
    wedge_keys = ["crimson", "chip_gold", "felt", "chip_blue"]
    for k in range(16):
        ang = 2.0 * math.pi * k / 16.0
        wx_p = cx + 0.125 * math.cos(ang)
        wz_p = wz + 0.125 * math.sin(ang)
        b.box((wx_p, wy - 0.036, wz_p), (0.14, 0.008, 0.048), wedge_keys[k % 4], rot=(0, -ang, 0))
        # Brass peg at rim
        px = cx + 0.198 * math.cos(ang)
        pz = wz + 0.198 * math.sin(ang)
        b.cyl((px, wy - 0.044, pz), 0.005, 0.022, "brass", seg=8, rot=(math.pi / 2, 0, 0))
    # Center glowing gold hub + top red/gold pointer flapper
    b.cyl((cx, wy - 0.040, wz), 0.048, 0.022, "glow_gold", seg=18, rot=(math.pi / 2, 0, 0))
    b.box((cx, wy - 0.042, wz + 0.215), (0.026, 0.016, 0.055), "glow_red")
    # Prize chips in front
    b.chip_stack(cx - 0.12, cy - 0.08, z + 0.018, 6, "chip_gold")
    b.chip_stack(cx + 0.00, cy - 0.10, z + 0.018, 7, "crimson")
    b.chip_stack(cx + 0.12, cy - 0.08, z + 0.018, 5, "chip_blue")


# ---------------------------------------------------------------------------
# 7. Rear VIP Chip Cashier Cage & Cocktail Bar (X=-1.88, Y=0.00)
# ---------------------------------------------------------------------------
def build_cashier_counter(b, cx, cy, z):
    # Ornate brass teller cage bars across center of rear counter (facing +X aisle!)
    b.box((cx + 0.22, cy, z + 0.012), (0.16, 1.04, 0.024), "wood")
    b.box((cx + 0.22, cy, z + 0.34), (0.045, 1.04, 0.032), "brass")     # Top brass rail
    for i in range(11):
        py = -0.48 + i * 0.096
        if abs(py) < 0.12:
            continue  # Leave open teller pass-through window in the middle!
        b.cyl((cx + 0.22, py, z + 0.175), 0.009, 0.32, "brass", seg=10)
    # Glowing gold "KASA / CHIPS" header plaque above teller window
    b.box((cx + 0.24, cy, z + 0.375), (0.022, 0.42, 0.068), "wood")
    b.box((cx + 0.252, cy, z + 0.375), (0.010, 0.38, 0.048), "glow_gold")
    # Vintage Brass Cash Register behind window
    b.box((cx - 0.02, cy, z + 0.065), (0.16, 0.20, 0.12), "brass")
    b.box((cx + 0.04, cy, z + 0.145), (0.06, 0.15, 0.055), "glow_gold")
    # Stacks of gold coins & chips on left side of counter
    for i in range(5):
        b.chip_stack(cx + 0.08, -0.34 + i * 0.042, z + 0.012, 8 + (i % 3) * 3, "chip_gold" if i % 2 == 0 else "crimson")
    # Cocktail bottles & brass shaker on right side of counter
    for i, bk in enumerate(["emerald_g", "glow_gold", "crimson", "chip_blue"]):
        by = 0.28 + i * 0.065
        b.cyl((cx - 0.04, by, z + 0.055), 0.022, 0.095, bk, seg=10)
        b.cyl((cx - 0.04, by, z + 0.118), 0.008, 0.035, bk, seg=8)
    b.cyl((cx + 0.10, 0.36, z + 0.050), 0.024, 0.088, "chrome", seg=12, r2=0.016)


# ---------------------------------------------------------------------------
# 8. 3 Hanging Brass & Emerald Tiffany Casino Lamp Chandeliers (ceiling Z=1.42)
# ---------------------------------------------------------------------------
def build_chandeliers(b):
    for lx in (-1.15, 0.15, 1.30):
        b.cyl((lx, 0.0, 1.38), 0.012, 0.12, "brass", seg=10)
        b.cyl((lx, 0.0, 1.30), 0.14, 0.065, "emerald_g", seg=18, r2=0.045)
        b.cyl((lx, 0.0, 1.268), 0.145, 0.010, "brass", seg=18)
        b.sph((lx, 0.0, 1.275), 0.032, "glow_gold")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = create_casino_materials()
    b = Builder(mats)

    # Port side (3 classic tables)
    build_blackjack(b, cx= 1.30, cy=-0.52, z=Z_TABLE)
    build_roulette(b,  cx= 0.22, cy=-0.52, z=Z_TABLE)
    build_poker(b,     cx=-0.48, cy=-0.52, z=Z_TABLE)

    # Starboard side (3 classic games)
    build_slot_machines(b,    cx= 1.30, cy= 0.52, z=Z_TABLE)
    build_craps(b,            cx= 0.22, cy= 0.52, z=Z_TABLE)
    build_wheel_of_fortune(b, cx=-0.48, cy= 0.52, z=Z_TABLE)

    # Rear VIP Cashier Cage & Bar
    build_cashier_counter(b, cx=-1.88, cy=0.00, z=Z_TABLE)

    # 3 Overhead Casino Lamps
    build_chandeliers(b)

    obj = b.finish("SM_Boat_Casino_Games")
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=OUT_FBX,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
    )
    print(f"[EXPORT] SM_Boat_Casino_Games ({len(obj.data.vertices)} verts, {len(obj.data.materials)} mats) -> {OUT_FBX}")


if __name__ == "__main__":
    main()
