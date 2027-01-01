"""Pinwheel toggle stacker - fully printed hand-key prototype.  Design data: the single source of truth for the
checks (check_motion.py), the SolidWorks build (build_solidworks.py) and the guide.

The mechanism (DESIGN_BRIEF.md in pinwheel-stacker-handoff.zip, scaled to d = 30 mm):
  * 5 square panels.  The centre one is fixed; N and E turn 90 deg about axis A (d, d), S and W about axis B (-d, -d),
    and land exactly on the centre panel, all four at once.  Each axis is coaxial: a printed tube (E on A, W on B)
    over a printed rod (N on A, S on B).  Stack, bottom to top: centre, E, W, N, S.
  * One central shaft under the deck carries 4 eccentrics.  Each drives a strap ring + link (coupler) and a rocker on
    its panel's tube or rod: a crank-rocker four-bar with ground sqrt2 d, crank (sqrt3-1)/2 d, coupler (sqrt3+1)/2 d,
    rocker (sqrt6-sqrt2)/2 d.  At shaft 0 deg (OPEN) and 180 deg (CLOSED) every eccentric and its link are in line
    through the shaft centre (toggle): pushing a panel cannot turn the shaft.
  * Drive levels under the deck, top to bottom: E, W, N, S.  Each level is a rocker layer over a link layer.
  * Hand drive: a fluted Ø30 knob on the deck at the free corner beyond axis A (where no panel ever sweeps), keyed on a
    vertical drive shaft (the "key shaft") and held on it by a U-clip.  A 30:60 spur pair under the drive levels turns
    the central shaft, so one full knob turn = 180 deg of shaft = open -> closed (or back).  A printed flexure detent
    clicks into a cam on the drive shaft at knob 0 deg (= shaft 0 or 180 deg); the clip's slot across the knob's top
    then points along the diagonal.  (The knob replaced a removable key with a warded keyhole, 2026-12-12.)
  * No bought parts: every shaft, pin, clip, bearing and spring is printed.  Joints are the skill's proven Ø4 snap
    pin (one grip, 5.6, everywhere), keyed D sections, printed U-clips and plain printed bores.

Frame (mm): X, Y plan (Y towards N), Z up; origin at the centre of the top plate's top face.  Shaft angle theta turns
counter-clockwise seen from above; the key turns kappa = -2 theta (clockwise to fold).
"""
import math

import numpy as np

from geom import (Circle, Poly, Part, Frame, RoundPoly, Segment, rect, seg, polar, teardrop, facet_poly, fillet,
                  chamfer, facet, rot_z)

SQ2, SQ3 = math.sqrt(2.0), math.sqrt(3.0)

# ============================================================== print fits (the solidworks skill's proven values)
RUN = 0.25           # radial: anything that turns in a printed bore (the proven snap pin: 4.0 in a 4.5 hole)
GAP = 0.4            # between neighbouring moving layers
PLAY = 0.3           # the least layer gap the checks accept
MIN_CLEAR = 0.5      # in-plane closest approach of parts that should not touch
MIN_WALL = 1.2
# Keyed fits: 0.25 per side, the running fit proven on the user's printer (RUN).  The first value, 0.05, was never
# printed before: the coupon (12 Dec 2026, PETG) showed 0.00 and 0.05 don't go in and 0.10 barely goes in and jams.
SNUG = 0.25          # per side: keyed D sections in their hubs, eccentrics, gears, the knob and the detent cam
END_PLAY = 0.3       # snap lips past the face they click behind; up-stop play of the axes
TOUCH = 0.1          # faces that rest on each other by gravity are modelled 0.1 apart (no coplanar faces)

# ============================================================== house style
SATIN_BLACK = (0.09, 0.09, 0.10)
GRAPHITE = (0.26, 0.27, 0.29)
SILVER = (0.72, 0.74, 0.76)
WHITE = (0.93, 0.93, 0.92)
ACCENT = (0.84, 0.13, 0.11)               # signal red: what the user handles - the key, pins, clips
PANEL_BLUE = (0.16, 0.22, 0.36)           # the panels read as solar panels (dark blue-grey)
BED_CHAMFER = 0.5
MOUTH_CHAMFER = 0.4

# ============================================================== the mechanism (DESIGN_BRIEF.md), d = 30
D_ = 30.0                                 # d: half the distance from the centre to an open panel's centre
G_LEN = SQ2 * D_                          # 42.43 ground (shaft centre to axis)
A_ECC = (SQ3 - 1) / 2 * D_                # 10.98 crank = eccentric offset
B_LINK = (SQ3 + 1) / 2 * D_               # 40.98 coupler (link, ring centre to pin)
C_ROCK = (math.sqrt(6) - SQ2) / 2 * D_    # 15.53 rocker (axis to pin)
AX_A = (D_, D_)
AX_B = (-D_, -D_)
# Panel side 2d = 60 (was the brief's 1.13 d = 33.9; the user chose 60 on 10 Dec 2026).  2d is the largest square
# that works: open, the five panels make a cross of touching squares (no panel shades another); closed, all five
# stack exactly over the centre panel.  Each moving panel's corner then sits on its own axis (the hub), and its far
# corner lands on the OTHER axis when closed, where that axis's hub column stands up through every panel level: the
# far corner carries a notch shaped to the column's path (panel_notch).  The centre panel is notched at both axes.
PANEL_S = 2 * D_
PANEL_H = PANEL_S / 2
NOTCH_CLEAR = 1.0                         # air between the other axis's hub (r 8.5) and a panel's notch
RIB_D = 2.0 - 0.4                         # rib depth under a panel: the 2.0 stack gap less GAP 0.4 to the panel below
RIB_L = 30.0                              # rib length from the axis along the panel's diagonal
RIB_W = 9.0

# panel: axis, open centre, turn sign, eccentric phase at OPEN (deg), rocker-pin ray at OPEN (deg), drive level
LEVELS = ["E", "W", "N", "S"]             # drive levels under the deck, top to bottom
PANELS = {
    "N": dict(axis=AX_A, centre=(0.0, 2 * D_), sign=+1, phase=210.0, ray=30.0, on="rod"),
    "E": dict(axis=AX_A, centre=(2 * D_, 0.0), sign=-1, phase=240.0, ray=60.0, on="tube"),
    "S": dict(axis=AX_B, centre=(0.0, -2 * D_), sign=+1, phase=30.0, ray=210.0, on="rod"),
    "W": dict(axis=AX_B, centre=(-2 * D_, 0.0), sign=-1, phase=60.0, ray=240.0, on="tube"),
}

# ============================================================== shafts and bores
ROD_R = 3.0                               # inner rod Ø6 (the prompt's "about 5": 6 for torsion, see README)
ROD_FLAT = 2.0                            # its D flat (print flat and hub key): 1.0 deep
TUBE_RI = ROD_R + RUN                     # 3.25 bore
TUBE_R = 6.0                              # tube Ø12, wall 2.75
AX_BOSS_R = TUBE_R + RUN + 2.5             # 8.75 the axes' bearing bosses on the top plate
TUBE_FLAT = 5.0                           # D flat on the tube's top end (hub key): 1.0 deep
SHAFT_R = 4.0                             # central shaft Ø8
SHAFT_KEY = 2.8                           # drive flat (eccentrics and centre gear key on it): 1.2 deep
SHAFT_PFLAT = 3.5                         # print flat on the other side: 0.5 deep
KSH_R = 4.0                               # key shaft Ø8
KSH_KEY = 3.0                             # drive flat (key gear): 1.0 deep
KSH_PFLAT = 3.5                           # print flat: 0.5 deep

# ============================================================== snap pin (the skill's proven geometry, k = 1)
PIN_HEAD_D, PIN_HEAD_T = 6.4, 1.2
PIN_D, PIN_LIP_D, PIN_LIP_L = 4.0, 5.1, 0.8
PIN_LEAD = ((4.6, 0.3), (4.1, 0.3))
PIN_SLOT_W, PIN_SLOT_FROM = 1.2, 2.0
PIN_FLAT = 1.75
PIN_TAIL = PIN_LIP_L + sum(l for _, l in PIN_LEAD)     # 1.4 past the far face
PIN_HOLE_R = PIN_D / 2 + RUN                           # 2.25 (running)
RECESS_R = (PIN_HEAD_D + 0.4) / 2                      # 3.4: head sits flush
RECESS_D = PIN_HEAD_T + TOUCH                          # 1.3
POCKET_R = (PIN_LIP_D + 0.4 + 1.0) / 2                 # 3.25 tail pocket
POCKET_D = END_PLAY + PIN_TAIL + 0.1                   # 1.8
LIP_PAST = 0.3                                         # head TOUCH off its face + lip 0.2 past the far face
HOLE_IN = 2.5                                          # pin hole length in a post or bracket before its window
WIN_W, WIN_H = 6.5, 4.0                                # window the lip clicks into (a 6.5 bridge)
# The pin hole has to pierce the window's bridged roof (the lip clicks in behind it), which leaves ~1.4 mm crescents
# of roof beside the hole held from one side (1.6 mm2 per window on a fine grid; up to ~2.5 on the check's 0.6 grid).
# They print without supports, drooping at most a little under the lip's catch face (END_PLAY 0.3 takes that).  A
# stepped sacrificial bridge would avoid them but leave the proven pin's lip only two thin arcs to catch on.  The
# overhang check allows this much unsupported area per window, and no more
WINDOW_ROOF_ALLOW = 3.0
# one grip everywhere: recessed head (plate/rocker 4 - 1.3 = 2.7) + 0.1 or 0.4 gap + 2.5 or 2.2 + 0.3
PIN_GRIP = 5.6

# ============================================================== vertical layout (Z, mm)
PLATE_T = 4.0
PLATE_Z = (-PLATE_T, 0.0)
PLATE_HALF = 72.0                         # plates 144 x 144 (the key gear needs the corner)
PLATE_FACET = 10.0
BOSS_O_TOP = 8.0                          # central shaft bearing: plate + boss = 12 (= 1.5 x 8)
BOSS_AX_TOP = 14.0                        # tube bearings: plate + boss = 18 (= 1.5 x 12)
BOSS_K_TOP = 4.0                          # drive-shaft bearing boss: the shaft is guided over 8, the knob rests on it
PT, PG = 2.0, 2.0                         # panel thickness, air gap between stack levels
CENTRE_Z = (12.0, 14.0)
PANEL_Z = {"E": (16.0, 18.0), "W": (20.0, 22.0), "N": (24.0, 26.0), "S": (28.0, 30.0)}
HUB_R = 8.5
HUB_Z = {"E": (BOSS_AX_TOP + TOUCH, 18.0), "W": (BOSS_AX_TOP + TOUCH, 22.0),
         "N": (18.0 + TOUCH, 26.0), "S": (22.0 + TOUCH, 30.0)}
CLIP_T = 1.2
GROOVE_W = CLIP_T + 0.2
GROOVE_R = 2.3                            # rod groove for the U-clip (Ø4.6 from Ø6)
STANDOFF_TOP = CENTRE_Z[0] - TOUCH        # 11.9
STANDOFF_HOLE = 3.2                       # so the centre-panel pin has the same 5.6 grip

ROCK_T, LINK_T = 4.0, 4.0
LEVEL_PITCH = ROCK_T + GAP + LINK_T + GAP # 8.8
ROCK_TOP0 = PLATE_Z[0] - END_PLAY         # -4.3: level 1's rocker under the plate (the tube's up-stop play)


def rocker_z(k):
    t = ROCK_TOP0 - k * LEVEL_PITCH
    return (t - ROCK_T, t)


def link_z(k):
    t = rocker_z(k)[0] - GAP
    return (t - LINK_T, t)


LVL = {nm: k for k, nm in enumerate(LEVELS)}
ECC_GAP_ABOVE, ECC_GAP_BELOW = 0.3, 0.4   # strap ring to its own flange / to the next eccentric's flange
ECC_HUB_R = 5.8                           # spacer hub: within 10.98 + 5.8 = 16.8 of the ring centre (bore 17.48);
                                          # 5.8 (was 5.5) keeps its wall over 1.2 round the 0.25-fit shaft bore
ECC_HUB_H = GAP - PLAY + TOUCH            # 0.2: hangs under a disc, resting with TOUCH on the flange below


def ecc_z(k):
    """eccentric k: disc [link bottom - 0.1, link top + 0.3], flange [link top + 0.3, rocker top]; below level 1 a
    spacer hub ECC_HUB_R x ECC_HUB_H under every disc but the last rests on the flange below (inside the strap rings; the
    stack rests on the mid plate) while the discs stay PLAY clear of the next level's rockers"""
    lz, rz = link_z(k), rocker_z(k)
    below = 0.3 if k == len(LEVELS) - 1 else 0.1             # the last one: its strap runs 0.4 over the mid plate
    return lz[0] - below, lz[1] + ECC_GAP_ABOVE, rz[1]


MID_TOP = ecc_z(3)[0] - TOUCH             # the eccentric stack rests on the mid plate
MID_Z = (MID_TOP - 4.0, MID_TOP)
GEAR_T = 5.0
GEAR_Z = (MID_Z[0] - GAP - GEAR_T, MID_Z[0] - GAP)
FLOOR_TOP = GEAR_Z[0] - GAP
FLOOR_Z = (FLOOR_TOP - 4.0, FLOOR_TOP)
FLOOR_BOSS_TOP = GEAR_Z[0] - TOUCH        # the gears rest on low bosses
POCKET_BOTTOM = FLOOR_Z[0] + MIN_WALL     # blind bearing pockets in the floor for the two shafts' feet
SHAFT_FOOT = POCKET_BOTTOM + END_PLAY

# central shaft: stands on its floor pocket; its top ends under the centre panel, which is its up-stop (a collar
# would stop the deck going on over it, and a clip there would sweep into the centre panel's standoffs).
# The drawn gap was GAP (0.4), but resting faces are drawn TOUCH apart and close when assembled: the mid plate, the
# deck and the centre panel settle 0.3 in all, the shaft 0.1, so the real gap was 0.2.  And four printed heights set
# it (floor, mid plate, deck, shaft), each +-STACK_TOL: the pinned-down panel could pinch the shaft.  The gap is now
# GAP + the settling + that tolerance = 1.0 drawn, 0.8 settled, never under 0.4 (13 Dec 2026)
STACK_TOL = 0.1                           # per printed part in a chain of heights (layer rounding, first layer)
SHAFT_TOP_GAP = GAP + 2 * TOUCH + 4 * STACK_TOL
SHAFT_BOTTOM = POCKET_BOTTOM + TOUCH
SHAFT_TOP = CENTRE_Z[0] - SHAFT_TOP_GAP

# axes A and B (tubes, rods)
TUBE_TOP = {"E": HUB_Z["E"][1] - GAP, "W": HUB_Z["W"][1] - GAP}   # 0.4 under the next hub (it turns the other way)
TUBE_BOT = {"E": rocker_z(LVL["E"])[0], "W": rocker_z(LVL["W"])[0]}
TUBE_COLLAR_R, TUBE_COLLAR_T = 8.5, 3.5   # tube B's up-stop under the plate (2.3 chamfer under, 1.2 rim)
ROD_COLLAR_R, ROD_COLLAR_T = 6.0, 2.0     # the tube rests on its rod's collar
GROOVE_Z = {"N": HUB_Z["N"][1] + 0.05, "S": HUB_Z["S"][1] + 0.05}
ROD_TOP = {k: v + GROOVE_W + 1.5 for k, v in GROOVE_Z.items()}
ROD_BOT = MID_Z[0] + TOUCH
ROD_ROCK_PHI = 12.0                       # deg: the rod rocker's pin is 12 deg up from the print flat's plane, so
                                          # the pin hole keeps 2.9 of wall above the bed and the arm lies along it
ROCK_ARM_W = 10.0
ROCK_BOSS_R = 5.0
MID_BOSS_TOP = MID_TOP + 4.0              # rod and key-shaft bearings in the mid plate: 8 long

# the hand knob (it replaced the key, 2026-12-12)
KEY_DIST = G_LEN + 25.0                   # 67.43 from O on the 45-deg diagonal: 25 beyond axis A, outside every
                                          # panel's sweep (they never enter A's north-east quadrant)
KEY_XY = (KEY_DIST / SQ2, KEY_DIST / SQ2)
KEY_PSI = 45.0                            # the cam's notch (and the knob's clip slot) lie along the diagonal at knob 0
KNOB_R = 15.0                             # Ø30: the largest knob that clears axis A's hubs (25 away, r 8.5) by 1.5
KNOB_H = 20.0
KNOB_Z = (BOSS_K_TOP + TOUCH, BOSS_K_TOP + TOUCH + KNOB_H)      # it rests on the bearing boss
FLUTES, FLUTE_R, FLUTE_AT = 12, 2.5, 16.0  # grip flutes: 1.5 deep, 4.4 wide at the rim, 3.4 lands between them
KNOB_SLOT_W = 9.6                         # across the knob's top for the U-clip: 7.2 + its legs' 0.8 spread each way
KSH_TOP = KNOB_Z[1]                       # the shaft's tip ends flush with the knob's top
KSH_GROOVE_Z = KSH_TOP - 1.5 - GROOVE_W   # the clip groove (Ø4.6, as on the rods), 1.5 of D above it
KNOB_SLOT_FLOOR = KSH_GROOVE_Z - 0.05     # the clip rests on the slot's floor (as on the panel hubs)
CAM_R, CAM_T = 9.5, 3.0
NOTCH_DEPTH = 1.0
BRK_FLOOR_T = 2.0
BRK_Z = (PLATE_Z[0] - 8.0, PLATE_Z[0] - TOUCH)                # -12.0 .. -4.1, unchanged by the knob
COLLAR_R, COLLAR_T = 6.0, 1.5             # the shaft's collar rests on the bracket floor; the cam rests on the collar
COLLAR_Z = (BRK_Z[0] + BRK_FLOOR_T + TOUCH, BRK_Z[0] + BRK_FLOOR_T + TOUCH + COLLAR_T)
CAM_Z = (COLLAR_Z[1] + TOUCH, COLLAR_Z[1] + TOUCH + CAM_T)     # -8.3 .. -5.3: 1.3 under the deck (its up-stop)
BRK_CAV_R = 14.0                          # wide enough for a long detent arm (strain < 1 %)
BRK_R = 15.5
BRK_PIN_DIST = 19.5                        # pin pockets 2.2 outside the cavity
BRK_PIN_ANG = (115.0, -25.0)              # world angles from the key axis: away from axis A
NOSE_TIP = CAM_R - 0.4                    # the nose presses 0.4 into the cam rim (preload), drops into the notch
ARM_T = 1.2
ARM_DIST = 11.0                           # the arm's chord from the key axis
DETENT_ANG = KEY_PSI                      # the nose points at the key axis from the corner side

# gears (spur, module 1.5, 20 deg)
GEAR_M = 1.5
Z_CENTRE, Z_KEY = 60, 30
BACKLASH = 0.25                           # total, at the pitch circle
assert abs(GEAR_M * (Z_CENTRE + Z_KEY) / 2 - KEY_DIST) < 0.1

# frame posts
TALL_POSTS = [(62.0, 0.0), (0.0, 62.0), (-62.0, 0.0), (0.0, -62.0)]       # mid plate -> top plate
FLOOR_POSTS = [(60.0, -60.0), (-60.0, 60.0), (-60.0, -60.0), (66.0, 16.0), (16.0, 66.0)]   # floor -> mid plate
POST_W = 10.0
CS_POSTS = [(11.0, -11.0), (-11.0, 11.0)]                                 # centre-panel standoffs (pinned)

# How parts settle when assembled (check 2b): each part, what it rests on and the air it is drawn above it (closes),
# or 0 for one that hangs from its support (pinned under it).  The floor stands on the table.  Parts not listed
# (rods, tubes, straps, rocker pins, frame pins) hang or float between stops and are left out of that check
SETTLE = {
    "mid_plate": ("floor", TOUCH), "top_plate": ("mid_plate", TOUCH), "centre_panel": ("top_plate", TOUCH),
    "key_bracket": ("top_plate", 0.0), "shaft": ("floor", TOUCH), "gear_centre": ("floor", TOUCH),
    "gear_key": ("floor", TOUCH), "ecc_S": ("mid_plate", TOUCH), "ecc_N": ("ecc_S", TOUCH),
    "ecc_W": ("ecc_N", TOUCH), "ecc_E": ("ecc_W", TOUCH), "panel_E": ("top_plate", TOUCH),
    "panel_W": ("top_plate", TOUCH), "panel_N": ("panel_E", TOUCH), "panel_S": ("panel_W", TOUCH),
    "knob": ("top_plate", TOUCH), "key_shaft": ("key_bracket", TOUCH), "cam": ("key_shaft", TOUCH),
}
HELD_DOWN = {"mid_plate", "top_plate", "centre_panel", "key_bracket"}   # pinned: a closed gap under one pinches


def settled(name):
    """(how far the part drops when assembled, the printed parts whose heights set where it ends up)"""
    if name == "floor":
        return 0.0, ["floor"]
    sup, gap = SETTLE[name]
    dz, chain = settled(sup)
    return dz - gap, chain + [name]


# ============================================================== kinematics
def ecc_centre(nm, theta):
    ph = math.radians(PANELS[nm]["phase"] + theta)
    return np.array([A_ECC * math.cos(ph), A_ECC * math.sin(ph)])


def _circ_int(p0, r0, p1, r1):
    dv = p1 - p0
    Dd = float(np.linalg.norm(dv))
    x = (r0 ** 2 - r1 ** 2 + Dd ** 2) / (2 * Dd)
    y = math.sqrt(max(r0 ** 2 - x ** 2, 0.0))
    u = dv / Dd
    n = np.array([-u[1], u[0]])
    return p0 + u * x + n * y, p0 + u * x - n * y


def _branch(nm):
    p = PANELS[nm]
    piv = np.array(p["axis"])
    want = (B_LINK - A_ECC) * np.array([math.cos(math.radians(p["ray"])), math.sin(math.radians(p["ray"]))])
    s1, s2 = _circ_int(piv, C_ROCK, ecc_centre(nm, 0.0), B_LINK)
    return 0 if np.linalg.norm(s1 - want) < np.linalg.norm(s2 - want) else 1


BRANCH = {nm: _branch(nm) for nm in PANELS}


def rocker_pin(nm, theta):
    p = PANELS[nm]
    return _circ_int(np.array(p["axis"]), C_ROCK, ecc_centre(nm, theta), B_LINK)[BRANCH[nm]]


def rocker_angle(nm, theta):
    q = rocker_pin(nm, theta) - np.array(PANELS[nm]["axis"])
    return math.degrees(math.atan2(q[1], q[0]))


ROCK_OPEN = {nm: rocker_angle(nm, 0.0) for nm in PANELS}


def panel_turn(nm, theta):
    """deg the panel has turned from OPEN (N, S: 0 -> +90; E, W: 0 -> -90 at theta 180)"""
    return (rocker_angle(nm, theta) - ROCK_OPEN[nm] + 180.0) % 360.0 - 180.0


def key_angle(theta):
    return -2.0 * theta


# ============================================================== shape helpers
def rotp(pts, deg, about=(0.0, 0.0)):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    ox, oy = about
    return [(ox + c * (x - ox) - s * (y - oy), oy + s * (x - ox) + c * (y - oy)) for x, y in pts]


def band(lo, hi, deg=90.0, big=60.0):
    """the strip lo <= p.n <= hi (n at deg), as a convex polygon"""
    pts = [(-big, lo), (big, lo), (big, hi), (-big, hi)]       # in (t, n) with n along +y, then rotated
    return Poly(rotp(pts, deg - 90.0))


def beyond(d, deg, big=60.0):
    """the half-plane p.n >= d (n at deg), as a convex polygon"""
    return band(d, big, deg, big)


def d_section(r, flats, at=(0.0, 0.0)):
    """a disk cut by flats: [(deg, distance)] keep p.n <= distance.  Returned as a Segment"""
    pts = [(-r - 5, -r - 5), (r + 5, -r - 5), (r + 5, r + 5), (-r - 5, r + 5)]
    poly = Poly(pts)
    for deg, dist in flats:
        # clip the square by the half-plane (Sutherland-Hodgman), keep p.n <= dist
        n = (math.cos(math.radians(deg)), math.sin(math.radians(deg)))
        out = []
        P = poly.pts
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            da, db = a[0] * n[0] + a[1] * n[1] - dist, b[0] * n[0] + b[1] * n[1] - dist
            if da <= 0:
                out.append(a)
            if da * db < 0:
                t = da / (da - db)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        poly = Poly(out)
    poly = Poly([(x + at[0], y + at[1]) for x, y in poly.pts])
    return Segment(at[0], at[1], r, poly)


def teardrop_flat(cx, cy, r, toward=90.0, cap=0.4):
    """a horizontal-printing hole: round, with a 45-degree roof cut flat cap above its radius (a short bridge), so
    the roof needs less wall above it than a pointed teardrop"""
    a = math.radians(toward)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    h = r + cap                                   # roof height from the centre
    w = r * SQ2 - h                               # half-width of the flat (45-degree sides from the tangent points)
    t1 = (cx + (ux + px) * r / SQ2, cy + (uy + py) * r / SQ2)
    t2 = (cx + (ux - px) * r / SQ2, cy + (uy - py) * r / SQ2)
    f1 = (cx + ux * h + px * w, cy + uy * h + py * w)
    f2 = (cx + ux * h - px * w, cy + uy * h - py * w)
    return [Circle(cx, cy, r), Poly([t1, f1, f2, t2, (cx, cy)])]


def shaft_section(grow=0.0):
    """central shaft: r 3.5, drive flat towards +y at 2.3, print flat towards -y at 3.0 (shaft-local)"""
    return d_section(SHAFT_R + grow, [(90.0, SHAFT_KEY + grow), (-90.0, SHAFT_PFLAT + grow)])


def ksh_section(grow=0.0):
    return d_section(KSH_R + grow, [(90.0, KSH_KEY + grow), (-90.0, KSH_PFLAT + grow)])


def gear_teeth(z, m, centre_deg, backlash, pa=20.0, below=0.5):
    """involute teeth (convex polygons) with a tooth centred at centre_deg; each thinned by backlash/2 at the pitch
    circle.  Returns (root radius, tip radius, [Poly])"""
    rp = m * z / 2
    rb = rp * math.cos(math.radians(pa))
    ra, rf = rp + m, rp - 1.25 * m
    s = math.pi * m / 2 - backlash / 2
    inv = lambda a: math.tan(a) - a
    ap = math.radians(pa)
    half_p = s / (2 * rp) + inv(ap)

    def half(r):
        if r <= rb:
            return half_p
        return half_p - inv(math.acos(rb / r))
    r0 = rf - below
    rs = [r0] + ([rb] if rb > r0 else []) + [max(rb, r0) + (ra - max(rb, r0)) * k / 6 for k in range(1, 7)]
    right = [polar(r, -math.degrees(half(r))) for r in rs]
    ht = math.degrees(half(ra))
    tip = [polar(ra, a) for a in (-ht * 0.5, 0.0, ht * 0.5)]
    left = [polar(r, math.degrees(half(r))) for r in reversed(rs)]
    tooth = right + tip + left
    teeth = [Poly(rotp(tooth, centre_deg + k * 360.0 / z)) for k in range(z)]
    return rf, ra, teeth


# ============================================================== parts
P_ALL = {}


def pin_part(grip, color=ACCENT):
    g = round(grip, 1)
    p = Part(f"pin_g{g:g}".replace(".", "p"), "40", f"Snap pin Ø4, grip {g:g}", color, qty=17, spares=2,
             bed="upright", infill=100, notes="the proven snap pin; prints lying on its flat, split vertical")
    z = 0.0
    p.boss(Circle(0, 0, PIN_HEAD_D / 2), z, z + PIN_HEAD_T, "head")
    z += PIN_HEAD_T
    p.boss(Circle(0, 0, PIN_D / 2), z, z + grip, "shank")
    z += grip
    p.boss(Circle(0, 0, PIN_LIP_D / 2), z, z + PIN_LIP_L, "lip")
    z += PIN_LIP_L
    for d, l in PIN_LEAD:
        p.boss(Circle(0, 0, d / 2), z, z + l, "lead-in")
        z += l
    p.cut(rect(-PIN_SLOT_W / 2, -5, PIN_SLOT_W / 2, 5), PIN_SLOT_FROM, z + 1.0, "split")
    p.cut(rect(-5, -5, 5, -PIN_FLAT), -1.0, z + 1.0, "print flat")
    p.grip = grip
    return p.ref(axes=dict(AX_pin=((0, 0, 0), (0, 0, 5))))


def pin_hole_with_recess(p, x, y, top, label):
    """a running pin hole down from a top face at `top`, the head's recess flush in it"""
    p.cut(Circle(x, y, PIN_HOLE_R), top - 30.0, top + 1.0, f"pin hole {label}")
    p.cut(Circle(x, y, RECESS_R), top - RECESS_D, top + 1.0, f"head recess {label}", mouths=[(top, 1, chamfer(0.3))])


def post_with_window(p, x, y, z0, z1, label, axis_win="x"):
    """a POST_W square post (rounded) with a pin hole HOLE_IN down from its top and a through window under it"""
    h = POST_W / 2
    p.boss(RoundPoly(rect(x - h, y - h, x + h, y + h).pts, 1.5), z0, z1, f"post {label}")
    p.cut(Circle(x, y, PIN_HOLE_R), z1 - HOLE_IN - 0.5, z1 + 1.0, f"post {label} pin hole")
    p.windows = getattr(p, "windows", 0) + 1
    wz1 = z1 - HOLE_IN
    wz0 = wz1 - WIN_H
    if axis_win == "x":
        p.cut(rect(y - WIN_W / 2, wz0, y + WIN_W / 2, wz1), x - h - 1, x + h + 1, f"post {label} window", axis="x")
    else:
        p.cut(rect(wz0, x - WIN_W / 2, wz1, x + WIN_W / 2), y - h - 1, y + h + 1, f"post {label} window", axis="y")


def plate_outline():
    h = PLATE_HALF
    return facet_poly(rect(-h, -h, h, h).pts, PLATE_FACET)


def top_plate():
    p = Part("top_plate", "01", "Top plate (deck)", SILVER, bed="zmin", infill=30,
             notes="prints on its bottom face; bosses and standoffs up; windows are 6.5 bridges")
    z0, z1 = PLATE_Z
    p.boss(RoundPoly(plate_outline(), 4.0), z0, z1, "plate", caps=dict(top=fillet(1.0), bottom=chamfer(BED_CHAMFER)))
    p.boss(Circle(0, 0, SHAFT_R + RUN + 2.5), z1 - 0.5, BOSS_O_TOP, "shaft bearing boss",
           caps=dict(top=fillet(0.8)))
    for nm, ax in (("A", AX_A), ("B", AX_B)):
        p.boss(Circle(ax[0], ax[1], AX_BOSS_R), z1 - 0.5, BOSS_AX_TOP, f"axis {nm} bearing boss",
               caps=dict(top=fillet(0.8)))
    p.boss(Circle(KEY_XY[0], KEY_XY[1], 9.5), z1 - 0.5, BOSS_K_TOP, "drive shaft bearing boss", caps=dict(top=fillet(0.8)))
    for k, (x, y) in enumerate(CS_POSTS):
        h = POST_W / 2
        p.boss(RoundPoly(rect(x - h, y - h, x + h, y + h).pts, 1.5), z1 - 0.5, STANDOFF_TOP, f"standoff {k + 1}")
        p.cut(Circle(x, y, PIN_HOLE_R), STANDOFF_TOP - STANDOFF_HOLE - 0.5, STANDOFF_TOP + 1, f"standoff {k + 1} pin hole")
        p.windows = getattr(p, "windows", 0) + 1
        wz1 = STANDOFF_TOP - STANDOFF_HOLE
        p.cut(rect(y - WIN_W / 2, wz1 - WIN_H, y + WIN_W / 2, wz1), x - 6, x + 6, f"standoff {k + 1} window", axis="x")
    p.cut(Circle(0, 0, SHAFT_R + RUN), z0 - 1, BOSS_O_TOP + 1, "central shaft bearing",
          mouths=[(BOSS_O_TOP, 1, chamfer(MOUTH_CHAMFER))])
    for nm, ax in (("A", AX_A), ("B", AX_B)):
        p.cut(Circle(ax[0], ax[1], TUBE_R + RUN), z0 - 1, BOSS_AX_TOP + 1, f"axis {nm} bearing",
              mouths=[(BOSS_AX_TOP, 1, chamfer(MOUTH_CHAMFER))])
    p.cut(Circle(KEY_XY[0], KEY_XY[1], KSH_R + RUN), z0 - 1, BOSS_K_TOP + 1, "drive shaft bearing",
          mouths=[(BOSS_K_TOP, 1, chamfer(MOUTH_CHAMFER))])
    for k, (x, y) in enumerate(TALL_POSTS):
        pin_hole_with_recess(p, x, y, z1, f"post {k + 1}")
    for k, a in enumerate(BRK_PIN_ANG):
        x, y = polar(BRK_PIN_DIST, a, *KEY_XY)
        pin_hole_with_recess(p, x, y, z1, f"bracket {k + 1}")
    return p.ref(axes=dict(AX_O=((0, 0, 0), (0, 0, 5)), AX_A=((*AX_A, 0), (*AX_A, 5)), AX_B=((*AX_B, 0), (*AX_B, 5)),
                           AX_K=((*KEY_XY, 0), (*KEY_XY, 5))))


def mid_plate():
    p = Part("mid_plate", "02", "Mid plate with 4 posts", GRAPHITE, bed="zmin", infill=30,
             notes="prints on its bottom face, posts up; the post windows are 6.5 bridges")
    z0, z1 = MID_Z
    p.boss(RoundPoly(plate_outline(), 4.0), z0, z1, "plate", caps=dict(top=fillet(1.0), bottom=chamfer(BED_CHAMFER)))
    for nm, ax in (("A", AX_A), ("B", AX_B)):
        p.boss(Circle(ax[0], ax[1], ROD_R + RUN + 2.0), z1 - 0.5, MID_BOSS_TOP, f"rod {nm} bearing boss")
    p.boss(Circle(KEY_XY[0], KEY_XY[1], KSH_R + RUN + 2.0), z1 - 0.5, MID_BOSS_TOP, "key shaft bearing boss")
    for k, (x, y) in enumerate(TALL_POSTS):
        post_with_window(p, x, y, z1 - 0.5, PLATE_Z[0] - TOUCH, f"T{k + 1}", axis_win="x" if x == 0 else "y")
    for nm, ax in (("A", AX_A), ("B", AX_B)):
        p.cut(Circle(ax[0], ax[1], ROD_R + RUN), z0 - 1, MID_BOSS_TOP + 1, f"rod {nm} bearing")
    p.cut(Circle(KEY_XY[0], KEY_XY[1], KSH_R + RUN), z0 - 1, MID_BOSS_TOP + 1, "key shaft bearing")
    p.cut(Circle(0, 0, SHAFT_R + RUN), z0 - 1, z1 + 1, "central shaft bearing")
    for k, (x, y) in enumerate(FLOOR_POSTS):
        pin_hole_with_recess(p, x, y, z1, f"floor post {k + 1}")
    return p.ref(axes=dict(AX_O=((0, 0, 0), (0, 0, 5))))


def floor_part():
    p = Part("floor", "03", "Floor with 5 posts", GRAPHITE, bed="zmin", infill=30,
             notes="prints on its bottom face, posts up; the post windows are 6.5 bridges")
    z0, z1 = FLOOR_Z
    p.boss(RoundPoly(plate_outline(), 4.0), z0, z1, "plate", caps=dict(top=fillet(1.0), bottom=chamfer(BED_CHAMFER)))
    for nm, xy, r in (("central", (0.0, 0.0), SHAFT_R), ("key", KEY_XY, KSH_R)):
        p.boss(Circle(xy[0], xy[1], r + RUN + 2.5), z1 - 0.5, FLOOR_BOSS_TOP, f"{nm} shaft foot boss")
    for k, (x, y) in enumerate(FLOOR_POSTS):
        post_with_window(p, x, y, z1 - 0.5, MID_Z[0] - TOUCH, f"F{k + 1}", axis_win="x")
    for nm, xy, r in (("central", (0.0, 0.0), SHAFT_R), ("key", KEY_XY, KSH_R)):
        p.cut(Circle(xy[0], xy[1], r + RUN), POCKET_BOTTOM, FLOOR_BOSS_TOP + 1, f"{nm} shaft foot pocket")
    return p.ref()


def centre_panel():
    p = Part("centre_panel", "04", "Centre panel (fixed)", PANEL_BLUE, bed="zmin", infill=30,
             notes="prints on its bottom face; two pins hold it on the standoffs (heads stay proud, 0.7 under E)")
    z0, z1 = CENTRE_Z
    h = PANEL_H
    p.boss(RoundPoly(rect(-h, -h, h, h).pts, 2.0), z0, z1, "panel", caps=dict(top=fillet(0.6), bottom=chamfer(0.4)))
    for k, (x, y) in enumerate(CS_POSTS):
        p.cut(Circle(x, y, PIN_HOLE_R), z0 - 1, z1 + 1, f"pin hole {k + 1}")
    # its corners sit on the axes: clear the bearing bosses (top 14) and the E and W hubs (from 14.1) above them
    r = max(AX_BOSS_R, HUB_R) + GAP
    for nm, ax in (("A", AX_A), ("B", AX_B)):
        p.cut(Circle(ax[0], ax[1], r), z0 - 1, z1 + 1, f"notch for axis {nm}")
    return p.ref()


def panel_local(nm):
    """the panel's centre and corners in its axis frame (origin on the axis, world-aligned at OPEN)"""
    pp = PANELS[nm]
    cx, cy = pp["centre"][0] - pp["axis"][0], pp["centre"][1] - pp["axis"][1]
    h = PANEL_H
    corners = [(cx - h, cy - h), (cx + h, cy - h), (cx + h, cy + h), (cx - h, cy + h)]
    return (cx, cy), corners


def panel_notch(nm):
    """the far-corner notch: the other axis's hub column (r HUB_R + NOTCH_CLEAR) along its path in the panel's frame,
    from CLOSED (where it stands on the corner) until it is clear of the square.  The path is an arc of radius
    2 sqrt2 d about the panel's own axis; a round end at the corner and a straight slot cover it, widened by the arc's
    sagitta.  The slot's far end needs no round cap: the column is clear of the square there (and a cap would end
    0.01 mm off the panel's edge, which SolidWorks rejects)"""
    pp = PANELS[nm]
    other = AX_B if pp["axis"] == AX_A else AX_A
    v = (other[0] - pp["axis"][0], other[1] - pp["axis"][1])
    R = math.hypot(*v)
    phi_c = panel_turn(nm, 180.0)
    r = HUB_R + NOTCH_CLEAR
    s = SQ2 * r + 2.0                     # path length after which the column is clear of the square's edge
    dphi = math.degrees(s / R) * (1 if phi_c > 0 else -1)
    p0 = rotp([v], -phi_c)[0]
    p1 = rotp([v], -(phi_c - dphi))[0]
    r += s ** 2 / (8 * R)
    return [Circle(p0[0], p0[1], r), seg(p0, p1, 2 * r)]


def hub_flat_deg(nm):
    """direction (deg, in the axis frame at OPEN) of the outward normal of the D flat the panel's hub keys on"""
    if PANELS[nm]["on"] == "tube":
        return ROCK_OPEN[nm] + 180.0
    return ROCK_OPEN[nm] - ROD_ROCK_PHI - 90.0          # the rod's print flat (rod-local -y)


def panel_part(nm, num):
    pp = PANELS[nm]
    p = Part(f"panel_{nm}", num, f"Panel {nm} with hub ({pp['on']})", PANEL_BLUE, bed="zmax", infill=30,
             notes="prints face down; hub and rib up")
    (cx, cy), corners = panel_local(nm)
    z0, z1 = PANEL_Z[nm]
    h = PANEL_H
    p.boss(RoundPoly(rect(cx - h, cy - h, cx + h, cy + h).pts, 2.0), z0, z1, "panel",
           caps=dict(top=chamfer(0.4), bottom=fillet(0.6)))
    L = math.hypot(cx, cy)
    ux, uy = cx / L, cy / L
    hz0, hz1 = HUB_Z[nm]
    p.boss(seg((0.0, 0.0), (ux * RIB_L, uy * RIB_L), RIB_W), max(z0 - RIB_D, hz0 + GAP), z0 + 0.5,
           "rib under the panel (hub to panel)")
    p.boss(Circle(0.0, 0.0, HUB_R), hz0, hz1, "hub")
    p.cut(panel_notch(nm), z0 - 1, z1 + 1, "far-corner notch (the other axis's hub passes)")
    fd = hub_flat_deg(nm)
    if pp["on"] == "tube":
        p.cut(d_section(TUBE_R + SNUG, [(fd, TUBE_FLAT + SNUG)]), hz0 - 1, hz1 + 1, "keyed bore (tube D)",
              mouths=[(hz0, -1, chamfer(MOUTH_CHAMFER))])
    else:
        p.cut(d_section(ROD_R + SNUG, [(fd, ROD_FLAT + SNUG)]), hz0 - 1, hz1 + 1, "keyed bore (rod D)",
              mouths=[(hz0, -1, chamfer(MOUTH_CHAMFER))])
    p.hub_flat = fd
    return p.ref(axes=dict(AX_hub=((0, 0, 0), (0, 0, 5))))


def rocker_shapes(nm, pin, hub_r):
    return [Circle(0, 0, hub_r), seg((0.0, 0.0), pin, ROCK_ARM_W), Circle(pin[0], pin[1], ROCK_BOSS_R)]


def tube_part(nm, num):
    """tube + its rocker, one piece, prints upright on the rocker (tube axis = local z, world-aligned at OPEN)"""
    ax = "A" if PANELS[nm]["axis"] == AX_A else "B"
    p = Part(f"tube_{ax}_{nm}", num, f"Tube {ax} with rocker {nm}", SATIN_BLACK, bed="zmin", infill=100,
             notes="prints upright on the rocker's bottom face; 100 % infill (it carries the panel's torque)")
    rz = rocker_z(LVL[nm])
    pin = polar(C_ROCK, ROCK_OPEN[nm])
    zt = TUBE_TOP[nm]
    p.boss(rocker_shapes(nm, pin, TUBE_R), rz[0], rz[1], "rocker")
    p.boss(Circle(0, 0, TUBE_R), rz[0], zt, "tube")
    if nm == "W":
        cz1 = PLATE_Z[0] - END_PLAY
        p.boss(Circle(0, 0, TUBE_COLLAR_R), cz1 - TUBE_COLLAR_T, cz1, "up-stop collar",
               caps=dict(bottom=chamfer(TUBE_COLLAR_R - TUBE_R - 0.2)))
    p.cut(Circle(0, 0, TUBE_RI), rz[0] - 1, zt + 1, "bore (the rod runs in it)")
    p.cut(beyond(TUBE_FLAT, hub_flat_deg(nm)), HUB_Z[nm][0] - 0.5, zt + 1, "D flat (hub key)")
    p.cut(Circle(pin[0], pin[1], PIN_HOLE_R), rz[0] - 1, rz[1] + 1, "pin hole (running)")
    p.cut(Circle(pin[0], pin[1], RECESS_R), rz[1] - RECESS_D, rz[1] + 1, "head recess")
    return p.ref(axes=dict(AX_axis=((0, 0, 0), (0, 0, 5)), AX_pin=((*pin, 0), (*pin, 5))))


def rod_frame_deg(nm):
    """rotation (deg) from the rod's own frame (print flat towards -y, rocker pin at ROD_ROCK_PHI) to the axis
    frame at OPEN"""
    return ROCK_OPEN[nm] - ROD_ROCK_PHI


def rod_part(nm, num):
    """rod + its rocker + collar + clip groove, one piece; prints lying on its D flat (rod-local y = -ROD_FLAT)"""
    ax = "A" if PANELS[nm]["axis"] == AX_A else "B"
    p = Part(f"rod_{ax}_{nm}", num, f"Rod {ax} with rocker {nm}", SATIN_BLACK, bed="ymin", infill=100,
             notes="prints lying on its D flat (layers along the rod), rocker flat on the bed; 100 % infill")
    rz = rocker_z(LVL[nm])
    pin = polar(C_ROCK, ROD_ROCK_PHI)
    gz = GROOVE_Z[nm]
    top = ROD_TOP[nm]
    tube_bot = TUBE_BOT["E" if ax == "A" else "W"]
    cz1 = tube_bot - TOUCH
    p.boss(Circle(0, 0, ROD_R), ROD_BOT, gz, "rod")
    p.boss(Circle(0, 0, GROOVE_R), gz, gz + GROOVE_W, "clip groove")
    p.boss(Circle(0, 0, ROD_R), gz + GROOVE_W, top, "rod top")
    p.boss(Circle(0, 0, ROD_COLLAR_R), cz1 - ROD_COLLAR_T, cz1, "collar (the tube rests on it)")
    p.boss(rocker_shapes(nm, pin, 6.0), rz[0], rz[1], "rocker")
    p.cut(teardrop_flat(pin[0], pin[1], PIN_HOLE_R, 90.0), rz[0] - 1, rz[1] + 1, "pin hole (running, teardrop)")
    p.cut(teardrop_flat(pin[0], pin[1], RECESS_R, 90.0, cap=0.2), rz[1] - RECESS_D, rz[1] + 1,
          "head recess (flat teardrop)")
    p.cut(beyond(ROD_FLAT, -90.0), ROD_BOT - 1, top + 1, "print flat = D key")
    return p.ref(axes=dict(AX_axis=((0, 0, 0), (0, 0, 5)), AX_pin=((*pin, 0), (*pin, 5))))


def shaft_part():
    p = Part("shaft", "21", "Central shaft", SATIN_BLACK, bed="ymin", infill=100,
             notes="prints lying on its print flat; 100 % infill")
    p.boss(shaft_section(), SHAFT_BOTTOM, SHAFT_TOP, "shaft (D: its -y flat is the print flat)")
    return p.ref(axes=dict(AX_O=((0, 0, 0), (0, 0, 5))))


def ecc_part(nm, num):
    k = LVL[nm]
    zb, zf, zt = ecc_z(k)
    c0 = ecc_centre(nm, 0.0)
    p = Part(f"ecc_{nm}", num, f"Eccentric {nm} (level {k + 1})", GRAPHITE, bed="zmax", infill=100,
             notes=f"prints flange down; {k + 1} dot(s) under the disc mark the level; its keyway sets the phase")
    p.ecc_r = A_ECC + SHAFT_R + RUN + 2.0
    re = p.ecc_r
    rf = re + RUN + 1.2
    p.boss(Circle(c0[0], c0[1], re), zb, zf + 0.5, "disc")
    p.boss(Circle(c0[0], c0[1], rf), zf, zt, "flange (holds its strap from above)")
    zlo = zb
    if k < len(LEVELS) - 1:
        # the spacer hub hangs under this disc and rests (TOUCH) on the next eccentric's flange.  It used to stand on
        # that flange instead, which printed (flange down) as a Ø37 flange 0.2 above the bed held only by the Ø11
        # hub: an unsupported ring.  Same space either way, so fits and clearances are unchanged
        zlo = ecc_z(k + 1)[2] + TOUCH
        p.boss(Circle(0.0, 0.0, ECC_HUB_R), zlo, zb + 0.5, "spacer hub (rests on the eccentric below)")
    p.cut(shaft_section(grow=SNUG), zlo - 1, zt + 1, "keyed bore (shaft D: fits one way only)",
          mouths=[(zlo, -1, chamfer(0.3))])
    u = c0 / np.linalg.norm(c0)              # dots on the disc's far side, clear of the bore
    for j in range(k + 1):
        q = c0 + u * (re - 3.0) + np.array([-u[1], u[0]]) * (j - k / 2) * 2.4
        p.cut(Circle(q[0], q[1], 0.7), zb - 1, zb + 0.4, f"level dot {j + 1}")
    p.flange_r = rf
    return p.ref(axes=dict(AX_O=((0, 0, 0), (0, 0, 5)), AX_ecc=((*c0, 0), (*c0, 5))))


RING_RI = A_ECC + SHAFT_R + RUN + 2.0 + RUN       # 16.98 strap ring bore
RING_RO = RING_RI + 3.0


def link_part(nm, num):
    """strap ring + link: local origin at the ring centre, the pin at (B_LINK, 0); local z = world z"""
    p = Part(f"link_{nm}", num, f"Strap and link {nm}", SILVER, bed="zmax", infill=100,
             notes="prints top face down, so the tail pocket opens upward; 100 % infill")
    z0, z1 = link_z(LVL[nm])
    b = B_LINK
    p.boss(Circle(0, 0, RING_RO), z0, z1, "strap ring")
    p.boss(seg((RING_RO - 3.0, 0.0), (b, 0.0), 5.0), z0, z1, "link bar")
    p.boss(Circle(b, 0, 5.0), z0, z1, "pin boss")
    p.cut(Circle(0, 0, RING_RI), z0 - 1, z1 + 1, "ring bore (runs on the eccentric)")
    p.cut(Circle(b, 0, PIN_HOLE_R), z0 - 1, z1 + 1, "pin hole (running)")
    p.cut(Circle(b, 0, POCKET_R), z0 - 1, z0 + POCKET_D, "tail pocket (the pin's lip clicks in it)")
    return p.ref(axes=dict(AX_ring=((0, 0, 0), (0, 0, 5)), AX_pin=((b, 0, 0), (b, 0, 5))))


def gear_part(which):
    if which == "centre":
        z, centre_deg, bore = Z_CENTRE, 45.0, shaft_section(grow=SNUG)
        p = Part("gear_centre", "31", f"Centre gear z{Z_CENTRE} m{GEAR_M:g}", GRAPHITE, bed="zmin", infill=60,
                 notes="prints flat; keyed on the central shaft's D")
    else:
        # key-shaft frame = world rotated by KEY_PSI at kappa 0: a space faces O (world 225 deg)
        z = Z_KEY
        centre_deg = 225.0 - KEY_PSI + 180.0 / Z_KEY
        bore = ksh_section(grow=SNUG)
        p = Part("gear_key", "32", f"Key gear z{Z_KEY} m{GEAR_M:g}", GRAPHITE, bed="zmin", infill=60,
                 notes="prints flat; keyed on the key shaft's D")
    rf, ra, teeth = gear_teeth(z, GEAR_M, centre_deg, BACKLASH)
    g0, g1 = GEAR_Z
    p.boss(Circle(0, 0, rf), g0, g1, "root disc")
    p.boss(teeth, g0, g1, "teeth")
    p.cut(bore, g0 - 1, g1 + 1, "keyed bore", mouths=[(g1, 1, chamfer(0.3)), (g0, -1, chamfer(0.3))])
    # timing dot on the top face: the centre gear's at the tooth that faces the key at shaft 0, the key gear's at the
    # space that faces the centre - line the two dots up when meshing them
    dot_deg = 45.0 if which == "centre" else 180.0
    q = polar(rf - 3.0, dot_deg)
    p.cut(Circle(q[0], q[1], 0.8), g1 - 0.4, g1 + 1, "timing dot")
    p.root_r, p.tip_r, p.teeth = rf, ra, teeth
    return p.ref(axes=dict(AX_gear=((0, 0, 0), (0, 0, 5))))


def key_shaft_part():
    """drive shaft (knob -> key gear): local frame = world rotated KEY_PSI at kappa 0.  It prints lying on its print
    flat, layers along it (strong in torsion and bending), so the detent cam is a separate part: a cam on the shaft
    itself would be cut by the print flat (the first design's was, over 135 deg of its rim)"""
    p = Part("key_shaft", "33", "Drive shaft with collar", SATIN_BLACK, bed="ymin", infill=100,
             notes="prints lying on its print flat; 100 % infill")
    gz = KSH_GROOVE_Z
    p.boss(ksh_section(), SHAFT_FOOT, gz, "shaft (D)")
    p.boss(Circle(0, 0, GROOVE_R), gz, gz + GROOVE_W, "clip groove")
    p.boss(ksh_section(), gz + GROOVE_W, KSH_TOP, "tip (D)")
    p.boss(Circle(0, 0, COLLAR_R), COLLAR_Z[0], COLLAR_Z[1], "collar (rests on the bracket floor, carries the cam)")
    p.cut(beyond(KSH_PFLAT, -90.0), SHAFT_FOOT - 1, KSH_TOP + 1, "print flat")
    return p.ref(axes=dict(AX_K=((0, 0, 0), (0, 0, 5))))


def cam_part():
    """detent cam: keyed on the drive shaft's D, resting on its collar.  Local frame = the shaft's (notch along +x)"""
    p = Part("cam", "36", "Detent cam", SATIN_BLACK, bed="zmin", infill=100,
             notes="prints flat; slides down the drive shaft's D onto its collar (fits one way)")
    z0, z1 = CAM_Z
    p.boss(Circle(0, 0, CAM_R), z0, z1, "cam")
    notch = [(CAM_R - NOTCH_DEPTH, 0.0), (CAM_R + 2.0, -(NOTCH_DEPTH + 2.0)), (CAM_R + 2.0, NOTCH_DEPTH + 2.0)]
    p.cut(Poly(notch), z0 - 1, z1 + 1, "detent notch (knob 0 deg)")
    p.cut(ksh_section(grow=SNUG), z0 - 1, z1 + 1, "keyed bore (drive shaft D)",
          mouths=[(z1, 1, chamfer(0.3)), (z0, -1, chamfer(0.3))])
    return p.ref(axes=dict(AX_K=((0, 0, 0), (0, 0, 5))))

def bracket_part():
    """hangs under the deck round the key shaft: the bit turns in its cavity, the cam rests on its floor, the
    flexure arm's nose clicks into the cam's notch.  Local frame: origin on the key axis, world-aligned"""
    p = Part("key_bracket", "34", "Key bracket with flexure detent", GRAPHITE, bed="zmin", infill=60,
             notes="prints on its bottom face; the arm prints in the bed's plane (it flexes along the layers)")
    z0, z1 = BRK_Z
    pins = [polar(BRK_PIN_DIST, a) for a in BRK_PIN_ANG]
    p.boss(Circle(0, 0, BRK_R), z0, z1, "body")
    for k, q in enumerate(pins):
        p.boss(seg((0.0, 0.0), q, 9.0), z0, z1, f"pin ear {k + 1}")
        p.boss(Circle(q[0], q[1], 4.5), z0, z1, f"pin boss {k + 1}")
    p.cut(Circle(0, 0, BRK_CAV_R), z0 + BRK_FLOOR_T, z1 + 1, "cavity (bit and cam)")
    p.cut(Circle(0, 0, KSH_R + RUN), z0 - 1, z1 + 1, "key shaft bearing")
    # the flexure: a 1.2 beam on the chord ARM_DIST from the axis, standing on the bed, free of the floor (a slot
    # through the floor round it) except at its anchor in the wall
    u = np.array(polar(1.0, DETENT_ANG))
    v = np.array([-u[1], u[0]])
    s_free = 3.8
    s_slot = -math.sqrt(BRK_CAV_R ** 2 - ARM_DIST ** 2)          # the arm leaves the wall here
    slot = Poly([tuple(u * (ARM_DIST - ARM_T / 2 - 1.2) + v * s_slot), tuple(u * (ARM_DIST - ARM_T / 2 - 1.2) + v * 5.0),
                 tuple(u * (BRK_CAV_R + 2) + v * 5.0), tuple(u * (BRK_CAV_R + 2) + v * s_slot)])
    p.cut(Segment(0.0, 0.0, BRK_CAV_R, slot), z0 - 1, z0 + BRK_FLOOR_T + 0.5, "slot through the floor round the arm")
    a0 = u * (ARM_DIST - ARM_T / 2) - v * 9.5
    a1 = u * (ARM_DIST - ARM_T / 2) + v * s_free
    a2 = u * (ARM_DIST + ARM_T / 2) + v * s_free
    a3 = u * (ARM_DIST + ARM_T / 2) - v * 9.5
    p.boss(Poly([tuple(a0), tuple(a1), tuple(a2), tuple(a3)]), z0, z1, "flexure arm")
    nose_s = 0.0                          # on the notch's centre line at key 0
    # a blunt nose: 1.4 flat tip (the notch's V is 1.2 wide there, so in the notch the nose bears on both flanks,
    # still 0.1 preloaded: a firm, centred click), 3.2 wide where it joins the arm
    n0 = u * (ARM_DIST - ARM_T / 2 + 0.2) + v * (nose_s - 1.6)
    n1 = u * (ARM_DIST - ARM_T / 2 + 0.2) + v * (nose_s + 1.6)
    t0 = u * NOSE_TIP + v * (nose_s - 0.7)
    t1 = u * NOSE_TIP + v * (nose_s + 0.7)
    p.boss(Poly([tuple(n0), tuple(t0), tuple(t1), tuple(n1)]), z0, z1, "nose")
    for k, q in enumerate(pins):
        p.cut(Circle(q[0], q[1], PIN_HOLE_R), z0 - 1, z1 + 1, f"pin hole {k + 1}")
        p.cut(Circle(q[0], q[1], POCKET_R), z0 - 1, z1 - HOLE_IN, f"pin pocket {k + 1} (the lip clicks in it)")
    p.arm = dict(u=u, v=v, s_free=s_free, anchor_s=s_slot, nose_s=nose_s)
    return p.ref(axes=dict(AX_K=((0, 0, 0), (0, 0, 5))))


def knob_part():
    """fluted hand knob, keyed on the drive shaft's D and held down by a U-clip in the slot across its top (the slot
    doubles as the pointer: along the diagonal at the locks).  Local frame = the shaft's"""
    p = Part("knob", "35", "Knob (fluted, Ø30)", ACCENT, bed="zmin", infill=40,
             notes="prints on its bottom face, clip slot up; 4 walls, 40 % infill")
    z0, z1 = KNOB_Z
    p.boss(Circle(0, 0, KNOB_R), z0, z1, "knob", caps=dict(top=fillet(1.0), bottom=chamfer(BED_CHAMFER)))
    for k in range(FLUTES):
        q = polar(FLUTE_AT, 360.0 * (k + 0.5) / FLUTES)
        p.cut(Circle(q[0], q[1], FLUTE_R), z0 - 1, z1 + 1, f"grip flute {k + 1}")
    h = KNOB_SLOT_W / 2
    p.cut(rect(-KNOB_R - 2, -h, KNOB_R + 2, h), KNOB_SLOT_FLOOR, z1 + 1, "clip slot (and pointer)")
    p.cut(ksh_section(grow=SNUG), z0 - 1, z1 + 1, "keyed bore (drive shaft D)", mouths=[(z0, -1, chamfer(0.4))])
    return p.ref(axes=dict(AX_K=((0, 0, 0), (0, 0, 5))))

def clip_part():
    """U-clip for the rods' grooves: snaps on sideways, the 3.0 mouth passes the Ø4.6 groove by flexing its legs.
    Local origin on the rod axis, z 0 = the clip's underside"""
    p = Part("clip", "41", "U-clip for the rod tops and the knob", ACCENT, qty=3, spares=1, bed="zmin", infill=100,
             notes="prints flat; push it on sideways over the groove until it clicks")
    t = CLIP_T
    p.boss(RoundPoly(rect(-3.6, -13.0, 3.6, 4.5).pts, 1.2), 0.0, t, "body")
    p.cut(Circle(0, 0, GROOVE_R + 0.05), -1, t + 1, "seat")
    p.cut(rect(-(GROOVE_R + 0.05), -10.5, GROOVE_R + 0.05, 0.0), -1, t + 1, "channel")
    p.cut(rect(-1.5, -14.0, 1.5, -10.0), -1, t + 1, "mouth (3.0: the legs spread 0.8 to pass the groove)")
    return p.ref()


# ============================================================== tolerance coupon (print first)
# The D-keyed hub fit, bracketing SNUG: 0.20 / 0.25 / 0.30 per side (the first coupon's 0.00 / 0.05 / 0.10 jammed).  RUN 0.25 (snap pins in their
# holes, the eccentric discs in their rings) is proven (skill: print-design-rules, "Tolerance coupons"), so the pin
# and disc rows of the first coupon were dropped.
COUPON_T = 5.3                            # plate thickness, unchanged from the first (3-row) coupon


def coupon_plate():
    p = Part("coupon_plate", "90", "Tolerance coupon (D-keyed hub fit)", WHITE, bed="zmin", infill=60,
             notes="optional; holes marked by notches: 1 = 0.20, 2 = 0.25 (design), 3 = 0.30 per side")
    W, H = 42.0, 16.0
    p.boss(RoundPoly(rect(0, 0, W, H).pts, 2.0), 0.0, COUPON_T, "plate", caps=dict(top=fillet(0.6),
                                                                                    bottom=chamfer(BED_CHAMFER)))
    rows = []
    for j, dr in enumerate((-0.1, 0.0, 0.1)):
        x = 8.0 + 13.0 * j
        p.cut(d_section(ROD_R + SNUG + dr / 2, [(-90.0, ROD_FLAT + SNUG + dr / 2)], at=(x, 9.0)), -1,
              COUPON_T + 1, f"rod D hub SNUG{dr / 2:+.2f}")
        for m in range(j + 1):                  # notches on the near edge mark the hole
            p.cut(rect(x - 4.0 + 2.5 * m, -1, x - 3.2 + 2.5 * m, 1.2), COUPON_T - 0.6, COUPON_T + 1, f"mark {j + 1}.{m + 1}")
        rows.append(x)
    p.rows = rows
    return p.ref()


def coupon_peg():
    """a short piece of the rod: its D (hub fit) and its clip groove"""
    p = Part("coupon_peg", "91", "Coupon rod piece (D + groove)", SATIN_BLACK, bed="ymin", infill=100,
             notes="prints lying on its D flat, like the rods")
    p.boss(Circle(0, 0, ROD_R), 0.0, 10.0, "rod")
    p.boss(Circle(0, 0, GROOVE_R), 10.0, 10.0 + GROOVE_W, "groove")
    p.boss(Circle(0, 0, ROD_R), 10.0 + GROOVE_W, 13.0 + GROOVE_W, "end")
    p.cut(beyond(ROD_FLAT, -90.0), -1, 20, "print flat = D")
    return p.ref()



# ============================================================== assembly: instances and poses
class Instance:
    def __init__(self, name, part, group, frame):
        self.name, self.part, self.group, self.frame = name, part, group, frame


def pin_frame(head_face, direction):
    d = np.array(direction, float)
    d /= np.linalg.norm(d)
    ref = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
    ex = np.cross(ref, d)
    ex /= np.linalg.norm(ex)
    return Frame(np.array(head_face, float), np.stack([ex, np.cross(d, ex), d], axis=1))


def build():
    P = {}

    def add(p):
        P[p.name] = p
        return p
    add(top_plate())
    add(mid_plate())
    add(floor_part())
    add(centre_panel())
    for nm, num in (("E", "05"), ("W", "06"), ("N", "07"), ("S", "08")):
        add(panel_part(nm, num))
    add(tube_part("E", "11"))
    add(tube_part("W", "12"))
    add(rod_part("N", "13"))
    add(rod_part("S", "14"))
    add(shaft_part())
    for nm, num in (("E", "22"), ("W", "23"), ("N", "24"), ("S", "25")):
        add(ecc_part(nm, num))
    for nm, num in (("E", "26"), ("W", "27"), ("N", "28"), ("S", "29")):
        add(link_part(nm, num))
    add(gear_part("centre"))
    add(gear_part("key"))
    add(key_shaft_part())
    add(bracket_part())
    add(knob_part())
    add(cam_part())
    pin = add(pin_part(PIN_GRIP))
    clip = add(clip_part())
    for f in (coupon_plate, coupon_peg):
        add(f())

    I = []
    F0 = Frame()
    for nm in ("top_plate", "mid_plate", "floor", "centre_panel"):
        I.append(Instance(nm, P[nm], "frame", F0))
    I.append(Instance("key_bracket", P["key_bracket"], "frame", Frame((*KEY_XY, 0.0))))
    # pins of the frame: heads flush in their recesses, pointing down
    for k, (x, y) in enumerate(TALL_POSTS):
        I.append(Instance(f"pin_T{k + 1}", pin, "frame", pin_frame((x, y, PLATE_Z[1] - RECESS_D + PIN_HEAD_T + TOUCH),
                                                                   (0, 0, -1))))
    for k, (x, y) in enumerate(FLOOR_POSTS):
        I.append(Instance(f"pin_F{k + 1}", pin, "frame", pin_frame((x, y, MID_Z[1] - RECESS_D + PIN_HEAD_T + TOUCH),
                                                                   (0, 0, -1))))
    for k, a in enumerate(BRK_PIN_ANG):
        x, y = polar(BRK_PIN_DIST, a, *KEY_XY)
        I.append(Instance(f"pin_K{k + 1}", pin, "frame", pin_frame((x, y, PLATE_Z[1] - RECESS_D + PIN_HEAD_T + TOUCH),
                                                                   (0, 0, -1))))
    for k, (x, y) in enumerate(CS_POSTS):         # the centre panel's pins: heads proud on its top
        I.append(Instance(f"pin_C{k + 1}", pin, "frame", pin_frame((x, y, CENTRE_Z[1] + TOUCH + PIN_HEAD_T),
                                                                   (0, 0, -1))))
    # the central shaft group
    for nm in ("shaft", "gear_centre", "ecc_E", "ecc_W", "ecc_N", "ecc_S"):
        I.append(Instance(nm, P[nm], "shaft", F0))

    # the key group (frame = world rotated KEY_PSI + kappa about the key axis)
    for nm in ("key_shaft", "gear_key", "cam", "knob"):
        I.append(Instance(nm, P[nm], "key", F0))
    I.append(Instance("clip_K", clip, "key", Frame((0, 0, KSH_GROOVE_Z + 0.1), rot_z(math.radians(90.0)))))
    # axes: tube or rod + rocker, panel, pin (rides with the rocker), clip on the rods
    for nm, pp in PANELS.items():
        g = f"axis_{nm}"
        if pp["on"] == "tube":
            ax = "A" if pp["axis"] == AX_A else "B"
            I.append(Instance(f"tube_{ax}_{nm}", P[f"tube_{ax}_{nm}"], g, F0))
            pin_xy = polar(C_ROCK, ROCK_OPEN[nm])
        else:
            ax = "A" if pp["axis"] == AX_A else "B"
            I.append(Instance(f"rod_{ax}_{nm}", P[f"rod_{ax}_{nm}"], g, Frame(R=rot_z(math.radians(rod_frame_deg(nm))))))
            I.append(Instance(f"clip_{nm}", clip, g, Frame((0, 0, GROOVE_Z[nm] + 0.1))))
            pin_xy = polar(C_ROCK, ROCK_OPEN[nm])
        I.append(Instance(f"panel_{nm}", P[f"panel_{nm}"], g, F0))
        rz = rocker_z(LVL[nm])
        I.append(Instance(f"pin_{nm}", pin, g, pin_frame((pin_xy[0], pin_xy[1], rz[1] - RECESS_D + PIN_HEAD_T + TOUCH),
                                                         (0, 0, -1))))
        I.append(Instance(f"link_{nm}", P[f"link_{nm}"], f"link_{nm}", F0))
    return P, I


GROUPS_MOVING = ["shaft", "key"] + [f"axis_{nm}" for nm in PANELS] + [f"link_{nm}" for nm in PANELS]


def group_poses(theta=0.0):
    out = {"frame": Frame()}
    out["shaft"] = Frame(R=rot_z(math.radians(theta)))
    out["key"] = Frame((*KEY_XY, 0.0), rot_z(math.radians(KEY_PSI + key_angle(theta))))
    for nm, pp in PANELS.items():
        out[f"axis_{nm}"] = Frame((*pp["axis"], 0.0), rot_z(math.radians(panel_turn(nm, theta))))
        C = ecc_centre(nm, theta)
        Bp = rocker_pin(nm, theta)
        ang = math.atan2(Bp[1] - C[1], Bp[0] - C[0])
        out[f"link_{nm}"] = Frame((C[0], C[1], 0.0), rot_z(ang))
    return out


def instance_pose(inst, poses):
    return poses[inst.group].compose(inst.frame)


ASSEMBLY_PARTS = None      # every part in the assembly (the coupon is not)
COUPON = ("coupon_plate", "coupon_peg")

# ============================================================== assembly order (the guide and the step pictures)
# (title, instances added, what to do).  Built bottom-up, standing on the floor.  Every part only fits its own way.
ASSEMBLY_STEPS = [
    ("Gears on the floor", ["floor", "gear_centre", "gear_key"],
     "Put the big gear on the floor's middle boss and the small gear on the corner boss, timing dots up. Turn them "
     "until the two dots face each other across the mesh. Leave them there: this times the knob to the panels."),
    ("Mid plate", ["mid_plate", "pin_F1", "pin_F2", "pin_F3", "pin_F4", "pin_F5"],
     "Lower the mid plate onto the five floor posts (its bosses up) without turning the gears. Push a snap pin into "
     "each of the five holes over the posts until it clicks; the heads sit flush."),
    ("Central shaft", ["shaft"],
     "Drop the central shaft through the mid plate's middle hole. Turn it slowly until its D drops "
     "into the big gear, then on into the floor pocket. Don't turn the gears doing it."),
    ("Level 4: eccentric S, rod B", ["ecc_S", "link_S", "rod_B_S", "pin_S"],
     "Slip strap S's ring over eccentric S (4 dots) from the dotted side, under its flange. Slide the pair down the "
     "shaft, dots down: the D fits one way only. Stand rod B (rocker S) in the mid plate's boss B. Swing the rocker "
     "over the strap's end and push a snap pin down through both until it clicks."),
    ("Level 3: eccentric N, rod A", ["ecc_N", "link_N", "rod_A_N", "pin_N"],
     "The same with eccentric N (3 dots) and strap N, and rod A (rocker N) in boss A. Pin rocker N to strap N."),
    ("Level 2: eccentric W, tube B", ["ecc_W", "link_W", "tube_B_W", "pin_W"],
     "Eccentric W (2 dots) with strap W down the shaft. Slide tube B (rocker W, collar up) down over rod B until it "
     "rests on the rod's collar. Pin rocker W to strap W."),
    ("Level 1: eccentric E, tube A", ["ecc_E", "link_E", "tube_A_E", "pin_E"],
     "Eccentric E (1 dot) with strap E down the shaft. Slide tube A (rocker E) down over rod A. Pin rocker E to "
     "strap E."),
    ("Drive shaft, cam and bracket", ["key_shaft", "cam", "key_bracket"],
     "Drop the drive shaft, foot first, through the key bracket until its collar sits on the bracket's floor. Slide "
     "the detent cam down the shaft's D onto the collar (it fits one way); the flexure arm clicks into its notch. "
     "Lower both through the mid plate's corner boss and turn the shaft until its D drops into the small gear and "
     "the floor pocket. The bracket can rest on the boss for now."),
    ("Deck", ["top_plate", "pin_T1", "pin_T2", "pin_T3", "pin_T4", "pin_K1", "pin_K2"],
     "Lower the deck over the central shaft, the drive shaft and the two tubes onto the four tall posts and pin it (4 pins). Lift the key "
     "bracket up under the deck's corner, turn it until its pin holes line up and pin it from the top (2 pins)."),
    ("Centre panel", ["centre_panel", "pin_C1", "pin_C2"],
     "Lay the centre panel on its two standoffs and pin it (2 pins, heads stay on top). It also keeps the central "
     "shaft from lifting."),
    ("Panels E and W", ["panel_E", "panel_W"],
     "Slide panel E's hub down onto tube A and panel W's onto tube B. The D only lets each go on pointing outward "
     "(open)."),
    ("Panels N and S, clips", ["panel_N", "panel_S", "clip_N", "clip_S"],
     "Slide panel N's hub onto rod A and panel S's onto rod B, then push a U-clip sideways onto each rod's groove "
     "until it clicks."),
    ("The knob", ["knob", "clip_K"],
     "Slide the knob down the drive shaft's D (it fits one way) until it rests on the deck's boss. Push the third "
     "U-clip into the slot across the knob's top, open end first, until it clicks onto the shaft's groove. Turn the "
     "knob one full turn clockwise: the panels fold onto the centre panel and the detent clicks. Turn it again to open."),
]
RHO = {"PETG": 1.27e-3, "PLA": 1.24e-3}


def mass_g_of(V, part):
    return V * RHO.get(part.material, 1.27e-3) * (1.0 if part.infill >= 100 else 0.55)


if __name__ == "__main__":
    P, I = build()
    for p in P.values():
        print(p.file, p.title, len(p.features))
    print("instances", len(I))
    print("levels", [(nm, rocker_z(LVL[nm]), link_z(LVL[nm]), ecc_z(LVL[nm])) for nm in LEVELS])
    print("mid", MID_Z, "gear", GEAR_Z, "floor", FLOOR_Z, "foot", SHAFT_FOOT, "pocket", POCKET_BOTTOM)
    for nm in PANELS:
        print(nm, "open rocker", round(ROCK_OPEN[nm], 2), "turn at 180:", round(panel_turn(nm, 180.0), 4))
