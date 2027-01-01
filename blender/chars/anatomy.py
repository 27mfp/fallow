"""Anatomy shared by the ten Fallow characters.

The body is described by grids (`Grid`): rings of vertices with smooth
skinning weights, continuous across shoulders, elbows, knees and neck. Clothing is an
offset of the body grid itself, with the same weights. So the clearance between
layers stays when the rig bends.

Conventions: 1 unit = 1 metre, front at -Y, ground at z = 0. The anatomical
right side (`.R`) is at -X and the left (`.L`) at +X.
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER_DIR = os.path.dirname(HERE)
for _path in (HERE, BLENDER_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import generate as G  # noqa: E402
import glb_optimize  # noqa: E402

box, tbox, cyl, tube, lathe = G.box, G.tbox, G.cyl, G.tube, G.lathe
SIDES = (("L", 1), ("R", -1))

# Character-specific tones. The rest come from generate.SPECS.
SPECS = {
    **G.SPECS,
    "skin_f": ("#c9a286", 0.86, 0.0),
    "skin_shade": ("#a67c62", 0.90, 0.0),
    "skin_f_shade": ("#ad836a", 0.90, 0.0),
    "stubble": ("#8d6a54", 0.92, 0.0),
    "lip": ("#a06a59", 0.84, 0.0),
    "eye_white": ("#c9c5b8", 0.60, 0.0),
    "iris": ("#2a2420", 0.45, 0.0),
    "hair_male": ("#3c2b1e", 0.92, 0.0),
    "hair_female": ("#4a3022", 0.88, 0.0),
    "hair_dark": ("#26211e", 0.92, 0.0),
    "hair_grey": ("#6d6a64", 0.92, 0.0),
    "z_shade_a": ("#59664f", 0.92, 0.0),
    "z_shade_b": ("#6d775f", 0.92, 0.0),
    "z_shade_c": ("#647674", 0.92, 0.0),
    "boss_shade": ("#647360", 0.92, 0.0),
    "tumour": ("#80604f", 0.66, 0.0),
    "flesh": ("#7d342c", 0.68, 0.0),
    "gore": ("#451815", 0.62, 0.0),
    "bone": ("#b9ae92", 0.86, 0.0),
    "teeth": ("#b3a983", 0.75, 0.0),
    "z_eye": ("#d9c66a", 0.45, 0.0),
    "boss_eye": ("#d2643a", 0.45, 0.0),
    "sunglass_lens": ("#1b2228", 0.14, 0.35),
    "denim_seam": ("#1f3447", 0.94, 0.0),
    "sneaker_canvas": ("#52585c", 0.93, 0.0),
    "under_band": ("#464c50", 0.92, 0.0),
    "leather": ("#5b4230", 0.78, 0.0),
    "leather_dark": ("#3d2c21", 0.80, 0.0),
}
_mats = {}


def get_mat(name):
    if name not in _mats:
        hexcol, rough, metal = SPECS[name]
        rgb = [G._lin(int(hexcol[i:i + 2], 16) / 255) for i in (1, 3, 5)]
        m = bpy.data.materials.new("zm_" + name)
        if m.node_tree is None:
            m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        m.diffuse_color = (*rgb, 1)
        _mats[name] = m
    return _mats[name]


def clear_scene():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.armatures,
                 bpy.data.actions, bpy.data.materials):
        for d in list(coll):
            coll.remove(d)
    _mats.clear()


# ---------------------------------------------------------------------------
# Weights
# ---------------------------------------------------------------------------
def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def blend(a, b, t):
    """Blends two {bone: weight} maps."""
    if t <= 0:
        return dict(a)
    if t >= 1:
        return dict(b)
    out = {k: v * (1 - t) for k, v in a.items()}
    for k, v in b.items():
        out[k] = out.get(k, 0) + v * t
    return out


# ---------------------------------------------------------------------------
# Grids
# ---------------------------------------------------------------------------
class Grid:
    """Rings `pts[r][c]` with weights `w[r][c]`. `closed` joins the last column to the first."""

    def __init__(self, pts, w, closed=True):
        self.pts = [[Vector(p) for p in ring] for ring in pts]
        self.w = [list(ring) if isinstance(ring, (list, tuple)) else [ring] * len(pts[0]) for ring in w]
        self.closed = closed
        self.n = len(pts[0])

    def copy(self):
        return Grid(self.pts, self.w, self.closed)

    def cols(self):
        return range(self.n if self.closed else self.n - 1)

    def sign(self):
        """+1 if the natural face winding points outward."""
        centre = sum((p for ring in self.pts for p in ring), Vector()) / (len(self.pts) * self.n)
        vol = 0
        for r in range(len(self.pts) - 1):
            for c in self.cols():
                a, b, d, e = self._quad(r, c)
                vol += (a - centre).dot((b - centre).cross(d - centre))
                vol += (a - centre).dot((d - centre).cross(e - centre))
        return 1 if vol >= 0 else -1

    def _quad(self, r, c):
        j = (c + 1) % self.n
        return self.pts[r][c], self.pts[r][j], self.pts[r + 1][j], self.pts[r + 1][c]

    def normals(self):
        s = self.sign()
        rows = len(self.pts)
        acc = [[[] for _ in range(self.n)] for _ in range(rows)]
        for r in range(rows - 1):
            for c in self.cols():
                a, b, d, e = self._quad(r, c)
                nrm = (d - a).cross(e - b)
                if nrm.length < 1e-10:
                    continue
                j = (c + 1) % self.n
                for rr, cc in ((r, c), (r, j), (r + 1, j), (r + 1, c)):
                    acc[rr][cc].append(nrm)
        out = []
        for ring in acc:
            row = []
            for ns in ring:
                v = sum(ns, Vector())
                v = v.normalized() if v.length > 1e-9 else Vector((0, 0, 1))
                # Corner correction: clearance is measured on the face, not at the vertex.
                dot = min((v.dot(x.normalized()) for x in ns), default=1)
                row.append(v * s / max(.85, dot))
            out.append(row)
        return out

    def offset(self, d):
        """Moves the surface `d` metres outward. Accepts a number or a function (r, c)."""
        g = self.copy()
        for r, row in enumerate(self.normals()):
            for c, nrm in enumerate(row):
                g.pts[r][c] = self.pts[r][c] + nrm * (d(r, c) if callable(d) else d)
        return g

    def at(self, t):
        """Ring interpolated at fractional position `t`."""
        t = max(0, min(len(self.pts) - 1, t))
        r = min(int(t), len(self.pts) - 2)
        f = t - r
        return ([a.lerp(b, f) for a, b in zip(self.pts[r], self.pts[r + 1])],
                [blend(a, b, f) for a, b in zip(self.w[r], self.w[r + 1])])

    def cut(self, t0, t1):
        """Section between two fractional positions, keeping the inner rings."""
        ts = [t0] + [r for r in range(len(self.pts)) if t0 + .04 < r < t1 - .04] + [t1]
        rows = [self.at(t) for t in ts]
        return Grid([r[0] for r in rows], [r[1] for r in rows], self.closed)

    def t_at_z(self, z, col=0):
        zs = [ring[col].z for ring in self.pts]
        for r in range(len(zs) - 1):
            lo, hi = zs[r], zs[r + 1]
            if min(lo, hi) <= z <= max(lo, hi) and lo != hi:
                return r + (z - lo) / (hi - lo)
        return 0 if abs(z - zs[0]) < abs(z - zs[-1]) else len(zs) - 1

    def warp(self, fn):
        """Applies `fn(r, c, p)` to each vertex."""
        g = self.copy()
        for r, ring in enumerate(self.pts):
            for c, p in enumerate(ring):
                q = fn(r, c, p.copy())
                g.pts[r][c] = p if q is None else Vector(q)
        return g

    def mirror(self):
        g = self.copy()
        g.pts = [[Vector((-p.x, p.y, p.z)) for p in ring] for ring in self.pts]
        swap = {"L": "R", "R": "L"}
        g.w = [[{(k[:-1] + swap[k[-1]] if k[-2:] in (".L", ".R") else k): v for k, v in w.items()}
                for w in ring] for ring in self.w]
        return g


def half_ring(half):
    """Mirrors a right section (front -> +X side -> back) into a full ring."""
    pts = [Vector(p) for p in half]
    return pts + [Vector((-p.x, p.y, p.z)) for p in pts[-2:0:-1]]


def tube_path(points, radii, weights, n=6, up=(0, 1, 0), phase=0.0, square=0.0):
    """Tube along `points`. Each radius is (side, front, back) or (side, axis)."""
    points = [Vector(p) for p in points]
    rings = []
    for i, (p, r) in enumerate(zip(points, radii)):
        t = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        v = Vector(up) - t * t.dot(Vector(up))
        v.normalize()
        u = v.cross(t)
        rx, rf, rb = r if len(r) == 3 else (r[0], r[1], r[1])
        ring = []
        for c in range(n):
            a = math.tau * (c + phase) / n
            ca, sa = math.cos(a), math.sin(a)
            k = 1 + square * abs(math.sin(2 * a))
            ring.append(p + u * rx * ca * k + v * (rb if sa > 0 else rf) * sa * k)
        rings.append(ring)
    return Grid(rings, weights)


# ---------------------------------------------------------------------------
# Mesh builder with weights
# ---------------------------------------------------------------------------
class Rigged:
    """Accumulates geometry and weights for a single SkinnedMesh."""

    def __init__(self, name, bone="Chest"):
        self.name = name
        self.verts, self.weights = [], []
        self.faces, self.fmats, self.matnames = [], [], []
        self.bone = bone
        self.tolerance = 0.0

    def _face(self, face, m):
        if m is None:
            return
        if m not in self.matnames:
            self.matnames.append(m)
        self.faces.append(tuple(face))
        self.fmats.append(self.matnames.index(m))

    def add(self, geo, m, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None, w=None):
        """Rigid piece. `w` is a bone, a weight map or a function of the center."""
        v, f = geo
        M = (Matrix.Translation(loc)
             @ Euler([math.radians(a) for a in rot], "XYZ").to_matrix().to_4x4()
             @ Matrix.Diagonal((*scale, 1)))
        if parent is not None:
            M = parent @ M
        pts = [M @ Vector(p) for p in v]
        centre = sum(pts, Vector()) / len(pts)
        vol = 0
        for face in f:
            for i in range(1, len(face) - 1):
                a, b, c = pts[face[0]], pts[face[i]], pts[face[i + 1]]
                vol += (a - centre).dot((b - centre).cross(c - centre))
        w = w if w is not None else self.bone
        if callable(w):
            w = w(centre)
        if isinstance(w, str):
            w = {w: 1.0}
        base = len(self.verts)
        self.verts.extend(pts)
        self.weights.extend([w] * len(pts))
        for face in f:
            idx = [base + i for i in face]
            self._face(idx if vol >= 0 else idx[::-1], m)

    def seg(self, p1, p2, w, d, m, w2=None, d2=None, roll=0.0, bone=None):
        p1, p2 = Vector(p1), Vector(p2)
        axis = p2 - p1
        if axis.length < 1e-6:
            return
        M = (Matrix.Translation((p1 + p2) / 2)
             @ Vector((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix().to_4x4()
             @ Matrix.Rotation(math.radians(roll), 4, "Z"))
        self.add(tbox(w, d, w2 or w, d2 or d, axis.length), m, parent=M, w=bone)

    def strap(self, pts, width, thick, m, side=(1, 0, 0), w=None, cap0=True, cap1=True):
        """Continuous strip that passes through `pts`, with width along `side`."""
        pts = [Vector(p) for p in pts]
        rings = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            s = Vector(side)
            s = (s - t * s.dot(t)).normalized() * width / 2
            nrm = t.cross(s).normalized() * thick / 2
            rings.append([p - s - nrm, p + s - nrm, p + s + nrm, p - s + nrm])
        w = w or self.bone
        ws = [[(w(p) if callable(w) else {w: 1.0} if isinstance(w, str) else w)] * 4 for p in pts]
        self.grid(Grid(rings, ws), m, cap0, cap1)

    def grid(self, g, m, cap0=False, cap1=False):
        """Adds a grid. `m` is a material or a function (r, c); None omits the face."""
        mats = [[m(r, c) if callable(m) else m for c in g.cols()] for r in range(len(g.pts) - 1)]
        if self.tolerance:
            g, mats = self._simplify(g, mats)
        base, n = len(self.verts), g.n
        s = g.sign()
        for ring, ws in zip(g.pts, g.w):
            self.verts.extend(ring)
            self.weights.extend(ws)
        for r in range(len(g.pts) - 1):
            for c in g.cols():
                mat = mats[r][c]
                if mat is None:
                    continue
                j = (c + 1) % n
                face = [base + r * n + c, base + r * n + j, base + (r + 1) * n + j, base + (r + 1) * n + c]
                self._face(face if s > 0 else face[::-1], mat)
        first = [base + c for c in range(n)]
        last = [base + (len(g.pts) - 1) * n + c for c in range(n)]
        if cap0:
            self._face(first[::-1] if s > 0 else first, cap0 if isinstance(cap0, str) else mats[0][0])
        if cap1:
            self._face(last if s > 0 else last[::-1], cap1 if isinstance(cap1, str) else mats[-1][0])

    def _simplify(self, g, mats):
        """Removes rings that do not change shape, weights or colour beyond the tolerance."""
        pts, ws, mats = list(g.pts), list(g.w), list(mats)
        r = 1
        while r < len(pts) - 1:
            a, b, c = pts[r - 1], pts[r], pts[r + 1]
            la = sum((q - p).length for p, q in zip(a, b))
            f = la / max(1e-9, la + sum((q - p).length for p, q in zip(b, c)))
            error = max((q - p.lerp(t, f)).length for p, q, t in zip(a, b, c))
            shift = 0
            for wa, wb, wc in zip(ws[r - 1], ws[r], ws[r + 1]):
                mix = blend(wa, wc, f)
                shift = max(shift, max(abs(mix.get(k, 0) - wb.get(k, 0)) for k in {*mix, *wb}))
            if mats[r - 1] == mats[r] and error < self.tolerance and shift < .12:
                del pts[r], ws[r], mats[r]
            else:
                r += 1
        return Grid(pts, ws, g.closed), mats

    def cull(self, poses, scale=1.0):
        """Removes faces that no camera sees in any of the given poses.

        `poses` are vertex -> position functions. Rays leave from both sides of the
        face, because the fabric is visible from inside at the hems.
        """
        from mathutils.bvhtree import BVHTree
        golden = math.pi * (3 - math.sqrt(5))
        dirs = []
        for i in range(56):
            h = 1 - 1.25 * (i + .5) / 56
            q = math.sqrt(1 - h * h)
            dirs.append(Vector((math.cos(golden * i) * q, math.sin(golden * i) * q, h)))
        hidden = set(range(len(self.faces)))
        for pose in poses:
            pts = [pose(v, w) for v, w in zip(self.verts, self.weights)]
            # Explicit triangles: in a warped quad the center is not on the surface.
            fans = [[(f[0], f[j], f[j + 1]) for j in range(1, len(f) - 1)] for f in self.faces]
            tree = BVHTree.FromPolygons(pts, [t for fan in fans for t in fan])
            for i in list(hidden):
                spots = []
                for tri in fans[i]:
                    a, b, c = (pts[j] for j in tri)
                    nrm = (b - a).cross(c - a)
                    if nrm.length > 1e-12:
                        mid = (a + b + c) / 3
                        spots += [(p, nrm.normalized() * .0008) for p in (mid, mid.lerp(a, .8), mid.lerp(b, .8), mid.lerp(c, .8))]
                seen = 0
                for d in dirs:
                    seen += any(tree.ray_cast(p + (n if d.dot(n) > 0 else -n), d)[0] is None for p, n in spots)
                    if seen > 1:
                        hidden.discard(i)
                        break
        self.faces = [f for i, f in enumerate(self.faces) if i not in hidden]
        self.fmats = [f for i, f in enumerate(self.fmats) if i not in hidden]
        return len(hidden)

    def poly(self, pts, m, w=None):
        """Flat single-face polygon, in the given order."""
        base = len(self.verts)
        self.verts.extend(Vector(p) for p in pts)
        self.weights.extend([{w or self.bone: 1.0}] * len(pts))
        self._face(range(base, base + len(pts)), m)

    def _facets(self):
        """Splits warped quads along the diagonal that does not fold the face inward."""
        for face, m in zip(self.faces, self.fmats):
            if len(face) == 4:
                a, b, c, d = (self.verts[i] for i in face)

                def split(p, q, r, s):
                    n1, n2 = (q - p).cross(r - p), (r - p).cross(s - p)
                    if n1.length < 1e-10 or n2.length < 1e-10:
                        return -1.0
                    return n1.normalized().dot(n2.normalized())
                first, second = split(a, b, c, d), split(b, c, d, a)
                if max(first, second) < .94:
                    i, j, k, n = face if first >= second else face[1:] + face[:1]
                    yield (i, j, k), m
                    yield (i, k, n), m
                    continue
            yield face, m

    def tris(self):
        return sum(len(f) - 2 for f in self.faces)

    def finish(self, arm, scale=1.0):
        mesh = bpy.data.meshes.new(self.name)
        faces, fmats = zip(*self._facets())
        used = sorted({i for f in faces for i in f})
        remap = {old: new for new, old in enumerate(used)}
        mesh.from_pydata([tuple(self.verts[i] * scale) for i in used], [],
                         [tuple(remap[i] for i in f) for f in faces])
        for name in self.matnames:
            mesh.materials.append(get_mat(name))
        for p, mi in zip(mesh.polygons, fmats):
            p.material_index = mi
            p.use_smooth = False
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for old, new in remap.items():
            total = sum(self.weights[old].values())
            for bone, value in self.weights[old].items():
                if value / total > .004:
                    group = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
                    group.add([new], value / total, "REPLACE")
        obj.parent = arm
        obj.modifiers.new("Armature", "ARMATURE").object = arm
        return obj


# ---------------------------------------------------------------------------
# Parametric body
# ---------------------------------------------------------------------------
# Torso section: side and depth fraction of the seven columns in the half.
_TX = (0, .43, .82, 1, .84, .44, 0)
_TY = (-.97, -1, -.66, 0, .70, 1, .93)

# (z, width, front, back, y offset, sternum groove, spine groove)
MALE_TORSO = (
    (.815, .062, .052, .064, .006, 0, 0),
    (.850, .140, .082, .104, .004, 0, -.012),
    (.925, .166, .092, .122, .004, 0, -.016),
    (1.000, .158, .090, .100, .002, 0, -.004),
    (1.085, .144, .088, .086, 0, .002, -.010),
    (1.180, .156, .096, .092, -.002, .005, -.012),
    (1.262, .174, .102, .104, -.002, .006, -.014),
    (1.300, .184, .121, .110, -.002, .012, -.016),
    (1.385, .192, .119, .114, .002, .012, -.016),
    (1.452, .168, .086, .100, .008, .004, -.010),
    (1.492, .112, .064, .082, .014, 0, 0),
    (1.535, .062, .050, .060, .012, 0, 0),
)
FEMALE_TORSO = (
    (.780, .058, .048, .062, .006, 0, 0),
    (.815, .142, .076, .104, .006, 0, -.012),
    (.885, .170, .086, .124, .006, 0, -.016),
    (.950, .154, .083, .102, .004, 0, -.004),
    (1.035, .119, .075, .078, .002, .002, -.010),
    (1.110, .124, .080, .082, 0, .004, -.011),
    (1.172, .137, .084, .088, -.002, .004, -.011),
    (1.222, .149, .121, .092, 0, .020, -.012),
    (1.292, .150, .102, .092, .002, .012, -.012),
    (1.364, .134, .072, .084, .006, .003, -.008),
    (1.402, .086, .054, .068, .012, 0, 0),
    (1.445, .050, .042, .050, .010, 0, 0),
)
# (z, center x, outside, inside, front, back, y offset)
MALE_LEG = (
    (.955, .088, .068, .058, .072, .090, .004),
    (.895, .094, .082, .074, .088, .108, .004),
    (.815, .097, .088, .082, .092, .100, .002),
    (.625, .098, .072, .066, .079, .077, 0),
    (.535, .098, .058, .055, .068, .058, 0),
    (.495, .098, .056, .054, .072, .054, 0),
    (.450, .098, .053, .050, .058, .058, .002),
    (.365, .100, .058, .050, .050, .076, .006),
    (.250, .100, .047, .043, .043, .058, .006),
    (.140, .099, .035, .035, .038, .040, .004),
    (.075, .099, .036, .036, .042, .042, .004),
)
FEMALE_LEG = (
    (.915, .080, .066, .054, .066, .090, .006),
    (.855, .087, .084, .070, .082, .108, .006),
    (.775, .091, .087, .078, .086, .098, .004),
    (.595, .090, .067, .062, .072, .072, 0),
    (.508, .089, .053, .050, .061, .053, 0),
    (.470, .089, .051, .049, .064, .049, 0),
    (.428, .089, .048, .046, .052, .053, .002),
    (.345, .090, .053, .046, .045, .070, .006),
    (.235, .090, .042, .038, .038, .052, .006),
    (.130, .089, .031, .031, .034, .036, .004),
    (.070, .089, .032, .032, .037, .038, .004),
)
# (x, y, z, side radius, front, back)
MALE_ARM = (
    (.100, .010, 1.412, .046, .052, .058),
    (.156, .008, 1.416, .052, .062, .068),
    (.200, .004, 1.394, .056, .066, .068),
    (.221, .004, 1.340, .054, .061, .064),
    (.230, .004, 1.270, .046, .056, .056),
    (.238, .008, 1.195, .039, .044, .047),
    (.242, .012, 1.150, .038, .041, .048),
    (.245, .008, 1.105, .042, .046, .045),
    (.250, -.002, 1.045, .042, .049, .046),
    (.260, -.028, .885, .024, .030, .031),
)
FEMALE_ARM = (
    (.080, .010, 1.328, .036, .044, .050),
    (.128, .008, 1.332, .041, .050, .056),
    (.164, .004, 1.314, .044, .053, .056),
    (.181, .004, 1.268, .042, .049, .053),
    (.189, .004, 1.205, .037, .044, .046),
    (.196, .008, 1.135, .032, .036, .039),
    (.200, .012, 1.093, .031, .034, .040),
    (.203, .008, 1.050, .034, .037, .037),
    (.207, -.002, .995, .034, .039, .037),
    (.216, -.025, .845, .020, .025, .026),
)
# Right half of the head, from neck to top. Origin at the center of the skull.
HEAD = (
    ((0, -.042, -.200), (.030, -.040, -.198), (.054, -.016, -.192), (.063, .014, -.186), (.054, .048, -.184), (.030, .068, -.182), (0, .072, -.182)),
    ((0, -.028, -.136), (.025, -.026, -.134), (.044, -.006, -.126), (.050, .018, -.116), (.045, .046, -.108), (.026, .063, -.104), (0, .067, -.104)),
    ((0, -.080, -.119), (.021, -.075, -.117), (.047, -.038, -.096), (.060, .012, -.070), (.052, .046, -.060), (.031, .072, -.062), (0, .079, -.062)),
    ((0, -.097, -.103), (.022, -.092, -.100), (.053, -.052, -.079), (.070, .004, -.050), (.066, .049, -.040), (.038, .084, -.038), (0, .092, -.036)),
    ((0, -.095, -.074), (.021, -.091, -.071), (.052, -.063, -.058), (.070, -.008, -.034), (.070, .051, -.020), (.042, .091, -.014), (0, .100, -.012)),
    ((0, -.101, -.050), (.018, -.097, -.048), (.054, -.069, -.038), (.073, -.012, -.016), (.074, .053, -.002), (.046, .096, .006), (0, .106, .008)),
    ((0, -.122, -.031), (.017, -.098, -.029), (.057, -.075, -.020), (.075, -.014, -.002), (.076, .054, .010), (.048, .099, .018), (0, .109, .020)),
    ((0, -.111, -.004), (.013, -.091, -.004), (.058, -.074, .000), (.076, -.014, .010), (.077, .055, .022), (.049, .101, .032), (0, .111, .034)),
    ((0, -.103, .018), (.013, -.088, .017), (.057, -.071, .017), (.076, -.013, .020), (.078, .055, .032), (.049, .101, .042), (0, .111, .045)),
    ((0, -.106, .034), (.019, -.104, .035), (.058, -.083, .031), (.076, -.012, .032), (.078, .055, .044), (.049, .100, .054), (0, .110, .058)),
    ((0, -.103, .068), (.026, -.098, .068), (.056, -.075, .064), (.074, -.008, .064), (.074, .052, .070), (.046, .093, .078), (0, .102, .080)),
    ((0, -.072, .102), (.021, -.068, .102), (.043, -.050, .099), (.055, -.003, .098), (.054, .043, .102), (.032, .072, .106), (0, .080, .107)),
    ((0, -.022, .121), (.010, -.020, .121), (.019, -.012, .121), (.023, .005, .121), (.021, .022, .122), (.011, .033, .122), (0, .036, .122)),
)


class Body:
    """Grids and joints of a body. All layers derive from here."""

    def __init__(self, female=False, skin="skin", shade="skin_shade", torso=None, limb=1.0, leg=1.0,
                 shoulder=0.0, scale=1.0, head=None, arm_fix=None, foot=1.0):
        self.female, self.skin, self.shade, self.scale = female, skin, shade, scale
        self.limb, self.foot_k = limb, foot
        T, L, A = ((FEMALE_TORSO, FEMALE_LEG, FEMALE_ARM) if female else (MALE_TORSO, MALE_LEG, MALE_ARM))
        z = dict(zip(("ankle", "knee", "hip", "spine", "chest", "neck", "head", "skull"),
                     (.085, .470, .895, .985, 1.150, 1.440, 1.480, 1.594) if female
                     else (.090, .495, .935, 1.030, 1.215, 1.525, 1.560, 1.674)))
        self.z = z
        hips, spine, chest = {"Hips": 1.0}, {"Spine": 1.0}, {"Chest": 1.0}

        def torso_w(h):
            w = blend(hips, spine, smooth((h - z["spine"] + .07) / .13))
            return blend(w, chest, smooth((h - z["chest"] + .075) / .15))
        self.torso_w = torso_w

        rows, ws = [], []
        for zz, w, f, bk, y0, sternum, spinal in T:
            half = [Vector((w * x, y0 + (f if y < 0 else bk) * y, zz)) for x, y in zip(_TX, _TY)]
            half[0].y += sternum
            half[6].y += spinal
            rows.append(half_ring(half))
            ws.append(torso_w(zz))
        self.torso = Grid(rows, ws)
        if torso:
            self.torso = self.torso.warp(torso)

        # Legs: eight columns, with a front edge marking kneecap and shin.
        self.leg_x = L[5][1]
        rows, ws = [], []
        thigh, shin, foot_w = {"Thigh.L": 1.0}, {"Shin.L": 1.0}, {"Foot.L": 1.0}
        for zz, cx, out, inn, f, bk, y0 in L:
            ring = []
            for c in range(8):
                a = math.tau * c / 8
                sx, sy = math.sin(a), -math.cos(a)
                k = 1.06 if c % 2 else 1
                ring.append((cx + (out if sx > 0 else inn) * sx * k * leg,
                             y0 + (f if sy < 0 else bk) * sy * k * leg, zz))
            rows.append(ring)
            w = blend(foot_w, shin, smooth((zz - z["ankle"] + .020) / .055))
            w = blend(w, thigh, smooth((zz - z["knee"] + .055) / .11))
            ws.append(blend(w, hips, smooth((zz - z["hip"] + .105) / .15)))
        self.legs = self._pair(Grid(rows, ws))

        # Arms: start inside the chest and wrap around the deltoid seamlessly.
        A = [(x + (shoulder if i > 0 else 0), y, zz, a * limb, b * limb, c * limb)
             for i, (x, y, zz, a, b, c) in enumerate(A)]
        if arm_fix:
            A = [arm_fix(i, row) for i, row in enumerate(A)]
        upper, fore = {"UpperArm.L": 1.0}, {"Forearm.L": 1.0}
        # The arm root (inside the chest) follows the chest more so the shoulder does not poke through clothing when it turns forward.
        ws = [chest, blend(chest, upper, .18), blend(chest, upper, .50), blend(chest, upper, .86), upper,
              blend(upper, fore, .12), blend(upper, fore, .5), blend(upper, fore, .88), fore, fore]
        self.arm_rows = A
        self.arms = self._pair(tube_path([a[:3] for a in A], [a[3:] for a in A], ws, n=8))
        sh, el, wr = Vector(A[2][:3]), Vector(A[6][:3]), Vector(A[9][:3])
        sh = sh + Vector((-.010, 0, .010))
        self.sh, self.el, self.wr = sh, el, wr
        t = (wr - el).normalized()
        self.hand_t = t
        inn = Vector((-1, 0, 0))
        inn = (inn - t * inn.dot(t)).normalized()
        self.hand_in, self.hand_fwd = inn, Vector((0, -1, 0)) - t * Vector((0, -1, 0)).dot(t)
        self.hand_k = (.88 if female else 1.0) * (limb if limb < 1 else 1 + (limb - 1) * .6)
        self.palm = wr + t * .088 * self.hand_k + inn * .034 * self.hand_k

        self.skull = Vector((0, -.004, z["skull"]))
        hw = [chest, blend(chest, {"Head": 1.0}, .55)] + [{"Head": 1.0}] * (len(HEAD) - 2)
        hk = Vector((.965, .975, .985)) if female else Vector((1.03, 1.03, 1.03))
        self.head_k = hk
        rows = []
        for r, half in enumerate(HEAD):
            half = [Vector(p) for p in half]
            for c, p in enumerate(half):
                if female:
                    if r <= 4:
                        p.x *= .90
                    if r in (0, 1):
                        p.x *= .92
                        p.y = .014 + (p.y - .014) * .90
                    if r == 6 and c == 0:
                        p.y += .006
                    if r == 9:
                        p.y += .004 if c in (1, 2) else 0
                    if r in (3, 4, 5) and c == 2:
                        # Full cheeks and a narrower chin.
                        p.x *= .97
                        p.y -= .003
                if head:
                    q = head(r, c, p)
                    p = p if q is None else Vector(q)
                half[c] = Vector((p.x * hk.x, p.y * hk.y, p.z * hk.z)) + self.skull
            rows.append(half_ring(half))
        self.head = Grid(rows, hw)
        self.joints = self._joints()

    @staticmethod
    def _pair(left):
        return {"L": left, "R": left.mirror()}

    def _joints(self):
        z = self.z
        j = {
            "Root": ((0, 0, 0), (0, 0, .1), None),
            "Hips": ((0, 0, z["hip"]), (0, 0, z["spine"]), "Root"),
            "Spine": ((0, 0, z["spine"]), (0, 0, z["chest"]), "Hips"),
            "Chest": ((0, 0, z["chest"]), (0, 0, z["head"]), "Spine"),
            "Head": ((0, .010, z["head"]), (0, .010, z["skull"] + .118), "Chest"),
        }
        for k, s in SIDES:
            def m(v):
                return Vector((v[0] * s, v[1], v[2]))
            x = self.leg_x
            j["Thigh." + k] = m((x, 0, z["hip"])), m((x, 0, z["knee"])), "Hips"
            j["Shin." + k] = m((x, 0, z["knee"])), m((x, 0, z["ankle"])), "Thigh." + k
            j["Foot." + k] = m((x, 0, z["ankle"])), m((x, -.16, .035)), "Shin." + k
            j["UpperArm." + k] = m(self.sh), m(self.el), "Chest"
            j["Forearm." + k] = m(self.el), m(self.wr), "UpperArm." + k
            j["Hand." + k] = m(self.wr), m(self.palm), "Forearm." + k
        # entities.ts attaches the weapon 57 cm from the origin, on the local Y axis. With the bone
        # vertical at rest, the barrel points exactly toward -Y (+Z in glTF).
        palm = Vector((-self.palm.x, self.palm.y, self.palm.z))
        j["Arm.R"] = palm + Vector((0, 0, .57 / self.scale)), palm, "Forearm.R"
        return {n: (Vector(a), Vector(b), p) for n, (a, b, p) in j.items()}

    # --- helper surfaces -------------------------------------------------
    def torso_pt(self, z, col, d=0.0):
        """Point on the torso surface at height `z`, at column `col` (fractional), with clearance."""
        g = self.torso.offset(d) if d else self.torso
        ring, _ = g.at(g.t_at_z(z))
        c0 = math.floor(col)
        return ring[c0 % 12].lerp(ring[(c0 + 1) % 12], col - c0)

    def head_pt(self, col, z, d=0.0):
        """Point on the skull at column `col`, at local height `z`, offset outward by `d`."""
        g = self._head_off(d)
        zz = z * self.head_k.z + self.skull.z
        r = len(g.pts) - 2
        while r > 2 and g.pts[r][col].z > zz:
            r -= 1
        a, b = g.pts[r][col], g.pts[r + 1][col]
        f = 0 if abs(b.z - a.z) < 1e-6 else (zz - a.z) / (b.z - a.z)
        return a.lerp(b, max(0, min(1, f)))

    def _head_off(self, d):
        cache = self.__dict__.setdefault("_hoff", {})
        if d not in cache:
            cache[d] = self.head.offset(d) if d else self.head
        return cache[d]

    def head_shell(self, lows, highs, steps, d, d1=None):
        """Cap between two heights per column (seven values, from front to back)."""
        full = [*range(7), *range(5, 0, -1)]
        d1 = d if d1 is None else d1
        rows = []
        for i in range(steps + 1):
            f = i / steps
            rows.append([self.head_pt(c, lows[h] + (highs[h] - lows[h]) * f, d + (d1 - d) * f)
                         for c, h in enumerate(full)])
        return Grid(rows, [{"Head": 1.0}] * (steps + 1))


# ---------------------------------------------------------------------------
# Body parts
# ---------------------------------------------------------------------------
def face_cols(c):
    """Distance from the face column to the front axis (0 = next to the nose)."""
    return c if c < 6 else 11 - c


def add_head(b, body, mats=None, eyes=("eye_white", "iris"), brow="hair_male", ears=True,
             mouth="lip"):
    skin, shade = body.skin, body.shade

    def mat(r, c):
        m = mats(r, face_cols(c)) if mats else None
        if m:
            return m
        return shade if r in (7, 8) and face_cols(c) == 1 else skin
    # The face keeps all rings: the eyes sit in the original sockets.
    keep, b.tolerance = b.tolerance, min(b.tolerance, .003)
    b.grid(body.head, mat, cap1=skin)
    b.tolerance = keep
    for s in (1, -1):
        def col(c):
            return c if s > 0 else (12 - c) % 12
        p1, p2 = body.head.pts[8][col(1)], body.head.pts[8][col(2)]
        across = (p2 - p1).normalized()
        out = Vector((0, 0, 1)).cross(across) * -s
        if out.y > 0:
            out = -out
        up = Vector((0, 0, 1))
        c0 = p1.lerp(p2, .50) + out * .0045 - up * .004
        k = 1.10 if body.female else 1

        def plate(shape, m, lift=0.0, centre=c0):
            pts = [centre + across * x * k + up * z * k + out * lift for x, z in shape]
            nrm = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            b.poly(pts if nrm.dot(out) > 0 else pts[::-1], m, "Head")
        if eyes:
            white, iris = eyes
            plate(((-.0165, -.001), (-.007, -.0075), (.009, -.007), (.0175, .002), (.007, .0085), (-.008, .008)), white)
            if iris:
                plate(((-.0065, -.0072), (.0055, -.0072), (.0065, .0085), (-.0065, .0085)), iris, .0016)
                # Upper eyelid: frames the eye and stops it looking like a sticker.
                plate(((-.0180, .001), (.0190, .0035), (.009, .0125), (-.009, .0120)), shade, .0026, c0 + up * .0050)
        if brow:
            a = body.head.pts[9][col(1)].lerp(body.head.pts[9][col(2)], -.02) + out * .001
            e = body.head.pts[9][col(1)].lerp(body.head.pts[9][col(2)], 1.02) + out * .001
            lift = .001 if body.female else -.001
            t = .0060 if body.female else .011
            b.seg(a + up * lift, e + up * (lift + .003), .009, t, brow, w2=.007, d2=t * .7, bone="Head")
        if ears:
            root = body.head.pts[7][col(3)].lerp(body.head.pts[7][col(4)], .55)
            M = Matrix.Translation(root + Vector((s * .004, 0, -.012))) @ Matrix.Rotation(s * -.30, 4, "Z")
            b.add(tbox(.009, .018, .014, .032, .050, s * .003, .004), skin, parent=M, w="Head")
    if mouth:
        a, c = body.head.pts[5][11].lerp(body.head.pts[4][11], .5), body.head.pts[5][1].lerp(body.head.pts[4][1], .5)
        m = body.head.pts[5][0].lerp(body.head.pts[4][0], .5)
        f = Vector((0, -.0012, 0))
        for p, q in ((a, m), (m, c)):
            b.poly([p + f + Vector((0, 0, -.004)), q + f + Vector((0, 0, -.0045)),
                    q + f + Vector((0, 0, .003)), p + f + Vector((0, 0, .001))], mouth, "Head")


def add_torso(b, body, mat=None, z0=None, z1=None):
    g = body.torso
    if z0 is not None or z1 is not None:
        g = g.cut(0 if z0 is None else g.t_at_z(z0), len(g.pts) - 1 if z1 is None else g.t_at_z(z1))
    b.grid(g, mat or body.skin, cap0=True, cap1=True)


def add_arms(b, body, mat=None, t0=0, sides="LR"):
    for k in sides:
        b.grid(body.arms[k].cut(t0, 9), mat or body.skin, cap0=True)


def add_hands(b, body, mat=None, d=0.0, sides="LR", curl=1.0):
    """Half-closed hand: palm, bent fingers and opposable thumb."""
    mat = mat or body.skin
    for k, s in SIDES:
        if k not in sides:
            continue
        def m(v):
            return Vector((v.x * s, v.y, v.z))
        t, inn, fwd, wr, q = m(body.hand_t), m(body.hand_in), m(body.hand_fwd), m(body.wr), body.hand_k

        def p(a, i, f=0.0):
            return wr + (t * a + inn * i + fwd * f) * q
        stations = ((-.040, .001, .024, .030), (.026, .002, .021, .036), (.080, .003, .017, .043),
                    (.113, .014 * curl, .014, .041), (.123, .046 * curl, .012, .038), (.101, .063 * curl, .009, .033))
        if curl < .5:
            stations = stations[:3] + ((.120, .012, .013, .040), (.158, .026, .010, .036), (.186, .044, .007, .030))
        fore_w, hand_w = {"Forearm." + k: 1.0}, {"Hand." + k: 1.0}
        g = tube_path([p(a, i) for a, i, _, _ in stations],
                      [((rx + d) * q, (ry + d) * q) for *_, rx, ry in stations],
                      [blend(fore_w, hand_w, .35), blend(fore_w, hand_w, .8), hand_w, hand_w, hand_w, hand_w], n=6, phase=.5)
        b.grid(g, mat, cap1=True)
        g = tube_path([p(.022, .004, .026), p(.060, .022, .052), p(.092, .046, .046)],
                      [((r + d) * q, (r + d) * q) for r in (.016, .0135, .009)],
                      [hand_w] * 3, n=4, phase=.5)
        b.grid(g, mat, cap1=True)


def add_legs(b, body, mat=None, sides="LR", t1=10):
    for k in sides:
        b.grid(body.legs[k].cut(0, t1), mat or body.skin)


def _foot_grid(body, k, stations):
    """Loft from heel to toes. Stations: (y, inside, outside, base, top)."""
    s = 1 if k == "L" else -1
    x0, rings = body.leg_x, []
    for y, inn, out, zb, zt in stations:
        h = zt - zb
        rings.append([(s * (x0 + px), y, pz) for px, pz in (
            (-inn * .82, zb), (out * .82, zb), (out, zb + h * .34), (out * .66, zb + h * .82),
            (.002, zt), (-inn * .70, zb + h * .84), (-inn, zb + h * .34))])
    return Grid(rings, [{"Foot." + k: 1.0}] * len(rings))


def add_bare_feet(b, body, mat=None):
    q = .90 if body.female else 1.0
    for k, _ in SIDES:
        rows = [(y * q, i * q, o * q, .0015, z * q) for y, i, o, z in (
            (.062, .026, .026, .054), (.034, .034, .034, .100), (-.014, .036, .036, .104),
            (-.112, .046, .046, .046), (-.158, .044, .038, .032), (-.182, .026, .018, .022))]
        b.grid(_foot_grid(body, k, rows), mat or body.skin, True, True)


def add_shoes(b, body, upper, sole, toe=None, shaft=.25, d=.014, lugs=0, cuff=None, sides="LR", laces=None,
              shaft_mat=None, flat=False):
    """Boot or trainer with sole, toe cap and shaft. The shaft follows the shin with clearance `d`."""
    q = (.90 if body.female else 1.0) * body.foot_k
    e = .008
    lite = b.tolerance > 0
    for k, s in SIDES:
        if k not in sides:
            continue
        w = "Foot." + k
        x0 = s * body.leg_x
        # Sole: foot outline in ten points, slightly wider than the upper.
        out = ((.034, .078), (.050, .040), (.044, -.030), (.056, -.110), (.050, -.168), (.026, -.198),
               (-.020, -.202), (-.050, -.172), (-.052, -.110), (-.040, -.030), (-.048, .040), (-.032, .078))
        # Ground contact matches the bare foot. The toe and heel
        # lift, and the same clip fits with any footwear.
        rows = [[(x0 + s * x * q * f, max(-.182, min(.062, y)) * q if not z else y * q * f, z) for x, y in out]
                for z, f in ((0, .95), (.026, 1.0), (.036, .985))[:2 if lite else 3]]
        b.grid(Grid(rows, [{w: 1.0}] * len(rows)), sole, True, True)
        for i in range(lugs):
            y = .049 - i * (.218 / (lugs - 1))
            wid = (.084, .080, .088, .110, .110, .076)[min(5, round(i * 5 / (lugs - 1)))]
            b.add(tbox(wid * q, .024 * q, (wid + .004) * q, .026 * q, .020), sole, loc=(x0 + s * .001, y * q, .010), w=w)
        zb = .030
        top = .020 if flat else 0
        rows = [(y * q, (i + e) * q, (o + e) * q, zb, zb + z * q) for y, i, o, z in (
            (.066, .024, .024, .050), (.040, .034, .036, .092 - top), (-.014, .036, .038, .098 - top), (-.062, .038, .042, .070 - top * .6),
            (-.120, .044, .047, .046), (-.166, .042, .040, .036), (-.188, .026, .022, .022))]
        if lite:
            del rows[4], rows[2]
        n_rows = len(rows) - 1
        b.grid(_foot_grid(body, k, rows),
               (lambda r, c: toe if toe and (r >= n_rows - 2) else upper), True, True)
        if laces:
            for y, z in ((-.030, .098 - top), (-.052, .084 - top * .8), (-.074, .070 - top * .6)):
                b.add(box(.046 * q, .010, .007), laces, loc=(x0, y * q, zb + z * q), rot=(-32, 0, 0), w=w)
        if shaft:
            leg = body.legs[k].offset(d)
            hi = leg.t_at_z(shaft)
            g = leg.cut(hi, 10)
            g = g.warp(lambda r, c, p: Vector((p.x, p.y, max(p.z, zb + .02))))
            b.grid(g, shaft_mat or upper)
            if cuff:
                c = body.legs[k].offset(d + .005).cut(hi - .03, leg.t_at_z(shaft - .030))
                b.grid(c, cuff)
                if lite:
                    continue
                lid = body.legs[k].offset(d - .012).at(hi - .03)
                b.grid(Grid([c.pts[0], lid[0]], [c.w[0], lid[1]]), cuff)


# ---------------------------------------------------------------------------
# Clothing generated by offset
# ---------------------------------------------------------------------------
def fabric(g):
    """The fabric stretches over the grooves of the sternum, bust and spine."""
    def fn(r, c, p):
        ring = g.pts[r]
        if c == 0:
            p.y = min(p.y, (ring[1].y + ring[11].y) / 2 + .002)
        elif c == 6:
            p.y = max(p.y, (ring[5].y + ring[7].y) / 2 - .003)
        return p
    return g.warp(fn)


def torso_shell(b, body, d, z0, z1, mat, flare=0.0, tatter=None, lining=None, exact=False):
    """Shirt or jacket over the torso. `flare` widens the hem and `exact` serves as a base for patches."""
    g = fabric(body.torso.offset(d))
    g = g.cut(g.t_at_z(z0), g.t_at_z(z1))
    if flare:
        nrm = g.normals()
        def fn(r, c, p):
            f = smooth(1.55 - (p.z - z0) / .11)
            n = nrm[r][c]
            return p + Vector((n.x, n.y, 0)) * flare * f
        g = g.warp(fn)
        # The hem follows the thighs with the same weight profile as the top of the trousers (exact at z <= hip + 0.045).
        for r, ring in enumerate(g.pts):
            for c, p in enumerate(ring):
                share = .5 + .5 * max(-1, min(1, p.x / .07))
                legs = {"Thigh.L": max(share, 1e-3), "Thigh.R": max(1 - share, 1e-3)}
                leg_w = 1.0 - smooth((p.z - body.z["hip"] + .105) / .15)
                g.w[r][c] = blend(g.w[r][c], legs, leg_w)
    if tatter:
        g = g.warp(lambda r, c, p: p + Vector((0, 0, tatter[c % len(tatter)])) if r == 0 else p)
    keep, b.tolerance = b.tolerance, min(b.tolerance, .003 if exact else 1)
    b.grid(g, mat)
    b.tolerance = keep
    if lining and not b.tolerance:
        # Inner hem fold: adds thickness and hides the body when seen from below.
        inner = Grid([[p.lerp(Vector((0, .004, p.z)), .16) + Vector((0, 0, .010)) for p in g.pts[0]], g.pts[0]],
                     [g.w[0], g.w[0]])
        b.grid(inner, lining)
    return g


def sleeves(b, body, d, t1, mat, cuff=None, sides="LR", d1=None, tatter=None, t0=0, folds=0.0):
    """Sleeves up to position `t1` on the arm grid (6 = elbow, 9 = cuff)."""
    folds = 0 if b.tolerance else folds
    for k in sides:
        g = body.arms[k].offset(lambda r, c: d + ((d if d1 is None else d1) - d) * smooth((r - 4) / 5)
                                + (folds if r in (5, 8) else 0))
        g = g.cut(t0, t1)
        if tatter:
            last = len(g.pts) - 1
            g = g.warp(lambda r, c, p: p + Vector((0, 0, tatter[c % len(tatter)])) if r == last else p)
        b.grid(g, mat, cap0=True)
        e = body.arms[k].offset(d * .2).at(t1)
        b.grid(Grid([g.pts[-1], e[0]], [g.w[-1], e[1]]), cuff or (mat if isinstance(mat, str) else mat(len(g.pts) - 2, 0)))
        if cuff:
            h = body.arms[k].offset((d if d1 is None else d1) + .004)
            b.grid(h.cut(t1 - .55, t1 + .05), cuff)


def trousers(b, body, d, mat, waist, t1=9.6, cuff=None, legmat=None, sides="LR", folds=0.0, tatter=None):
    folds = 0 if b.tolerance else folds
    g = body.torso.offset(d)
    b.grid(g.cut(0, g.t_at_z(waist)), mat, cap0=True)
    for k in sides:
        g = body.legs[k].offset(lambda r, c: d + (folds if r in (3, 8) else 0)).cut(0, t1)
        if tatter:
            last = len(g.pts) - 1
            g = g.warp(lambda r, c, p: p + Vector((0, 0, tatter[c % len(tatter)])) if r == last else p)
        b.grid(g, (lambda r, c, k=k: legmat(k, r, c)) if legmat else mat)
        if cuff:
            b.grid(body.legs[k].offset(d + .003).cut(t1 - .45, t1 + .02), cuff)


def skirt(b, body, d, z0, z1, mat, flare=.05, gap=0, rows=3, tatter=None, follow=.92, lining=None):
    """Coat skirt from waist `z0` to hem `z1`, with weights shared with the thighs."""
    top = fabric(body.torso.offset(d))
    ring, _ = top.at(top.t_at_z(z0))
    # The widest hip ring ensures the skirt never enters the legs.
    wide, _ = top.at(top.t_at_z(body.z["hip"] - .01))
    pts, ws = [], []
    for r in range(rows + 1):
        f = r / rows
        z = z0 + (z1 - z0) * f
        prow, wrow = [], []
        for c in range(12):
            a, e = ring[c], wide[c]
            k = smooth(f * 2.2)
            p = Vector((a.x + (e.x - a.x) * k, a.y + (e.y - a.y) * k, z))
            n = Vector((e.x, e.y, 0)).normalized()
            # The front and sides open early so the thigh moves forward without poking through the fabric.
            p += n * (flare * f + (.022 * smooth(f * 4) if e.y < .02 else 0))
            # Pleats: alternating columns move forward and back.
            p += n * (.007 if c % 2 else -.004) * f
            if tatter and r == rows:
                p.z += tatter[c % len(tatter)]
            side = max(-1, min(1, p.x / .10))
            share = .5 + .5 * side
            legs = {"Thigh.L": max(share, 1e-3), "Thigh.R": max(1 - share, 1e-3)}
            prow.append(p)
            wrow.append(blend({"Hips": 1.0}, legs, follow * smooth((body.z["hip"] + .06 - z) / .16)))
        pts.append(prow)
        ws.append(wrow)
    g = Grid(pts, ws)
    skip = {0: (), 1: (0, 11), 2: (0, 1, 10, 11)}[gap]
    b.grid(g, lambda r, c: None if c in skip else (mat(r, c) if callable(mat) else mat))
    if lining and not b.tolerance:
        inner = Grid([[p.lerp(Vector((0, 0, p.z)), .05) for p in ring] for ring in g.pts], g.w)
        s = Grid([r[::-1] for r in inner.pts], [r[::-1] for r in inner.w])
        b.grid(s, lambda r, c: None if (10 - c) % 12 in skip else lining)
    return g


def collar(b, body, d, mat, h=.055, flare=.018, z=None):
    """Standing collar around the neck."""
    z = z or body.z["neck"] - .035
    base = fabric(body.torso.offset(d))
    low, w = base.at(base.t_at_z(z))
    mid = [Vector((p.x * .82, .010 + (p.y - .010) * .84 - (.006 if i in (0, 1, 11) else 0), z + h * .55))
           for i, p in enumerate(low)]
    hi = [Vector((p.x * (1 + flare * 4), .010 + (p.y - .010) * (1 + flare * 4), z + h + (.012 if 3 <= i <= 9 else -.012)))
          for i, p in enumerate(mid)]
    inner = [Vector((p.x * .86, .010 + (p.y - .010) * .86, p.z - .004)) for p in hi]
    rows = [low, mid, hi] if b.tolerance else [low, mid, hi, inner]
    b.grid(Grid(rows, [{"Chest": 1.0}] * len(rows)), mat)


def crown(d, k=1.0):
    """Heights of the top skull ring with clearance `d`."""
    return [z * k + d * .97 for z in (.1205, .1205, .1205, .1205, .1215, .1215, .1215)]


def hair_cap(b, body, mat, front=.070, side=.030, back=-.045, d=.008, d1=.014, burn=.0, fringe=None):
    """Short hair shaped to the skull, with its own line at the forehead, temples and nape."""
    lows = [front, front + .002, front - .010, side + .012 - burn, side - .012, back + .010, back]
    g = body.head_shell(lows, crown(d1), 4, d, d1)
    if fringe:
        g = g.warp(lambda r, c, p: p + Vector(fringe(r, c)))
    b.grid(g, mat, cap1=True)
    rim = body.head_shell(lows, lows, 1, -.002, -.002).pts[0]
    b.grid(Grid([rim, g.pts[0]], [{"Head": 1.0}] * 2), mat)


# ---------------------------------------------------------------------------
# Armature and export
# ---------------------------------------------------------------------------
def build_armature(name, body):
    arm = bpy.data.armatures.new(name + "_rig")
    obj = bpy.data.objects.new(arm.name, arm)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for bone_name, (head, tail, parent) in body.joints.items():
        bone = arm.edit_bones.new(bone_name)
        bone.head, bone.tail = head * body.scale, tail * body.scale
        if parent:
            bone.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def export_glb(arm, meshes, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in (arm, *meshes):
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    # The current pose (Idle, frame 0) stays on the nodes: anything that does not play clips,
    # like the gallery thumbnails, sees the character in the natural pose.
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True,
        export_materials="EXPORT", export_animations=True, export_animation_mode="ACTIONS",
        export_rest_position_armature=False, export_skins=True, export_all_influences=False,
        export_def_bones=False, export_optimize_animation_size=False,
        export_cameras=False, export_lights=False)
    glb_optimize.optimize_file(path)
