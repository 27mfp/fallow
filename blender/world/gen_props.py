"""Gera os props de mundo da Zona Morta:
    blender --background --python blender/world/gen_props.py
    blender --background --python blender/world/gen_props.py -- dead_tree_a bench

Convenções:
- 1 unidade Blender = 1 metro, origem no centro da base, z = 0 no chão.
- Frente dos props orientáveis virada para +Y em Blender (-Z em glTF).
- Nenhum objeto tem nome a começar por "roof" (evita cutaway de edifícios).
- Low-poly flat shading, paleta sombria em lib.py, sem texturas externas.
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
    """Caixa com rotação arbitrária (aplica transformações). Mantida para compatibilidade."""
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
# Auxiliares geométricos (árvores sem ramos flutuantes, barras, anéis, etc.)
# ---------------------------------------------------------------------------
def _orthonormal_basis(axis):
    """Devolve dois vetores unitários ortogonais a `axis`."""
    u = axis.normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(u.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    fy = u.cross(ref).normalized()
    fx = fy.cross(u).normalized()
    return fx, fy


def strut(name, p1, p2, wx, wy, mat_ref):
    """Barra prismática orientada exatamente entre dois pontos 3D."""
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
    """Anel cilíndrico oco ao longo de Z (rebordos de bidão, colares, etc.)."""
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
        faces.append((n + i, n + j, 2 * n + j, 2 * n + i)) # topo
        faces.append((2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i))  # interior
        faces.append((3 * n + i, 3 * n + j, j, i))         # fundo
    return make_mesh(name, v, faces, mat_ref=mat_ref)


class LimbChain:
    """Cadeia contínua de segmentos cónicos (tronco, pernada ou ramo multi-segmento).

    Garante ligação matemática exata entre segmentos e permite ancorar sub-ramos
    em qualquer ponto ao longo da cadeia sem nunca produzir peças flutuantes.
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
    """Cria um tubo/ramo cónico contínuo seguindo `nodes = [(p, r), ...]`.

    - Se `embed > 0`, prolonga o primeiro nó para trás ao longo do eixo inicial
      para penetrar solidamente no ramo pai (zero frestas ou ramos flutuantes).
    - Se `flat_base_z is not None`, o primeiro anel fica exatamente no plano
      horizontal `z = flat_base_z` (ideal para troncos assentes em z = 0).
    """
    pts = [(Vector(p), float(r)) for p, r in nodes]
    chain = LimbChain(pts)

    build_pts = list(pts)
    if embed > 0.0 and len(build_pts) >= 2:
        u0 = (build_pts[1][0] - build_pts[0][0]).normalized()
        p_emb = build_pts[0][0] - u0 * embed
        build_pts[0] = (p_emb, build_pts[0][1] * 1.06)

    # Transporte paralelo de frames (fx, fy) ao longo da cadeia para evitar torção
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
            # Projeta fx no plano perpendicular ao novo tangente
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
    """Segmento cónico único entre dois pontos exatos p0 e p1; devolve LimbChain."""
    return limb_chain(name, [(p0, r0), (p1, r1)], mat_ref, verts=verts,
                      embed=embed, phase=phase)


def root_flare(name, trunk_pt, knee_pt, ground_xy, r_top, r_knee, r_tip,
               mat_ref, verts=5):
    """Raiz saliente ancorada dentro do tronco que curva até assentar exatamente em z = 0.

    Usa um frame consistente baseado na direção horizontal `horiz` e lateral `side`
    nos 3 anéis para garantir zero torção de faces e base plana em z = 0.0.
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

    # Anel 0 (dentro do tronco)
    r0_verts = []
    # Anel 1 (joelho acima do solo)
    r1_verts = []
    # Anel 2 (pé achatado em z = 0.0, com mesma parametrização angular: cos->side, sin->horiz)
    r2_verts = []
    for i in range(verts):
        a = 2.0 * math.pi * i / verts
        ca, sa = math.cos(a), math.sin(a)
        v0 = p0_in + side * (r_top * ca) + up0 * (r_top * sa)
        v1 = p1 + side * (r_knee * ca) + up1 * (r_knee * sa)
        # No anel 2, +up (sa > 0) estende-se para a frente (+horiz) e -up (sa < 0) recua (-horiz)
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
# Lote 5 — 9 Props de Rua e Natureza
# ---------------------------------------------------------------------------
def dead_tree_a():
    """Árvore seca alta e esguia (~4.65 m), com raízes em z=0 e 0 ramos flutuantes."""
    reset_scene()
    bark = mat("bark", "wood_dark", rough=0.95)
    bark_w = mat("bark_weathered", "wood_weathered", rough=0.95)
    bark_l = mat("bark_light", "wood", rough=0.94)

    # Tronco contínuo esguio com curvatura orgânica (base exatamente em z = 0.0)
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

    # 5 raízes salientes saindo do tronco até z = 0.0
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

    # Pequeno coto partido baixo no tronco
    stub0_p = trunk.at(1, 0.35)
    limb("stub_low", stub0_p, stub0_p + Vector((-0.34, 0.20, 0.18)),
         0.068, 0.042, bark_l, verts=5, embed=0.08)

    # Ramo principal 1 (+X, +Y) com 2 segmentos e forquilha de sub-ramos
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

    # Ramo principal 2 (-X, +Y)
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

    # Ramo principal 3 (+X, -Y)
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

    # Coto partido intermédio
    stub1_p = trunk.at(2, 0.78)
    limb("stub_mid", stub1_p, stub1_p + Vector((0.06, 0.34, 0.16)),
         0.052, 0.030, bark_l, verts=5, embed=0.06)

    # Ramo principal 4 (-X, -Y)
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

    # Ramo principal 5 (copa alta, +Y / -X) + remate do topo do tronco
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

    # Pequena forquilha no cume do tronco (altura final ~4.72 m)
    top_p = trunk.at(3, 0.88)
    limb("crown_twig_a", top_p, top_p + Vector((-0.26, -0.22, 0.38)),
         0.032, 0.013, bark_w, verts=5, embed=0.05)
    limb("crown_twig_b", trunk.end(), trunk.end() + Vector((0.18, 0.12, 0.26)),
         0.034, 0.012, bark, verts=5, embed=0.05)

    export_glb("dead_tree_a")


def dead_tree_b():
    """Árvore seca grossa e retorcida em forquilha Y (~4.45 m), 0 ramos flutuantes."""
    reset_scene()
    bark = mat("bark", "wood_dark", rough=0.95)
    bark_w = mat("bark_weathered", "wood_weathered", rough=0.95)
    bark_l = mat("bark_light", "wood", rough=0.94)
    splinter = mat("splinter", "wood_light", rough=0.92)

    # Tronco grosso nodoso até à forquilha principal (~1.82 m)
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

    # 5 raízes grossas expostas assentes em z = 0.0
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

    # Ramo partido a meia altura (com ponta lascada clara)
    brk_p = trunk.at(1, 0.62)
    brk_end = brk_p + Vector((-0.38, 0.46, 0.14))
    limb("broken_limb", brk_p, brk_end, 0.098, 0.068, bark_w, verts=6, embed=0.10)
    limb("broken_splinter", brk_end - Vector((-0.03, 0.03, 0.0)),
         brk_end + Vector((-0.11, 0.14, 0.06)), 0.045, 0.015, splinter, verts=5, embed=0.04)

    fork_base = trunk.at(1, 0.92)

    # Pernada A (principal, mais alta, abre claramente em Y para +X / +Y)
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

    # Pernada B (assimétrica, bem aberta em Y para -X / -Y)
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

    # Ramos secundários e galhos da Pernada A (todos ancorados em fork_a)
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

    # Ramos secundários e galhos da Pernada B (todos ancorados em fork_b)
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
    """Poste de iluminação pública com soco octogonal, braço curvo e cobra-head (+Y)."""
    reset_scene()
    conc = mat("concrete", "concrete", rough=0.92)
    conc_d = mat("concrete_dark", "concrete_dark", rough=0.94)
    metal_d = mat("metal_dark", "metal_dark", rough=0.65, metal=0.4)
    metal = mat("metal", "metal", rough=0.58, metal=0.45)
    bolt_m = mat("bolt", "chrome_worn", rough=0.45, metal=0.65)
    visor_m = mat("visor", "gutter", rough=0.6, metal=0.4)
    glass_m = mat("glass", "white_off", rough=0.22, metal=0.0)

    # Soco octogonal em betão (z = 0.0 .. 0.36)
    cone("plinth", 0.21, 0.18, 0.32, (0.0, 0.0, 0.16), conc, verts=8)
    cyl("plinth_cap", 0.185, 0.04, (0.0, 0.0, 0.34), conc_d, verts=8)

    # Flange metálica + 4 parafusos de ancoragem
    cyl("flange", 0.16, 0.035, (0.0, 0.0, 0.3775), metal_d, verts=8)
    for ang in (math.pi * 0.25, math.pi * 0.75, math.pi * 1.25, math.pi * 1.75):
        bx, by = 0.122 * math.cos(ang), 0.122 * math.sin(ang)
        cyl(f"bolt_{ang:.2f}", 0.015, 0.026, (bx, by, 0.405), bolt_m, verts=6)

    # Secção inferior reforçada do fuste + colar + tampa de inspeção elétrica (+Y)
    cone("pole_lower", 0.112, 0.092, 0.96, (0.0, 0.0, 0.875), metal_d, verts=8)
    cyl("pole_collar", 0.102, 0.045, (0.0, 0.0, 1.36), metal, verts=8)
    box("hatch_frame", (0.105, 0.03, 0.28), (0.0, 0.096, 0.88), metal)
    box("hatch_door", (0.082, 0.018, 0.24), (0.0, 0.108, 0.88), metal_d)
    box("hatch_lock", (0.022, 0.014, 0.026), (0.0, 0.118, 0.94), bolt_m)

    # Fuste cónico principal até z = 4.66
    cone("pole_shaft", 0.090, 0.056, 3.28, (0.0, 0.0, 3.02), metal_d, verts=8)
    cyl("pole_top_ring", 0.066, 0.05, (0.0, 0.0, 4.64), metal, verts=8)
    cone("pole_finial", 0.060, 0.020, 0.10, (0.0, 0.0, 4.715), metal_d, verts=8)

    # Braço superior inclinado/curvado (2 segmentos contínuos em +Y)
    limb_chain(
        "arm_curve",
        [
            ((0.0, 0.00, 4.56), 0.050),
            ((0.0, 0.42, 5.02), 0.043),
            ((0.0, 0.98, 5.14), 0.036),
        ],
        metal_d, verts=6, embed=0.05,
    )

    # Escora diagonal de reforço com braçadeiras
    cyl("brace_clamp_pole", 0.068, 0.045, (0.0, 0.0, 4.18), metal, verts=8)
    strut("arm_brace", (0.0, 0.04, 4.18), (0.0, 0.50, 5.01), 0.036, 0.036, metal)
    box("brace_clamp_arm", (0.088, 0.075, 0.075), (0.0, 0.50, 5.03), metal)

    # Luminária estilo "cobra-head" (y = 0.90 .. 1.44, z = 4.98 .. 5.20)
    # Corpo superior aerodinâmico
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
    # Pescoço / encaixe da luminária
    box("head_neck", (0.14, 0.14, 0.10), (0.0, 0.93, 5.10), metal_d)
    # Aba / viseira lateral e frontal em torno do difusor reentrante
    box("visor_l", (0.035, 0.46, 0.075), (-0.165, 1.18, 5.015), visor_m)
    box("visor_r", (0.035, 0.46, 0.075), ( 0.165, 1.18, 5.015), visor_m)
    box("visor_f", (0.365, 0.045, 0.080), (0.0, 1.41, 5.018), visor_m)
    box("visor_b", (0.365, 0.040, 0.065), (0.0, 0.95, 5.015), visor_m)
    # Difusor de vidro branco-sujo reentrante por baixo
    taper_box("diffuser", (0.25, 0.38), (0.29, 0.42), 0.045, (0.0, 1.18, 4.995), glass_m)

    export_glb("lamp_post")


def fence_segment():
    """Vedação rural de madeira — largura EXATA 2.000 m em X (x in [-1.0, +1.0])."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.92)
    wood_d = mat("wood_dark", "wood_dark", rough=0.94)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.95)
    wood_l = mat("wood_light", "wood_light", rough=0.90)
    metal_d = mat("metal_dark", "metal_dark", rough=0.75, metal=0.45)
    rust = mat("rust", "metal_rust", rough=0.88, metal=0.35)

    # 2 postes robustos nas extremidades (x = +-0.945, secção 0.10x0.10 -> +-0.995)
    # Evita z-fighting com o segmento vizinho a passo 2.0 m, enquanto as travessas
    # vão exatamente de -1.000 a +1.000 para ligação contínua sem folga.
    for sx in (-1, 1):
        px = sx * 0.945
        box(f"post_{sx}", (0.10, 0.10, 1.28), (px, -0.02, 0.64), wood_d)
        taper_box(f"post_cap_{sx}", (0.10, 0.10), (0.056, 0.056), 0.07,
                  (px, -0.02, 1.28), wood_w)

    # 3 travessas horizontais (largura EXATA 2.000 m: x in [-1.000, +1.000])
    for name, rz, rh in (("rail_low", 0.24, 0.085), ("rail_mid", 0.66, 0.090), ("rail_top", 1.06, 0.090)):
        box(name, (2.000, 0.042, rh), (0.0, 0.005, rz), wood)

    # Chapas metálicas de fixação nos encontros das travessas com os postes
    for sx in (-1, 1):
        px = sx * 0.945
        for rz in (0.24, 1.06):
            box(f"bracket_b_{sx}_{rz:.2f}", (0.09, 0.016, 0.07), (px, -0.074, rz), metal_d)
            box(f"bracket_f_{sx}_{rz:.2f}", (0.08, 0.016, 0.065), (px - sx * 0.03, 0.030, rz), rust)

    # 10 tábuas verticais na face +Y com variação de altura, tom e 1 tábua ligeiramente solta
    plank_specs = [
        (-0.81, 1.22, 0.03, wood_w, 0.0,    0.0),
        (-0.63, 1.27, 0.02, wood,   0.0,    0.0),
        (-0.45, 1.20, 0.04, wood_d, 0.0,    0.0),
        (-0.27, 1.29, 0.02, wood_l, 0.0,    0.0),
        (-0.09, 1.24, 0.03, wood_w, 0.0,    0.0),
        ( 0.09, 1.18, 0.03, wood,   0.0,    0.0),
        ( 0.27, 1.26, 0.04, wood_l, 0.065,  0.012),  # ligeiramente inclinada/solta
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
            # Pregos discretos nos cruzamentos com travessas superior e inferior
            for nz in (0.24, 1.06):
                box(f"nail_{i}_{nz:.2f}", (0.016, 0.010, 0.016), (px, 0.056, nz), metal_d)

    export_glb("fence_segment")


def barrel():
    """Bidão metálico industrial 200L enferrujado (~0.62 x 0.62 x 0.92 m)."""
    reset_scene()
    body_m = mat("body", "metal_rust", rough=0.88, metal=0.25)
    dark_m = mat("dark", "rust_dark", rough=0.90, metal=0.28)
    band_m = mat("band", "yellow_faded", rough=0.84, metal=0.12)
    cap_m = mat("cap", "metal_dark", rough=0.65, metal=0.45)
    oil_m = mat("oil", "black_matte", rough=0.30, metal=0.10)

    # Corpo cilíndrico (12 lados) com tampa superior reentrante (z = 0.018 .. 0.892)
    cyl("drum_body", 0.295, 0.874, (0.0, 0.0, 0.455), body_m, verts=12)

    # Faixa central pintada gasta (amarelo desbotado, ligeiramente orgulhosa sem z-fighting)
    cyl("paint_band", 0.298, 0.245, (0.0, 0.0, 0.460), band_m, verts=12)

    # Rebordo/aro inferior saliente assente exatamente em z = 0.0
    ring_z("rim_bottom", 0.0, 0.0, 0.000, 0.030, 0.275, 0.312, dark_m, verts=12)

    # Rebordo/aro superior oco deixando a tampa (z = 0.892) claramente reentrante!
    ring_z("rim_top", 0.0, 0.0, 0.882, 0.920, 0.276, 0.314, dark_m, verts=12)

    # 2 nervuras/aros de rolamento bem definidos
    for i, rz in enumerate((0.315, 0.605)):
        cone(f"rib_{i}_lo", 0.298, 0.316, 0.022, (0.0, 0.0, rz - 0.011), dark_m, verts=12)
        cone(f"rib_{i}_hi", 0.316, 0.298, 0.022, (0.0, 0.0, rz + 0.011), dark_m, verts=12)

    # 2 tampões (grande e pequeno) na tampa superior reentrante
    cyl("bung_large", 0.048, 0.026, (0.11, 0.12, 0.903), cap_m, verts=8)
    box("bung_large_bar", (0.068, 0.018, 0.014), (0.11, 0.12, 0.918), dark_m, rot_z=0.4)
    cyl("bung_small", 0.028, 0.024, (-0.13, -0.06, 0.902), cap_m, verts=6)

    # Mancha de óleo na tampa e escorrência orgânica discreta pela parede (+Y)
    cyl("oil_pool", 0.090, 0.006, (0.11, 0.15, 0.895), oil_m, verts=8)
    box("oil_rim_spill", (0.060, 0.038, 0.034), (0.07, 0.295, 0.903), oil_m, rot_z=-0.22)
    box("oil_drip_a", (0.038, 0.008, 0.20), (0.07, 0.300, 0.78), oil_m, rot_z=-0.22)
    box("oil_drip_b", (0.020, 0.008, 0.14), (0.085, 0.300, 0.62), oil_m, rot_z=-0.26)
    box("oil_drip_c", (0.016, 0.008, 0.09), (0.045, 0.302, 0.71), oil_m, rot_z=-0.16)

    export_glb("barrel")


def crate():
    """Caixote de madeira reforçado com moldura, diagonais nas 4 faces e cantoneiras."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.90)
    wood_d = mat("wood_dark", "wood_dark", rough=0.92)
    wood_l = mat("wood_light", "wood_light", rough=0.88)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.94)
    metal_d = mat("metal_dark", "metal_dark", rough=0.68, metal=0.45)

    # Corpo interior de tábuas reentrante (0.88 x 0.88 x 0.84)
    box("core_body", (0.88, 0.88, 0.84), (0.0, 0.0, 0.44), wood)
    # Frisos escuros horizontais nas tábuas interiores (dão leitura de tábuas individuais)
    for z in (0.28, 0.56):
        box(f"plank_seam_x_{z:.2f}", (0.89, 0.86, 0.014), (0.0, 0.0, z), wood_d)
        box(f"plank_seam_y_{z:.2f}", (0.86, 0.89, 0.014), (0.0, 0.0, z), wood_d)

    # 4 pilares de canto robustos (z = 0.0 .. 0.90, pegada exterior 1.00 x 1.00)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"post_{sx}_{sy}", (0.10, 0.10, 0.90), (sx * 0.45, sy * 0.45, 0.45), wood_d)

    # Travessas superior e inferior nas 4 faces
    for rz in (0.05, 0.85):
        for sy in (-1, 1):
            box(f"rail_y_{sy}_{rz:.2f}", (0.80, 0.06, 0.10), (0.0, sy * 0.47, rz), wood_d)
        for sx in (-1, 1):
            box(f"rail_x_{sx}_{rz:.2f}", (0.06, 0.80, 0.10), (sx * 0.47, 0.0, rz), wood_d)

    # Traves diagonais de reforço nas 4 faces (canto a canto dentro da moldura)
    strut("diag_front", (-0.41,  0.465, 0.09), ( 0.41,  0.465, 0.81), 0.045, 0.095, wood_w)
    strut("diag_back",  ( 0.41, -0.465, 0.09), (-0.41, -0.465, 0.81), 0.045, 0.095, wood_w)
    strut("diag_right", ( 0.465, -0.41, 0.09), ( 0.465,  0.41, 0.81), 0.045, 0.095, wood_l)
    strut("diag_left",  (-0.465,  0.41, 0.09), (-0.465, -0.41, 0.81), 0.045, 0.095, wood_l)

    # Tampa superior com 5 ripas visíveis (encaixadas dentro do rebordo superior)
    for i, ly in enumerate((-0.34, -0.17, 0.0, 0.17, 0.34)):
        m_ref = wood_l if i % 2 == 0 else wood
        box(f"lid_slat_{i}", (0.84, 0.145, 0.036), (0.0, ly, 0.878), m_ref)

    # Cantoneiras metálicas escuras nos 8 cantos
    for sx in (-1, 1):
        for sy in (-1, 1):
            # Cantos inferiores (base a z = 0.002 para não interferir com z = 0.0)
            box(f"corner_b_x_{sx}_{sy}", (0.14, 0.018, 0.11),
                (sx * 0.435, sy * 0.506, 0.057), metal_d)
            box(f"corner_b_y_{sx}_{sy}", (0.018, 0.14, 0.11),
                (sx * 0.506, sy * 0.435, 0.057), metal_d)
            # Cantos superiores
            box(f"corner_t_x_{sx}_{sy}", (0.14, 0.018, 0.11),
                (sx * 0.435, sy * 0.506, 0.848), metal_d)
            box(f"corner_t_y_{sx}_{sy}", (0.018, 0.14, 0.11),
                (sx * 0.506, sy * 0.435, 0.848), metal_d)
            box(f"corner_t_cap_{sx}_{sy}", (0.125, 0.125, 0.016),
                (sx * 0.445, sy * 0.445, 0.908), metal_d)

    export_glb("crate")


def dumpster():
    """Contentor industrial urbano com frente escalonada (+Y), tampa entreaberta e sacos."""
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

    # Dimensões do corpo oco (sem faces coplanares entre paredes/fundo):
    # X: -0.88 .. +0.88 (1.76 m; com mangas laterais: 1.92 m <= 1.95 m)
    # Y: -0.54 (traseira) .. +0.55 (frente inferior), inclinado até +0.44 no topo frontal
    # Z: 0.16 (fundo) .. 1.20 (topo traseiro) / 1.02 (topo frontal)
    wt = 0.06  # espessura das paredes

    # Paredes laterais (-X e +X) ocupam os topos exteriores completos em X (±0.82 .. ±0.88)
    side_pts = [
        (-0.54, 0.16),
        ( 0.55, 0.16),
        ( 0.55, 0.65),
        ( 0.44, 1.02),
        (-0.54, 1.20),
    ]
    for sx in (-1, 1):
        profile_x(f"wall_side_{sx}", side_pts, wt, x_center=sx * 0.85, mat_ref=body_m)

    # Fundo encaixado estritamente entre as paredes laterais (x in [-0.82, +0.82])
    box("floor", (1.64, 1.08, 0.06), (0.0, 0.005, 0.192), body_d)

    # Parede traseira (-Y) encaixada entre as paredes laterais (zero coplanaridade em X!)
    box("wall_back", (1.64, wt, 1.04), (0.0, -0.51, 0.68), body_m)

    # Parede frontal (+Y) escalonada/inclinada encaixada entre as paredes laterais!
    front_pts = [
        (0.49, 0.162),
        (0.55, 0.162),
        (0.55, 0.65),
        (0.44, 1.02),
        (0.38, 1.02),
        (0.49, 0.65),
    ]
    profile_x("wall_front", front_pts, 1.64, x_center=0.0, mat_ref=body_m)

    # Interior escuro reentrante (para profundidade realista sob a tampa aberta)
    box("inner_trash_bed", (1.60, 0.86, 0.42), (0.0, -0.03, 0.45), interior_m)
    box("inner_back", (1.60, 0.015, 0.90), (0.0, -0.47, 0.72), interior_m)

    # Rebordo superior reforçado a toda a volta
    box("rim_back", (1.82, 0.09, 0.075), (0.0, -0.525, 1.20), dark_m)
    box("rim_front", (1.82, 0.09, 0.070), (0.0, 0.435, 1.02), dark_m)
    for sx in (-1, 1):
        strut(f"rim_side_{sx}", (sx * 0.865, -0.53, 1.20), (sx * 0.865, 0.44, 1.02),
              0.085, 0.070, dark_m)

    # Nervuras verticais de reforço (frente, trás e laterais)
    for rx in (-0.54, 0.0, 0.54):
        box(f"rib_front_lo_{rx:.2f}", (0.09, 0.036, 0.44), (rx, 0.568, 0.41), body_d)
        strut(f"rib_front_hi_{rx:.2f}", (rx, 0.564, 0.64), (rx, 0.458, 0.99),
              0.09, 0.036, body_d)
        box(f"rib_back_{rx:.2f}", (0.09, 0.036, 0.92), (rx, -0.558, 0.67), body_d)

    # Mangas laterais de encaixe para empilhador/camião (x até +-0.958 -> total 1.92 m)
    for sx in (-1, 1):
        mx = sx * 0.922
        box(f"sleeve_top_{sx}", (0.076, 0.66, 0.028), (mx, -0.02, 0.79), dark_m)
        box(f"sleeve_bot_{sx}", (0.076, 0.66, 0.028), (mx, -0.02, 0.59), dark_m)
        box(f"sleeve_out_{sx}", (0.024, 0.66, 0.228), (sx * 0.952, -0.02, 0.69), dark_m)
        box(f"side_rib_{sx}", (0.024, 0.09, 0.42), (sx * 0.893, -0.34, 0.40), rust_m)

    # Barra de dobradiça traseira
    cyl("hinge_bar", 0.022, 1.72, (0.0, -0.555, 1.235), dark_m, verts=6, rot=(0.0, HALF_PI, 0.0))

    # --- 2 tampas articuladas ---
    # Inclinação do topo fechado: dz = 1.02 - 1.20 = -0.18 sobre dy = 0.98
    slope_closed = math.atan2(-0.18, 0.98)
    hinge_y, hinge_z = -0.54, 1.235

    def add_lid(prefix, cx, angle_x):
        """Tampa articulada em torno de (hinge_y, hinge_z)."""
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

    # Tampa esquerda fechada
    add_lid("lid_left", -0.44, slope_closed)
    # Tampa direita entreaberta (subindo até z ~ 1.35 m, revelando interior + 2 sacos!)
    add_lid("lid_right", 0.44, 0.095)

    # 2 sacos de lixo atados lá dentro (bem visíveis sob a tampa direita entreaberta)
    cone("bag1_bot", 0.17, 0.24, 0.28, (0.34, 0.16, 0.72), bag_a, verts=7)
    cone("bag1_top", 0.24, 0.07, 0.24, (0.34, 0.16, 0.98), bag_a, verts=7)
    cone("bag1_knot", 0.04, 0.095, 0.09, (0.35, 0.17, 1.12), bag_a, verts=6)

    cone("bag2_bot", 0.16, 0.23, 0.28, (0.58, -0.12, 0.74), bag_b, verts=7)
    cone("bag2_top", 0.23, 0.065, 0.24, (0.58, -0.12, 1.00), bag_b, verts=7)
    cone("bag2_knot", 0.035, 0.088, 0.085, (0.57, -0.10, 1.14), bag_b, verts=6)

    # 4 rodízios/rodas com suportes metálicos assentes exatamente em z = 0.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            wx, wy = sx * 0.68, sy * 0.38
            # Chapa superior + garfo do rodízio
            box(f"caster_plate_{sx}_{sy}", (0.12, 0.12, 0.025), (wx, wy, 0.152), dark_m)
            for fx in (-0.042, 0.042):
                box(f"caster_fork_{sx}_{sy}_{fx:.2f}", (0.018, 0.075, 0.095),
                    (wx + fx, wy, 0.105), dark_m)
            # Roda (r = 0.075, centro em z = 0.075 -> base exata em z = 0.000)
            cyl(f"wheel_{sx}_{sy}", 0.075, 0.056, (wx, wy, 0.075), tire_m,
                verts=8, rot=(0.0, HALF_PI, 0.0))

    export_glb("dumpster")


def bench():
    """Banco de rua/jardim em ferro fundido com braços e ripas individuais (+Y)."""
    reset_scene()
    iron = mat("iron", "metal_dark", rough=0.68, metal=0.45)
    bolt_m = mat("bolt", "chrome_worn", rough=0.45, metal=0.65)
    wood = mat("wood", "wood", rough=0.88)
    wood_l = mat("wood_light", "wood_light", rough=0.86)
    wood_w = mat("wood_weathered", "wood_weathered", rough=0.92)

    # 2 estruturas laterais em ferro fundido (x = +-0.74)
    for sx in (-1, 1):
        lx = sx * 0.74
        # Sapatas assentes exatamente em z = 0.0
        box(f"foot_f_{sx}", (0.065, 0.10, 0.025), (lx,  0.26, 0.0125), iron)
        box(f"foot_b_{sx}", (0.065, 0.10, 0.025), (lx, -0.24, 0.0125), iron)
        # Pernas frontal e traseira ligeiramente abertas
        strut(f"leg_f_{sx}", (lx,  0.255, 0.02), (lx,  0.21, 0.43), 0.046, 0.050, iron)
        strut(f"leg_b_{sx}", (lx, -0.235, 0.02), (lx, -0.18, 0.41), 0.046, 0.050, iron)
        # Longarina lateral do assento (ligeira inclinação ergonómica para trás)
        strut(f"seat_bar_{sx}", (lx, 0.24, 0.435), (lx, -0.19, 0.405), 0.044, 0.048, iron)
        # Travessa inferior lateral estilizada
        strut(f"side_brace_{sx}", (lx, 0.22, 0.20), (lx, -0.19, 0.20), 0.034, 0.036, iron)
        # Suporte inclinado do encosto
        strut(f"back_post_{sx}", (lx, -0.18, 0.405), (lx, -0.31, 0.875), 0.044, 0.048, iron)
        # Braço lateral (armrest) com poste frontal e topo plano/curvado
        strut(f"arm_post_{sx}", (lx, 0.21, 0.43), (lx, 0.19, 0.61), 0.038, 0.040, iron)
        strut(f"arm_top_{sx}", (lx, 0.21, 0.61), (lx, -0.235, 0.61), 0.052, 0.034, iron)

    # Suporte central metálico discreto sob o assento e travessa inferior entre pernas
    strut("center_seat_bar", (0.0, 0.22, 0.432), (0.0, -0.18, 0.402), 0.036, 0.038, iron)
    strut("center_back_bar", (0.0, -0.18, 0.402), (0.0, -0.30, 0.85), 0.036, 0.036, iron)
    box("cross_tie", (1.48, 0.040, 0.040), (0.0, -0.05, 0.20), iron)
    for sx in (-1, 1):
        strut(f"diag_tie_{sx}", (sx * 0.72, -0.05, 0.20), (sx * 0.36, -0.05, 0.415),
              0.028, 0.028, iron)

    # 4 ripas individuais espaçadas no assento (largura 1.80 m)
    seat_angle = -0.07  # ligeira inclinação para trás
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

    # 3 ripas individuais espaçadas no encosto (inclinadas ~16 graus para trás)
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
    """Sinal de trânsito / indicação urbana (+Y) com base, braçadeiras e 2 placas."""
    reset_scene()
    conc = mat("concrete", "concrete", rough=0.92)
    conc_d = mat("concrete_dark", "concrete_dark", rough=0.94)
    metal = mat("metal", "metal", rough=0.58, metal=0.45)
    metal_d = mat("metal_dark", "metal_dark", rough=0.68, metal=0.45)
    blue = mat("blue", "sign_blue", rough=0.55, metal=0.10)
    white = mat("white", "white_off", rough=0.55, metal=0.05)
    yellow = mat("yellow", "yellow_faded", rough=0.55, metal=0.10)
    black = mat("black", "black_matte", rough=0.75)

    # Base de betão chanfrada assente em z = 0.0 + colar metálico
    cone("base_concrete", 0.15, 0.125, 0.13, (0.0, 0.0, 0.065), conc, verts=8)
    cyl("base_collar", 0.078, 0.045, (0.0, 0.0, 0.1525), metal_d, verts=8)
    for ang in (0.0, HALF_PI, math.pi, 1.5 * math.pi):
        cyl(f"base_bolt_{ang:.2f}", 0.010, 0.018,
            (0.060 * math.cos(ang), 0.060 * math.sin(ang), 0.178), metal, verts=6)

    # Poste tubular metálico + tampa superior (altura final 2.85 m)
    cyl("pole", 0.040, 2.67, (0.0, 0.0, 1.50), metal, verts=8)
    cyl("pole_cap", 0.046, 0.028, (0.0, 0.0, 2.836), metal_d, verts=8)

    # --- Placa superior retangular azul emoldurada a branco com seta direcional (+Y) ---
    # Verso metálico + calhas de fixação + braçadeiras em torno do poste
    for cz in (2.34, 2.60):
        cyl(f"clamp_hi_{cz:.2f}", 0.050, 0.036, (0.0, 0.0, cz), metal_d, verts=8)
        box(f"rail_hi_{cz:.2f}", (0.48, 0.022, 0.030), (0.0, 0.042, cz), metal_d)
    box("plate_main_back", (0.72, 0.020, 0.44), (0.0, 0.060, 2.47), metal)
    # Borda branca
    box("plate_main_border", (0.71, 0.012, 0.43), (0.0, 0.072, 2.47), white)
    # Face azul interior
    box("plate_main_face", (0.65, 0.010, 0.37), (0.0, 0.079, 2.47), blue)
    # Seta direcional geométrica (haste + ponta triangular apontando para +X)
    box("arrow_shaft", (0.30, 0.010, 0.068), (-0.07, 0.086, 2.53), white)
    arrow_head_pts = [
        (0.06, 2.625),
        (0.24, 2.530),
        (0.06, 2.435),
    ]
    profile_y("arrow_head", arrow_head_pts, 0.010, y_center=0.086, mat_ref=white)
    # Linhas de texto/indicação estilizadas por baixo da seta
    box("sign_text_a", (0.42, 0.008, 0.032), (-0.04, 0.086, 2.385), white)
    box("sign_text_b", (0.24, 0.008, 0.026), (-0.13, 0.086, 2.335), white)

    # --- Placa secundária inferior: losango amarelo de aviso com verso metálico ---
    for cz in (1.76, 1.98):
        cyl(f"clamp_lo_{cz:.2f}", 0.050, 0.034, (0.0, 0.0, cz), metal_d, verts=8)
        box(f"rail_lo_{cz:.2f}", (0.22, 0.022, 0.028), (0.0, 0.042, cz), metal_d)
    rbox("warn_back",   (0.32, 0.018, 0.32), (0.0, 0.059, 1.87), metal,  rot=(0.0, math.pi * 0.25, 0.0))
    rbox("warn_border", (0.31, 0.010, 0.31), (0.0, 0.070, 1.87), black,  rot=(0.0, math.pi * 0.25, 0.0))
    rbox("warn_face",   (0.27, 0.010, 0.27), (0.0, 0.076, 1.87), yellow, rot=(0.0, math.pi * 0.25, 0.0))
    # Símbolo de aviso (!) no centro do losango
    box("warn_excl_bar", (0.036, 0.010, 0.125), (0.0, 0.083, 1.905), black)
    box("warn_excl_dot", (0.038, 0.010, 0.038), (0.0, 0.083, 1.805), black)

    export_glb("street_sign")


# ---------------------------------------------------------------------------
# Lote 6 (intocados neste lote) — 9 Props de Hideout e Loot
# ---------------------------------------------------------------------------
def generator():
    reset_scene()
    metal = mat("metal_dark", "metal_dark", rough=0.7, metal=0.3)
    paint = mat("paint", "yellow_faded", rough=0.75, metal=0.1)
    rust = mat("rust", "metal_rust", rough=0.9, metal=0.2)
    dark = mat("dark", "black_matte", rough=0.85)
    box("frame", (1.3, 0.75, 0.12), (0, 0, 0.06), metal)
    box("body", (1.2, 0.65, 0.75), (0, 0, 0.5), paint)
    box("grille", (0.55, 0.04, 0.42), (-0.28, 0.33, 0.52), dark)
    box("panel", (0.34, 0.06, 0.3), (0.34, 0.34, 0.55), dark)
    cyl("tank", 0.18, 0.9, (-0.05, 0, 0.97), rust, verts=10, rot=(0, HALF_PI, 0))
    cyl("exhaust", 0.05, 0.55, (0.48, -0.22, 1.05), metal, verts=8)
    for x in (-0.5, 0.5):
        cyl(f"wheel_{x}", 0.15, 0.08, (x, -0.4, 0.15), dark,
            verts=8, rot=(0, HALF_PI, 0))
    export_glb("generator")


def water_collector():
    reset_scene()
    body = mat("body", "sign_blue", rough=0.85, metal=0.15)
    metal = mat("metal", "metal", rough=0.7, metal=0.3)
    dark = mat("dark", "metal_dark", rough=0.7, metal=0.3)
    wood = mat("wood", "wood")
    box("pallet", (0.85, 0.85, 0.08), (0, 0, 0.04), wood)
    cyl("drum", 0.32, 0.95, (0, 0, 0.555), body, verts=12)
    cyl("rib_a", 0.335, 0.05, (0, 0, 0.85), dark, verts=12)
    cyl("rib_b", 0.335, 0.05, (0, 0, 0.4), dark, verts=12)
    cone("funnel", 0.5, 0.14, 0.32, (0, 0, 1.19), metal, verts=12)
    cyl("tap", 0.035, 0.2, (0, 0.4, 0.28), dark, verts=6, rot=(HALF_PI, 0, 0))
    export_glb("water_collector")


def gpu_rig():
    reset_scene()
    frame = mat("frame", "metal_dark", rough=0.6, metal=0.4)
    shelf = mat("shelf", "metal", rough=0.7, metal=0.3)
    gpu = mat("gpu", "black_matte", rough=0.6)
    fan = mat("fan", "concrete_dark", rough=0.6)
    led = mat("led", "plant", rough=0.4)
    for x in (-0.36, 0.36):
        for y in (-0.28, 0.28):
            box(f"post_{x}_{y}", (0.06, 0.06, 1.38), (x, y, 0.69), frame)
    for z in (0.3, 0.75, 1.2):
        box(f"shelf_{z}", (0.78, 0.62, 0.05), (0, 0, z), shelf)
        gz = z + 0.025 + 0.09
        box(f"gpu_{z}", (0.56, 0.28, 0.14), (0, 0.05, gz), gpu)
        for x in (-0.14, 0.14):
            cyl(f"fan_{z}_{x}", 0.095, 0.03, (x, 0.2, gz), fan,
                verts=8, rot=(HALF_PI, 0, 0))
        box(f"led_{z}", (0.4, 0.02, 0.03), (0, 0.2, gz + 0.085), led)
    export_glb("gpu_rig")


def workbench():
    reset_scene()
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    wood_l = mat("wood_light", "wood_light")
    metal = mat("metal", "metal", rough=0.6, metal=0.4)
    dark = mat("dark", "metal_dark", rough=0.7, metal=0.3)
    box("top", (2.0, 0.8, 0.09), (0, 0, 0.92), wood_l)
    for x in (-0.92, 0.92):
        for y in (-0.33, 0.33):
            box(f"leg_{x}_{y}", (0.1, 0.1, 0.88), (x, y, 0.44), wood_d)
    box("shelf", (1.78, 0.62, 0.05), (0, 0, 0.3), wood)
    box("backboard", (1.9, 0.05, 0.6), (0, -0.38, 1.28), wood_d)
    box("vise_body", (0.22, 0.3, 0.18), (-0.68, 0.12, 1.05), metal)
    box("vise_jaw", (0.24, 0.1, 0.22), (-0.68, 0.3, 1.07), dark)
    box("toolbox", (0.45, 0.25, 0.22), (0.55, -0.15, 1.08), dark)
    export_glb("workbench")


def garden_plot():
    reset_scene()
    wood = mat("wood", "wood")
    soil = mat("soil", "soil", rough=0.98)
    plant = mat("plant", "plant", rough=0.9)
    stem = mat("stem", "moss", rough=0.9)
    for y in (-0.54, 0.54):
        box(f"frame_y_{y}", (2.0, 0.12, 0.3), (0, y, 0.15), wood)
    for x in (-0.94, 0.94):
        box(f"frame_x_{x}", (0.12, 0.96, 0.3), (x, 0, 0.15), wood)
    box("soil", (1.76, 0.96, 0.24), (0, 0, 0.12), soil)
    for ix, x in enumerate((-0.55, 0.0, 0.55)):
        for iy, y in enumerate((-0.3, 0.0, 0.3)):
            box(f"stem_{ix}_{iy}", (0.06, 0.06, 0.14), (x, y, 0.31), stem)
            box(f"plant_{ix}_{iy}", (0.2, 0.2, 0.2), (x, y, 0.46), plant, rot_z=0.4 * (ix + iy))
    export_glb("garden_plot")


def radio():
    reset_scene()
    dark = mat("dark", "black_matte", rough=0.7)
    metal = mat("metal", "metal", rough=0.6, metal=0.4)
    panel = mat("panel", "metal_dark", rough=0.6, metal=0.3)
    white = mat("white", "white_off", rough=0.5)
    box("body", (0.5, 0.28, 0.22), (0, 0, 0.11), dark)
    box("front", (0.44, 0.04, 0.17), (0, 0.145, 0.115), panel)
    cyl("dial", 0.05, 0.03, (-0.13, 0.17, 0.115), white, verts=8, rot=(HALF_PI, 0, 0))
    box("speaker", (0.2, 0.02, 0.12), (0.08, 0.165, 0.115), metal)
    box("handle", (0.3, 0.05, 0.04), (0, 0, 0.25), metal)
    cyl("antenna", 0.014, 0.95, (0.2, -0.06, 0.68), metal, verts=6, rot=(0, 0.16, 0))
    export_glb("radio")


def safe():
    reset_scene()
    dark = mat("dark", "metal_dark", rough=0.65, metal=0.4)
    door_m = mat("door", "metal", rough=0.6, metal=0.4)
    white = mat("white", "white_off", rough=0.5)
    box("body", (0.7, 0.65, 0.75), (0, 0, 0.375), dark)
    box("door", (0.62, 0.06, 0.67), (0, 0.335, 0.375), door_m)
    cyl("dial", 0.09, 0.05, (0.12, 0.39, 0.45), white, verts=10, rot=(HALF_PI, 0, 0))
    box("handle", (0.05, 0.07, 0.26), (-0.14, 0.39, 0.38), dark)
    box("hinge_a", (0.05, 0.08, 0.12), (-0.31, 0.36, 0.6), dark)
    box("hinge_b", (0.05, 0.08, 0.12), (-0.31, 0.36, 0.16), dark)
    export_glb("safe")


def chest():
    reset_scene()
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    metal = mat("metal", "metal", rough=0.6, metal=0.4)
    box("base", (0.95, 0.55, 0.42), (0, 0, 0.21), wood)
    tbox("lid", (0.99, 0.59, 0.14), (0, 0.01, 0.5), wood_d, rot=(0.16, 0, 0))
    for x in (-0.36, 0.36):
        box(f"band_{x}", (0.07, 0.57, 0.44), (x, 0, 0.21), metal)
    box("latch", (0.12, 0.05, 0.15), (0, 0.29, 0.43), metal)
    export_glb("chest")


def loot_bag():
    reset_scene()
    bag = mat("bag", "tarp", rough=0.9)
    strap = mat("strap", "black_matte", rough=0.9)
    metal = mat("metal", "metal", rough=0.6, metal=0.4)
    box("body", (0.85, 0.42, 0.36), (0, 0, 0.2), bag)
    for x in (-0.44, 0.44):
        cyl(f"end_{x}", 0.19, 0.14, (x, 0, 0.2), bag, verts=10, rot=(0, HALF_PI, 0))
    for x in (-0.2, 0.2):
        box(f"strap_{x}", (0.07, 0.44, 0.38), (x, 0, 0.2), strap)
    box("handle", (0.32, 0.06, 0.05), (0, 0, 0.41), strap)
    box("zip", (0.68, 0.05, 0.025), (0, 0, 0.385), metal)
    export_glb("loot_bag")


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
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv if argv else list(PROPS.keys())
    unknown = [n for n in names if n not in PROPS]
    if unknown:
        print(f"[zm] ERRO: props desconhecidos: {', '.join(unknown)}", file=sys.stderr)
        sys.exit(1)
    for name in names:
        PROPS[name]()
    print(f"[zm] props concluídos ({len(names)})")


if __name__ == "__main__":
    main()
