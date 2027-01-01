"""Pinwheel prototype - SolidWorks build (parts, STLs, assembly with real mates, checks, pictures).

Parts: every part in design.py becomes parts/PW<NN_name>.SLDPRT and an STL standing on its bed face (stl/).  The
three coupon pieces are laid side by side in one STL.  A part's 2.5-D features first, then its edge treatments
(found by geometry, as in EdgeTest); checks: 0 failed features, one body, SolidWorks's volume against design.py's.

Assembly PinwheelPrototype.SLDASM, real mates:
  * frame parts fixed (deck, mid plate, floor, centre panel, key bracket and their pins);
  * central shaft: on the deck's axis O, its Front plane on the deck's; eccentrics, big gear and its clip locked to it;
  * drive (key) shaft: on axis K the same way; knob, cam, its clip and small gear locked to it; GEAR MATE 60 : 30 between the two gears;
  * each tube and rod: on axis A or B, Front planes coincident; its panel, its link pin (and clip) locked to it;
  * each strap/link: ring axis on its eccentric's axis, pin axis on its rocker's pin axis, Front planes coincident
    - four closed four-bar loops, so turning the knob drives the whole mechanism.
Driven check: a temporary angle mate on the key shaft turns it through two full turns (one stroke out and back,
shaft 0 -> 360 in 3-deg steps); every component must sit where design.py puts it (0.05 mm / 0.1 deg).  Then save,
reopen, check again.  Interference: a throwaway assembly placed from design.py at 24 shaft angles plus fine steps
through both locks; the detent's designed preload is the only interference allowed.  Swept envelope from
SolidWorks's tessellation.  Pictures: every part, the assembly open / half / closed / from below, one per
assembly step.

SolidWorks may already be open: only documents this build opens are closed.

Usage:  python build_solidworks.py              (everything)
        python build_solidworks.py --only a,b   (rebuild those parts; the assembly is mated and saved again if
                                                 it uses any of them: a rebuilt part breaks the old mates)
        python build_solidworks.py --only a,b --parts-only   (parts only; the assembly is stale until --asm-only)
        python build_solidworks.py --asm-only   (reuse every part)
"""
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import time

import numpy as np
import pythoncom
import pywintypes
import win32com.client

import sw_session as S  # noqa: E402

import design as D  # noqa: E402
import geom as G  # noqa: E402
import pngio  # noqa: E402
from geom import Feature, Circle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DIR_PARTS = os.path.join(HERE, "parts")
DIR_STL = os.path.join(HERE, "stl")
DIR_REN = os.path.join(HERE, "renders")
DIR_TMP = os.path.join(HERE, "stl", "_pieces")
ASM_PATH = os.path.join(HERE, "PinwheelPrototype.SLDASM")
LOG_JSON = os.path.join(HERE, "build_report.json")
MM = 0.001
prop, r8, NOTHING = S.prop, S.r8, S.NOTHING
EMPTY = win32com.client.VARIANT(pythoncom.VT_VARIANT, None)
ORIGIN_PLANES = {"z": "Front Plane", "y": "Top Plane", "x": "Right Plane"}
TOL_MM, TOL_DEG = 0.05, 0.1
EDGE_TOL = 2e-3
FILLET_OPTS = 195
CHAMFER_OPTS = 4
CHAMFER_ANGLE_DIST = 1
MATE_COINC, MATE_ANGLE, MATE_GEAR, MATE_LOCK = 0, 6, 10, 16
ROUND_PARTS = ("pin_",)                   # only their axis direction counts in the placement check
ALLOWED_ITF = {frozenset(("cam", "key_bracket")): 3.0}    # the detent's preload, mm3
REPORT = {"parts": {}, "assembly": {}, "problems": []}
LOG = []
MY_TITLES = []


def log(s=""):
    print(s, flush=True)
    LOG.append(s)
    beat()


def problem(s):
    REPORT["problems"].append(s)
    log("  PROBLEM: " + s)


def byref_bool():
    return win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BOOL, False)


# ============================================================== SolidWorks 2027 stability (from an earlier project)
# 2027 crashes at random under COM automation while its window redraws: run hidden, let a fresh start settle, switch
# graphics updates and the feature tree off while a part builds, and on a crash restart (only the SolidWorks this
# build started) and retry that part.  Parts that built cleanly and haven't changed are kept.
RPC_DEAD = (-2147023170, -2147023174, -2147417848, -2147023169, -2147220995)   # SolidWorks went away
BUILD_T0 = time.time()
TRACE = os.path.join(os.environ.get("TEMP", "."), "pinwheel_build_trace.txt")


LAST_BEAT = [time.time()]
WATCH = {"on": False, "limit": 300.0}


def beat():
    LAST_BEAT[0] = time.time()


def kill_my_sw():
    """end only SolidWorks processes started after this build began (the one it launched)"""
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Get-Process SLDWORKS -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt "
                    f"(Get-Date).AddSeconds(-{time.time() - BUILD_T0 + 5:.0f}) }} | Stop-Process -Force"],
                   capture_output=True)


def start_watchdog():
    """SolidWorks 2027 has also hung (100 % of a core, 'not responding') inside a COM call, which blocks this script
    for ever: when nothing has progressed for WATCH['limit'] s, end the SolidWorks this build started, so the call
    fails with an RPC error and the part is retried on a fresh SolidWorks"""
    import threading

    def run():
        while True:
            time.sleep(10)
            if WATCH["on"] and time.time() - LAST_BEAT[0] > WATCH["limit"]:
                print(f"  WATCHDOG: no progress for {WATCH['limit']:.0f} s: ending the SolidWorks this build started",
                      flush=True)
                LOG.append("  WATCHDOG fired")
                WATCH["fired"] = True
                kill_my_sw()
                beat()
    threading.Thread(target=run, daemon=True).start()


def quiet(m, on):
    for obj, name in ((lambda: m.ActiveView, "EnableGraphicsUpdate"), (lambda: m.FeatureManager, "EnableFeatureTree"),
                      (lambda: m.FeatureManager, "EnableFeatureTreeWindow")):
        try:
            setattr(obj(), name, not on)
        except Exception:
            pass


def sw_died(e):
    return isinstance(e, pywintypes.com_error) and bool(e.args) and e.args[0] in RPC_DEAD


def sw_gone(sw):
    """True when SolidWorks no longer answers (it died between calls, or the watchdog ended it)"""
    if WATCH.get("fired"):
        return True
    try:
        prop(sw, "RevisionNumber")
        return False
    except Exception:
        return True


def settle(sw, seconds=20):
    time.sleep(seconds)
    try:
        prop(sw, "RevisionNumber")
    except Exception:
        pass


def restart_sw(started):
    if started:
        kill_my_sw()
        time.sleep(5)
    elif S.sw_running():
        raise RuntimeError("SolidWorks (the user's own session) stopped responding: not restarting it")
    sw, started2 = S.connect()
    sw.SetUserPreferenceToggle(249, False)
    settle(sw)
    sw.Visible = False
    return sw, started or started2


def part_signature(part):
    return hashlib.sha1(part.signature().encode()).hexdigest()


# ============================================================== shape grouping (shapes that touch can't share a sketch)
def _axes(pts):
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        L = math.hypot(bx - ax, by - ay)
        yield (by - ay) / L, -(bx - ax) / L


def _segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def conflict(a, b, tol=0.02):
    if a.kind == "circle" and b.kind == "circle":
        return math.hypot(a.cx - b.cx, a.cy - b.cy) < a.r + b.r + tol
    if a.kind == "circle" or b.kind == "circle":
        c, p = (a, b) if a.kind == "circle" else (b, a)
        inside = G.Poly(p.pts).sd(np.array(c.cx), np.array(c.cy)) < 0
        if inside:
            return True
        pts = p.pts
        return min(_segd(c.cx, c.cy, *u, *v) for u, v in zip(pts, pts[1:] + pts[:1])) < c.r + tol
    for poly in (a, b):
        for nx, ny in _axes(poly.pts):
            pa = [x * nx + y * ny for x, y in a.pts]
            pb = [x * nx + y * ny for x, y in b.pts]
            if min(pa) > max(pb) + tol or min(pb) > max(pa) + tol:
                return False
    return True


def groups(shapes):
    out = []
    for s in shapes:
        for g in out:
            if not any(conflict(s, t) for t in g):
                g.append(s)
                break
        else:
            out.append([s])
    return out


def edge_points(e, n=7):
    """n points along an edge (mm).  SolidWorks 2027: GetCurveParams2's start/end points and its parameter span are
    right, but its parameter values no longer match Evaluate2 on the edge's curve (a bore-mouth arc sampled from them
    lands 60 deg round, a flat 4 mm along its line).  So start at the parameter ReverseEvaluate gives for the true
    start point and keep the samples only when they end on the true end point"""
    c = prop(e, "GetCurve")
    cp = prop(e, "GetCurveParams2")
    ps, pe, span = np.array(cp[0:3]), np.array(cp[3:6]), cp[7] - cp[6]

    def run(t, sgn):
        return np.array([c.Evaluate2(t + sgn * span * k / (n - 1), 0)[:3] for k in range(n)])

    def fits(p):
        return np.linalg.norm(p[0] - ps) < 1e-7 and np.linalg.norm(p[-1] - pe) < 1e-7
    cands = [(cp[6], 1.0)]
    try:
        ts = c.ReverseEvaluate(*ps)
        cands += [(ts, 1.0), (ts, -1.0)]
    except Exception:
        pass
    for t, sgn in cands:
        p = run(t, sgn)
        if fits(p):
            return p / MM
    if prop(c, "IsLine"):
        return np.array([ps + (pe - ps) * k / (n - 1) for k in range(n)]) / MM
    return run(cp[6], 1.0) / MM          # nothing fits: an edge no test will pick


# ============================================================== edge treatments: what to select
class EdgeTest_:
    def __init__(self, f, w, a, sign=1.0):
        self.f, self.w, self.a, self.sign = f, w, a, sign

    def __call__(self, pts):
        u, v, w = self.f.uvw(pts)
        if np.abs(w - self.w).max() > EDGE_TOL:
            return False
        return np.abs(self.sign * self.f.sd2(u, v) - self.a).max() < EDGE_TOL


def treatment_steps(part):
    passes = [{}, {}]

    def add(pass_no, op, size, axis, w, test, what):
        key = (op, round(size, 4), axis, round(w, 4))
        st = passes[pass_no].setdefault(key, dict(op=op, size=size, key=key, tests=[], what=[]))
        st["tests"].append(test)
        if what not in st["what"]:
            st["what"].append(what)
    for f in part.features:
        jobs = []
        if f.op == "boss":
            for cap, prof in f.caps.items():
                wc = f.w1 if cap == "top" else f.w0
                inward = -1.0 if cap == "top" else 1.0
                jobs.append((prof, wc, inward, 1.0, f"{f.label} {cap}"))
        else:
            for wf, side, prof in f.mouths:
                jobs.append((prof, wf, -side, -1.0, f"{f.label} mouth"))
        for prof, wc, inward, sign, what in jobs:
            steps = prof.rounds()
            op, size = steps[0]
            add(0, op, size, f.axis, wc, EdgeTest_(f, wc, 0.0, sign), what)
            if len(steps) > 1:
                _, rf, rnd = steps[1]
                d = prof.d
                if rnd in ("both", "cap"):
                    add(1, "fillet", rf, f.axis, wc, EdgeTest_(f, wc, -d, sign), what + " facet (cap edge)")
                if rnd in ("both", "side"):
                    add(1, "fillet", rf, f.axis, wc + inward * d, EdgeTest_(f, wc + inward * d, 0.0, sign),
                        what + " facet (side edge)")
    return [list(p.values()) for p in passes]


# ============================================================== part builder
class PartBuilder:
    def __init__(self, sw, part):
        self.sw, self.part = sw, part
        self.m = sw.NewDocument(sw.GetUserPreferenceStringValue(S.TEMPLATE_PART), 0, 0, 0)
        MY_TITLES.append(prop(self.m, "GetTitle"))
        self.fm, self.sm = self.m.FeatureManager, self.m.SketchManager
        quiet(self.m, True)
        self.planes = {}
        self.failed = []
        self.treat_log = []

    def last(self):
        return self.m.FeatureByPositionReverse(0)

    def _points_sketch(self, pts):
        m, sm = self.m, self.sm
        m.ClearSelection2(True)
        sm.Insert3DSketch(True)
        sm.AddToDB = True
        for p in pts:
            sm.CreatePoint(*p)
        sm.AddToDB = False
        sm.Insert3DSketch(True)
        sk = self.last()
        m.ClearSelection2(True)
        for k in range(len(pts)):
            m.Extension.SelectByID2(f"Point{k + 1}@{sk.Name}", "EXTSKETCHPOINT", 0, 0, 0, True, k, NOTHING, 0)
        return sk

    def _hide(self, sk, ref=None):
        m = self.m
        try:
            m.ClearSelection2(True)
            sk.Select2(False, 0)
            m.BlankSketch()
            if ref is not None:
                m.ClearSelection2(True)
                ref.Select2(False, 0)
                m.BlankRefGeom()
        except Exception:
            pass
        m.ClearSelection2(True)

    def plane(self, pts, name=None):
        sk = self._points_sketch(pts)
        pl = self.fm.InsertRefPlane(4, 0, 4, 0, 4, 0)
        if pl is not None and name:
            pl.Name = name
        self._hide(sk, pl)
        return pl

    def axis(self, p, q, name):
        sk = self._points_sketch([tuple(c * MM for c in p), tuple(c * MM for c in q)])
        ok = self.m.InsertAxis2(True)
        ax = self.last() if ok else None
        if ax is not None:
            ax.Name = name
        self._hide(sk, ax)
        return ax is not None

    def plane_at(self, axis, w):
        key = (axis, round(w, 6))
        if abs(w) < 1e-9:
            return ORIGIN_PLANES[axis]
        if key not in self.planes:
            f = Feature("boss", [Circle(0, 0, 1)], 0, 1, axis=axis)
            pts = [tuple(c * MM for c in f.point(u, v, w)) for u, v in ((0, 0), (10, 0), (0, 10))]
            self.planes[key] = self.plane(pts)
        return self.planes[key]

    def sketch(self, plane, draw):
        m, sm = self.m, self.sm
        m.ClearSelection2(True)
        if isinstance(plane, str):
            m.Extension.SelectByID2(plane, "PLANE", 0, 0, 0, False, 0, NOTHING, 0)
        else:
            plane.Select2(False, 0)
        sm.InsertSketch(True)
        sm.AddToDB = True
        a = prop(prop(prop(sm, "ActiveSketch"), "ModelToSketchTransform"), "ArrayData")

        def ts(p):
            x, y, z = (c * MM for c in p)
            return [(x * a[k] + y * a[3 + k] + z * a[6 + k]) * a[12] + a[9 + k] for k in range(3)]
        draw(ts)
        sm.AddToDB = False
        sm.InsertSketch(True)
        m.ClearSelection2(True)
        sk = self.last()
        sk.Select2(False, 0)
        return sk

    def draw_shapes(self, f, shapes, w):
        sm = self.sm

        def draw(ts):
            for s in shapes:
                if s.kind == "circle":
                    c = ts(f.point(s.cx, s.cy, w))
                    sm.CreateCircleByRadius(c[0], c[1], 0, s.r * MM)
                    continue
                items = s.sketch_items()
                # a Segment's arc ends and its lines' ends are computed apart (atan2 / cos-sin round trip) and differ
                # by ~1e-10 mm: SolidWorks then doesn't join them, the contour is open and the D loses a flat.
                # Snap every end to the first equal-within-1e-6 point already seen
                seen = []

                def snap(p):
                    for q in seen:
                        if abs(q[0] - p[0]) < 1e-6 and abs(q[1] - p[1]) < 1e-6:
                            return q
                    seen.append(p)
                    return p
                fixed = []
                for it in items:
                    if it[0] == "line":
                        fixed.append(("line", snap(it[1]), snap(it[2])))
                    else:
                        fixed.append(("arc", snap(it[1]), snap(it[2]), it[3]))
                for it in fixed:
                    if it[0] == "line":
                        p, q = ts(f.point(*it[1], w)), ts(f.point(*it[2], w))
                        sm.CreateLine(p[0], p[1], 0, q[0], q[1], 0)
                    else:
                        p, q, mid = ts(f.point(*it[1], w)), ts(f.point(*it[2], w)), ts(f.point(*it[3], w))
                        sm.Create3PointArc(p[0], p[1], 0, q[0], q[1], 0, mid[0], mid[1], 0)
        return draw

    def extrude(self, op, depth):
        if op == "boss":
            return self.fm.FeatureExtrusion3(True, False, False, 6, 0, depth, 0, False, False, False, False,
                                             0, 0, False, False, False, False, True, True, True, 0, 0, False)
        return self.fm.FeatureCut4(True, False, False, 6, 0, depth, 0, False, False, False, False, 0, 0,
                                   False, False, False, False, False, True, True, False, False, False, 0, 0, False, False)

    def feature(self, f):
        shapes = [s for s in f.shapes if not (s.kind == "web" and not G.TREAT["sketch"])]
        if not shapes:
            return
        beat()
        with open(TRACE, "a") as fh:           # the last line names the feature if SolidWorks dies mid-build
            fh.write(f"{time.strftime('%H:%M:%S')} {self.part.file} {f.op} '{f.label}' {f.axis} {f.w0:g}..{f.w1:g} "
                     f"{len(shapes)} shapes\n")
        w = 0.5 * (f.w0 + f.w1)
        depth = (f.w1 - f.w0) * MM
        for g in groups(shapes):
            self.sketch(self.plane_at(f.axis, w), self.draw_shapes(f, g, w))
            if self.extrude(f.op, depth) is None:
                self.failed.append(f"{f.op} '{f.label}' ({f.axis} {f.w0:g}..{f.w1:g})")

    def body_edges(self):
        out = []
        for b in self.m.GetBodies2(0, False) or []:
            for e in b.GetEdges() or []:
                out.append((e, edge_points(e)))
        return out

    def select_edges(self, edges, mark):
        m = self.m
        m.ClearSelection2(True)
        sd = prop(m.SelectionManager, "CreateSelectData")
        sd.Mark = mark
        return sum(bool(e.Select4(True, sd)) for e in edges)

    def feature_ok(self, f):
        if f is None:
            return False
        try:
            return f.GetErrorCode2(byref_bool()) == 0
        except Exception:
            return True

    def volume(self):
        prop(self.m, "EditRebuild3")
        return prop(self.m.Extension, "CreateMassProperty").Volume / MM ** 3

    def treat(self, step):
        edges = [e for e, pts in self.body_edges() if any(t(pts) for t in step["tests"])]
        what = "; ".join(step["what"])
        if not edges:
            problem(f"{self.part.file}: no edges found for {step['op']} {step['size']:g} ({what})")
            self.treat_log.append(dict(op=step["op"], size=step["size"], what=what, edges=0, built=None))
            return
        op, size = step["op"], step["size"]
        tries = ([("fillet", size), ("fillet", 0.8 * size), ("fillet", 0.6 * size), ("chamfer", 0.6 * size)]
                 if op == "fillet" else [("chamfer", size), ("chamfer", 0.8 * size)])
        v0 = self.volume()
        for k, (o, s) in enumerate(tries):
            n = self.select_edges(edges, 1 if o == "fillet" else 0)
            if o == "fillet":
                f = self.fm.FeatureFillet3(FILLET_OPTS, s * MM, 0, 0, 0, 0, 0, EMPTY, EMPTY, EMPTY, EMPTY, EMPTY,
                                           EMPTY, EMPTY)
            else:
                f = self.fm.InsertFeatureChamfer(CHAMFER_OPTS, CHAMFER_ANGLE_DIST, s * MM, math.radians(45.0),
                                                 0, 0, 0, 0)
            self.m.ClearSelection2(True)
            if self.feature_ok(f):
                v1 = self.volume()
                self.treat_log.append(dict(op=op, size=size, what=what, edges=len(edges), selected=n,
                                           built=f"{o} {s:g}", feature=f.Name, removed=v0 - v1))
                log(f"    {f.Name:10s} {o} {s:g} on {len(edges)} edges ({what}): {v0 - v1:+.2f} mm3")
                if k:
                    problem(f"{self.part.file}: {op} {size:g} failed, built as {o} {s:g} ({what})")
                return
            if f is not None:
                self.m.ClearSelection2(True)
                f.Select2(False, 0)
                self.m.EditDelete()
            log(f"    {o} {s:g} on {len(edges)} edges failed ({what})")
        problem(f"{self.part.file}: {op} {size:g} could not be built ({what})")
        self.treat_log.append(dict(op=op, size=size, what=what, edges=len(edges), built=None))

    def ref_geometry(self):
        ok = True
        for nm, (p, q) in self.part.axes.items():
            ok &= self.axis(p, q, nm)
        return ok

    def feature_errors(self):
        bad = []
        f = prop(self.m, "FirstFeature")
        while f is not None:
            w = byref_bool()
            try:
                code = f.GetErrorCode2(w)
            except Exception:
                code = 0
            if code != 0 and not w.value:
                bad.append(f"{f.Name} (error {code})")
            f = prop(f, "GetNextFeature")
        return bad

    def build(self):
        for f in self.part.features:
            self.feature(f)
        v_sketch = self.volume()
        if G.TREAT["edges"]:
            for steps in treatment_steps(self.part):
                for st in steps:
                    self.treat(st)
        if not self.ref_geometry():
            problem(f"{self.part.file}: reference axis missing")
        r, g, b = self.part.color
        self.m.MaterialPropertyValues = r8([r, g, b, 0.6, 0.8, 0.45, 0.35, 0.0, 0.0])
        self.m.ClearSelection2(True)
        prop(self.m, "EditRebuild3")
        errs = self.feature_errors()
        bodies = self.m.GetBodies2(0, False) or []
        vol = prop(self.m.Extension, "CreateMassProperty").Volume / MM ** 3 if bodies else 0.0
        return len(bodies), v_sketch, vol, self.failed + errs


# ============================================================== STLs
BED_ROT = G.BED_ROT


def read_stl(path):
    with open(path, "rb") as fh:
        data = fh.read()
    n = struct.unpack_from("<I", data, 80)[0]
    return [struct.unpack_from("<12f", data, 84 + 50 * i) for i in range(n)]


def write_stl(path, tris, header=b"PinwheelPrototype"):
    out = bytearray(header.ljust(80, b" ")[:80]) + struct.pack("<I", len(tris))
    for t in tris:
        out += struct.pack("<12fH", *t, 0)
    with open(path, "wb") as fh:
        fh.write(out)


def orient_stl(path, bed):
    rot = BED_ROT[bed]
    tris = [[rot(*v[0:3]), rot(*v[3:6]), rot(*v[6:9]), rot(*v[9:12])] for v in read_stl(path)]
    lo = [min(t[j][k] for t in tris for j in (1, 2, 3)) for k in range(3)]
    hi = [max(t[j][k] for t in tris for j in (1, 2, 3)) for k in range(3)]
    off = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])
    flat = []
    for t in tris:
        vals = list(t[0])
        for p in t[1:]:
            vals += [p[0] + off[0], p[1] + off[1], p[2] + off[2]]
        flat.append(vals)
    write_stl(path, flat)
    bed_area = 0.0
    for t in flat:
        if max(abs(t[5]), abs(t[8]), abs(t[11])) < 1e-4:
            a = np.array(t[3:6]) - np.array(t[9:12])
            b = np.array(t[6:9]) - np.array(t[9:12])
            bed_area += 0.5 * float(np.linalg.norm(np.cross(a, b)))
    return len(flat), [round(hi[k] - lo[k], 2) for k in range(3)], bed_area


def stl_name(part):
    return f"{part.file}_x{part.qty + part.spares}.STL"


COUPON_STL = os.path.join(DIR_STL, "90_tolerance_coupon_x1.STL")


def merge_coupon(P):
    """the coupon's three pieces side by side along X, 6 mm apart, all on the bed"""
    out, x = [], 0.0
    for nm in D.COUPON:
        p = os.path.join(DIR_TMP, stl_name(P[nm]))
        if not os.path.exists(p):
            problem(f"coupon piece {nm} has no STL")
            return
        tris = read_stl(p)
        xs = [t[j] for t in tris for j in (3, 6, 9)]
        lo, hi = min(xs), max(xs)
        for t in tris:
            v = list(t)
            for j in (3, 6, 9):
                v[j] += x - lo
            out.append(v)
        x += hi - lo + 6.0
    write_stl(COUPON_STL, out)
    log(f"  coupon STL: {len(out)} triangles, {x - 6:.1f} mm long")


# ============================================================== pictures
def whiten(w, h, ch, pix, tol=7, light=150):
    n = w * h
    bg = bytearray(n)
    stack = [i for i in range(w)] + [(h - 1) * w + i for i in range(w)] + [j * w for j in range(h)] + \
        [j * w + w - 1 for j in range(h)]
    for i in stack:
        bg[i] = 1
    while stack:
        i = stack.pop()
        o = i * ch
        r, g, b = pix[o], pix[o + 1], pix[o + 2]
        y, x = divmod(i, w)
        for j in ((i - 1) if x > 0 else -1, (i + 1) if x < w - 1 else -1, (i - w) if y > 0 else -1,
                  (i + w) if y < h - 1 else -1):
            if j < 0 or bg[j]:
                continue
            q = j * ch
            r2, g2, b2 = pix[q], pix[q + 1], pix[q + 2]
            if r2 > light and g2 > light and b2 > light and abs(r2 - r) <= tol and abs(g2 - g) <= tol and abs(b2 - b) <= tol:
                bg[j] = 1
                stack.append(j)
    x0, y0, x1, y1 = w, h, -1, -1
    for i in range(n):
        if bg[i]:
            o = i * ch
            pix[o] = pix[o + 1] = pix[o + 2] = 255
        else:
            y, x = divmod(i, w)
            x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
    return x0, y0, x1, y1


def crop(w, h, ch, pix, box, margin=12):
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0 - margin), max(0, y0 - margin)
    x1, y1 = min(w - 1, x1 + margin), min(h - 1, y1 + margin)
    nw, nh = x1 - x0 + 1, y1 - y0 + 1
    out = bytearray(nw * nh * 3)
    for y in range(nh):
        src = pix[((y0 + y) * w + x0) * ch:((y0 + y) * w + x1 + 1) * ch]
        if ch == 4:
            src = bytes(b for k, b in enumerate(src) if k % 4 != 3)
        out[y * nw * 3:(y + 1) * nw * 3] = src
    return nw, nh, out


def no_floor_shadow(m):
    try:
        cfg = prop(m.ConfigurationManager, "ActiveConfiguration")._oleobj_
        sc = cfg.InvokeTypes(cfg.GetIDsOfNames("GetScene"), 0, pythoncom.DISPATCH_METHOD, (9, 0), ())
        for attr in ("FloorShadows", "FloorReflections"):
            sc.Invoke(sc.GetIDsOfNames(attr), 0, pythoncom.DISPATCH_PROPERTYPUT, 0, False)
    except Exception as e:
        log(f"  floor shadow left on: {e}")


def render(m, out, view="*Isometric", turn=None):
    os.makedirs(DIR_REN, exist_ok=True)
    m.Extension.SetUserPreferenceToggle(198, 0, True)
    try:
        m.Extension.HideFeatureManager(True)
    except Exception:
        pass
    try:
        m.ActiveView.DisplayMode = 5
    except Exception:
        pass
    no_floor_shadow(m)
    m.ShowNamedView2(view, -1)
    if turn:
        m.ActiveView.RotateAboutCenter(*turn)
    prop(m, "ViewZoomtofit2")
    raw = out[:-4] + "_raw.png"
    if m.SaveAs3(raw, 0, 1) != 0 or not os.path.exists(raw):
        problem(f"render {os.path.basename(out)} not saved")
        return None
    w, h, ch, pix = pngio.read_png(raw)
    box = whiten(w, h, ch, pix)
    nw, nh, outpix = crop(w, h, ch, pix, box)
    pngio.write_png(out, nw, nh, 3, outpix)
    os.remove(raw)
    log(f"  render {os.path.relpath(out, HERE)} ({nw} x {nh})")
    return nw, nh


# ============================================================== parts
def part_path(part, tag=""):
    # "PW" prefix: SolidWorks can't hold two documents with one file name (other projects' parts may be open)
    return os.path.join(DIR_PARTS, "PW" + part.file + tag + ".SLDPRT")


def model_volumes():
    p = os.path.join(HERE, "check_report.json")
    if not os.path.exists(p):
        raise SystemExit("run check_motion.py first: the build compares SolidWorks's volumes with its numbers")
    return json.load(open(p))["volumes"]


def build_part(sw, part, vols, render_to=None):
    log(f"Part {part.file}: {part.title}")
    t0 = time.time()
    b = PartBuilder(sw, part)
    nb, v_sketch, vol, failed = b.build()
    m = b.m
    quiet(m, False)
    path = part_path(part)
    saved = m.SaveAs3(path, 0, 1) == 0
    stl_ok, dims, tri, bed_area = False, None, 0, 0.0
    if part.printed:
        for k, v in ((69, True), (70, False), (191, False)):
            sw.SetUserPreferenceToggle(k, v)
        sw.SetUserPreferenceIntegerValue(78, 3)
        sw.SetUserPreferenceDoubleValue(2, 0.005 * MM)
        sw.SetUserPreferenceDoubleValue(3, math.radians(5))
        sp = os.path.join(DIR_TMP if part.name in D.COUPON else DIR_STL, stl_name(part))
        stl_ok = m.SaveAs3(sp, 0, 1) == 0
        if stl_ok:
            tri, dims, bed_area = orient_stl(sp, part.bed)
    if render_to:
        render(m, render_to)
    sw.CloseDoc(prop(m, "GetTitle"))
    rec = dict(file=part.file, features_failed=failed, bodies=nb, saved=saved, stl=stl_ok, stl_dims=dims,
               stl_bed_area=bed_area, triangles=tri, treatments=b.treat_log, volume_sketch=v_sketch, volume=vol)
    ok = (not failed) and nb == 1 and saved and (stl_ok or not part.printed)
    vm = vols.get(part.name)
    if vm:
        e1 = abs(v_sketch - vm["sketch"]) / vm["sketch"]
        e2 = abs(vol - vm["all"]) / vm["all"]
        d_sw, d_model = v_sketch - vol, vm["edge_delta"]
        d_tol = 0.05 * abs(d_model) + 1.0
        rec.update(model_sketch=vm["sketch"], model_all=vm["all"], err_sketch=e1, err_all=e2, delta_sw=d_sw,
                   delta_model=d_model, delta_tol=d_tol)
        vol_ok = (e1 < 0.04 and e2 < 0.04) or part.radius < 8
        delta_ok = abs(d_sw - d_model) <= d_tol
        rec.update(vol_ok=vol_ok, delta_ok=delta_ok)
        log(f"    volume before edge treatments {v_sketch:.1f} (model {vm['sketch']:.1f}, {100 * e1:.2f} %), after "
            f"{vol:.1f} (model {vm['all']:.1f}, {100 * e2:.2f} %)")
        log(f"    the edge treatments took off {d_sw:.2f} mm3 (model {d_model:.2f}, allowed +-{d_tol:.2f}) "
            f"{'ok' if delta_ok else '<-- MISMATCH'}")
        ok = ok and vol_ok and delta_ok
        if not vol_ok:
            problem(f"{part.file}: volume differs from design.py ({100 * e1:.1f} % / {100 * e2:.1f} %)")
        if not delta_ok:
            problem(f"{part.file}: edge treatments took off {d_sw:.2f} mm3, design.py says {d_model:.2f}")
    rec["ok"] = bool(ok)
    rec["signature"] = part_signature(part)
    rec["seconds"] = round(time.time() - t0)
    log(f"    failed {len(failed)}, bodies {nb}, saved {saved}, STL {dims} (bed contact {bed_area:.0f} mm2), "
        f"{rec['seconds']} s" + ("" if ok else "   <-- NOT OK"))
    for f in failed:
        log(f"      {f}")
    if not ok:
        problem(f"part {part.file} did not build cleanly")
    REPORT["parts"][part.name] = rec
    with open(LOG_JSON, "w") as fh:     # saved after every part: a crash keeps the parts already built
        json.dump(REPORT, fh, indent=1, default=float)
    S.memory_guard(f"after {part.file}")
    return rec


# ============================================================== assembly
def sw_vec(v):
    """design (x, y, z up) -> SolidWorks assembly (x, y up, z toward the viewer)"""
    return [v[0], v[2], -v[1]]


def xform_data(f):
    return (sw_vec(f.R[:, 0]) + sw_vec(f.R[:, 1]) + sw_vec(f.R[:, 2]) + [c * MM for c in sw_vec(f.o)]
            + [1, 0, 0, 0])


def design_angle(a):
    """z-rotation (deg, design frame) of a component from its Transform2 data"""
    return math.degrees(math.atan2(-a[2], a[0]))


class Assembly:
    def __init__(self, sw, I, model=None, theta=0.0, mates=True):
        self.sw, self.I = sw, I
        self.inst = {i.name: i for i in I}
        self.comp, self.cname, self.mates = {}, {}, []
        if model is not None:
            self.m = model
            comps = list(model.GetComponents(True) or [])
            self._match(comps)
            log(f"  reopened: {len(self.comp)}/{len(I)} components matched")
            return
        self.m = sw.NewDocument(sw.GetUserPreferenceStringValue(S.TEMPLATE_ASM), 0, 0, 0)
        MY_TITLES.append(prop(self.m, "GetTitle"))
        poses = D.group_poses(theta)
        for inst in I:
            c = self.m.AddComponent5(part_path(inst.part), 0, "", False, "", 0, 0, 0)
            if c is None:
                problem(f"add component {inst.name}")
                continue
            if prop(c, "IsFixed"):
                self.m.ClearSelection2(True)
                c.Select4(False, NOTHING, False)
                self.m.UnfixComponent()
            c.Transform2 = S.make_transform(sw, xform_data(D.instance_pose(inst, poses)))
            self.comp[inst.name], self.cname[inst.name] = c, prop(c, "Name2")
        prop(self.m, "EditRebuild3")
        if mates:
            self.m.ClearSelection2(True)
            for inst in I:
                if inst.group == "frame" and inst.name in self.comp:
                    self.comp[inst.name].Select4(True, NOTHING, False)
            self.m.FixComponent()
            self.m.ClearSelection2(True)

    def _match(self, comps):
        """components back to instances after a reopen: by part file, then by where they sit"""
        poses = D.group_poses(0.0)
        free = {}
        for c in comps:
            free.setdefault(prop(c, "Name2").rsplit("-", 1)[0], []).append(c)
        for inst in self.I:
            cands = free.get("PW" + inst.part.file, [])
            if not cands:
                continue
            want = np.array(xform_data(D.instance_pose(inst, poses))[9:12])
            best = min(cands, key=lambda c: np.linalg.norm(np.array(prop(c, "Transform2").ArrayData[9:12]) - want))
            cands.remove(best)
            self.comp[inst.name], self.cname[inst.name] = best, prop(best, "Name2")

    def title(self):
        t = prop(self.m, "GetTitle")
        return t[:-7] if t.upper().endswith(".SLDASM") else t

    def mate(self, label, mtype, sels, d=0.0, flip=False, angle=0.0, ratio=(1, 1)):
        m, title = self.m, self.title()
        m.ClearSelection2(True)
        ok = True
        for k, (inst, ent, typ) in enumerate(sels):
            nm = f"{self.cname[inst]}@{title}" if typ == "COMPONENT" else f"{ent}@{self.cname[inst]}@{title}"
            ok &= bool(m.Extension.SelectByID2(nm, typ, 0, 0, 0, k > 0, 1, NOTHING, 0))
        err = S.byref_i4()
        a = math.radians(angle)
        mt = m.AddMate5(mtype, 2, flip, d * MM, d * MM, d * MM, ratio[0], ratio[1], a, a, a, False, False, 0,
                        err) if ok else None
        m.ClearSelection2(True)
        good = mt is not None and err.value == 1
        self.mates.append((label, good))
        if not good:
            problem(f"mate {label} (selected {ok}, error {err.value})")
            return None
        last = self.last_mate()          # IMate2 has no Name under late binding: the newest Mates feature
        return last.Name if last is not None else None

    def axis_on(self, label, a, ax_a, b, ax_b):
        self.mate(label + " (axis)", MATE_COINC, [(a, ax_a, "AXIS"), (b, ax_b, "AXIS")])

    def planes(self, label, a, b, plane="Front Plane"):
        self.mate(label + " (height)", MATE_COINC, [(a, plane, "PLANE"), (b, plane, "PLANE")])

    def lock(self, a, b):
        self.mate(f"{a} locked to {b}", MATE_LOCK, [(a, "", "COMPONENT"), (b, "", "COMPONENT")])

    def carrier(self, nm):
        for i in self.I:
            if i.group == f"axis_{nm}" and (i.name.startswith("tube_") or i.name.startswith("rod_")):
                return i.name

    def gear_mate(self, flip=False, ratio=(D.Z_CENTRE, D.Z_KEY)):
        return self.mate("gear 60:30", MATE_GEAR, [("gear_centre", "AX_gear", "AXIS"), ("gear_key", "AX_gear", "AXIS")],
                         flip=flip, ratio=ratio)

    def add_mates(self):
        tp = "top_plate"
        self.axis_on("central shaft", "shaft", "AX_O", tp, "AX_O")
        self.planes("central shaft", "shaft", tp)
        for nm in ("ecc_E", "ecc_W", "ecc_N", "ecc_S", "gear_centre"):
            self.lock(nm, "shaft")
        self.axis_on("key shaft", "key_shaft", "AX_K", tp, "AX_K")
        self.planes("key shaft", "key_shaft", tp)
        for nm in ("knob", "cam", "clip_K", "gear_key"):
            self.lock(nm, "key_shaft")
        for nm, pp in D.PANELS.items():
            car = self.carrier(nm)
            ax = "AX_A" if pp["axis"] == D.AX_A else "AX_B"
            self.axis_on(car, car, "AX_axis", tp, ax)
            self.planes(car, car, tp)
            for i in self.I:
                if i.group == f"axis_{nm}" and i.name != car:
                    self.lock(i.name, car)
        prop(self.m, "EditRebuild3")
        for nm in D.PANELS:
            car = self.carrier(nm)
            self.axis_on(f"strap {nm} on its eccentric", f"link_{nm}", "AX_ring", f"ecc_{nm}", "AX_ecc")
            self.axis_on(f"link {nm} on rocker {nm}'s pin", f"link_{nm}", "AX_pin", car, "AX_pin")
            self.planes(f"link {nm}", f"link_{nm}", tp)
        prop(self.m, "EditRebuild3")
        self.gear = self.gear_mate()
        prop(self.m, "EditRebuild3")

    def mate_feature(self, name):
        grp = self.m.FeatureByName("Mates")
        s = grp.GetFirstSubFeature if grp is not None else None
        while s is not None:
            if s.Name == name:
                return s
            s = s.GetNextSubFeature
        return None

    def reverse_gear(self):
        """toggle the gear mate's Reverse through its definition (AddMate5's flip may not map to it)"""
        f = self.mate_feature(self.gear) if self.gear else None
        if f is None:
            return False
        try:
            fd = f.GetDefinition()
            fd.Reverse = not fd.Reverse
            ok = bool(f.ModifyDefinition(fd, self.m, NOTHING))
            prop(self.m, "EditRebuild3")
            return ok
        except Exception as e:
            log(f"  gear Reverse toggle failed: {e}")
            return False

    def last_mate(self):
        grp = self.m.FeatureByName("Mates")
        if grp is None:
            return None
        s, last = grp.GetFirstSubFeature, None
        while s is not None:
            last, s = s, s.GetNextSubFeature
        return last

    def delete_feature(self, f):
        self.m.ClearSelection2(True)
        f.Select2(False, 0)
        self.m.EditDelete()
        self.m.ClearSelection2(True)

    def mate_health(self):
        grp = self.m.FeatureByName("Mates")
        s = grp.GetFirstSubFeature if grp is not None else None
        n, bad = 0, []
        while s is not None:
            n += 1
            code = s.GetErrorCode2(byref_bool())
            if code != 0:
                bad.append(f"{s.Name} ({code})")
            s = s.GetNextSubFeature
        return n, bad

    def angle_of(self, inst):
        return design_angle(prop(self.comp[inst], "Transform2").ArrayData)

    def place(self, theta, groups=None):
        poses = D.group_poses(theta)
        for inst in self.I:
            if inst.name in self.comp and (groups is None or inst.group in groups):
                self.comp[inst.name].Transform2 = S.make_transform(self.sw, xform_data(D.instance_pose(inst, poses)))
        prop(self.m, "EditRebuild3")

    def full_check(self, theta):
        beat()
        poses = D.group_poses(theta)
        worst_mm, worst_deg, who = 0.0, 0.0, None
        for inst in self.I:
            c = self.comp.get(inst.name)
            if c is None:
                continue
            a = prop(c, "Transform2").ArrayData
            want = xform_data(D.instance_pose(inst, poses))
            dmm = max(abs(a[9 + k] - want[9 + k]) for k in range(3)) / MM
            R1 = np.array(a[:9]).reshape(3, 3)
            R2 = np.array(want[:9]).reshape(3, 3)
            ang = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(R1 @ R2.T) - 1) / 2))))
            if inst.name.startswith(ROUND_PARTS):
                ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(R1[2], R2[2]))))))
            if max(dmm / TOL_MM, ang / TOL_DEG) > max(worst_mm / TOL_MM, worst_deg / TOL_DEG):
                who = inst.name
            worst_mm, worst_deg = max(worst_mm, dmm), max(worst_deg, ang)
        return worst_mm, worst_deg, who

    def interference(self):
        idm = prop(self.m, "InterferenceDetectionManager")
        idm.TreatCoincidenceAsInterference = False
        idm.TreatSubAssembliesAsComponents = True
        idm.IncludeMultibodyPartInterferences = False
        out = []
        for itf in prop(idm, "GetInterferences") or []:
            names = [prop(c, "Name2") for c in prop(itf, "Components")]
            out.append((names, prop(itf, "Volume") / MM ** 3))
        prop(idm, "Done")
        return out

    def inst_of(self, cname):
        for k, v in self.cname.items():
            if v == cname:
                return k
        return cname


# ---------------------------------------------------------------- driving through the key (temporary angle mate)
def wrap(d):
    return (d + 180.0) % 360.0 - 180.0


class KeyDrive:
    """an angle mate between the key shaft's Right Plane and the deck's.  Its value v sets the key shaft's frame
    angle s * v + c; s and c come from two probes (cookbook 8).  Should values past 180 mirror, the mate is remade
    flipped (calibrated the same way) and the value that reaches the target is used"""

    def __init__(self, A):
        """calibrate from the assembled position (key at KEY_PSI) with two small moves, so the solver stays on the
        branch it is on; the flipped mate is only tried if the plain one doesn't drive"""
        self.A, self.name, self.flip, self.cal = A, None, False, {}
        for fl in (False, True):
            self._make(fl)
            self.cal[fl] = self._probe() if self.name else None
            if self.cal[fl] is not None:
                break
            A.place(0.0, groups=set(D.GROUPS_MOVING))
        self.ok = any(v is not None for v in self.cal.values())
        if not self.ok:
            problem("the key angle mate doesn't turn the key shaft: driven check skipped")
            self.remove()
            return
        c = self.cal[self.flip]
        log(f"  key drive (flip {self.flip}): key frame angle = {c[0]:+.0f} x value + {c[1] % 360:.2f}")
    def _make(self, fl):
        self.remove()
        self.name = self.A.mate(f"drive: key angle ({'flipped' if fl else 'plain'})", MATE_ANGLE,
                                [("key_shaft", "Right Plane", "PLANE"), ("top_plate", "Right Plane", "PLANE")],
                                angle=45.0, flip=fl)
        self.flip = fl

    def _probe(self):
        a1 = self._set_raw(40.0)
        a2 = self._set_raw(60.0)
        if a1 is None or a2 is None:
            return None
        d = wrap(a2 - a1)
        if abs(abs(d) - 20.0) > 0.5:
            log(f"  key drive probe moved the key {d:.2f} deg for 20")
            return None
        s = 1.0 if d > 0 else -1.0
        return s, (a1 - s * 40.0) % 360.0

    def _set_raw(self, v):
        if not self.name:
            return None
        p = self.A.m.Parameter(f"D1@{self.name}")
        if p is None:
            return None
        p.SetSystemValue3(math.radians(max(0.01, v % 360.0)), 1, NOTHING)
        prop(self.A.m, "EditRebuild3")
        return self.A.angle_of("key_shaft")

    def set_theta(self, theta):
        want = D.KEY_PSI + D.key_angle(theta)
        s, c = self.cal[self.flip]
        got = self._set_raw(((want - c) / s) % 360.0)
        return wrap(got - want) if got is not None else 999.0

    def remove(self):
        f = self.A.mate_feature(self.name) if self.name else None
        if f is not None:
            self.A.delete_feature(f)
        self.A.mates = [m for m in self.A.mates if not m[0].startswith("drive")]
        self.name = None


def drive_cycle(A, step=3.0):
    """two full key turns (shaft 0 -> 360) through the mates; every component checked at every step"""
    K = KeyDrive(A)
    if not K.ok:
        return None
    for t in (2.0, 4.0, 6.0, 8.0, 10.0):          # small steps: stay on the solver's branch
        kerr = K.set_theta(t)
    if abs(kerr) > 0.05:
        problem(f"key drive can't reach its target ({kerr:.2f} deg off): driven check skipped")
        K.remove()
        A.place(0.0, groups=set(D.GROUPS_MOVING))
        return None
    sh = A.angle_of("shaft")
    log(f"  probe: key set for shaft 10 deg -> shaft at {sh:+.2f} deg")
    if abs(sh - 10.0) > 0.5:
        log("  the gear mate turns the shaft wrong: trying its Reverse, then the ratio the other way")
        ok = False
        for attempt in ("reverse", "swap", "swap+reverse"):
            K.remove()
            A.place(0.0, groups=set(D.GROUPS_MOVING))
            if attempt == "reverse":
                done = A.reverse_gear()
            else:
                g = A.mate_feature(A.gear) if A.gear else None
                if g is not None:
                    A.delete_feature(g)
                A.mates = [m for m in A.mates if not m[0].startswith("gear")]
                A.gear = A.gear_mate(ratio=(D.Z_KEY, D.Z_CENTRE))
                prop(A.m, "EditRebuild3")
                done = A.gear is not None and (attempt == "swap" or A.reverse_gear())
            if not done:
                continue
            K = KeyDrive(A)
            if not K.ok or abs(K.set_theta(10.0)) > 0.05:
                continue
            sh = A.angle_of("shaft")
            log(f"  gear mate after '{attempt}': shaft at {sh:+.2f} deg for 10")
            if abs(sh - 10.0) < 0.5:
                ok = True
                break
        if not ok:
            problem("the gear mate could not be made to turn the shaft 1:2 the right way: driven check skipped")
            K.remove()
            return None
    rows, worst = [], (0.0, 0.0, None, None)
    th, nbad = 0.0, 0
    while th <= 360.0 + 1e-9:
        kerr = K.set_theta(th)
        mm, deg, who = A.full_check(th)
        rows.append(dict(theta=th, key_err=kerr, mm=mm, deg=deg, who=who))
        if mm > worst[0] or deg > worst[1]:
            worst = (max(mm, worst[0]), max(deg, worst[1]), who, th)
        if abs(kerr) > TOL_DEG or mm > TOL_MM or deg > TOL_DEG:
            nbad += 1
            if nbad <= 5:
                problem(f"driven: shaft {th:.0f} deg, key {kerr:+.3f} deg off, {who} off by {mm:.3f} mm / {deg:.3f} deg")
        prop(A.m, "ClearUndoList")
        if int(round(th / step)) % 30 == 29:
            S.memory_guard(f"drive {th:.0f}")
        th += step
    if nbad > 5:
        problem(f"driven: {nbad} positions off in all")
    log(f"  driven through the key, shaft 0 -> 360 in {step:g}-deg steps ({len(rows)} positions, key 2 full turns): "
        f"worst component {worst[0]:.4f} mm / {worst[1]:.4f} deg ({worst[2]} at shaft {worst[3]}), "
        f"{nbad} positions off")
    for t in (0.0, 90.0, 180.0, 270.0):
        r = min(rows, key=lambda r: abs(r["theta"] - t))
        log(f"    shaft {t:5.1f}: key {D.KEY_PSI + D.key_angle(t):7.1f} deg, panels N {D.panel_turn('N', t):+6.2f} "
            f"E {D.panel_turn('E', t):+6.2f}; worst {r['mm']:.4f} mm / {r['deg']:.4f} deg")
    K.set_theta(0.0)
    K.remove()
    prop(A.m, "EditRebuild3")
    return dict(rows=rows, worst_mm=worst[0], worst_deg=worst[1], who=worst[2], at=worst[3], off=nbad)

def assembly_main(sw, I):
    A = Assembly(sw, I)
    A.add_mates()
    n, bad = A.mate_health()
    mm, deg, who = A.full_check(0.0)
    log(f"  {n} mates, {len(bad)} unhealthy; at rest worst component {mm:.4f} mm / {deg:.4f} deg ({who})")
    REPORT["assembly"].update(mates=dict(count=n, bad=bad, list=A.mates), rest=dict(mm=mm, deg=deg, who=who))
    if mm > TOL_MM or deg > TOL_DEG:
        problem(f"placement at rest off by {mm:.3f} mm / {deg:.3f} deg ({who})")
    if bad:
        problem(f"unhealthy mates: {bad}")
    REPORT["assembly"]["drive"] = drive_cycle(A)
    n, bad = A.mate_health()
    mm, deg, who = A.full_check(0.0)
    log(f"  after driving: {n} mates, {len(bad)} unhealthy, worst {mm:.4f} mm / {deg:.4f} deg")
    REPORT["assembly"]["after_drive"] = dict(mates=n, bad=bad, mm=mm, deg=deg)
    ok = A.m.SaveAs3(ASM_PATH, 0, 1) == 0
    log(f"  saved {os.path.basename(ASM_PATH)}: {ok}")
    sw.CloseDoc(prop(A.m, "GetTitle"))
    m, err = S.open_doc(sw, ASM_PATH, 2)
    if m is None:
        problem(f"reopen failed ({err})")
    else:
        B = Assembly(sw, I, model=m)
        n2, bad2 = B.mate_health()
        mm, deg, who = B.full_check(0.0)
        log(f"  after reopen: {n2} mates ({len(bad2)} unhealthy), worst component {mm:.4f} mm / {deg:.4f} deg ({who})")
        REPORT["assembly"]["reopen"] = dict(mates=n2, bad=bad2, mm=mm, deg=deg)
        if mm > TOL_MM or deg > TOL_DEG or bad2:
            problem("reopened assembly differs")
        sw.CloseDoc(prop(m, "GetTitle"))


# ---------------------------------------------------------------- throwaway assembly: interference, envelope, pictures
def tess_points(comp, part):
    m = prop(comp, "GetModelDoc2") if comp is not None else None
    if m is None:
        problem(f"no model for {part.file}: left out of the envelope")
        return np.zeros((0, 3))
    pts = []
    for b in m.GetBodies2(0, True) or []:
        for f in b.GetFaces() or []:
            t = f.GetTessTriangles(True)
            if t:
                pts.append(np.array(t, float).reshape(-1, 3))
    if not pts:
        problem(f"no tessellation for {part.file}: left out of the envelope")
        return np.zeros((0, 3))
    return np.unique((np.concatenate(pts) / MM).round(3), axis=0)


def interference_and_pictures(sw, I):
    S.load_parts_windowless(sw, sorted({part_path(i.part) for i in I}))
    T = Assembly(sw, I, mates=False)
    angles = list(range(0, 360, 15)) + [0.5, 1, 2, 179, 179.5, 180.5, 181, 182, 358, 359, 359.5]
    rows = []
    for k, th in enumerate(sorted(set(float(a) for a in angles))):
        T.place(th, groups=set(D.GROUPS_MOVING))
        prop(T.m, "ClearUndoList")
        itf = T.interference()
        bad = []
        for names, vol in itf:
            insts = frozenset(T.inst_of(n) for n in names)
            if insts in ALLOWED_ITF and vol <= ALLOWED_ITF[insts]:
                continue
            bad.append((sorted(insts), vol))
        rows.append(dict(theta=th, all=[(n, v) for n, v in itf], unexpected=bad))
        log(f"  shaft {th:6.1f}: {len(itf)} interference(s), {len(bad)} unexpected"
            + "".join(f"\n      {a} {v:.3f} mm3" for a, v in itf))
        if bad:
            problem(f"shaft {th}: unexpected interference {bad}")
        if k % 6 == 5:
            S.memory_guard(f"interference {th}")
    REPORT["assembly"]["interference"] = rows
    # swept envelope from SolidWorks's own tessellation
    pts = {}
    for i in I:
        if i.part.name not in pts:
            pts[i.part.name] = tess_points(T.comp.get(i.name), i.part)
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for th in np.arange(0.0, 360.0, 3.0):
        poses = D.group_poses(th)
        for i in I:
            P = pts[i.part.name]
            if len(P):
                W = D.instance_pose(i, poses).apply(P)
                lo, hi = np.minimum(lo, W.min(0)), np.maximum(hi, W.max(0))
    size = (hi - lo).round(1).tolist()
    log(f"  swept envelope (SolidWorks tessellation, 120 positions): {size[0]} x {size[1]} x {size[2]} mm")
    REPORT["assembly"]["envelope"] = dict(lo=lo.tolist(), hi=hi.tolist(), size=size)
    # pictures: open, half way, closed, the drive from below
    for th, nm in ((0.0, "assembly_open"), (90.0, "assembly_half"), (180.0, "assembly_closed")):
        T.place(th, groups=set(D.GROUPS_MOVING))
        render(T.m, os.path.join(DIR_REN, nm + ".png"))
    T.place(60.0, groups=set(D.GROUPS_MOVING))
    for nm in ("top_plate", "centre_panel", "panel_E", "panel_W", "panel_N", "panel_S", "pin_C1", "pin_C2"):
        if nm in T.comp:
            T.comp[nm].Visible = 0
    render(T.m, os.path.join(DIR_REN, "assembly_drive.png"))
    for nm in ("floor",):
        if nm in T.comp:
            T.comp[nm].Visible = 0
    render(T.m, os.path.join(DIR_REN, "assembly_below.png"), turn=(math.radians(-70), 0.0))
    # one picture per assembly step: what is in so far, the step's new parts in colour, the rest ghosted
    T.place(0.0, groups=set(D.GROUPS_MOVING))
    done = []
    for k, (title, names, _) in enumerate(D.ASSEMBLY_STEPS):
        for i in I:
            c = T.comp.get(i.name)
            if c is None:
                continue
            if i.name in names:
                c.Visible = 1
                r, g, b = i.part.color
                c.SetMaterialPropertyValues2(r8([r, g, b, 0.6, 0.8, 0.45, 0.35, 0.0, 0.0]), 2, None)
            elif i.name in done:
                c.Visible = 1
                c.SetMaterialPropertyValues2(r8([0.80, 0.81, 0.83, 0.6, 0.6, 0.2, 0.2, 0.72, 0.0]), 2, None)
            else:
                c.Visible = 0
        prop(T.m, "GraphicsRedraw2")
        render(T.m, os.path.join(DIR_REN, f"step_{k + 1:02d}.png"))
        done += names
    sw.CloseDoc(prop(T.m, "GetTitle"))


def main():
    t0 = time.time()
    only, asm_only = None, "--asm-only" in sys.argv
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    vols = model_volumes()
    P, I = D.build()
    if os.path.exists(LOG_JSON):
        try:
            old = json.load(open(LOG_JSON))
            REPORT["parts"].update(old.get("parts", {}))
            if only is not None:
                REPORT["assembly"] = old.get("assembly", {})
        except Exception:
            pass
    for d in (DIR_PARTS, DIR_STL, DIR_REN, DIR_TMP):
        os.makedirs(d, exist_ok=True)
    if S.sw_running() and "--attach" not in sys.argv:
        # a crash in the user's own session could take their work down with it
        print("SolidWorks is already running (your session): close it, or pass --attach to build inside it")
        return
    sw, started = S.connect()
    sw.SetUserPreferenceToggle(249, False)
    settle(sw)
    sw.Visible = False                  # SolidWorks 2027: no window, no redraws (hidden builds haven't crashed)
    if started:
        start_watchdog()
        WATCH["on"] = True
    my_docs = [part_path(p) for p in P.values()] + [ASM_PATH]
    rebuilt = set()
    try:
        if not asm_only:
            for name, part in P.items():
                if only and name not in only:
                    continue
                rec = REPORT["parts"].get(name)
                if (only is None and "--force" not in sys.argv and rec and rec.get("ok")
                        and rec.get("signature") == part_signature(part) and os.path.exists(part_path(part))):
                    log(f"Part {part.file}: unchanged since its last clean build, kept")
                    continue
                ren = os.path.join(DIR_REN, f"{name}.png") if "--part-renders" in sys.argv else None
                for attempt in (1, 2, 3):
                    try:
                        build_part(sw, part, vols, render_to=ren)
                        rebuilt.add(part.file)
                        break
                    except (pywintypes.com_error, AttributeError) as e:
                        # 2027 can also die silently between parts: the next late-bound call then raises
                        # AttributeError ('<unknown>.GetTitle'), not an RPC error.  Restart if SolidWorks is gone
                        dead = sw_died(e) if isinstance(e, pywintypes.com_error) else sw_gone(sw)
                        if not dead or attempt == 3:
                            raise
                        log(f"  SolidWorks stopped responding while building {part.file} ({e.args[0]}); "
                            f"restarting it and trying again")
                        REPORT.setdefault("restarts", []).append(part.file)
                        sw, started = restart_sw(started)
            merge_coupon(P)
        # A rebuilt part is a new document to SolidWorks (new internal ids): an assembly saved before it opens with
        # "ID mismatch", its mates to that part lose their faces and planes, and nothing drags.  So whenever a part
        # the assembly uses was rebuilt, the assembly is mated and saved again (--parts-only skips that, and says so)
        stale = rebuilt & {i.part.file for i in I}
        if only is not None and stale:
            if "--parts-only" in sys.argv:
                problem(f"the assembly uses rebuilt part(s) {sorted(stale)}: run --asm-only before opening it")
            else:
                log(f"The assembly uses rebuilt part(s) {sorted(stale)}: mating and saving it again")
                only = None
        if only is None:
            S.load_parts_windowless(sw, sorted({part_path(i.part) for i in I}))
            log("Assembly with mates")
            assembly_main(sw, I)
            S.memory_guard("after the mated assembly")
            for attempt in (1, 2, 3):
                log("Interference, envelope and pictures (throwaway assembly placed from design.py)")
                WATCH["fired"] = False
                try:
                    interference_and_pictures(sw, I)
                    break
                except Exception as e:
                    # a dead SolidWorks shows as an RPC error, or (dynamic dispatch) as an AttributeError
                    if not (sw_died(e) or WATCH.get("fired")) or attempt == 3:
                        raise
                    log(f"  SolidWorks stopped responding in the interference pass ({e!r:.80}); restarting it and "
                        f"running the pass again")
                    REPORT.setdefault("restarts", []).append("interference pass")
                    sw, started = restart_sw(started)
                    S.load_parts_windowless(sw, sorted({part_path(i.part) for i in I}))
    except S.MemoryLimit as e:
        problem(str(e))
    except Exception as e:
        import traceback
        problem(f"build stopped: {e!r}")
        log(traceback.format_exc())
    finally:
        REPORT["log"] = LOG
        REPORT["seconds"] = round(time.time() - t0)
        with open(LOG_JSON, "w") as fh:
            json.dump(REPORT, fh, indent=1, default=float)
        S.close_mine(sw, my_docs, MY_TITLES)
        log(f"Done in {time.time() - t0:.0f} s; problems: {len(REPORT['problems'])}")
        if S.quit_if_mine(sw, started):
            log("SolidWorks closed (this build started it)")


if __name__ == "__main__":
    main()
