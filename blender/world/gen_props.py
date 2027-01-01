"""Generates the Fallow world props:
    blender --background --python blender/world/gen_props.py
    blender --background --python blender/world/gen_props.py -- dead_tree_a bench

Conventions:
- 1 Blender unit = 1 meter, origin at the center of the base, z = 0 on the ground.
- Front of rotatable props faces +Y in Blender (-Z in glTF).
- No object has a name starting with "roof" (so it is not hidden when a building is shown open).
- Low-poly flat look, dark palette in lib.py, no external textures.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402
from lib import (  # noqa: E402
    reset_scene,
    mat,
    export_glb,
    box,
    cyl,
    cone,
    make_mesh,
    rbox,
    tbox as taper_box,
    profile_x,
    profile_y,
)

HALF_PI = math.pi / 2.0


def tbox(name, size, loc, mat_ref, rot=(0.0, 0.0, 0.0)):
    """Box with arbitrary rotation (applies transforms). Kept for compatibility."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat_ref:
        o.data.materials.append(mat_ref)
    return o


# ---------------------------------------------------------------------------
# Geometric helpers (trees with no floating branches, bars, rings, etc.)
# ---------------------------------------------------------------------------
def _orthonormal_basis(axis):
    """Returns two unit vectors orthogonal to `axis`."""
    u = axis.normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(u.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    fy = u.cross(ref).normalized()
    fx = fy.cross(u).normalized()
    return fx, fy


def strut(name, p1, p2, wx, wy, mat_ref):
    """Prism-shaped bar oriented exactly between two 3D points."""
    v1 = Vector(p1)
    v2 = Vector(p2)
    d = v2 - v1
    length = d.length
    if length < 1e-5:
        return None
    u = d / length
    fx, fy = _orthonormal_basis(u)
    mid = (v1 + v2) * 0.5
    hx, hy, hl = wx * 0.5, wy * 0.5, length * 0.5
    signs = [
        (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1,  1), (1, -1,  1), (1, 1,  1), (-1, 1,  1),
    ]
    verts = [tuple(mid + fx * (sx * hx) + fy * (sy * hy) + u * (sz * hl))
             for sx, sy, sz in signs]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    return make_mesh(name, verts, faces, mat_ref=mat_ref)


def ring_z(name, cx, cy, z0, z1, r_in, r_out, mat_ref, verts=12):
    """Hollow cylindrical ring along Z (drum rims, collars, etc.)."""
    angles = [2.0 * math.pi * i / verts for i in range(verts)]
    ca = [math.cos(a) for a in angles]
    sa = [math.sin(a) for a in angles]
    v = []
    # 0: outer bottom, 1: outer top, 2: inner top, 3: inner bottom
    for z, r in ((z0, r_out), (z1, r_out), (z1, r_in), (z0, r_in)):
        for i in range(verts):
            v.append((cx + r * ca[i], cy + r * sa[i], z))
    n = verts
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))                 # exterior
        faces.append((n + i, n + j, 2 * n + j, 2 * n + i)) # top
        faces.append((2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i))  # interior
        faces.append((3 * n + i, 3 * n + j, j, i))         # bottom
    return make_mesh(name, v, faces, mat_ref=mat_ref)


class LimbChain:
    """Continuous chain of tapered segments (trunk, fork limb or multi-segment branch).

    Ensures an exact mathematical connection between segments and lets you anchor sub-branches
    at any point along the chain without ever creating floating pieces.
    """
    def __init__(self, nodes):
        # nodes: list[(Vector, radius)]
        self.nodes = [(Vector(p), float(r)) for p, r in nodes]

    def at(self, seg_idx, t):
        p0, _ = self.nodes[seg_idx]
        p1, _ = self.nodes[seg_idx + 1]
        return p0.lerp(p1, t)

    def radius(self, seg_idx, t):
        _, r0 = self.nodes[seg_idx]
        _, r1 = self.nodes[seg_idx + 1]
        return r0 + (r1 - r0) * t

    def tangent(self, seg_idx):
        p0, _ = self.nodes[seg_idx]
        p1, _ = self.nodes[seg_idx + 1]
        return (p1 - p0).normalized()

    def end(self):
        return self.nodes[-1][0].copy()


def _ring_verts(center, fx, fy, radius, verts, phase=0.0, flat_z=None):
    pts = []
    for i in range(verts):
        a = phase + 2.0 * math.pi * i / verts
        ca, sa = math.cos(a), math.sin(a)
        if flat_z is not None:
            pts.append((center.x + radius * ca, center.y + radius * sa, flat_z))
        else:
            p = center + fx * (radius * ca) + fy * (radius * sa)
            pts.append((p.x, p.y, p.z))
    return pts


def limb_chain(name, nodes, mat_ref, verts=6, embed=0.0, flat_base_z=None,
               cap_start=True, cap_end=True, phase=0.0):
    """Creates a continuous tapered tube/branch following `nodes = [(p, r), ...]`.

    - If `embed > 0`, extends the first node backward along the initial axis
      to penetrate solidly into the parent branch (no gaps or floating branches).
    - If `flat_base_z is not None`, the first ring sits exactly on the
      horizontal plane `z = flat_base_z` (ideal for trunks resting on z = 0).
    """
    pts = [(Vector(p), float(r)) for p, r in nodes]
    chain = LimbChain(pts)

    build_pts = list(pts)
    if embed > 0.0 and len(build_pts) >= 2:
        u0 = (build_pts[1][0] - build_pts[0][0]).normalized()
        p_emb = build_pts[0][0] - u0 * embed
        build_pts[0] = (p_emb, build_pts[0][1] * 1.06)

    # Parallel transport of frames (fx, fy) along the chain to avoid twisting
    m = len(build_pts)
    tangents = []
    for i in range(m):
        if i == 0:
            t = (build_pts[1][0] - build_pts[0][0]).normalized()
        elif i == m - 1:
            t = (build_pts[i][0] - build_pts[i - 1][0]).normalized()
        else:
            t1 = (build_pts[i][0] - build_pts[i - 1][0]).normalized()
            t2 = (build_pts[i + 1][0] - build_pts[i][0]).normalized()
            t = (t1 + t2)
            t = t.normalized() if t.length > 1e-5 else t1
        tangents.append(t)

    fx, fy = _orthonormal_basis(tangents[0])
    all_verts = []
    for i, (center, rad) in enumerate(build_pts):
        if i > 0:
            t = tangents[i]
            # Project fx onto the plane perpendicular to the new tangent
            fx = fx - t * fx.dot(t)
            if fx.length < 1e-5:
                fx, fy = _orthonormal_basis(t)
            else:
                fx.normalize()
                fy = t.cross(fx).normalized()
        fz = flat_base_z if (i == 0 and flat_base_z is not None) else None
        all_verts.extend(_ring_verts(center, fx, fy, rad, verts, phase=phase, flat_z=fz))

    faces = []
    for s in range(m - 1):
        base0 = s * verts
        base1 = (s + 1) * verts
        for i in range(verts):
            j = (i + 1) % verts
            faces.append((base0 + i, base0 + j, base1 + j, base1 + i))
    if cap_start:
        faces.append(tuple(range(verts - 1, -1, -1)))
    if cap_end:
        top = (m - 1) * verts
        faces.append(tuple(range(top, top + verts)))

    make_mesh(name, all_verts, faces, mat_ref=mat_ref, triangulate_ngons=True)
    return chain


def limb(name, p0, p1, r0, r1, mat_ref, verts=5, embed=0.05, phase=0.0):
    """Single tapered segment between two exact points p0 and p1; returns LimbChain."""
    return limb_chain(name, [(p0, r0), (p1, r1)], mat_ref, verts=verts,
                      embed=embed, phase=phase)


def root_flare(name, trunk_pt, knee_pt, ground_xy, r_top, r_knee, r_tip,
               mat_ref, verts=5):
    """Protruding root anchored inside the trunk that curves down to rest exactly on z = 0.

    Uses a consistent frame based on the horizontal direction `horiz` and side direction `side`
    for the 3 rings to guarantee no face twisting and a flat base at z = 0.0.
    """
    p0 = Vector(trunk_pt)
    p1 = Vector(knee_pt)
    p2 = Vector((ground_xy[0], ground_xy[1], 0.0))

    horiz = Vector((p2.x - p0.x, p2.y - p0.y, 0.0))
    if horiz.length < 1e-5:
        horiz = Vector((1.0, 0.0, 0.0))
    horiz.normalize()
    side = Vector((-horiz.y, horiz.x, 0.0))

    p0_in = p0 - horiz * 0.08
    t0 = (p1 - p0_in).normalized()
    up0 = t0.cross(side).normalized()

    t1 = ((p1 - p0_in).normalized() + (p2 - p1).normalized()).normalized()
    up1 = t1.cross(side).normalized()

    # Ring 0 (inside the trunk)
    r0_verts = []
    # Ring 1 (knee above the ground)
    r1_verts = []
    # Ring 2 (flat foot at z = 0.0, with the same angular mapping: cos->side, sin->horiz)
    r2_verts = []
    for i in range(verts):
        a = 2.0 * math.pi * i / verts
        ca, sa = math.cos(a), math.sin(a)
        v0 = p0_in + side * (r_top * ca) + up0 * (r_top * sa)
        v1 = p1 + side * (r_knee * ca) + up1 * (r_knee * sa)
        # On ring 2, +up (sa > 0) reaches forward (+horiz) and -up (sa < 0) goes back (-horiz)
        v2 = p2 + side * (r_tip * 0.90 * ca) + horiz * (r_tip * 1.25 * sa)
        r0_verts.append((v0.x, v0.y, max(0.01, v0.z)))
        r1_verts.append((v1.x, v1.y, max(0.01, v1.z)))
        r2_verts.append((v2.x, v2.y, 0.0))

    all_verts = r0_verts + r1_verts + r2_verts
    faces = []
    for s in range(2):
        b0 = s * verts
        b1 = (s + 1) * verts
        for i in range(verts):
            j = (i + 1) % verts
            faces.append((b0 + i, b0 + j, b1 + j, b1 + i))
    faces.append(tuple(range(verts - 1, -1, -1)))
    top = 2 * verts
    faces.append(tuple(range(top, top + verts)))
    make_mesh(name, all_verts, faces, mat_ref=mat_ref, triangulate_ngons=True)


# ---------------------------------------------------------------------------
# Batch 5 — 9 Street and Nature Props
# ---------------------------------------------------------------------------
def dead_tree_a():
    """Tall, slender dead tree (~4.65 m), with roots at z=0 and 0 floating branches."""
    reset_scene()
    bark = mat("bark", "wood_dark", rough=0.95)
    bark_w = mat("bark_weathered", "wood_weathered", rough=0.95)
    bark_l = mat("bark_light", "wood", rough=0.94)

    # Continuous slender trunk with organic curve (base exactly at z = 0.0)
    trunk = limb_chain(
        "trunk",
        [
            ((0.00,  0.00, 0.00), 0.30),
            ((0.04,  0.02, 1.10), 0.22),
            ((-0.03, 0.05, 2.30), 0.16),
            ((0.05, -0.02, 3.45), 0.10),
            ((0.01, -0.06, 4.48), 0.042),
        ],
        bark,
        verts=7,
        flat_base_z=0.0,
    )

    # 5 protruding roots from the trunk down to z = 0.0
    roots = [
        (0.25,  0.64, 0.52, 0.12, 0.09, 0.06),
        (1.52,  0.60, 0.48, 0.11, 0.08, 0.055),
        (2.75,  0.68, 0.56, 0.125, 0.09, 0.06),
        (4.05,  0.58, 0.46, 0.105, 0.075, 0.05),
        (5.30,  0.63, 0.50, 0.115, 0.085, 0.055),
    ]
    for i, (ang, reach, z_top, rt, rk, rtip) in enumerate(roots):
        dx, dy = math.cos(ang), math.sin(ang)
        t_pt = trunk.at(0, z_top / 1.10)
        p_top = Vector((t_pt.x + dx * 0.12, t_pt.y + dy * 0.12, z_top))
        p_knee = Vector((dx * reach * 0.58, dy * reach * 0.58, 0.20))
        root_flare(f"root_{i}", p_top, p_knee, (dx * reach, dy * reach),
                   rt, rk, rtip, bark if i % 2 == 0 else bark_w, verts=5)

    # Small broken stub low on the trunk
    stub0_p = trunk.at(1, 0.35)
    limb("stub_low", stub0_p, stub0_p + Vector((-0.34, 0.20, 0.18)),
         0.068, 0.042, bark_l, verts=5, embed=0.08)

    # Main branch 1 (+X, +Y) with 2 segments and a fork of sub-branches
    b1_0 = trunk.at(1, 0.78)
    b1 = limb_chain(
        "branch_1",
        [
            (b1_0, 0.095),
            (b1_0 + Vector((0.58, 0.34, 0.48)), 0.058),
            (b1_0 + Vector((1.06, 0.56, 0.96)), 0.024),
        ],
        bark, verts=6, embed=0.09,
    )
    limb("branch_1_sub_a", b1.at(0, 0.68), b1.at(0, 0.68) + Vector((0.36, -0.34, 0.46)),
         0.044, 0.018, bark_w, verts=5, embed=0.05)
    limb("branch_1_sub_b", b1.at(1, 0.32), b1.at(1, 0.32) + Vector((0.18, 0.42, 0.34)),
         0.036, 0.015, bark_l, verts=5, embed=0.04)

    # Main branch 2 (-X, +Y)
    b2_0 = trunk.at(2, 0.22)
    b2 = limb_chain(
        "branch_2",
        [
            (b2_0, 0.088),
            (b2_0 + Vector((-0.54, 0.38, 0.46)), 0.052),
            (b2_0 + Vector((-1.02, 0.58, 0.88)), 0.022),
        ],
        bark_w, verts=6, embed=0.08,
    )
    limb("branch_2_sub_a", b2.at(0, 0.65), b2.at(0, 0.65) + Vector((-0.24, -0.32, 0.48)),
         0.040, 0.016, bark, verts=5, embed=0.04)
    limb("branch_2_sub_b", b2.at(1, 0.38), b2.at(1, 0.38) + Vector((-0.18, 0.36, 0.32)),
         0.032, 0.014, bark_l, verts=5, embed=0.04)

    # Main branch 3 (+X, -Y)
    b3_0 = trunk.at(2, 0.58)
    b3 = limb_chain(
        "branch_3",
        [
            (b3_0, 0.080),
            (b3_0 + Vector((0.42, -0.52, 0.42)), 0.048),
            (b3_0 + Vector((0.76, -0.92, 0.84)), 0.020),
        ],
        bark, verts=6, embed=0.08,
    )
    limb("branch_3_sub_a", b3.at(0, 0.72), b3.at(0, 0.72) + Vector((0.36, -0.10, 0.40)),
         0.036, 0.015, bark_w, verts=5, embed=0.04)

    # Middle broken stub
    stub1_p = trunk.at(2, 0.78)
    limb("stub_mid", stub1_p, stub1_p + Vector((0.06, 0.34, 0.16)),
         0.052, 0.030, bark_l, verts=5, embed=0.06)

    # Main branch 4 (-X, -Y)
    b4_0 = trunk.at(3, 0.12)
    b4 = limb_chain(
        "branch_4",
        [
            (b4_0, 0.070),
            (b4_0 + Vector((-0.48, -0.44, 0.44)), 0.040),
            (b4_0 + Vector((-0.84, -0.76, 0.78)), 0.018),
        ],
        bark_w, verts=5, embed=0.07,
    )
    limb("branch_4_sub_a", b4.at(0, 0.75), b4.at(0, 0.75) + Vector((-0.14, -0.34, 0.38)),
         0.030, 0.013, bark, verts=5, embed=0.04)

    # Main branch 5 (high crown, +Y / -X) + trunk top cap
    b5_0 = trunk.at(3, 0.54)
    b5 = limb_chain(
        "branch_5",
        [
            (b5_0, 0.055),
            (b5_0 + Vector((0.28, 0.40, 0.44)), 0.030),
            (b5_0 + Vector((0.46, 0.64, 0.72)), 0.015),
        ],
        bark, verts=5, embed=0.06,
    )
    limb("branch_5_twig", b5.at(0, 0.65), b5.at(0, 0.65) + Vector((-0.24, 0.28, 0.34)),
         0.025, 0.012, bark_l, verts=5, embed=0.03)

    # Small fork at the top of the trunk (final height ~4.72 m)
    top_p = trunk.at(3, 0.88)
    limb("crown_twig_a", top_p, top_p + Vector((-0.26, -0.22, 0.38)),
         0.032, 0.013, bark_w, verts=5, embed=0.05)
    limb("crown_twig_b", trunk.end(), trunk.end() + Vector((0.18, 0.12, 0.26)),
         0.034, 0.012, bark, verts=5, embed=0.05)

    export_glb("dead_tree_a")


def dead_tree_b():
    """Thick, twisted dead tree with a Y fork (~4.45 m), 0 floating branches."""
    reset_scene()
    bark = mat("bark", "wood_dark", rough=0.95)
    bark_w = mat("bark_weathered", "wood_weathered", rough=0.95)
    bark_l = mat("bark_light", "wood", rough=0.94)
    splinter = mat("splinter", "wood_light", rough=0.92)

    # Thick knotty trunk up to the main fork (~1.82 m)
    trunk = limb_chain(
        "trunk",
        [
            ((0.00,  0.00, 0.00), 0.40),
            ((0.06, -0.04, 0.88), 0.31),
            ((-0.03, 0.04, 1.82), 0.25),
        ],
        bark,
        verts=7,
        flat_base_z=0.0,
    )

    # 5 thick exposed roots resting on z = 0.0
    roots = [
        (0.10,  0.78, 0.56, 0.15, 0.11, 0.07),
        (1.30,  0.74, 0.50, 0.14, 0.10, 0.065),
        (2.55,  0.82, 0.60, 0.155, 0.115, 0.07),
        (3.85,  0.72, 0.52, 0.135, 0.095, 0.06),
        (5.05,  0.76, 0.55, 0.145, 0.105, 0.065),
    ]
    for i, (ang, reach, z_top, rt, rk, rtip) in enumerate(roots):
        dx, dy = math.cos(ang), math.sin(ang)
        t_pt = trunk.at(0, z_top / 0.88)
        p_top = Vector((t_pt.x + dx * 0.16, t_pt.y + dy * 0.16, z_top))
        p_knee = Vector((dx * reach * 0.56, dy * reach * 0.56, 0.24))
        root_flare(f"root_{i}", p_top, p_knee, (dx * reach, dy * reach),
                   rt, rk, rtip, bark if i % 2 == 0 else bark_w, verts=5)

    # Branch broken halfway up (with a light splintered tip)
    brk_p = trunk.at(1, 0.62)
    brk_end = brk_p + Vector((-0.38, 0.46, 0.14))
    limb("broken_limb", brk_p, brk_end, 0.098, 0.068, bark_w, verts=6, embed=0.10)
    limb("broken_splinter", brk_end - Vector((-0.03, 0.03, 0.0)),
         brk_end + Vector((-0.11, 0.14, 0.06)), 0.045, 0.015, splinter, verts=5, embed=0.04)

    fork_base = trunk.at(1, 0.92)

    # Fork A (main, taller, opens clearly in Y toward +X / +Y)
    fork_a = limb_chain(
        "fork_a",
        [
            (fork_base, 0.19),
            (fork_base + Vector((0.46,  0.26, 0.82)), 0.135),
            (fork_base + Vector((0.88,  0.54, 1.70)), 0.080),
            (fork_base + Vector((1.02,  0.64, 2.52)), 0.032),
        ],
        bark, verts=6, embed=0.16,
    )

    # Fork B (asymmetric, wide open in Y toward -X / -Y)
    fork_b = limb_chain(
        "fork_b",
        [
            (fork_base, 0.17),
            (fork_base + Vector((-0.54, -0.30, 0.64)), 0.115),
            (fork_base + Vector((-0.96, -0.60, 1.38)), 0.066),
            (fork_base + Vector((-1.14, -0.68, 2.08)), 0.028),
        ],
        bark_w, verts=6, embed=0.16,
    )

    # Secondary branches and twigs of Fork A (all anchored in fork_a)
    fa1_0 = fork_a.at(0, 0.72)
    fa1 = limb_chain(
        "fork_a_b1",
        [
            (fa1_0, 0.075),
            (fa1_0 + Vector((0.46, -0.44, 0.44)), 0.042),
            (fa1_0 + Vector((0.74, -0.78, 0.80)), 0.018),
        ],
        bark_w, verts=5, embed=0.07,
    )
    limb("fork_a_b1_twig", fa1.at(0, 0.70), fa1.at(0, 0.70) + Vector((0.28, -0.06, 0.38)),
         0.030, 0.013, bark_l, verts=5, embed=0.04)

    fa2_0 = fork_a.at(1, 0.55)
    fa2 = limb_chain(
        "fork_a_b2",
        [
            (fa2_0, 0.062),
            (fa2_0 + Vector((-0.26, 0.42, 0.46)), 0.032),
            (fa2_0 + Vector((-0.42, 0.58, 0.78)), 0.015),
        ],
        bark, verts=5, embed=0.06,
    )
    limb("fork_a_b2_twig", fa2.at(0, 0.65), fa2.at(0, 0.65) + Vector((0.20, 0.24, 0.32)),
         0.024, 0.012, bark_l, verts=5, embed=0.03)

    fa3_0 = fork_a.at(2, 0.42)
    limb("fork_a_b3", fa3_0, fa3_0 + Vector((0.28, -0.26, 0.48)),
         0.044, 0.016, bark_l, verts=5, embed=0.05)
    limb("fork_a_tip", fork_a.at(2, 0.82), fork_a.at(2, 0.82) + Vector((-0.24, 0.14, 0.32)),
         0.028, 0.012, bark_w, verts=5, embed=0.04)

    # Secondary branches and twigs of Fork B (all anchored in fork_b)
    fb1_0 = fork_b.at(0, 0.78)
    fb1 = limb_chain(
        "fork_b_b1",
        [
            (fb1_0, 0.068),
            (fb1_0 + Vector((-0.36, 0.52, 0.46)), 0.038),
            (fb1_0 + Vector((-0.58, 0.86, 0.82)), 0.016),
        ],
        bark, verts=5, embed=0.07,
    )
    limb("fork_b_b1_twig", fb1.at(0, 0.68), fb1.at(0, 0.68) + Vector((0.12, 0.32, 0.38)),
         0.028, 0.012, bark_l, verts=5, embed=0.04)

    fb2_0 = fork_b.at(1, 0.52)
    limb("fork_b_b2", fb2_0, fb2_0 + Vector((0.22, -0.46, 0.52)),
         0.048, 0.018, bark_l, verts=5, embed=0.06)

    fb3_0 = fork_b.at(2, 0.35)
    limb("fork_b_b3", fb3_0, fb3_0 + Vector((-0.14, 0.34, 0.46)),
         0.038, 0.015, bark, verts=5, embed=0.05)
    limb("fork_b_tip", fork_b.at(2, 0.78), fork_b.at(2, 0.78) + Vector((0.12, -0.22, 0.34)),
         0.026, 0.012, bark_w, verts=5, embed=0.04)

    export_glb("dead_tree_b")


def lamp_post():
    """Street light post with octagonal base, curved arm and lamp (+Y)."""
    reset_scene()
    conc = mat("concrete", "concrete", rough=0.92)
    conc_d = mat("concrete_dark", "concrete_dark", rough=0.94)
    metal_d = mat("metal_dark", "metal_dark", rough=0.65, metal=0.4)
    metal = mat("metal", "metal", rough=0.58, metal=0.45)
    bolt_m = mat("bolt", "chrome_worn", rough=0.45, metal=0.65)
    visor_m = mat("visor", "gutter", rough=0.6, metal=0.4)
    glass_m = mat("glass", "white_off", rough=0.22, metal=0.0)

    # Octagonal concrete base (z = 0.0 .. 0.36)
    cone("plinth", 0.21, 0.18, 0.32, (0.0, 0.0, 0.16), conc, verts=8)
    cyl("plinth_cap", 0.185, 0.04, (0.0, 0.0, 0.34), conc_d, verts=8)

    # Metal flange + 4 anchor bolts
    cyl("flange", 0.16, 0.035, (0.0, 0.0, 0.3775), metal_d, verts=8)
    for ang in (math.pi * 0.25, math.pi * 0.75, math.pi * 1.25, math.pi * 1.75):
        bx, by = 0.122 * math.cos(ang), 0.122 * math.sin(ang)
        cyl(f"bolt_{ang:.2f}", 0.015, 0.026, (bx, by, 0.405), bolt_m, verts=6)

    # Reinforced lower section of the pole + collar + electrical access cover (+Y)
    cone("pole_lower", 0.112, 0.092, 0.96, (0.0, 0.0, 0.875), metal_d, verts=8)
    cyl("pole_collar", 0.102, 0.045, (0.0, 0.0, 1.36), metal, verts=8)
    box("hatch_frame", (0.105, 0.03, 0.28), (0.0, 0.096, 0.88), metal)
    box("hatch_door", (0.082, 0.018, 0.24), (0.0, 0.108, 0.88), metal_d)
    box("hatch_lock", (0.022, 0.014, 0.026), (0.0, 0.118, 0.94), bolt_m)

    # Main tapered pole up to z = 4.66
    cone("pole_shaft", 0.090, 0.056, 3.28, (0.0, 0.0, 3.02), metal_d, verts=8)
    cyl("pole_top_ring", 0.066, 0.05, (0.0, 0.0, 4.64), metal, verts=8)
    cone("pole_finial", 0.060, 0.020, 0.10, (0.0, 0.0, 4.715), metal_d, verts=8)

    # Slanted/curved upper arm (2 continuous segments in +Y)
    limb_chain(
        "arm_curve",
        [
            ((0.0, 0.00, 4.56), 0.050),
            ((0.0, 0.42, 5.02), 0.043),
            ((0.0, 0.98, 5.14), 0.036),
        ],
        metal_d, verts=6, embed=0.05,
    )

    # Diagonal support brace with clamps
    cyl("brace_clamp_pole", 0.068, 0.045, (0.0, 0.0, 4.18), metal, verts=8)
    strut("arm_brace", (0.0, 0.04, 4.18), (0.0, 0.50, 5.01), 0.036, 0.036, metal)
    box("brace_clamp_arm", (0.088, 0.075, 0.075), (0.0, 0.50, 5.03), metal)

    # Street lamp (y = 0.90 .. 1.44, z = 4.98 .. 5.20)
    # Streamlined top body
    cobra_pts = [
        (0.90, 5.09),
        (0.96, 5.17),
        (1.14, 5.20),
        (1.36, 5.17),
        (1.44, 5.10),
        (1.42, 5.04),
        (0.92, 5.04),
    ]
    profile_x("head_shell", cobra_pts, 0.34, x_center=0.0, mat_ref=metal)
    # Lamp neck / socket
    box("head_neck", (0.14, 0.14, 0.10), (0.0, 0.93, 5.10), metal_d)
    # Side and front lip / visor around the recessed diffuser
    box("visor_l", (0.035, 0.46, 0.075), (-0.165, 1.18, 5.015), visor_m)
    box("visor_r", (0.035, 0.46, 0.075), ( 0.165, 1.18, 5.015), visor_m)
    box("visor_f", (0.365, 0.045, 0.080), (0.0, 1.41, 5.018), visor_m)
    box("visor_b", (0.365, 0.040, 0.065), (0.0, 0.95, 5.015), visor_m)
    # Recessed dirty-white glass diffuser underneath
    taper_box("diffuser", (0.25, 0.38), (0.29, 0.42), 0.045, (0.0, 1.18, 4.995), glass_m)

    export_glb("lamp_post")


def fence_segment():
    """Rural wooden fence — EXACT width 2.000 m in X (x in [-1.0, +1.0])."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.92)
    wood_d = mat("wood_dark", "wood_dark", rough=0.94)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.95)
    wood_l = mat("wood_light", "wood_light", rough=0.90)
    metal_d = mat("metal_dark", "metal_dark", rough=0.75, metal=0.45)
    rust = mat("rust", "metal_rust", rough=0.88, metal=0.35)

    # 2 sturdy end posts (x = +-0.945, 0.10x0.10 section -> +-0.995)
    # Avoids overlapping faces with the neighboring segment at 2.0 m spacing, while the rails
    # run exactly from -1.000 to +1.000 for a continuous joint with no gap.
    for sx in (-1, 1):
        px = sx * 0.945
        box(f"post_{sx}", (0.10, 0.10, 1.28), (px, -0.02, 0.64), wood_d)
        taper_box(f"post_cap_{sx}", (0.10, 0.10), (0.056, 0.056), 0.07,
                  (px, -0.02, 1.28), wood_w)

    # 3 horizontal rails (EXACT width 2.000 m: x in [-1.000, +1.000])
    for name, rz, rh in (("rail_low", 0.24, 0.085), ("rail_mid", 0.66, 0.090), ("rail_top", 1.06, 0.090)):
        box(name, (2.000, 0.042, rh), (0.0, 0.005, rz), wood)

    # Metal fixing plates where the rails meet the posts
    for sx in (-1, 1):
        px = sx * 0.945
        for rz in (0.24, 1.06):
            box(f"bracket_b_{sx}_{rz:.2f}", (0.09, 0.016, 0.07), (px, -0.074, rz), metal_d)
            box(f"bracket_f_{sx}_{rz:.2f}", (0.08, 0.016, 0.065), (px - sx * 0.03, 0.030, rz), rust)

    # 10 vertical planks on the +Y face with varying height, tone and 1 slightly loose plank
    plank_specs = [
        (-0.81, 1.22, 0.03, wood_w, 0.0,    0.0),
        (-0.63, 1.27, 0.02, wood,   0.0,    0.0),
        (-0.45, 1.20, 0.04, wood_d, 0.0,    0.0),
        (-0.27, 1.29, 0.02, wood_l, 0.0,    0.0),
        (-0.09, 1.24, 0.03, wood_w, 0.0,    0.0),
        ( 0.09, 1.18, 0.03, wood,   0.0,    0.0),
        ( 0.27, 1.26, 0.04, wood_l, 0.065,  0.012),  # slightly tilted/loose
        ( 0.45, 1.23, 0.02, wood_d, 0.0,    0.0),
        ( 0.63, 1.28, 0.03, wood_w, 0.0,    0.0),
        ( 0.81, 1.21, 0.03, wood,   0.0,    0.0),
    ]
    for i, (px, h, z0, m_ref, tilt_y, y_off) in enumerate(plank_specs):
        zc = z0 + h * 0.5
        py = 0.040 + y_off
        if abs(tilt_y) > 1e-4:
            rbox(f"plank_{i}", (0.145, 0.026, h), (px, py, zc), m_ref,
                 rot=(0.04, tilt_y, 0.0))
        else:
            box(f"plank_{i}", (0.145, 0.026, h), (px, py, zc), m_ref)
            # Small nails where planks cross the top and bottom rails
            for nz in (0.24, 1.06):
                box(f"nail_{i}_{nz:.2f}", (0.016, 0.010, 0.016), (px, 0.056, nz), metal_d)

    export_glb("fence_segment")


def barrel():
    """Rusty 200L industrial metal barrel (~0.62 x 0.62 x 0.92 m)."""
    reset_scene()
    body_m = mat("body", "metal_rust", rough=0.88, metal=0.25)
    dark_m = mat("dark", "rust_dark", rough=0.90, metal=0.28)
    band_m = mat("band", "yellow_faded", rough=0.84, metal=0.12)
    cap_m = mat("cap", "metal_dark", rough=0.65, metal=0.45)
    oil_m = mat("oil", "black_matte", rough=0.30, metal=0.10)

    # Cylindrical body (12 sides) with recessed top lid (z = 0.018 .. 0.892)
    cyl("drum_body", 0.295, 0.874, (0.0, 0.0, 0.455), body_m, verts=12)

    # Worn painted center band (faded yellow, slightly raised with no overlapping faces)
    cyl("paint_band", 0.298, 0.245, (0.0, 0.0, 0.460), band_m, verts=12)

    # Lower rim/hoop protruding and resting exactly on z = 0.0
    ring_z("rim_bottom", 0.0, 0.0, 0.000, 0.030, 0.275, 0.312, dark_m, verts=12)

    # Hollow upper rim/hoop leaving the lid (z = 0.892) clearly recessed!
    ring_z("rim_top", 0.0, 0.0, 0.882, 0.920, 0.276, 0.314, dark_m, verts=12)

    # 2 well-defined rolling ribs/hoops
    for i, rz in enumerate((0.315, 0.605)):
        cone(f"rib_{i}_lo", 0.298, 0.316, 0.022, (0.0, 0.0, rz - 0.011), dark_m, verts=12)
        cone(f"rib_{i}_hi", 0.316, 0.298, 0.022, (0.0, 0.0, rz + 0.011), dark_m, verts=12)

    # 2 bungs (large and small) on the recessed top lid
    cyl("bung_large", 0.048, 0.026, (0.11, 0.12, 0.903), cap_m, verts=8)
    box("bung_large_bar", (0.068, 0.018, 0.014), (0.11, 0.12, 0.918), dark_m, rot_z=0.4)
    cyl("bung_small", 0.028, 0.024, (-0.13, -0.06, 0.902), cap_m, verts=6)

    # Oil stain on the lid and subtle organic drip down the wall (+Y)
    cyl("oil_pool", 0.090, 0.006, (0.11, 0.15, 0.895), oil_m, verts=8)
    box("oil_rim_spill", (0.060, 0.038, 0.034), (0.07, 0.295, 0.903), oil_m, rot_z=-0.22)
    box("oil_drip_a", (0.038, 0.008, 0.20), (0.07, 0.300, 0.78), oil_m, rot_z=-0.22)
    box("oil_drip_b", (0.020, 0.008, 0.14), (0.085, 0.300, 0.62), oil_m, rot_z=-0.26)
    box("oil_drip_c", (0.016, 0.008, 0.09), (0.045, 0.302, 0.71), oil_m, rot_z=-0.16)

    export_glb("barrel")


def crate():
    """Reinforced wooden crate with frame, diagonals on all 4 faces and corner brackets."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.90)
    wood_d = mat("wood_dark", "wood_dark", rough=0.92)
    wood_l = mat("wood_light", "wood_light", rough=0.88)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.94)
    metal_d = mat("metal_dark", "metal_dark", rough=0.68, metal=0.45)

    # Recessed inner body of planks (0.88 x 0.88 x 0.84)
    box("core_body", (0.88, 0.88, 0.84), (0.0, 0.0, 0.44), wood)
    # Dark horizontal grooves on the inner planks (make individual planks readable)
    for z in (0.28, 0.56):
        box(f"plank_seam_x_{z:.2f}", (0.89, 0.86, 0.014), (0.0, 0.0, z), wood_d)
        box(f"plank_seam_y_{z:.2f}", (0.86, 0.89, 0.014), (0.0, 0.0, z), wood_d)

    # 4 sturdy corner posts (z = 0.0 .. 0.90, outer footprint 1.00 x 1.00)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"post_{sx}_{sy}", (0.10, 0.10, 0.90), (sx * 0.45, sy * 0.45, 0.45), wood_d)

    # Top and bottom rails on all 4 faces
    for rz in (0.05, 0.85):
        for sy in (-1, 1):
            box(f"rail_y_{sy}_{rz:.2f}", (0.80, 0.06, 0.10), (0.0, sy * 0.47, rz), wood_d)
        for sx in (-1, 1):
            box(f"rail_x_{sx}_{rz:.2f}", (0.06, 0.80, 0.10), (sx * 0.47, 0.0, rz), wood_d)

    # Diagonal reinforcing braces on all 4 faces (corner to corner inside the frame)
    strut("diag_front", (-0.41,  0.465, 0.09), ( 0.41,  0.465, 0.81), 0.045, 0.095, wood_w)
    strut("diag_back",  ( 0.41, -0.465, 0.09), (-0.41, -0.465, 0.81), 0.045, 0.095, wood_w)
    strut("diag_right", ( 0.465, -0.41, 0.09), ( 0.465,  0.41, 0.81), 0.045, 0.095, wood_l)
    strut("diag_left",  (-0.465,  0.41, 0.09), (-0.465, -0.41, 0.81), 0.045, 0.095, wood_l)

    # Top lid with 5 visible slats (fitted inside the top rim)
    for i, ly in enumerate((-0.34, -0.17, 0.0, 0.17, 0.34)):
        m_ref = wood_l if i % 2 == 0 else wood
        box(f"lid_slat_{i}", (0.84, 0.145, 0.036), (0.0, ly, 0.878), m_ref)

    # Dark metal corner brackets on all 8 corners
    for sx in (-1, 1):
        for sy in (-1, 1):
            # Lower corners (base at z = 0.002 so they do not interfere with z = 0.0)
            box(f"corner_b_x_{sx}_{sy}", (0.14, 0.018, 0.11),
                (sx * 0.435, sy * 0.506, 0.057), metal_d)
            box(f"corner_b_y_{sx}_{sy}", (0.018, 0.14, 0.11),
                (sx * 0.506, sy * 0.435, 0.057), metal_d)
            # Upper corners
            box(f"corner_t_x_{sx}_{sy}", (0.14, 0.018, 0.11),
                (sx * 0.435, sy * 0.506, 0.848), metal_d)
            box(f"corner_t_y_{sx}_{sy}", (0.018, 0.14, 0.11),
                (sx * 0.506, sy * 0.435, 0.848), metal_d)
            box(f"corner_t_cap_{sx}_{sy}", (0.125, 0.125, 0.016),
                (sx * 0.445, sy * 0.445, 0.908), metal_d)

    export_glb("crate")


def dumpster():
    """Urban industrial dumpster with stepped front (+Y), half-open lid and bags."""
    reset_scene()
    body_m = mat("body", "moss", rough=0.88, metal=0.18)
    body_d = mat("body_dark", "tarp", rough=0.90, metal=0.20)
    dark_m = mat("metal_dark", "metal_dark", rough=0.72, metal=0.40)
    lid_m = mat("lid", "black_matte", rough=0.82, metal=0.05)
    interior_m = mat("interior", "interior_dark", rough=0.98)
    bag_a = mat("bag_a", "black_matte", rough=0.65)
    bag_b = mat("bag_b", "concrete_dark", rough=0.75)
    tire_m = mat("tire", "tire", rough=0.95)
    rust_m = mat("rust", "rust_dark", rough=0.90, metal=0.25)

    # Hollow body dimensions (no coplanar faces between walls/bottom):
    # X: -0.88 .. +0.88 (1.76 m; with side sleeves: 1.92 m <= 1.95 m)
    # Y: -0.54 (back) .. +0.55 (lower front), slanted to +0.44 at the top front
    # Z: 0.16 (bottom) .. 1.20 (back top) / 1.02 (front top)
    wt = 0.06  # wall thickness

    # Side walls (-X and +X) cover the full outer ends in X (±0.82 .. ±0.88)
    side_pts = [
        (-0.54, 0.16),
        ( 0.55, 0.16),
        ( 0.55, 0.65),
        ( 0.44, 1.02),
        (-0.54, 1.20),
    ]
    for sx in (-1, 1):
        profile_x(f"wall_side_{sx}", side_pts, wt, x_center=sx * 0.85, mat_ref=body_m)

    # Bottom fitted strictly between the side walls (x in [-0.82, +0.82])
    box("floor", (1.64, 1.08, 0.06), (0.0, 0.005, 0.192), body_d)

    # Back wall (-Y) fitted between the side walls (no coplanar faces in X!)
    box("wall_back", (1.64, wt, 1.04), (0.0, -0.51, 0.68), body_m)

    # Stepped/slanted front wall (+Y) fitted between the side walls!
    front_pts = [
        (0.49, 0.162),
        (0.55, 0.162),
        (0.55, 0.65),
        (0.44, 1.02),
        (0.38, 1.02),
        (0.49, 0.65),
    ]
    profile_x("wall_front", front_pts, 1.64, x_center=0.0, mat_ref=body_m)

    # Recessed dark interior (for realistic depth under the open lid)
    box("inner_trash_bed", (1.60, 0.86, 0.42), (0.0, -0.03, 0.45), interior_m)
    box("inner_back", (1.60, 0.015, 0.90), (0.0, -0.47, 0.72), interior_m)

    # Reinforced top rim all around
    box("rim_back", (1.82, 0.09, 0.075), (0.0, -0.525, 1.20), dark_m)
    box("rim_front", (1.82, 0.09, 0.070), (0.0, 0.435, 1.02), dark_m)
    for sx in (-1, 1):
        strut(f"rim_side_{sx}", (sx * 0.865, -0.53, 1.20), (sx * 0.865, 0.44, 1.02),
              0.085, 0.070, dark_m)

    # Vertical reinforcing ribs (front, back and sides)
    for rx in (-0.54, 0.0, 0.54):
        box(f"rib_front_lo_{rx:.2f}", (0.09, 0.036, 0.44), (rx, 0.568, 0.41), body_d)
        strut(f"rib_front_hi_{rx:.2f}", (rx, 0.564, 0.64), (rx, 0.458, 0.99),
              0.09, 0.036, body_d)
        box(f"rib_back_{rx:.2f}", (0.09, 0.036, 0.92), (rx, -0.558, 0.67), body_d)

    # Side fork pockets for forklift/truck (x up to +-0.958 -> 1.92 m total)
    for sx in (-1, 1):
        mx = sx * 0.922
        box(f"sleeve_top_{sx}", (0.076, 0.66, 0.028), (mx, -0.02, 0.79), dark_m)
        box(f"sleeve_bot_{sx}", (0.076, 0.66, 0.028), (mx, -0.02, 0.59), dark_m)
        box(f"sleeve_out_{sx}", (0.024, 0.66, 0.228), (sx * 0.952, -0.02, 0.69), dark_m)
        box(f"side_rib_{sx}", (0.024, 0.09, 0.42), (sx * 0.893, -0.34, 0.40), rust_m)

    # Back hinge bar
    cyl("hinge_bar", 0.022, 1.72, (0.0, -0.555, 1.235), dark_m, verts=6, rot=(0.0, HALF_PI, 0.0))

    # --- 2 hinged lids ---
    # Closed top slope: dz = 1.02 - 1.20 = -0.18 over dy = 0.98
    slope_closed = math.atan2(-0.18, 0.98)
    hinge_y, hinge_z = -0.54, 1.235

    def add_lid(prefix, cx, angle_x):
        """Hinged lid around (hinge_y, hinge_z)."""
        lid_len = 1.04
        dy = math.cos(angle_x) * (lid_len * 0.5)
        dz = math.sin(angle_x) * (lid_len * 0.5)
        cy = hinge_y + dy
        cz = hinge_z + dz
        rbox(f"{prefix}_panel", (0.84, lid_len, 0.055), (cx, cy, cz), lid_m,
             rot=(angle_x, 0.0, 0.0))
        n_y = -math.sin(angle_x) * 0.036
        n_z =  math.cos(angle_x) * 0.036
        for ox in (-0.22, 0.22):
            rbox(f"{prefix}_rib_{ox:.2f}", (0.07, lid_len * 0.86, 0.026),
                 (cx + ox, cy + n_y, cz + n_z), dark_m, rot=(angle_x, 0.0, 0.0))

    # Left lid closed
    add_lid("lid_left", -0.44, slope_closed)
    # Right lid half-open (raising to z ~ 1.35 m, showing the interior + 2 bags!)
    add_lid("lid_right", 0.44, 0.095)

    # 2 tied trash bags inside (clearly visible under the half-open right lid)
    cone("bag1_bot", 0.17, 0.24, 0.28, (0.34, 0.16, 0.72), bag_a, verts=7)
    cone("bag1_top", 0.24, 0.07, 0.24, (0.34, 0.16, 0.98), bag_a, verts=7)
    cone("bag1_knot", 0.04, 0.095, 0.09, (0.35, 0.17, 1.12), bag_a, verts=6)

    cone("bag2_bot", 0.16, 0.23, 0.28, (0.58, -0.12, 0.74), bag_b, verts=7)
    cone("bag2_top", 0.23, 0.065, 0.24, (0.58, -0.12, 1.00), bag_b, verts=7)
    cone("bag2_knot", 0.035, 0.088, 0.085, (0.57, -0.10, 1.14), bag_b, verts=6)

    # 4 casters/wheels with metal brackets resting exactly on z = 0.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            wx, wy = sx * 0.68, sy * 0.38
            # Top plate + caster fork
            box(f"caster_plate_{sx}_{sy}", (0.12, 0.12, 0.025), (wx, wy, 0.152), dark_m)
            for fx in (-0.042, 0.042):
                box(f"caster_fork_{sx}_{sy}_{fx:.2f}", (0.018, 0.075, 0.095),
                    (wx + fx, wy, 0.105), dark_m)
            # Wheel (r = 0.075, center at z = 0.075 -> exact base at z = 0.000)
            cyl(f"wheel_{sx}_{sy}", 0.075, 0.056, (wx, wy, 0.075), tire_m,
                verts=8, rot=(0.0, HALF_PI, 0.0))

    export_glb("dumpster")


def bench():
    """Street/garden cast-iron bench with armrests and individual slats (+Y)."""
    reset_scene()
    iron = mat("iron", "metal_dark", rough=0.68, metal=0.45)
    bolt_m = mat("bolt", "chrome_worn", rough=0.45, metal=0.65)
    wood = mat("wood", "wood", rough=0.88)
    wood_l = mat("wood_light", "wood_light", rough=0.86)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.92)

    # 2 cast-iron side frames (x = +-0.74)
    for sx in (-1, 1):
        lx = sx * 0.74
        # Feet resting exactly on z = 0.0
        box(f"foot_f_{sx}", (0.065, 0.10, 0.025), (lx,  0.26, 0.0125), iron)
        box(f"foot_b_{sx}", (0.065, 0.10, 0.025), (lx, -0.24, 0.0125), iron)
        # Front and back legs slightly splayed
        strut(f"leg_f_{sx}", (lx,  0.255, 0.02), (lx,  0.21, 0.43), 0.046, 0.050, iron)
        strut(f"leg_b_{sx}", (lx, -0.235, 0.02), (lx, -0.18, 0.41), 0.046, 0.050, iron)
        # Side seat rail (slight ergonomic tilt backward)
        strut(f"seat_bar_{sx}", (lx, 0.24, 0.435), (lx, -0.19, 0.405), 0.044, 0.048, iron)
        # Stylized lower side brace
        strut(f"side_brace_{sx}", (lx, 0.22, 0.20), (lx, -0.19, 0.20), 0.034, 0.036, iron)
        # Slanted backrest support
        strut(f"back_post_{sx}", (lx, -0.18, 0.405), (lx, -0.31, 0.875), 0.044, 0.048, iron)
        # Side armrest with front post and flat/curved top
        strut(f"arm_post_{sx}", (lx, 0.21, 0.43), (lx, 0.19, 0.61), 0.038, 0.040, iron)
        strut(f"arm_top_{sx}", (lx, 0.21, 0.61), (lx, -0.235, 0.61), 0.052, 0.034, iron)

    # Small center metal support under the seat and lower brace between legs
    strut("center_seat_bar", (0.0, 0.22, 0.432), (0.0, -0.18, 0.402), 0.036, 0.038, iron)
    strut("center_back_bar", (0.0, -0.18, 0.402), (0.0, -0.30, 0.85), 0.036, 0.036, iron)
    box("cross_tie", (1.48, 0.040, 0.040), (0.0, -0.05, 0.20), iron)
    for sx in (-1, 1):
        strut(f"diag_tie_{sx}", (sx * 0.72, -0.05, 0.20), (sx * 0.36, -0.05, 0.415),
              0.028, 0.028, iron)

    # 4 individual slats spaced across the seat (width 1.80 m)
    seat_angle = -0.07  # slight tilt backward
    seat_slats = [
        ( 0.205, 0.456, wood_l),
        ( 0.080, 0.447, wood),
        (-0.045, 0.438, wood_w),
        (-0.165, 0.430, wood),
    ]
    for i, (sy, sz, m_ref) in enumerate(seat_slats):
        rbox(f"seat_slat_{i}", (1.80, 0.100, 0.032), (0.0, sy, sz), m_ref,
             rot=(seat_angle, 0.0, 0.0))
        for sx in (-0.74, 0.74):
            box(f"seat_bolt_{i}_{sx:.2f}", (0.018, 0.018, 0.010),
                (sx, sy, sz + 0.017), bolt_m)

    # 3 individual slats spaced across the backrest (tilted ~16 degrees backward)
    back_angle = -0.27
    back_slats = [
        (-0.215, 0.565, wood_w),
        (-0.255, 0.700, wood_l),
        (-0.295, 0.835, wood),
    ]
    for i, (by, bz, m_ref) in enumerate(back_slats):
        rbox(f"back_slat_{i}", (1.80, 0.032, 0.108), (0.0, by, bz), m_ref,
             rot=(back_angle, 0.0, 0.0))
        for sx in (-0.74, 0.74):
            box(f"back_bolt_{i}_{sx:.2f}", (0.018, 0.012, 0.018),
                (sx, by + 0.017, bz), bolt_m)

    export_glb("bench")


def street_sign():
    """Traffic / city direction sign (+Y) with base, clamps and 2 plates."""
    reset_scene()
    conc = mat("concrete", "concrete", rough=0.92)
    conc_d = mat("concrete_dark", "concrete_dark", rough=0.94)
    metal = mat("metal", "metal", rough=0.58, metal=0.45)
    metal_d = mat("metal_dark", "metal_dark", rough=0.68, metal=0.45)
    blue = mat("blue", "sign_blue", rough=0.55, metal=0.10)
    white = mat("white", "white_off", rough=0.55, metal=0.05)
    yellow = mat("yellow", "yellow_faded", rough=0.55, metal=0.10)
    black = mat("black", "black_matte", rough=0.75)

    # Chamfered concrete base resting on z = 0.0 + metal collar
    cone("base_concrete", 0.15, 0.125, 0.13, (0.0, 0.0, 0.065), conc, verts=8)
    cyl("base_collar", 0.078, 0.045, (0.0, 0.0, 0.1525), metal_d, verts=8)
    for ang in (0.0, HALF_PI, math.pi, 1.5 * math.pi):
        cyl(f"base_bolt_{ang:.2f}", 0.010, 0.018,
            (0.060 * math.cos(ang), 0.060 * math.sin(ang), 0.178), metal, verts=6)

    # Metal tube post + top cap (final height 2.85 m)
    cyl("pole", 0.040, 2.67, (0.0, 0.0, 1.50), metal, verts=8)
    cyl("pole_cap", 0.046, 0.028, (0.0, 0.0, 2.836), metal_d, verts=8)

    # --- Top rectangular blue plate with white frame and direction arrow (+Y) ---
    # Metal back + fixing rails + clamps around the post
    for cz in (2.34, 2.60):
        cyl(f"clamp_hi_{cz:.2f}", 0.050, 0.036, (0.0, 0.0, cz), metal_d, verts=8)
        box(f"rail_hi_{cz:.2f}", (0.48, 0.022, 0.030), (0.0, 0.042, cz), metal_d)
    box("plate_main_back", (0.72, 0.020, 0.44), (0.0, 0.060, 2.47), metal)
    # White border
    box("plate_main_border", (0.71, 0.012, 0.43), (0.0, 0.072, 2.47), white)
    # Inner blue face
    box("plate_main_face", (0.65, 0.010, 0.37), (0.0, 0.079, 2.47), blue)
    # Geometric direction arrow (shaft + triangular tip pointing to +X)
    box("arrow_shaft", (0.30, 0.010, 0.068), (-0.07, 0.086, 2.53), white)
    arrow_head_pts = [
        (0.06, 2.625),
        (0.24, 2.530),
        (0.06, 2.435),
    ]
    profile_y("arrow_head", arrow_head_pts, 0.010, y_center=0.086, mat_ref=white)
    # Stylized text/direction lines below the arrow
    box("sign_text_a", (0.42, 0.008, 0.032), (-0.04, 0.086, 2.385), white)
    box("sign_text_b", (0.24, 0.008, 0.026), (-0.13, 0.086, 2.335), white)

    # --- Lower secondary plate: yellow warning diamond with metal back ---
    for cz in (1.76, 1.98):
        cyl(f"clamp_lo_{cz:.2f}", 0.050, 0.034, (0.0, 0.0, cz), metal_d, verts=8)
        box(f"rail_lo_{cz:.2f}", (0.22, 0.022, 0.028), (0.0, 0.042, cz), metal_d)
    rbox("warn_back",   (0.32, 0.018, 0.32), (0.0, 0.059, 1.87), metal,  rot=(0.0, math.pi * 0.25, 0.0))
    rbox("warn_border", (0.31, 0.010, 0.31), (0.0, 0.070, 1.87), black,  rot=(0.0, math.pi * 0.25, 0.0))
    rbox("warn_face",   (0.27, 0.010, 0.27), (0.0, 0.076, 1.87), yellow, rot=(0.0, math.pi * 0.25, 0.0))
    # Warning symbol (!) in the center of the diamond
    box("warn_excl_bar", (0.036, 0.010, 0.125), (0.0, 0.083, 1.905), black)
    box("warn_excl_dot", (0.038, 0.010, 0.038), (0.0, 0.083, 1.805), black)

    export_glb("street_sign")


# ---------------------------------------------------------------------------
# Extra helpers for Batch 6 (hollow funnels, organic sections, bands, leaves)
# ---------------------------------------------------------------------------
def hollow_cone(name, cx, cy, z0, z1, r0_in, r0_out, r1_in, r1_out,
                mat_ref, verts=12):
    """Hollow cone with a flat top along Z (metal funnel with visible interior)."""
    angles = [2.0 * math.pi * i / verts for i in range(verts)]
    ca = [math.cos(a) for a in angles]
    sa = [math.sin(a) for a in angles]
    rings = [
        (z0, r0_out),
        (z1, r1_out),
        (z1, r1_in),
        (z0, r0_in),
    ]
    v = []
    for z, r in rings:
        for i in range(verts):
            v.append((cx + r * ca[i], cy + r * sa[i], z))
    n = verts
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
        faces.append((n + i, n + j, 2 * n + j, 2 * n + i))
        faces.append((2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i))
        faces.append((3 * n + i, 3 * n + j, j, i))
    return make_mesh(name, v, faces, mat_ref=mat_ref)


def loft_x(name, sections, mat_ref, cap_ends=True):
    """Creates a closed mesh connecting sections [(x, [(y, z), ...]), ...] along X."""
    n = len(sections[0][1])
    m = len(sections)
    verts = []
    for x, pts in sections:
        for y, z in pts:
            verts.append((x, y, z))
    faces = []
    for s in range(m - 1):
        b0 = s * n
        b1 = (s + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((b0 + i, b0 + j, b1 + j, b1 + i))
    if cap_ends:
        faces.append(tuple(range(n - 1, -1, -1)))
        top = (m - 1) * n
        faces.append(tuple(range(top, top + n)))
    return make_mesh(name, verts, faces, mat_ref=mat_ref, triangulate_ngons=True)


def leaf_blade(name, base_pt, angle_z, tilt_up, length, width, droop, mat_ref):
    """Low-poly leaf arched into a closed wedge (4 triangles, no cubes)."""
    bx, by, bz = base_pt
    c = math.cos(angle_z)
    s = math.sin(angle_z)
    rx, ry = c, s
    sx, sy = -s, c
    h1 = math.sin(tilt_up) * (length * 0.50)
    r1 = math.cos(tilt_up) * (length * 0.50)
    h2 = h1 + math.sin(tilt_up - droop) * (length * 0.50)
    r2 = r1 + math.cos(tilt_up - droop) * (length * 0.50)

    hw = width * 0.5
    p_base = (bx, by, bz)
    p_mid_l = (bx + rx * r1 + sx * hw, by + ry * r1 + sy * hw, bz + h1 + 0.014)
    p_mid_r = (bx + rx * r1 - sx * hw, by + ry * r1 - sy * hw, bz + h1 + 0.014)
    p_tip = (bx + rx * r2, by + ry * r2, bz + h2)

    verts = [p_base, p_mid_l, p_mid_r, p_tip]
    faces = [
        (0, 1, 3),
        (0, 3, 2),
        (0, 2, 1),
        (1, 2, 3),
    ]
    return make_mesh(name, verts, faces, mat_ref=mat_ref)


def fan_disc_y(name, cx, cy, cz, r, depth, mat_ref, verts=6):
    """Disc/fan facing +Y with no back cap (saves half the triangles)."""
    angles = [2.0 * math.pi * i / verts for i in range(verts)]
    y0 = cy - depth * 0.5
    y1 = cy + depth * 0.5
    v = [(cx + r * math.cos(a), y0, cz + r * math.sin(a)) for a in angles]
    v += [(cx + r * math.cos(a), y1, cz + r * math.sin(a)) for a in angles]
    faces = []
    for i in range(verts):
        j = (i + 1) % verts
        faces.append((i, j, verts + j, verts + i))
    faces.append(tuple(range(verts, 2 * verts)))
    return make_mesh(name, v, faces, mat_ref=mat_ref, triangulate_ngons=True)


def hub_cap_y(name, cx, cy, cz, r, bulge, mat_ref):
    """4-triangle pyramid cap for the fan center hub (+Y)."""
    v = [
        (cx - r, cy, cz - r),
        (cx + r, cy, cz - r),
        (cx + r, cy, cz + r),
        (cx - r, cy, cz + r),
        (cx, cy + bulge, cz),
    ]
    faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return make_mesh(name, v, faces, mat_ref=mat_ref)


def led_chip_y(name, cx, cy, cz, wx, dy, hz, mat_ref):
    """Small raised rectangular LED (+Y) with no back face (10 -> 6 triangles)."""
    hx, hy, hh = wx * 0.5, dy * 0.5, hz * 0.5
    v = [
        (cx - hx, cy - hy, cz - hh), (cx + hx, cy - hy, cz - hh),
        (cx + hx, cy - hy, cz + hh), (cx - hx, cy - hy, cz + hh),
        (cx - hx, cy + hy, cz - hh), (cx + hx, cy + hy, cz - hh),
        (cx + hx, cy + hy, cz + hh), (cx - hx, cy + hy, cz + hh),
    ]
    # Only front + top + sides (embedded in the shroud behind and below)
    faces = [
        (4, 5, 6, 7),
        (3, 2, 6, 7),
        (1, 5, 6, 2),
        (0, 3, 7, 4),
    ]
    return make_mesh(name, v, faces, mat_ref=mat_ref)


def strip_profile_x(name, pts_yz, width_x, x_center, thickness, mat_ref):
    """Metal strip/band following an open (y, z) polyline with outward thickness."""
    m = len(pts_yz)
    hx = width_x * 0.5
    # Calculate average outward normals at each polyline vertex (in the YZ plane)
    normals = []
    for i in range(m):
        nx, ny = 0.0, 0.0
        if i > 0:
            dy = pts_yz[i][0] - pts_yz[i - 1][0]
            dz = pts_yz[i][1] - pts_yz[i - 1][1]
            ln = math.hypot(dy, dz) or 1.0
            nx += -dz / ln
            ny += dy / ln
        if i < m - 1:
            dy = pts_yz[i + 1][0] - pts_yz[i][0]
            dz = pts_yz[i + 1][1] - pts_yz[i][1]
            ln = math.hypot(dy, dz) or 1.0
            nx += -dz / ln
            ny += dy / ln
        ln = math.hypot(nx, ny) or 1.0
        normals.append((nx / ln, ny / ln))

    # Build a closed polygon (inner front->back, outer back->front)
    poly = list(pts_yz)
    for i in range(m - 1, -1, -1):
        py, pz = pts_yz[i]
        ny, nz = normals[i]
        poly.append((py + ny * thickness, pz + nz * thickness))
    return profile_x(name, poly, width_x, x_center=x_center, mat_ref=mat_ref)


# ---------------------------------------------------------------------------
# Batch 6 — 9 Hideout and Loot Props
# ---------------------------------------------------------------------------
def generator():
    """Portable survival generator in an open tube cage (+Y = panel)."""
    reset_scene()
    cage_m = mat("cage", "metal_dark", rough=0.65, metal=0.45)
    metal_m = mat("metal", "metal", rough=0.58, metal=0.50)
    chrome_m = mat("chrome", "chrome_worn", rough=0.42, metal=0.70)
    tank_m = mat("tank", "yellow_faded", rough=0.78, metal=0.15)
    rust_m = mat("rust", "metal_rust", rough=0.88, metal=0.25)
    rust_d = mat("rust_dark", "rust_dark", rough=0.90, metal=0.30)
    tire_m = mat("tire", "tire", rough=0.92)
    black_m = mat("black", "black_matte", rough=0.82)
    white_m = mat("white", "white_off", rough=0.50)
    red_m = mat("red", "red_cross", rough=0.65)
    green_m = mat("green", "green_cross", rough=0.45)
    amber_m = mat("amber", "amber", rough=0.55)

    # --- Metal tube cage ---
    # Limits: X ~ [-0.62, +0.64] (1.26 m <= 1.35 m), Y ~ [-0.41, +0.41] (0.82 m <= 0.95 m)
    t = 0.042
    z_bot = 0.165
    z_top = 0.985
    x0, x1 = -0.49, 0.49
    y0, y1 = -0.30, 0.30

    # Lower and upper side rails along X
    for sy in (y0, y1):
        box(f"cage_bot_x_{sy:.2f}", (x1 - x0 + t, t, t), (0.0, sy, z_bot), cage_m)
        box(f"cage_top_x_{sy:.2f}", (x1 - x0 + t, t, t), (0.0, sy, z_top), cage_m)
    # Lower and upper crossbars along Y
    for sx in (x0, x1):
        box(f"cage_bot_y_{sx:.2f}", (t, y1 - y0 - t, t), (sx, 0.0, z_bot), cage_m)
        box(f"cage_top_y_{sx:.2f}", (t, y1 - y0 - t, t), (sx, 0.0, z_top), cage_m)
    # 4 vertical corner posts
    for sx in (x0, x1):
        for sy in (y0, y1):
            box(f"cage_post_{sx:.2f}_{sy:.2f}", (t, t, z_top - z_bot - t),
                (sx, sy, (z_bot + z_top) * 0.5), cage_m)
    # Middle back and left crossbars for rigidity
    box("cage_mid_back", (x1 - x0 - t, 0.032, 0.032), (0.0, y0, 0.72), cage_m)
    box("cage_mid_left", (0.032, y1 - y0 - t, 0.032), (x0, 0.0, 0.72), cage_m)
    # Inner metal base under the engine/alternator
    box("motor_plate", (0.86, 0.50, 0.026), (-0.02, -0.01, z_bot + 0.025), metal_m)

    # --- 2 rubber wheels on the -X side (resting exactly on z = 0.000) ---
    wr = 0.145
    wx = -0.44
    cyl("wheel_axle", 0.018, 0.80, (wx, 0.0, wr), chrome_m, verts=6, rot=(HALF_PI, 0.0, 0.0))
    for sy in (-1, 1):
        wy = sy * 0.365
        cyl(f"wheel_tire_{sy}", wr, 0.072, (wx, wy, wr), tire_m,
            verts=8, rot=(HALF_PI, 0.0, 0.0))
        cyl(f"wheel_rim_{sy}", 0.078, 0.080, (wx, wy, wr), chrome_m,
            verts=6, rot=(HALF_PI, 0.0, 0.0))
        # Axle bracket to the rail
        box(f"axle_bracket_{sy}", (0.055, 0.035, 0.055), (wx, sy * 0.30, z_bot - 0.02), cage_m)

    # --- 2 rubber feet on the +X side (resting exactly on z = 0.000) ---
    fx = 0.43
    for sy in (-1, 1):
        fy = sy * 0.295
        box(f"foot_leg_{sy}", (0.048, 0.048, 0.105), (fx, fy, 0.095), cage_m)
        box(f"foot_pad_{sy}", (0.085, 0.075, 0.044), (fx, fy, 0.022), tire_m)

    # --- Folding carry handle on the +X side ---
    for sy in (-1, 1):
        strut(f"handle_arm_{sy}", (x1, sy * 0.25, 0.78), (0.625, sy * 0.25, 0.87),
              0.026, 0.026, cage_m)
    cyl("handle_bar", 0.015, 0.52, (0.625, 0.0, 0.87), chrome_m, verts=6, rot=(HALF_PI, 0.0, 0.0))
    cyl("handle_grip", 0.024, 0.26, (0.625, 0.0, 0.87), tire_m, verts=6, rot=(HALF_PI, 0.0, 0.0))

    # --- Cylindrical alternator (-X) + engine block with finned head (+X/center) ---
    # Alternator on the left (X axis)
    cyl("alternator", 0.145, 0.34, (-0.23, -0.01, 0.415), metal_m,
        verts=8, rot=(0.0, HALF_PI, 0.0))
    cyl("alt_endcap", 0.132, 0.055, (-0.42, -0.01, 0.415), black_m,
        verts=8, rot=(0.0, HALF_PI, 0.0))
    box("alt_termbox", (0.12, 0.10, 0.08), (-0.22, -0.01, 0.585), black_m)

    # Crankcase / engine block in the center
    box("engine_block", (0.28, 0.30, 0.28), (0.06, -0.02, 0.375), cage_m)
    # Slanted cylinder head with 3 cooling fins
    rbox("cyl_core", (0.16, 0.17, 0.18), (0.09, -0.04, 0.57), metal_m, rot=(0.22, 0.14, 0.0))
    for i in range(3):
        fz = 0.525 + i * 0.046
        rbox(f"cyl_fin_{i}", (0.215, 0.215, 0.014), (0.09 + i * 0.006, -0.04 - i * 0.010, fz),
             chrome_m, rot=(0.22, 0.14, 0.0))
    rbox("valve_cover", (0.14, 0.13, 0.045), (0.11, -0.065, 0.675), black_m, rot=(0.22, 0.14, 0.0))

    # Black air filter behind the engine
    box("air_filter", (0.17, 0.11, 0.15), (-0.05, -0.20, 0.54), black_m)

    # Recoil pull starter clearly visible in +Y (left-center side)
    cyl("recoil_drum", 0.115, 0.075, (-0.02, 0.16, 0.40), red_m,
        verts=8, rot=(HALF_PI, 0.0, 0.0))
    fan_disc_y("recoil_grille", -0.02, 0.205, 0.40, 0.080, 0.016, black_m, verts=6)
    # Short cord + T-handle starter grip
    strut("recoil_cord", (-0.09, 0.19, 0.47), (-0.15, 0.24, 0.52), 0.012, 0.012, white_m)
    rbox("recoil_grip", (0.095, 0.028, 0.028), (-0.16, 0.25, 0.53), tire_m, rot=(0.3, 0.4, 0.2))

    # --- Faded yellow/rusty top fuel tank ---
    tank_pts = [
        (-0.24, 0.755),
        ( 0.24, 0.755),
        ( 0.255, 0.89),
        ( 0.19, 0.965),
        (-0.19, 0.965),
        (-0.255, 0.89),
    ]
    profile_x("fuel_tank", tank_pts, 0.84, x_center=-0.02, mat_ref=tank_m)
    # Rust patches/bands and mounts on the tank
    box("tank_seam_l", (0.055, 0.515, 0.165), (-0.36, 0.0, 0.86), rust_m)
    box("tank_seam_r", (0.055, 0.515, 0.165), ( 0.32, 0.0, 0.86), rust_m)
    box("tank_rust_top", (0.28, 0.22, 0.012), (-0.18, -0.04, 0.968), rust_m)
    # Top fuel cap + level gauge
    cyl("fuel_cap", 0.056, 0.042, (-0.22, 0.06, 0.986), chrome_m, verts=8)
    cyl("fuel_gauge", 0.032, 0.018, (-0.06, 0.08, 0.972), white_m, verts=6)
    strut("fuel_line", (-0.02, 0.05, 0.755), (0.06, 0.02, 0.58), 0.016, 0.016, black_m)

    # --- Metal muffler / exhaust with heat shield (back right) ---
    box("muffler_body", (0.22, 0.15, 0.17), (0.31, -0.17, 0.55), rust_d)
    # Perforated heat shield around the muffler
    box("heat_shield_b", (0.25, 0.018, 0.195), (0.31, -0.258, 0.55), metal_m)
    box("heat_shield_r", (0.018, 0.18, 0.195), (0.435, -0.17, 0.55), metal_m)
    for sz in (0.51, 0.59):
        box(f"shield_slot_{sz:.2f}", (0.16, 0.010, 0.020), (0.31, -0.268, sz), black_m)
    # Manifold pipe + upward exhaust (final height ~1.14 m)
    strut("exhaust_in", (0.16, -0.10, 0.58), (0.26, -0.16, 0.55), 0.036, 0.036, rust_m)
    cyl("exhaust_pipe", 0.030, 0.46, (0.37, -0.18, 0.86), rust_m, verts=6)
    cyl("exhaust_tip", 0.034, 0.11, (0.385, -0.195, 1.095), cage_m,
        verts=6, rot=(-0.38, 0.35, 0.0))

    # --- Front control panel (+Y) ---
    px, py, pz = 0.27, 0.295, 0.48
    box("panel_frame", (0.38, 0.055, 0.42), (px, py, pz), cage_m)
    box("panel_face", (0.34, 0.016, 0.38), (px, py + 0.026, pz), black_m)
    # Voltmeter / gauge at the top left of the panel
    box("meter_bezel", (0.125, 0.020, 0.105), (px - 0.08, py + 0.038, pz + 0.10), metal_m)
    box("meter_face", (0.098, 0.010, 0.078), (px - 0.08, py + 0.048, pz + 0.10), white_m)
    rbox("meter_needle", (0.010, 0.008, 0.052), (px - 0.07, py + 0.054, pz + 0.10),
         red_m, rot=(0.0, -0.45, 0.0))
    # Red main switch + green pilot LED at the top right
    rbox("switch_rocker", (0.042, 0.030, 0.054), (px + 0.09, py + 0.048, pz + 0.11),
         red_m, rot=(0.35, 0.0, 0.0))
    box("pilot_led", (0.024, 0.018, 0.024), (px + 0.015, py + 0.042, pz + 0.11), green_m)
    # 2 industrial sockets at the bottom of the panel
    for i, ox in enumerate((-0.075, 0.075)):
        sx = px + ox
        sz = pz - 0.085
        box(f"socket_box_{i}", (0.105, 0.024, 0.115), (sx, py + 0.040, sz),
            amber_m if i == 0 else metal_m)
        fan_disc_y(f"socket_hole_{i}", sx, py + 0.052, sz, 0.036, 0.014, black_m, verts=6)

    export_glb("generator")


def finish_module(name):
    """Joins the parts created since the last module into a single glTF node."""
    parts = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.get("assembled")]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    module = bpy.context.active_object
    # Remove rounding leftovers where the feet meet the ground.
    for vertex in module.data.vertices:
        if abs(vertex.co.z) < 1e-7:
            vertex.co.z = 0.0
    module.name = name
    module["assembled"] = True


def water_collector():
    """Rainwater collector on a real pallet, level gauge and raised funnel."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.92)
    wood_d = mat("wood_dark", "wood_dark", rough=0.94)
    wood_l = mat("wood_light", "wood_light", rough=0.90)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.95)
    drum_m = mat("drum", "sign_blue", rough=0.72, metal=0.12)
    drum_d = mat("drum_dark", "metal_dark", rough=0.68, metal=0.35)
    metal_m = mat("metal", "metal", rough=0.55, metal=0.50)
    chrome_m = mat("chrome", "chrome_worn", rough=0.40, metal=0.72)
    glass_m = mat("glass", "glass", rough=0.18, metal=0.05)
    water_m = mat("water", "chem_glass", rough=0.22, metal=0.05)
    red_m = mat("red", "red_cross", rough=0.65)
    inner_m = mat("inner", "interior_dark", rough=0.98)

    # --- Base on a real wooden pallet (z = 0.000 .. 0.132, 0.86 x 0.86 m) ---
    # 3 lengthwise support beams resting exactly on z = 0.000
    for sx in (-0.36, 0.0, 0.36):
        box(f"pallet_stringer_{sx:.2f}", (0.085, 0.84, 0.098), (sx, 0.0, 0.049), wood_d)
    # 2 bottom cross boards at the ends (between the beams, z = 0.000 .. 0.024)
    for sy in (-0.36, 0.36):
        box(f"pallet_bot_slat_{sy:.2f}", (0.64, 0.095, 0.024), (0.0, sy, 0.012), wood_w)
    # 6 top slats spaced along X (z = 0.098 .. 0.130)
    deck_ys = (-0.375, -0.225, -0.075, 0.075, 0.225, 0.375)
    deck_mats = (wood, wood_l, wood_w, wood, wood_l, wood_w)
    for i, (dy, dm) in enumerate(zip(deck_ys, deck_mats)):
        box(f"pallet_deck_{i}", (0.86, 0.115, 0.032), (0.0, dy, 0.114), dm)

    # --- Dark blue barrel with reinforcing hoops (z = 0.130 .. 1.015) ---
    drum_r = 0.305
    cyl("drum_body", drum_r, 0.865, (0.0, 0.0, 0.5625), drum_m, verts=10)
    cyl("drum_rim_bot", drum_r + 0.016, 0.034, (0.0, 0.0, 0.147), drum_d, verts=10)
    cyl("drum_rim_top", drum_r + 0.016, 0.036, (0.0, 0.0, 1.002), drum_d, verts=10)
    for i, rz in enumerate((0.41, 0.72)):
        cyl(f"drum_rib_{i}", drum_r + 0.018, 0.036, (0.0, 0.0, rz), drum_d, verts=10)

    # --- Clear vertical tube / level gauge on the +X side ---
    gx = drum_r + 0.055
    for i, gz in enumerate((0.24, 0.91)):
        box(f"gauge_elbow_{i}", (0.080, 0.032, 0.032), (drum_r + 0.032, 0.0, gz), chrome_m)
    glass_m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.22
    glass_m.surface_render_method = 'BLENDED'
    cyl("gauge_glass", 0.026, 0.67, (gx, 0.0, 0.575), glass_m, verts=8)
    # 2 metal clamps
    for gz in (0.41, 0.72):
        box(f"gauge_clamp_{gz:.2f}", (0.055, 0.034, 0.018), (drum_r + 0.032, 0.0, gz), metal_m)

    # --- Metal tap / valve in +Y with handle and drain tube ---
    tz = 0.285
    cyl("tap_flange", 0.048, 0.026, (0.0, drum_r + 0.005, tz), drum_d,
        verts=6, rot=(HALF_PI, 0.0, 0.0))
    cyl("tap_pipe", 0.022, 0.14, (0.0, drum_r + 0.075, tz), chrome_m,
        verts=6, rot=(HALF_PI, 0.0, 0.0))
    box("tap_valve_body", (0.052, 0.058, 0.056), (0.0, drum_r + 0.115, tz), metal_m)
    # Drain spout angled down
    cyl("tap_spout", 0.018, 0.085, (0.0, drum_r + 0.155, tz - 0.030), chrome_m,
        verts=6, rot=(0.45, 0.0, 0.0))
    # Stem + red T-handle on top of the valve
    box("tap_stem", (0.018, 0.018, 0.046), (0.0, drum_r + 0.115, tz + 0.042), chrome_m)
    box("tap_handle", (0.105, 0.022, 0.020), (0.0, drum_r + 0.115, tz + 0.068), red_m)

    # --- 4 wood/steel supports holding the large cone funnel ---
    for sx in (-1, 1):
        for sy in (-1, 1):
            p_bot = (sx * 0.37, sy * 0.37, 0.125)
            p_top = (sx * 0.35, sy * 0.35, 1.33)
            strut(f"support_post_{sx}_{sy}", p_bot, p_top, 0.048, 0.048, wood_d)
            # Metal bracket solidly fixed to the funnel wall (no gap!)
            strut(f"funnel_bracket_{sx}_{sy}", (sx * 0.35, sy * 0.35, 1.32),
                  (sx * 0.19, sy * 0.19, 1.25), 0.036, 0.028, drum_d)
    # Horizontal crossbars halfway up between the 4 supports
    for sy in (-1, 1):
        box(f"frame_tie_x_{sy}", (0.74, 0.036, 0.042), (0.0, sy * 0.358, 0.94), wood)
    for sx in (-1, 1):
        box(f"frame_tie_y_{sx}", (0.036, 0.70, 0.042), (sx * 0.358, 0.0, 0.94), wood)

    # --- Large hollow metal cone funnel (z = 1.01 .. 1.46, diameter ~0.96 m <= 1.05 m) ---
    cyl("funnel_neck", 0.095, 0.08, (0.0, 0.0, 1.045), drum_d, verts=10)
    hollow_cone("funnel_cone", 0.0, 0.0, 1.075, 1.435,
                0.080, 0.100, 0.450, 0.478, metal_m, verts=10)
    ring_z("funnel_rim", 0.0, 0.0, 1.430, 1.462, 0.448, 0.486, drum_d, verts=10)
    # Filter screen / grid clearly visible in the center of the funnel
    cyl("screen_hole", 0.195, 0.016, (0.0, 0.0, 1.195), inner_m, verts=8)
    for off in (-0.08, 0.0, 0.08):
        box(f"screen_bar_x_{off:.2f}", (0.35, 0.014, 0.014), (0.0, off, 1.208), chrome_m)
        box(f"screen_bar_y_{off:.2f}", (0.014, 0.35, 0.014), (off, 0.0, 1.208), chrome_m)

    finish_module("base_collector")

    # Each third extends the column and raises the surface to the funnel wall.
    for i, z in enumerate((1.245, 1.325, 1.405)):
        h = 0.67 / 3
        cyl("column", 0.022, h, (gx, 0, 0.24 + (i + 0.5) * h), water_m, verts=8)
        radius = 0.080 + (z - 1.075) * 0.370 / 0.360
        cyl("surface", radius, 0.006, (0, 0, z), water_m, verts=10)
        finish_module(f"level_{i + 1:02d}_water")

    cyl("carbon", 0.148, 0.096, (0, 0, 1.07), inner_m)
    for z in (1.035, 1.105):
        cyl("collar", 0.156, 0.018, (0, 0, z), chrome_m)
    box("label", (0.084, 0.014, 0.042), (0, 0.144, 1.07), red_m)
    finish_module("upgrade_filter_carbon")
    export_glb("water_collector")


def gpu_rig():
    """Open-frame crypto mining rig with 3 rows x 3 GPUs (+Y = fans)."""
    reset_scene()
    frame_m = mat("frame", "metal_dark", rough=0.62, metal=0.50)
    metal_m = mat("metal", "metal", rough=0.55, metal=0.50)
    chrome_m = mat("chrome", "chrome_worn", rough=0.40, metal=0.72)
    gpu_m = mat("gpu", "black_matte", rough=0.65, metal=0.15)
    shroud_m = mat("shroud", "asphalt", rough=0.68, metal=0.20)
    fan_m = mat("fan", "concrete_dark", rough=0.65, metal=0.15)
    pcb_m = mat("pcb", "green_cross", rough=0.72)
    led_g = mat("led_g", "green_cross", rough=0.30)
    led_a = mat("led_a", "amber", rough=0.30)
    red_m = mat("red", "red_cross", rough=0.55)
    tire_m = mat("tire", "tire", rough=0.92)
    cable_m = mat("cable", "black_matte", rough=0.88)

    # --- Open frame made of metal profiles (0.80 x 0.56 x 1.45 m) ---
    # 4 corner posts resting exactly on z = 0.000
    px, py = 0.365, 0.245
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"post_{sx}_{sy}", (0.048, 0.048, 1.450), (sx * px, sy * py, 0.725), frame_m)

    # Top frame fitted strictly between the 4 posts (no overlapping faces!)
    for sy in (-1, 1):
        box(f"rail_top_x_{sy}", (px * 2.0 - 0.048, 0.036, 0.034), (0.0, sy * py, 1.433), frame_m)
    for sx in (-1, 1):
        box(f"rail_top_y_{sx}", (0.036, py * 2.0 - 0.048, 0.034), (sx * px, 0.0, 1.433), frame_m)
        box(f"gusset_t_{sx}", (0.095, 0.014, 0.085),
            (sx * (px - 0.035), py + 0.028, 1.390), metal_m)

    # Diagonal braces on the sides (-X, +X) and back (-Y)
    for sx in (-1, 1):
        strut(f"diag_side_lo_{sx}", (sx * px, -py + 0.02, 0.07), (sx * px, py - 0.02, 0.70),
              0.020, 0.020, metal_m)
        strut(f"diag_side_hi_{sx}", (sx * px, py - 0.02, 0.70), (sx * px, -py + 0.02, 1.41),
              0.020, 0.020, metal_m)
    strut("diag_back_a", (-px + 0.02, -py, 0.07), (px - 0.02, -py, 1.41), 0.020, 0.020, metal_m)
    strut("diag_back_b", (px - 0.02, -py, 0.07), (-px + 0.02, -py, 1.41), 0.020, 0.020, metal_m)

    # --- Base (z = 0.055): tray + PSU + controller motherboard ---
    box("base_tray", (0.75, 0.50, 0.032), (0.0, 0.0, 0.068), metal_m)
    # Power supply (PSU) on the left
    box("psu_body", (0.24, 0.34, 0.165), (-0.18, 0.0, 0.166), gpu_m)
    box("psu_grille", (0.14, 0.014, 0.115), (-0.21, 0.174, 0.166), fan_m)
    box("psu_switch", (0.028, 0.018, 0.040), (-0.095, 0.174, 0.186), red_m)
    # Controller board (motherboard) on the right
    box("mobo_pcb", (0.31, 0.34, 0.018), (0.15, 0.0, 0.093), pcb_m)
    box("mobo_heatsink", (0.095, 0.095, 0.055), (0.12, 0.02, 0.129), chrome_m)
    box("mobo_ram", (0.036, 0.15, 0.048), (0.24, 0.02, 0.126), gpu_m)

    # --- 3 shelves with 3 vertical GPUs side by side (9 GPUs total) ---
    # Each GPU has 2 fans facing +Y, a heatsink and green/amber LEDs!
    # Seen from +Y, the left side corresponds to +X.
    gpu_xs = (0.225, 0.0, -0.225)
    shelves = (0.34, 0.70, 1.06)
    for row_idx, sz in enumerate(shelves):
        # Metal shelf + continuous PCB connector strip
        box(f"shelf_plate_{row_idx}", (0.75, 0.48, 0.028), (0.0, 0.0, sz), metal_m)
        box(f"riser_strip_{row_idx}", (0.62, 0.14, 0.022), (0.0, -0.02, sz + 0.025), pcb_m)

        for gx in gpu_xs:
            box("socket", (0.160, 0.048, 0.022), (gx, 0, sz + 0.047), gpu_m)
            box("contacts", (0.136, 0.012, 0.006), (gx, 0, sz + 0.058), led_a)

    # --- Cable trays / harnesses running up the sides and back ---
    box("cable_trunk_l", (0.036, 0.052, 1.12), (-px + 0.040, -0.18, 0.72), cable_m)
    box("cable_trunk_r", (0.028, 0.044, 1.05), ( px - 0.038, -0.18, 0.68), cable_m)
    strut("psu_harness_l", (-0.22, -0.16, 0.22), (-px + 0.04, -0.18, 0.36), 0.026, 0.026, cable_m)
    strut("psu_harness_a", (-0.14, -0.16, 0.22), (-0.08, -0.20, 0.36), 0.020, 0.020, led_a)
    for row_idx, sz in enumerate(shelves):
        box(f"back_harness_{row_idx}", (0.68, 0.028, 0.024), (0.0, -0.19, sz + 0.20),
            led_a if row_idx == 1 else cable_m)

    copper = mat("cobre", "metal_rust", 0.42, 0.55)
    for s in (-1, 1):
        for z in (0.09, 1.4):
            cyl("bolt", 0.014, 0.014, (s * px, 0.285 if z > 1 else 0.27, z), chrome_m, 6, (HALF_PI, 0, 0))
        box("ram", (0.012, 0.16, 0.065), (0.24 + s * 0.029, 0.02, 0.133), pcb_m)
        for i in range(2):
            box("cpu_fin", (0.008, 0.096, 0.025), (0.12 + s * (0.012 + i * 0.021), 0.02, 0.165), metal_m)
    for i in range(5):
        box("grille", (0.142, 0.01, 0.009), (-0.21, 0.185, 0.126 + 0.02 * i), gpu_m)
    box("switch", (0.29, 0.075, 0.065), (0.15, 0.145, 0.134), frame_m)
    for i in range(3):
        x = 0.055 + i * 0.09
        box("rj45", (0.042, 0.022, 0.028), (x, 0.188, 0.137), chrome_m)
        limb_chain(
            "ethernet",
            [((x, 0.2, 0.137), 0.007), ((x, 0.22, 0.21 + i * 0.015), 0.007), ((0.32, 0.15, 0.25), 0.007)],
            pcb_m,
            verts=3,
        )
    box("display", (0.21, 0.04, 0.074), (0, 0.27, 1.43), gpu_m)
    for i, length in enumerate((0.11, 0.16, 0.07)):
        box(
            "meter",
            (length, 0.006, 0.009),
            (0.08 - length / 2, 0.292, 1.412 + i * 0.018),
            led_a if i == 2 else led_g,
        )
    for i, m in enumerate((red_m, led_a, cable_m)):
        x = -0.35 - i * 0.014
        limb_chain(
            "pcie",
            [
                ((-0.29, 0.06, 0.18), 0.009),
                ((x, 0.08, 0.23), 0.009),
                ((x, 0.08, 1.34), 0.009),
                ((x, -0.19, 1.26), 0.009),
            ],
            m,
            verts=3,
        )
    for z in shelves:
        strut("branch", (-0.35, 0.08, z + 0.2), (-0.32, -0.19, z + 0.2), 0.019, 0.02, cable_m)

    def rotor(x, y, z, r, side):
        # The shroud closes the back of the fans.
        make_mesh(
            "intake",
            [(x + r * math.cos(i * math.pi / 4), y, z + r * math.sin(i * math.pi / 4)) for i in range(8)],
            [tuple(range(8))],
            gpu_m,
        )
        for i in range(6):
            a = i * math.pi / 3
            make_mesh(
                "blade",
                [
                    (x + r * d * math.cos(a + b), y + side * 0.005, z + r * d * math.sin(a + b))
                    for d, b in ((0.12, 0), (0.85, 0.18), (0.94, 0.78), (0.32, 0.54))
                ],
                [(0, 1, 2, 3)],
                metal_m,
            )
        cyl("hub", r * 0.25, 0.014, (x, y + side * 0.005, z), chrome_m, 5, (HALF_PI, 0, 0))

    finish_module("base_rack")
    for row, sz in enumerate(shelves):
        for col, x in enumerate(gpu_xs):
            z = sz + 0.18
            profile_y(
                "shroud",
                [
                    (x + dx, z + dz)
                    for dx, dz in (
                        (-0.086, -0.097),
                        (-0.064, -0.117),
                        (0.086, -0.117),
                        (0.086, 0.098),
                        (0.065, 0.117),
                        (-0.086, 0.117),
                    )
                ],
                0.075,
                0.067,
                shroud_m,
            )
            box("backplate", (0.17, 0.015, 0.226), (x, -0.103, z), metal_m)
            for i in range(4):
                box("fin", (0.18, 0.134, 0.032), (x, -0.033, z - 0.084 + i * 0.056), chrome_m)
            limb_chain(
                "heatpipe",
                [((x + 0.09, y, z + dz), 0.009) for y, dz in
                 ((-0.04, -0.084), (0.035, -0.107), (0.035, 0.107), (-0.04, 0.084))],
                copper, verts=4,
            )
            box("edge", (0.13, 0.018, 0.032), (x, 0, sz + 0.065), led_a)
            box("8pin", (0.052, 0.105, 0.034), (x, -0.143, z + 0.02), gpu_m)
            for dz in (-0.055, 0.055):
                rotor(x, 0.109, z + dz, 0.052, 1)
            led_chip_y("led", x - 0.065, 0.108, z, 0.013, 0.012, 0.052, led_a if row == col else led_g)
            finish_module(f"slot_gpu_{row * 3 + col + 1:02d}")

    box("fan_rail", (0.70, 0.032, 0.19), (0, -0.214, 1.31), shroud_m)
    for x in gpu_xs:
        rotor(x, -0.235, 1.31, 0.092, -1)
        for a in (-0.7, 0.7):
            rbox("guard", (0.21, 0.009, 0.009), (x, -0.25, 1.31), metal_m, rot=(0, a, 0))
        strut("wire", (x, -0.235, 1.22), (x + 0.07, -0.19, 1.26), 0.012, 0.012, cable_m)
    finish_module("upgrade_cooling_fans")
    export_glb("gpu_rig")


def workbench():
    """Crafting workbench with a full shelf, vise, toolbox, pegboard and lamp."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.88)
    wood_d = mat("wood_dark", "wood_dark", rough=0.92)
    wood_l = mat("wood_light", "wood_light", rough=0.86)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.92)
    metal_m = mat("metal", "metal", rough=0.58, metal=0.50)
    dark_m = mat("metal_dark", "metal_dark", rough=0.65, metal=0.45)
    chrome_m = mat("chrome", "chrome_worn", rough=0.40, metal=0.72)
    red_m = mat("red", "barn_red", rough=0.75, metal=0.20)
    rust_m = mat("rust", "rust_dark", rough=0.88, metal=0.25)
    moss_m = mat("moss", "moss", rough=0.85, metal=0.15)
    blue_m = mat("blue", "sign_blue", rough=0.78, metal=0.15)
    yellow_m = mat("yellow", "yellow_faded", rough=0.78, metal=0.12)
    amber_m = mat("amber", "amber", rough=0.38)
    glass_m = mat("glass", "glass_lit", rough=0.22)
    white_m = mat("white", "white_off", rough=0.35)

    # --- Sturdy wooden frame (2.00 x 0.80 x 1.62 m) ---
    # 4 legs with metal feet resting exactly on z = 0.000
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * 0.89, sy * 0.31
            box(f"foot_shoe_{sx}_{sy}", (0.104, 0.104, 0.045), (lx, ly, 0.0225), dark_m)
            box(f"leg_{sx}_{sy}", (0.095, 0.095, 0.835), (lx, ly, 0.4625), wood_d)

    # Top apron under the tabletop (z = 0.81) + lower rails (z = 0.25)
    for sy in (-1, 1):
        box(f"apron_x_{sy}", (1.69, 0.045, 0.095), (0.0, sy * 0.31, 0.825), wood_d)
        box(f"rail_low_x_{sy}", (1.69, 0.055, 0.065), (0.0, sy * 0.31, 0.25), wood_d)
    for sx in (-1, 1):
        box(f"apron_y_{sx}", (0.045, 0.53, 0.095), (sx * 0.89, 0.0, 0.825), wood_d)
        box(f"rail_low_y_{sx}", (0.055, 0.53, 0.065), (sx * 0.89, 0.0, 0.25), wood_d)
        # Short diagonal side brace
        strut(f"side_brace_{sx}", (sx * 0.89, -0.28, 0.28), (sx * 0.89, 0.28, 0.78),
              0.040, 0.045, wood_w)

    # --- Lower slatted shelf with ammo/parts box and cans ---
    for i, sy in enumerate((-0.21, -0.07, 0.07, 0.21)):
        box(f"shelf_plank_{i}", (1.76, 0.125, 0.032), (0.0, sy, 0.295),
            wood if i % 2 == 0 else wood_w)
    finish_module("base_frame")

    # Parts / ammo box on the left of the shelf
    box("ammo_crate", (0.44, 0.26, 0.22), (-0.48, 0.02, 0.42), moss_m)
    box("ammo_lid", (0.46, 0.28, 0.045), (-0.48, 0.02, 0.54), dark_m)
    box("ammo_clasp", (0.065, 0.024, 0.065), (-0.48, 0.165, 0.51), chrome_m)
    # Small wooden box in the center
    box("parts_box", (0.28, 0.22, 0.15), (0.02, -0.02, 0.386), wood_l)
    # 3 cans arranged on the right of the shelf
    cyl("can_a", 0.068, 0.175, (0.44, 0.06, 0.398), rust_m, verts=6)
    cyl("can_b", 0.064, 0.165, (0.59, 0.09, 0.393), blue_m, verts=6)
    cyl("can_c", 0.072, 0.190, (0.53, -0.09, 0.406), yellow_m, verts=6)

    finish_module("upgrade_01_stock")

    # --- Thick tabletop of 4 wooden planks (2.00 x 0.80 m, z = 0.875 .. 0.945) ---
    top_ys = (-0.30, -0.10, 0.10, 0.30)
    top_mats = (wood, wood_l, wood_w, wood_l)
    for i, (ty, tm) in enumerate(zip(top_ys, top_mats)):
        box(f"top_plank_{i}", (2.00, 0.192, 0.070), (0.0, ty, 0.910), tm)
    # Metal front edge trim strip
    box("top_edge_strip", (2.00, 0.016, 0.058), (0.0, 0.402, 0.910), dark_m)

    finish_module("base_top")

    # --- Cast-iron bench vise on the front left ---
    vx, vy, vz = -0.66, 0.22, 0.945
    cyl("vise_base", 0.115, 0.024, (vx, vy - 0.03, vz + 0.012), dark_m, verts=8)
    box("vise_body_fix", (0.14, 0.19, 0.135), (vx, vy - 0.05, vz + 0.090), blue_m)
    box("vise_anvil", (0.11, 0.08, 0.026), (vx, vy - 0.11, vz + 0.165), chrome_m)
    box("vise_slide", (0.075, 0.24, 0.068), (vx, vy + 0.06, vz + 0.075), dark_m)
    box("vise_jaw_back", (0.18, 0.042, 0.105), (vx, vy + 0.035, vz + 0.140), blue_m)
    box("vise_jaw_front", (0.18, 0.042, 0.105), (vx, vy + 0.135, vz + 0.140), blue_m)
    # Steel jaws
    box("vise_plate_b", (0.175, 0.014, 0.048), (vx, vy + 0.060, vz + 0.162), chrome_m)
    box("vise_plate_f", (0.175, 0.014, 0.048), (vx, vy + 0.110, vz + 0.162), chrome_m)
    # Screw + cross handle
    cyl("vise_screw", 0.020, 0.075, (vx, vy + 0.178, vz + 0.090), chrome_m,
        verts=6, rot=(HALF_PI, 0.0, 0.0))
    rbox("vise_handle", (0.24, 0.018, 0.018), (vx, vy + 0.205, vz + 0.090),
         chrome_m, rot=(0.0, 0.35, 0.0))

    finish_module("upgrade_01_vise")

    # --- Dark red/rusty metal toolbox on the right ---
    tx, ty, tz = 0.60, -0.02, 0.945
    box("toolbox_body", (0.50, 0.26, 0.20), (tx, ty, tz + 0.10), red_m)
    box("toolbox_drawer", (0.44, 0.018, 0.068), (tx, ty + 0.134, tz + 0.065), rust_m)
    box("toolbox_pull", (0.12, 0.022, 0.018), (tx, ty + 0.148, tz + 0.065), chrome_m)
    taper_box("toolbox_lid", (0.51, 0.27), (0.43, 0.18), 0.062, (tx, ty, tz + 0.20), rust_m)
    for ox in (-0.15, 0.15):
        box(f"toolbox_latch_{ox:.2f}", (0.042, 0.022, 0.052),
            (tx + ox, ty + 0.135, tz + 0.195), chrome_m)
    # Top handle of the toolbox
    for ox in (-0.11, 0.11):
        box(f"tb_handle_post_{ox:.2f}", (0.018, 0.018, 0.045),
            (tx + ox, ty, tz + 0.282), dark_m)
    box("tb_handle_bar", (0.24, 0.024, 0.022), (tx, ty, tz + 0.305), dark_m)

    finish_module("upgrade_03_toolbox")

    # --- Perforated back panel (pegboard) with shelf and tools ---
    by = -0.355
    for sx in (-0.94, 0.94):
        # Ends exactly under the bottom face of the top rail (no overlapping faces!)
        box(f"peg_post_{sx:.2f}", (0.065, 0.065, 0.5725), (sx, by, 1.23125), wood_d)
    box("peg_top_rail", (1.95, 0.065, 0.055), (0.0, by, 1.545), wood_d)
    box("peg_board", (1.84, 0.032, 0.56), (0.0, by, 1.245), wood_w)
    # Simulated holes with two triangles per point.
    for ix in range(-8, 9):
        for iz in range(-2, 3):
            points = [(ix * 0.10 + dx, by + 0.017, 1.245 + iz * 0.10 + dz)
                      for dx, dz in ((-0.009, 0), (0, 0.009), (0.009, 0), (0, -0.009))]
            make_mesh("peg_hole", points, [(0, 1, 2, 3)], mat_ref=dark_m)
    finish_module("upgrade_02_board")

    # Subtle inner frame + small jar shelf
    box("peg_shelf", (0.46, 0.13, 0.026), (-0.58, by + 0.075, 1.32), wood)
    for i, (jx, jm, jh) in enumerate(((-0.71, glass_m, 0.11), (-0.58, amber_m, 0.13), (-0.45, glass_m, 0.095))):
        cyl(f"jar_{i}", 0.036, jh, (jx, by + 0.08, 1.333 + jh * 0.5), jm, verts=6)
        box(f"jar_cap_{i}", (0.056, 0.056, 0.020), (jx, by + 0.08, 1.333 + jh + 0.01), dark_m)

    finish_module("upgrade_03_shelf")

    # Low-poly tools hanging on the +Y face of the pegboard (y = by + 0.032)
    fy = by + 0.032
    # 1. Hammer (x = -0.14)
    box("hammer_handle", (0.026, 0.022, 0.28), (-0.14, fy, 1.25), wood_l)
    box("hammer_head", (0.115, 0.034, 0.044), (-0.13, fy + 0.004, 1.39), dark_m)
    # 2. Wrench (x = +0.08)
    box("wrench_shaft", (0.026, 0.014, 0.24), (0.08, fy, 1.26), chrome_m)
    box("wrench_head_a", (0.072, 0.016, 0.048), (0.08, fy, 1.39), chrome_m)
    box("wrench_gap", (0.028, 0.020, 0.034), (0.08, fy, 1.402), dark_m)
    # 3. Screwdriver (x = +0.24)
    box("driver_grip", (0.032, 0.026, 0.10), (0.24, fy, 1.36), red_m)
    box("driver_shaft", (0.012, 0.012, 0.16), (0.24, fy, 1.23), chrome_m)
    # 4. Handsaw (x = +0.58)
    saw_pts = [
        (0.42, 1.36),
        (0.76, 1.32),
        (0.76, 1.26),
        (0.42, 1.22),
    ]
    profile_y("saw_blade", saw_pts, 0.012, y_center=fy, mat_ref=metal_m)
    box("saw_handle", (0.095, 0.026, 0.155), (0.39, fy + 0.004, 1.29), wood)

    finish_module("upgrade_02_tools")

    # --- Small jointed arm lamp clamped at the top left back ---
    box("lamp_clamp", (0.065, 0.085, 0.060), (-0.82, by, 1.565), dark_m)
    strut("lamp_arm_lo", (-0.82, by, 1.58), (-0.70, by + 0.20, 1.62), 0.022, 0.022, metal_m)
    cyl("lamp_joint", 0.022, 0.036, (-0.70, by + 0.20, 1.62), chrome_m,
        verts=6, rot=(0.0, HALF_PI, 0.0))
    strut("lamp_arm_hi", (-0.70, by + 0.20, 1.62), (-0.54, by + 0.42, 1.54), 0.020, 0.020, metal_m)
    # Cone lampshade pointing at the tabletop
    cone("lamp_shade", 0.095, 0.032, 0.11, (-0.50, by + 0.46, 1.49), dark_m,
         verts=8, rot=(-0.38, 0.25, 0.0))
    cyl("lamp_bulb", 0.036, 0.022, (-0.49, by + 0.48, 1.45), white_m,
        verts=6, rot=(-0.38, 0.25, 0.0))

    finish_module("upgrade_03_lamp")

    export_glb("workbench")


def garden_plot():
    """Raised plank bed, soil with 3 ridges, rosette plants, stakes and tools."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.92)
    wood_d = mat("wood_dark", "wood_dark", rough=0.94)
    wood_l = mat("wood_light", "wood_light", rough=0.90)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.95)
    dark_m = mat("metal_dark", "metal_dark", rough=0.70, metal=0.45)
    metal_m = mat("metal", "metal", rough=0.58, metal=0.50)
    chrome_m = mat("chrome", "chrome_worn", rough=0.45, metal=0.68)
    soil_m = mat("soil", "soil", rough=0.98)
    soil_d = mat("soil_dark", "wood_dark", rough=0.98)
    plant_a = mat("plant_a", "plant", rough=0.88)
    plant_b = mat("plant_b", "moss", rough=0.90)
    plant_c = mat("plant_c", "green_cross", rough=0.86)
    fruit_m = mat("fruit", "red_cross", rough=0.65)
    tarp_m = mat("tarp", "tarp", rough=0.92)

    # --- Raised box of horizontal planks + corner stakes (1.98 x 1.18 m) ---
    # 4 corner stakes + 2 middle ones (resting exactly on z = 0.000)
    for sx in (-0.94, 0.0, 0.94):
        for sy in (-0.54, 0.54):
            w_p = 0.095 if sx != 0.0 else 0.075
            box(f"stake_{sx:.2f}_{sy:.2f}", (w_p, w_p, 0.355), (sx, sy, 0.1775), wood_d)

    # 2 wide rows of horizontal boards around the plot (z = 0.000 .. 0.324)
    for ri, (rz, rm) in enumerate(zip((0.080, 0.244), (wood_w, wood))):
        for sy in (-0.54, 0.54):
            box(f"board_x_{ri}_{sy:.2f}", (1.94, 0.045, 0.156), (0.0, sy, rz), rm)
        for sx in (-0.94, 0.94):
            box(f"board_y_{ri}_{sx:.2f}", (0.045, 1.08, 0.156), (sx, 0.0, rz), rm)

    # Flat top cap rail on all 4 sides (z = 0.325 .. 0.358)
    for sy in (-0.54, 0.54):
        box(f"cap_x_{sy:.2f}", (1.99, 0.115, 0.032), (0.0, sy, 0.342), wood_l)
    for sx in (-0.94, 0.94):
        box(f"cap_y_{sx:.2f}", (0.115, 0.97, 0.032), (sx, 0.0, 0.342), wood_w)

    # --- Dark soil with 3 raised ridges / furrows along X ---
    # Wavy YZ profile (3 crests at y = -0.32, 0.0, +0.32; valleys at +-0.16 and edges)
    soil_pts = [
        (-0.50, 0.02),
        ( 0.50, 0.02),
        ( 0.50, 0.225),
        ( 0.41, 0.292),
        ( 0.25, 0.295),
        ( 0.16, 0.225),
        ( 0.08, 0.298),
        (-0.08, 0.298),
        (-0.16, 0.225),
        (-0.25, 0.295),
        (-0.41, 0.292),
        (-0.50, 0.225),
    ]
    profile_x("soil_ridges", soil_pts, 1.84, x_center=0.0, mat_ref=soil_m)

    finish_module("base_plot")

    # Layers stack on the same stem without duplicating leaves or faces.
    plants = [(-0.62, 0.33), (-0.08, 0.33), (0.52, 0.33),
              (-0.56, 0.0), (0.02, 0.0), (0.58, 0.0),
              (-0.48, -0.33), (0.08, -0.33), (0.62, -0.33)]
    for i, (x, y) in enumerate(plants):
        for j in range(3):
            leaf_blade("sprout", (x, y, 0.292), i + j * math.tau / 3, 0.72, 0.11, 0.055, 0.35, plant_c)
    finish_module("stage_01_sprouts")

    for i, (x, y) in enumerate(plants):
        box("stem", (0.026, 0.026, 0.115), (x, y, 0.345), plant_b)
        for j in range(5):
            leaf_blade("rosette", (x, y, 0.335), i + j * math.tau / 5,
                       0.60, 0.19, 0.095, 0.45, plant_b if i % 2 else plant_a)

    # --- 2 thin support stakes tied to the mature plants ---
    for i, (sx, sy) in enumerate(((-0.46, -0.36), (0.02, -0.05))):
        box(f"support_rod_{i}", (0.024, 0.024, 0.42), (sx, sy, 0.44), wood_l)
        box(f"tie_{i}", (0.068, 0.048, 0.016), (sx - 0.02, sy + 0.02, 0.44), tarp_m, rot_z=0.3)

    finish_module("stage_02_supports")

    for i, (x, y) in enumerate(plants):
        box("crown", (0.022, 0.022, 0.12), (x, y, 0.46), plant_b)
        for j in range(5):
            leaf_blade("leaf", (x, y, 0.42), i + 0.6 + j * math.tau / 5,
                       0.84, 0.23, 0.115, 0.38, plant_a if j % 2 else plant_c)
        for dx in (-0.032, 0.032):
            box("fruit", (0.056, 0.056, 0.060), (x + dx, y, 0.52 + dx), fruit_m, rot_z=i)
    finish_module("stage_03_harvest")

    # --- Small metal watering can resting on the back left corner ---
    wx, wy, wz = -0.78, -0.36, 0.295
    cyl("can_body", 0.085, 0.17, (wx, wy, wz + 0.085), metal_m, verts=6)
    strut("can_spout", (wx + 0.06, wy + 0.04, wz + 0.045),
          (wx + 0.20, wy + 0.13, wz + 0.175), 0.022, 0.022, metal_m)
    cone("can_rose", 0.016, 0.036, 0.035, (wx + 0.215, wy + 0.14, wz + 0.188),
         chrome_m, verts=6, rot=(-0.7, 0.0, -0.6))
    strut("can_handle_a", (wx - 0.07, wy - 0.03, wz + 0.14),
          (wx - 0.13, wy - 0.06, wz + 0.10), 0.016, 0.016, dark_m)
    strut("can_handle_b", (wx - 0.13, wy - 0.06, wz + 0.10),
          (wx - 0.07, wy - 0.03, wz + 0.04), 0.016, 0.016, dark_m)

    # --- Small garden trowel resting on the front right edge ---
    tx, ty, tz = 0.66, 0.54, 0.365
    box("trowel_grip", (0.12, 0.028, 0.026), (tx - 0.07, ty, tz + 0.008), wood_l, rot_z=0.22)
    taper_box("trowel_blade", (0.12, 0.068), (0.08, 0.032), 0.014,
              (tx + 0.055, ty + 0.025, tz), chrome_m, rot=(0.0, 0.0, 0.22))

    finish_module("base_tools")

    export_glb("garden_plot")


def radio():
    """Tactical transceiver / black market radio (+Y = recessed front panel)."""
    reset_scene()
    body_m = mat("body", "black_matte", rough=0.72, metal=0.25)
    dark_m = mat("dark", "metal_dark", rough=0.62, metal=0.45)
    metal_m = mat("metal", "metal", rough=0.52, metal=0.55)
    chrome_m = mat("chrome", "chrome_worn", rough=0.35, metal=0.78)
    dial_m = mat("dial", "glass_lit", rough=0.25)
    white_m = mat("white", "white_off", rough=0.45)
    amber_m = mat("amber", "amber", rough=0.40)
    red_m = mat("red", "red_cross", rough=0.55)
    green_m = mat("green", "green_cross", rough=0.35)
    tire_m = mat("tire", "tire", rough=0.92)

    # --- 4 rubber feet resting exactly on z = 0.000 ---
    for sx in (-0.17, 0.17):
        for sy in (-0.095, 0.095):
            box(f"foot_{sx:.2f}_{sy:.2f}", (0.040, 0.040, 0.020), (sx, sy, 0.010), tire_m)

    # --- Sturdy metal case (0.42 x 0.24 x 0.215 m, z = 0.020 .. 0.235) ---
    box("chassis", (0.42, 0.23, 0.215), (0.0, -0.010, 0.1275), body_m)
    # Raised front frame (+Y) fitted with no coplanar overlap
    box("bezel_top", (0.430, 0.032, 0.024), (0.0, 0.112, 0.226), dark_m)
    box("bezel_bot", (0.430, 0.032, 0.024), (0.0, 0.112, 0.029), dark_m)
    for sx in (-0.203, 0.203):
        box(f"bezel_side_{sx:.2f}", (0.024, 0.032, 0.173), (sx, 0.112, 0.1275), dark_m)
    # Vent slots on top
    for vx in (-0.10, -0.04, 0.02):
        box(f"top_vent_{vx:.2f}", (0.022, 0.10, 0.008), (vx, -0.04, 0.238), dark_m)

    # --- Front side guard bars/handles (no coplanar faces!) + top handle ---
    for sx in (-1, 1):
        gx = sx * 0.198
        box(f"guard_top_{sx}", (0.020, 0.020, 0.018), (gx, 0.138, 0.205), metal_m)
        box(f"guard_bot_{sx}", (0.020, 0.020, 0.018), (gx, 0.138, 0.050), metal_m)
        box(f"guard_bar_{sx}", (0.022, 0.020, 0.176), (gx, 0.158, 0.1275), metal_m)
    # Top carry handle (posts end under handle_top, no overlapping faces)
    for sx in (-0.12, 0.12):
        box(f"handle_post_{sx:.2f}", (0.024, 0.026, 0.042), (sx, 0.0, 0.256), dark_m)
    box("handle_top", (0.264, 0.028, 0.022), (0.0, 0.0, 0.288), metal_m)
    box("handle_grip", (0.14, 0.036, 0.030), (0.0, 0.0, 0.288), tire_m)

    # --- Recessed front panel (+Y at y = 0.108) ---
    py = 0.108
    box("front_plate", (0.382, 0.014, 0.176), (0.0, py, 0.1275), dark_m)

    # Lit frequency display + scale + needle (top left)
    box("dial_frame", (0.185, 0.016, 0.068), (-0.082, py + 0.010, 0.168), body_m)
    box("dial_glass", (0.168, 0.010, 0.052), (-0.082, py + 0.016, 0.168), dial_m)
    box("dial_scale", (0.152, 0.006, 0.012), (-0.082, py + 0.021, 0.168), white_m)
    box("dial_needle", (0.008, 0.008, 0.044), (-0.055, py + 0.023, 0.168), amber_m)
    cyl("signal_led", 0.009, 0.012, (-0.160, py + 0.014, 0.112),
        green_m, verts=6, rot=(HALF_PI, 0.0, 0.0))

    # Speaker grille with slots (right)
    box("spk_recess", (0.142, 0.012, 0.142), (0.105, py + 0.008, 0.127), body_m)
    for sz in (0.080, 0.112, 0.144, 0.176):
        box(f"spk_slat_{sz:.3f}", (0.132, 0.010, 0.013), (0.105, py + 0.015, sz), metal_m)

    # 3 distinct rotary knobs + 2 toggle switches (bottom left)
    fan_disc_y("knob_tune", -0.020, py + 0.020, 0.084, 0.028, 0.024, chrome_m, verts=8)
    fan_disc_y("knob_tune_cap", -0.020, py + 0.032, 0.084, 0.018, 0.008, body_m, verts=6)
    for i, kx in enumerate((-0.148, -0.090)):
        fan_disc_y(f"knob_{i}", kx, py + 0.018, 0.078, 0.018, 0.020, metal_m, verts=6)
        box(f"knob_mark_{i}", (0.005, 0.006, 0.014), (kx, py + 0.029, 0.084), white_m)
    for i, sx in enumerate((-0.125, -0.088)):
        rbox(f"tog_lever_{i}", (0.009, 0.024, 0.009), (sx, py + 0.018, 0.116),
             red_m if i == 0 else chrome_m, rot=(0.45 if i == 0 else -0.35, 0.0, 0.0))

    # --- Handheld microphone (handset) clipped on the -X side + short cord ---
    box("mic_clip", (0.018, 0.044, 0.055), (-0.218, 0.015, 0.135), metal_m)
    box("mic_body", (0.038, 0.068, 0.115), (-0.242, 0.015, 0.135), body_m)
    box("mic_grille", (0.010, 0.052, 0.058), (-0.262, 0.015, 0.152), metal_m)
    box("mic_ptt", (0.014, 0.016, 0.042), (-0.242, 0.054, 0.135), red_m)
    # Microphone cord to the front panel
    limb_chain(
        "mic_cord",
        [
            ((-0.242, 0.015, 0.078), 0.010),
            ((-0.235, 0.065, 0.042), 0.010),
            ((-0.195, 0.115, 0.055), 0.009),
            ((-0.170, 0.112, 0.078), 0.009),
        ],
        tire_m, verts=5, embed=0.01,
    )

    # --- Long telescopic antenna with spring/coil at the base (height ~1.14 m) ---
    ax, ay = 0.155, -0.055
    cyl("ant_mount", 0.024, 0.030, (ax, ay, 0.250), dark_m, verts=6)
    for i in range(2):
        cyl(f"ant_coil_{i}", 0.020, 0.014, (ax, ay, 0.275 + i * 0.020), chrome_m, verts=6)
    limb_chain(
        "antenna",
        [
            ((ax, ay, 0.305), 0.013),
            ((ax + 0.022, ay - 0.010, 0.72), 0.009),
            ((ax + 0.046, ay - 0.020, 1.13), 0.0055),
        ],
        chrome_m, verts=6, embed=0.02,
    )
    box("ant_tip", (0.018, 0.018, 0.018), (ax + 0.047, ay - 0.020, 1.138), body_m)

    export_glb("radio")


def safe():
    """Armored safe with front frame, recessed door, hinges, dial and wheel."""
    reset_scene()
    steel_d = mat("steel_dark", "metal_dark", rough=0.62, metal=0.52)
    steel_m = mat("steel", "metal", rough=0.55, metal=0.55)
    door_m = mat("door", "gutter", rough=0.58, metal=0.52)
    chrome_m = mat("chrome", "chrome_worn", rough=0.35, metal=0.78)
    white_m = mat("white", "white_off", rough=0.45)
    black_m = mat("black", "black_matte", rough=0.75)
    brass_m = mat("brass", "amber", rough=0.42, metal=0.72)
    tire_m = mat("tire", "tire", rough=0.90)

    # --- 4 short sturdy feet resting exactly on z = 0.000 ---
    for sx in (-0.27, 0.27):
        for sy in (-0.24, 0.24):
            box(f"foot_pad_{sx:.2f}_{sy:.2f}", (0.11, 0.11, 0.018), (sx, sy, 0.009), tire_m)
            box(f"foot_{sx:.2f}_{sy:.2f}", (0.10, 0.10, 0.034), (sx, sy, 0.035), steel_d)

    # --- Thick steel body (0.70 x 0.64 m, z = 0.052 .. 0.835) ---
    box("body", (0.70, 0.62, 0.775), (0.0, -0.02, 0.4395), steel_d)
    # Thick top crown/rim
    box("top_cap", (0.72, 0.65, 0.030), (0.0, -0.01, 0.835), steel_m)

    # Raised front frame / edge (+Y, y = +0.29 .. +0.34) around the recessed door
    box("frame_top", (0.71, 0.052, 0.068), (0.0, 0.314, 0.793), steel_m)
    box("frame_bot", (0.71, 0.052, 0.068), (0.0, 0.314, 0.086), steel_m)
    for sx in (-0.321, 0.321):
        box(f"frame_side_{sx:.2f}", (0.068, 0.052, 0.640), (sx, 0.314, 0.4395), steel_m)

    # --- Thick door slightly recessed (y = 0.295 .. 0.328) ---
    box("door_panel", (0.565, 0.042, 0.630), (0.0, 0.306, 0.4395), door_m)
    # Inner trim on the door
    box("door_inset_line", (0.50, 0.008, 0.565), (0.0, 0.329, 0.4395), steel_d)
    box("door_face", (0.47, 0.010, 0.535), (0.0, 0.332, 0.4395), door_m)

    # --- 2 heavy cylindrical hinges on the left ---
    for i, hz in enumerate((0.23, 0.64)):
        cyl(f"hinge_pin_{i}", 0.028, 0.125, (-0.292, 0.342, hz), steel_d, verts=8)
        cyl(f"hinge_cap_t_{i}", 0.032, 0.018, (-0.292, 0.342, hz + 0.068), chrome_m, verts=8)
        cyl(f"hinge_cap_b_{i}", 0.032, 0.018, (-0.292, 0.342, hz - 0.068), chrome_m, verts=8)
        box(f"hinge_strap_{i}", (0.065, 0.020, 0.052), (-0.260, 0.336, hz), steel_d)

    # --- Small brass plate at the top of the door ---
    box("brass_plate", (0.18, 0.010, 0.046), (0.0, 0.340, 0.665), brass_m)
    for rx in (-0.072, 0.072):
        cyl(f"brass_rivet_{rx:.2f}", 0.007, 0.012, (rx, 0.344, 0.665), chrome_m,
            verts=6, rot=(HALF_PI, 0.0, 0.0))

    # --- Combination dial with white/metal ring ---
    dx, dz = 0.00, 0.535
    cyl("dial_ring", 0.078, 0.018, (dx, 0.344, dz), white_m, verts=12, rot=(HALF_PI, 0.0, 0.0))
    cyl("dial_face", 0.060, 0.022, (dx, 0.348, dz), black_m, verts=10, rot=(HALF_PI, 0.0, 0.0))
    cyl("dial_knob", 0.034, 0.032, (dx, 0.362, dz), chrome_m, verts=8, rot=(HALF_PI, 0.0, 0.0))
    box("dial_index", (0.014, 0.014, 0.024), (dx, 0.348, dz + 0.074), brass_m)

    # --- Small key lock next to the dial ---
    cyl("key_bezel", 0.028, 0.016, (0.155, 0.343, 0.535), chrome_m,
        verts=8, rot=(HALF_PI, 0.0, 0.0))
    box("key_slot", (0.008, 0.010, 0.026), (0.155, 0.351, 0.535), black_m)

    # --- Sturdy 3-spoke wheel / handle ---
    hx, hy, hz = 0.00, 0.378, 0.315
    cyl("wheel_stem", 0.026, 0.046, (hx, 0.355, hz), steel_d, verts=8, rot=(HALF_PI, 0.0, 0.0))
    cyl("wheel_hub", 0.038, 0.028, (hx, hy, hz), chrome_m, verts=8, rot=(HALF_PI, 0.0, 0.0))
    for i in range(3):
        ang = math.pi * 0.5 + 2.0 * math.pi * i / 3.0
        ex = hx + math.cos(ang) * 0.125
        ez = hz + math.sin(ang) * 0.125
        strut(f"wheel_spoke_{i}", (hx, hy, hz), (ex, hy + 0.008, ez), 0.020, 0.020, chrome_m)
        cyl(f"wheel_tip_{i}", 0.019, 0.028, (ex, hy + 0.010, ez), black_m,
            verts=6, rot=(HALF_PI, 0.0, 0.0))

    export_glb("safe")


def chest():
    """Wooden equipment chest with a rounded lid, iron bands and padlock."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.88)
    wood_d = mat("wood_dark", "wood_dark", rough=0.92)
    wood_l = mat("wood_light", "wood_light", rough=0.86)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.92)
    iron = mat("iron", "metal_dark", rough=0.62, metal=0.52)
    chrome = mat("chrome", "chrome_worn", rough=0.40, metal=0.72)
    brass = mat("brass", "amber", rough=0.42, metal=0.72)
    black = mat("black", "black_matte", rough=0.80)

    # --- 2 wooden bottom skids resting exactly on z = 0.000 ---
    for sx in (-0.34, 0.34):
        box(f"skid_{sx:.2f}", (0.11, 0.54, 0.036), (sx, 0.0, 0.018), wood_d)

    # --- Chest body (0.90 x 0.52 m, z = 0.036 .. 0.420) ---
    box("body_core", (0.88, 0.50, 0.384), (0.0, 0.0, 0.228), wood_d)
    # 3 rows of visible planks on all 4 faces (subtle relief with no gaps)
    plank_mats = (wood_w, wood, wood_l)
    for i, (pz, pm) in enumerate(zip((0.100, 0.228, 0.356), plank_mats)):
        box(f"plank_y_{i}", (0.905, 0.522, 0.112), (0.0, 0.0, pz), pm)
    # Lip joining body and lid
    box("body_lip", (0.92, 0.54, 0.028), (0.0, 0.0, 0.418), wood_d)

    # --- Rounded / chamfered lid (z = 0.420 .. 0.615, sits well on the base!) ---
    lid_pts = [
        (-0.275, 0.420),
        ( 0.275, 0.420),
        ( 0.275, 0.490),
        ( 0.205, 0.575),
        ( 0.090, 0.615),
        (-0.090, 0.615),
        (-0.205, 0.575),
        (-0.275, 0.490),
    ]
    profile_x("lid_body", lid_pts, 0.92, x_center=0.0, mat_ref=wood)
    # Slightly different center crown plank so the staves read clearly
    box("lid_crown_plank", (0.924, 0.175, 0.014), (0.0, 0.0, 0.614), wood_l)
    # Side trims on the lid ends (-X and +X)
    for sx in (-1, 1):
        profile_x(f"lid_end_trim_{sx}", lid_pts, 0.044, x_center=sx * 0.452, mat_ref=wood_d)

    # --- 2 riveted iron bands wrapping body and lid ---
    band_pts = [
        (-0.272, 0.040),
        (-0.272, 0.492),
        (-0.205, 0.578),
        (-0.090, 0.618),
        ( 0.090, 0.618),
        ( 0.205, 0.578),
        ( 0.272, 0.492),
        ( 0.272, 0.040),
    ]
    for bx in (-0.28, 0.28):
        strip_profile_x(f"iron_band_{bx:.2f}", band_pts, 0.068, bx, 0.016, iron)
        for ry, rz in ((0.290, 0.16), (0.290, 0.36), (0.0, 0.636), (-0.290, 0.36)):
            box(f"rivet_{bx:.2f}_{ry:.2f}_{rz:.2f}", (0.018, 0.014, 0.014), (bx, ry, rz), chrome)
        cyl(f"back_hinge_{bx:.2f}", 0.018, 0.080, (bx, -0.292, 0.422),
            iron, verts=6, rot=(0.0, HALF_PI, 0.0))

    # --- Metal corner brackets on all 4 lower and upper corners ---
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"corner_bot_x_{sx}_{sy}", (0.105, 0.018, 0.085),
                (sx * 0.415, sy * 0.268, 0.082), iron)
            box(f"corner_bot_y_{sx}_{sy}", (0.018, 0.105, 0.085),
                (sx * 0.458, sy * 0.225, 0.082), iron)
            box(f"corner_mid_x_{sx}_{sy}", (0.100, 0.016, 0.064),
                (sx * 0.422, sy * 0.281, 0.452), iron)
            box(f"corner_mid_y_{sx}_{sy}", (0.016, 0.100, 0.064),
                (sx * 0.474, sy * 0.233, 0.452), iron)

    # --- Iron side handles (-X and +X) ---
    for sx in (-1, 1):
        hx = sx * 0.462
        box(f"handle_plate_{sx}", (0.018, 0.15, 0.075), (hx, 0.0, 0.255), iron)
        for oy in (-0.052, 0.052):
            strut(f"handle_side_{sx}_{oy:.2f}", (hx + sx * 0.012, oy, 0.265),
                  (hx + sx * 0.028, oy, 0.195), 0.016, 0.016, chrome)
        strut(f"handle_grip_{sx}", (hx + sx * 0.028, -0.052, 0.195),
              (hx + sx * 0.028, 0.052, 0.195), 0.018, 0.018, chrome)

    # --- Front clasp with brass padlock (+Y) ---
    box("hasp_top", (0.105, 0.022, 0.085), (0.0, 0.285, 0.468), iron)
    box("hasp_tongue", (0.068, 0.020, 0.105), (0.0, 0.288, 0.398), iron)
    box("hasp_plate_bot", (0.095, 0.018, 0.085), (0.0, 0.272, 0.335), iron)
    # Brass padlock hanging from the loop
    box("padlock_shackle_l", (0.014, 0.014, 0.048), (-0.022, 0.298, 0.362), chrome)
    box("padlock_shackle_r", (0.014, 0.014, 0.048), ( 0.022, 0.298, 0.362), chrome)
    box("padlock_shackle_t", (0.058, 0.014, 0.014), ( 0.000, 0.298, 0.386), chrome)
    box("padlock_body", (0.072, 0.032, 0.076), (0.0, 0.300, 0.308), brass)
    box("padlock_keyhole", (0.012, 0.008, 0.024), (0.0, 0.317, 0.305), black)

    export_glb("chest")


def loot_bag():
    """Tactical duffel bag in faceted/organic canvas with pockets, straps, zipper and hanging shoulder strap."""
    reset_scene()
    tarp_m = mat("tarp", "tarp", rough=0.92)
    tarp_d = mat("tarp_dark", "moss", rough=0.94)
    strap_m = mat("strap", "black_matte", rough=0.88)
    base_m = mat("base", "tire", rough=0.94)
    metal_m = mat("metal", "metal", rough=0.52, metal=0.55)
    chrome_m = mat("chrome", "chrome_worn", rough=0.38, metal=0.72)
    pad_m = mat("pad", "asphalt", rough=0.90)

    def duffel_ring(sy, sz, z_floor=0.0):
        """Organic octagonal profile flattened at the base at z = z_floor."""
        return [
            (-0.135 * sy, z_floor),
            ( 0.135 * sy, z_floor),
            ( 0.180 * sy, z_floor + 0.085 * sz),
            ( 0.172 * sy, z_floor + 0.235 * sz),
            ( 0.108 * sy, z_floor + 0.335 * sz),
            (-0.108 * sy, z_floor + 0.335 * sz),
            (-0.172 * sy, z_floor + 0.235 * sz),
            (-0.180 * sy, z_floor + 0.085 * sz),
        ]

    # Fabric compressed under the straps, with folds between sections.
    sections = []
    for x, w, h in [
        (-0.405, 0.78, 0.81),
        (-0.32, 0.98, 0.95),
        (-0.22, 0.96, 0.96),
        (-0.16, 1.04, 1),
        (-0.11, 1, 0.97),
        (0.02, 1.06, 1.02),
        (0.13, 1.01, 1),
        (0.22, 0.96, 0.96),
        (0.29, 1, 0.98),
        (0.405, 0.79, 0.82),
    ]:
        ring = duffel_ring(w, h, 0.015)
        ring.insert(3, (0.171 * w, 0.16 + x * 0.06))
        ring.insert(8, (-0.166 * w, 0.18 - x * 0.09))
        sections.append((x, ring))
    loft_x("bag_body", sections, tarp_m)
    box("bottom_guard", (0.76, 0.295, 0.052), (0, 0, 0.043), base_m)
    for s in (-1, 1):
        for t in (-1, 1):
            box("foot", (0.085, 0.062, 0.024), (s * 0.32, t * 0.11, 0.012), strap_m)
        loft_x(
            "pouch",
            sorted(
                [
                    (s * x, duffel_ring(w, h, 0.055))
                    for x, w, h in ((0.378, 0.73, 0.68), (0.447, 0.75, 0.64), (0.485, 0.58, 0.52))
                ]
            ),
            tarp_d,
        )
        rbox("flap", (0.094, 0.221, 0.038), (s * 0.44, 0, 0.26), tarp_m, rot=(0, s * 0.38, 0))
        box("tab", (0.014, 0.042, 0.084), (s * 0.483, 0, 0.202), strap_m)
        box("stud", (0.012, 0.024, 0.021), (s * 0.491, 0, 0.186), metal_m)
    profile_x("cargo", [(0.16, 0.061), (0.216, 0.076), (0.224, 0.205), (0.17, 0.248)], 0.34, 0, tarp_d)
    rbox("lid", (0.35, 0.069, 0.024), (0, 0.199, 0.232), tarp_m, rot=(-0.48, 0, 0))
    for z in (0.11, 0.159):
        for i in range(5):
            box("molle", (0.055, 0.014, 0.024), ((i - 2) * 0.064, 0.222, z), pad_m)
    box("patch", (0.086, 0.01, 0.041), (0.092, 0.235, 0.198), mat("label", "wood_light"))
    box("id", (0.059, 0.004, 0.009), (0.092, 0.242, 0.199), strap_m)
    for s in (-1, 1):
        strut("flap", (0, -0.019, 0.354), (s * 0.36, -0.019, 0.327), 0.024, 0.048, strap_m)
        strut("zip", (0, 0.011, 0.359), (s * 0.36, 0.011, 0.332), 0.012, 0.014, chrome_m)
        strut("zip_end", (s * 0.352, -0.008, 0.326), (s * 0.404, -0.008, 0.281), 0.018, 0.049, strap_m)
        box("slider", (0.032, 0.026, 0.016), (s * 0.029, 0.011, 0.366), metal_m)
        rbox("pull", (0.014, 0.052, 0.009), (s * 0.038, 0.036, 0.375), chrome_m, rot=(0, 0, -s * 0.35))

    # --- 2 compression straps with buckles around the body ---
    for bx in (-0.21, 0.21):
        ring_in = duffel_ring(1.03, 1.03, 0.002)
        ring_out = duffel_ring(1.08, 1.06, 0.000)
        n = len(ring_in)
        hx = 0.026
        v = []
        for x_side in (bx - hx, bx + hx):
            for y, z in ring_out:
                v.append((x_side, y, z))
            for y, z in ring_in:
                v.append((x_side, y, z))
        faces = []
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, 2 * n + j, 2 * n + i))
            faces.append((n + j, n + i, 3 * n + i, 3 * n + j))
            faces.append((i, n + i, n + j, j))
            faces.append((2 * n + j, 3 * n + j, 3 * n + i, 2 * n + i))
        make_mesh(f"comp_strap_{bx:.2f}", v, faces, mat_ref=strap_m)
        box("socket", (0.068, 0.023, 0.032), (bx, 0.197, 0.193), metal_m)
        box("tongue", (0.042, 0.018, 0.037), (bx, 0.198, 0.221), strap_m)
        for side in (-1, 1):
            box("clip", (0.011, 0.025, 0.027), (bx + side * 0.026, 0.197, 0.22), chrome_m)
        box("release", (0.036, 0.007, 0.015), (bx, 0.211, 0.193), base_m)

    # --- Reinforced top handles (2 arched handles + center grip) ---
    for sy in (-1, 1):
        strut(f"handle_l_{sy}", (-0.17, sy * 0.11, 0.345), (-0.09, sy * 0.04, 0.422), 0.028, 0.014, strap_m)
        strut(f"handle_r_{sy}", (0.17, sy * 0.11, 0.345), (0.09, sy * 0.04, 0.422), 0.028, 0.014, strap_m)
        strut(
            f"handle_mid_{sy}", (-0.09, sy * 0.04, 0.422), (0.09, sy * 0.04, 0.422), 0.028, 0.014, strap_m
        )
    box("handle_wrap", (0.145, 0.106, 0.046), (0.0, 0.0, 0.418), pad_m)

    # --- Shoulder strap hanging down near the base (keeps total Y <= 0.44 m and minZ = 0.000) ---
    for sx in (-1, 1):
        limb_chain(
            "clip",
            [
                ((sx * x, -0.128, z), 0.007)
                for x, z in (
                    (0.39, 0.27),
                    (0.41, 0.288),
                    (0.444, 0.265),
                    (0.433, 0.222),
                    (0.409, 0.216),
                    (0.39, 0.27),
                )
            ],
            chrome_m,
            verts=4,
        )
    limb_chain(
        "shoulder_strap",
        [
            ((-0.415, -0.128, 0.221), 0.012),
            ((-0.39, -0.160, 0.115), 0.012),
            ((-0.24, -0.200, 0.018), 0.012),
            ((0.00, -0.202, 0.016), 0.013),
            ((0.24, -0.198, 0.018), 0.012),
            ((0.39, -0.155, 0.120), 0.012),
            ((0.415, -0.128, 0.221), 0.012),
        ],
        strap_m,
        verts=5,
        embed=0.01,
    )
    # Shoulder pad resting exactly on z = 0.000
    box("shoulder_pad", (0.21, 0.052, 0.026), (0.0, -0.198, 0.013), pad_m)

    export_glb("loot_bag")


# ---------------------------------------------------------------------------
# Batch 9 — 3 Hideout Stations (campfire, bed, drug_lab)
# ---------------------------------------------------------------------------
def _lathe_obj(name, profile_rz, cx, cy, mat_ref, verts=8):
    """Solid of revolution closed around a vertical axis (cx, cy)."""
    v = []
    ring_starts = []
    for r, z in profile_rz:
        if r <= 1e-6:
            ring_starts.append(("apex", len(v)))
            v.append((cx, cy, z))
        else:
            ring_starts.append(("ring", len(v)))
            for i in range(verts):
                a = 2.0 * math.pi * i / verts
                v.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    faces = []
    for k in range(len(ring_starts) - 1):
        t0, s0 = ring_starts[k]
        t1, s1 = ring_starts[k + 1]
        if t0 == "ring" and t1 == "ring":
            for i in range(verts):
                j = (i + 1) % verts
                faces.append((s0 + i, s0 + j, s1 + j, s1 + i))
        elif t0 == "apex" and t1 == "ring":
            for i in range(verts):
                j = (i + 1) % verts
                faces.append((s0, s1 + j, s1 + i))
        elif t0 == "ring" and t1 == "apex":
            for i in range(verts):
                j = (i + 1) % verts
                faces.append((s0 + i, s0 + j, s1))
    if ring_starts[0][0] == "ring":
        s0 = ring_starts[0][1]
        faces.append(tuple(range(s0 + verts - 1, s0 - 1, -1)))
    if ring_starts[-1][0] == "ring":
        sn = ring_starts[-1][1]
        faces.append(tuple(range(sn, sn + verts)))
    return make_mesh(name, v, faces, mat_ref=mat_ref, triangulate_ngons=True)


def _faceted_rock(name, cx, cy, rx, ry, h, yaw, mat_ref):
    """Irregular faceted rock with a flat base resting exactly on z = 0.000."""
    n = 6
    c, s = math.cos(yaw), math.sin(yaw)

    def xform(x, y, z):
        return (cx + x * c - y * s, cy + x * s + y * c, z)

    v = []
    # base ring at z = 0.000
    for i in range(n):
        a = 2.0 * math.pi * i / n
        jitter = 0.88 + 0.20 * ((i * 7 + int(abs(cx * 31))) % 3) * 0.5
        v.append(xform(rx * jitter * math.cos(a), ry * jitter * math.sin(a), 0.0))
    # slanted middle/top ring
    for i in range(n):
        a = 2.0 * math.pi * i / n + 0.25
        jitter = 0.72 + 0.16 * ((i * 5 + int(abs(cy * 29))) % 3) * 0.5
        hz = h * (0.72 + 0.18 * (i % 2))
        v.append(xform(rx * 0.78 * jitter * math.cos(a), ry * 0.78 * jitter * math.sin(a), hz))
    # slightly off-center top vertex
    v.append(xform(rx * 0.10, -ry * 0.08, h))
    top_idx = 2 * n

    faces = [tuple(range(n - 1, -1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
        faces.append((n + i, n + j, top_idx))
    return make_mesh(name, v, faces, mat_ref=mat_ref, triangulate_ngons=True)


def campfire():
    """Survival campfire (~1.20 x 1.20 x 0.95 m): stones, embers, wood, tripod and pot."""
    reset_scene()
    rock_a = mat("rock_a", "concrete_dark", rough=0.95)
    rock_b = mat("rock_b", "concrete", rough=0.94)
    rock_c = mat("rock_c", "asphalt", rough=0.96)
    ash_m = mat("ash", "interior_dark", rough=0.98)
    ember_m = mat("ember", "ember", rough=0.55)
    amber_m = mat("amber", "amber", rough=0.50)
    wood_m = mat("wood", "wood", rough=0.92)
    wood_d = mat("wood_dark", "wood_dark", rough=0.94)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.95)
    rope_m = mat("rope", "wood_light", rough=0.92)
    char_m = mat("char", "black_matte", rough=0.96)
    pot_m = mat("pot", "black_matte", rough=0.65, metal=0.45)
    iron_m = mat("iron", "metal_dark", rough=0.60, metal=0.55)
    stew_m = mat("stew", "rust_dark", rough=0.48)

    # --- Irregular ring of 10 faceted stones resting on z = 0.000 ---
    rock_mats = (rock_a, rock_b, rock_c)
    n_rocks = 10
    for i in range(n_rocks):
        ang = 2.0 * math.pi * i / n_rocks + (0.12 if i % 2 == 0 else -0.08)
        r_ring = 0.455 + (0.025 if i % 3 == 0 else -0.015)
        rx = 0.135 + 0.018 * (i % 3)
        ry = 0.115 + 0.015 * ((i + 1) % 3)
        h = 0.125 + 0.022 * ((i * 2) % 3)
        _faceted_rock(f"stone_{i}", r_ring * math.cos(ang), r_ring * math.sin(ang),
                      rx, ry, h, ang + 0.4, rock_mats[i % 3])

    # --- Bed of dark ash + core of reddish/amber embers ---
    cone("ash_bed", 0.43, 0.30, 0.045, (0.0, 0.0, 0.0225), ash_m, verts=10)
    cone("ember_bed", 0.26, 0.14, 0.042, (0.0, 0.0, 0.048), ember_m, verts=8)
    coals = [
        ( 0.06,  0.04, 0.072, (0.075, 0.055, 0.040), ember_m, 0.4),
        (-0.08,  0.05, 0.070, (0.068, 0.058, 0.038), amber_m, 1.1),
        ( 0.02, -0.07, 0.074, (0.072, 0.050, 0.042), amber_m, -0.5),
        (-0.03,  0.00, 0.082, (0.080, 0.064, 0.044), ember_m, 0.8),
        ( 0.11, -0.04, 0.062, (0.058, 0.046, 0.032), ember_m, 1.5),
        (-0.10, -0.06, 0.062, (0.060, 0.048, 0.034), amber_m, -1.0),
    ]
    for i, (cx, cy, cz, sz, m_ref, rz) in enumerate(coals):
        rbox(f"coal_{i}", sz, (cx, cy, cz), m_ref, rot=(0.2, -0.15, rz))

    # --- 5 crossed logs with charred inner ends ---
    logs = [
        ((-0.34, -0.14, 0.048), ( 0.08,  0.03, 0.150), 0.044, wood_m),
        (( 0.34, -0.12, 0.048), (-0.06,  0.05, 0.145), 0.042, wood_d),
        (( 0.04, -0.34, 0.048), (-0.02,  0.07, 0.138), 0.040, wood_w),
        ((-0.24,  0.26, 0.048), ( 0.06, -0.06, 0.142), 0.041, wood_m),
        (( 0.25,  0.25, 0.048), (-0.05, -0.05, 0.134), 0.039, wood_d),
    ]
    for i, (p0, p1, rad, m_ref) in enumerate(logs):
        v0, v1 = Vector(p0), Vector(p1)
        v_mid = v0.lerp(v1, 0.68)
        limb_chain(f"log_wood_{i}", [(v0, rad), (v_mid, rad * 0.94)], m_ref, verts=5)
        limb_chain(f"log_char_{i}", [(v_mid, rad * 0.92), (v1, rad * 0.72)], char_m, verts=5, embed=0.02)

    # --- Rustic tripod of 3 wooden poles tied at the top (front +Y open!) ---
    apex = Vector((0.0, 0.0, 0.86))
    tripod_angles = (
        math.radians(-90.0),   # back (-Y)
        math.radians(32.0),    # front right (+X, +Y)
        math.radians(148.0),   # front left (-X, +Y)
    )
    pole_mats = (wood_w, wood_m, wood_d)
    for i, ang in enumerate(tripod_angles):
        p_foot = Vector((0.50 * math.cos(ang), 0.50 * math.sin(ang), 0.0))
        u = (apex - p_foot).normalized()
        p_top = apex + u * 0.115  # tips cross and stick out slightly (~0.95 m)
        limb_chain(f"tripod_pole_{i}", [(p_foot, 0.030), (apex, 0.024), (p_top, 0.018)],
                   pole_mats[i], verts=5, flat_base_z=0.0)
    # Rope lashing holding the 3 poles at the crossing
    for i, (lz, lr) in enumerate(((0.835, 0.052), (0.860, 0.056), (0.885, 0.050))):
        cyl(f"lashing_{i}", lr, 0.020, (0.0, 0.0, lz), rope_m, verts=8)

    # --- Metal rod / chain + black cauldron/pot hanging over the embers ---
    strut("pot_rod", (0.0, 0.0, 0.84), (0.0, 0.0, 0.65), 0.016, 0.016, iron_m)
    for i, cz in enumerate((0.635, 0.585, 0.535)):
        box(f"chain_link_{i}", (0.026 if i % 2 == 0 else 0.014,
                                0.014 if i % 2 == 0 else 0.026, 0.054),
            (0.0, 0.0, cz), iron_m)

    # Arched metal bail of the pot linked to the lower chain link and the 2 side lugs
    limb_chain(
        "pot_bail",
        [
            ((-0.145, 0.0, 0.435), 0.009),
            ((-0.115, 0.0, 0.505), 0.008),
            (( 0.000, 0.0, 0.532), 0.009),
            (( 0.115, 0.0, 0.505), 0.008),
            (( 0.145, 0.0, 0.435), 0.009),
        ],
        iron_m, verts=4,
    )
    for sx in (-1, 1):
        box(f"pot_lug_{sx}", (0.026, 0.024, 0.032), (sx * 0.148, 0.0, 0.432), iron_m)

    # Hollow black metal cauldron over the embers (z = 0.255 .. 0.445)
    pot_prof = [
        (0.000, 0.255),
        (0.095, 0.262),
        (0.148, 0.305),
        (0.156, 0.365),
        (0.142, 0.422),
        (0.154, 0.442),   # outer rim
        (0.136, 0.445),
        (0.130, 0.395),   # inner wall
    ]
    _lathe_obj("cauldron", pot_prof, 0.0, 0.0, pot_m, verts=10)
    # Hot broth / stew visible inside the pot
    cyl("pot_stew", 0.131, 0.018, (0.0, 0.0, 0.408), stew_m, verts=10)
    box("pot_chunk_a", (0.036, 0.028, 0.014), (0.035, 0.025, 0.418), amber_m, rot_z=0.4)
    box("pot_chunk_b", (0.030, 0.024, 0.012), (-0.042, -0.020, 0.417), wood_m, rot_z=-0.5)

    export_glb("campfire")


def bed():
    """Shelter/military bed (~1.05 x 2.05 x 0.85 m): metal frame, mattress, pillow and blanket."""
    reset_scene()
    frame_m = mat("frame", "metal_dark", rough=0.65, metal=0.50)
    metal_m = mat("metal", "metal", rough=0.55, metal=0.55)
    foot_m = mat("foot", "tire", rough=0.92)
    matt_m = mat("mattress", "white_off", rough=0.92)
    matt_w = mat("mattress_worn", "concrete", rough=0.94)
    pillow_m = mat("pillow", "white_off", rough=0.90)
    blanket_m = mat("blanket", "moss", rough=0.94)
    blanket_d = mat("blanket_fold", "tarp", rough=0.94)

    # Orientation: headboard at -Y (back), footboard at +Y (front) -> front 3/4 view shows everything clearly!
    px = 0.495
    y_head = -0.995
    y_foot = 0.995

    # --- 4 rubber feet + 4 metal tube posts (resting on z = 0.000) ---
    for sx in (-1, 1):
        # Headboard (-Y, height 0.85 m)
        cyl(f"foot_h_{sx}", 0.028, 0.020, (sx * px, y_head, 0.010), foot_m, verts=6)
        cyl(f"post_h_{sx}", 0.024, 0.815, (sx * px, y_head, 0.4275), frame_m, verts=6)
        cyl(f"cap_h_{sx}", 0.028, 0.016, (sx * px, y_head, 0.842), metal_m, verts=6)
        # Footboard (+Y, height 0.60 m)
        cyl(f"foot_f_{sx}", 0.028, 0.020, (sx * px, y_foot, 0.010), foot_m, verts=6)
        cyl(f"post_f_{sx}", 0.024, 0.565, (sx * px, y_foot, 0.3025), frame_m, verts=6)
        cyl(f"cap_f_{sx}", 0.028, 0.016, (sx * px, y_foot, 0.592), metal_m, verts=6)
        # Side rails of the bed frame
        box(f"side_rail_{sx}", (0.036, 1.98, 0.056), (sx * px, 0.0, 0.312), frame_m)

    # --- Bed frame slats under the mattress ---
    for sy in (-0.62, -0.20, 0.22, 0.64):
        box(f"slat_{sy:.2f}", (0.96, 0.055, 0.024), (0.0, sy, 0.302), metal_m)

    # --- Headboard (-Y) and footboard (+Y) in metal tubes with vertical bars ---
    # Headboard: top and bottom bar + 5 vertical bars
    cyl("head_rail_top", 0.020, 0.99, (0.0, y_head, 0.800), frame_m, verts=6, rot=(0.0, HALF_PI, 0.0))
    cyl("head_rail_mid", 0.016, 0.99, (0.0, y_head, 0.540), frame_m, verts=6, rot=(0.0, HALF_PI, 0.0))
    box("head_rail_bot", (0.98, 0.034, 0.044), (0.0, y_head, 0.312), frame_m)
    for bx in (-0.33, -0.165, 0.0, 0.165, 0.33):
        cyl(f"head_bar_{bx:.2f}", 0.011, 0.48, (bx, y_head, 0.562), metal_m, verts=6)

    # Footboard: top and bottom bar + 5 vertical bars
    cyl("foot_rail_top", 0.020, 0.99, (0.0, y_foot, 0.555), frame_m, verts=6, rot=(0.0, HALF_PI, 0.0))
    box("foot_rail_bot", (0.98, 0.034, 0.044), (0.0, y_foot, 0.312), frame_m)
    for bx in (-0.33, -0.165, 0.0, 0.165, 0.33):
        cyl(f"foot_bar_{bx:.2f}", 0.011, 0.24, (bx, y_foot, 0.435), metal_m, verts=6)

    # --- Worn organic mattress (built from sections along X, z = 0.320 .. 0.495) ---
    def matt_ring(sag, edge_round):
        z0 = 0.320
        z1 = 0.495 - sag
        return [
            (-0.955, z0 + edge_round),
            (-0.935, z0),
            ( 0.935, z0),
            ( 0.955, z0 + edge_round),
            ( 0.955, z1 - edge_round),
            ( 0.930, z1),
            (-0.930, z1),
            (-0.955, z1 - edge_round),
        ]

    matt_sections = [
        (-0.475, matt_ring(0.012, 0.024)),
        (-0.320, matt_ring(0.004, 0.012)),
        ( 0.000, matt_ring(0.016, 0.012)),  # slight use sag in the center
        ( 0.320, matt_ring(0.005, 0.012)),
        ( 0.475, matt_ring(0.012, 0.024)),
    ]
    loft_x("mattress", matt_sections, matt_m, cap_ends=True)
    # Small worn patch / stain on the exposed top of the mattress
    box("matt_wear_strip", (0.76, 0.26, 0.008), (-0.04, -0.38, 0.488), matt_w, rot_z=0.05)

    # --- Dented pillow at the headboard (y = -0.74, with a central head dip) ---
    def pillow_ring(scale_y, h_top, z_base):
        hy = 0.175 * scale_y
        return [
            (-0.74 - hy,       z_base + 0.028),
            (-0.74 - hy * 0.7, z_base),
            (-0.74 + hy * 0.7, z_base),
            (-0.74 + hy,       z_base + 0.025),
            (-0.74 + hy * 0.65, z_base + h_top),
            (-0.74 - hy * 0.65, z_base + h_top + 0.016),  # taller against the headboard
        ]

    pillow_sections = [
        (-0.34, pillow_ring(0.84, 0.052, 0.488)),
        (-0.18, pillow_ring(1.02, 0.118, 0.486)),
        ( 0.02, pillow_ring(0.94, 0.082, 0.482)),  # central dent!
        ( 0.19, pillow_ring(1.00, 0.114, 0.486)),
        ( 0.34, pillow_ring(0.82, 0.050, 0.488)),
    ]
    loft_x("pillow", pillow_sections, pillow_m, cap_ends=True)

    # --- Moss-green blanket covering the lower 2/3 (y = -0.22 .. +0.96) + top fold ---
    # Organic drape over the top and slightly over the sides of the mattress
    b_top = 0.514
    blanket_sections = [
        (-0.502, [(-0.22, 0.365), (0.955, 0.355), (0.955, 0.495), (-0.22, 0.495)]),
        (-0.478, [(-0.22, 0.495), (0.965, 0.495), (0.965, b_top), (-0.22, b_top)]),
        (-0.150, [(-0.22, 0.492), (0.965, 0.492), (0.965, b_top + 0.008), (-0.22, b_top + 0.006)]),
        ( 0.180, [(-0.22, 0.492), (0.965, 0.492), (0.965, b_top + 0.004), (-0.22, b_top + 0.010)]),
        ( 0.478, [(-0.22, 0.495), (0.965, 0.495), (0.965, b_top), (-0.22, b_top)]),
        ( 0.502, [(-0.22, 0.372), (0.955, 0.362), (0.955, 0.495), (-0.22, 0.495)]),
    ]
    loft_x("blanket_main", blanket_sections, blanket_m, cap_ends=True)

    # Thick top fold (turn-down cuff) at y = -0.24 .. -0.02 with slightly darker inner side
    cuff_sections = [
        (-0.506, [(-0.235, 0.385), (-0.015, 0.395), (-0.015, 0.508), (-0.235, 0.508)]),
        (-0.480, [(-0.235, 0.508), (-0.015, 0.508), (-0.015, 0.538), (-0.235, 0.534)]),
        ( 0.000, [(-0.235, 0.508), (-0.015, 0.508), (-0.015, 0.544), (-0.235, 0.538)]),
        ( 0.480, [(-0.235, 0.508), (-0.015, 0.508), (-0.015, 0.538), (-0.235, 0.534)]),
        ( 0.506, [(-0.235, 0.392), (-0.015, 0.402), (-0.015, 0.508), (-0.235, 0.508)]),
    ]
    loft_x("blanket_cuff", cuff_sections, blanket_d, cap_ends=True)

    export_glb("bed")


def drug_lab():
    """Underground chemistry bench (~1.65 x 0.78 x 1.55 m): metal table, distillation, scale and tray."""
    reset_scene()
    frame_m = mat("frame", "metal_dark", rough=0.62, metal=0.52)
    steel_m = mat("steel", "metal", rough=0.48, metal=0.60)
    chrome_m = mat("chrome", "chrome_worn", rough=0.32, metal=0.78)
    foot_m = mat("foot", "tire", rough=0.92)
    glass_m = mat("chem_glass", "chem_glass", rough=0.18, metal=0.05)
    amber_m = mat("amber", "amber", rough=0.28)
    green_m = mat("green", "green_cross", rough=0.35)
    red_m = mat("red", "red_cross", rough=0.55)
    blue_m = mat("blue", "sign_blue", rough=0.72)
    yellow_m = mat("yellow", "yellow_faded", rough=0.75)
    white_m = mat("white", "white_off", rough=0.80)
    black_m = mat("black", "black_matte", rough=0.80)
    ember_m = mat("ember", "ember", rough=0.45)
    crate_m = mat("crate", "wood_weathered", rough=0.92)
    tarp_m = mat("tarp", "tarp", rough=0.88)
    screen_m = mat("screen", "glass_lit", rough=0.25)

    # --- Metal industrial table (1.64 x 0.76 m, top at z = 0.89, back rack up to 1.55 m) ---
    for sx in (-0.78, 0.78):
        for sy in (-0.34, 0.34):
            box(f"foot_{sx:.2f}_{sy:.2f}", (0.068, 0.068, 0.020), (sx, sy, 0.010), foot_m)
            box(f"leg_{sx:.2f}_{sy:.2f}", (0.054, 0.054, 0.820), (sx, sy, 0.430), frame_m)
    # Rails under the top + lower shelf (z = 0.22)
    for sy in (-0.34, 0.34):
        box(f"apron_x_{sy:.2f}", (1.51, 0.036, 0.054), (0.0, sy, 0.813), frame_m)
    for sx in (-0.78, 0.78):
        box(f"apron_y_{sx:.2f}", (0.036, 0.63, 0.054), (sx, 0.0, 0.813), frame_m)
    box("lower_shelf", (1.54, 0.68, 0.036), (0.0, 0.0, 0.228), steel_m)

    # Worn metal industrial top (z = 0.840 .. 0.890)
    box("tabletop", (1.64, 0.76, 0.050), (0.0, 0.0, 0.865), steel_m)
    box("tabletop_trim_f", (1.65, 0.016, 0.044), (0.0, 0.382, 0.865), frame_m)

    finish_module("base_table")

    # Tall metal back frame (y = -0.35, z up to 1.55 m) with upper shelf
    for sx in (-0.78, 0.78):
        box(f"rack_post_{sx:.2f}", (0.044, 0.044, 0.660), (sx, -0.35, 1.220), frame_m)
    box("rack_top_bar", (1.60, 0.044, 0.040), (0.0, -0.35, 1.530), frame_m)
    box("rack_mid_shelf", (1.52, 0.16, 0.024), (0.0, -0.29, 1.280), steel_m)
    box("upper_box_a", (0.24, 0.12, 0.11), (0.48, -0.28, 1.347), white_m)
    box("upper_box_b", (0.16, 0.11, 0.14), (0.24, -0.28, 1.362), amber_m)

    # --- Lower shelf: 2 reagent cans + stock box (base z = 0.246) ---
    def add_jerrycan(prefix, x, y, yaw, body_mat, cap_mat):
        z0 = 0.246
        rbox(f"{prefix}_body", (0.18, 0.28, 0.34), (x, y, z0 + 0.170), body_mat, rot=(0.0, 0.0, yaw))
        rbox(f"{prefix}_handle", (0.048, 0.14, 0.045), (x, y - 0.04, z0 + 0.362), body_mat, rot=(0.0, 0.0, yaw))
        rbox(f"{prefix}_cap", (0.046, 0.046, 0.042), (x, y + 0.08, z0 + 0.360), cap_mat, rot=(0.0, 0.0, yaw))
        rbox(f"{prefix}_lbl", (0.188, 0.12, 0.11), (x, y + 0.02, z0 + 0.195), white_m, rot=(0.0, 0.0, yaw))

    add_jerrycan("jcan_a", -0.54, 0.04, 0.10, blue_m, red_m)
    add_jerrycan("jcan_b", -0.26, -0.02, -0.08, yellow_m, black_m)
    # Stock box on the right of the lower shelf
    box("lower_crate", (0.50, 0.38, 0.28), (0.36, 0.02, 0.246 + 0.140), crate_m)
    box("lower_crate_tape", (0.506, 0.075, 0.286), (0.36, 0.02, 0.246 + 0.140), tarp_m)

    finish_module("stage_03_stock")

    # --- Distillation / chemical synthesis setup on the left-center of the top (z0 = 0.890) ---
    z0 = 0.890
    # 1. Burner / metal nozzle with ember/flame (x = -0.52, y = -0.02)
    bx, by = -0.52, -0.02
    box("burner_base", (0.24, 0.22, 0.044), (bx, by, z0 + 0.022), frame_m)
    box("burner_knob", (0.032, 0.020, 0.026), (bx + 0.06, by + 0.115, z0 + 0.024), red_m)
    for ang in (0.0, 2.094, 4.188):
        strut(f"burner_leg_{ang:.1f}",
              (bx + 0.085 * math.cos(ang), by + 0.085 * math.sin(ang), z0 + 0.040),
              (bx + 0.072 * math.cos(ang), by + 0.072 * math.sin(ang), z0 + 0.135),
              0.014, 0.014, chrome_m)
    ring_z("burner_ring", bx, by, z0 + 0.128, z0 + 0.142, 0.060, 0.080, frame_m, verts=6)
    cone("burner_flame", 0.044, 0.012, 0.068, (bx, by, z0 + 0.082), ember_m, verts=5)

    # 2. Glass boiling flask #1 over the burner (amber liquid + glass body + stopper)
    f1_liq = [
        (0.036, z0 + 0.140),
        (0.092, z0 + 0.180),
        (0.092, z0 + 0.224),
    ]
    _lathe_obj("flask1_liquid", f1_liq, bx, by, amber_m, verts=7)
    f1_glass = [
        (0.090, z0 + 0.224),
        (0.066, z0 + 0.272),
        (0.028, z0 + 0.308),
        (0.032, z0 + 0.382),
    ]
    _lathe_obj("flask1_glass", f1_glass, bx, by, glass_m, verts=7)
    box("flask1_stopper", (0.048, 0.048, 0.032), (bx, by, z0 + 0.396), black_m)

    # 3. Vertical lab stand with 2 clamps holding the flask and condenser
    rx, ry = -0.30, -0.14
    box("stand_base", (0.20, 0.16, 0.018), (rx, ry, z0 + 0.009), frame_m)
    box("stand_rod", (0.020, 0.020, 0.62), (rx, ry, z0 + 0.315), chrome_m)
    strut("clamp_flask1", (rx, ry, z0 + 0.355), (bx + 0.025, by, z0 + 0.355), 0.014, 0.014, frame_m)
    strut("clamp_cond", (rx, ry, z0 + 0.425), (-0.28, 0.00, z0 + 0.395), 0.014, 0.014, frame_m)

    finish_module("stage_01_burner")

    # 4. Erlenmeyer collection flask #2 resting on the top (x = -0.06, y = 0.04)
    fx2, fy2 = -0.06, 0.04
    f2_liq = [
        (0.090, z0 + 0.000),
        (0.072, z0 + 0.088),
    ]
    _lathe_obj("flask2_liquid", f2_liq, fx2, fy2, green_m, verts=7)
    f2_glass = [
        (0.071, z0 + 0.088),
        (0.030, z0 + 0.190),
        (0.030, z0 + 0.254),
    ]
    _lathe_obj("flask2_glass", f2_glass, fx2, fy2, glass_m, verts=7)
    box("flask2_stopper", (0.046, 0.046, 0.030), (fx2, fy2, z0 + 0.266), black_m)

    # 5. Continuous tube / condenser linking flask #1 to flask #2 (0 floating pieces!)
    limb_chain(
        "condenser_tube",
        [
            ((bx, by, z0 + 0.405), 0.011),
            ((bx, by, z0 + 0.485), 0.011),
            ((-0.42, -0.01, z0 + 0.490), 0.011),
            ((-0.14,  0.03, z0 + 0.350), 0.011),
            ((fx2, fy2, z0 + 0.320), 0.011),
            ((fx2, fy2, z0 + 0.270), 0.011),
        ],
        chrome_m, verts=4,
    )
    # Cooling glass jacket around the diagonal section of the condenser
    limb_chain(
        "condenser_jacket",
        [
            ((-0.39, -0.005, z0 + 0.475), 0.027),
            ((-0.17,  0.025, z0 + 0.365), 0.027),
        ],
        glass_m, verts=6,
    )

    finish_module("stage_02_condenser")

    # --- 3 reagent bottles with colored labels on the top ---
    bottles = [
        (0.18, -0.14, 0.040, 0.145, amber_m, red_m),
        (0.30, -0.16, 0.036, 0.125, glass_m, yellow_m),
        (0.41, -0.13, 0.042, 0.160, blue_m, white_m),
    ]
    for i, (rx_b, ry_b, rad, bh, bm, lm) in enumerate(bottles):
        cyl(f"reagent_body_{i}", rad, bh, (rx_b, ry_b, z0 + bh * 0.5), bm, verts=6)
        box(f"reagent_lbl_{i}", (rad * 1.45, rad * 1.65, bh * 0.44), (rx_b, ry_b + rad * 0.22, z0 + bh * 0.48), lm)
        box(f"reagent_cap_{i}", (rad * 0.95, rad * 0.95, 0.026), (rx_b, ry_b, z0 + bh + 0.013), black_m)

    finish_module("stage_03_reagents")

    # --- Small precision digital scale (x = +0.20, y = +0.18) ---
    sx_s, sy_s = 0.20, 0.18
    box("scale_body", (0.18, 0.21, 0.030), (sx_s, sy_s, z0 + 0.015), black_m)
    box("scale_pan", (0.135, 0.125, 0.010), (sx_s, sy_s - 0.024, z0 + 0.035), chrome_m)
    box("scale_screen", (0.095, 0.040, 0.006), (sx_s - 0.025, sy_s + 0.072, z0 + 0.032), screen_m)
    box("scale_btn", (0.036, 0.026, 0.006), (sx_s + 0.055, sy_s + 0.072, z0 + 0.032), white_m)
    cone("scale_powder", 0.034, 0.006, 0.022, (sx_s, sy_s - 0.024, z0 + 0.051), white_m, verts=4)

    # --- Metal tray with powder, spatula and sealed package (x = +0.56, y = +0.10) ---
    tx, ty = 0.56, 0.10
    box("tray_base", (0.38, 0.28, 0.012), (tx, ty, z0 + 0.006), chrome_m)
    for sy_r in (-0.135, 0.135):
        box(f"tray_rim_x_{sy_r:.2f}", (0.38, 0.014, 0.024), (tx, ty + sy_r, z0 + 0.012), steel_m)
    for sx_r in (-0.185, 0.185):
        box(f"tray_rim_y_{sx_r:.2f}", (0.014, 0.26, 0.024), (tx + sx_r, ty, z0 + 0.012), steel_m)
    # Small pile of white powder + metal scraper
    cone("tray_powder_a", 0.062, 0.010, 0.036, (tx - 0.085, ty + 0.01, z0 + 0.030), white_m, verts=5)
    rbox("tray_scraper", (0.080, 0.046, 0.005), (tx - 0.055, ty + 0.078, z0 + 0.015), frame_m, rot=(0.0, 0.0, -0.35))
    # Sealed package with yellow tape on the tray
    rbox("drug_brick", (0.145, 0.105, 0.044), (tx + 0.082, ty - 0.015, z0 + 0.034), white_m, rot=(0.0, 0.0, 0.16))
    rbox("drug_brick_tape", (0.034, 0.110, 0.048), (tx + 0.082, ty - 0.015, z0 + 0.034), yellow_m, rot=(0.0, 0.0, 0.16))

    finish_module("stage_04_products")

    export_glb("drug_lab")


PROPS = {
    "dead_tree_a": dead_tree_a,
    "dead_tree_b": dead_tree_b,
    "lamp_post": lamp_post,
    "fence_segment": fence_segment,
    "barrel": barrel,
    "crate": crate,
    "dumpster": dumpster,
    "bench": bench,
    "generator": generator,
    "water_collector": water_collector,
    "gpu_rig": gpu_rig,
    "workbench": workbench,
    "garden_plot": garden_plot,
    "radio": radio,
    "safe": safe,
    "chest": chest,
    "loot_bag": loot_bag,
    "street_sign": street_sign,
    "campfire": campfire,
    "bed": bed,
    "drug_lab": drug_lab,
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv if argv else list(PROPS.keys())
    unknown = [n for n in names if n not in PROPS]
    if unknown:
        print(f"[zm] ERROR: unknown props: {', '.join(unknown)}", file=sys.stderr)
        sys.exit(1)
    for name in names:
        PROPS[name]()
    print(f"[zm] props completed ({len(names)})")


if __name__ == "__main__":
    main()
