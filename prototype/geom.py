"""EdgeTest - geometry engine (vectorized 2.5-D solids) with edge treatments.

Every part is a list of 2.5-D features: a union of 2-D shapes (circles, convex polygons, rounded convex polygons,
segments, concave-fillet webs) in the plane across one of the part's local axes, boss- or cut-extruded over a range
along that axis, applied in order.  A feature's axis is "z" (shapes in (x, y)), "x" (shapes in (y, z)) or "y"
(shapes in (z, x)).

Edge treatments (the solidworks skill's "Edge treatment" rules), in two kinds:
  * sketch treatments - drawn into the 2.5-D sketches, so they never fail in SolidWorks:
      RoundPoly(pts, r)   a convex polygon with every corner rounded r (the edges along the feature's axis);
      facet_poly(pts, d)  a convex polygon with its corners cut by 45-degree facets of leg d;
      Web(...)            the material a concave fillet adds in an inside corner, as its own boss feature;
  * edge treatments - SolidWorks fillet/chamfer features on the outline of a boss's end face ("caps") or a cut's
    mouth, given as a Profile: fillet(r), chamfer(d) (45 deg) or facet(d, rf, round=...) (a 45-degree chamfer whose
    own edges are then filleted rf).

TREAT switches either kind off, so the checks can compare a part with and without its treatments.  Caches key on it.

All lengths mm.  numpy arrays of points are (N, 3).
"""
import math

import numpy as np

SQ2 = math.sqrt(2.0)
AXES = {"z": (0, 1, 2), "x": (1, 2, 0), "y": (2, 0, 1)}     # (u, v, w) = point[i] for i in AXES[axis]
BIG = 1000.0
TREAT = {"sketch": True, "edges": True}


def treat_key():
    return (TREAT["sketch"], TREAT["edges"])


class treatments:
    """with treatments(sketch=False, edges=False): ...  - build or evaluate parts without them"""

    def __init__(self, sketch=True, edges=True):
        self.want = {"sketch": sketch, "edges": edges}

    def __enter__(self):
        self.old = dict(TREAT)
        TREAT.update(self.want)
        return self

    def __exit__(self, *a):
        TREAT.update(self.old)


# ============================================================== 2-D shapes
def _ccw(pts):
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if a > 0 else list(reversed(pts))


class Circle:
    kind = "circle"

    def __init__(self, cx, cy, r):
        self.cx, self.cy, self.r = float(cx), float(cy), float(r)

    def sd(self, u, v):
        return np.hypot(u - self.cx, v - self.cy) - self.r

    def boundary(self, step):
        n = max(16, int(2 * math.pi * self.r / step))
        t = 2 * math.pi * (np.arange(n) + 0.5) / n
        c, s = np.cos(t), np.sin(t)
        return self.cx + self.r * c, self.cy + self.r * s

    def bbox(self):
        return self.cx - self.r, self.cy - self.r, self.cx + self.r, self.cy + self.r

    def area(self):
        return math.pi * self.r ** 2


class Poly:
    """convex polygon"""
    kind = "poly"

    def __init__(self, pts):
        self.pts = _ccw([(float(p[0]), float(p[1])) for p in pts])
        e = []
        for (ax, ay), (bx, by) in zip(self.pts, self.pts[1:] + self.pts[:1]):
            L = math.hypot(bx - ax, by - ay)
            nx, ny = (by - ay) / L, -(bx - ax) / L
            e.append((nx, ny, nx * ax + ny * ay, ax, ay, bx, by))
        self.edges = e

    def sd(self, u, v):
        inside = None
        for nx, ny, c, *_ in self.edges:
            d = nx * u + ny * v - c
            inside = d if inside is None else np.maximum(inside, d)
        out = None
        for nx, ny, c, ax, ay, bx, by in self.edges:
            dx, dy = bx - ax, by - ay
            t = np.clip(((u - ax) * dx + (v - ay) * dy) / (dx * dx + dy * dy), 0.0, 1.0)
            d = np.hypot(u - ax - t * dx, v - ay - t * dy)
            out = d if out is None else np.minimum(out, d)
        return np.where(inside <= 0, inside, out)

    def boundary(self, step):
        us, vs = [], []
        for nx, ny, c, ax, ay, bx, by in self.edges:
            L = math.hypot(bx - ax, by - ay)
            n = max(1, int(L / step))
            t = (np.arange(n) + 0.5) / n
            us.append(ax + (bx - ax) * t)
            vs.append(ay + (by - ay) * t)
        return np.concatenate(us), np.concatenate(vs)

    def sketch_items(self):
        return [("line", p, q) for p, q in zip(self.pts, self.pts[1:] + self.pts[:1])]

    def bbox(self):
        xs, ys = [p[0] for p in self.pts], [p[1] for p in self.pts]
        return min(xs), min(ys), max(xs), max(ys)

    def area(self):
        p = self.pts
        return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))


class RoundedConvex:
    """a convex polygon (counter-clockwise points) with vertex k rounded by radii[k] (0 = sharp): an exact signed
    distance, its outline as lines and tangent arcs, and boundary samples"""

    def __init__(self, pts, radii):
        pts = [(float(a), float(b)) for a, b in pts]
        if _ccw(list(pts)) != pts:
            raise ValueError("RoundedConvex wants counter-clockwise points")
        self.poly = Poly(pts)
        self.pts, self.radii = self.poly.pts, [float(r) for r in radii]
        E = self.poly.edges
        n = len(self.pts)
        self.corners = []           # per vertex: None, or (cx, cy, r, n_prev, n_next, t_prev, t_next)
        for k in range(n):
            r = self.radii[k]
            if r <= 0:
                self.corners.append(None)
                continue
            a, b = E[k - 1], E[k]
            det = a[0] * b[1] - a[1] * b[0]
            ca, cb = a[2] - r, b[2] - r
            cx, cy = (ca * b[1] - a[1] * cb) / det, (a[0] * cb - ca * b[0]) / det
            tp, tn = (cx + r * a[0], cy + r * a[1]), (cx + r * b[0], cy + r * b[1])
            self.corners.append((cx, cy, r, (a[0], a[1]), (b[0], b[1]), tp, tn))
        # every edge must keep a straight part (the radii fit)
        for k in range(n):
            p0 = self.corners[k][6] if self.corners[k] else self.pts[k]
            j = (k + 1) % n
            p1 = self.corners[j][5] if self.corners[j] else self.pts[j]
            ex, ey = self.pts[j][0] - self.pts[k][0], self.pts[j][1] - self.pts[k][1]
            if (p1[0] - p0[0]) * ex + (p1[1] - p0[1]) * ey < -1e-9:
                raise ValueError(f"rounding radii {self.radii[k]:g}/{self.radii[j]:g} too big for edge {k} "
                                 f"({math.hypot(ex, ey):.2f} long)")

    def sd(self, u, v):
        d = self.poly.sd(u, v)
        for c in self.corners:
            if c is None:
                continue
            cx, cy, r, (pa, pb), (na, nb), _, _ = c
            du, dv = u - cx, v - cy
            det = pa * nb - pb * na
            al = (du * nb - dv * na) / det          # (du, dv) = al * n_prev + be * n_next
            be = (pa * dv - pb * du) / det
            wedge = (al >= 0) & (be >= 0)
            d = np.where(wedge, np.maximum(d, np.hypot(du, dv) - r), d)
        return d

    def items(self):
        """the outline, counter-clockwise: ('line', p, q) and ('arc', start, end, mid)"""
        n = len(self.pts)
        out = []
        for k in range(n):
            c = self.corners[k]
            if c is not None:
                cx, cy, r, (pa, pb), (na, nb), tp, tn = c
                mx, my = pa + na, pb + nb
                L = math.hypot(mx, my)
                out.append(("arc", tp, tn, (cx + r * mx / L, cy + r * my / L)))
            j = (k + 1) % n
            p0 = c[6] if c else self.pts[k]
            p1 = self.corners[j][5] if self.corners[j] else self.pts[j]
            if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 1e-9:
                out.append(("line", p0, p1))
        return out

    def boundary(self, step):
        return sample_items(self.items(), step)


def sample_items(items, step):
    us, vs = [], []
    for it in items:
        if it[0] == "line":
            (ax, ay), (bx, by) = it[1], it[2]
            n = max(1, int(math.hypot(bx - ax, by - ay) / step))
            t = (np.arange(n) + 0.5) / n
            us.append(ax + (bx - ax) * t)
            vs.append(ay + (by - ay) * t)
        else:
            (ax, ay), (bx, by), (mx, my) = it[1], it[2], it[3]
            cx, cy, r = _circle3(it[1], it[2], it[3])
            a0, a1, am = (math.atan2(p[1] - cy, p[0] - cx) for p in (it[1], it[2], it[3]))
            # go from a0 to a1 through am
            span = (a1 - a0) % (2 * math.pi)
            if (am - a0) % (2 * math.pi) > span:
                span -= 2 * math.pi
            n = max(2, int(abs(span) * r / step))
            a = a0 + span * (np.arange(n) + 0.5) / n
            us.append(cx + r * np.cos(a))
            vs.append(cy + r * np.sin(a))
    if not us:
        return np.zeros(0), np.zeros(0)
    return np.concatenate(us), np.concatenate(vs)


def _circle3(p, q, s):
    ax, ay = p
    bx, by = q
    cx, cy = s
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return ux, uy, math.hypot(ax - ux, ay - uy)


class RoundPoly:
    """sketch treatment: a convex polygon with every corner rounded r (its edges along the feature's axis).  With
    TREAT['sketch'] off it is the plain polygon."""
    kind = "rpoly"

    def __init__(self, pts, r):
        self.base = Poly(pts)
        self.pts = self.base.pts
        self.r = float(r)
        self.round = RoundedConvex(self.pts, [self.r] * len(self.pts))

    def _shape(self):
        return self.round if TREAT["sketch"] else self.base

    def sd(self, u, v):
        return self._shape().sd(u, v)

    def boundary(self, step):
        return self.round.boundary(step) if TREAT["sketch"] else self.base.boundary(step)

    def sketch_items(self):
        return self.round.items() if TREAT["sketch"] else self.base.sketch_items()

    def bbox(self):
        return self.base.bbox()


def facet_poly(pts, d, which=None):
    """a convex polygon with its corners (all, or the indices in `which`, of the counter-clockwise points) cut by
    straight facets d back along both edges: the style's angular silhouette (45 deg at a right-angle corner)"""
    pts = _ccw([(float(a), float(b)) for a, b in pts])
    n = len(pts)
    out = []
    for k in range(n):
        p, a, b = pts[k], pts[k - 1], pts[(k + 1) % n]
        if which is not None and k not in which:
            out.append(p)
            continue
        for q in (a, b):
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            out.append((p[0] + (q[0] - p[0]) * d / L, p[1] + (q[1] - p[1]) * d / L))
    return out


class Web:
    """sketch treatment: the material a concave fillet of radius r adds in an inside corner.

    corner (cx, cy): where the two faces meet; e1, e2: unit vectors along face 1 and face 2, away from the corner, on
    the open side (the empty wedge lies between them).  The web's outline is the true outline there: the arc, then
    `along` mm straight on along each face past the arc's ends (the faces must stay flat that far), then it turns
    `into` mm back into the two neighbouring parts' material, where it is hidden.  Then a cap treatment of the web
    matches the neighbours' along the joint.  Use along and into of at least twice the largest cap treatment's reach
    plus 0.5.  With TREAT['sketch'] off the web is empty."""
    kind = "web"

    def __init__(self, corner, e1, e2, r, along, into):
        V = np.array(corner, float)
        e1, e2 = np.array(e1, float) / np.linalg.norm(e1), np.array(e2, float) / np.linalg.norm(e2)
        th = math.acos(max(-1.0, min(1.0, float(e1 @ e2))))
        if not (0.2 < th < math.pi - 0.2):
            raise ValueError("web corner angle out of range")
        bis = (e1 + e2) / np.linalg.norm(e1 + e2)
        C = V + bis * r / math.sin(th / 2)
        t = r / math.tan(th / 2)
        T1, T2 = V + e1 * t, V + e2 * t
        n1 = e2 - (e2 @ e1) * e1                    # face 1's normal toward the open side
        n1 /= np.linalg.norm(n1)
        n2 = e1 - (e1 @ e2) * e2
        n2 /= np.linalg.norm(n2)
        self.r, self.c = float(r), (float(C[0]), float(C[1]))
        self.T1, self.T2 = tuple(T1), tuple(T2)
        A1, A2 = V + e1 * (t + along), V + e2 * (t + along)          # where the straight runs end
        deep = V - into * n1 - into * n2
        # the material outline: arc T1 -> T2, along face 2, into part 2, across, back out of part 1, along face 1
        self.ring = [tuple(T1), tuple(T2), tuple(A2), tuple(A2 - into * n2), tuple(deep), tuple(A1 - into * n1),
                     tuple(A1)]
        self.hull = Poly([tuple(A1), tuple(A2), tuple(A2 - into * n2), tuple(deep), tuple(A1 - into * n1)])
        # the open corner beyond the arc's chord is not material
        self.open = Poly([tuple(T1), tuple(T2), tuple(T2 + e2 * BIG / 10), tuple(T1 + e1 * BIG / 10 + e2 * BIG / 10),
                          tuple(T1 + e1 * BIG / 10)])
        self.pts = self.hull.pts
        mid = np.array(C) + (V - C) / np.linalg.norm(V - C) * r
        self.mid = (float(mid[0]), float(mid[1]))

    def sd(self, u, v):
        if not TREAT["sketch"]:
            return np.full(np.shape(u), BIG)
        return np.maximum(np.maximum(self.hull.sd(u, v), self.r - np.hypot(u - self.c[0], v - self.c[1])),
                          -self.open.sd(u, v))

    def sketch_items(self):
        R = self.ring
        return [("arc", R[0], R[1], self.mid)] + [("line", R[k], R[(k + 1) % len(R)]) for k in range(1, len(R))]

    def boundary(self, step):
        if not TREAT["sketch"]:
            return np.zeros(0), np.zeros(0)
        return sample_items(self.sketch_items(), step)

    def bbox(self):
        return self.hull.bbox()


class Segment:
    """a disk (cx, cy, r) cut down to a convex polygon: drawn in SolidWorks with the polygon's edges inside the disk
    and true arcs between them"""
    kind = "segment"

    def __init__(self, cx, cy, r, poly):
        self.cx, self.cy, self.r, self.poly = float(cx), float(cy), float(r), poly
        self.disk = Circle(cx, cy, r)
        self.pts = poly.pts

    def sd(self, u, v):
        return np.maximum(self.disk.sd(u, v), self.poly.sd(u, v))     # exact sign, a lower bound outside

    def edge_parts(self):
        out = []
        for nx, ny, c, ax, ay, bx, by in self.poly.edges:
            dx, dy = bx - ax, by - ay
            fx, fy = ax - self.cx, ay - self.cy
            A, B, C = dx * dx + dy * dy, 2 * (fx * dx + fy * dy), fx * fx + fy * fy - self.r * self.r
            disc = B * B - 4 * A * C
            if disc <= 0:
                continue
            s = math.sqrt(disc)
            t0, t1 = max(0.0, (-B - s) / (2 * A)), min(1.0, (-B + s) / (2 * A))
            if t1 > t0 + 1e-12:
                out.append(((ax + dx * t0, ay + dy * t0), (ax + dx * t1, ay + dy * t1)))
        return out

    def arcs(self):
        pts = [p for e in self.edge_parts() for p in e]
        on = [p for p in pts if abs(math.hypot(p[0] - self.cx, p[1] - self.cy) - self.r) < 1e-7]
        angs = sorted({round(math.atan2(p[1] - self.cy, p[0] - self.cx), 10) for p in on})
        out = []
        P = lambda a: (self.cx + self.r * math.cos(a), self.cy + self.r * math.sin(a))
        for k, a0 in enumerate(angs):
            a1 = angs[(k + 1) % len(angs)] + (2 * math.pi if k + 1 == len(angs) else 0.0)
            am = 0.5 * (a0 + a1)
            if self.poly.sd(np.array(P(am)[0]), np.array(P(am)[1])) < 0:
                out.append((P(a0), P(a1), P(am)))
        return out

    def sketch_items(self):
        return [("line", a, b) for a, b in self.edge_parts()] + [("arc", a, b, m) for a, b, m in self.arcs()]

    def boundary(self, step):
        return sample_items(self.sketch_items(), step)

    def bbox(self):
        x0, y0, x1, y1 = self.poly.bbox()
        return (max(x0, self.cx - self.r), max(y0, self.cy - self.r), min(x1, self.cx + self.r),
                min(y1, self.cy + self.r))


# ---------------------------------------------------------------- shape helpers
def rect(x0, y0, x1, y1):
    return Poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def seg(p, q, w):
    """rectangle of width w along segment p -> q"""
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy)
    ox, oy = -dy / L * w / 2, dx / L * w / 2
    return Poly([(p[0] + ox, p[1] + oy), (q[0] + ox, q[1] + oy), (q[0] - ox, q[1] - oy), (p[0] - ox, p[1] - oy)])


def polar(r, deg, cx=0.0, cy=0.0):
    return cx + r * math.cos(math.radians(deg)), cy + r * math.sin(math.radians(deg))


def teardrop(cx, cy, r, toward=90.0):
    """a round hole with a 45-degree roof pointing `toward` (deg, in the sketch plane)"""
    a = math.radians(toward)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    tip = (cx + ux * r * SQ2, cy + uy * r * SQ2)
    t1 = (cx + (ux + px) * r / SQ2, cy + (uy + py) * r / SQ2)
    t2 = (cx + (ux - px) * r / SQ2, cy + (uy - py) * r / SQ2)
    return [Circle(cx, cy, r), Poly([t1, tip, t2, (cx, cy)])]


# ============================================================== edge treatment profiles
class Profile:
    """the cross-section of an edge treatment on a convex 90-degree edge: the material kept, in (a, b) = (signed
    distance across the side face, across the end face), both <= 0 inside.

      fillet(r)                      a quarter round r
      chamfer(d)                     a 45-degree chamfer, d along both faces
      facet(d, rf, round="both")     a 45-degree chamfer d whose own two edges are filleted rf; round="side" rounds
                                     only the edge on the side face (for a bed edge: the edge on the bed stays sharp),
                                     "cap" only the edge on the end face
    """

    def __init__(self, kind, d=0.0, r=0.0, rf=0.0, round="both"):
        self.kind, self.d, self.r, self.rf, self.round = kind, float(d), float(r), float(rf), round
        if kind == "fillet":
            pts, radii = [(-BIG, -BIG), (0.0, -BIG), (0.0, 0.0), (-BIG, 0.0)], [0, 0, r, 0]
        else:
            rs = rf if (kind == "facet" and round in ("both", "side")) else 0.0
            rc = rf if (kind == "facet" and round in ("both", "cap")) else 0.0
            pts, radii = [(-BIG, -BIG), (0.0, -BIG), (0.0, -d), (-d, 0.0), (-BIG, 0.0)], [0, 0, rs, rc, 0]
        self.shape = RoundedConvex(pts, radii)
        self.reach = r if kind == "fillet" else d

    def sd(self, a, b):
        return self.shape.sd(np.maximum(a, -BIG / 2), np.maximum(b, -BIG / 2))

    def boundary(self, step):
        """(a, b) samples of the treated surface, plus 0.5 of the plain faces either side"""
        a, b = self.shape.boundary(step)
        lim = -(self.reach + 0.5)
        m = (a >= lim) & (b >= lim)
        return a[m], b[m]

    def rounds(self):
        """which SolidWorks steps build it: [('fillet', r)] or [('chamfer', d)] or chamfer then fillets"""
        if self.kind == "fillet":
            return [("fillet", self.r)]
        steps = [("chamfer", self.d)]
        if self.kind == "facet" and self.rf > 0:
            steps.append(("fillet_facet", self.rf, self.round))
        return steps

    def key(self):
        return (self.kind, round(self.d, 4), round(self.r, 4), round(self.rf, 4), self.round)

    def __repr__(self):
        if self.kind == "fillet":
            return f"fillet R{self.r:g}"
        if self.kind == "chamfer":
            return f"chamfer {self.d:g} x 45"
        return f"facet {self.d:g} x 45 + R{self.rf:g} ({self.round})"


def fillet(r):
    return Profile("fillet", r=r)


def chamfer(d):
    return Profile("chamfer", d=d)


def facet(d, rf, round="both"):
    return Profile("facet", d=d, rf=rf, round=round)


# ============================================================== features and parts
class Feature:
    """caps: {"top": Profile, "bottom": Profile} - edge treatment of a boss's end faces' outline (top = the w1 face);
    mouths: [(w_face, side, Profile)] - a cut's mouth on the face at w_face, side +1 when the material is at
    w < w_face (a face looking toward +w), -1 when it is at w > w_face."""

    def __init__(self, op, shapes, w0, w1, label="", axis="z", caps=None, mouths=None):
        self.op, self.shapes, self.w0, self.w1, self.label, self.axis = op, list(shapes), float(w0), float(w1), label, axis
        self.caps = dict(caps or {})
        self.mouths = list(mouths or [])
        self.idx = AXES[axis]
        bx = [s.bbox() for s in self.shapes]
        self.ub = (min(b[0] for b in bx), min(b[1] for b in bx), max(b[2] for b in bx), max(b[3] for b in bx))

    def uvw(self, P):
        i, j, k = self.idx
        return P[:, i], P[:, j], P[:, k]

    def sd2(self, u, v):
        d = None
        for s in self.shapes:
            e = s.sd(u, v)
            d = e if d is None else np.minimum(d, e)
        return d

    def sd(self, P):
        u, v, w = self.uvw(P)
        d = self.sd2(u, v)
        dw = np.maximum(self.w0 - w, w - self.w1)
        both = (d > 0) & (dw > 0)
        out = np.where(both, np.hypot(np.maximum(d, 0), np.maximum(dw, 0)), np.maximum(d, dw))
        if self.op == "boss" and self.caps and TREAT["edges"]:
            if "top" in self.caps:
                out = np.maximum(out, self.caps["top"].sd(d, w - self.w1))
            if "bottom" in self.caps:
                out = np.maximum(out, self.caps["bottom"].sd(d, self.w0 - w))
        return out

    def mouth_sd(self, P, d_part):
        """apply this cut's mouth treatments to the part's signed distance"""
        if not (self.mouths and TREAT["edges"]):
            return d_part
        u, v, w = self.uvw(P)
        a = -self.sd2(u, v)
        for wf, side, prof in self.mouths:
            b = side * (w - wf)
            R = prof.reach + 0.5
            zone = (a > -R) & (a < R) & (b > -R) & (b < R)
            d_part = np.where(zone, np.maximum(d_part, prof.sd(a, b)), d_part)
        return d_part

    def point(self, u, v, w):
        out = [None, None, None]
        i, j, k = self.idx
        out[i], out[j], out[k] = u, v, w
        return out

    def bounds(self):
        lo, hi = [0.0] * 3, [0.0] * 3
        i, j, k = self.idx
        lo[i], lo[j], lo[k] = self.ub[0], self.ub[1], self.w0
        hi[i], hi[j], hi[k] = self.ub[2], self.ub[3], self.w1
        return lo, hi

    def outline(self, step):
        """samples of the 2-D outline with outward unit normals"""
        us, vs = [], []
        for s in self.shapes:
            u, v = s.boundary(step)
            us.append(u)
            vs.append(v)
        u, v = np.concatenate(us), np.concatenate(vs)
        e = 1e-4
        nu = self.sd2(u + e, v) - self.sd2(u - e, v)
        nv = self.sd2(u, v + e) - self.sd2(u, v - e)
        L = np.hypot(nu, nv)
        L[L == 0] = 1.0
        return u, v, nu / L, nv / L

    def surface_points(self, step):
        """points on this feature's own surface (side walls, end caps, edge treatments), local coordinates"""
        us, vs = [], []
        for s in self.shapes:
            u, v = s.boundary(step)
            us.append(u)
            vs.append(v)
        u, v = np.concatenate(us), np.concatenate(vs)
        nw = max(2, int((self.w1 - self.w0) / step) + 1)
        w = np.linspace(self.w0, self.w1, nw)
        U = np.repeat(u, nw)
        V = np.repeat(v, nw)
        W = np.tile(w, len(u))
        pts = [np.stack(self.point(U, V, W), axis=1)]
        u0, v0, u1, v1 = self.ub
        gu = np.arange(u0 + step / 2, u1, step)
        gv = np.arange(v0 + step / 2, v1, step)
        if len(gu) and len(gv):
            GU, GV = np.meshgrid(gu, gv)
            GU, GV = GU.ravel(), GV.ravel()
            m = self.sd2(GU, GV) < 0
            GU, GV = GU[m], GV[m]
            for ww in (self.w0, self.w1):
                pts.append(np.stack(self.point(GU, GV, np.full(len(GU), ww)), axis=1))
        if TREAT["edges"] and (self.caps or self.mouths) and len(u):
            ou, ov, nu, nv = self.outline(step)
            jobs = []
            if self.op == "boss":
                if "top" in self.caps:
                    jobs.append((self.caps["top"], self.w1, 1.0, 1.0))
                if "bottom" in self.caps:
                    jobs.append((self.caps["bottom"], self.w0, -1.0, 1.0))
            else:
                for wf, side, prof in self.mouths:
                    jobs.append((prof, wf, side, -1.0))
            for prof, wc, sw, sn in jobs:
                pa, pb = prof.boundary(step)
                A = np.repeat(pa, len(ou))
                B = np.repeat(pb, len(ou))
                UU, VV = np.tile(ou, len(pa)), np.tile(ov, len(pa))
                NU, NV = np.tile(nu, len(pa)), np.tile(nv, len(pa))
                # boss: a = sd2 (outward +); cut mouth: a = -sd2, so move the other way
                pts.append(np.stack(self.point(UU + sn * A * NU, VV + sn * A * NV, wc + sw * B), axis=1))
        return np.concatenate(pts)


class Part:
    """bed: the face that goes on the print bed - 'zmin', 'zmax', 'xmin', 'xmax', 'ymin', 'ymax' (that local face
    down) or 'upright'.  axes / planes: named reference geometry for the assembly.  infill: % for the print."""

    def __init__(self, name, num, title, color, qty=1, spares=0, printed=True, bed="zmin", notes="", infill=40,
                 material="PETG", layer=0.2, file=None):
        self.name, self.num, self.title, self.color = name, num, title, color
        self.qty, self.spares, self.printed, self.bed, self.notes = qty, spares, printed, bed, notes
        self.infill, self.material, self.layer = infill, material, layer
        self._file = file
        self.features = []
        self.threads = []
        self.axes, self.planes = {}, {}

    @property
    def file(self):
        return self._file or f"{self.num}_{self.name}"

    def boss(self, shapes, w0, w1, label="", axis="z", caps=None):
        self.features.append(Feature("boss", shapes if isinstance(shapes, list) else [shapes], w0, w1, label, axis,
                                     caps=caps))
        return self

    def cut(self, shapes, w0, w1, label="", axis="z", mouths=None):
        self.features.append(Feature("cut", shapes if isinstance(shapes, list) else [shapes], w0, w1, label, axis,
                                     mouths=mouths))
        return self

    def sd(self, P):
        """signed distance, exact sign, a lower bound of the distance (local coordinates)"""
        d = None
        for f in self.features:
            e = f.sd(P)
            if f.op == "boss":
                d = e if d is None else np.minimum(d, e)
            else:
                d = np.maximum(d, -e)
                d = f.mouth_sd(P, d)
        return d

    def finish(self):
        lo, hi = [math.inf] * 3, [-math.inf] * 3
        for f in self.features:
            if f.op != "boss":
                continue
            a, b = f.bounds()
            lo = [min(lo[i], a[i]) for i in range(3)]
            hi = [max(hi[i], b[i]) for i in range(3)]
        self.box = (np.array(lo), np.array(hi))
        self.centre = 0.5 * (self.box[0] + self.box[1])
        self.radius = 0.5 * float(np.linalg.norm(self.box[1] - self.box[0]))
        self._surf = {}
        self._mass = {}
        return self

    def ref(self, axes=None, planes=None):
        self.axes.update(axes or {})
        self.planes.update(planes or {})
        return self.finish()

    def surface(self, step=0.6):
        """points on the part's surface (local), from every feature's surface kept where |sd| is small"""
        key = (step, treat_key())
        if key not in self._surf:
            pts = np.concatenate([f.surface_points(step) for f in self.features])
            d = self.sd(pts)
            self._surf[key] = pts[np.abs(d) < 0.02]
        return self._surf[key]

    def signature(self):
        out = [treat_key()]
        for f in self.features:
            sh = []
            for s in f.shapes:
                if s.kind == "circle":
                    sh.append((round(s.cx, 4), round(s.cy, 4), round(s.r, 4)))
                else:
                    sh.append((s.kind, getattr(s, "r", 0), tuple((round(a, 4), round(b, 4)) for a, b in s.pts)))
            out.append((f.op, f.axis, round(f.w0, 4), round(f.w1, 4), tuple(sh),
                        tuple((k, p.key()) for k, p in sorted(f.caps.items())),
                        tuple((round(w, 4), s, p.key()) for w, s, p in f.mouths)))
        return repr(out)

    def lattice(self, h, pad=0.0):
        lo, hi = self.box
        return [np.arange(math.floor((lo[i] - pad) / h) * h + h / 2, hi[i] + pad, h) for i in range(3)]

    def voxels(self, h=0.6):
        axes = self.lattice(h)
        G = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
        out = []
        for k in range(0, len(G), 400000):
            g = G[k:k + 400000]
            out.append(g[self.sd(g) < 0])
        return np.concatenate(out) if out else np.zeros((0, 3)), h

    def volume_props(self, h=0.6):
        """volume (mm3), centroid (local), second moments about the centroid (3x3, mm5 per unit density)"""
        key = (h, treat_key())
        if key not in self._mass:
            P, h = self.voxels(h)
            V = len(P) * h ** 3
            c = P.mean(axis=0) if len(P) else np.zeros(3)
            Q = P - c
            S = (Q.T @ Q) * h ** 3
            self._mass[key] = (V, c, S)
        return self._mass[key]

    # ---------------------------------------------------------- edge-treatment checks
    def treat_delta(self, h=0.4, sub=4, seed=1):
        """volume the SolidWorks edge treatments (fillet/chamfer features) remove (+) or add (-), mm3: the part with
        and without TREAT['edges'], counted only in the cells where they differ, at one jittered point per fine cell
        (h / sub): stratified sampling, an error well under 1 mm3 at these sizes"""
        axes = self.lattice(h, pad=h)
        G = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1)
        shp = G.shape[:3]
        G = G.reshape(-1, 3)
        with treatments(sketch=TREAT["sketch"], edges=True):
            a = np.concatenate([self.sd(G[k:k + 300000]) for k in range(0, len(G), 300000)])
        with treatments(sketch=TREAT["sketch"], edges=False):
            b = np.concatenate([self.sd(G[k:k + 300000]) for k in range(0, len(G), 300000)])
        m = (np.abs(a - b) > 1e-9).reshape(shp)
        for ax in range(3):                                   # dilate by one cell
            m = m | np.roll(m, 1, ax) | np.roll(m, -1, ax)
        cells = G.reshape(shp + (3,))[m]
        o = np.arange(sub) / sub * h - h / 2
        off = np.stack(np.meshgrid(o, o, o, indexing="ij"), axis=-1).reshape(-1, 3)
        rng = np.random.default_rng(seed)
        removed = 0
        for k in range(0, len(cells), max(1, 200000 // len(off))):
            c = cells[k:k + max(1, 200000 // len(off))]
            Q = (c[:, None, :] + off[None] + rng.random((len(c), len(off), 3)) * (h / sub)).reshape(-1, 3)
            with treatments(sketch=TREAT["sketch"], edges=True):
                n_with = int((self.sd(Q) < 0).sum())
            with treatments(sketch=TREAT["sketch"], edges=False):
                n_without = int((self.sd(Q) < 0).sum())
            removed += n_without - n_with
        return removed * (h / sub) ** 3, int(m.sum())

    def print_frame(self):
        """(R, z0): print coordinates p' = R @ p_local, then z' - z0 puts the part on the bed (z = 0)"""
        R = np.array([BED_ROT[self.bed](*e) for e in np.eye(3)]).T
        Pc = self.surface(0.5) @ R.T          # the material itself (a cut may make the bed face: a pin's flat)
        return R, Pc.min(0), Pc.max(0)

    def overhang(self, h=0.2, dz=0.1, limit_deg=46.0, flat_cos=0.995, bed_tol=0.01):
        """projected areas (mm2) of the part's downward-facing surfaces, as printed (on its bed face):
          overhang    - steeper than limit_deg from vertical but not flat (a curved or sloped underside the printer
                        can't bridge: needs supports);
          ceiling     - flat, all of it (= bridge + unsupported);
          bridge      - flat and held: spanned between supports <= BRIDGE_MAX apart along some direction, or within
                        CANTILEVER_MAX of a support (a short ledge) - see flat_support();
          unsupported - flat and neither (a cantilevered ring or a too-long bridge: needs supports).
        where / where_flat: print-frame samples (z from the bed) of the steep / the unsupported flat area.
        Columns h apart, sampled dz along z and refined; the bed contact (z < bed_tol) is supported."""
        R, lo, hi = self.print_frame()
        xs = np.arange(lo[0] + h / 2, hi[0], h)
        ys = np.arange(lo[1] + h / 2, hi[1], h)
        zs = np.arange(-0.05, hi[2] - lo[2] + 0.1, dz)
        XY = np.stack(np.meshgrid(xs, ys, indexing="ij"), axis=-1).reshape(-1, 2)
        sinlim = math.sin(math.radians(limit_deg))

        def f(Pp):                          # print coordinates (z from the bed) -> sd
            Q = Pp + np.array([0.0, 0.0, lo[2]])
            return self.sd(Q @ R)          # R orthonormal: local = R.T @ p' -> rows: p' @ R
        A_o, A_c, where, flats = 0.0, 0.0, [], []
        step = max(1, 250000 // len(zs))
        for k in range(0, len(XY), step):
            xy = XY[k:k + step]
            P = np.concatenate([np.repeat(xy, len(zs), axis=0), np.tile(zs, len(xy))[:, None]], axis=1)
            s = f(P).reshape(len(xy), len(zs))
            ci, zi = np.nonzero((s[:, :-1] > 0) & (s[:, 1:] <= 0))     # empty below, material above
            if not len(ci):
                continue
            z0, z1 = zs[zi].copy(), zs[zi + 1].copy()
            pxy = xy[ci]
            for _ in range(14):
                zm = 0.5 * (z0 + z1)
                sm = f(np.concatenate([pxy, zm[:, None]], axis=1))
                up = sm > 0
                z0 = np.where(up, zm, z0)
                z1 = np.where(up, z1, zm)
            zt = 0.5 * (z0 + z1)
            keep = zt > bed_tol
            pxy, zt = pxy[keep], zt[keep]
            if not len(zt):
                continue
            p = np.concatenate([pxy, zt[:, None]], axis=1)
            e = 2e-3
            g = np.stack([f(p + np.array(d)) - f(p - np.array(d)) for d in ((e, 0, 0), (0, e, 0), (0, 0, e))], axis=1)
            nz = g[:, 2] / np.maximum(np.linalg.norm(g, axis=1), 1e-12)
            flat = nz < -flat_cos
            steep = (nz < -sinlim) & ~flat
            A_c += flat.sum() * h * h
            A_o += steep.sum() * h * h
            flats.append(p[flat])
            if steep.any():
                where.extend(p[steep][:: max(1, steep.sum() // 20)].round(2).tolist())
        F = np.concatenate(flats) if flats else np.zeros((0, 3))
        held = flat_support(f, F)
        bad = F[~held]
        A_u = len(bad) * h * h
        where_flat = bad[:: max(1, len(bad) // 20)].round(2).tolist()[:40]
        return dict(overhang=A_o, ceiling=A_c, bridge=A_c - A_u, unsupported=A_u, where=where[:40],
                    where_flat=where_flat)

    def min_wall(self, step=0.5, reach=8.0, ds=0.05, skip=0.08):
        """thinnest material, measured from every surface sample straight inward (along -normal) until the ray
        leaves the part: (mm, where).  Rays leaving within `skip` (grazing an edge) don't count."""
        S = self.surface(step)
        e = 2e-3
        g = np.stack([self.sd(S + np.array(d)) - self.sd(S - np.array(d)) for d in ((e, 0, 0), (0, e, 0), (0, 0, e))],
                     axis=1)
        n = g / np.maximum(np.linalg.norm(g, axis=1), 1e-12)[:, None]
        t = np.full(len(S), np.inf)
        alive = np.ones(len(S), bool)
        for k in range(1, int(reach / ds) + 1):
            idx = np.nonzero(alive)[0]
            if not len(idx):
                break
            out = self.sd(S[idx] - n[idx] * (k * ds)) > 0
            hit = idx[out]
            t[hit] = k * ds
            alive[hit] = False
        t[t <= skip] = np.inf
        i = int(np.argmin(t))
        return float(t[i]), S[i].round(2).tolist()


BRIDGE_MAX = 10.0        # mm: the longest bridge the house prints without supports
CANTILEVER_MAX = 1.0     # mm: a flat ledge this short off a support prints without one


def flat_support(f, F, ndir=8, step=0.2, probe=0.3, rise=0.05, tilt=0.1, bridge=BRIDGE_MAX, ledge=CANTILEVER_MAX,
                 chunk=6000):
    """which flat underside samples F (n x 3, print frame, z up from the bed; f: print point -> sd) are held.
    From each sample, rays along 2 * ndir horizontal directions (opposite pairs) walk at the probe height just under
    the ceiling (z - min(probe, z / 2)) in `step`s, while the ceiling layer still continues overhead (material at
    z + rise, or at z + rise + tilt * t for a slightly tilted flat).  A ray ends on SUPPORT where it meets material
    at the probe height (a wall or column under the ceiling's level); it ends dead where the layer overhead stops
    (a free edge).  Held: some opposite pair finds support on both sides within `bridge` in all (a bridge), or
    any ray within `ledge` (a short ledge).  The bed itself is not support: a flat face 0.2 above it is a cantilever.
    Returns a bool array."""
    ok = np.zeros(len(F), bool)
    if not len(F):
        return ok
    a = np.arange(ndir) * math.pi / ndir
    Dv = np.stack([np.cos(a), np.sin(a)], axis=1)
    Dv = np.concatenate([Dv, -Dv])                # ray r and r + ndir are opposite
    nr = 2 * ndir
    kmax = int(math.floor(bridge / step + 1e-9))
    for c in range(0, len(F), chunk):
        Fc = F[c:c + chunk]
        n = len(Fc)
        zt = Fc[:, 2]
        zp = zt - np.minimum(probe, 0.5 * zt)
        zl = zt + rise
        hit = np.full((n, nr), np.inf)
        alive = np.ones((n, nr), bool)
        done = np.zeros(n, bool)
        for k in range(kmax + 1):
            t = k * step
            si, ri = np.nonzero(alive & ~done[:, None])
            if not len(si):
                break
            xy = Fc[si, :2] + t * Dv[ri]
            m = f(np.column_stack([xy, zp[si]])) < 0
            hit[si[m], ri[m]] = t
            alive[si[m], ri[m]] = False
            if k > 0:                                  # the ceiling layer must continue overhead
                s2, r2, xy2 = si[~m], ri[~m], xy[~m]
                lay = f(np.column_stack([xy2, zl[s2]])) < 0
                if (~lay).any():
                    j = ~lay
                    lay[j] = f(np.column_stack([xy2[j], zl[s2[j]] + tilt * t])) < 0
                alive[s2[~lay], r2[~lay]] = False
            span = hit[:, :ndir] + hit[:, ndir:]
            done |= (hit.min(axis=1) <= ledge + 1e-9) | (span.min(axis=1) <= bridge + 1e-9)
            tn = t + step
            if tn > ledge:                             # prune rays that can no longer complete a bridge
                oh = np.roll(hit, ndir, axis=1)
                oa = np.roll(alive, ndir, axis=1)
                lower = np.where(np.isfinite(oh), oh, np.where(oa, tn, np.inf))
                alive &= ~(tn + lower > bridge + 1e-9)
        ok[c:c + n] = done
    return ok


BED_ROT = {
    "zmin": lambda x, y, z: (x, y, z), "zmax": lambda x, y, z: (x, -y, -z),
    "xmin": lambda x, y, z: (y, z, x), "xmax": lambda x, y, z: (y, -z, -x),
    "ymax": lambda x, y, z: (x, z, -y), "ymin": lambda x, y, z: (x, -z, y),
    "upright": lambda x, y, z: (x, -z, y),
}


# ============================================================== frames
def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class Frame:
    """p_parent = o + R @ p_local; R's columns are the local axes in parent coordinates"""

    def __init__(self, o=(0, 0, 0), R=None):
        self.o = np.array(o, dtype=float)
        self.R = np.eye(3) if R is None else np.array(R, dtype=float)

    def apply(self, P):
        return P @ self.R.T + self.o

    def inv_apply(self, P):
        return (P - self.o) @ self.R

    def compose(self, child):
        return Frame(self.o + self.R @ child.o, self.R @ child.R)

    def inverse(self):
        return Frame(-self.R.T @ self.o, self.R.T)
