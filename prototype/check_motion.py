"""Pinwheel prototype - pure-Python checks (no SolidWorks).  Writes check_report.txt / .json.

  1. kinematics  - the brief's verify_pinwheel.py, extended: every panel 0 -> +-90 deg monotonic and back, final
                   centres on the centre panel, crank x coupler = 0 at both locks, transmission angle, branch steady,
                   the knob's turn (2 x the shaft, one full turn per stroke)
  2. clearances  - 3-D, real parts, over a full shaft turn (4 deg steps, 0.5 deg through both locks): every pair of
                   parts that could meet.  In-plane >= MIN_CLEAR, layer gaps >= PLAY, bearings >= RUN - 0.06, resting
                   faces >= TOUCH - 0.01, the detent's designed preload, gear teeth not overlapping
  2b settled gaps  the same layer gaps once every resting face has closed (design.SETTLE) and every printed
                   height in the chain is STACK_TOL off: nothing pinned down may pinch what turns under it
  3. gears       - backlash, no overlap through a tooth pitch, contact ratio
  4. locks       - every keyed joint: it must lock (depth >= 1.0); how far it turns before it bears, as drawn and as printed
  5. detent      - the cam's rim is whole outside its notch (the nose never drops off it); the detent nose sits in the
                   notch there
  6. walls       - thinnest wall of every printed part (pins excluded: proven geometry)
  7. print rules - edge treatments against the print orientation; overhang as printed, without and with treatments
  8. snaps       - strain of the U-clip's legs and the detent arm (the pin is the skill's proven one)
  9. strength    - load cases: 10 N at the knob's rim with one panel jammed (the skill's rule), and 2 N on a panel tip
 10. envelope    - the swept bounding box against about 150 x 150 x 100
 11. volumes     - each part plain / sketch-treated / treated, and the edge treatments' volume (build_solidworks.py
                   compares SolidWorks's with these)
"""
import json
import math
import os
import time

import numpy as np

import design as D
import geom as G

HERE = os.path.dirname(os.path.abspath(__file__))
SIN46 = math.sin(math.radians(46.0))
OUT, FAILS, LINES, WARNS = {}, [], [], []


def say(s=""):
    print(s, flush=True)
    LINES.append(s)


def fail(name, why):
    FAILS.append(name)
    say(f"  FAIL {name}: {why}")


def warn(name, why):
    WARNS.append(f"{name}: {why}")
    say(f"  NOTE {name}: {why}")


# ============================================================== 1. kinematics
def kinematics():
    say("1. Kinematics (d = 30 mm: ground 42.43, crank 10.98, coupler 40.98, rocker 15.53)")
    th = np.arange(0.0, 360.0001, 0.25)
    rows = {}
    for nm, pp in D.PANELS.items():
        turns = np.array([D.panel_turn(nm, t) for t in th])
        s = pp["sign"]
        half = len(th) // 2
        mono1 = bool(np.all(np.diff(turns[:half + 1] * s) >= -1e-9))
        mono2 = bool(np.all(np.diff(turns[half:] * s) <= 1e-9))
        end = D.panel_turn(nm, 180.0)
        # final centre
        ax = np.array(pp["axis"])
        c0 = np.array(pp["centre"]) - ax
        a = math.radians(end)
        cen = ax + np.array([math.cos(a) * c0[0] - math.sin(a) * c0[1], math.sin(a) * c0[0] + math.cos(a) * c0[1]])
        # dead centre: crank x coupler at 0 and 180
        cross = []
        for t in (0.0, 180.0):
            C = D.ecc_centre(nm, t)
            Bp = D.rocker_pin(nm, t)
            cp = Bp - C
            cross.append(abs(C[0] * cp[1] - C[1] * cp[0]) / (np.linalg.norm(C) * np.linalg.norm(cp)))
        mus, jump, prev = [], 0.0, None
        for t in th:
            C = D.ecc_centre(nm, t)
            Bp = D.rocker_pin(nm, t)
            v1, v2 = C - Bp, ax - Bp
            mu = math.degrees(math.acos(float(np.dot(v1, v2) / np.linalg.norm(v1) / np.linalg.norm(v2))))
            mus.append(min(mu, 180 - mu))
            if prev is not None:
                jump = max(jump, float(np.linalg.norm(Bp - prev)))
            prev = Bp
        ok = (mono1 and mono2 and abs(abs(end) - 90.0) < 1e-6 and np.linalg.norm(cen) < 1e-6 and max(cross) < 1e-9
              and min(mus) > 40.0 and jump < 0.2)
        rows[nm] = dict(end=end, mono_out=mono1, mono_back=mono2, final_centre=cen.tolist(), cross=cross,
                        min_transmission=min(mus), max_step_mm=jump, ok=ok)
        say(f"  {nm}: 0 -> {end:+.4f} deg at shaft 180, monotonic {mono1}/{mono2}, lands at ({cen[0]:+.1e}, "
            f"{cen[1]:+.1e}), crank x coupler {cross[0]:.1e} / {cross[1]:.1e} (0 = toggle lock), min transmission "
            f"{min(mus):.1f} deg  {'PASS' if ok else 'FAIL'}")
        if not ok:
            fail(f"kinematics {nm}", "see the line above")
    k180 = D.key_angle(180.0)
    say(f"  knob: {k180:+.0f} deg per stroke (one full clockwise turn folds, the next one opens)")
    OUT["kinematics"] = rows


# ============================================================== 2. clearances
STEP = {"top_plate": 0.8, "mid_plate": 0.8, "floor": 0.8}
RUNNING = {  # radial bearings and running fits: need RUN - 0.06
    ("tube_A_E", "top_plate"), ("tube_B_W", "top_plate"), ("rod_A_N", "tube_A_E"), ("rod_B_S", "tube_B_W"),
    ("rod_A_N", "mid_plate"), ("rod_B_S", "mid_plate"), ("shaft", "top_plate"), ("shaft", "mid_plate"),
    ("key_shaft", "key_bracket"), ("key_shaft", "mid_plate"), ("key_shaft", "floor"),
    ("link_E", "ecc_E"), ("link_W", "ecc_W"), ("link_N", "ecc_N"), ("link_S", "ecc_S"),
    ("pin_E", "link_E"), ("pin_W", "link_W"), ("pin_N", "link_N"), ("pin_S", "link_S"), ("key_shaft", "top_plate"),
}
REST = {  # faces resting on each other by gravity, modelled TOUCH apart
    ("panel_E", "top_plate"), ("panel_W", "top_plate"), ("panel_N", "panel_E"), ("panel_S", "panel_W"),
    ("rod_A_N", "tube_A_E"), ("rod_B_S", "tube_B_W"), ("shaft", "floor"), ("ecc_S", "mid_plate"),
    ("ecc_E", "ecc_W"), ("ecc_W", "ecc_N"), ("ecc_N", "ecc_S"), ("clip_N", "panel_N"), ("clip_S", "panel_S"),
    ("key_shaft", "key_bracket"), ("gear_centre", "floor"), ("gear_key", "floor"), ("knob", "top_plate"), ("clip_K", "knob"),
}
DETENT = ("cam", "key_bracket")
GEAR_PAIR = ("gear_centre", "gear_key")


def key2(a, b):
    return (a, b) if (a, b) in RUNNING | REST or (a, b) == DETENT or (a, b) == GEAR_PAIR else (b, a)


KEYED = {  # keyed or clipped together (SNUG 0.25 / groove per side): positive, sampled to within 0.03
    ("panel_E", "tube_A_E"), ("panel_W", "tube_B_W"), ("panel_N", "rod_A_N"), ("panel_S", "rod_B_S"),
    ("ecc_E", "shaft"), ("ecc_W", "shaft"), ("ecc_N", "shaft"), ("ecc_S", "shaft"), ("gear_centre", "shaft"),
    ("gear_key", "key_shaft"), ("clip_N", "rod_A_N"), ("clip_S", "rod_B_S"), ("knob", "key_shaft"),
    ("cam", "key_shaft"), ("clip_K", "key_shaft"), ("clip_K", "knob"),
}
GROUP_OF = {}


def need_for(a, b, nz):
    if (a, b) in KEYED or (b, a) in KEYED:
        return 0.02, "keyed fit"
    k = key2(a, b)
    if k not in (DETENT, GEAR_PAIR) and k not in RUNNING and GROUP_OF.get(a) == GROUP_OF.get(b):
        return D.TOUCH - 0.01, "fastened together"
    if k == DETENT:
        return -(0.4 + 0.05), "detent preload"
    if k == GEAR_PAIR:
        return 0.0, "gear teeth (see 3)"
    if k in REST:
        return D.TOUCH - 0.01, "resting faces"
    if k in RUNNING:
        return D.RUN - 0.06, "running fit"
    if abs(nz) > 0.5:                     # faces apart in height (corners included)
        return D.PLAY - 0.01, "layer gap"
    return D.MIN_CLEAR, "in-plane"


def world_box(inst):
    lo, hi = inst.part.box
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    W = inst.frame.apply(corners)
    return W[:, 2].min(), W[:, 2].max()


def poses_list():
    th = list(np.arange(0.0, 360.0, 4.0))
    for c in (0.0, 180.0):
        th += [c + d for d in np.arange(-3.0, 3.01, 0.5) if abs(d) > 1e-9]
    return sorted({round(t % 360.0, 3) for t in th})


def clearance_check(P, I):
    say("\n2. Clearances over a full shaft turn (3-D, real parts; 4 deg steps, 0.5 deg through both locks)")
    t0 = time.time()
    by = {i.name: i for i in I}
    GROUP_OF.update({i.name: i.group for i in I})
    pts = {n: by[n].part.surface(STEP.get(by[n].part.name, 0.45 if not by[n].part.name.startswith("pin") else 0.3))
           for n in by}
    zr = {n: world_box(by[n]) for n in by}
    names = list(by)
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if zr[a][1] + 1.0 < zr[b][0] or zr[b][1] + 1.0 < zr[a][0]:
                continue
            pairs.append((a, b))
    say(f"  {len(names)} parts, {len(pairs)} pairs overlap in height")
    best = {}
    TH = poses_list()

    def measure(a, b, Fa, Fb):
        out = (math.inf, None, 0.0, None)
        for x, y, Fx, Fy in ((a, b, Fa, Fb), (b, a, Fb, Fa)):
            L = Fy.inv_apply(Fx.apply(pts[x]))
            lo, hi = by[y].part.box
            m = np.all((L >= lo - 1.5) & (L <= hi + 1.5), axis=1)
            if not m.any():
                continue
            Lm = L[m]
            d = by[y].part.sd(Lm)
            k = int(np.argmin(d))
            if d[k] < out[0]:
                q = Lm[k]
                # direction to the other part's nearest surface sample (true at corners, where sd's gradient isn't)
                Py = pts[y]
                near = Py[int(np.argmin(np.einsum("ij,ij->i", Py - q, Py - q)))]
                v = q - near
                n = Fy.R @ (v / max(np.linalg.norm(v), 1e-12))
                nz = float(n[2])
                vz = float((Fy.R @ v)[2])
                if abs(vz) >= D.PLAY - 0.02:      # a whole layer gap apart in height
                    nz = 1.0
                out = (float(d[k]), Fy.apply(q[None])[0].round(2).tolist(), nz, x if vz > 0 else y)
        return out
    for t in TH:
        poses = D.group_poses(t)
        F = {n: D.instance_pose(by[n], poses) for n in by}
        for a, b in pairs:
            if by[a].group == by[b].group and t != 0.0:
                continue
            ca = F[a].apply(by[a].part.centre[None])[0]
            cb = F[b].apply(by[b].part.centre[None])[0]
            if np.hypot(*(ca - cb)[:2]) > by[a].part.radius + by[b].part.radius + 1.5:
                continue
            d, where, nz, upper = measure(a, b, F[a], F[b])
            if d == math.inf:
                continue
            need, kind = need_for(a, b, nz)
            margin = d - need
            if (a, b) not in best or margin < best[(a, b)]["margin"]:
                best[(a, b)] = dict(a=a, b=b, d=d, need=need, kind=kind, theta=float(t), at=where, nz=nz,
                                    margin=margin, upper=upper)
    rows = sorted(best.values(), key=lambda r: r["margin"])
    nbad = 0
    for r in rows:
        ok = r["margin"] >= 0
        if not ok:
            nbad += 1
        if not ok or r["margin"] < 0.6:
            say(f"  {'PASS' if ok else 'FAIL'} {r['a']:14s} / {r['b']:14s} closest {r['d']:+.3f} at shaft "
                f"{r['theta']:5.1f} deg ({r['kind']}, need {r['need']:+.2f}) at {r['at']}")
        if not ok:
            fail(f"clearance {r['a']}/{r['b']}", f"{r['d']:.3f} < {r['need']:.2f} at shaft {r['theta']}")
    say(f"  ... {len(rows)} pairs met within reach; {len(rows) - nbad} pass, the rest (margin >= 0.6) not listed "
        f"({time.time() - t0:.0f} s)")
    OUT["clearances"] = rows
    settle_check(rows)


def settle_judge(d, upper, lower):
    """a layer gap d drawn between `upper` and the part under it, once every resting face has closed (design.SETTLE):
    (settled gap, worst case with every printed height in the two chains STACK_TOL off, upper held down?, ok)"""
    dzu, cu = D.settled(upper)
    dzl, cl = D.settled(lower)
    hangs = upper in D.SETTLE and D.SETTLE[upper][1] == 0.0
    cu = cu if hangs else cu[:-1]          # a resting part's bottom is its own base: its height doesn't count
    # the parts both chains stand on cancel, except the one where they part (two different faces of it)
    k = 0
    while k < min(len(cu), len(cl)) and cu[k] == cl[k]:
        k += 1
    parts = set(cu[max(k - 1, 0):]) | set(cl[max(k - 1, 0):])
    s = d + dzu - dzl
    worst = s - D.STACK_TOL * len(parts)
    held = upper in D.HELD_DOWN
    # pinned parts must keep PLAY once settled and never close even at the worst case: they would pinch what turns
    # under them.  A part that only rests by gravity rides up if it is touched: it must not settle onto the other
    ok = (s >= D.PLAY - 0.01 and worst >= 0.0) if held else s >= 0.0
    return s, worst, len(parts), held, ok


def settle_check(rows):
    say("\n2b. Layer gaps once assembled: resting faces (drawn TOUCH apart) closed, printed heights +-"
        f"{D.STACK_TOL} each")
    known = set(D.SETTLE) | {"floor"}
    # self-test: the central shaft as it was drawn before 13 Dec 2026 (0.4 under the centre panel) must fail
    s, worst, n, held, ok = settle_judge(D.GAP, "centre_panel", "shaft")
    say(f"  self-test, the old shaft (0.40 drawn under the centre panel): settled {s:.2f}, worst {worst:+.2f} over "
        f"{n} parts -> {'caught' if not ok else 'NOT CAUGHT'}")
    if ok:
        fail("settled gaps", "the self-test case passed")
    out, nbad = [], 0
    for r in rows:
        if r["kind"] != "layer gap" or r["a"] not in known or r["b"] not in known or not r.get("upper"):
            continue
        up = r["upper"]
        lo = r["b"] if up == r["a"] else r["a"]
        s, worst, n, held, ok = settle_judge(r["d"], up, lo)
        out.append(dict(upper=up, lower=lo, drawn=r["d"], settled=s, worst=worst, parts=n, held=held, ok=ok,
                        theta=r["theta"]))
    out.sort(key=lambda x: x["worst"])
    for x in out:
        if not x["ok"] or x["worst"] < 0.3:
            say(f"  {'PASS' if x['ok'] else 'FAIL'} {x['upper']:14s} over {x['lower']:14s} drawn {x['drawn']:.2f}, "
                f"settled {x['settled']:.2f}, worst {x['worst']:+.2f} ({x['parts']} printed heights; "
                f"{'pinned down' if x['held'] else 'rests by gravity'})")
        if not x["ok"]:
            nbad += 1
            fail(f"settled gap {x['upper']}/{x['lower']}", f"settled {x['settled']:.2f}, worst {x['worst']:+.2f}")
    say(f"  ... {len(out)} layer gaps between parts that settle (rods, tubes, straps and pins hang or float: left "
        f"out); {len(out) - nbad} pass, those with worst >= 0.3 not listed")
    OUT["settled_gaps"] = out


# ============================================================== 3. gears
def gear_check(P):
    say("\n3. Gears (m 1.5, 20 deg, z60 on the central shaft, z30 on the key shaft)")
    gc, gk = P["gear_centre"], P["gear_key"]
    kx, ky = D.KEY_XY

    def outline(part, step=0.05):
        us, vs = [], []
        for tth in part.teeth:
            u, v = tth.boundary(step)
            us.append(u)
            vs.append(v)
        return np.concatenate(us), np.concatenate(vs)
    uk, vk = outline(gk)
    uc, vc = outline(gc)

    def sd_gear(part, u, v):
        d = np.hypot(u, v) - part.root_r
        for tth in part.teeth:
            d = np.minimum(d, tth.sd(u, v))
        return d

    def gap(theta, dk=0.0):
        """min distance key-gear teeth -> centre gear and back, at shaft theta with the key gear turned dk extra"""
        a = math.radians(D.KEY_PSI + D.key_angle(theta) + dk)
        b = math.radians(-theta)
        # key teeth to world, then to centre-gear local
        xw = kx + math.cos(a) * uk - math.sin(a) * vk
        yw = ky + math.sin(a) * uk + math.cos(a) * vk
        xl = math.cos(b) * xw - math.sin(b) * yw
        yl = math.sin(b) * xw + math.cos(b) * yw
        m = np.hypot(xl - kx * math.cos(b) + ky * math.sin(b), 0) >= 0   # all
        d1 = sd_gear(gc, xl[m], yl[m]).min()
        # centre teeth to key local
        xw = math.cos(-b) * uc - math.sin(-b) * vc
        yw = math.sin(-b) * uc + math.cos(-b) * vc
        xl = math.cos(-a) * (xw - kx) - math.sin(-a) * (yw - ky)
        yl = math.sin(-a) * (xw - kx) + math.cos(-a) * (yw - ky)
        near = np.hypot(xl, yl) < gk.tip_r + 1
        d2 = sd_gear(gk, xl[near], yl[near]).min() if near.any() else 9.0
        return float(min(d1, d2))
    mins = []
    for t in np.arange(0.0, 6.0001, 0.1):
        mins.append(gap(t))
    ok_overlap = min(mins) > 0.0

    def free_turn(theta, sign):
        lo, hi = 0.0, 5.0
        for _ in range(30):
            m = 0.5 * (lo + hi)
            if gap(theta, sign * m) > 0.0:
                lo = m
            else:
                hi = m
        return lo
    bl = []
    for t in (0.0, 1.5, 3.0, 4.5):
        tot = free_turn(t, +1) + free_turn(t, -1)
        bl.append(math.radians(tot) * (D.GEAR_M * D.Z_KEY / 2))
    rp1, rp2 = D.GEAR_M * D.Z_CENTRE / 2, D.GEAR_M * D.Z_KEY / 2
    pa = math.radians(20)
    rb1, rb2 = rp1 * math.cos(pa), rp2 * math.cos(pa)
    ra1, ra2 = rp1 + D.GEAR_M, rp2 + D.GEAR_M
    cr = (math.sqrt(ra1 ** 2 - rb1 ** 2) + math.sqrt(ra2 ** 2 - rb2 ** 2) - D.KEY_DIST * math.sin(pa)) / \
         (math.pi * D.GEAR_M * math.cos(pa))
    ok = ok_overlap and 0.15 <= min(bl) and max(bl) <= 0.45 and cr > 1.2
    say(f"  centre distance {D.KEY_DIST:.2f} = 1.5 x (60 + 30) / 2; closest tooth gap through a pitch "
        f"{min(mins):.3f} mm (no overlap: {ok_overlap}); backlash at the pitch circle {min(bl):.2f}..{max(bl):.2f} mm "
        f"(design {D.BACKLASH}); contact ratio {cr:.2f}  {'PASS' if ok else 'FAIL'}")
    if not ok:
        fail("gears", "overlap, backlash or contact ratio out of range")
    OUT["gears"] = dict(min_gap=min(mins), backlash=bl, contact_ratio=cr, ok=ok)


# ============================================================== 4. locks (keyed joints)
def lock_check():
    say("\n4. Keyed joints: they must lock (locking depth >= 1.0); free turn before the key bears, as drawn and as printed")
    rows = []

    def play(inner, outer, step=0.05):
        u, v = inner.boundary(step)

        def bears(a):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            return np.max(outer.sd(c * u - s * v, s * u + c * v)) > 0.0
        out = []
        for sgn in (1, -1):
            lo, hi = 0.0, 30.0
            if not bears(sgn * hi):
                out.append(math.inf)
                continue
            for _ in range(40):
                m = 0.5 * (lo + hi)
                if bears(sgn * m):
                    hi = m
                else:
                    lo = m
            out.append(lo)
        return out
    S = D.SNUG
    cases = [
        ("central shaft D in eccentrics / centre gear", D.shaft_section(), D.shaft_section(grow=S),
         D.SHAFT_R - D.SHAFT_KEY),
        ("drive shaft D in the key gear, knob and cam", D.ksh_section(), D.ksh_section(grow=S), D.KSH_R - D.KSH_KEY),
        ("rod D in the N / S hubs", D.d_section(D.ROD_R, [(-90.0, D.ROD_FLAT)]),
         D.d_section(D.ROD_R + S, [(-90.0, D.ROD_FLAT + S)]), D.ROD_R - D.ROD_FLAT),
        ("tube D in the E / W hubs", D.d_section(D.TUBE_R, [(0.0, D.TUBE_FLAT)]),
         D.d_section(D.TUBE_R + S, [(0.0, D.TUBE_FLAT + S)]), D.TUBE_R - D.TUBE_FLAT),

    ]
    # The fit is the user's proven 0.25 per side (a 0.05 coupon jammed).  It must lock (finite turn, depth >= 1.0);
    # the free turn is reported, not judged: as drawn, and as printed (the coupon's 0.10 hole barely took the D, so
    # holes print ~0.10 a side small: ~0.15 left of 0.25).  For the panel hubs it is shown at the far corner.
    far = D.G_LEN + D.PANEL_H * math.sqrt(2)
    printed = max(S - 0.10, 0.0) / S
    for name, inner, outer, depth in cases:
        a, b = play(inner, outer)
        ok = math.isfinite(a) and math.isfinite(b) and depth >= 1.0
        rows.append(dict(joint=name, plus=a, minus=b, printed=a * printed, depth=depth, ok=ok))
        corner = (f"; panel far corner +-{far * math.radians(a):.1f} mm (+-{far * math.radians(a * printed):.1f} printed)"
                  if "hub" in name else "")
        say(f"  {name:42s} turns {a:.2f} / {b:.2f} deg before bearing (~{a * printed:.1f} printed), locking depth "
            f"{depth:.2f}{corner}  {'PASS' if ok else 'FAIL'}")
        if not ok:
            fail(f"lock {name}", "does not lock or too shallow")
    worst = max(r["plus"] for r in rows)
    warn("keyed play", f"keyed joints turn up to {worst:.1f} deg before bearing at the 0.25 fit "
                       f"(~{worst * printed:.1f} printed)")
    # proof both ways: a round hub on the D would turn freely
    a, b = play(D.d_section(D.ROD_R, [(-90.0, D.ROD_FLAT)]), G.Circle(0, 0, D.ROD_R + S))
    proof = a == math.inf and b == math.inf
    say(f"  self-test: the rod D in a plain round bore turns freely ({proof})")
    if not proof:
        fail("lock self-test", "a round bore should not hold the D")
    OUT["locks"] = rows


# ============================================================== 5. detent
def ward_check(P):
    say("\n5. The detent: a whole cam rim, and the nose in the notch at knob 0")
    # the nose rides the cam's rim all the way round, so the rim must be whole outside the notch (the first design's
    # cam, on the drive shaft, was cut by the shaft's print flat over 135 deg: the nose dropped off and caught)
    cam = P["cam"]
    zc = 0.5 * (D.CAM_Z[0] + D.CAM_Z[1])
    mouth = math.degrees(math.atan2(D.NOTCH_DEPTH + 2.0, 2.0)) + 1.0
    angs = [a for a in np.arange(-180.0, 180.0, 0.5) if abs(a) > mouth]
    pts = np.array([[(D.CAM_R - 0.05) * math.cos(math.radians(a)), (D.CAM_R - 0.05) * math.sin(math.radians(a)), zc]
                    for a in angs])
    gaps = [a for a, v in zip(angs, cam.sd(pts)) if v > 0]
    ok0 = not gaps
    say(f"  cam rim whole at r {D.CAM_R - 0.05:.2f} outside the notch (+-{mouth:.0f} deg): {ok0}"
        + (f"; missing at {gaps[0]:.0f}..{gaps[-1]:.0f} deg" if gaps else "") + f"  {'PASS' if ok0 else 'FAIL'}")
    if not ok0:
        fail("detent cam rim", "the nose drops off the cam's rim")
    # self-test: the first design's cam (cut by a print flat at 3.5) must fail this
    old = G.Part("t", "t", "t", (0, 0, 0))
    old.boss(G.Circle(0, 0, D.CAM_R), D.CAM_Z[0], D.CAM_Z[1], "cam")
    old.cut(D.beyond(D.KSH_PFLAT, -90.0), D.CAM_Z[0] - 1, D.CAM_Z[1] + 1, "print flat")
    proof = bool(np.any(old.sd(pts) > 0))
    say(f"  self-test: a cam cut by the shaft's print flat is caught ({proof})")
    if not proof:
        fail("detent self-test", "the rim check misses a flattened cam")
    half, other = 0.0, False    # detent: nose tip vs cam rim and notch
    brk = P["key_bracket"]
    arm = brk.arm
    nose = arm["u"] * D.NOSE_TIP + arm["v"] * arm["nose_s"]          # bracket-local = world-aligned, key axis origin
    r = float(np.linalg.norm(nose))
    say(f"  detent nose tip at r {r:.2f}: {D.CAM_R - r:.2f} into the cam's rim (preload, the arm bends), clear of the "
        f"notch's bottom (r {D.CAM_R - D.NOTCH_DEPTH:.2f}) at knob 0")
    # where is the notch relative to the nose at key 0?  nose direction vs notch direction (key-shaft +x, KEY_PSI)
    nd = math.degrees(math.atan2(nose[1], nose[0]))
    off = (nd - D.KEY_PSI + 180) % 360 - 180
    ok2 = abs(off) < 12.0
    # the arm's own angle offset along the notch: the nose sits nose_s along the chord, at angle atan(nose_s / r)
    say(f"  the nose sits {off:+.1f} deg from the notch's centre line at knob 0 (inside its +-{math.degrees(math.atan(2.0 / D.CAM_R)):.0f} deg mouth: {ok2})")
    if not ok2:
        fail("detent", "the nose misses the notch at knob 0")
    OUT["ward"] = dict(rim_whole=ok0, nose_r=r, nose_off_deg=off)


# ============================================================== 6. walls
def printed(P, with_pins=False):
    return [p for p in P.values() if p.printed and (with_pins or not p.name.startswith("pin_"))]


def wall_check(P):
    say("\n6. Thinnest wall (rays inward from every surface sample; pins excluded, proven geometry)")
    rows = []
    for p in printed(P):
        big = p.radius > 40
        w, at = p.min_wall(step=1.0 if big else 0.4, reach=5.0, ds=0.05)
        ok = w >= D.MIN_WALL - 0.02
        rows.append(dict(part=p.name, wall=w, at=at, ok=ok))
        say(f"  {p.name:14s} {w:.2f} mm at {at}  {'PASS' if ok else 'FAIL'}")
        if not ok:
            fail(f"wall {p.name}", f"{w:.2f} < {D.MIN_WALL}")
    OUT["walls"] = rows


# ============================================================== 7. print rules and overhang
def cap_class(p, f, R, lo, normal_local, w):
    n = R @ normal_local
    i, j, k = f.idx
    c = [0.0, 0.0, 0.0]
    c[i], c[j], c[k] = 0.5 * (f.ub[0] + f.ub[2]), 0.5 * (f.ub[1] + f.ub[3]), w
    z = float((R @ np.array(c))[2] - lo[2])
    if n[2] < -0.99:
        return "bed" if z < 0.01 else "down", n
    if n[2] < -0.7:
        return "down", n
    return ("up" if n[2] > 0.7 else "side"), n


def axis_vec(f):
    v = np.zeros(3)
    v[f.idx[2]] = 1.0
    return v


def rule_check(P):
    say("\n7a. Edge treatments against the print orientation")
    rows = []
    for p in printed(P):
        R, lo, hi = p.print_frame()
        for f in p.features:
            ax = axis_vec(f)
            items = []
            if f.op == "boss":
                for cap, prof in f.caps.items():
                    w = f.w1 if cap == "top" else f.w0
                    cls, n = cap_class(p, f, R, lo, ax if cap == "top" else -ax, w)
                    items.append((cap, prof, cls))
            for wf, side, prof in f.mouths:
                cls, n = cap_class(p, f, R, lo, side * ax, wf)
                items.append(("mouth", prof, cls))
            for where, prof, cls in items:
                ok, why = True, ""
                rounds_cap = prof.kind == "fillet" or (prof.kind == "facet" and prof.round in ("both", "cap"))
                if cls in ("bed", "down") and rounds_cap:
                    ok, why = False, f"{prof} on a {cls} edge"
                if f.op == "boss" and len(f.shapes) > 1:
                    ok, why = False, "a treated feature must be one shape"
                reach_all = sum(q.reach for q in f.caps.values()) + 0.5
                if f.op == "boss" and reach_all > f.w1 - f.w0 + 1e-9:
                    ok, why = False, f"treatments don't fit the {f.w1 - f.w0:g} thickness"
                for s in f.shapes:
                    if s.kind == "rpoly" and f.op == "boss" and prof.reach + prof.rf + 0.5 > s.r + 1e-9:
                        ok, why = False, f"{prof} runs round a vertical R{s.r:g}"
                rows.append(dict(part=p.name, feature=f.label, where=where, profile=repr(prof), faces=cls, ok=ok, why=why))
                if not ok:
                    fail(f"rule {p.name}/{f.label}/{where}", why)
    say(f"  {len(rows)} treated outlines, {sum(not r['ok'] for r in rows)} break a rule")
    OUT["rules"] = rows


UNSUPPORTED_TOL = 1.0     # mm2 of unsupported flat underside allowed per part (sampling noise)


def overhang_check(P):
    say(f"\n7b. Overhang as printed (mm2 projected), without -> with treatments.  steep = sloped/curved underside, "
        f"reported only (the first ~0.7 mm over a D flat is the proven pin printing); flat = bridges (spans <= "
        f"{G.BRIDGE_MAX:g} mm between supports, or ledges <= {G.CANTILEVER_MAX:g} mm off one) + unsupported "
        f"(FAIL over {UNSUPPORTED_TOL:g} mm2); FAIL too if the treatments add area")
    rows = []
    for p in printed(P):
        big = p.radius > 40
        kw = dict(h=0.6, dz=0.15) if big else dict(h=0.2, dz=0.1)
        has_t = any(f.caps or f.mouths for f in p.features)
        if has_t:
            with G.treatments(False, False):
                o0 = p.overhang(**kw)
        o1 = p.overhang(**kw)
        if has_t:
            tol = lambda a: 0.25 + 0.01 * a
            ok_t = o1["overhang"] <= o0["overhang"] + tol(o0["overhang"]) and o1["ceiling"] <= o0["ceiling"] + tol(o0["ceiling"])
        else:
            o0, ok_t = o1, True
        # the only allowance: a pin hole through a post window's bridged roof (design.WINDOW_ROOF_ALLOW, per window)
        allow = getattr(p, "windows", 0) * D.WINDOW_ROOF_ALLOW
        ok_u = o1["unsupported"] <= UNSUPPORTED_TOL + allow
        ok = ok_t and ok_u
        keys = ("overhang", "ceiling", "bridge", "unsupported")
        rows.append(dict(part=p.name, plain={k: o0[k] for k in keys}, treated={k: o1[k] for k in keys}, ok=bool(ok), allowed=allow,
                         where=o1["where"][:6], where_flat=o1["where_flat"][:6]))
        say(f"  {p.name:14s} steep {o0['overhang']:6.2f} -> {o1['overhang']:6.2f}   bridges {o0['bridge']:7.2f} -> "
            f"{o1['bridge']:7.2f}, unsupported {o0['unsupported']:7.2f} -> {o1['unsupported']:7.2f}   "
            f"{'PASS' if ok else 'FAIL'}" + (f"  steep at {o1['where'][:2]}" if o1['overhang'] > 0.5 else "")
            + (f"  (allowed {allow:.0f}: pin holes through {p.windows} window roofs)" if allow else "")
            + (f"  unsupported at {o1['where_flat'][:3]}" if o1['unsupported'] > allow else ""))
        if not ok_t:
            fail(f"overhang {p.name}", "the treatments add unsupported area")
        if not ok_u:
            fail(f"overhang {p.name} unsupported", f"{o1['unsupported']:.1f} mm2 of flat underside is neither bridged "
                 f"(<= {G.BRIDGE_MAX:g} mm) nor a ledge (<= {G.CANTILEVER_MAX:g} mm): needs support, e.g. at "
                 f"{o1['where_flat'][:3]} (print frame, z from the bed)")
    OUT["overhang"] = rows


# ============================================================== 8. snaps
E_PETG = 2000.0
def snap_check(P):
    say("\n8. Snap fits (PETG, E 2000 MPa; allowable strain about 2.5 %, repeated 1.5 %)")
    rows = []
    # U-clip: each leg a cantilever from the seat to the mouth, bent by half the groove passing the mouth
    leg_w = 3.6 - (D.GROOVE_R + 0.05)
    L = 10.5 + 1.75
    delta = (2 * D.GROOVE_R - 3.0) / 2
    eps = 1.5 * leg_w * delta / L ** 2
    rows.append(dict(snap="U-clip leg", width=leg_w, length=L, deflection=delta, strain=eps))
    # detent arm: anchored at the slot's end, nose preload (on the rim) and the full notch depth while passing
    arm = P["key_bracket"].arm
    Ld = arm["nose_s"] - arm["anchor_s"]
    pre = D.CAM_R - D.NOSE_TIP
    eps_d = 1.5 * D.ARM_T * pre / Ld ** 2
    h_arm = D.BRK_Z[1] - D.BRK_Z[0]
    k_arm = 3 * E_PETG * (h_arm * D.ARM_T ** 3 / 12) / Ld ** 3
    rows.append(dict(snap="detent arm", width=D.ARM_T, length=Ld, deflection=pre, strain=eps_d, force=k_arm * pre))
    ok = eps < 0.025 and eps_d < 0.015
    say(f"  U-clip legs: {leg_w:.2f} wide, {L:.1f} long, spread {delta:.2f} each to pass the Ø{2 * D.GROOVE_R:.1f} "
        f"groove through the 3.0 mouth: strain {100 * eps:.2f} %")
    say(f"  detent arm: {D.ARM_T} x {h_arm:.1f}, free {Ld:.1f}, bent {pre:.2f} on the cam's rim: strain "
        f"{100 * eps_d:.2f} %, {k_arm * pre:.1f} N on the rim (a light click)")
    say(f"  snap pin Ø4: the skill's proven geometry, one grip {D.PIN_GRIP} for all 17  {'PASS' if ok else 'FAIL'}")
    if not ok:
        fail("snaps", "strain too high")
    OUT["snaps"] = rows


# ============================================================== 9. strength
def strength_check():
    say("\n9. Strength (allowables 55 MPa along the layers, 30 across; margin wanted 3)")
    rows = []
    mu = 0.3
    T_key = 10.0 * D.KNOB_R                             # 10 N at the knob's rim
    T_shaft = T_key * D.Z_CENTRE / D.Z_KEY

    # case A: one panel jammed, all the shaft torque into its four-bar; the toggle's gain capped by friction
    F_link = T_shaft / (D.A_ECC * mu)
    T_rock = F_link * D.C_ROCK
    far = D.G_LEN + D.PANEL_H * math.sqrt(2)            # 84.9: a panel's far corner from its axis
    case_b_T = 2.0 * far                                # 2 N at a panel's far corner

    def row(name, stress_a, stress_b, allow, note):
        ma = allow / stress_a if stress_a > 0 else math.inf
        mb = allow / stress_b if stress_b > 0 else math.inf
        rows.append(dict(part=name, jammed_key=stress_a, panel_push=stress_b, allow=allow, margin_jam=ma,
                         margin_push=mb, note=note))
        flag = "ok" if ma >= 3 else ("LOW" if ma >= 1 else "BREAKS")
        say(f"  {name:38s} key-jam {stress_a:6.1f} MPa (x{ma:4.1f} {flag:6s})  panel push {stress_b:5.1f} MPa "
            f"(x{mb:5.1f})  [{note}]")
        return ma, mb
    # rod (lying: torsion shears the layer planes too -> 30)
    d = 2 * D.ROD_R
    tau = lambda T: 16 * T / (math.pi * d ** 3)
    m_rod = row("inner rod Ø6 in torsion", math.sqrt(3) * tau(T_rock), math.sqrt(3) * tau(case_b_T), 30.0,
                "lying print; torsion shears the layers")
    # tube (upright: interlayer shear)
    ro, ri = D.TUBE_R, D.TUBE_RI
    J = math.pi / 2 * (ro ** 4 - ri ** 4)
    row("tube Ø12 in torsion", math.sqrt(3) * T_rock * ro / J, math.sqrt(3) * case_b_T * ro / J, 30.0,
        "upright print, across the layers")
    # rocker arm bending at its root
    Mr = F_link * (D.C_ROCK - 6.0)
    Zr = D.ROCK_T * D.ROCK_ARM_W ** 2 / 6
    row("rocker arm bending", Mr / Zr, (case_b_T / D.C_ROCK) * (D.C_ROCK - 6.0) / Zr, 55.0, "bends in the layers' plane")
    # link: compression and buckling
    A = 5.0 * D.LINK_T
    I = 5.0 * D.LINK_T ** 3 / 12
    Fcr = math.pi ** 2 * E_PETG * I / D.B_LINK ** 2
    rows.append(dict(part="link buckling", F=F_link, Fcr=Fcr, margin=Fcr / F_link))
    say(f"  {'link buckling':38s} key-jam {F_link:6.1f} N vs Euler {Fcr:.0f} N (x{Fcr / F_link:.1f})")
    row("link compression", F_link / A, (case_b_T / D.C_ROCK) / A, 55.0, "flat print")
    # pin shear (single) and bearing in a 2.2 hole
    row("snap pin shear (link-rocker)", math.sqrt(3) * F_link / (math.pi * 4.0), math.sqrt(3) * (case_b_T / D.C_ROCK) / (math.pi * 4.0),
        55.0, "pin lies along its layers")
    row("pin bearing in the link (2.2 long)", F_link / (4.0 * 2.2), (case_b_T / D.C_ROCK) / (4.0 * 2.2), 55.0, "")
    # hub keys: the D flat carries T over (flat width x hub length)
    for name, r, fl, L in (("rod D in its hub", D.ROD_R, D.ROD_FLAT, 8.0), ("tube D in its hub", D.TUBE_R, D.TUBE_FLAT, 3.9)):
        w = 2 * math.sqrt(r ** 2 - fl ** 2)
        lever = fl
        Fk = T_rock / lever
        row(f"{name} (bearing on the flat)", Fk / (L * (r - fl)), (case_b_T / lever) / (L * (r - fl)), 55.0,
            "the flat's band")
    # panel root: the panel joins its hub along the quarter of the hub's rim inside the square, with the rib below.
    # In plane it carries the rocker torque (key-jam) or the 2 N push; out of plane, 2 N pressed down on the far corner
    arc = math.pi / 2 * D.HUB_R
    lever = far - D.HUB_R
    Z_in = D.PT * arc ** 2 / 6
    a1, a2 = arc * D.PT, D.RIB_W * D.RIB_D                      # T section: panel (0..PT) over the rib (-RIB_D..0)
    zc = (a1 * D.PT / 2 - a2 * D.RIB_D / 2) / (a1 + a2)
    I_out = (arc * D.PT ** 3 / 12 + a1 * (D.PT / 2 - zc) ** 2 + D.RIB_W * D.RIB_D ** 3 / 12
             + a2 * (D.RIB_D / 2 + zc) ** 2)
    Z_out = I_out / max(D.PT - zc, D.RIB_D + zc)
    row("panel root at its hub", T_rock * lever / far / Z_in, max(case_b_T * lever / far / Z_in, 2.0 * lever / Z_out),
        55.0, f"panel flat: in plane, and 2 N pressed down on the far corner ({2.0 * lever / Z_out:.1f} MPa)")
    # central shaft torsion (lying)
    ds = 2 * D.SHAFT_R
    row(f"central shaft Ø{2 * D.SHAFT_R:g} D in torsion", math.sqrt(3) * 16 * T_shaft / (math.pi * (2 * D.SHAFT_KEY) ** 3), 0.0, 30.0,
        f"conservative: Ø{2 * D.SHAFT_KEY:.1f} (to the drive flat)")
    row(f"drive shaft Ø{2 * D.KSH_R:g} D in torsion", math.sqrt(3) * 16 * T_key / (math.pi * (2 * D.KSH_KEY) ** 3), 0.0, 30.0,
        f"conservative: Ø{2 * D.KSH_KEY:.1f} (to the drive flat)")
    # gear tooth (Lewis, y ~ 0.36 for z30)
    Ft = T_key / (D.GEAR_M * D.Z_KEY / 2)
    row("gear tooth (Lewis)", Ft / (D.GEAR_T * D.GEAR_M * 0.36), 0.0, 55.0, "flat print")
    # the knob on the drive shaft's D: the flat carries T over (flat width x engaged length)
    Lk = D.KNOB_SLOT_FLOOR - D.KNOB_Z[0]
    row("knob D on the drive shaft (bearing on the flat)", (T_key / D.KSH_KEY) / (Lk * (D.KSH_R - D.KSH_KEY)), 0.0,
        55.0, f"{Lk:.1f} engaged")
    safe_N = 10.0 * min(r["margin_jam"] for r in rows if "margin_jam" in r) / 3.0
    say(f"  the shaft sees {T_shaft:.0f} N.mm from 10 N at the knob's rim; with a panel jammed the friction-capped toggle "
        f"puts {F_link:.0f} N in its link and {T_rock:.0f} N.mm on its rocker")
    say(f"  for margin 3 everywhere, keep the force at the knob's rim under {safe_N:.1f} N when a panel is blocked "
        f"(normal turning needs well under 1 N: nothing but friction resists the panels)")
    low = [r for r in rows if "margin_jam" in r and r["margin_jam"] < 3]
    if low:
        warn("strength", "below margin 3 in the key-jam case: " + ", ".join(f"{r['part']} x{r['margin_jam']:.1f}"
                                                                        for r in low))
    for r in rows:
        if "margin_push" in r and r["margin_push"] < 3:
            fail(f"strength {r['part']}", f"panel-push margin {r['margin_push']:.1f} < 3")
    OUT["strength"] = dict(rows=rows, T_key=T_key, T_shaft=T_shaft, F_link=F_link, T_rocker=T_rock, safe_bow_N=safe_N)


# ============================================================== 10. envelope
def envelope_check(P, I):
    say("\n10. Swept envelope over a full turn")
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    pts = {i.name: i.part.surface(1.5) for i in I}
    for t in np.arange(0.0, 360.0, 5.0):
        poses = D.group_poses(t)
        for i in I:
            W = D.instance_pose(i, poses).apply(pts[i.name])
            lo = np.minimum(lo, W.min(0))
            hi = np.maximum(hi, W.max(0))
    size = hi - lo
    # the base stays about 150 x 150; the open panels reach past it to 2 (2d + panel half) = 180 (60 mm panels, the
    # user's choice of 10 Dec 2026)
    span = 2 * (2 * D.D_ + D.PANEL_H)
    ok = size[0] <= span + 1 and size[1] <= span + 1 and size[2] <= 100
    say(f"  x {lo[0]:.1f}..{hi[0]:.1f}, y {lo[1]:.1f}..{hi[1]:.1f}, z {lo[2]:.1f}..{hi[2]:.1f}: "
        f"{size[0]:.0f} x {size[1]:.0f} x {size[2]:.0f} mm (target: open panels {span:.0f} across, base about 150, "
        f"height 100)  {'PASS' if ok else 'OVER'}")
    if not ok:
        warn("envelope", "over the target box")
    OUT["envelope"] = dict(lo=lo.tolist(), hi=hi.tolist(), size=size.tolist())


# ============================================================== 11. volumes
def volume_report(P):
    say("\n11. Volumes (mm3) and masses: plain -> sketch-treated -> treated; edge treatments' volume")
    rows = {}
    for p in P.values():
        if not p.printed:
            continue
        mind = float(min(p.box[1] - p.box[0]))
        # wide parts get a coarse grid, but a thin one (the coupon, 5.3) needs a step that its thickness ~fits:
        # 0.5 gave 11 layers = 5.5 mm, +3.8 %
        h = (0.25 if mind < 8.0 else 0.5) if p.radius > 40 else (0.1 if mind < 8.0 else 0.2)
        with G.treatments(False, False):
            v0 = p.volume_props(h)[0]
        with G.treatments(True, False):
            v1 = p.volume_props(h)[0]
            has_e = any(f.caps or f.mouths for f in p.features)
            dv, cells = p.treat_delta(h=0.5 if p.radius > 40 else 0.4) if has_e else (0.0, 0)
        v2 = p.volume_props(h)[0]
        m2 = D.mass_g_of(v2, p)
        rows[p.name] = dict(plain=v0, sketch=v1, all=v2, edge_delta=dv, cells=cells, mass=m2, h=h)
        say(f"  {p.name:14s} {v0:9.1f} -> {v1:9.1f} -> {v2:9.1f}   edge treatments remove {dv:7.2f}   ~{m2:5.1f} g")
    OUT["volumes"] = rows


def main():
    t0 = time.time()
    P, I = D.build()
    say(f"Pinwheel prototype check_motion - {time.strftime('%Y-%m-%d %H:%M')}")
    kinematics()
    lock_check()
    ward_check(P)
    gear_check(P)
    snap_check(P)
    strength_check()
    clearance_check(P, I)
    envelope_check(P, I)
    wall_check(P)
    rule_check(P)
    overhang_check(P)
    volume_report(P)
    OUT["fails"] = FAILS
    OUT["notes"] = WARNS
    OUT["seconds"] = round(time.time() - t0)
    say(f"\nResult: {'ALL PASS' if not FAILS else 'FAILED: ' + ', '.join(FAILS)}  ({OUT['seconds']} s)")
    if WARNS:
        say("Notes: " + " | ".join(WARNS))
    with open(os.path.join(HERE, "check_report.json"), "w") as fh:
        json.dump(OUT, fh, indent=1, default=float)
    with open(os.path.join(HERE, "check_report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(LINES) + "\n")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "quick":
        P, I = D.build()
        kinematics(); lock_check(); ward_check(P); gear_check(P); snap_check(P); strength_check()
        print("FAILS", FAILS)
    else:
        main()
