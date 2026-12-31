"""Zona Morta — gerador de personagens, armas e itens de loot (low-poly, flat shading).

Uso (headless, a partir da raiz do projeto):
    blender --background --python blender/chars/generate.py
    blender --background --python blender/chars/generate.py -- survivor pistol medkit   # so alguns

Convencoes:
  * 1 unidade = 1 metro. Personagens ~1.75 m (boss ~2.15 m), origem no centro da base (z=0 no chao).
  * Itens de loot: origem no centro da base (z=0 no chao).
  * Armas: origem no punho / centro de massa, cano ao longo de -Y em Blender (= +Z em glTF/Three.js).
  * Personagens olham para -Y em Blender (= +Z em glTF/Three.js).
  * Cores por material Principled BSDF (roughness alto, sem texturas), flat shading, <1200 tris.
  * Exporta para assets/models/<nome>.glb (nomes snake_case).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "assets", "models")

# ---------------------------------------------------------------------------
# Materiais (sRGB hex, roughness, metallic)
# ---------------------------------------------------------------------------
SPECS = {
    # neutros / metal
    "black": ("#17181a", 0.92, 0.0),
    "dark": ("#24272b", 0.90, 0.0),
    "gunmetal": ("#3a3e44", 0.72, 0.35),
    "steel": ("#6b7178", 0.62, 0.45),
    "steel_light": ("#9aa1a6", 0.55, 0.50),
    "rust": ("#8a4b2a", 0.92, 0.10),
    "rust_dark": ("#5e3520", 0.95, 0.05),
    "wood": ("#6b4f36", 0.90, 0.0),
    "wood_dark": ("#4a3524", 0.90, 0.0),
    "wood_light": ("#8f6e4c", 0.90, 0.0),
    "brass": ("#b08a3e", 0.60, 0.55),
    "gold": ("#c9a13b", 0.50, 0.60),
    "copper": ("#a8643c", 0.52, 0.65),
    "lens": ("#ddd29a", 0.30, 0.08),
    "blue_dark": ("#2b4e6b", 0.78, 0.0),
    # tecidos
    "charcoal": ("#262b2f", 0.94, 0.0),
    "charcoal_dark": ("#1a1d20", 0.94, 0.0),
    "olive": ("#4b5340", 0.94, 0.0),
    "olive_dark": ("#363c2e", 0.94, 0.0),
    "moss": ("#56633f", 0.94, 0.0),
    "moss_dark": ("#3d4a30", 0.94, 0.0),
    "khaki": ("#6b5a42", 0.94, 0.0),
    "brown": ("#3a2f2a", 0.94, 0.0),
    "brown_light": ("#5a4634", 0.94, 0.0),
    "rust_cloth": ("#7a4226", 0.94, 0.0),
    "gray_cloth": ("#4b5550", 0.94, 0.0),
    "dirty_white": ("#8d8a80", 0.94, 0.0),
    "apron": ("#8a8578", 0.94, 0.0),
    "offwhite": ("#c8c4b6", 0.94, 0.0),
    "paper": ("#d6d0bc", 0.92, 0.0),
    "med_white": ("#d8d6cc", 0.85, 0.0),
    "red": ("#8e2f28", 0.85, 0.0),
    "blood": ("#6a2420", 0.70, 0.0),
    # pele
    "skin": ("#c39a7c", 0.88, 0.0),
    "skin_tan": ("#b98f70", 0.88, 0.0),
    "z_skin_a": ("#7f9070", 0.88, 0.0),
    "z_skin_b": ("#9aa58a", 0.88, 0.0),
    "z_skin_c": ("#8fa3a0", 0.88, 0.0),
    "boss_skin": ("#8a9a84", 0.88, 0.0),
    # varios
    "plastic_blue": ("#4a6472", 0.80, 0.0),
    "screen": ("#3f6f7a", 0.45, 0.0),
    "yellow": ("#c9a83e", 0.75, 0.0),
    "leaf": ("#5e7042", 0.92, 0.0),
    "purple_bud": ("#5f4a6b", 0.90, 0.0),
    "soil": ("#3a2e24", 0.96, 0.0),
    "pot": ("#6e4a34", 0.92, 0.0),
    "tape": ("#2a2c2e", 0.88, 0.0),
    "rubber": ("#1c1d1f", 0.96, 0.0),
    "gpu_shroud": ("#2c3034", 0.80, 0.10),
    "battery": ("#2a2d31", 0.85, 0.0),
    "mask": ("#1e2022", 0.94, 0.0),
    # crafting lote 8
    "pcb_green": ("#264c38", 0.72, 0.05),
    "duct_silver": ("#838a91", 0.56, 0.32),
    "glass_amber": ("#6e3b18", 0.22, 0.06),
    "enamel_blue": ("#2f4c5e", 0.46, 0.14),
    "stew": ("#5c2f18", 0.54, 0.0),
    "carrot": ("#b86328", 0.80, 0.0),
    # craftaveis / mods lote 9
    "blueprint_blue": ("#24496e", 0.88, 0.0),
    "glass_green": ("#294630", 0.20, 0.05),
    "optic_lens": ("#3a8a96", 0.14, 0.15),
    "fuel_amber": ("#8c4a14", 0.24, 0.04),
}

_mats = {}


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def get_mat(name):
    if name in _mats:
        return _mats[name]
    hexcol, rough, metal = SPECS[name]
    h = hexcol.lstrip("#")
    r, g, b = (_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))
    m = bpy.data.materials.new("zm_" + name)
    if m.node_tree is None:
        m.use_nodes = True
    bsdf = None
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            bsdf = n
            break
    if bsdf is None:
        bsdf = m.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        m.node_tree.links.new(bsdf.outputs[0], out.inputs[0])
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    m.diffuse_color = (r, g, b, 1.0)
    _mats[name] = m
    return m


# ---------------------------------------------------------------------------
# Primitivas (centradas na origem)
# ---------------------------------------------------------------------------
def box(sx, sy, sz):
    x, y, z = sx / 2.0, sy / 2.0, sz / 2.0
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
         (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, f


def tbox(sx0, sy0, sx1, sy1, h, ox=0.0, oy=0.0):
    """Tronco de pirâmide: base (sx0, sy0) em -h/2, topo (sx1, sy1) em +h/2 deslocado (ox, oy)."""
    z0, z1 = -h / 2.0, h / 2.0
    a, b = sx0 / 2.0, sy0 / 2.0
    c, d = sx1 / 2.0, sy1 / 2.0
    v = [(-a, -b, z0), (a, -b, z0), (a, b, z0), (-a, b, z0),
         (ox - c, oy - d, z1), (ox + c, oy - d, z1), (ox + c, oy + d, z1), (ox - c, oy + d, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, f


def cyl(r0, r1, h, seg=8, cap=True):
    v, f = [], []
    for i in range(seg):
        a = 2.0 * math.pi * i / seg
        v.append((r0 * math.cos(a), r0 * math.sin(a), -h / 2.0))
    for i in range(seg):
        a = 2.0 * math.pi * i / seg
        v.append((r1 * math.cos(a), r1 * math.sin(a), h / 2.0))
    for i in range(seg):
        j = (i + 1) % seg
        f.append((i, j, seg + j, seg + i))
    if cap:
        f.append(tuple(reversed(range(seg))))
        f.append(tuple(range(seg, 2 * seg)))
    return v, f


def ring(seg, r_out, r_in, w):
    """Anel (pneu) com eixo ao longo de X."""
    v, f = [], []
    for i in range(seg):
        a = 2.0 * math.pi * i / seg
        ca, sa = math.cos(a), math.sin(a)
        for x, r in ((-w / 2.0, r_out), (-w / 2.0, r_in), (w / 2.0, r_out), (w / 2.0, r_in)):
            v.append((x, r * ca, r * sa))
    for i in range(seg):
        j = (i + 1) % seg
        a, c = i * 4, j * 4
        f.append((a + 0, c + 0, c + 2, a + 2))
        f.append((a + 1, a + 3, c + 3, c + 1))
        f.append((a + 0, a + 1, c + 1, c + 0))
        f.append((a + 2, c + 2, c + 3, a + 3))
    return v, f


def tube(r_out, r_in, h, seg=12):
    """Cilindro oco fechado (manifold) ao longo de Z."""
    v, f = [], []
    hz = h / 2.0
    for i in range(seg):
        a = 2.0 * math.pi * i / seg
        ca, sa = math.cos(a), math.sin(a)
        v.append((r_out * ca, r_out * sa, -hz))
        v.append((r_in * ca, r_in * sa, -hz))
        v.append((r_out * ca, r_out * sa, hz))
        v.append((r_in * ca, r_in * sa, hz))
    for i in range(seg):
        j = (i + 1) % seg
        a, c = i * 4, j * 4
        f.append((a + 0, c + 0, c + 2, a + 2))  # exterior
        f.append((a + 1, a + 3, c + 3, c + 1))  # interior
        f.append((a + 0, a + 1, c + 1, c + 0))  # fundo
        f.append((a + 2, c + 2, c + 3, a + 3))  # topo
    return v, f


def loft(rings, cap_start=True, cap_end=True):
    """Liga uma sequência de anéis 3D com o mesmo nº de vértices numa malha fechada."""
    n = len(rings[0])
    v = [p for ring_pts in rings for p in ring_pts]
    f = []
    for r in range(len(rings) - 1):
        b0, b1 = r * n, (r + 1) * n
        for i in range(n):
            j = (i + 1) % n
            f.append((b0 + i, b0 + j, b1 + j, b1 + i))
    if cap_start:
        f.append(tuple(reversed(range(n))))
    if cap_end:
        off = (len(rings) - 1) * n
        f.append(tuple(range(off, off + n)))
    return v, f


def lathe(profile_rz, seg=12):
    """Sólido de revolução fechado em torno de Z a partir de pares (r, z).
    Suporta r=0 no primeiro ou último ponto para pontas cónicas."""
    v, f = [], []
    ring_starts = []
    for idx, (r, z) in enumerate(profile_rz):
        if r <= 1e-6:
            ring_starts.append(("apex", len(v)))
            v.append((0.0, 0.0, z))
        else:
            ring_starts.append(("ring", len(v)))
            for i in range(seg):
                a = 2.0 * math.pi * i / seg
                v.append((r * math.cos(a), r * math.sin(a), z))
    for k in range(len(ring_starts) - 1):
        t0, s0 = ring_starts[k]
        t1, s1 = ring_starts[k + 1]
        if t0 == "ring" and t1 == "ring":
            for i in range(seg):
                j = (i + 1) % seg
                f.append((s0 + i, s0 + j, s1 + j, s1 + i))
        elif t0 == "apex" and t1 == "ring":
            for i in range(seg):
                j = (i + 1) % seg
                f.append((s0, s1 + j, s1 + i))
        elif t0 == "ring" and t1 == "apex":
            for i in range(seg):
                j = (i + 1) % seg
                f.append((s0 + i, s0 + j, s1))
    if ring_starts[0][0] == "ring":
        s0 = ring_starts[0][1]
        f.append(tuple(reversed(range(s0, s0 + seg))))
    if ring_starts[-1][0] == "ring":
        sn = ring_starts[-1][1]
        f.append(tuple(range(sn, sn + seg)))
    return v, f


def leaf_geo(length, width, arch=0.014, thick=0.004):
    """Folha facetada pontiaguda com nervura central: base na origem, ponta em +Y."""
    hw = width * 0.5
    ht = thick * 0.5
    v = [
        (0.0, 0.0, 0.0),                         # 0 base
        (-hw * 0.65, length * 0.28, arch * 0.55),  # 1 esq baixa
        (hw * 0.65, length * 0.28, arch * 0.55),   # 2 dir baixa
        (0.0, length * 0.48, arch + ht),          # 3 topo nervura
        (0.0, length * 0.48, arch - ht),          # 4 fundo nervura
        (-hw, length * 0.60, arch * 0.72),        # 5 esq larga
        (hw, length * 0.60, arch * 0.72),         # 6 dir larga
        (0.0, length, arch * 0.15),               # 7 ponta
    ]
    f = [
        (0, 1, 3), (0, 3, 2), (1, 5, 3), (3, 6, 2), (5, 7, 3), (3, 7, 6),
        (0, 4, 1), (0, 2, 4), (1, 4, 5), (4, 2, 6), (5, 4, 7), (4, 6, 7),
    ]
    return v, f


# ---------------------------------------------------------------------------
# Builder: acumula geometria e produz um unico objeto/mesh
# ---------------------------------------------------------------------------
class Builder:
    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.fmats = []
        self.matnames = []

    def _midx(self, m):
        if m not in self.matnames:
            self.matnames.append(m)
        return self.matnames.index(m)

    def add(self, geo, m, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
        v, f = geo
        M = (Matrix.Translation(loc)
             @ Euler([math.radians(a) for a in rot], "XYZ").to_matrix().to_4x4()
             @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0)))
        if parent is not None:
            M = parent @ M
        base = len(self.verts)
        self.verts.extend(tuple(M @ Vector(p)) for p in v)
        mi = self._midx(m)
        for face in f:
            self.faces.append(tuple(base + i for i in face))
            self.fmats.append(mi)

    def transform_all(self, M):
        self.verts = [tuple(M @ Vector(p)) for p in self.verts]

    def finish(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        for mn in self.matnames:
            mesh.materials.append(get_mat(mn))
        for p, mi in zip(mesh.polygons, self.fmats):
            p.material_index = mi
            p.use_smooth = False
        mesh.validate()
        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj


def seg(b, p1, p2, w, d, m, w2=None, d2=None, roll=0.0):
    """Segmento em caixa (tronco de piramide) de p1 a p2; w/d = largura/profundidade."""
    p1, p2 = Vector(p1), Vector(p2)
    axis = p2 - p1
    L = axis.length
    geo = tbox(w, d, w if w2 is None else w2, d if d2 is None else d2, L)
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
    M = (Matrix.Translation((p1 + p2) / 2.0) @ q.to_matrix().to_4x4()
         @ Matrix.Rotation(math.radians(roll), 4, "Z"))
    v, f = geo
    base = len(b.verts)
    b.verts.extend(tuple(M @ Vector(p)) for p in v)
    mi = b._midx(m)
    for face in f:
        b.faces.append(tuple(base + i for i in face))
        b.fmats.append(mi)


def frame(p, direction, up=(0, 0, 1)):
    """Matriz local: origem p, +Y = direction, +Z ~ up."""
    y = Vector(direction).normalized()
    z = Vector(up)
    x = y.cross(z)
    if x.length < 1e-4:
        x = Vector((1, 0, 0))
    x.normalize()
    z = x.cross(y).normalized()
    return Matrix(((x.x, y.x, z.x, p[0]),
                   (x.y, y.y, z.y, p[1]),
                   (x.z, y.z, z.z, p[2]),
                   (0, 0, 0, 1)))


# ---------------------------------------------------------------------------
# Humanoide base (olha para -Y em Blender)
# ---------------------------------------------------------------------------
def part(b, bone):
    """Marca o início de um grupo rígido antes de juntar a malha."""
    b.parts.append((len(b.verts), bone))


def profile(*rows, n=6):
    """Anéis elípticos (altura, raio lateral, profundidade, desvio frontal)."""
    angles = [math.tau * (i + .5) / n for i in range(n)]
    return loft([[(rx * math.sin(a), y + ry * math.cos(a) / math.cos(math.pi / n), z)
                  for a in angles] for z, rx, ry, y in rows])


def humanoid(b, C, pose=None):
    pose = pose or {}
    b.parts = []
    b.joints = {}
    bulk = pose.get("bulk", 1.0)
    lean = pose.get("lean", 0.0)
    shw = pose.get("shoulder_w", .50)
    lx = pose.get("leg_x", .105)
    top, pants, boots, skin = C["top"], C["pants"], C["boots"], C["skin"]
    lean_y = lean * .8

    for side, k in ((-1, "L"), (1, "R")):
        x = side * lx
        hip, knee, ankle = (x, 0, .94), (x, 0, .52), (x, 0, .12)
        b.joints["Thigh." + k] = hip, knee, "Hips"
        b.joints["Shin." + k] = knee, ankle, "Thigh." + k
        part(b, "Thigh." + k)
        b.add(profile((.46, .052, .05, 0), (.54, .076, .075, 0),
                      (.83, .099, .109, .006), (.97, .082, .09, 0), n=5),
              pants, loc=(x, 0, 0), scale=(bulk, bulk, 1))
        part(b, "Shin." + k)
        b.add(profile((.14, .054, .055, 0), (.35, .074, .079, .014),
                      (.52, .072, .077, 0), (.565, .05, .048, 0), n=5),
              C.get("shin" + k, C.get("shins", pants)), loc=(x, 0, 0), scale=(bulk, bulk, 1))
        b.add(profile((0, .076, .141, -.047), (.035, .076, .141, -.047)),
              "charcoal_dark", loc=(x, 0, 0), scale=(bulk, 1, 1))
        b.add(profile((.032, .075, .14, -.047), (.087, .072, .13, -.047),
                      (.145, .066, .078, .006), (.21, .071, .078, .006)),
              boots, loc=(x, 0, 0), scale=(bulk, 1, 1))

    part(b, "Hips")
    b.add(profile((.845, .166, .094, 0), (.93, .196, .119, 0), (1.055, .16, .10, 0)),
          pants, scale=(bulk, bulk, 1))
    part(b, "Spine")
    b.add(profile((.975, .184, .11, lean * .4), (1.09, .169, .114, lean * .5),
                  (1.246, .20, .12, lean * .7)), top, scale=(bulk, bulk, 1))
    part(b, "Chest")
    b.add(profile((1.145, .172, .111, lean * .55), (1.35, shw * .46, .132, lean_y),
                  (1.435, shw * .49, .113, lean_y), (1.50, .115, .085, lean_y)),
          top, scale=(bulk, bulk, 1))
    b.add(cyl(.07 * bulk, .055 * bulk, .16, 6), skin, loc=(0, lean_y - .01, 1.51))
    part(b, "Head")
    hx0, hy0, hz0 = pose.get("head_pos", (0, 0, 0))
    hc = (hx0, lean_y - .01 + hy0, 1.635 + hz0)
    Mh = Matrix.Translation(hc) @ Euler([math.radians(a) for a in pose.get("head_rot", (0, 0, 0))]).to_matrix().to_4x4()
    b.add(profile((-.115, .058, .059, -.043), (-.047, .092, .10, -.01),
                  (.065, .106, .11, .002), (.122, .078, .083, .009), n=8), skin, parent=Mh)
    b.add(tbox(.035, .037, .017, .017, .06), skin, loc=(0, -.113, -.011), parent=Mh)
    for s in (-1, 1):
        b.add(box(.037, .014, .02), C.get("eyes", "black"), loc=(s*.045, -.108, .016), parent=Mh)
        b.add(box(.069, .017, .016), skin, loc=(s*.039, -.11, .035), rot=(0, -s*9, 0), parent=Mh)
        b.add(tbox(.018, .029, .028, .04, .055), skin, loc=(s*.095, 0, -.012), parent=Mh)
    if C.get("hair"):
        b.add(profile((.068, .111, .117, .005), (.125, .104, .11, .006),
                      (.156, .068, .079, .014)), C["hair"], parent=Mh)
        b.add(tbox(.152, .045, .184, .081, .127), C["hair"], loc=(0, .078, .025), parent=Mh)

    for side, k in ((-1, "L"), (1, "R")):
        sh = Vector(pose.get("sh" + k, (side * (shw / 2 + .005) * bulk, lean_y, 1.40)))
        el = Vector(pose.get("el" + k, sh + Vector((side * .024, 0, -.30))))
        ha = Vector(pose.get("ha" + k, el + Vector((0, 0, -.27))))
        b.joints["UpperArm." + k] = sh, el, "Chest"
        b.joints["Forearm." + k] = el, ha, "UpperArm." + k
        sleeve = C.get("sleeve" + k, top)
        for bone, start, end, mat, radii in (
                ("UpperArm.", sh, el, sleeve, (.046, .087, .063, .036)),
                ("Forearm.", el, ha, C.get("fore" + k, sleeve), (.04, .065, .042, .035))):
            part(b, bone + k)
            axis = end - start
            M = Matrix.Translation(start) @ Vector((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix().to_4x4()
            heights = (-.064 if start == sh else -.043, .033, axis.length - .012, axis.length + .038)
            b.add(profile(*[(z, r, r*1.07, 0) for z, r in zip(heights, radii)], n=5),
                  mat, scale=(bulk, bulk, 1), parent=M)
        hand = C.get("hands", skin)
        b.add(tbox(.078, .094, .068, .076, .112), hand, loc=(0, 0, axis.length+.047), parent=M)
        b.add(box(.034, .047, .065), hand, loc=(-side*.038, -.027, axis.length+.032), parent=M)
    part(b, "Chest")
    return Mh


# ===========================================================================
# PERSONAGENS
# ===========================================================================
def torso_surface(z, bulk=1.0, lean=0.0):
    """Retorna (y_front, y_back, rx_front, rx_back) na superficie do tronco em z in [1.00, 1.47]."""
    t = max(0.0, min(1.0, (z - 1.00) / 0.47))
    yc = lean * (0.4 + 0.6 * t)
    hd = (0.11 + 0.015 * t) * bulk
    dy_f = lean * 0.6 - 0.015 * bulk
    dy_b = lean * 0.6 + 0.015 * bulk
    rx_f = -math.degrees(math.atan2(dy_f, 0.47))
    rx_b = -math.degrees(math.atan2(dy_b, 0.47))
    return yc - hd, yc + hd, rx_f, rx_b


def build_survivor(b):
    """Jogador: sobretudo escuro, cachecol verde musgo, mochila pequena."""
    C = dict(top="charcoal", pants="dark", boots="black", skin="skin", hair="wood_dark", eyes="black")
    Mh = humanoid(b, C, dict(shoulder_w=0.50))
    part(b, "Hips")
    # sobretudo: abas laterais/traseira ate ao joelho
    b.add(tbox(0.42, 0.08, 0.38, 0.08, 0.48), "charcoal", loc=(0, 0.115, 0.71))
    for s in (-1, 1):
        part(b, "Thigh." + ("R" if s > 0 else "L"))
        b.add(tbox(0.08, 0.24, 0.09, 0.26, 0.46), "charcoal", loc=(s * 0.165, 0.0, 0.72))
        part(b, "Chest")
        b.add(box(0.10, 0.03, 0.44), "charcoal", loc=(s * 0.115, -0.125, 1.16))
        b.add(box(0.07, 0.022, 0.20), "charcoal_dark", loc=(s * 0.10, -0.146, 1.33))
    # camisa interior
    b.add(box(0.09, 0.02, 0.42), "dark", loc=(0, -0.118, 1.17))
    part(b, "Hips")
    # cinto e fivela
    b.add(box(0.39, 0.265, 0.055), "brown_light", loc=(0, 0, 1.00))
    b.add(box(0.06, 0.02, 0.06), "brass", loc=(0, -0.137, 1.00))
    part(b, "Chest")
    # gola, cachecol e capuz caido
    b.add(tbox(0.30, 0.26, 0.36, 0.28, 0.10), "charcoal", loc=(0, 0, 1.49))
    b.add(box(0.25, 0.245, 0.08), "moss", loc=(0, -0.01, 1.50))
    b.add(box(0.09, 0.04, 0.30), "moss", loc=(-0.075, -0.148, 1.33))
    b.add(tbox(0.30, 0.12, 0.24, 0.10, 0.16), "charcoal_dark", loc=(0, 0.16, 1.44))
    # mochila e alcas (encostada as costas sem folga)
    b.add(tbox(0.30, 0.16, 0.27, 0.14, 0.36), "brown", loc=(0, 0.185, 1.21))
    b.add(box(0.22, 0.05, 0.14), "brown_light", loc=(0, 0.27, 1.14))
    b.add(box(0.30, 0.17, 0.05), "charcoal_dark", loc=(0, 0.185, 1.37))
    for s in (-1, 1):
        b.add(box(0.04, 0.025, 0.34), "brown", loc=(s * 0.14, -0.136, 1.28))
    part(b, "Head")
    # barba por fazer (local a cabeca, assente no queixo)
    b.add(box(0.168, 0.022, 0.055), "wood_dark", loc=(0, -0.110, -0.070), parent=Mh)


def build_zombie_a(b):
    """Zombie classico: camisa cinzenta rasgada, bracos esticados, pele verde-cinzenta."""
    C = dict(top="gray_cloth", pants="dark", boots="black", skin="z_skin_a", hair="brown",
             eyes="blood", hands="z_skin_a")
    pose = dict(
        shoulder_w=0.48, lean=0.03,
        head_rot=(12, 0, 10), head_pos=(0.01, -0.02, -0.01),
    )
    Mh = humanoid(b, C, pose)
    yf_107, _, rxf, _ = torso_surface(1.07, 1.0, 0.03)
    yf_116, _, _, _ = torso_surface(1.16, 1.0, 0.03)
    yf_131, _, _, _ = torso_surface(1.31, 1.0, 0.03)
    yf_100, _, _, _ = torso_surface(1.00, 1.0, 0.03)
    # rasgo na camisa (pele exposta, assente na superficie)
    b.add(box(0.14, 0.014, 0.10), "z_skin_a", loc=(0.05, yf_107 - 0.002, 1.07), rot=(rxf, 8, 0))
    b.add(box(0.06, 0.014, 0.14), "z_skin_a", loc=(-0.115, yf_116 - 0.002, 1.16), rot=(rxf, -6, 0))
    # sangue no peito e na boca
    b.add(box(0.13, 0.014, 0.09), "blood", loc=(0.07, yf_131 - 0.002, 1.31), rot=(rxf, 14, 0))
    part(b, "Head")
    b.add(box(0.09, 0.014, 0.035), "blood", loc=(0.0, -0.116, -0.062), parent=Mh)
    part(b, "Spine")
    # bainha rasgada
    b.add(box(0.13, 0.016, 0.05), "gray_cloth", loc=(0, yf_100 - 0.003, 1.02), rot=(rxf, 0, 0))


def build_zombie_b(b):
    """Zombie robusto e corcundo: casaco castanho, calcao verde-escuro, careca."""
    C = dict(top="rust_cloth", pants="olive_dark", boots="black", skin="z_skin_b", hair=None,
             eyes="black", hands="z_skin_b", foreR="z_skin_b")
    pose = dict(
        shoulder_w=0.62, bulk=1.18, lean=0.07,
        head_rot=(20, 0, -6), head_pos=(0.0, -0.02, 0.02),
    )
    humanoid(b, C, pose)
    yf_120, yb_120, rxf, rxb = torso_surface(1.20, 1.18, 0.07)
    # corcunda
    b.add(tbox(0.36, 0.18, 0.22, 0.12, 0.28), "rust_cloth", loc=(0, 0.20, 1.43))
    # sangue na barriga e na mao
    b.add(box(0.24, 0.014, 0.14), "blood", loc=(-0.06, yf_120 - 0.002, 1.20), rot=(rxf, -10, 0))
    part(b, "Forearm.R")
    b.add(box(0.11, 0.12, 0.05), "blood", loc=(0.39, 0.056, 0.785))
    part(b, "Spine")
    # remendo nas costas (assente na superficie traseira do tronco)
    b.add(box(0.12, 0.014, 0.11), "brown", loc=(0.10, yb_120 + 0.002, 1.20), rot=(rxb, 12, 0))


def build_zombie_c(b):
    """Zombie corredor: magro, inclinado, camisa clara suja, um braco esticado."""
    C = dict(top="dirty_white", pants="dark", boots="black", skin="z_skin_c", hair="black",
             eyes="blood", hands="z_skin_c", foreR="z_skin_c")
    pose = dict(
        shoulder_w=0.46, bulk=0.88, lean=0.12,
        head_rot=(8, 0, -8), head_pos=(0, -0.02, 0),
    )
    Mh = humanoid(b, C, pose)
    yf_128, _, rxf, _ = torso_surface(1.28, 0.88, 0.12)
    yf_110, _, _, _ = torso_surface(1.10, 0.88, 0.12)
    yf_101, _, _, _ = torso_surface(1.01, 0.88, 0.12)
    # sangue a escorrer pela camisa (compensando lean) e na boca (local a cabeca)
    b.add(box(0.16, 0.027, 0.22), "blood", loc=(0.0, yf_128 - 0.026, 1.28), rot=(rxf, 6, 0))
    b.add(box(0.10, 0.026, 0.08), "blood", loc=(0.02, yf_110 - 0.017, 1.10), rot=(rxf, 0, 0))
    part(b, "Head")
    b.add(box(0.09, 0.014, 0.035), "blood", loc=(0.0, -0.116, -0.062), parent=Mh)
    part(b, "Spine")
    # camisa rasgada na base
    b.add(box(0.10, 0.026, 0.07), "z_skin_c", loc=(-0.07, yf_101 - 0.013, 1.02), rot=(rxf, 0, 0))


def rifle_parts(b, M, s=1.0, metal="gunmetal", furn="wood_dark", mag="rust"):
    """Rifle estilo AK. Origem no punho, cano em +Y local, +Z para cima. Comprimento ~1.06*s."""
    def A(geo, mat, loc, rot=(0, 0, 0)):
        b.add(geo, mat, loc=tuple(c * s for c in loc), rot=rot, scale=(s, s, s), parent=M)

    A(box(0.042, 0.22, 0.085), furn, (0, -0.22, -0.01), rot=(-4, 0, 0))
    A(box(0.046, 0.02, 0.115), "black", (0, -0.335, -0.02), rot=(-4, 0, 0))
    A(box(0.048, 0.30, 0.078), metal, (0, 0.05, 0.02))
    A(box(0.044, 0.26, 0.022), metal, (0, 0.05, 0.066))
    A(box(0.036, 0.055, 0.11), furn, (0, -0.035, -0.075), rot=(-15, 0, 0))
    A(box(0.032, 0.075, 0.15), mag, (0, 0.10, -0.085), rot=(-8, 0, 0))
    A(box(0.030, 0.07, 0.11), mag, (0, 0.135, -0.195), rot=(-24, 0, 0))
    A(box(0.052, 0.20, 0.062), furn, (0, 0.29, 0.022))
    A(cyl(0.009, 0.009, 0.20, 6), metal, (0, 0.29, 0.062), rot=(90, 0, 0))
    A(cyl(0.011, 0.011, 0.30, 6), metal, (0, 0.52, 0.022), rot=(90, 0, 0))
    A(box(0.018, 0.03, 0.055), metal, (0, 0.60, 0.06))
    A(cyl(0.017, 0.017, 0.055, 6), metal, (0, 0.69, 0.022), rot=(90, 0, 0))
    A(box(0.03, 0.035, 0.03), metal, (0, 0.17, 0.068))


def build_raider(b):
    """Saqueador armado: fato olive, colete, passamontanha, gorro e rifle."""
    C = dict(top="olive", pants="dark", boots="black", skin="skin_tan", hair=None, eyes="black",
             hands="black")
    pose = dict(
        shoulder_w=0.52,
        head_rot=(6, 0, -8),
        shR=(0.27, 0, 1.40), elR=(0.33, -0.08, 1.14), haR=(0.15, -0.28, 1.13),
        shL=(-0.27, 0, 1.40), elL=(-0.28, -0.16, 1.16), haL=(-0.04, -0.33, 1.15),
    )
    Mh = humanoid(b, C, pose)
    part(b, "Head")
    # gorro e passamontanha (parent=Mh para acompanhar head_rot sem clipping)
    b.add(tbox(0.215, 0.235, 0.19, 0.21, 0.085), "brown_light", loc=(0, 0.0, 0.095), parent=Mh)
    b.add(box(0.222, 0.242, 0.04), "brown_light", loc=(0, 0.0, 0.060), parent=Mh)
    b.add(box(0.204, 0.238, 0.096), "mask", loc=(0, -0.004, -0.060), parent=Mh)
    b.add(box(0.206, 0.085, 0.195), "mask", loc=(0, 0.074, 0.004), parent=Mh)
    part(b, "Chest")
    # colete com bolsas
    b.add(box(0.42, 0.035, 0.26), "olive_dark", loc=(0, -0.132, 1.27))
    for x in (-0.13, 0.0, 0.13):
        b.add(box(0.105, 0.055, 0.14), "dark", loc=(x, -0.158, 1.21))
        b.add(box(0.105, 0.02, 0.035), "olive_dark", loc=(x, -0.163, 1.27))
    part(b, "UpperArm.L")
    # ombreira, joelheiras
    b.add(tbox(0.15, 0.21, 0.13, 0.19, 0.09), "dark", loc=(-0.27, 0.0, 1.46))
    part(b, "Shin.L")
    b.add(box(0.13, 0.06, 0.13), "dark", loc=(-0.115, -0.085, 0.52))
    part(b, "Shin.R")
    b.add(box(0.13, 0.06, 0.13), "dark", loc=(0.12, -0.055, 0.52))
    part(b, "Chest")
    # mochila, radio e antena
    b.add(tbox(0.28, 0.15, 0.25, 0.13, 0.32), "olive_dark", loc=(0, 0.18, 1.24))
    b.add(box(0.14, 0.06, 0.18), "dark", loc=(0.06, 0.265, 1.30))
    b.add(cyl(0.008, 0.006, 0.34, 5), "black", loc=(-0.10, 0.21, 1.55), rot=(6, 0, 0))
    part(b, "UpperArm.R")
    # braçadeira ferrugenta
    b.add(box(0.13, 0.135, 0.06), "rust", loc=(0.305, -0.04, 1.27), rot=(0, 12, 0))
    part(b, "Forearm.R")
    # rifle apontado em frente-esquerda
    M = frame((0.15, -0.28, 1.135), (-0.92, -0.25, 0.12))
    rifle_parts(b, M, s=0.72)


def build_trader(b):
    """Mercador do mercado negro: casaco comprido, gorra, cachecol ferrugem, mala."""
    C = dict(top="brown", pants="dark", boots="black", skin="skin", hair="dark", eyes="black")
    pose = dict(
        shoulder_w=0.56, bulk=1.12,
        head_rot=(4, 0, 0),
        shR=(0.30, 0, 1.40), elR=(0.34, -0.10, 1.12), haR=(0.26, -0.22, 1.20),
        shL=(-0.30, 0, 1.40), elL=(-0.34, -0.02, 1.08), haL=(-0.33, -0.05, 0.78),
    )
    Mh = humanoid(b, C, pose)
    part(b, "Hips")
    # casaco comprido fechado
    b.add(tbox(0.46, 0.27, 0.42, 0.25, 0.46), "brown", loc=(0, 0.0, 0.72))
    b.add(box(0.05, 0.022, 0.46), "brown_light", loc=(0, -0.136, 0.72))
    part(b, "Chest")
    for s in (-1, 1):
        b.add(box(0.075, 0.025, 0.36), "brown_light", loc=(s * 0.085, -0.152, 1.24))
    for z in (1.02, 1.13, 1.24):
        b.add(box(0.035, 0.02, 0.035), "brass", loc=(0.03, -0.158, z))
    # cachecol ferrugem
    b.add(box(0.30, 0.27, 0.09), "rust_cloth", loc=(0, -0.005, 1.49))
    b.add(box(0.09, 0.04, 0.28), "rust_cloth", loc=(-0.10, -0.165, 1.33))
    part(b, "Head")
    # gorra (parent=Mh, cobre o cabelo no topo sem clipping)
    b.add(tbox(0.24, 0.26, 0.205, 0.225, 0.085), "brown", loc=(0, 0.005, 0.135), parent=Mh)
    b.add(box(0.245, 0.265, 0.032), "brown_light", loc=(0, 0.005, 0.092), parent=Mh)
    b.add(box(0.20, 0.10, 0.025), "brown", loc=(0, -0.14, 0.088), rot=(10, 0, 0), parent=Mh)
    # oculos e bigode (parent=Mh)
    for ex in (-0.05, 0.05):
        b.add(box(0.055, 0.014, 0.032), "mask", loc=(ex, -0.112, 0.020), parent=Mh)
    b.add(box(0.03, 0.014, 0.012), "mask", loc=(0, -0.112, 0.025), parent=Mh)
    b.add(box(0.11, 0.018, 0.028), "wood_dark", loc=(0, -0.116, -0.032), parent=Mh)
    part(b, "Forearm.L")
    # mala na mao esquerda (afastada do casaco, pega encaixada na mao)
    b.add(box(0.30, 0.11, 0.26), "brown_light", loc=(-0.39, -0.06, 0.55))
    b.add(box(0.31, 0.115, 0.03), "brown", loc=(-0.39, -0.06, 0.665))
    b.add(box(0.12, 0.03, 0.055), "dark", loc=(-0.36, -0.06, 0.705))
    for x in (-0.46, -0.32):
        b.add(box(0.035, 0.02, 0.035), "brass", loc=(x, -0.118, 0.625))


def build_scavenger(b):
    """NPC de expedicoes: capuz, manta verde musgo, mochila grande, cajado."""
    C = dict(top="khaki", pants="brown", boots="wood_dark", skin="skin_tan", hair=None, eyes="black",
             shins="khaki", hands="brown")
    pose = dict(
        shoulder_w=0.50,
        shR=(0.255, 0, 1.40), elR=(0.32, -0.08, 1.12), haR=(0.36, -0.19, 1.31),
        shL=(-0.255, 0, 1.40), elL=(-0.28, 0, 1.10), haL=(-0.28, -0.02, 0.83),
    )
    Mh = humanoid(b, C, pose)
    # manta/poncho sobre os ombros
    b.add(tbox(0.60, 0.34, 0.40, 0.26, 0.40, oy=0.04), "moss", loc=(0, 0.03, 1.24))
    b.add(box(0.44, 0.06, 0.50), "moss_dark", loc=(0, 0.17, 1.08))
    b.add(box(0.07, 0.30, 0.05), "moss_dark", loc=(0.26, 0.02, 1.44))
    part(b, "Head")
    # capuz (parent=Mh)
    b.add(box(0.26, 0.14, 0.28), "moss", loc=(0, 0.11, 0.015), parent=Mh)
    b.add(box(0.26, 0.28, 0.07), "moss", loc=(0, 0.01, 0.14), parent=Mh)
    for s in (-1, 1):
        b.add(box(0.05, 0.22, 0.24), "moss", loc=(s * 0.135, 0.01, 0.015), parent=Mh)
    part(b, "Chest")
    # mochila grande, saco-cama e bolsa lateral
    b.add(tbox(0.34, 0.20, 0.30, 0.18, 0.44), "brown_light", loc=(0, 0.26, 1.22))
    b.add(box(0.32, 0.19, 0.06), "brown", loc=(0, 0.26, 1.45))
    b.add(cyl(0.075, 0.075, 0.42, 6), "khaki", loc=(0, 0.26, 1.51), rot=(0, 90, 0))
    b.add(box(0.10, 0.12, 0.18), "brown", loc=(0.20, 0.27, 1.12))
    for s in (-1, 1):
        b.add(box(0.045, 0.025, 0.30), "brown", loc=(s * 0.11, -0.128, 1.30))
    part(b, "Forearm.R")
    # Folga de 18 mm para a oscilação do cajado durante a respiração.
    seg(b, (0.365, -0.20, 1.54), (0.395, -0.24, 0.018), 0.036, 0.036, "wood")


def build_boss(b):
    """Chefe do hospital: infectado gigante de bata ensanguentada com cutelo (2.15 m)."""
    C = dict(top="boss_skin", pants="dark", boots="black", skin="boss_skin", hair=None, eyes="blood",
             hands="boss_skin", foreL="boss_skin", foreR="boss_skin")
    pose = dict(
        shoulder_w=0.64, bulk=1.28, leg_x=0.15, lean=0.03,
        head_rot=(8, 0, 5),
        shR=(0.37, 0.02, 1.40), elR=(0.43, 0.01, 1.105), haR=(0.40, -0.256, 1.14),
        shL=(-0.37, 0.02, 1.40), elL=(-0.40, 0.0, 1.08), haL=(-0.38, -0.12, 0.82),
    )
    Mh = humanoid(b, C, pose)
    # bata de cirurgiao ensanguentada (assente ao tronco sem folga)
    b.add(box(0.50, 0.04, 0.58), "apron", loc=(0, -0.145, 1.16))
    b.add(box(0.46, 0.04, 0.44), "apron", loc=(0, -0.140, 0.70))
    for s in (-1, 1):
        b.add(box(0.04, 0.03, 0.26), "apron", loc=(s * 0.15, -0.142, 1.46))
    b.add(box(0.54, 0.33, 0.05), "apron", loc=(0, 0.015, 0.95))
    # manchas de sangue na bata
    b.add(box(0.24, 0.012, 0.18), "blood", loc=(-0.08, -0.166, 1.26), rot=(0, -8, 0))
    b.add(box(0.16, 0.012, 0.12), "blood", loc=(0.12, -0.166, 1.06), rot=(0, 12, 0))
    b.add(box(0.20, 0.012, 0.22), "blood", loc=(0.04, -0.161, 0.72), rot=(0, 4, 0))
    b.add(box(0.10, 0.012, 0.08), "blood", loc=(-0.12, -0.161, 0.60))
    part(b, "Head")
    # touca cirurgica (parent=Mh para acompanhar head_rot sem clipping)
    b.add(tbox(0.225, 0.245, 0.195, 0.215, 0.090), "dirty_white", loc=(0, 0.0, 0.102), parent=Mh)
    b.add(box(0.06, 0.016, 0.05), "blood", loc=(0.05, -0.116, 0.092), parent=Mh)
    part(b, "Chest")
    # tumores nas costas e ombro
    b.add(box(0.18, 0.14, 0.18), "boss_skin", loc=(-0.12, 0.22, 1.36), rot=(0, 0, 15))
    b.add(box(0.13, 0.12, 0.13), "boss_skin", loc=(0.10, 0.21, 1.22), rot=(0, 0, -10))
    b.add(box(0.12, 0.06, 0.10), "blood", loc=(-0.12, 0.28, 1.38))
    part(b, "UpperArm.L")
    b.add(box(0.17, 0.20, 0.12), "boss_skin", loc=(-0.39, 0.02, 1.48), rot=(0, 0, 0))
    part(b, "Forearm.R")
    # cutelo na mao direita (punho centrado na mao, gume virado para a frente -Y)
    Mc = frame((0.40, -0.30, 1.15), (0.04, -0.86, 0.51), up=(-0.05, 0.95, -0.25))
    b.add(cyl(0.026, 0.028, 0.26, 6), "wood_dark", loc=(0, 0.01, 0), rot=(90, 0, 0), parent=Mc)
    b.add(box(0.040, 0.48, 0.26), "steel", loc=(0, 0.35, -0.04), parent=Mc)
    b.add(box(0.044, 0.49, 0.055), "blood", loc=(0, 0.35, -0.17), parent=Mc)
    b.add(box(0.046, 0.06, 0.06), "rust", loc=(0, 0.16, 0.05), parent=Mc)
    b.add(cyl(0.030, 0.030, 0.045, 6), "black", loc=(0, 0.51, 0.03), rot=(0, 90, 0), parent=Mc)
    # escala global: 1.75 m -> ~2.16 m
    b.transform_all(Matrix.Scale(1.22, 4))


# ===========================================================================
# ARMAS (construidas com cano em +Y; rodadas 180 em Z => cano em -Y => +Z em glTF)
# ===========================================================================
def _weapon_finish(b, scale=1.0):
    if scale != 1.0:
        b.transform_all(Matrix.Scale(scale, 4))
    b.transform_all(Matrix.Rotation(math.pi, 4, "Z"))


def build_pistol(b):
    """Pistola 9mm (~0.22 m). Origem no punho, cano em +Z (glTF)."""
    # ferrolho com janela de ejeção reentrante real (topo + lado direito +X)
    b.add(box(0.030, 0.074, 0.032), "gunmetal", loc=(0, -0.015, 0.021))        # parte traseira
    b.add(box(0.030, 0.094, 0.032), "gunmetal", loc=(0, 0.103, 0.021))         # parte dianteira
    b.add(box(0.011, 0.036, 0.032), "gunmetal", loc=(-0.0095, 0.039, 0.021))   # parede esq janela
    b.add(box(0.030, 0.036, 0.012), "gunmetal", loc=(0, 0.039, 0.011))         # base janela
    # topo chanfrado do ferrolho
    b.add(tbox(0.030, 0.074, 0.022, 0.072, 0.007), "gunmetal", loc=(0, -0.015, 0.0405))
    b.add(tbox(0.030, 0.094, 0.022, 0.092, 0.007), "gunmetal", loc=(0, 0.103, 0.0405))
    # câmara / bloco do cano visível na janela de ejeção
    b.add(box(0.017, 0.032, 0.018), "steel_light", loc=(0.004, 0.039, 0.026))
    b.add(box(0.006, 0.030, 0.008), "black", loc=(0.011, 0.039, 0.024))
    # serrilhado traseiro (5 ranhuras finas) e dianteiro (2)
    for y in (-0.042, -0.034, -0.026, -0.018, -0.010):
        b.add(box(0.0315, 0.0032, 0.022), "dark", loc=(0, y, 0.020), rot=(-10, 0, 0))
    for y in (0.118, 0.126):
        b.add(box(0.0315, 0.0032, 0.020), "dark", loc=(0, y, 0.020), rot=(-10, 0, 0))
    # cano e boca oca
    b.add(tube(0.0082, 0.0052, 0.014, 8), "steel", loc=(0, 0.155, 0.023), rot=(90, 0, 0))
    b.add(cyl(0.0052, 0.0052, 0.012, 8), "black", loc=(0, 0.149, 0.023), rot=(90, 0, 0))
    b.add(cyl(0.0050, 0.0050, 0.010, 6), "gunmetal", loc=(0, 0.149, 0.009), rot=(90, 0, 0))  # guia mola
    # armação inferior + rail tático + beavertail + cão
    b.add(box(0.027, 0.172, 0.018), "dark", loc=(0, 0.056, -0.002))
    for y in (0.105, 0.125):
        b.add(box(0.025, 0.008, 0.005), "black", loc=(0, y, -0.012))
    b.add(tbox(0.024, 0.028, 0.018, 0.018, 0.014), "dark", loc=(0, -0.044, 0.002), rot=(-12, 0, 0))  # beavertail
    b.add(box(0.009, 0.014, 0.018), "steel", loc=(0, -0.056, 0.018), rot=(-28, 0, 0))               # cão
    # retém do ferrolho e desmontagem (ambos lados visíveis)
    b.add(box(0.004, 0.024, 0.007), "steel", loc=(-0.015, 0.008, 0.002))
    b.add(box(0.004, 0.012, 0.008), "steel", loc=(-0.015, 0.052, -0.001))
    b.add(box(0.004, 0.010, 0.009), "steel", loc=(-0.015, -0.014, -0.020))  # botão carregador
    # punho ergonómico + placas laterais + base do carregador
    b.add(tbox(0.028, 0.054, 0.027, 0.048, 0.112), "dark", loc=(0, -0.036, -0.064), rot=(-15, 0, 0))
    for s in (-1, 1):
        b.add(box(0.004, 0.038, 0.082), "charcoal_dark", loc=(s * 0.0145, -0.038, -0.064), rot=(-15, 0, 0))
    b.add(tbox(0.032, 0.058, 0.029, 0.052, 0.014), "gunmetal", loc=(0, -0.053, -0.122), rot=(-15, 0, 0))
    # guarda-gatilho fechado + gatilho
    b.add(box(0.010, 0.052, 0.006), "dark", loc=(0, 0.012, -0.036))
    b.add(box(0.010, 0.007, 0.028), "dark", loc=(0, 0.037, -0.022), rot=(12, 0, 0))
    b.add(box(0.006, 0.008, 0.020), "steel", loc=(0, 0.008, -0.019), rot=(22, 0, 0))
    # miras traseira (entalhe + pontos claros) e dianteira (ponto claro)
    for s in (-1, 1):
        b.add(box(0.007, 0.011, 0.008), "black", loc=(s * 0.0075, -0.044, 0.046))
        b.add(box(0.003, 0.002, 0.003), "lens", loc=(s * 0.0075, -0.050, 0.046))
    b.add(box(0.022, 0.011, 0.003), "black", loc=(0, -0.044, 0.043))
    b.add(box(0.0055, 0.011, 0.009), "black", loc=(0, 0.138, 0.047))
    b.add(box(0.0035, 0.003, 0.0035), "lens", loc=(0, 0.132, 0.048))
    _weapon_finish(b)


def build_rifle(b):
    """Rifle de assalto estilo AK (~0.90 m). Geometria própria (mantém rifle_parts intacta para o raider)."""
    # coronha de madeira em loft suave (inclinação clássica AK)
    stock_rings = [
        [(-0.019, -0.082, -0.012), (0.019, -0.082, -0.012), (0.019, -0.082, 0.044), (-0.019, -0.082, 0.044)],
        [(-0.018, -0.185, -0.036), (0.018, -0.185, -0.036), (0.018, -0.185, 0.034), (-0.018, -0.185, 0.034)],
        [(-0.020, -0.298, -0.082), (0.020, -0.298, -0.082), (0.020, -0.298, 0.026), (-0.020, -0.298, 0.026)],
    ]
    b.add(loft(stock_rings), "wood")
    # soleira metálica/borracha + argola de bandoleira
    b.add(box(0.042, 0.016, 0.112), "black", loc=(0, -0.305, -0.028), rot=(-4, 0, 0))
    b.add(box(0.043, 0.006, 0.098), "gunmetal", loc=(0, -0.296, -0.028), rot=(-4, 0, 0))
    b.add(tube(0.011, 0.0065, 0.007, 8), "steel", loc=(0, -0.255, -0.078), rot=(0, 90, 0))

    # caixa da culatra (stamped receiver) + tampa superior com relevos
    b.add(box(0.042, 0.248, 0.062), "gunmetal", loc=(0, 0.042, 0.018))
    b.add(tbox(0.042, 0.228, 0.026, 0.218, 0.022), "gunmetal", loc=(0, 0.035, 0.060))
    for y in (-0.030, 0.025, 0.080):
        b.add(box(0.034, 0.009, 0.005), "dark", loc=(0, y, 0.068))
    # relevos laterais: reentrância carregador + trilho ótico (esq -X) + ferrolho/seletor (dir +X)
    for s in (-1, 1):
        b.add(box(0.003, 0.042, 0.016), "dark", loc=(s * 0.0215, 0.095, 0.005))
    b.add(box(0.006, 0.115, 0.018), "dark", loc=(-0.023, 0.005, 0.022))        # rail lateral esq
    b.add(box(0.005, 0.090, 0.016), "steel_light", loc=(0.021, 0.075, 0.036))  # ferrolho dir
    b.add(box(0.016, 0.010, 0.010), "steel", loc=(0.029, 0.096, 0.036))        # manípulo de armação
    b.add(box(0.005, 0.110, 0.012), "dark", loc=(0.023, 0.025, 0.022), rot=(6, 0, 0))  # seletor lateral
    b.add(box(0.008, 0.014, 0.014), "steel", loc=(0.025, 0.078, 0.028))        # patilha seletor

    # bloco da alça de mira traseira
    b.add(box(0.034, 0.044, 0.024), "dark", loc=(0, 0.168, 0.066))
    b.add(box(0.018, 0.038, 0.009), "steel", loc=(0, 0.165, 0.078))

    # punho ergonómico + guarda-gatilho + gatilho + retém do carregador
    b.add(tbox(0.030, 0.048, 0.032, 0.052, 0.104), "wood_dark", loc=(0, -0.048, -0.058), rot=(-18, 0, 0))
    b.add(box(0.033, 0.050, 0.010), "dark", loc=(0, -0.064, -0.106), rot=(-18, 0, 0))
    b.add(box(0.012, 0.062, 0.006), "dark", loc=(0, 0.008, -0.038))
    b.add(box(0.012, 0.006, 0.028), "dark", loc=(0, 0.038, -0.024))
    b.add(box(0.006, 0.008, 0.022), "steel", loc=(0, 0.006, -0.022), rot=(22, 0, 0))
    b.add(box(0.010, 0.010, 0.020), "steel", loc=(0, 0.046, -0.020), rot=(-12, 0, 0))  # retém carregador

    # carregador curvo suave em 3 segmentos contínuos (loft sem degraus!)
    def mag_ring(cy, cz, pitch_deg, w, d):
        M = Matrix.Translation((0, cy, cz)) @ Matrix.Rotation(math.radians(pitch_deg), 4, "X")
        hw, hd = w * 0.5, d * 0.5
        return [tuple(M @ Vector(p)) for p in ((-hw, -hd, 0), (hw, -hd, 0), (hw, hd, 0), (-hw, hd, 0))]

    mag_stations = [
        (0.092, -0.006, 0.0, 0.027, 0.066),
        (0.100, -0.072, -10.0, 0.027, 0.066),
        (0.118, -0.136, -21.0, 0.026, 0.064),
        (0.148, -0.196, -32.0, 0.026, 0.063),
    ]
    b.add(loft([mag_ring(*st) for st in mag_stations]), "rust")
    # nervura dorsal + base metálica do carregador
    spine_stations = [
        (0.092 - 0.032, -0.006, 0.0, 0.014, 0.008),
        (0.100 - 0.032, -0.072, -10.0, 0.014, 0.008),
        (0.118 - 0.030, -0.136, -21.0, 0.014, 0.008),
        (0.148 - 0.028, -0.196, -32.0, 0.014, 0.008),
    ]
    b.add(loft([mag_ring(*st) for st in spine_stations]), "rust_dark")
    b.add(box(0.030, 0.068, 0.010), "dark", loc=(0.0, 0.151, -0.200), rot=(-32, 0, 0))

    # guarda-mão de madeira (inferior com palm swell + superior do tubo de gases + abraçadeira)
    b.add(tbox(0.046, 0.165, 0.040, 0.155, 0.036), "wood", loc=(0, 0.258, 0.015))
    b.add(tbox(0.038, 0.140, 0.028, 0.135, 0.024), "wood_dark", loc=(0, 0.258, 0.052))
    b.add(box(0.044, 0.016, 0.044), "dark", loc=(0, 0.344, 0.022))  # retentor frontal

    # tubo de gases superior + bloco de gases inclinado a 45°
    b.add(cyl(0.009, 0.009, 0.088, 8), "gunmetal", loc=(0, 0.372, 0.054), rot=(90, 0, 0))
    seg(b, (0, 0.405, 0.054), (0, 0.432, 0.022), 0.022, 0.024, "dark")
    b.add(cyl(0.015, 0.015, 0.028, 8), "dark", loc=(0, 0.432, 0.022), rot=(90, 0, 0))

    # cano + vareta de limpeza + mira frontal protegida + trava-chamas
    b.add(cyl(0.010, 0.0095, 0.400, 8), "gunmetal", loc=(0, 0.365, 0.022), rot=(90, 0, 0))
    b.add(cyl(0.0036, 0.0036, 0.205, 6), "steel", loc=(0, 0.448, 0.006), rot=(90, 0, 0))
    # torre de mira frontal
    b.add(box(0.018, 0.026, 0.052), "dark", loc=(0, 0.525, 0.046))
    for s in (-1, 1):
        b.add(box(0.004, 0.020, 0.026), "gunmetal", loc=(s * 0.009, 0.525, 0.072))
    b.add(box(0.0035, 0.006, 0.018), "lens", loc=(0, 0.525, 0.070))
    # trava-chamas com boca oca
    b.add(tube(0.0135, 0.0075, 0.044, 8), "dark", loc=(0, 0.568, 0.022), rot=(90, 0, 0))
    b.add(cyl(0.0075, 0.0075, 0.020, 8), "black", loc=(0, 0.558, 0.022), rot=(90, 0, 0))
    _weapon_finish(b)


def build_shotgun(b):
    """Caçadeira de bomba (~0.95 m). Origem no punho, cano em +Z (glTF)."""
    # coronha de madeira em loft suave (punho estreito -> coronha alta)
    stock_rings = [
        [(-0.020, -0.068, -0.014), (0.020, -0.068, -0.014), (0.020, -0.068, 0.044), (-0.020, -0.068, 0.044)],
        [(-0.018, -0.145, -0.036), (0.018, -0.145, -0.036), (0.018, -0.145, 0.028), (-0.018, -0.145, 0.028)],
        [(-0.021, -0.245, -0.066), (0.021, -0.245, -0.066), (0.021, -0.245, 0.024), (-0.021, -0.245, 0.024)],
        [(-0.022, -0.338, -0.092), (0.022, -0.338, -0.092), (0.022, -0.338, 0.022), (-0.022, -0.338, 0.022)],
    ]
    b.add(loft(stock_rings), "wood")
    # soleira de borracha ventilada + espaçador claro + pino de bandoleira
    b.add(box(0.045, 0.004, 0.114), "offwhite", loc=(0, -0.340, -0.035), rot=(-4, 0, 0))
    b.add(box(0.046, 0.020, 0.118), "rubber", loc=(0, -0.351, -0.036), rot=(-4, 0, 0))
    b.add(cyl(0.005, 0.005, 0.014, 6), "steel", loc=(0, -0.285, -0.084))

    # recetor metálico chanfrado + janela de ejeção + segurança + guarda-gatilho/gatilho
    b.add(box(0.046, 0.205, 0.064), "gunmetal", loc=(0, 0.032, 0.022))
    b.add(tbox(0.046, 0.205, 0.030, 0.195, 0.014), "gunmetal", loc=(0, 0.032, 0.061))
    # janela de ejeção (+X) com ferrolho polido reentrante + rampa inferior
    b.add(box(0.005, 0.072, 0.024), "steel_light", loc=(0.022, 0.052, 0.032))
    b.add(box(0.006, 0.078, 0.004), "dark", loc=(0.023, 0.052, 0.045))
    b.add(box(0.024, 0.074, 0.005), "steel", loc=(0, 0.056, -0.010))            # janela carregamento
    b.add(box(0.012, 0.018, 0.006), "steel", loc=(0, -0.056, 0.068))            # segurança superior
    # guarda-gatilho fechado + gatilho
    b.add(box(0.014, 0.056, 0.007), "dark", loc=(0, -0.022, -0.036))
    b.add(box(0.014, 0.007, 0.030), "dark", loc=(0, 0.005, -0.022))
    b.add(box(0.014, 0.007, 0.026), "dark", loc=(0, -0.048, -0.022))
    b.add(box(0.006, 0.009, 0.022), "steel", loc=(0, -0.020, -0.020), rot=(22, 0, 0))

    # cano longo + fita ventilada superior + tubo carregador inferior + braçadeira
    b.add(cyl(0.0135, 0.0130, 0.455, 10), "gunmetal", loc=(0, 0.360, 0.046), rot=(90, 0, 0))
    b.add(tube(0.0132, 0.0095, 0.014, 10), "gunmetal", loc=(0, 0.592, 0.046), rot=(90, 0, 0))
    b.add(cyl(0.0095, 0.0095, 0.014, 10), "black", loc=(0, 0.584, 0.046), rot=(90, 0, 0))
    b.add(box(0.009, 0.435, 0.006), "dark", loc=(0, 0.365, 0.061))              # rib superior
    b.add(cyl(0.0125, 0.0125, 0.375, 10), "dark", loc=(0, 0.320, 0.011), rot=(90, 0, 0))
    b.add(cyl(0.0142, 0.0135, 0.024, 10), "steel", loc=(0, 0.514, 0.011), rot=(90, 0, 0))  # tampa tubo
    # braçadeira cano/tubo carregador
    b.add(box(0.032, 0.024, 0.056), "gunmetal", loc=(0, 0.482, 0.028))
    b.add(cyl(0.004, 0.004, 0.036, 6), "steel_light", loc=(0, 0.482, 0.028), rot=(0, 90, 0))

    # telha/bomba estriada em madeira escura + barras de ação
    b.add(cyl(0.027, 0.027, 0.175, 10), "wood_dark", loc=(0, 0.315, 0.011), rot=(90, 0, 0))
    for y in (0.245, 0.273, 0.301, 0.329, 0.357, 0.385):
        b.add(cyl(0.0295, 0.0295, 0.010, 10), "brown_light", loc=(0, y, 0.011), rot=(90, 0, 0))
    for s in (-1, 1):
        b.add(box(0.004, 0.125, 0.008), "steel", loc=(s * 0.019, 0.185, 0.012))

    # mira frontal em latão
    b.add(box(0.010, 0.014, 0.007), "dark", loc=(0, 0.585, 0.066))
    b.add(cyl(0.0042, 0.0038, 0.009, 8), "brass", loc=(0, 0.586, 0.072))
    _weapon_finish(b)


def build_melee_axe(b):
    """Machado de corte (~0.74 m). Construído na vertical e deitado com gume para cima."""
    def oval_ring(cy, cz, rx, ry, seg=8):
        return [(rx * math.cos(2 * math.pi * i / seg),
                 cy + ry * math.sin(2 * math.pi * i / seg), cz) for i in range(seg)]

    # cabo de madeira curvo/ergonómico (loft contínuo com alargamento final fawn's foot)
    handle_stations = [
        (0.022, -0.275, 0.018, 0.032),  # alargamento final (pomo)
        (0.006, -0.235, 0.016, 0.024),
        (-0.006, -0.145, 0.015, 0.022), # zona do punho
        (-0.002, -0.020, 0.016, 0.023),
        (0.010, 0.120, 0.017, 0.025),   # curva ergonómica
        (0.006, 0.255, 0.018, 0.027),
        (0.000, 0.360, 0.019, 0.030),
        (0.000, 0.455, 0.018, 0.029),   # topo no olho do machado
    ]
    b.add(loft([oval_ring(*st) for st in handle_stations]), "wood")
    # tampa escura do alargamento final + cunha superior no olho
    b.add(box(0.030, 0.056, 0.012), "wood_dark", loc=(0, 0.022, -0.278))
    b.add(box(0.022, 0.044, 0.014), "wood_dark", loc=(0, 0.0, 0.458))
    b.add(box(0.005, 0.036, 0.016), "steel", loc=(0, 0.0, 0.460))

    # punho envolto escuro com faixas sobrepostas
    grip_stations = [
        (0.005, -0.228, 0.0185, 0.0265),
        (-0.005, -0.145, 0.0178, 0.0248),
        (-0.003, -0.068, 0.0180, 0.0252),
    ]
    b.add(loft([oval_ring(*st) for st in grip_stations]), "charcoal_dark")
    for z, cy in ((-0.205, 0.002), (-0.165, -0.004), (-0.125, -0.005), (-0.088, -0.003)):
        b.add(cyl(0.023, 0.023, 0.012, 8), "brown", loc=(0, cy, z), rot=(8, 0, 0), scale=(0.82, 1.12, 1.0))

    # cabeça em ferro forjado escuro: olho + lâmina em cunha alargada + fio polido + martelo traseiro
    b.add(tbox(0.048, 0.072, 0.046, 0.070, 0.105), "dark", loc=(0, 0.002, 0.402))
    # lâmina em cunha alargada (loft do olho até ao gume, com barba curva para baixo)
    def blade_ring(y, x_half, z_bot, z_top):
        return [(-x_half, y, z_bot), (x_half, y, z_bot), (x_half, y, z_top), (-x_half, y, z_top)]

    blade_stations = [
        (-0.032, 0.022, 0.352, 0.452),
        (-0.078, 0.016, 0.336, 0.458),
        (-0.132, 0.011, 0.312, 0.466),
        (-0.168, 0.006, 0.296, 0.472),
    ]
    b.add(loft([blade_ring(*st) for st in blade_stations]), "gunmetal")
    # fio polido brilhante (cunha afiada)
    edge_stations = [
        (-0.164, 0.0065, 0.295, 0.473),
        (-0.194, 0.0014, 0.292, 0.476),
    ]
    b.add(loft([blade_ring(*st) for st in edge_stations]), "steel_light")
    # parte traseira tipo martelo (poll) com face batida
    b.add(tbox(0.044, 0.078, 0.038, 0.064, 0.046), "gunmetal", loc=(0, 0.056, 0.402), rot=(-90, 0, 0))
    b.add(box(0.036, 0.008, 0.060), "steel", loc=(0, 0.081, 0.402))

    # deitar: cabeça para +Y, gume para +Z; _weapon_finish roda 180° em Z => -Y (glTF +Z)
    b.transform_all(Matrix.Rotation(math.radians(-90), 4, "X"))
    _weapon_finish(b)


def build_knife(b):
    """Faca tática de combate (~0.30 m). Origem no punho, lâmina em +Z (glTF)."""
    # punho estriado de borracha (oval ergonómico)
    def grip_ring(y, rx, rz, seg=8):
        return [(rx * math.cos(2 * math.pi * i / seg), y,
                 rz * math.sin(2 * math.pi * i / seg)) for i in range(seg)]

    b.add(loft([
        grip_ring(-0.104, 0.012, 0.016),
        grip_ring(-0.072, 0.014, 0.019),
        grip_ring(-0.038, 0.014, 0.019),
        grip_ring(0.010, 0.012, 0.017),
    ]), "rubber")
    for y in (-0.090, -0.070, -0.050, -0.030, -0.010):
        b.add(cyl(0.0165, 0.0165, 0.009, 8), "dark", loc=(0, y, 0), rot=(90, 0, 0), scale=(0.86, 1.0, 1.18))

    # guarda metálica dupla
    b.add(box(0.034, 0.011, 0.066), "gunmetal", loc=(0, 0.015, 0.0))
    b.add(tbox(0.030, 0.011, 0.022, 0.010, 0.010), "steel", loc=(0, 0.016, 0.036), rot=(15, 0, 0))
    b.add(tbox(0.030, 0.011, 0.022, 0.010, 0.010), "steel", loc=(0, 0.016, -0.036), rot=(-15, 0, 0))

    # pomo metálico com furo real de fiel
    b.add(tbox(0.024, 0.030, 0.020, 0.026, 0.014), "steel", loc=(0, -0.110, 0), rot=(-90, 0, 0))
    b.add(tube(0.0105, 0.0052, 0.009, 8), "gunmetal", loc=(0, -0.122, 0), rot=(0, 90, 0))

    # lâmina clip-point com bisel real (loft de secções pentagonais/losango)
    def blade_sec(y, x_spine, x_edge, z_bot, z_mid, z_top):
        return [
            (0.0, y, z_bot),
            (x_edge, y, z_mid),
            (x_spine, y, z_top),
            (-x_spine, y, z_top),
            (-x_edge, y, z_mid),
        ]

    b.add(loft([
        blade_sec(0.020, 0.0032, 0.0036, -0.018, 0.002, 0.020),   # ricasso
        blade_sec(0.088, 0.0030, 0.0034, -0.019, 0.001, 0.020),   # meio da lâmina
        blade_sec(0.122, 0.0026, 0.0030, -0.016, 0.002, 0.020),   # início do clip
        blade_sec(0.154, 0.0018, 0.0022, -0.006, 0.005, 0.013),   # curva clip-point
        blade_sec(0.178, 0.0005, 0.0006, 0.006, 0.008, 0.009),    # ponta afiada
    ]), "steel")

    # fio polido brilhante ao longo da barriga até à ponta
    def edge_sec(y, x_h, z_lo, z_hi):
        return [(0.0, y, z_lo), (x_h, y, z_hi), (-x_h, y, z_hi)]

    b.add(loft([
        edge_sec(0.028, 0.0022, -0.0205, -0.015),
        edge_sec(0.090, 0.0022, -0.0215, -0.015),
        edge_sec(0.125, 0.0020, -0.0182, -0.012),
        edge_sec(0.156, 0.0014, -0.0075, -0.003),
        edge_sec(0.179, 0.0004, 0.0055, 0.0075),
    ]), "steel_light")

    # canal central (fuller) em ambos os lados
    for s in (-1, 1):
        b.add(box(0.0016, 0.082, 0.0065), "gunmetal", loc=(s * 0.0034, 0.074, 0.009))

    # serrilhado discreto no dorso
    for y in (0.030, 0.040, 0.050, 0.060):
        b.add(tbox(0.0052, 0.0065, 0.0035, 0.0025, 0.0045), "gunmetal", loc=(0, y, 0.022))

    _weapon_finish(b)


# ===========================================================================
# ITENS DE LOOT / INVENTARIO (origem no centro da base, z=0 no chao)
# ===========================================================================
def build_medkit(b):
    """Mala rígida médica branca com rebordo da tampa, fechos em latão, cruz frente/topo e pega."""
    # pés de borracha nos cantos (assentes em z=0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.add(box(0.036, 0.028, 0.010), "dark", loc=(sx * 0.145, sy * 0.052, 0.005))
    # corpo rígido inferior + sulco da tampa + tampa chanfrada
    b.add(tbox(0.336, 0.138, 0.344, 0.144, 0.148), "med_white", loc=(0, 0, 0.084))
    b.add(box(0.338, 0.138, 0.010), "dark", loc=(0, 0, 0.160))              # vedante
    b.add(tbox(0.348, 0.148, 0.336, 0.136, 0.042), "med_white", loc=(0, 0, 0.184))
    b.add(box(0.350, 0.150, 0.014), "offwhite", loc=(0, 0, 0.169))          # rebordo da tampa
    # moldura frontal discreta + cruz vermelha nítida na frente (-Y) e no topo (+Z) (sem faces coplanares!)
    b.add(box(0.162, 0.006, 0.118), "offwhite", loc=(0, -0.073, 0.086))
    b.add(box(0.034, 0.008, 0.104), "red", loc=(0, -0.076, 0.086))
    for s in (-1, 1):
        b.add(box(0.041, 0.008, 0.034), "red", loc=(s * 0.0375, -0.076, 0.086))
    b.add(box(0.036, 0.106, 0.006), "red", loc=(0, 0, 0.207))
    for s in (-1, 1):
        b.add(box(0.042, 0.036, 0.006), "red", loc=(s * 0.039, 0, 0.207))
    # fechos frontais em latão com base escura + dobradiças traseiras
    for s in (-1, 1):
        b.add(box(0.036, 0.014, 0.044), "dark", loc=(s * 0.112, -0.076, 0.164))
        b.add(box(0.026, 0.018, 0.034), "brass", loc=(s * 0.112, -0.080, 0.164))
        b.add(cyl(0.008, 0.008, 0.030, 6), "steel", loc=(s * 0.105, 0.074, 0.164), rot=(0, 90, 0))
    # pega ergonómica articulada no topo
    for s in (-1, 1):
        b.add(box(0.024, 0.028, 0.018), "gunmetal", loc=(s * 0.092, 0, 0.212))
        b.add(box(0.014, 0.016, 0.032), "dark", loc=(s * 0.082, 0, 0.228))
    b.add(tbox(0.184, 0.026, 0.172, 0.022, 0.022), "dark", loc=(0, 0, 0.244))


def build_bandage(b):
    """Rolo limpo de ligadura (12 lados) com núcleo oco, aba tangente rente, faixa vermelha e clipe."""
    r_out, r_in, h = 0.045, 0.018, 0.088
    # rolo principal oco (12 lados) + tubo interior de cartão reentrante
    b.add(tube(r_out, r_in, h, 12), "offwhite", loc=(0, 0, h * 0.5))
    b.add(tube(r_in, r_in - 0.0032, h - 0.003, 12), "khaki", loc=(0, 0, h * 0.5))
    # anel discreto de camadas no topo
    b.add(tube(0.033, 0.0305, h + 0.001, 12), "med_white", loc=(0, 0, h * 0.5))
    # aba da ligadura a desenrolar-se tangente e rente ao rolo (loft fino de 3.5 mm)
    tail_pts = [
        (0.035, -0.025, 0.0036),   # tangente embutida na parede do rolo
        (0.050, -0.020, 0.0034),
        (0.068, -0.026, 0.0032),
        (0.084, -0.040, 0.0030),   # ponta da ligadura
    ]
    tail_rings = []
    for i, (x, y, th) in enumerate(tail_pts):
        if i < len(tail_pts) - 1:
            dx, dy = tail_pts[i + 1][0] - x, tail_pts[i + 1][1] - y
        else:
            dx, dy = x - tail_pts[i - 1][0], y - tail_pts[i - 1][1]
        L = max(1e-6, math.hypot(dx, dy))
        nx, ny = -dy / L * th * 0.5, dx / L * th * 0.5
        tail_rings.append([
            (x - nx, y - ny, 0.0),
            (x + nx, y + ny, 0.0),
            (x + nx, y + ny, h - 0.001),
            (x - nx, y - ny, h - 0.001),
        ])
    b.add(loft(tail_rings), "offwhite")
    # faixa médica vermelha discreta à volta do rolo + pequena cruz branca na frente (sem coplanares)
    b.add(cyl(r_out + 0.0010, r_out + 0.0010, 0.018, 12), "red", loc=(0, 0, h * 0.5))
    b.add(box(0.0042, 0.0025, 0.013), "med_white", loc=(-0.006, -(r_out + 0.0006), h * 0.5), rot=(0, 0, -8))
    b.add(box(0.013, 0.0022, 0.0042), "med_white", loc=(-0.006, -(r_out + 0.0005), h * 0.5), rot=(0, 0, -8))
    # mola/clipe metálico pequeno encostado rente à superfície (ZERO blocos flutuantes)
    clip_ang = math.radians(-52)
    cx, cy = (r_out + 0.0008) * math.cos(clip_ang), (r_out + 0.0008) * math.sin(clip_ang)
    Mc = Matrix.Translation((cx, cy, h * 0.5)) @ Matrix.Rotation(clip_ang + math.pi * 0.5, 4, "Z")
    b.add(box(0.014, 0.0024, 0.022), "steel_light", parent=Mc)
    for sz in (-0.007, 0.007):
        b.add(box(0.012, 0.0030, 0.003), "steel", loc=(0, 0.0005, sz), parent=Mc)


def build_ammo_box(b):
    """Caixa metálica militar verde-oliva com tampa saliente, fecho articulado, alça e 3 cartuchos."""
    # corpo + base reforçada + tampa saliente + vedante
    b.add(box(0.184, 0.108, 0.010), "olive_dark", loc=(0, 0, 0.005))
    b.add(box(0.180, 0.104, 0.114), "olive_dark", loc=(0, 0, 0.062))
    b.add(box(0.184, 0.108, 0.006), "black", loc=(0, 0, 0.120))           # junta borracha
    b.add(tbox(0.192, 0.116, 0.186, 0.110, 0.026), "olive", loc=(0, 0, 0.135))
    # faixa amarela militar na frente (-Y) com inscrições escuras (abaixo do fecho)
    b.add(box(0.126, 0.005, 0.024), "yellow", loc=(0.0, -0.054, 0.048))
    b.add(box(0.088, 0.006, 0.006), "dark", loc=(0.0, -0.055, 0.052))
    b.add(box(0.058, 0.006, 0.005), "dark", loc=(0.0, -0.055, 0.042))
    # fecho frontal articulado + dobradiça traseira
    b.add(box(0.036, 0.014, 0.030), "gunmetal", loc=(0, -0.058, 0.128))
    b.add(box(0.026, 0.016, 0.044), "steel", loc=(0, -0.060, 0.102), rot=(8, 0, 0))
    b.add(box(0.030, 0.012, 0.008), "steel_light", loc=(0, -0.064, 0.082))
    b.add(box(0.046, 0.012, 0.024), "gunmetal", loc=(0, 0.056, 0.122))
    # alça de transporte no topo (barra em U + pega escura)
    for sx in (-1, 1):
        b.add(box(0.012, 0.022, 0.012), "gunmetal", loc=(sx * 0.052, 0, 0.152))
        b.add(box(0.008, 0.008, 0.022), "steel", loc=(sx * 0.048, 0, 0.164))
    b.add(box(0.104, 0.014, 0.012), "dark", loc=(0, 0, 0.176))
    # 3 cartuchos em latão/cobre assentes em z=0 ao lado da caixa
    case_prof = [(0.0088, 0.0), (0.0088, 0.004), (0.0078, 0.005), (0.0082, 0.034), (0.0056, 0.042), (0.0054, 0.047)]
    bullet_prof = [(0.0054, 0.047), (0.0050, 0.055), (0.0028, 0.063), (0.0, 0.068)]
    for cx, cy, yaw in ((0.118, -0.020, 8), (0.140, -0.004, -5), (0.162, -0.022, 14)):
        M = Matrix.Translation((cx, cy, 0.0088)) @ Euler((math.radians(-90), 0, math.radians(yaw)), "XYZ").to_matrix().to_4x4()
        b.add(lathe(case_prof, 8), "brass", loc=(0, 0, -0.032), parent=M)
        b.add(lathe(bullet_prof, 8), "copper", loc=(0, 0, -0.032), parent=M)


def build_backpack(b):
    """Mochila tática robusta com aba/fivelas, bolsos frontal/laterais, colchonete enrolado e alças."""
    # corpo principal + reforço na base (assente em z=0)
    b.add(tbox(0.320, 0.195, 0.312, 0.192, 0.050), "brown", loc=(0, 0, 0.025))
    b.add(tbox(0.316, 0.192, 0.275, 0.172, 0.375), "moss", loc=(0, 0, 0.235))
    # aba superior (storm flap) com rebordo frontal
    b.add(tbox(0.295, 0.190, 0.255, 0.155, 0.082), "moss_dark", loc=(0, -0.008, 0.448))
    b.add(box(0.280, 0.032, 0.092), "moss_dark", loc=(0, -0.100, 0.398), rot=(8, 0, 0))
    # bolso frontal + fecho + tiras MOLLE
    b.add(tbox(0.232, 0.068, 0.220, 0.060, 0.178), "khaki", loc=(0, -0.122, 0.140))
    b.add(box(0.236, 0.072, 0.024), "moss_dark", loc=(0, -0.124, 0.222))
    for z in (0.105, 0.148, 0.190):
        b.add(box(0.210, 0.008, 0.014), "olive_dark", loc=(0, -0.156, z))
    # correias frontais verticais + fivelas em latão
    for s in (-1, 1):
        b.add(box(0.028, 0.016, 0.225), "brown", loc=(s * 0.074, -0.158, 0.290))
        b.add(box(0.034, 0.022, 0.032), "brass", loc=(s * 0.074, -0.162, 0.252))
    # bolsos laterais com abas
    for s in (-1, 1):
        b.add(tbox(0.056, 0.122, 0.050, 0.114, 0.172), "khaki", loc=(s * 0.174, -0.005, 0.148))
        b.add(box(0.060, 0.126, 0.028), "moss_dark", loc=(s * 0.176, -0.005, 0.228))
    # colchonete enrolado preso no topo com 2 correias e fivelas
    b.add(cyl(0.056, 0.056, 0.340, 10), "khaki", loc=(0, 0.010, 0.528), rot=(0, 90, 0))
    b.add(tube(0.044, 0.022, 0.344, 10), "brown_light", loc=(0, 0.010, 0.528), rot=(0, 90, 0))
    for s in (-1, 1):
        b.add(cyl(0.060, 0.060, 0.022, 10), "brown", loc=(s * 0.095, 0.010, 0.528), rot=(0, 90, 0))
        b.add(box(0.024, 0.018, 0.022), "brass", loc=(s * 0.095, -0.048, 0.528))
    # alças acolchoadas encostadas atrás (+Y) + pega superior
    b.add(box(0.220, 0.016, 0.290), "charcoal", loc=(0, 0.098, 0.230))
    for s in (-1, 1):
        b.add(box(0.048, 0.024, 0.325), "brown", loc=(s * 0.088, 0.114, 0.240))
        b.add(box(0.036, 0.012, 0.240), "charcoal_dark", loc=(s * 0.088, 0.124, 0.255))
    b.add(box(0.180, 0.016, 0.018), "dark", loc=(0, 0.125, 0.265))          # fita peitoral


def build_food_can(b):
    """Lata cilíndrica (12 lados) com virolas, tampa reentrante, anel pull-tab e rótulo envolvente."""
    # corpo cilíndrico metálico (12 lados)
    b.add(cyl(0.0475, 0.0475, 0.106, 12), "steel", loc=(0, 0, 0.056))
    # rebordos / virolas no topo e base (tampa reentrante real!)
    b.add(tube(0.0505, 0.0435, 0.008, 12), "steel_light", loc=(0, 0, 0.004))
    b.add(tube(0.0505, 0.0435, 0.010, 12), "steel_light", loc=(0, 0, 0.110))
    # tampa reentrante com sulco + anel de abertura (pull-tab)
    b.add(tube(0.036, 0.032, 0.0025, 12), "steel_light", loc=(0, 0, 0.1095))
    b.add(cyl(0.0045, 0.0045, 0.004, 6), "dark", loc=(0, -0.004, 0.111))
    b.add(box(0.012, 0.016, 0.0025), "steel_light", loc=(0, -0.010, 0.1115))
    b.add(tube(0.0105, 0.0062, 0.0026, 8), "steel_light", loc=(0, 0.009, 0.1135), rot=(-12, 0, 0))
    # rótulo cilíndrico envolvente rente (NUNCA uma caixa saliente!)
    b.add(cyl(0.0488, 0.0488, 0.080, 12), "paper", loc=(0, 0, 0.057))
    b.add(cyl(0.0494, 0.0494, 0.028, 12), "red", loc=(0, 0, 0.065))
    b.add(cyl(0.0493, 0.0493, 0.004, 12), "rust_dark", loc=(0, 0, 0.081))
    b.add(cyl(0.0493, 0.0493, 0.004, 12), "rust_dark", loc=(0, 0, 0.049))
    b.add(cyl(0.0491, 0.0491, 0.012, 12), "khaki", loc=(0, 0, 0.028))


def build_water_bottle(b):
    """Garrafa de plástico azul-escuro (12 lados) com nervuras, rótulo envolvente rente e tampa."""
    # perfil contínuo em lathe com base chanfrada, nervuras de pega, cintura e ombro afilado
    profile = [
        (0.038, 0.000),
        (0.0445, 0.010),
        (0.0450, 0.028),
        (0.0422, 0.035),  # nervura 1
        (0.0450, 0.043),
        (0.0422, 0.051),  # nervura 2
        (0.0450, 0.060),
        (0.0442, 0.074),  # zona do rótulo
        (0.0442, 0.156),
        (0.0452, 0.165),
        (0.0426, 0.172),  # nervura superior
        (0.0448, 0.180),
        (0.0350, 0.205),  # ombro afilado
        (0.0210, 0.232),
        (0.0178, 0.238),  # gargalo
        (0.0178, 0.256),
    ]
    b.add(lathe(profile, 12), "plastic_blue")
    # rótulo cilíndrico envolvente rente (NUNCA uma caixa saliente!)
    b.add(cyl(0.0452, 0.0452, 0.070, 12), "offwhite", loc=(0, 0, 0.115))
    b.add(cyl(0.0457, 0.0457, 0.024, 12), "blue_dark", loc=(0, 0, 0.120))
    b.add(cyl(0.0458, 0.0458, 0.006, 12), "screen", loc=(0, 0, 0.102))
    # anel de segurança + tampa de rosca estriada
    b.add(cyl(0.0206, 0.0206, 0.0065, 12), "blue_dark", loc=(0, 0, 0.244))
    b.add(cyl(0.0212, 0.0204, 0.021, 12), "blue_dark", loc=(0, 0, 0.260))
    b.add(cyl(0.0175, 0.0175, 0.003, 12), "offwhite", loc=(0, 0, 0.271))


def build_book(b):
    """Manual de sobrevivência capa dura com lombada nervurada, páginas em 3 lados, cantos e fita."""
    # capa inferior e superior sobressaindo ao bloco de páginas em 3 lados
    b.add(box(0.172, 0.234, 0.006), "rust", loc=(0, 0, 0.003))
    b.add(box(0.172, 0.234, 0.006), "rust", loc=(0, 0, 0.041))
    # bloco de páginas creme visível em 3 lados (+X, -Y, +Y)
    b.add(box(0.156, 0.220, 0.032), "paper", loc=(0.004, 0, 0.022))
    for z in (0.014, 0.022, 0.030):
        b.add(box(0.157, 0.221, 0.0018), "offwhite", loc=(0.004, 0, z))
    # lombada nervurada em -X
    b.add(box(0.014, 0.236, 0.044), "rust_dark", loc=(-0.082, 0, 0.022))
    for y in (-0.085, -0.028, 0.028, 0.085):
        b.add(box(0.018, 0.010, 0.046), "brown", loc=(-0.082, y, 0.022))
    # barra dourada de título + subtítulo + emblema
    b.add(box(0.114, 0.032, 0.003), "gold", loc=(0.010, 0.062, 0.045))
    b.add(box(0.084, 0.012, 0.0025), "paper", loc=(0.010, 0.022, 0.0448))
    b.add(box(0.056, 0.008, 0.0025), "brass", loc=(0.010, -0.068, 0.0448))
    # cantos reforçados em latão nos 4 cantos exteriores
    for sx, sy in ((1, 1), (1, -1)):
        b.add(box(0.024, 0.024, 0.046), "brass", loc=(sx * 0.075, sy * 0.106, 0.022))
    # fita marcadora vermelha a espreitar na base (-Y) assente no chão
    b.add(box(0.014, 0.038, 0.003), "red", loc=(0.024, -0.124, 0.0015), rot=(0, 0, 12))
    b.add(box(0.014, 0.014, 0.016), "red", loc=(0.020, -0.112, 0.010), rot=(-35, 0, 8))


def build_key(b):
    """Chave clássica em latão com argola oca real, colar decorativo, haste e palhetão recortado."""
    # argola oca real (tube em vez de disco preto!)
    b.add(tube(0.030, 0.017, 0.010, 12), "brass", loc=(0, 0.040, 0.005))
    b.add(tube(0.025, 0.019, 0.012, 12), "gold", loc=(0, 0.040, 0.006))
    # orelhas decorativas discretas no topo/lados da argola
    b.add(box(0.014, 0.008, 0.009), "gold", loc=(0, 0.071, 0.005))
    for s in (-1, 1):
        b.add(box(0.007, 0.012, 0.008), "brass", loc=(s * 0.031, 0.040, 0.005))
    # colar decorativo torneado + haste cilíndrica + ponta arredondada
    b.add(cyl(0.0095, 0.0095, 0.008, 8), "gold", loc=(0, 0.008, 0.0055), rot=(90, 0, 0))
    b.add(cyl(0.0075, 0.0075, 0.006, 8), "brass", loc=(0, 0.001, 0.0055), rot=(90, 0, 0))
    b.add(cyl(0.0058, 0.0055, 0.088, 8), "brass", loc=(0, -0.042, 0.0055), rot=(90, 0, 0))
    b.add(cyl(0.0065, 0.0038, 0.008, 8), "gold", loc=(0, -0.088, 0.0055), rot=(90, 0, 0))
    # palhetão recortado detalhado (dentes sem sobreposição coplanar!)
    b.add(box(0.015, 0.036, 0.006), "brass", loc=(0.0105, -0.062, 0.0045))
    b.add(box(0.013, 0.009, 0.0058), "gold", loc=(0.0245, -0.075, 0.0045))    # dente ponta
    b.add(box(0.009, 0.007, 0.0058), "gold", loc=(0.0225, -0.061, 0.0045))    # dente médio
    b.add(box(0.013, 0.008, 0.0058), "gold", loc=(0.0245, -0.048, 0.0045))    # dente recuado


def build_gpu(b):
    """Placa gráfica dedicada com 2 ventoinhas reentrantes, alhetas, heatpipe cobre, PCIe e I/O."""
    # backplate e PCB assentes na base
    b.add(box(0.268, 0.112, 0.005), "dark", loc=(0, 0, 0.0025))
    b.add(box(0.264, 0.108, 0.005), "olive_dark", loc=(0, 0, 0.0075))
    # dissipador com alhetas metálicas visíveis na lateral frontal (-Y) e traseira (+Y)
    b.add(box(0.244, 0.098, 0.022), "steel", loc=(0, 0, 0.021))
    for i in range(11):
        x = -0.110 + i * 0.022
        b.add(box(0.005, 0.106, 0.020), "steel_light", loc=(x, 0, 0.021))
    # tubo de calor (heatpipe) em cobre a sobressair na frente (-Y)
    b.add(cyl(0.0048, 0.0048, 0.185, 8), "copper", loc=(0.008, -0.056, 0.022), rot=(0, 90, 0))
    for x in (-0.084, 0.100):
        b.add(cyl(0.0048, 0.0048, 0.020, 8), "copper", loc=(x, -0.048, 0.022), rot=(90, 0, 0))
    # carenagem chanfrada superior (em torno das ventoinhas)
    b.add(tbox(0.272, 0.116, 0.258, 0.106, 0.020), "gpu_shroud", loc=(0, 0, 0.039))
    b.add(box(0.048, 0.005, 0.011), "red", loc=(0.055, -0.057, 0.040))      # detalhe marca
    # 2 ventoinhas reentrantes com anel protetor, cubo central e 5 pás anguladas cada
    for x in (-0.062, 0.062):
        b.add(tube(0.046, 0.038, 0.009, 12), "gunmetal", loc=(x, 0, 0.0515))
        b.add(cyl(0.039, 0.039, 0.004, 12), "black", loc=(x, 0, 0.048))
        b.add(cyl(0.013, 0.013, 0.009, 8), "steel_light", loc=(x, 0, 0.052))
        for k in range(5):
            ang = k * 72
            r = 0.024
            bx = x + r * math.cos(math.radians(ang))
            by = r * math.sin(math.radians(ang))
            b.add(box(0.024, 0.011, 0.003), "charcoal", loc=(bx, by, 0.051), rot=(18, 0, ang))
    # conector PCIe dourado na borda (+Y)
    b.add(box(0.095, 0.014, 0.006), "gold", loc=(-0.032, 0.061, 0.0075))
    b.add(box(0.022, 0.014, 0.006), "gold", loc=(-0.098, 0.061, 0.0075))
    # espelho traseiro I/O metálico (-X) com saídas de vídeo
    b.add(box(0.008, 0.122, 0.058), "steel_light", loc=(-0.138, 0, 0.029))
    b.add(box(0.018, 0.028, 0.006), "steel_light", loc=(-0.145, -0.054, 0.056))
    for y in (-0.028, 0.0, 0.028):
        b.add(box(0.005, 0.015, 0.008), "black", loc=(-0.143, y, 0.022))
    # ficha de alimentação 8-pin no bordo frontal (-Y)
    b.add(box(0.026, 0.016, 0.015), "black", loc=(0.096, -0.055, 0.039))
    b.add(box(0.020, 0.004, 0.009), "steel", loc=(0.096, -0.063, 0.039))


def build_laptop(b):
    """Portátil robusto aberto (~108°), teclado, touchpad, ecrã terminal, webcam, dobradiças e grelhas."""
    # base robusta + protetores de borracha nos 4 cantos
    b.add(tbox(0.340, 0.242, 0.332, 0.234, 0.022), "gunmetal", loc=(0, 0, 0.011))
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.add(box(0.028, 0.026, 0.024), "rubber", loc=(sx * 0.160, sy * 0.110, 0.012))
    # grelhas laterais de ventilação e portas
    for s in (-1, 1):
        for y in (0.015, 0.038, 0.061):
            b.add(box(0.004, 0.014, 0.009), "black", loc=(s * 0.171, y, 0.011))
    # cavidade do teclado + blocos de teclas + barra de espaços + touchpad com botões
    b.add(box(0.296, 0.114, 0.004), "charcoal_dark", loc=(0, 0.026, 0.0225))
    for z_row, y_row in ((0.0255, 0.066), (0.0255, 0.044), (0.0255, 0.022), (0.0255, 0.000)):
        b.add(box(0.278, 0.015, 0.0045), "dark", loc=(0, y_row, z_row))
    b.add(box(0.110, 0.015, 0.0045), "dark", loc=(-0.012, -0.020, 0.0255))     # espaço
    b.add(box(0.056, 0.015, 0.0045), "charcoal", loc=(0.110, -0.020, 0.0255))  # setas
    b.add(box(0.088, 0.050, 0.003), "steel", loc=(0, -0.072, 0.023))           # touchpad
    for s in (-1, 1):
        b.add(box(0.040, 0.011, 0.0035), "dark", loc=(s * 0.022, -0.104, 0.023))
    b.add(box(0.014, 0.007, 0.003), "lens", loc=(0.126, 0.098, 0.023))         # LED power
    # dobradiças duplas
    for s in (-1, 1):
        b.add(cyl(0.010, 0.010, 0.036, 8), "dark", loc=(s * 0.112, 0.116, 0.024), rot=(0, 90, 0))
    # tampa do ecrã aberta a ~108° (inclinada 18° para trás)
    Ml = Matrix.Translation((0, 0.116, 0.024)) @ Matrix.Rotation(math.radians(-18), 4, "X")
    b.add(tbox(0.340, 0.018, 0.332, 0.016, 0.228), "gunmetal", loc=(0, 0, 0.116), parent=Ml)
    for sx in (-1, 1):
        b.add(box(0.026, 0.021, 0.024), "rubber", loc=(sx * 0.160, 0, 0.222), parent=Ml)
    b.add(box(0.314, 0.005, 0.198), "black", loc=(0, -0.009, 0.118), parent=Ml)       # moldura
    b.add(box(0.292, 0.005, 0.174), "screen", loc=(0, -0.011, 0.116), parent=Ml)      # ecrã
    # webcam no topo da moldura
    b.add(cyl(0.0045, 0.0045, 0.005, 6), "steel_light", loc=(0, -0.011, 0.212), rot=(90, 0, 0), parent=Ml)
    # linhas discretas de terminal no ecrã
    for idx, (w, yz, mat) in enumerate([
        (0.110, 0.180, "lens"),
        (0.185, 0.160, "offwhite"),
        (0.145, 0.144, "steel_light"),
        (0.210, 0.128, "offwhite"),
        (0.120, 0.112, "steel_light"),
        (0.075, 0.092, "lens"),
    ]):
        b.add(box(w, 0.002, 0.0065), mat, loc=(-0.126 + w * 0.5, -0.014, yz), parent=Ml)


def build_crypto_coin(b):
    """Moeda/token cripto grossa (12 lados) em ouro/latão num pequeno suporte, 'Z' bem legível."""
    # pequeno suporte/base discreto assente em z=0 para mostrar a moeda de frente-3/4
    b.add(tbox(0.068, 0.044, 0.058, 0.036, 0.011), "charcoal_dark", loc=(0, 0.004, 0.0055))
    b.add(box(0.044, 0.008, 0.012), "gunmetal", loc=(0, -0.012, 0.012))
    b.add(tbox(0.036, 0.014, 0.022, 0.010, 0.032), "gunmetal", loc=(0, 0.018, 0.024), rot=(22, 0, 0))

    # moeda inclinada ~66° (local +Z aponta para frente -Y e acima +Z; local +X = direita, +Y = cima)
    Mc = Matrix.Translation((0, 0.000, 0.057)) @ Matrix.Rotation(math.radians(66), 4, "X")
    # disco principal (12 lados) + rebordo serrilhado elevado + face reentrante
    b.add(cyl(0.052, 0.052, 0.012, 12), "brass", parent=Mc)
    for i in range(12):
        a = 2.0 * math.pi * i / 12.0
        b.add(box(0.005, 0.006, 0.013), "gold",
              loc=(0.0525 * math.cos(a), 0.0525 * math.sin(a), 0),
              rot=(0, 0, math.degrees(a)), parent=Mc)
    for s in (-1, 1):
        b.add(tube(0.052, 0.043, 0.0045, 12), "gold", loc=(0, 0, s * 0.0068), parent=Mc)
        b.add(tube(0.043, 0.039, 0.0022, 12), "wood_dark", loc=(0, 0, s * 0.0062), parent=Mc)
        # símbolo "Z" bem legível e orientado (diagonal ligeiramente deslocada em Z para evitar z-fighting)
        b.add(box(0.044, 0.0095, 0.0044), "gold", loc=(0, 0.020, s * 0.0078), parent=Mc)
        b.add(box(0.044, 0.0095, 0.0044), "gold", loc=(0, -0.020, s * 0.0078), parent=Mc)
        b.add(box(0.052, 0.0092, 0.0038), "gold", loc=(0, 0.0, s * 0.0075), rot=(0, 0, s * 48), parent=Mc)


def build_drug_plant(b):
    """Vaso de barro com terra escura, caule/ramos, rosetas de folhas anguladas e brotos roxos."""
    # vaso de barro (12 lados) com rebordo saliente + terra escura
    b.add(cyl(0.068, 0.090, 0.148, 12), "pot", loc=(0, 0, 0.074))
    b.add(tube(0.099, 0.082, 0.030, 12), "pot", loc=(0, 0, 0.156))
    b.add(cyl(0.084, 0.086, 0.024, 12), "soil", loc=(0, 0, 0.152))
    # caule principal + 4 ramos curtos
    b.add(cyl(0.011, 0.0065, 0.285, 6), "moss_dark", loc=(0, 0, 0.295))
    branches = [
        ((0, 0, 0.24), (0.055, -0.032, 0.31)),
        ((0, 0, 0.26), (-0.052, -0.028, 0.33)),
        ((0, 0, 0.28), (0.042, 0.048, 0.35)),
        ((0, 0, 0.30), (-0.046, 0.042, 0.37)),
    ]
    for p1, p2 in branches:
        seg(b, p1, p2, 0.008, 0.008, "moss_dark")

    # rosetas de folhas pontiagudas radiantes em 3 camadas anguladas
    tiers = [
        (0.215, 5, 18, 0.135, 0.044, 14, "leaf"),
        (0.295, 5, 54, 0.120, 0.040, 24, "leaf"),
        (0.372, 4, 22, 0.095, 0.034, 34, "moss"),
    ]
    for z, count, phase, length, width, tilt, mat in tiers:
        for i in range(count):
            yaw = phase + i * (360.0 / count)
            b.add(leaf_geo(length, width, arch=0.014, thick=0.0045), mat,
                  loc=(0, 0, z), rot=(tilt, 0, yaw))
    # folhas menores nos ramos laterais
    for p1, p2 in branches:
        yaw = math.degrees(math.atan2(p2[1], p2[0])) - 90.0
        b.add(leaf_geo(0.068, 0.026, arch=0.008, thick=0.0035), "leaf",
              loc=p2, rot=(22, 0, yaw))

    # flores / brotos roxos e verdes no topo e pontas dos ramos
    b.add(tbox(0.042, 0.042, 0.022, 0.022, 0.072), "purple_bud", loc=(0, 0, 0.452))
    b.add(tbox(0.046, 0.046, 0.028, 0.028, 0.028), "moss", loc=(0, 0, 0.422), rot=(0, 0, 45))
    for _, p2 in branches:
        b.add(tbox(0.030, 0.030, 0.018, 0.018, 0.046), "purple_bud", loc=(p2[0], p2[1], p2[2] + 0.022))


def build_drug_pack(b):
    """Pacote do mercado negro: 2 tijolos selados a vácuo empilhados, fitas cruzadas rentes e selo roxo."""
    def add_brick(M, wrap_mat, tape_mat):
        # tijolo selado a vácuo ligeiramente chanfrado (base + topo)
        b.add(tbox(0.156, 0.098, 0.164, 0.106, 0.024), wrap_mat, loc=(0, 0, 0.012), parent=M)
        b.add(tbox(0.164, 0.106, 0.156, 0.098, 0.024), wrap_mat, loc=(0, 0, 0.036), parent=M)
        # costuras laterais seladas a quente
        for s in (-1, 1):
            b.add(box(0.008, 0.090, 0.005), "apron", loc=(s * 0.084, 0, 0.024), parent=M)
        # fitas adesivas escuras cruzadas rentes em torno do pacote
        for sx in (-0.042, 0.042):
            b.add(box(0.022, 0.109, 0.050), tape_mat, loc=(sx, 0, 0.024), parent=M)
        b.add(box(0.167, 0.024, 0.051), tape_mat, loc=(0, 0, 0.024), parent=M)

    M1 = Matrix.Rotation(math.radians(6), 4, "Z")
    add_brick(M1, "dirty_white", "tape")
    M2 = Matrix.Translation((0.004, -0.003, 0.048)) @ Matrix.Rotation(math.radians(-9), 4, "Z")
    add_brick(M2, "offwhite", "charcoal_dark")
    # etiqueta / selo roxo discreto no topo do pacote superior
    b.add(box(0.048, 0.034, 0.0025), "paper", loc=(0.002, -0.002, 0.0505), parent=M2)
    b.add(box(0.032, 0.022, 0.003), "purple_bud", loc=(0.002, -0.002, 0.0515), parent=M2)
    b.add(box(0.016, 0.005, 0.0032), "offwhite", loc=(0.002, -0.002, 0.052), parent=M2)


def build_flashlight(b):
    """Lanterna tática metálica deitada assente em z=0 (lente para frente -Y = glTF +Z)."""
    # ligeira inclinação natural (~4°) para que tanto a cabeça larga como a tampa traseira toquem z=0
    Mf = Matrix.Translation((0, 0.010, 0.029)) @ Matrix.Rotation(math.radians(3.8), 4, "X")
    # corpo + cabeça alargada em lathe (eixo Z local mapeado para -Y via rot X=+90)
    Mrot = Mf @ Matrix.Rotation(math.radians(90), 4, "X")
    body_prof = [
        (0.019, -0.118),
        (0.022, -0.112),  # tampa traseira
        (0.022, -0.088),
        (0.020, -0.085),  # punho
        (0.020, 0.040),
        (0.024, 0.052),   # pescoço do interruptor
        (0.024, 0.072),
        (0.036, 0.100),   # cabeça alargada
        (0.036, 0.128),
    ]
    b.add(lathe(body_prof, 12), "dark", parent=Mrot)
    # anéis de pega estriados no punho
    for z in (-0.068, -0.044, -0.020, 0.004, 0.028):
        b.add(cyl(0.0222, 0.0222, 0.010, 12), "gunmetal", loc=(0, 0, z), parent=Mrot)
    # anel de destaque na cabeça + aro protetor frontal (bezel)
    b.add(cyl(0.0372, 0.0372, 0.012, 12), "gunmetal", loc=(0, 0, 0.110), parent=Mrot)
    b.add(tube(0.0368, 0.0305, 0.014, 12), "gunmetal", loc=(0, 0, 0.133), parent=Mrot)
    # refletor parabólico + lente amarelada reentrante
    b.add(tube(0.0305, 0.0240, 0.008, 12), "steel_light", loc=(0, 0, 0.129), parent=Mrot)
    b.add(cyl(0.0295, 0.0295, 0.004, 12), "lens", loc=(0, 0, 0.126), parent=Mrot)
    b.add(cyl(0.014, 0.014, 0.005, 8), "yellow", loc=(0, 0, 0.127), parent=Mrot)
    # interruptor superior + colar metálico
    b.add(cyl(0.0095, 0.0095, 0.008, 8), "steel", loc=(0, -0.062, 0.024), parent=Mf)
    b.add(cyl(0.0068, 0.0068, 0.010, 8), "red", loc=(0, -0.062, 0.027), parent=Mf)
    # tampa traseira com botão e argola real
    b.add(cyl(0.0226, 0.0226, 0.014, 12), "gunmetal", loc=(0, 0, -0.104), parent=Mrot)
    b.add(cyl(0.011, 0.011, 0.005, 8), "rubber", loc=(0, 0, -0.119), parent=Mrot)
    b.add(tube(0.011, 0.007, 0.005, 8), "steel_light", loc=(0, 0.128, 0.0), rot=(0, 90, 0), parent=Mf)


def build_battery(b):
    """Bateria automóvel 12V com tampa moldada, 6 tampões, bornes + verm./- azul, etiqueta e pega."""
    # flange base + corpo com nervuras estruturais
    b.add(box(0.252, 0.178, 0.014), "charcoal_dark", loc=(0, 0, 0.007))
    b.add(box(0.240, 0.168, 0.174), "battery", loc=(0, 0, 0.100))
    for x in (-0.088, 0.088):
        b.add(box(0.010, 0.172, 0.155), "charcoal_dark", loc=(x, 0, 0.098))
    # tampa moldada com ressalto
    b.add(tbox(0.248, 0.176, 0.242, 0.170, 0.028), "dark", loc=(0, 0, 0.198))
    b.add(box(0.228, 0.068, 0.010), "charcoal_dark", loc=(0, 0.036, 0.214))
    # 6 tampões de células alinhados
    for i in range(6):
        x = -0.092 + i * 0.0368
        b.add(cyl(0.011, 0.011, 0.010, 6), "gunmetal", loc=(x, 0.036, 0.222))
        b.add(box(0.015, 0.003, 0.003), "dark", loc=(x, 0.036, 0.2275))
    # bornes claramente diferenciados: + (anel vermelho + latão) e - (anel azul + aço)
    b.add(cyl(0.021, 0.020, 0.008, 10), "red", loc=(-0.082, -0.048, 0.216))
    b.add(cyl(0.013, 0.011, 0.030, 8), "brass", loc=(-0.082, -0.048, 0.233))
    b.add(box(0.016, 0.004, 0.0032), "red", loc=(-0.048, -0.048, 0.2136))       # sinal +
    b.add(box(0.004, 0.016, 0.0028), "red", loc=(-0.048, -0.048, 0.2134))
    b.add(cyl(0.021, 0.020, 0.008, 10), "blue_dark", loc=(0.082, -0.048, 0.216))
    b.add(cyl(0.012, 0.010, 0.030, 8), "steel_light", loc=(0.082, -0.048, 0.233))
    b.add(box(0.016, 0.004, 0.003), "blue_dark", loc=(0.048, -0.048, 0.2135))  # sinal -
    # etiqueta amarela frontal com faixa escura/vermelha
    b.add(box(0.148, 0.005, 0.086), "yellow", loc=(0, -0.086, 0.100))
    b.add(box(0.148, 0.006, 0.018), "red", loc=(0, -0.0865, 0.132))
    b.add(box(0.106, 0.006, 0.010), "dark", loc=(0, -0.0865, 0.102))
    b.add(box(0.078, 0.006, 0.008), "dark", loc=(0, -0.0865, 0.080))
    # pega dobrável (dobradiças laterais + barra superior)
    for s in (-1, 1):
        b.add(box(0.014, 0.026, 0.024), "gunmetal", loc=(s * 0.124, -0.004, 0.194))
        b.add(box(0.010, 0.014, 0.068), "black", loc=(s * 0.118, -0.004, 0.234), rot=(0, s * 10, 0))
    b.add(box(0.228, 0.022, 0.018), "black", loc=(0, -0.004, 0.268))


def build_tire(b):
    """Pneu todo-o-terreno (12 lados) com piso alinhado, jante reentrante, cubo e 5 porcas."""
    zc = 0.320
    # carcaça principal (12 lados) com ombros chanfrados
    b.add(ring(12, 0.312, 0.185, 0.192), "rubber", loc=(0, 0, zc))
    b.add(ring(12, 0.296, 0.192, 0.210), "charcoal_dark", loc=(0, 0, zc))
    # 12 blocos de piso todo-o-terreno exatamente alinhados à circunferência
    for i in range(12):
        a = 360.0 * i / 12.0
        rad = math.radians(a)
        r_lug = 0.308
        y = r_lug * math.cos(rad)
        z = zc + r_lug * math.sin(rad)
        off = 0.038 if (i % 2 == 0) else -0.038
        b.add(box(0.118, 0.062, 0.024), "black", loc=(off, y, z), rot=(a - 90, 0, 0))
        b.add(box(0.072, 0.056, 0.022), "black", loc=(-off * 1.45, y, z), rot=(a - 90, 0, 0))
    # jante metálica reentrante (aro + disco interior + cubo central + 5 porcas em ambos lados)
    b.add(ring(12, 0.190, 0.168, 0.166), "steel_light", loc=(0, 0, zc))
    b.add(cyl(0.172, 0.172, 0.100, 12), "gunmetal", loc=(0, 0, zc), rot=(0, 90, 0))
    b.add(cyl(0.056, 0.056, 0.136, 10), "steel", loc=(0, 0, zc), rot=(0, 90, 0))
    b.add(cyl(0.036, 0.036, 0.146, 8), "dark", loc=(0, 0, zc), rot=(0, 90, 0))
    for i in range(5):
        a = math.radians(i * 72.0 + 18.0)
        # 5 aberturas/relevos na jante
        b.add(cyl(0.024, 0.024, 0.106, 6), "black",
              loc=(0, 0.122 * math.cos(a), zc + 0.122 * math.sin(a)), rot=(0, 90, 0))
        # 5 porcas metálicas em redor do cubo
        b.add(cyl(0.011, 0.011, 0.128, 6), "steel_light",
              loc=(0, 0.076 * math.cos(a), zc + 0.076 * math.sin(a)), rot=(0, 90, 0))


def build_fuel_can(b):
    """Jerrican militar enferrujado com ombros chanfrados, relevos em X, pega tripla e bocal."""
    # base com rebordo + corpo principal + ombros chanfrados + costura soldada central
    b.add(box(0.156, 0.296, 0.012), "rust_dark", loc=(0, 0, 0.006))
    b.add(box(0.164, 0.304, 0.340), "rust_cloth", loc=(0, 0, 0.180))
    b.add(tbox(0.164, 0.304, 0.118, 0.228, 0.058), "rust_cloth", loc=(0, 0, 0.379))
    b.add(box(0.010, 0.310, 0.352), "rust_dark", loc=(0, 0, 0.182))          # costura soldada
    # relevos em X estampados + losango central em ambas as faces (±X)
    for s in (-1, 1):
        b.add(box(0.009, 0.242, 0.028), "rust_dark", loc=(s * 0.083, 0, 0.188), rot=(42, 0, 0))
        b.add(box(0.009, 0.242, 0.028), "rust_dark", loc=(s * 0.083, 0, 0.188), rot=(-42, 0, 0))
        b.add(box(0.012, 0.068, 0.068), "rust", loc=(s * 0.084, 0, 0.188), rot=(45, 0, 0))
    # pega superior tripla característica (3 barras paralelas + 2 suportes front/rear)
    for y in (-0.010, 0.112):
        b.add(box(0.112, 0.020, 0.052), "rust", loc=(0, y, 0.428))
    for x in (-0.044, 0.0, 0.044):
        b.add(cyl(0.011, 0.011, 0.138, 6), "rust_dark" if x == 0 else "rust",
              loc=(x, 0.052, 0.452), rot=(90, 0, 0))
    # bocal inclinado para a frente (-Y) com tampa e fecho de alavanca
    Ms = Matrix.Translation((0, -0.098, 0.408)) @ Matrix.Rotation(math.radians(32), 4, "X")
    b.add(cyl(0.024, 0.022, 0.056, 8), "gunmetal", loc=(0, 0, 0.018), parent=Ms)
    b.add(cyl(0.028, 0.026, 0.016, 8), "steel_light", loc=(0, 0, 0.048), parent=Ms)
    b.add(box(0.012, 0.036, 0.010), "brass", loc=(0, -0.020, 0.046), parent=Ms)
    b.add(box(0.016, 0.014, 0.034), "dark", loc=(0, 0.024, 0.030), parent=Ms)


def build_scrap_parts(b):
    """Pilha coesa assente em z=0: chapa enferrujada, engrenagem alinhada, tubo com flange ligada, porcas e cantoneira."""
    # chapa enferrujada de base assente em z=0 + remendo + rebites
    Mbase = Matrix.Rotation(math.radians(8), 4, "Z")
    b.add(box(0.280, 0.220, 0.014), "rust_dark", loc=(0, 0, 0.007), parent=Mbase)
    b.add(box(0.110, 0.085, 0.006), "rust", loc=(-0.068, 0.048, 0.016), parent=Mbase)
    for rx, ry in ((-0.120, -0.090), (0.120, -0.090), (0.120, 0.090), (-0.120, 0.090)):
        b.add(cyl(0.007, 0.007, 0.006, 6), "steel", loc=(rx, ry, 0.016), parent=Mbase)

    # engrenagem dentada (todos os dentes na MESMA matriz Mg — alinhamento exato!)
    Mg = Matrix.Translation((0.022, -0.008, 0.026)) @ Matrix.Rotation(math.radians(15), 4, "Z")
    b.add(tube(0.076, 0.028, 0.024, 12), "steel", parent=Mg)
    b.add(tube(0.038, 0.020, 0.028, 10), "gunmetal", parent=Mg)
    for i in range(8):
        a = math.radians(i * 45.0)
        b.add(box(0.022, 0.018, 0.022), "steel",
              loc=(0.082 * math.cos(a), 0.082 * math.sin(a), 0.0),
              rot=(0, 0, i * 45.0), parent=Mg)

    # tubo metálico enferrujado inclinado com flange LIGADA EXATAMENTE à ponta (mesma matriz Mp!)
    p0 = Vector((-0.112, -0.072, 0.026))   # extremidade inferior assente na chapa
    p1 = Vector((0.086, 0.072, 0.090))     # extremidade superior apoiada sobre a engrenagem
    axis = p1 - p0
    L = axis.length
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
    Mp = Matrix.Translation((p0 + p1) * 0.5) @ q.to_matrix().to_4x4()
    b.add(tube(0.019, 0.0125, L, 10), "rust", parent=Mp)
    b.add(tube(0.023, 0.0125, 0.014, 10), "rust_dark", loc=(0, 0, -L * 0.5 + 0.007), parent=Mp)
    # flange na ponta exata do tubo + 4 parafusos da flange
    fz = L * 0.5 - 0.007
    b.add(tube(0.036, 0.0125, 0.014, 10), "rust_dark", loc=(0, 0, fz), parent=Mp)
    for i in range(4):
        a = math.radians(i * 90.0 + 45.0)
        b.add(cyl(0.0042, 0.0042, 0.018, 6), "steel_light",
              loc=(0.027 * math.cos(a), 0.027 * math.sin(a), fz), parent=Mp)

    # cantoneira L de latão assente por cima da chapa
    Mb = Matrix.Translation((-0.078, 0.056, 0.019)) @ Matrix.Rotation(math.radians(28), 4, "Z")
    b.add(box(0.074, 0.036, 0.007), "brass", loc=(0, 0, 0.0035), parent=Mb)
    b.add(box(0.007, 0.036, 0.044), "brass", loc=(-0.0335, 0, 0.022), parent=Mb)
    for sy in (-0.010, 0.010):
        b.add(cyl(0.004, 0.004, 0.009, 6), "dark", loc=(0.018, sy, 0.004), parent=Mb)

    # porcas sextavadas e parafuso assentes diretamente na chapa
    b.add(tube(0.017, 0.0085, 0.014, 6), "steel_light", loc=(0.098, -0.072, 0.021))
    b.add(tube(0.015, 0.0075, 0.012, 6), "brass", loc=(0.064, -0.092, 0.020))
    Mbolt = Matrix.Translation((-0.012, -0.090, 0.025)) @ Matrix.Rotation(math.radians(-22), 4, "Z")
    b.add(cyl(0.0115, 0.0115, 0.012, 6), "steel_light", loc=(-0.024, 0, 0), rot=(0, 90, 0), parent=Mbolt)
    b.add(cyl(0.0068, 0.0068, 0.052, 8), "steel", loc=(0.006, 0, 0), rot=(0, 90, 0), parent=Mbolt)
    for x in (0.008, 0.018, 0.028):
        b.add(cyl(0.0076, 0.0076, 0.004, 8), "gunmetal", loc=(x, 0, 0), rot=(0, 90, 0), parent=Mbolt)


# ---------------------------------------------------------------------------
# Lote 8: Materiais, componentes e ferramentas de crafting (14 itens)
# ---------------------------------------------------------------------------
def build_wood_planks(b):
    """Pilha atada de 5 tábuas gastas (2 tons de madeira) com 2 cintas escuras e pregos."""
    # (cx, cy, cz, sx, sy, sz, yaw_deg, mat)
    planks = [
        # camada inferior assente em z=0 (2 tábuas largas)
        (-0.008, -0.058, 0.018, 0.468, 0.106, 0.036, -1.8, "wood"),
        (0.010, 0.058, 0.018, 0.476, 0.106, 0.036, 1.5, "wood_light"),
        # camada intermédia (2 tábuas ligeiramente desalinhadas)
        (0.012, -0.054, 0.054, 0.460, 0.102, 0.036, 2.0, "wood_light"),
        (-0.010, 0.056, 0.054, 0.472, 0.104, 0.036, -1.6, "wood"),
        # tábua superior centrada
        (0.004, -0.004, 0.090, 0.448, 0.112, 0.036, 1.2, "wood_light"),
    ]
    for cx, cy, cz, sx, sy, sz, yaw, mat in planks:
        Mp = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        b.add(box(sx, sy, sz), mat, parent=Mp)
        # topos cortados mais escuros (ligeiramente salientes para leitura sem z-fighting)
        for s in (-1, 1):
            b.add(box(0.004, sy - 0.004, sz - 0.004), "wood_dark", loc=(s * (sx * 0.5 + 0.001), 0, 0), parent=Mp)
        # pequena fenda/veio longitudinal discreta
        b.add(box(sx * 0.52, 0.005, 0.0025), "wood_dark", loc=(0.04, 0.015, sz * 0.5 + 0.001), parent=Mp)
    # cabeças de pregos discretas nas extremidades das tábuas visíveis
    nail_spots = [
        (-0.185, -0.025, 0.1095), (-0.175, 0.018, 0.1095),
        (0.180, -0.015, 0.1095), (0.192, 0.020, 0.1095),
        (0.195, -0.082, 0.0735), (-0.195, 0.082, 0.0735),
    ]
    for nx, ny, nz in nail_spots:
        b.add(cyl(0.0052, 0.0052, 0.004, 6), "gunmetal", loc=(nx, ny, nz))
    # 2 cintas/cordas escuras bem ajustadas ao contorno escalonado da pilha
    strap_profile = [
        (-0.118, 0.000), (0.118, 0.000),
        (0.118, 0.075), (0.062, 0.078),
        (0.062, 0.112), (-0.062, 0.112),
        (-0.062, 0.078), (-0.118, 0.075),
    ]
    for sx in (-0.105, 0.105):
        sw = 0.018
        st = 0.0055
        # anel fechado contornando a pilha sem folgas
        for i in range(len(strap_profile)):
            y0, z0 = strap_profile[i]
            y1, z1 = strap_profile[(i + 1) % len(strap_profile)]
            seg(b, (sx, y0, z0 + 0.002), (sx, y1, z1 + 0.002), sw, st, "charcoal_dark")
        # nó / fivela metálica no topo de cada cinta
        b.add(box(0.024, 0.026, 0.009), "brown", loc=(sx, -0.010, 0.114))
        b.add(box(0.014, 0.018, 0.011), "steel", loc=(sx, 0.016, 0.114))


def build_nails_box(b):
    """Caixa aberta de cartão estilo oficina cheia de pregos + 4 pregos soltos assentes em z=0."""
    # caixa deslocada ligeiramente para -X para equilibrar com os pregos soltos à direita/frente
    ox, oy = -0.024, 0.008
    bw, bd, bh, th = 0.116, 0.088, 0.068, 0.0045
    # fundo + 4 paredes (caixa oca real)
    b.add(box(bw, bd, th), "wood_light", loc=(ox, oy, th * 0.5))
    b.add(box(bw, th, bh), "wood_light", loc=(ox, oy - bd * 0.5 + th * 0.5, bh * 0.5))
    b.add(box(bw, th, bh), "wood", loc=(ox, oy + bd * 0.5 - th * 0.5, bh * 0.5))
    b.add(box(th, bd - 2 * th, bh), "wood_light", loc=(ox - bw * 0.5 + th * 0.5, oy, bh * 0.5))
    b.add(box(th, bd - 2 * th, bh), "wood", loc=(ox + bw * 0.5 - th * 0.5, oy, bh * 0.5))
    # tampa traseira aberta para cima (~108°), aba lateral dobrada e aba frontal curta aberta
    Mlid = Matrix.Translation((ox, oy + bd * 0.5 - th * 0.5, bh)) @ Matrix.Rotation(math.radians(-20), 4, "X")
    b.add(box(bw, th, 0.036), "wood_light", loc=(0, 0, 0.018), parent=Mlid)
    b.add(box(bw - 0.008, 0.003, 0.024), "paper", loc=(0, -0.0025, 0.018), parent=Mlid)
    for s in (-1, 1):
        Mfl = Matrix.Translation((ox + s * (bw * 0.5 - th * 0.5), oy, bh)) @ Matrix.Rotation(math.radians(s * 68), 4, "Y")
        b.add(box(th, bd * 0.72, 0.022), "wood", loc=(0, 0, 0.011), parent=Mfl)
    # rótulo frontal estilo oficina (faixa escura + amarelo + ícone de prego)
    fy = oy - bd * 0.5 - 0.0015
    b.add(box(0.088, 0.003, 0.042), "dark", loc=(ox, fy, 0.034))
    b.add(box(0.082, 0.0035, 0.014), "yellow", loc=(ox, fy - 0.0005, 0.042))
    b.add(box(0.052, 0.0035, 0.005), "paper", loc=(ox - 0.008, fy - 0.0005, 0.023))
    b.add(box(0.012, 0.0035, 0.004), "steel_light", loc=(ox + 0.028, fy - 0.0005, 0.024))
    # cama interior de pregos + 10 pregos visíveis a sobressair da caixa
    b.add(box(bw - 2 * th - 0.002, bd - 2 * th - 0.002, 0.048), "charcoal", loc=(ox, oy, 0.028))
    inner_nails = [
        (-0.036, -0.020, 0.052, 12, -16), (-0.012, -0.022, 0.056, -8, 14),
        (0.014, -0.018, 0.054, 18, 6), (0.036, -0.016, 0.052, -14, -10),
        (-0.028, 0.004, 0.057, -15, 10), (0.000, 0.002, 0.059, 8, -12),
        (0.028, 0.005, 0.055, -10, 15), (-0.024, 0.022, 0.054, 6, 14),
        (0.006, 0.020, 0.056, -12, -8), (0.032, 0.020, 0.053, 15, -12),
    ]
    for dx, dy, nz, rx, ry in inner_nails:
        Mn = Matrix.Translation((ox + dx, oy + dy, nz)) @ Euler((math.radians(rx), math.radians(ry), 0), "XYZ").to_matrix().to_4x4()
        b.add(box(0.0046, 0.0046, 0.022), "steel", loc=(0, 0, -0.004), parent=Mn)
        b.add(cyl(0.0070, 0.0070, 0.0032, 6), "steel_light", loc=(0, 0, 0.008), parent=Mn)
    # 4 pregos soltos assentes no chão (z=0) ao lado direito e frente da caixa
    loose_nails = [
        (0.058, -0.022, 22),
        (0.072, 0.006, -14),
        (0.054, 0.028, 48),
        (0.026, -0.056, -72),
    ]
    for lx, ly, yaw in loose_nails:
        # cabeça de raio 0.0058 toca z=0 -> centro em z=0.0058
        Ml = Matrix.Translation((lx, ly, 0.0058)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        b.add(cyl(0.0058, 0.0058, 0.0030, 6), "steel_light", loc=(-0.020, 0, 0), rot=(0, 90, 0), parent=Ml)
        b.add(box(0.036, 0.0042, 0.0042), "steel", loc=(0.000, 0, 0), parent=Ml)
        b.add(tbox(0.0042, 0.0042, 0.0006, 0.0006, 0.008), "gunmetal", loc=(0.022, 0, 0), rot=(0, 90, 0), parent=Ml)


def build_duct_tape(b):
    """Rolo espesso de fita-cola prateada (tube oco) com núcleo de cartão e aba descolada rente."""
    r_out, r_in, h = 0.057, 0.029, 0.056
    # corpo principal de fita-cola cinzenta prateada
    b.add(tube(r_out, r_in, h, 16), "duct_silver", loc=(0, 0, h * 0.5))
    # anéis subtis de camadas de fita no topo (não-coplanares)
    b.add(tube(0.049, 0.046, h + 0.0010, 16), "steel_light", loc=(0, 0, h * 0.5))
    b.add(tube(0.038, 0.0355, h + 0.0010, 16), "steel", loc=(0, 0, h * 0.5))
    # núcleo interior de cartão castanho + risca impressa interior
    b.add(tube(r_in, r_in - 0.0040, h - 0.001, 16), "wood_light", loc=(0, 0, h * 0.5))
    b.add(tube(r_in - 0.0038, r_in - 0.0044, 0.016, 16), "red", loc=(0, 0, h * 0.5))
    # aba de fita ligeiramente descolada rente ao rolo (assente em z=0, zero flutuação)
    tail_pts = [
        (0.044, -0.034, 0.0024),   # tangente embutida no rolo
        (0.059, -0.025, 0.0022),
        (0.070, -0.032, 0.0020),
        (0.076, -0.044, 0.0018),   # ponta ligeiramente dobrada
    ]
    tail_rings = []
    for i, (x, y, th) in enumerate(tail_pts):
        if i < len(tail_pts) - 1:
            dx, dy = tail_pts[i + 1][0] - x, tail_pts[i + 1][1] - y
        else:
            dx, dy = x - tail_pts[i - 1][0], y - tail_pts[i - 1][1]
        L = max(1e-6, math.hypot(dx, dy))
        nx, ny = -dy / L * th * 0.5, dx / L * th * 0.5
        tail_rings.append([
            (x - nx, y - ny, 0.0),
            (x + nx, y + ny, 0.0),
            (x + nx, y + ny, h - 0.001),
            (x - nx, y - ny, h - 0.001),
        ])
    b.add(loft(tail_rings), "steel_light")


def build_cloth_rags(b):
    """Pilha orgânica dobrada de 3 panos/trapos rasgados de algodão gasto atados com cordel."""
    def add_folded_rag(z_base, w, d, h, yaw, mat, trim_mat):
        M = Matrix.Translation((0, 0, z_base)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        # secção dobrada com lombada arredondada na frente (-Y) e borda irregular atrás (+Y)
        stations = [
            (-w * 0.50, d * 0.90, h * 0.72),
            (-w * 0.30, d * 1.02, h * 1.04),
            (0.00,      d * 0.96, h * 0.92),  # ligeira cintura onde o cordel aperta!
            (w * 0.30,  d * 1.03, h * 1.05),
            (w * 0.50,  d * 0.88, h * 0.70),
        ]
        rings = []
        for x, ld, lh in stations:
            hd = ld * 0.5
            rings.append([
                (x, -hd * 0.88, 0.0),
                (x,  hd * 0.92, 0.0),
                (x,  hd * 1.00, lh * 0.48),
                (x,  hd * 0.88, lh),
                (x, -hd * 0.84, lh),
                (x, -hd * 1.00, lh * 0.50),
            ])
        b.add(loft(rings), mat, parent=M)
        # dobra/costura visível na frente (-Y)
        b.add(box(w * 0.82, 0.006, h * 0.16), trim_mat, loc=(0, -d * 0.48, h * 0.48), parent=M)

    # 3 camadas orgânicas rodadas com naturalidade
    add_folded_rag(0.000, 0.228, 0.175, 0.028, -9, "gray_cloth", "charcoal")
    add_folded_rag(0.025, 0.214, 0.166, 0.027, 11, "dirty_white", "apron")
    add_folded_rag(0.050, 0.196, 0.152, 0.027, -4, "offwhite", "dirty_white")
    # 2 pontas rasgadas de pano a cair naturalmente até z=0
    b.add(tbox(0.046, 0.052, 0.032, 0.026, 0.010), "gray_cloth", loc=(-0.105, -0.072, 0.005), rot=(0, 0, -24))
    b.add(tbox(0.040, 0.048, 0.026, 0.024, 0.012), "dirty_white", loc=(0.098, -0.068, 0.006), rot=(0, 0, 18))
    # cordel / tira estreita de pano a atar a pilha ao centro + nó superior
    cord_prof = [
        (-0.082, 0.003), (0.082, 0.003),
        (0.086, 0.040), (0.078, 0.077),
        (-0.078, 0.077), (-0.086, 0.040),
    ]
    for i in range(len(cord_prof)):
        y0, z0 = cord_prof[i]
        y1, z1 = cord_prof[(i + 1) % len(cord_prof)]
        seg(b, (0.0, y0, z0), (0.0, y1, z1), 0.016, 0.006, "brown_light")
    # nó no topo + duas pontas curtas apoiadas sobre o pano superior
    b.add(box(0.024, 0.022, 0.012), "brown", loc=(0, -0.006, 0.082), rot=(0, 0, 15))
    seg(b, (0.006, -0.008, 0.082), (0.042, -0.034, 0.078), 0.009, 0.005, "brown_light")
    seg(b, (-0.006, -0.004, 0.082), (-0.038, -0.028, 0.078), 0.009, 0.005, "brown_light")


def build_rope(b):
    """Meada/rolo de corda rústica entrançada (anéis empilhados) atada com 2 voltas e ponta no chão."""
    def add_rope_ring(cx, cy, cz, rx, ry, r_tube, yaw_deg, mat, seg_u=14, seg_v=6):
        M = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
        rings = []
        for i in range(seg_u):
            a = 2.0 * math.pi * i / seg_u
            ca, sa = math.cos(a), math.sin(a)
            p = Vector((rx * ca, ry * sa, 0.0))
            tang = Vector((-rx * sa, ry * ca, 0.0)).normalized()
            up = Vector((0.0, 0.0, 1.0))
            rad = tang.cross(up).normalized()
            ring_pts = []
            for j in range(seg_v):
                ph = 2.0 * math.pi * j / seg_v + i * 0.5  # ligeira torção de corda
                off = rad * (r_tube * math.cos(ph)) + up * (r_tube * math.sin(ph))
                ring_pts.append(tuple(M @ (p + off)))
            rings.append(ring_pts)
        # fechar o anel ligando o último ao primeiro
        rings.append(rings[0])
        b.add(loft(rings, cap_start=False, cap_end=False), mat)

    rt = 0.0155
    # 3 voltas grossas empilhadas (base em z = rt -> toca z=0)
    add_rope_ring(0.0, 0.0, rt,        0.118, 0.092, rt, 0,   "khaki")
    add_rope_ring(0.004, -0.003, 0.044, 0.112, 0.088, rt, 7,   "wood_light")
    add_rope_ring(-0.003, 0.004, 0.072, 0.105, 0.082, rt, -5,  "khaki")
    # 2 voltas transversais de amarração a segurar a meada na frente-esquerda
    for ang_deg, mat in ((-18, "wood"), (-6, "brown_light")):
        rad = math.radians(ang_deg)
        wx, wy = 0.110 * math.cos(rad), 0.086 * math.sin(rad)
        Mw = (Matrix.Translation((wx, wy, 0.044))
              @ Matrix.Rotation(rad + math.pi * 0.5, 4, "Z")
              @ Matrix.Rotation(math.radians(90), 4, "Y"))
        b.add(tube(0.048, 0.036, 0.015, 10), mat, parent=Mw, scale=(1.0, 0.58, 1.0))
    # ponta solta de corda a sair tangente do anel inferior e pousada em z=0
    tail_path = [
        (0.045, -0.086, rt),
        (0.092, -0.096, rt),
        (0.132, -0.108, rt),
        (0.156, -0.096, rt),
    ]
    tail_rings = []
    for i, pt in enumerate(tail_path):
        p = Vector(pt)
        if i < len(tail_path) - 1:
            t = (Vector(tail_path[i + 1]) - p).normalized()
        else:
            t = (p - Vector(tail_path[i - 1])).normalized()
        up = Vector((0, 0, 1))
        rad = t.cross(up).normalized()
        rr = rt * (0.95 if i < len(tail_path) - 1 else 0.78)
        tail_rings.append([
            tuple(p + rad * (rr * math.cos(2 * math.pi * j / 6)) + up * (rr * math.sin(2 * math.pi * j / 6)))
            for j in range(6)
        ])
    b.add(loft(tail_rings, cap_start=True, cap_end=True), "wood_light")
    # fita/ponta atada perfeitamente alinhada com a extremidade solta
    seg(b, (0.145, -0.101, rt), (0.157, -0.095, rt), 0.024, 0.024, "brown")


def build_wire_spool(b):
    """Bobina de fio de cobre com abas em plástico/madeira escura, núcleo oco e ponta de fio no chão."""
    # abas inferior e superior (12 lados, ocos ao centro para passagem do eixo)
    b.add(tube(0.072, 0.018, 0.013, 12), "dark", loc=(0, 0, 0.0065))
    b.add(tube(0.072, 0.018, 0.013, 12), "dark", loc=(0, 0, 0.1235))
    # núcleo oco interior + raios de reforço + pequeno rótulo técnico no topo
    b.add(tube(0.025, 0.018, 0.118, 10), "charcoal", loc=(0, 0, 0.065))
    for i in range(4):
        a = math.radians(i * 90 + 45)
        b.add(box(0.040, 0.009, 0.003), "gunmetal",
              loc=(0.046 * math.cos(a), 0.046 * math.sin(a), 0.131), rot=(0, 0, i * 90 + 45))
    b.add(box(0.030, 0.018, 0.0022), "yellow", loc=(0.0, -0.046, 0.1312))
    b.add(box(0.020, 0.005, 0.0026), "dark", loc=(0.0, -0.046, 0.1315))
    # fio de cobre enrolado em 6 voltas salientes (lathe estriado limpo)
    wire_prof = [(0.026, 0.013)]
    n_turns = 6
    z0, z1 = 0.014, 0.116
    dz = (z1 - z0) / n_turns
    for k in range(n_turns):
        zb = z0 + k * dz
        wire_prof.append((0.0535, zb))
        wire_prof.append((0.0595, zb + dz * 0.5))
    wire_prof.append((0.0535, z1))
    wire_prof.append((0.026, 0.117))
    b.add(lathe(wire_prof, 12), "copper")
    # 2 anéis de contraste em latão/cobre claro para leitura das espiras
    for zw in (0.042, 0.084):
        b.add(cyl(0.0602, 0.0602, 0.006, 12, cap=False), "brass", loc=(0, 0, zw))
    # ponta de fio de cobre a sair da lateral em curva suave até ao chão (z=0)
    wire_path = [
        (0.054, -0.018, 0.044),
        (0.068, -0.030, 0.032),
        (0.078, -0.046, 0.014),
        (0.086, -0.062, 0.0040),
        (0.082, -0.078, 0.0038),
        (0.066, -0.088, 0.0038),
    ]
    wrings = []
    rw = 0.0036
    prev_side = Vector((1, 0, 0))
    for i, pt in enumerate(wire_path):
        p = Vector(pt)
        if i == 0:
            t = (Vector(wire_path[1]) - p).normalized()
        elif i == len(wire_path) - 1:
            t = (p - Vector(wire_path[-2])).normalized()
        else:
            t = (Vector(wire_path[i + 1]) - Vector(wire_path[i - 1])).normalized()
        # transporte paralelo simples para evitar torção no cotovelo
        side = prev_side - t * prev_side.dot(t)
        if side.length < 1e-4:
            side = t.cross(Vector((0, 0, 1)))
        side.normalize()
        prev_side = side
        n_up = t.cross(side).normalized()
        wrings.append([
            tuple(p + side * (rw * math.cos(2 * math.pi * j / 6)) + n_up * (rw * math.sin(2 * math.pi * j / 6)))
            for j in range(6)
        ])
    b.add(loft(wrings), "copper")


def build_circuit_board(b):
    """Placa PCB verde-escuro com ICs pretos, condensadores, trilhas douradas, furos e conector."""
    # placa PCB base assente em z=0 (espessura 4.5 mm)
    b.add(box(0.196, 0.142, 0.0045), "pcb_green", loc=(0, 0, 0.00225))
    # furos de montagem dourados nos 4 cantos (anel hexagonal limpo)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.add(cyl(0.0085, 0.0085, 0.0054, 6), "gold", loc=(sx * 0.084, sy * 0.058, 0.0028))
            b.add(cyl(0.0042, 0.0042, 0.0060, 6), "black", loc=(sx * 0.084, sy * 0.058, 0.0030))
    # microcontrolador principal (QFP preto com pinos metálicos e marcação branca)
    b.add(box(0.044, 0.044, 0.0085), "charcoal_dark", loc=(-0.010, 0.004, 0.0085))
    b.add(box(0.0055, 0.0055, 0.0015), "offwhite", loc=(-0.024, -0.010, 0.0132))
    for s in (-1, 1):
        b.add(box(0.036, 0.004, 0.003), "steel_light", loc=(-0.010, 0.004 + s * 0.0235, 0.0058))
        b.add(box(0.004, 0.036, 0.003), "steel_light", loc=(-0.010 + s * 0.0235, 0.004, 0.0058))
    # 2 chips integrados retangulares secundários
    for cx, cy, sx, sy in ((0.048, 0.028, 0.032, 0.016), (-0.056, -0.032, 0.028, 0.014)):
        b.add(box(sx, sy, 0.0075), "black", loc=(cx, cy, 0.0080))
        for s in (-1, 1):
            b.add(box(sx * 0.84, 0.003, 0.003), "steel_light", loc=(cx, cy + s * (sy * 0.5 + 0.0015), 0.0058))
    # 3 condensadores eletrolíticos cilíndricos verticais (2 grandes, 1 médio)
    caps = [
        (0.056, -0.028, 0.0105, 0.022, "blue_dark"),
        (0.032, -0.034, 0.0090, 0.019, "dark"),
        (-0.064, 0.026, 0.0085, 0.018, "blue_dark"),
    ]
    for cx, cy, r, h, mat in caps:
        b.add(cyl(r, r, h, 8), mat, loc=(cx, cy, 0.0045 + h * 0.5))
        b.add(cyl(r * 0.88, r * 0.88, 0.0020, 8), "steel_light", loc=(cx, cy, 0.0045 + h + 0.0005))
    # bobina de cobre (indutor toroidal) + 3 resistências coloridas
    b.add(tube(0.013, 0.006, 0.009, 8), "copper", loc=(0.012, 0.044, 0.0090))
    for rx, ry in ((-0.038, 0.042), (-0.018, 0.042), (0.046, 0.000)):
        b.add(box(0.014, 0.0065, 0.0065), "wood_light", loc=(rx, ry, 0.0080))
        b.add(box(0.003, 0.0070, 0.0070), "red", loc=(rx - 0.003, ry, 0.0080))
        b.add(box(0.003, 0.0070, 0.0070), "gold", loc=(rx + 0.003, ry, 0.0080))
    # trilhas douradas em relevo (assentes claramente acima da placa, sem z-fighting)
    traces = [
        (-0.010, -0.044, 0.004, 0.042),
        (0.004, -0.044, 0.004, 0.042),
        (-0.052, 0.004, 0.034, 0.0035),
        (0.024, 0.018, 0.028, 0.0035),
        (-0.046, -0.012, 0.026, 0.0035),
        (0.026, -0.012, 0.042, 0.0035),
    ]
    for tx, ty, tsx, tsy in traces:
        b.add(box(tsx, tsy, 0.0014), "gold", loc=(tx, ty, 0.0052))
    # conector de borda dourado (edge pins) na frente (-Y)
    b.add(box(0.068, 0.014, 0.0042), "pcb_green", loc=(-0.004, -0.075, 0.0021))
    for i in range(6):
        px = -0.029 + i * 0.010
        b.add(box(0.005, 0.012, 0.0052), "gold", loc=(px, -0.075, 0.0026))
    # conector metálico lateral (I/O blindado na esquerda -X)
    b.add(box(0.022, 0.036, 0.018), "steel_light", loc=(-0.092, -0.006, 0.0135))
    b.add(box(0.004, 0.026, 0.011), "black", loc=(-0.102, -0.006, 0.0135))
    # bloco de pinos header na direita (+X)
    b.add(box(0.010, 0.044, 0.010), "black", loc=(0.088, 0.012, 0.0095))
    for i in range(4):
        b.add(box(0.0032, 0.0032, 0.009), "gold", loc=(0.088, -0.003 + i * 0.010, 0.0175))


def build_steel_pipe(b):
    """Tubo de aço galvanizado/enferrujado deitado em z=0 com roscas, luva roscada, cotovelo e válvula."""
    zc = 0.030  # eixo do tubo (luvas/cotovelo de raio 0.030 tocam z=0)
    # corpo principal oco ao longo de X (de x=-0.195 a x=+0.155)
    b.add(tube(0.022, 0.0155, 0.350, 10), "steel", loc=(-0.020, 0.010, zc), rot=(0, 90, 0))
    # manchas/faixas de ferrugem exteriores no tubo (sem faces internas redundantes)
    b.add(cyl(0.0226, 0.0226, 0.072, 10, cap=False), "rust", loc=(0.045, 0.010, zc), rot=(0, 90, 0))
    b.add(cyl(0.0226, 0.0226, 0.035, 10, cap=False), "rust_dark", loc=(-0.095, 0.010, zc), rot=(0, 90, 0))
    # ponta esquerda roscada (oca na ponta + anéis exteriores de rosca)
    b.add(tube(0.0215, 0.0155, 0.026, 10), "steel_light", loc=(-0.206, 0.010, zc), rot=(0, 90, 0))
    for rx in (-0.214, -0.206, -0.198):
        b.add(cyl(0.0235, 0.0235, 0.0052, 10), "gunmetal", loc=(rx, 0.010, zc), rot=(0, 90, 0))
    # luva/união roscada (coupling) com sextavado central em x=-0.138 (assente em z=0)
    b.add(cyl(0.030, 0.030, 0.054, 10), "gunmetal", loc=(-0.138, 0.010, zc), rot=(0, 90, 0))
    b.add(cyl(0.031, 0.031, 0.022, 6), "rust_dark", loc=(-0.138, 0.010, zc), rot=(0, 90, 0))
    # colar/flange discreta no centro + pequena válvula de corte vermelha no topo
    b.add(cyl(0.030, 0.030, 0.022, 10), "gunmetal", loc=(-0.018, 0.010, zc), rot=(0, 90, 0))
    b.add(cyl(0.0085, 0.008, 0.024, 6), "brass", loc=(-0.018, 0.010, zc + 0.032))
    b.add(tube(0.022, 0.015, 0.007, 8), "red", loc=(-0.018, 0.010, zc + 0.044))
    b.add(box(0.038, 0.0055, 0.0055), "red", loc=(-0.018, 0.010, zc + 0.044))
    b.add(box(0.0055, 0.038, 0.0055), "red", loc=(-0.018, 0.010, zc + 0.044))
    b.add(cyl(0.005, 0.005, 0.010, 6), "steel_light", loc=(-0.018, 0.010, zc + 0.046))
    # cotovelo de 90° na ponta direita (+X), virando para a frente (-Y) com boca oca visível!
    b.add(cyl(0.030, 0.030, 0.024, 10), "rust_dark", loc=(0.158, 0.010, zc), rot=(0, 90, 0))
    elbow_rings = []
    for k in range(4):
        ang = math.radians(k * 30.0)  # 0° (+X) até 90° (-Y)
        cx_e = 0.168 + 0.034 * math.sin(ang)
        cy_e = 0.010 - 0.034 * (1.0 - math.cos(ang))
        tx, ty = math.cos(ang), -math.sin(ang)
        nx, ny = -ty, tx
        rr = 0.025
        elbow_rings.append([
            (cx_e + nx * rr * math.cos(2 * math.pi * j / 10),
             cy_e + ny * rr * math.cos(2 * math.pi * j / 10),
             zc + rr * math.sin(2 * math.pi * j / 10))
            for j in range(10)
        ])
    b.add(loft(elbow_rings, cap_start=True, cap_end=False), "gunmetal")
    # colar frontal oco do cotovelo apontado para -Y (assente em z=0) + interior escuro
    b.add(tube(0.030, 0.017, 0.028, 10), "rust_dark", loc=(0.202, -0.034, zc), rot=(90, 0, 0))
    b.add(cyl(0.017, 0.017, 0.014, 10), "black", loc=(0.202, -0.028, zc), rot=(90, 0, 0))


def build_gunpowder(b):
    """Lata metálica escura de pólvora com tampa vermelha/latão, rótulo de perigo e montinho de pó."""
    # lata posicionada ligeiramente recuada (+Y) para o montinho de pó ficar bem à frente (-Y)
    oy = 0.018
    # virola base + corpo retangular chanfrado + ombros inclinados + topo
    b.add(box(0.116, 0.072, 0.008), "gunmetal", loc=(0, oy, 0.004))
    b.add(tbox(0.112, 0.068, 0.114, 0.070, 0.132), "charcoal", loc=(0, oy, 0.074))
    b.add(tbox(0.114, 0.070, 0.088, 0.050, 0.020), "gunmetal", loc=(0, oy, 0.150))
    # costura lateral vertical discreta
    for s in (-1, 1):
        b.add(box(0.004, 0.008, 0.132), "dark", loc=(s * 0.057, oy, 0.074))
    # gargalo em latão + tampa de rosca vermelha estriada
    b.add(cyl(0.018, 0.018, 0.014, 10), "brass", loc=(0, oy, 0.167))
    b.add(cyl(0.021, 0.020, 0.018, 10), "red", loc=(0, oy, 0.181))
    b.add(cyl(0.016, 0.016, 0.003, 10), "rust_dark", loc=(0, oy, 0.191))
    # rótulo envolvente de perigo (amarelo + faixas vermelhas + losango de perigo na frente -Y)
    b.add(box(0.1165, 0.0725, 0.076), "yellow", loc=(0, oy, 0.076))
    b.add(box(0.1175, 0.0735, 0.013), "red", loc=(0, oy, 0.108))
    b.add(box(0.1175, 0.0735, 0.010), "red", loc=(0, oy, 0.044))
    # símbolo de perigo (losango vermelho + ponto escuro) na face frontal (-Y)
    fy = oy - 0.0372
    b.add(box(0.028, 0.003, 0.028), "red", loc=(0, fy, 0.076), rot=(0, 45, 0))
    b.add(box(0.006, 0.0036, 0.014), "black", loc=(0, fy - 0.0005, 0.080))
    b.add(box(0.006, 0.0036, 0.005), "black", loc=(0, fy - 0.0005, 0.068))
    # montinho cónico de pólvora escura derramado à frente em z=0 + grãos soltos
    pile_prof = [
        (0.036, 0.000),
        (0.030, 0.006),
        (0.020, 0.015),
        (0.008, 0.023),
        (0.000, 0.027),
    ]
    b.add(lathe(pile_prof, 10), "black", loc=(0.012, -0.044, 0.0), scale=(1.15, 0.88, 1.0))
    b.add(lathe([(0.018, 0.0), (0.012, 0.006), (0.0, 0.012)], 8), "charcoal_dark", loc=(-0.022, -0.038, 0.0))
    for gx, gy, gs in ((-0.042, -0.052, 0.0045), (0.048, -0.054, 0.0040),
                       (0.026, -0.074, 0.0038), (-0.008, -0.068, 0.0042)):
        b.add(box(gs, gs, gs * 0.7), "black", loc=(gx, gy, gs * 0.35), rot=(0, 0, gx * 800))


def build_alcohol_bottle(b):
    """Garrafa de vidro âmbar de álcool/desinfetante (lathe) com tampa branca e rótulo com cruz."""
    profile = [
        (0.034, 0.000),
        (0.041, 0.008),
        (0.042, 0.022),
        (0.042, 0.142),
        (0.039, 0.158),
        (0.029, 0.176),   # ombros curvos
        (0.019, 0.192),
        (0.0155, 0.200),  # gargalo estreito
        (0.0155, 0.226),
        (0.0175, 0.230),  # anel da boca
        (0.0160, 0.234),
    ]
    b.add(lathe(profile, 12), "glass_amber")
    # tampa/rolha branca estriada no topo
    b.add(cyl(0.0182, 0.0182, 0.005, 12), "offwhite", loc=(0, 0, 0.233))
    b.add(cyl(0.0186, 0.0178, 0.020, 12), "med_white", loc=(0, 0, 0.245))
    b.add(cyl(0.0150, 0.0150, 0.0025, 12), "offwhite", loc=(0, 0, 0.256))
    # rótulo envolvente creme + faixas vermelhas + cruz vermelha frontal (sem z-fighting)
    b.add(cyl(0.0430, 0.0430, 0.082, 12), "paper", loc=(0, 0, 0.086))
    b.add(cyl(0.0435, 0.0435, 0.008, 12), "red", loc=(0, 0, 0.120))
    b.add(cyl(0.0435, 0.0435, 0.008, 12), "red", loc=(0, 0, 0.052))
    # cruz médica vermelha na frente (-Y) feita com 3 blocos sem sobreposição coplanar
    b.add(box(0.009, 0.003, 0.032), "red", loc=(0, -0.0436, 0.086))
    for s in (-1, 1):
        b.add(box(0.0115, 0.003, 0.009), "red", loc=(s * 0.01025, -0.0436, 0.086))


def build_seeds_pack(b):
    """2 saquetas kraft de sementes sobrepostas com faixa verde e folha + 4 sementes em z=0."""
    def add_packet(M, paper_mat, band_mat):
        # saqueta selada ligeiramente almofadada no centro
        b.add(box(0.104, 0.144, 0.004), "paper", loc=(0, 0, 0.002), parent=M)
        b.add(tbox(0.098, 0.122, 0.086, 0.108, 0.011), paper_mat, loc=(0, 0, 0.0085), parent=M)
        # costuras seladas no topo e base da saqueta
        for sy in (-0.068, 0.068):
            b.add(box(0.104, 0.009, 0.0052), "wood_light", loc=(0, sy, 0.0026), parent=M)
        # faixa verde + janela creme + ícone geométrico de folha na frente (topo da saqueta)
        b.add(box(0.088, 0.026, 0.0025), band_mat, loc=(0, 0.032, 0.0145), parent=M)
        b.add(box(0.060, 0.052, 0.0022), "offwhite", loc=(0, -0.014, 0.0142), parent=M)
        # folha geométrica + caule
        b.add(box(0.005, 0.022, 0.0026), "moss_dark", loc=(0, -0.026, 0.0155), parent=M)
        b.add(leaf_geo(0.034, 0.024, arch=0.003, thick=0.0025), "leaf",
              loc=(0, -0.022, 0.0155), rot=(0, 0, -24), parent=M)
        b.add(leaf_geo(0.024, 0.018, arch=0.002, thick=0.0025), "moss",
              loc=(0, -0.024, 0.0155), rot=(0, 0, 32), parent=M)

    # saqueta 1 deitada em z=0
    M1 = Matrix.Translation((-0.012, 0.012, 0.0)) @ Matrix.Rotation(math.radians(-8), 4, "Z")
    add_packet(M1, "wood_light", "moss_dark")
    # saqueta 2 apoiada em cima e ligeiramente rodada (totalmente assente, sem flutuar!)
    M2 = (Matrix.Translation((0.014, 0.018, 0.014))
          @ Matrix.Rotation(math.radians(14), 4, "Z")
          @ Matrix.Rotation(math.radians(4.5), 4, "X"))
    add_packet(M2, "paper", "leaf")
    # 4 sementes pequenas assentes em z=0 à frente (-Y)
    seeds = [
        (-0.028, -0.078, 25, "soil"),
        (-0.006, -0.088, -18, "brown"),
        (0.018, -0.082, 42, "wood_dark"),
        (0.038, -0.074, -35, "soil"),
    ]
    for sx, sy, yaw, smat in seeds:
        b.add(lathe([(0.0, -0.007), (0.0046, -0.002), (0.0040, 0.004), (0.0, 0.008)], 6),
              smat, loc=(sx, sy, 0.0042), rot=(90, 0, yaw), scale=(1.0, 0.80, 1.0))


def build_cooked_meal(b):
    """Tigela esmaltada de campismo (oca via lathe) com guisado quente em relevo + colher apoiada."""
    # tigela esmaltada oca em revolução (parede exterior + rebordo + parede interior até ao caldo)
    bowl_prof = [
        (0.056, 0.000),
        (0.062, 0.006),
        (0.080, 0.028),
        (0.092, 0.056),
        (0.095, 0.068),
        (0.099, 0.073),   # aba exterior do rebordo
        (0.094, 0.077),
        (0.087, 0.072),   # parede interior
        (0.083, 0.054),
    ]
    b.add(lathe(bowl_prof, 14), "enamel_blue")
    # rebordo metálico contrastante + base metálica escura
    b.add(tube(0.0995, 0.0875, 0.0075, 14), "steel_light", loc=(0, 0, 0.074))
    b.add(cyl(0.058, 0.058, 0.004, 14), "dark", loc=(0, 0, 0.002))
    # superfície do guisado quente (ligeiramente abaulada no centro)
    stew_prof = [
        (0.084, 0.050),
        (0.084, 0.058),
        (0.048, 0.062),
        (0.000, 0.063),
    ]
    b.add(lathe(stew_prof, 14), "stew")
    # pedaços saborosos de carne, cenoura, batata e ervas em relevo na superfície do guisado
    chunks = [
        # carne estufada
        (-0.032, -0.018, 0.063, 0.024, 0.018, 0.014, 20, "rust_dark"),
        (0.026, 0.016, 0.063, 0.026, 0.020, 0.014, -35, "brown"),
        (-0.006, 0.034, 0.062, 0.022, 0.017, 0.013, 12, "rust_dark"),
        (0.004, -0.026, 0.064, 0.020, 0.018, 0.013, 45, "brown"),
        # cenoura
        (0.034, -0.022, 0.063, 0.014, 0.014, 0.011, 15, "carrot"),
        (-0.042, 0.018, 0.062, 0.013, 0.014, 0.010, -25, "carrot"),
        (0.002, 0.006, 0.065, 0.015, 0.012, 0.011, 30, "carrot"),
        # batata
        (-0.024, 0.012, 0.064, 0.018, 0.015, 0.012, -15, "paper"),
        (0.038, -0.002, 0.062, 0.016, 0.014, 0.011, 22, "offwhite"),
        # ervas / ervilhas
        (-0.014, -0.004, 0.065, 0.009, 0.009, 0.007, 10, "leaf"),
        (0.018, -0.008, 0.065, 0.008, 0.009, 0.007, 40, "moss"),
        (-0.028, 0.032, 0.062, 0.009, 0.008, 0.007, -18, "leaf"),
        (0.014, 0.034, 0.062, 0.008, 0.008, 0.007, 25, "leaf"),
    ]
    for cx, cy, cz, sx, sy, sz, yaw, mat in chunks:
        b.add(tbox(sx, sy, sx * 0.80, sy * 0.80, sz), mat, loc=(cx, cy, cz), rot=(8, -6, yaw))
    # colher metálica apoiada firmemente na borda direita-frente e mergulhada no guisado
    Msp = (Matrix.Translation((0.074, -0.045, 0.074))
           @ Matrix.Rotation(math.radians(-32), 4, "Z")
           @ Matrix.Rotation(math.radians(-20), 4, "Y"))
    # cabo da colher (de fora para dentro, ligeiramente saliente para boa leitura)
    b.add(tbox(0.011, 0.016, 0.0065, 0.0085, 0.132), "steel_light", loc=(0.026, 0, 0.004), rot=(0, -90, 0), parent=Msp)
    # concha da colher parcialmente mergulhada no caldo
    b.add(cyl(0.017, 0.014, 0.005, 8), "steel_light", loc=(-0.048, 0, 0.001), scale=(1.25, 0.85, 1.0), parent=Msp)
    b.add(cyl(0.013, 0.013, 0.003, 8), "steel", loc=(-0.048, 0, 0.003), scale=(1.20, 0.80, 1.0), parent=Msp)


def build_hammer(b):
    """Martelo de carpinteiro deitado em z=0: cabo ergonómico de madeira, pega escura e cabeça com unhas."""
    zc = 0.022  # altura do eixo central (cabeça com 0.040 de altura -> assente em z=0)

    def h_ring(x, ry, rz, seg=8):
        return [(x, ry * math.cos(2 * math.pi * i / seg),
                 zc + rz * math.sin(2 * math.pi * i / seg)) for i in range(seg)]

    # cabo ergonómico de madeira (loft de secções ovais ao longo de X)
    b.add(loft([
        h_ring(-0.165, 0.017, 0.014),  # extremidade da pega
        h_ring(-0.110, 0.015, 0.013),
        h_ring(-0.045, 0.014, 0.012),
        h_ring(0.025,  0.013, 0.011),  # pescoço fino
        h_ring(0.088,  0.015, 0.013),
        h_ring(0.145,  0.016, 0.014),  # olho da cabeça
    ]), "wood")
    # pega escura antiderrapante na metade traseira do cabo
    b.add(loft([
        h_ring(-0.168, 0.0185, 0.0155),
        h_ring(-0.115, 0.0165, 0.0142),
        h_ring(-0.052, 0.0155, 0.0132),
    ]), "rubber")
    for rx in (-0.148, -0.122, -0.096, -0.070):
        b.add(cyl(0.0165, 0.0165, 0.008, 8), "dark", loc=(rx, 0, zc), rot=(0, 90, 0), scale=(0.88, 1.06, 1.0))
    # cunha metálica visível na ponta do olho
    b.add(box(0.008, 0.022, 0.018), "wood_dark", loc=(0.147, 0, zc))
    b.add(box(0.009, 0.014, 0.005), "steel", loc=(0.148, 0, zc))

    # cabeça de aço forjado (em x=+0.118, eixo de batida ao longo de Y)
    hx = 0.118
    # bloco central do olho + faces laterais
    b.add(box(0.050, 0.040, 0.036), "gunmetal", loc=(hx, 0.0, zc))
    # pescoço e face plana redonda de bater virada para a frente (-Y)
    Mface = Matrix.Translation((hx, -0.020, zc)) @ Matrix.Rotation(math.radians(90), 4, "X")
    face_prof = [
        (0.016, 0.000),
        (0.0125, 0.018),  # pescoço estreito
        (0.0175, 0.034),  # campânula da cabeça
        (0.0180, 0.048),  # face de batida
    ]
    b.add(lathe(face_prof, 10), "gunmetal", parent=Mface)
    b.add(cyl(0.0175, 0.0175, 0.005, 10), "steel_light", loc=(hx, -0.070, zc), rot=(90, 0, 0))
    # unhas duplas curvas de arrancar pregos viradas para +Y (com abertura em V real entre elas!)
    # base das unhas
    b.add(tbox(0.046, 0.034, 0.032, 0.032, 0.024), "gunmetal", loc=(hx - 0.002, 0.028, zc), rot=(-90, 0, 0))
    # 2 unhas separadas em Z (ou X? O martelo está deitado de lado: plano das unhas é XY, abertura em Z!)
    # Espera: se a largura do olho está em Z (0.036) e o plano da cabeça é XY, as duas unhas lado a lado ficam em Z = zc ± 0.010!
    for sz in (-1, 1):
        z_in = zc + sz * 0.0050
        z_out = zc + sz * 0.0175
        claw_rings = [
            [(hx - 0.016, 0.032, z_in), (hx + 0.014, 0.032, z_in),
             (hx + 0.014, 0.032, z_out), (hx - 0.016, 0.032, z_out)],
            [(hx - 0.024, 0.056, z_in + sz * 0.0012), (hx + 0.002, 0.056, z_in + sz * 0.0012),
             (hx + 0.002, 0.056, z_out - sz * 0.0012), (hx - 0.024, 0.056, z_out - sz * 0.0012)],
            [(hx - 0.044, 0.076, z_in + sz * 0.0020), (hx - 0.026, 0.076, z_in + sz * 0.0020),
             (hx - 0.026, 0.076, z_out - sz * 0.0032), (hx - 0.044, 0.076, z_out - sz * 0.0032)],
        ]
        b.add(loft(claw_rings), "steel")
        # pontas polidas das unhas
        tip_rings = [
            claw_rings[-1],
            [(hx - 0.056, 0.084, z_in + sz * 0.0025), (hx - 0.048, 0.084, z_in + sz * 0.0025),
             (hx - 0.048, 0.084, z_out - sz * 0.0045), (hx - 0.056, 0.084, z_out - sz * 0.0045)],
        ]
        b.add(loft(tip_rings), "steel_light")


def build_wrench(b):
    """Chave de bocas combinada metálica deitada em z=0: haste rebaixada, boca em U e luneta oca."""
    # haste central forjada com abas salientes e painel central rebaixado
    b.add(box(0.192, 0.024, 0.008), "steel", loc=(0.002, 0, 0.005))
    for sy in (-1, 1):
        b.add(box(0.186, 0.0055, 0.012), "steel_light", loc=(0.002, sy * 0.010, 0.006))
    b.add(box(0.168, 0.009, 0.0095), "gunmetal", loc=(0.002, 0, 0.0055))
    # boca aberta em U na ponta esquerda (-X), rodada 15° (clássico de chave combinada)
    Mu = Matrix.Translation((-0.114, -0.004, 0.007)) @ Matrix.Rotation(math.radians(15), 4, "Z")
    # base/calcanhar da boca aberta
    b.add(box(0.032, 0.064, 0.014), "steel_light", loc=(0.008, 0, 0), parent=Mu)
    # 2 maxilas paralelas formando a boca aberta em U voltada para -X
    for sy in (-1, 1):
        jaw_rings = [
            [(0.002, sy * 0.015, -0.007), (0.002, sy * 0.036, -0.007),
             (0.002, sy * 0.036,  0.007), (0.002, sy * 0.015,  0.007)],
            [(-0.022, sy * 0.015, -0.0065), (-0.022, sy * 0.034, -0.0065),
             (-0.022, sy * 0.034,  0.0065), (-0.022, sy * 0.015,  0.0065)],
            [(-0.042, sy * 0.016, -0.0055), (-0.038, sy * 0.026, -0.0055),
             (-0.038, sy * 0.026,  0.0055), (-0.042, sy * 0.016,  0.0055)],
        ]
        b.add(loft(jaw_rings), "steel_light", parent=Mu)
        # chanfro escuro nas faces interiores das maxilas
        b.add(box(0.036, 0.003, 0.011), "steel", loc=(-0.018, sy * 0.0145, 0), parent=Mu)
    # transição inclinada forjada + anel/luneta oca (12 lados) na ponta direita (+X)
    neck_rings = [
        [(0.092, -0.012, 0.000), (0.092, 0.012, 0.000), (0.092, 0.012, 0.012), (0.092, -0.012, 0.012)],
        [(0.116, -0.012, 0.008), (0.116, 0.012, 0.008), (0.116, 0.012, 0.022), (0.116, -0.012, 0.022)],
    ]
    b.add(loft(neck_rings), "steel_light")
    b.add(tube(0.027, 0.0165, 0.014, 12), "steel_light", loc=(0.132, 0, 0.015))
    b.add(tube(0.017, 0.0145, 0.012, 12), "gunmetal", loc=(0.132, 0, 0.015))


# ===========================================================================
# LOTE 9 — 6 ITENS CRAFTAVEIS / MODS + 1 ARMA IMPROVISADA
# ===========================================================================
def build_lockpick_set(b):
    """Carteira de couro aberta em V suave sobre z=0 com tira elástica e 4 gazuas distintas."""
    # base frontal plana assente em z=0 (0.178 x 0.092 x 0.007)
    b.add(box(0.178, 0.092, 0.007), "brown", loc=(0, -0.022, 0.0035))
    # forro interior mais escuro ligeiramente saliente
    b.add(box(0.164, 0.080, 0.002), "charcoal", loc=(0, -0.022, 0.0080))
    # rebordo cosido frontal e botão metálico de fecho
    b.add(box(0.178, 0.006, 0.009), "brown_light", loc=(0, -0.066, 0.0045))
    b.add(cyl(0.0065, 0.0065, 0.004, 8), "brass", loc=(0, -0.058, 0.0095))
    # lombada/dobradiça cilíndrica traseira ligando sem folgas à aba superior
    b.add(cyl(0.0055, 0.0055, 0.178, 8), "brown_light", loc=(0, 0.024, 0.0055), rot=(0, 90, 0))
    # aba traseira aberta em V suave (~24° para cima)
    Mflap = Matrix.Translation((0, 0.024, 0.0055)) @ Matrix.Rotation(math.radians(24), 4, "X")
    b.add(box(0.178, 0.058, 0.007), "brown", loc=(0, 0.029, 0.0), parent=Mflap)
    b.add(box(0.164, 0.048, 0.002), "charcoal", loc=(0, 0.029, 0.0042), parent=Mflap)
    b.add(box(0.178, 0.006, 0.009), "brown_light", loc=(0, 0.056, 0.0), parent=Mflap)
    b.add(cyl(0.0060, 0.0060, 0.003, 8), "brass", loc=(0, 0.046, 0.0062), parent=Mflap)

    # tira elástica interior a segurar os 4 cabos das gazuas + 5 costuras divisórias
    b.add(box(0.148, 0.016, 0.0026), "tape", loc=(0, -0.002, 0.0162))
    for sx in (-0.072, -0.036, 0.0, 0.036, 0.072):
        b.add(box(0.005, 0.018, 0.0085), "brown_light", loc=(sx, -0.002, 0.0128))

    # --- 4 gazuas de aço pousadas sobre o forro (z base = 0.009), pontas viradas para -Y ---
    z_pick = 0.0115

    def add_pick_handle(x):
        b.add(box(0.010, 0.046, 0.0045), "gunmetal", loc=(x, 0.002, z_pick))
        b.add(box(0.0108, 0.005, 0.0052), "steel", loc=(x, -0.017, z_pick))
        b.add(cyl(0.0022, 0.0022, 0.0052, 6), "brass", loc=(x, 0.016, z_pick))

    # 1. Gazua gancho (hook) — x = -0.054
    x1 = -0.054
    add_pick_handle(x1)
    b.add(box(0.0034, 0.044, 0.0026), "steel_light", loc=(x1, -0.040, z_pick))
    seg(b, (x1, -0.060, z_pick), (x1 - 0.007, -0.066, z_pick + 0.002), 0.0030, 0.0024, "steel_light")
    seg(b, (x1 - 0.007, -0.066, z_pick + 0.002), (x1 - 0.010, -0.060, z_pick + 0.003), 0.0024, 0.0022, "steel")

    # 2. Gazua ancinho / ondulada (rake) — x = -0.018
    x2 = -0.018
    add_pick_handle(x2)
    b.add(box(0.0034, 0.032, 0.0026), "steel_light", loc=(x2, -0.034, z_pick))
    rake_pts = [
        (x2, -0.049, z_pick),
        (x2 - 0.0055, -0.053, z_pick),
        (x2 + 0.0010, -0.057, z_pick),
        (x2 - 0.0060, -0.061, z_pick),
        (x2 + 0.0005, -0.065, z_pick),
        (x2 - 0.0045, -0.068, z_pick),
    ]
    for i in range(len(rake_pts) - 1):
        seg(b, rake_pts[i], rake_pts[i + 1], 0.0028, 0.0024, "steel_light")

    # 3. Gazua diamante (diamond) — x = +0.018
    x3 = 0.018
    add_pick_handle(x3)
    b.add(box(0.0034, 0.040, 0.0026), "steel_light", loc=(x3, -0.038, z_pick))
    # ponta losango saliente
    b.add(box(0.0085, 0.0085, 0.0026), "steel_light", loc=(x3 - 0.002, -0.061, z_pick), rot=(0, 0, 45))

    # 4. Chave de tensão em L (tension wrench) — x = +0.054
    x4 = 0.054
    b.add(box(0.0048, 0.072, 0.0026), "steel", loc=(x4, -0.012, z_pick))
    # torção central + dobra em L a 90° para a frente/cima
    b.add(box(0.0062, 0.014, 0.0042), "steel_light", loc=(x4, -0.030, z_pick), rot=(0, 35, 0))
    b.add(box(0.0048, 0.0030, 0.018), "steel_light", loc=(x4, -0.047, z_pick + 0.008))
    b.add(box(0.015, 0.0046, 0.0028), "steel", loc=(x4 + 0.006, 0.023, z_pick))


def build_blueprint(b):
    """Esquema técnico azul-cianótipo parcialmente desenrolado com rolo, diagrama, lápis e peso."""
    # folha plana estendida assente em z=0 (x = -0.140 .. +0.175, y = -0.118 .. +0.118)
    sheet_w = 0.315
    sheet_d = 0.236
    b.add(box(sheet_w, sheet_d, 0.0032), "blueprint_blue", loc=(0.0175, 0.0, 0.0016))
    # ligeira ondulação natural na borda direita (+X)
    curl_rings = [
        [(0.173, -0.118, 0.000), (0.173, 0.118, 0.000), (0.173, 0.118, 0.0032), (0.173, -0.118, 0.0032)],
        [(0.184, -0.118, 0.003), (0.184, 0.118, 0.003), (0.184, 0.118, 0.0062), (0.184, -0.118, 0.0062)],
        [(0.191, -0.118, 0.009), (0.191, 0.118, 0.009), (0.191, 0.118, 0.0120), (0.191, -0.118, 0.0120)],
    ]
    b.add(loft(curl_rings), "blueprint_blue")

    # rolo enrolado na extremidade esquerda (x = -0.140, z centro = 0.028 -> toca z=0)
    rx = -0.140
    rz = 0.028
    b.add(tube(0.028, 0.0225, sheet_d, 12), "blueprint_blue", loc=(rx, 0.0, rz), rot=(90, 0, 0))
    b.add(tube(0.0205, 0.0155, sheet_d - 0.002, 12), "offwhite", loc=(rx, 0.0, rz), rot=(90, 0, 0))
    b.add(tube(0.0135, 0.0085, sheet_d - 0.004, 10), "blueprint_blue", loc=(rx, 0.0, rz), rot=(90, 0, 0))
    b.add(cyl(0.0075, 0.0075, sheet_d - 0.006, 8), "dark", loc=(rx, 0.0, rz), rot=(90, 0, 0))

    # moldura técnica branco-sujo + legenda (title block) no canto inferior direito
    z_line = 0.0038
    lh = 0.0014
    # moldura exterior
    b.add(box(0.268, 0.004, lh), "offwhite", loc=(0.026, -0.100, z_line))
    b.add(box(0.268, 0.004, lh), "offwhite", loc=(0.026,  0.100, z_line))
    b.add(box(0.004, 0.204, lh), "offwhite", loc=(-0.106, 0.0, z_line))
    b.add(box(0.004, 0.204, lh), "offwhite", loc=( 0.158, 0.0, z_line))
    # grelha ténue interior
    for gx in (-0.040, 0.026, 0.092):
        b.add(box(0.0020, 0.194, 0.0008), "steel_light", loc=(gx, 0.0, 0.0035))
    for gy in (-0.036, 0.036):
        b.add(box(0.260, 0.0020, 0.0008), "steel_light", loc=(0.026, gy, 0.0035))
    # caixa de legenda no canto frente-direito (-Y, +X)
    b.add(box(0.072, 0.003, lh), "offwhite", loc=(0.120, -0.068, z_line))
    b.add(box(0.003, 0.032, lh), "offwhite", loc=(0.085, -0.084, z_line))
    b.add(box(0.056, 0.003, lh), "paper", loc=(0.120, -0.078, z_line))
    b.add(box(0.042, 0.003, lh), "paper", loc=(0.114, -0.089, z_line))

    # diagrama geométrico técnico branco-sujo (esquema de rifle/mecanismo + vista circular)
    z_diag = 0.0042
    # silhueta esquemática de arma/mecanismo ao centro
    b.add(box(0.115, 0.018, lh), "offwhite", loc=(-0.006, 0.012, z_diag))      # recetor
    b.add(box(0.092, 0.007, lh), "offwhite", loc=(0.088, 0.015, z_diag))       # cano
    b.add(box(0.014, 0.013, lh), "offwhite", loc=(0.130, 0.015, z_diag))       # boca/silenciador
    b.add(box(0.046, 0.014, lh), "offwhite", loc=(-0.074, 0.004, z_diag), rot=(0, 0, -10))  # coronha
    b.add(box(0.016, 0.038, lh), "offwhite", loc=(0.016, -0.016, z_diag), rot=(0, 0, 14))   # carregador
    b.add(box(0.012, 0.024, lh), "offwhite", loc=(-0.036, -0.012, z_diag), rot=(0, 0, -18)) # punho
    b.add(box(0.046, 0.010, lh), "paper", loc=(0.000, 0.034, z_diag))          # mira ótica
    # cota de medida + círculo técnico de corte no canto superior esquerdo
    b.add(box(0.195, 0.0022, lh), "paper", loc=(0.024, 0.068, z_diag))
    for cx in (-0.072, 0.120):
        b.add(box(0.0025, 0.014, lh), "paper", loc=(cx, 0.068, z_diag))
    b.add(tube(0.022, 0.0185, lh, 12), "offwhite", loc=(-0.068, -0.064, z_diag))
    b.add(box(0.032, 0.0022, lh), "paper", loc=(-0.068, -0.064, z_diag))
    b.add(box(0.0022, 0.032, lh), "paper", loc=(-0.068, -0.064, z_diag))

    # peso cilíndrico metálico a segurar o canto traseiro-direito (+X, +Y)
    wx, wy = 0.126, 0.072
    b.add(cyl(0.021, 0.020, 0.014, 10), "gunmetal", loc=(wx, wy, 0.0102))
    b.add(cyl(0.015, 0.013, 0.006, 10), "brass", loc=(wx, wy, 0.020))
    b.add(cyl(0.007, 0.007, 0.007, 8), "steel_light", loc=(wx, wy, 0.0255))

    # lápis técnico de carpinteiro/desenho pousado na diagonal sobre o canto direito
    Mp = Matrix.Translation((0.118, -0.026, 0.0080)) @ Matrix.Rotation(math.radians(-64), 4, "Z")
    b.add(cyl(0.0046, 0.0046, 0.116, 6), "yellow", loc=(0, 0, 0), rot=(0, 90, 0), parent=Mp)
    b.add(cyl(0.0046, 0.0014, 0.016, 6), "wood_light", loc=(0.066, 0, 0), rot=(0, 90, 0), parent=Mp)
    b.add(cyl(0.0014, 0.0003, 0.006, 6), "black", loc=(0.077, 0, 0), rot=(0, 90, 0), parent=Mp)
    b.add(cyl(0.0048, 0.0048, 0.009, 6), "brass", loc=(-0.062, 0, 0), rot=(0, 90, 0), parent=Mp)
    b.add(cyl(0.0045, 0.0045, 0.008, 6), "red", loc=(-0.070, 0, 0), rot=(0, 90, 0), parent=Mp)


def build_armor_vest(b):
    """Colete tático balístico (plate carrier) em pé sobre z=0 com bolsas MOLLE, fivelas e pega."""
    # base inferior das placas frontal e traseira assente em z=0
    # placa frontal chanfrada (corte SAPI) virada para -Y
    def plate_rings(y_in, y_out):
        return [
            [(-0.165, y_in, 0.000), (0.165, y_in, 0.000), (0.165, y_out, 0.000), (-0.165, y_out, 0.000)],
            [(-0.172, y_in, 0.275), (0.172, y_in, 0.275), (0.172, y_out, 0.275), (-0.172, y_out, 0.275)],
            [(-0.125, y_in, 0.415), (0.125, y_in, 0.415), (0.125, y_out, 0.415), (-0.125, y_out, 0.415)],
            [(-0.105, y_in, 0.440), (0.105, y_in, 0.440), (0.105, y_out, 0.440), (-0.105, y_out, 0.440)],
        ]

    # placa frontal (-Y) e placa traseira (+Y)
    b.add(loft(plate_rings(-0.068, -0.116)), "olive_dark")
    b.add(loft(plate_rings(0.112, 0.064)), "olive_dark")
    # forro acolchoado interior escuro em ambas as placas
    b.add(tbox(0.28, 0.016, 0.20, 0.016, 0.38), "charcoal_dark", loc=(0, -0.060, 0.21))
    b.add(tbox(0.28, 0.016, 0.20, 0.016, 0.38), "charcoal_dark", loc=(0, 0.056, 0.21))

    # relevo balístico frontal chanfrado + painel velcro superior + 2 tiras MOLLE no peito
    b.add(tbox(0.29, 0.014, 0.19, 0.014, 0.36), "olive", loc=(0, -0.122, 0.225))
    b.add(box(0.155, 0.008, 0.068), "charcoal_dark", loc=(0, -0.131, 0.345))
    b.add(box(0.052, 0.005, 0.026), "khaki", loc=(0.038, -0.136, 0.352))
    for mz in (0.245, 0.285):
        b.add(box(0.255, 0.008, 0.018), "charcoal", loc=(0, -0.131, mz))

    # 3 bolsas MOLLE para carregadores na barriga (frente -Y)
    for px in (-0.098, 0.0, 0.098):
        b.add(box(0.082, 0.044, 0.148), "olive", loc=(px, -0.144, 0.110))
        b.add(box(0.084, 0.046, 0.024), "olive_dark", loc=(px, -0.144, 0.052))
        b.add(box(0.084, 0.046, 0.018), "charcoal", loc=(px, -0.144, 0.114))
        # carregador escuro a espreitar do topo da bolsa + elástico retentor
        b.add(box(0.062, 0.026, 0.032), "gunmetal", loc=(px, -0.144, 0.192))
        b.add(box(0.014, 0.036, 0.012), "khaki", loc=(px, -0.148, 0.210))
        b.add(box(0.010, 0.008, 0.052), "charcoal_dark", loc=(px, -0.168, 0.174))

    # placa traseira (+Y): 3 faixas MOLLE + pega de arrasto reforçada no topo
    b.add(tbox(0.28, 0.012, 0.19, 0.012, 0.36), "olive", loc=(0, 0.118, 0.225))
    for mz in (0.095, 0.165, 0.235, 0.305):
        b.add(box(0.245, 0.008, 0.020), "charcoal", loc=(0, 0.126, mz))
    # pega de arrasto (drag handle) atrás
    b.add(box(0.118, 0.016, 0.022), "charcoal_dark", loc=(0, 0.132, 0.388))
    for sx in (-0.052, 0.052):
        b.add(box(0.018, 0.020, 0.034), "khaki", loc=(sx, 0.126, 0.376))

    # tiras de ombro acolchoadas (arqueadas em loft contínuo) + fivelas táticas frontais
    for s in (-1, 1):
        ox = s * 0.112
        strap_stations = [
            (-0.095, 0.425, 0.036, 0.014),
            (-0.072, 0.478, 0.040, 0.018),
            (0.000,  0.496, 0.042, 0.020),
            (0.070,  0.476, 0.040, 0.018),
            (0.092,  0.425, 0.036, 0.014),
        ]
        srings = []
        for cy, cz, hw, ht in strap_stations:
            srings.append([
                (ox - hw, cy - ht, cz - ht * 0.7),
                (ox + hw, cy - ht, cz - ht * 0.7),
                (ox + hw, cy + ht, cz + ht * 0.7),
                (ox - hw, cy + ht, cz + ht * 0.7),
            ])
        b.add(loft(srings), "olive")
        # almofada superior mais espessa no ombro
        b.add(box(0.088, 0.118, 0.028), "charcoal", loc=(ox, -0.002, 0.494))
        # fivela tática frontal de libertação rápida
        b.add(box(0.054, 0.018, 0.044), "black", loc=(ox, -0.122, 0.398))
        b.add(box(0.032, 0.022, 0.014), "gunmetal", loc=(ox, -0.124, 0.398))

    # faixas laterais (cummerbund) ligando placa frontal e traseira com MOLLE e fivelas laterais
    for s in (-1, 1):
        cx = s * 0.172
        b.add(box(0.034, 0.210, 0.168), "olive_dark", loc=(cx, -0.002, 0.118))
        # reforço de ligação aos cantos frontal e traseiro
        b.add(box(0.044, 0.042, 0.155), "charcoal", loc=(s * 0.156, -0.092, 0.118))
        b.add(box(0.044, 0.042, 0.155), "charcoal", loc=(s * 0.156,  0.088, 0.118))
        for mz in (0.072, 0.120, 0.168):
            b.add(box(0.008, 0.172, 0.018), "charcoal", loc=(s * 0.191, -0.002, mz))
        b.add(box(0.014, 0.036, 0.044), "black", loc=(s * 0.192, -0.055, 0.120))


def build_weapon_scope(b):
    """Mira ótica tática deitada sobre anéis de montagem e base Picatinny em z=0 (objetiva em -Y)."""
    zc = 0.050  # eixo ótico da mira

    # base Picatinny contínua assente em z=0 com ranhuras inferiores e grampos laterais
    b.add(box(0.026, 0.102, 0.012), "dark", loc=(0, 0.002, 0.006))
    for ry in (-0.036, -0.018, 0.000, 0.018, 0.036):
        b.add(box(0.028, 0.008, 0.005), "black", loc=(0, ry, 0.0025))
    # 2 suportes / anéis de montagem (y = -0.032 e +0.034)
    for ay in (-0.032, 0.034):
        b.add(box(0.032, 0.020, 0.024), "gunmetal", loc=(0, ay, 0.020))
        b.add(cyl(0.0215, 0.0215, 0.017, 10), "gunmetal", loc=(0, ay, zc), rot=(90, 0, 0))
        # abas laterais dos anéis + parafusos metálicos
        for s in (-1, 1):
            b.add(box(0.008, 0.017, 0.014), "dark", loc=(s * 0.022, ay, zc))
            b.add(box(0.0045, 0.0045, 0.016), "steel_light", loc=(s * 0.022, ay, zc + 0.002))
        # parafuso lateral Picatinny no lado direito (+X)
        b.add(cyl(0.0052, 0.0052, 0.009, 6), "steel_light", loc=(0.019, ay, 0.012), rot=(0, 90, 0))

    # tubo metálico escalonado (Rotation(+90, X) mapeia +Z do lathe para -Y frente)
    Mtube = Matrix.Translation((0, 0, zc)) @ Matrix.Rotation(math.radians(90), 4, "X")
    scope_prof = [
        (0.0185, -0.090),   # ocular traseira (+Y)
        (0.0210, -0.086),
        (0.0210, -0.056),
        (0.0180, -0.048),   # anel de zoom
        (0.0188, -0.038),
        (0.0155, -0.034),   # tubo central 30mm
        (0.0155,  0.038),
        (0.0255,  0.064),   # cone da objetiva alargada (-Y)
        (0.0255,  0.094),
        (0.0230,  0.094),
    ]
    b.add(lathe(scope_prof, 10), "charcoal", parent=Mtube)
    # anel de zoom texturizado + alavanca de ampliação
    b.add(cyl(0.0198, 0.0198, 0.012, 10, cap=False), "dark", loc=(0, 0.044, zc), rot=(90, 0, 0))
    b.add(box(0.005, 0.005, 0.016), "steel", loc=(0.018, 0.044, zc + 0.016), rot=(0, 48, 0))

    # aros ocos frontais/traseiros + lentes azul-esverdeadas reentrantes nas duas pontas
    # objetiva frontal (-Y)
    b.add(tube(0.0262, 0.0215, 0.016, 10), "dark", loc=(0, -0.092, zc), rot=(90, 0, 0))
    b.add(cyl(0.0215, 0.0215, 0.005, 10), "optic_lens", loc=(0, -0.091, zc), rot=(90, 0, 0))
    # ocular traseira (+Y)
    b.add(tube(0.0218, 0.0165, 0.012, 8), "rubber", loc=(0, 0.090, zc), rot=(90, 0, 0))
    b.add(cyl(0.0165, 0.0165, 0.005, 8), "optic_lens", loc=(0, 0.088, zc), rot=(90, 0, 0))

    # bloco central das torres + 2 torres de ajuste (superior +Z e lateral +X) + tampa paralaxe (-X)
    b.add(box(0.036, 0.034, 0.036), "dark", loc=(0, 0.002, zc))
    # torre superior (elevação)
    b.add(cyl(0.0125, 0.0120, 0.022, 8), "gunmetal", loc=(0, 0.002, zc + 0.026))
    b.add(cyl(0.0132, 0.0132, 0.004, 8, cap=False), "steel_light", loc=(0, 0.002, zc + 0.019))
    b.add(cyl(0.0110, 0.0105, 0.006, 8), "charcoal_dark", loc=(0, 0.002, zc + 0.039))
    # torre lateral direita (+X, deriva/windage)
    b.add(cyl(0.0120, 0.0115, 0.020, 8), "gunmetal", loc=(0.025, 0.002, zc), rot=(0, 90, 0))
    b.add(cyl(0.0128, 0.0128, 0.004, 8, cap=False), "steel_light", loc=(0.019, 0.002, zc), rot=(0, 90, 0))
    b.add(cyl(0.0105, 0.0100, 0.005, 8), "charcoal_dark", loc=(0.036, 0.002, zc), rot=(0, 90, 0))
    # tampa esquerda (-X, paralaxe/bateria)
    b.add(cyl(0.0105, 0.0100, 0.012, 8), "gunmetal", loc=(-0.022, 0.002, zc), rot=(0, 90, 0))


def build_weapon_silencer(b):
    """Silenciador tático/improvisado deitado em z=0 ao longo de Y (boca oca em -Y)."""
    zc = 0.0275  # raio exterior máximo 0.0275 assente em z=0

    # corpo cilíndrico principal (y = -0.096 .. +0.088)
    b.add(cyl(0.0242, 0.0242, 0.184, 10), "charcoal", loc=(0, -0.004, zc), rot=(90, 0, 0))

    # anéis de dissipação / reforço ao longo do tubo (raio 0.0275 -> assente em z=0)
    for ry in (-0.082, -0.064, -0.046, 0.056, 0.074):
        b.add(cyl(0.0275, 0.0275, 0.0085, 10), "gunmetal", loc=(0, ry, zc), rot=(90, 0, 0))
    # 6 nervuras caneladas longitudinais na secção dianteira
    for i in range(6):
        a = 2.0 * math.pi * i / 6.0
        b.add(box(0.0045, 0.048, 0.0045), "dark",
              loc=(0.0248 * math.cos(a), -0.064, zc + 0.0248 * math.sin(a)), rot=(0, -math.degrees(a), 0))

    # cinta/envoltório tático de tecido + 2 faixas de fita ao centro
    b.add(cyl(0.0266, 0.0266, 0.078, 10), "olive_dark", loc=(0, 0.008, zc), rot=(90, 0, 0))
    b.add(cyl(0.0274, 0.0274, 0.014, 10, cap=False), "tape", loc=(0, -0.024, zc), rot=(90, 0, 0))
    b.add(cyl(0.0274, 0.0274, 0.014, 10, cap=False), "tape", loc=(0, 0.040, zc), rot=(90, 0, 0))
    b.add(cyl(0.0272, 0.0272, 0.008, 10, cap=False), "duct_silver", loc=(0, 0.008, zc), rot=(90, 0, 0))

    # adaptador traseiro (+Y): colar sextavado em aço + rosca em latão + orifício traseiro
    b.add(cyl(0.0235, 0.0210, 0.014, 10), "steel", loc=(0, 0.094, zc), rot=(90, 0, 0))
    b.add(cyl(0.0205, 0.0205, 0.012, 6), "steel_light", loc=(0, 0.104, zc), rot=(90, 0, 0))
    b.add(cyl(0.0148, 0.0148, 0.018, 8), "brass", loc=(0, 0.114, zc), rot=(90, 0, 0))
    for ty in (0.110, 0.115, 0.120):
        b.add(cyl(0.0160, 0.0160, 0.0028, 8, cap=False), "gold", loc=(0, ty, zc), rot=(90, 0, 0))
    b.add(cyl(0.0085, 0.0085, 0.005, 8), "black", loc=(0, 0.122, zc), rot=(90, 0, 0))

    # boca frontal oca (-Y) com tampa chanfrada e interior negro
    b.add(tube(0.0242, 0.0095, 0.022, 10), "dark", loc=(0, -0.105, zc), rot=(90, 0, 0))
    b.add(tube(0.0225, 0.0110, 0.006, 10), "steel", loc=(0, -0.116, zc), rot=(90, 0, 0))
    b.add(cyl(0.0095, 0.0095, 0.012, 8), "black", loc=(0, -0.098, zc), rot=(90, 0, 0))


def build_molotov(b):
    """Garrafa de vidro verde-escuro com nível de combustível âmbar, fita-cola e trapo no gargalo."""
    # base de vidro verde-garrafa (z = 0.000 .. 0.024)
    base_prof = [
        (0.035, 0.000),
        (0.041, 0.008),
        (0.042, 0.024),
    ]
    b.add(lathe(base_prof, 12), "glass_green")

    # secção inferior de combustível âmbar visível (sem coplanaridade com a base/ombro!)
    fuel_prof = [
        (0.0422, 0.023),
        (0.0424, 0.098),
        (0.0380, 0.102),
    ]
    b.add(lathe(fuel_prof, 12), "fuel_amber")

    # faixa envolvente de fita-cola prateada/escura a segurar o corpo da garrafa (z = 0.096 .. 0.128)
    b.add(cyl(0.0434, 0.0434, 0.030, 12), "duct_silver", loc=(0, 0, 0.111))
    b.add(cyl(0.0438, 0.0438, 0.007, 12), "tape", loc=(0, 0, 0.101))
    b.add(cyl(0.0438, 0.0438, 0.006, 12), "tape", loc=(0, 0, 0.122))

    # ombros e gargalo de vidro verde-garrafa (z = 0.124 .. 0.226)
    neck_prof = [
        (0.0420, 0.124),
        (0.0410, 0.144),
        (0.0320, 0.165),
        (0.0200, 0.184),
        (0.0155, 0.194),
        (0.0155, 0.218),
        (0.0185, 0.222),
        (0.0175, 0.226),
    ]
    b.add(lathe(neck_prof, 12), "glass_green")
    # boca oca + atilho de fita no gargalo
    b.add(tube(0.0185, 0.0125, 0.008, 12), "glass_green", loc=(0, 0, 0.224))
    b.add(cyl(0.0172, 0.0172, 0.010, 12), "tape", loc=(0, 0, 0.214))

    # trapo de pano claro enfiado no gargalo, dobrando e caindo naturalmente para a lateral (+X/+Y, perfil nítido a 3/4!)
    rag_path = [
        ((0.000,  0.000, 0.204), (0.010, 0.010)),  # embutido no gargalo
        ((0.002,  0.001, 0.232), (0.013, 0.010)),  # a sair da boca
        ((0.012,  0.006, 0.258), (0.015, 0.008)),  # dobra alta
        ((0.028,  0.014, 0.264), (0.016, 0.006)),  # arco sobre o bordo
        ((0.044,  0.021, 0.244), (0.017, 0.005)),  # dobra a cair
        ((0.052,  0.024, 0.206), (0.019, 0.005)),  # queda lateral natural
        ((0.055,  0.022, 0.162), (0.017, 0.004)),
        ((0.049,  0.018, 0.124), (0.012, 0.004)),  # ponta inferior
    ]
    rag_rings = []
    # vetor lateral horizontal perpendicular à direção de queda (+X, +Y) -> (-Y, +X)
    drape_side = Vector((-0.42, 0.91, 0.0)).normalized()
    for i, (pt, (rw, rt)) in enumerate(rag_path):
        p = Vector(pt)
        if i == 0:
            tang = (Vector(rag_path[1][0]) - p).normalized()
        elif i == len(rag_path) - 1:
            tang = (p - Vector(rag_path[-2][0])).normalized()
        else:
            tang = (Vector(rag_path[i + 1][0]) - Vector(rag_path[i - 1][0])).normalized()
        side = drape_side - tang * drape_side.dot(tang)
        if side.length < 1e-4:
            side = Vector((0, 1, 0))
        side.normalize()
        thick_dir = tang.cross(side).normalized()
        ring_pts = []
        for j in range(6):
            a = 2.0 * math.pi * j / 6.0
            off = side * (rw * math.cos(a)) + thick_dir * (rt * math.sin(a))
            ring_pts.append(tuple(p + off))
        rag_rings.append(ring_pts)
    b.add(loft(rag_rings, cap_start=True, cap_end=True), "offwhite")

    # dobra curta oposta a sair da boca + ponta inferior ligeiramente escurecida pelo combustível
    seg(b, (0.000, 0.000, 0.240), (-0.018, -0.008, 0.266), 0.016, 0.007, "dirty_white", w2=0.010, d2=0.005)
    seg(b, (0.050, 0.018, 0.128), (0.046, 0.016, 0.106), 0.012, 0.004, "khaki", w2=0.007, d2=0.003)


def build_barbed_bat(b):
    """Taco de basebol de madeira gasta com arame farpado enferrujado e pregos (~0.82 m)."""
    # construído com punho na origem e cabeça em +Y; _weapon_finish roda 180° => -Y (glTF +Z)
    # lathe ao longo de +Y: Rotation(-90°, X) mapeia +Z_lathe -> +Y
    Mbat = Matrix.Rotation(math.radians(-90), 4, "X")
    bat_prof = [
        (0.014, -0.142),   # base do pomo
        (0.023, -0.134),   # anel largo do pomo
        (0.022, -0.122),
        (0.0145, -0.112),  # punho fino
        (0.0155,  0.090),
        (0.0195,  0.220),  # transição cónica
        (0.0265,  0.340),
        (0.0335,  0.460),  # cabeça alargada
        (0.0355,  0.585),
        (0.0330,  0.648),
        (0.0245,  0.672),  # topo arredondado
        (0.0140,  0.676),
        (0.0000,  0.668),  # ligeira cavidade na ponta
    ]
    b.add(lathe(bat_prof, 10), "wood", parent=Mbat)
    # pomo reforçado em madeira escura
    b.add(cyl(0.0235, 0.0225, 0.014, 10), "wood_dark", loc=(0, -0.128, 0), rot=(90, 0, 0))

    # punho envolto em fita/trapo escuro + espirais inclinadas de aderência
    b.add(cyl(0.0168, 0.0175, 0.215, 8, cap=False), "charcoal_dark", loc=(0, -0.004, 0), rot=(90, 0, 0))
    for i, gy in enumerate((-0.092, -0.060, -0.028, 0.004, 0.036, 0.068, 0.096)):
        b.add(cyl(0.0182, 0.0182, 0.013, 8, cap=False), "tape" if i % 2 == 0 else "brown",
              loc=(0, gy, 0), rot=(90, 0, 12 if i % 2 == 0 else -12))

    def bat_radius(y):
        if y <= 0.34:
            return 0.0195 + (y - 0.22) * (0.0070 / 0.12)
        if y <= 0.46:
            return 0.0265 + (y - 0.34) * (0.0070 / 0.12)
        if y <= 0.585:
            return 0.0335 + (y - 0.46) * (0.0020 / 0.125)
        return 0.0355 - (y - 0.585) * (0.0025 / 0.063)

    # espirais contínuas de arame farpado enferrujado em torno da cabeça (3.5 voltas, secção 4 lados)
    n_steps = 24
    y0, y1 = 0.365, 0.618
    wire_pts = []
    wire_r = 0.0036
    for k in range(n_steps + 1):
        t = k / n_steps
        y = y0 + (y1 - y0) * t
        ang = t * 3.5 * 2.0 * math.pi
        r = bat_radius(y) + 0.0022
        wire_pts.append((r * math.cos(ang), y, r * math.sin(ang), ang))

    wire_rings = []
    for k, (wx, wy, wz, ang) in enumerate(wire_pts):
        p = Vector((wx, wy, wz))
        if k == 0:
            tang = (Vector(wire_pts[1][:3]) - p).normalized()
        elif k == len(wire_pts) - 1:
            tang = (p - Vector(wire_pts[-2][:3])).normalized()
        else:
            tang = (Vector(wire_pts[k + 1][:3]) - Vector(wire_pts[k - 1][:3])).normalized()
        rad = Vector((math.cos(ang), 0.0, math.sin(ang))).normalized()
        side = tang.cross(rad).normalized()
        rad = side.cross(tang).normalized()
        wire_rings.append([
            tuple(p + rad * (wire_r * math.cos(a)) + side * (wire_r * math.sin(a)))
            for a in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5)
        ])
    b.add(loft(wire_rings, cap_start=True, cap_end=True), "rust")

    # 10 farpas metálicas anguladas fixadas diretamente nos nós da espiral
    for k in range(2, n_steps - 1, 2):
        wx, wy, wz, ang = wire_pts[k]
        rad = Vector((math.cos(ang), 0.0, math.sin(ang)))
        tang = Vector((-math.sin(ang), 0.25, math.cos(ang))).normalized()
        p0 = Vector((wx, wy, wz))
        dir_a = (rad * 0.85 + tang * 0.52).normalized()
        dir_b = (rad * 0.85 - tang * 0.52).normalized()
        seg(b, p0 - dir_a * 0.003, p0 + dir_a * 0.017, 0.0034, 0.0034, "rust_dark", w2=0.0008, d2=0.0008)
        seg(b, p0 - dir_b * 0.003, p0 + dir_b * 0.015, 0.0032, 0.0032, "steel", w2=0.0008, d2=0.0008)

    # 3 pregos metálicos robustos atravessados pela cabeça do taco
    nails = [
        (0.430,  22),
        (0.515, -40),
        (0.592,  68),
    ]
    for ny, deg in nails:
        rad = math.radians(deg)
        ux, uz = math.cos(rad), math.sin(rad)
        rb = bat_radius(ny)
        p_head = Vector((-ux * (rb + 0.004), ny, -uz * (rb + 0.004)))
        p_tip = Vector((ux * (rb + 0.036), ny, uz * (rb + 0.036)))
        seg(b, p_head, p_tip, 0.0052, 0.0052, "steel", w2=0.0010, d2=0.0010)
        # cabeça larga do prego encostada ao lado oposto
        seg(b, p_head - Vector((ux * 0.003, 0, uz * 0.003)), p_head + Vector((ux * 0.002, 0, uz * 0.002)),
            0.0115, 0.0115, "steel_light")

    _weapon_finish(b)


# ---------------------------------------------------------------------------
# Registo e exportacao
# ---------------------------------------------------------------------------
ASSETS = [
    # personagens
    ("survivor", build_survivor),
    ("zombie_a", build_zombie_a),
    ("zombie_b", build_zombie_b),
    ("zombie_c", build_zombie_c),
    ("raider", build_raider),
    ("trader", build_trader),
    ("scavenger", build_scavenger),
    ("boss", build_boss),
    # armas
    ("pistol", build_pistol),
    ("rifle", build_rifle),
    ("shotgun", build_shotgun),
    ("melee_axe", build_melee_axe),
    ("knife", build_knife),
    # itens
    ("medkit", build_medkit),
    ("bandage", build_bandage),
    ("ammo_box", build_ammo_box),
    ("backpack", build_backpack),
    ("food_can", build_food_can),
    ("water_bottle", build_water_bottle),
    ("book", build_book),
    ("key", build_key),
    ("gpu", build_gpu),
    ("laptop", build_laptop),
    ("crypto_coin", build_crypto_coin),
    ("drug_plant", build_drug_plant),
    ("drug_pack", build_drug_pack),
    ("flashlight", build_flashlight),
    ("battery", build_battery),
    ("tire", build_tire),
    ("fuel_can", build_fuel_can),
    ("scrap_parts", build_scrap_parts),
    # itens de crafting (Lote 8)
    ("wood_planks", build_wood_planks),
    ("nails_box", build_nails_box),
    ("duct_tape", build_duct_tape),
    ("cloth_rags", build_cloth_rags),
    ("rope", build_rope),
    ("wire_spool", build_wire_spool),
    ("circuit_board", build_circuit_board),
    ("steel_pipe", build_steel_pipe),
    ("gunpowder", build_gunpowder),
    ("alcohol_bottle", build_alcohol_bottle),
    ("seeds_pack", build_seeds_pack),
    ("cooked_meal", build_cooked_meal),
    ("hammer", build_hammer),
    ("wrench", build_wrench),
    # craftaveis / mods e arma improvisada (Lote 9)
    ("lockpick_set", build_lockpick_set),
    ("blueprint", build_blueprint),
    ("armor_vest", build_armor_vest),
    ("weapon_scope", build_weapon_scope),
    ("weapon_silencer", build_weapon_silencer),
    ("molotov", build_molotov),
    ("barbed_bat", build_barbed_bat),
]


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def export_obj(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    kwargs = dict(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                  export_yup=True, export_materials="EXPORT", export_animations=False,
                  export_skins=False, export_cameras=False, export_lights=False)
    try:
        bpy.ops.export_scene.gltf(**kwargs)
    except TypeError:
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                                  export_apply=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    wanted = set(argv)
    os.makedirs(OUT, exist_ok=True)
    clear_scene()
    results = []
    for name, fn in ASSETS:
        if wanted and name not in wanted:
            continue
        b = Builder(name)
        fn(b)
        obj = b.finish()
        # origem no centro da base (z=0 no chao) para personagens e itens; armas mantem origem no punho
        if name not in ("pistol", "rifle", "shotgun", "melee_axe", "knife", "barbed_bat"):
            minz = min(v.co.z for v in obj.data.vertices)
            if abs(minz) > 1e-4:
                for v in obj.data.vertices:
                    v.co.z -= minz
                obj.data.update()
        obj.location = (0, 0, 0)
        path = os.path.join(OUT, name + ".glb")
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        dims = obj.dimensions
        export_obj(obj, path)
        results.append((name, tris, dims.x, dims.y, dims.z, os.path.getsize(path)))
        bpy.data.objects.remove(obj, do_unlink=True)
        print(f"[zm] {name:14s} tris={tris:4d} dims=({dims.x:.2f},{dims.y:.2f},{dims.z:.2f}) size={os.path.getsize(path)}")
    print(f"[zm] exportados {len(results)} assets para {OUT}")


if __name__ == "__main__":
    main()
