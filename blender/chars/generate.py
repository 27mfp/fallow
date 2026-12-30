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
    "brass": ("#b08a3e", 0.60, 0.55),
    "gold": ("#c9a13b", 0.50, 0.60),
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
def humanoid(b, C, pose=None):
    pose = pose or {}
    bulk = pose.get("bulk", 1.0)
    lean = pose.get("lean", 0.0)
    shw = pose.get("shoulder_w", 0.50)
    lx = pose.get("leg_x", 0.105)
    top, pants, boots, skin = C["top"], C["pants"], C["boots"], C["skin"]
    lean_y = lean * 0.8

    # pernas e botas
    for side, k in ((-1, "L"), (1, "R")):
        fx, fy = pose.get("foot" + k, (side * lx, 0.0))
        hx = side * lx
        b.add(box(0.135 * bulk, 0.27, 0.10), boots, loc=(fx, fy - 0.045, 0.05))
        b.add(box(0.14 * bulk, 0.15, 0.13), boots, loc=(fx, fy + 0.015, 0.145))
        kx, ky = (hx + fx) / 2.0, fy * 0.5
        seg(b, (fx, fy + 0.015, 0.19), (kx, ky, 0.52), 0.125 * bulk, 0.14 * bulk,
            C.get("shin" + k, C.get("shins", pants)))
        seg(b, (kx, ky, 0.52), (hx, 0.0, 0.94), 0.155 * bulk, 0.175 * bulk, pants)

    # bacia, tronco, ombros
    b.add(tbox(0.36 * bulk, 0.22 * bulk, 0.35 * bulk, 0.22 * bulk, 0.18), pants,
          loc=(0, lean * 0.4, 0.94))
    b.add(tbox(0.35 * bulk, 0.22 * bulk, (0.44 + (shw - 0.50)) * bulk, 0.25 * bulk, 0.47, oy=lean * 0.6),
          top, loc=(0, lean * 0.4, 1.235))
    b.add(tbox(shw * bulk, 0.25 * bulk, (shw - 0.05) * bulk, 0.24 * bulk, 0.13), top,
          loc=(0, lean_y, 1.43))

    # pescoco e cabeca
    b.add(cyl(0.055 * bulk, 0.05 * bulk, 0.10, 6), skin, loc=(0, lean_y - 0.01, 1.50))
    hx0, hy0, hz0 = pose.get("head_pos", (0.0, 0.0, 0.0))
    hrot = pose.get("head_rot", (0, 0, 0))
    hc = (hx0, lean_y - 0.01 + hy0, 1.635 + hz0)
    Mh = Matrix.Translation(hc) @ Euler([math.radians(a) for a in hrot], "XYZ").to_matrix().to_4x4()
    b.add(tbox(0.19, 0.20, 0.20, 0.215, 0.23), skin, parent=Mh)
    b.add(box(0.16, 0.03, 0.07), skin, loc=(0, -0.10, -0.065), parent=Mh)
    for ex in (-0.048, 0.048):
        b.add(box(0.035, 0.012, 0.022), C.get("eyes", "black"), loc=(ex, -0.104, 0.02), parent=Mh)
    if C.get("hair"):
        b.add(tbox(0.205, 0.22, 0.20, 0.21, 0.07), C["hair"], loc=(0, 0.005, 0.135), parent=Mh)
        b.add(box(0.205, 0.05, 0.15), C["hair"], loc=(0, 0.095, 0.045), parent=Mh)

    # bracos
    for side, k in ((-1, "L"), (1, "R")):
        sh = pose.get("sh" + k, (side * (shw / 2.0 + 0.005) * bulk, lean_y, 1.40))
        el = pose.get("el" + k, (sh[0] + side * 0.02, sh[1], 1.10))
        ha = pose.get("ha" + k, (el[0], el[1] - 0.01, 0.83))
        sl_mat = C.get("sleeve" + k, top)
        seg(b, sh, el, 0.115 * bulk, 0.12 * bulk, sl_mat)
        seg(b, el, ha, 0.10 * bulk, 0.105 * bulk, C.get("fore" + k, sl_mat))
        hd = (Vector(ha) - Vector(el)).normalized()
        hp = Vector(ha) + hd * 0.045
        b.add(box(0.085 * bulk, 0.09 * bulk, 0.11 * bulk), C.get("hands", skin), loc=tuple(hp))
        b.add(box(0.13 * bulk, 0.16 * bulk, 0.12 * bulk), sl_mat, loc=sh)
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
    # sobretudo: abas laterais/traseira ate ao joelho
    b.add(tbox(0.42, 0.08, 0.38, 0.08, 0.48), "charcoal", loc=(0, 0.115, 0.71))
    for s in (-1, 1):
        b.add(tbox(0.08, 0.24, 0.09, 0.26, 0.46), "charcoal", loc=(s * 0.165, 0.0, 0.72))
        b.add(box(0.10, 0.03, 0.44), "charcoal", loc=(s * 0.115, -0.125, 1.16))
        b.add(box(0.07, 0.022, 0.20), "charcoal_dark", loc=(s * 0.10, -0.146, 1.33))
    # camisa interior
    b.add(box(0.09, 0.02, 0.42), "dark", loc=(0, -0.118, 1.17))
    # cinto e fivela
    b.add(box(0.39, 0.265, 0.055), "brown_light", loc=(0, 0, 1.00))
    b.add(box(0.06, 0.02, 0.06), "brass", loc=(0, -0.137, 1.00))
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
    # barba por fazer (local a cabeca, assente no queixo)
    b.add(box(0.168, 0.022, 0.055), "wood_dark", loc=(0, -0.110, -0.070), parent=Mh)


def build_zombie_a(b):
    """Zombie classico: camisa cinzenta rasgada, bracos esticados, pele verde-cinzenta."""
    C = dict(top="gray_cloth", pants="dark", boots="black", skin="z_skin_a", hair="brown",
             eyes="blood", hands="z_skin_a")
    pose = dict(
        shoulder_w=0.48, lean=0.03,
        footL=(-0.105, -0.14), footR=(0.115, 0.10),
        head_rot=(12, 0, 10), head_pos=(0.01, -0.02, -0.01),
        shR=(0.25, 0.0, 1.40), elR=(0.27, -0.30, 1.43), haR=(0.25, -0.55, 1.38),
        shL=(-0.25, 0.0, 1.40), elL=(-0.27, -0.14, 1.16), haL=(-0.24, -0.36, 1.10),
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
    b.add(box(0.09, 0.014, 0.035), "blood", loc=(0.0, -0.116, -0.062), parent=Mh)
    # bainha rasgada
    b.add(box(0.13, 0.016, 0.05), "gray_cloth", loc=(0, yf_100 - 0.003, 1.02), rot=(rxf, 0, 0))


def build_zombie_b(b):
    """Zombie robusto e corcundo: casaco castanho, calcao verde-escuro, careca."""
    C = dict(top="rust_cloth", pants="olive_dark", boots="black", skin="z_skin_b", hair=None,
             eyes="black", hands="z_skin_b", foreR="z_skin_b")
    pose = dict(
        shoulder_w=0.62, bulk=1.18, lean=0.07,
        footL=(-0.13, 0.04), footR=(0.14, -0.06),
        head_rot=(20, 0, -6), head_pos=(0.0, -0.02, 0.02),
        shR=(0.33, 0.07, 1.39), elR=(0.36, -0.08, 1.08), haR=(0.34, -0.26, 0.86),
        shL=(-0.33, 0.07, 1.39), elL=(-0.36, -0.02, 1.07), haL=(-0.33, -0.12, 0.80),
    )
    humanoid(b, C, pose)
    yf_120, yb_120, rxf, rxb = torso_surface(1.20, 1.18, 0.07)
    # corcunda
    b.add(tbox(0.36, 0.18, 0.22, 0.12, 0.28), "rust_cloth", loc=(0, 0.20, 1.43))
    # sangue na barriga e na mao
    b.add(box(0.24, 0.014, 0.14), "blood", loc=(-0.06, yf_120 - 0.002, 1.20), rot=(rxf, -10, 0))
    b.add(box(0.11, 0.12, 0.05), "blood", loc=(0.337, -0.29, 0.815))
    # remendo nas costas (assente na superficie traseira do tronco)
    b.add(box(0.12, 0.014, 0.11), "brown", loc=(0.10, yb_120 + 0.002, 1.20), rot=(rxb, 12, 0))


def build_zombie_c(b):
    """Zombie corredor: magro, inclinado, camisa clara suja, um braco esticado."""
    C = dict(top="dirty_white", pants="dark", boots="black", skin="z_skin_c", hair="black",
             eyes="blood", hands="z_skin_c", foreR="z_skin_c")
    pose = dict(
        shoulder_w=0.46, bulk=0.88, lean=0.12,
        footL=(-0.09, -0.26), footR=(0.10, 0.20),
        head_rot=(8, 0, -8), head_pos=(0, -0.02, 0),
        shR=(0.22, 0.11, 1.38), elR=(0.28, 0.20, 1.08), haR=(0.28, 0.02, 0.86),
        shL=(-0.22, 0.11, 1.38), elL=(-0.26, -0.22, 1.40), haL=(-0.22, -0.48, 1.50),
    )
    Mh = humanoid(b, C, pose)
    yf_128, _, rxf, _ = torso_surface(1.28, 0.88, 0.12)
    yf_110, _, _, _ = torso_surface(1.10, 0.88, 0.12)
    yf_101, _, _, _ = torso_surface(1.01, 0.88, 0.12)
    # sangue a escorrer pela camisa (compensando lean) e na boca (local a cabeca)
    b.add(box(0.16, 0.014, 0.22), "blood", loc=(0.0, yf_128 - 0.002, 1.28), rot=(rxf, 6, 0))
    b.add(box(0.10, 0.014, 0.08), "blood", loc=(0.02, yf_110 - 0.002, 1.10), rot=(rxf, 0, 0))
    b.add(box(0.09, 0.014, 0.035), "blood", loc=(0.0, -0.116, -0.062), parent=Mh)
    # camisa rasgada na base
    b.add(box(0.10, 0.014, 0.07), "z_skin_c", loc=(-0.07, yf_101 - 0.002, 1.02), rot=(rxf, 0, 0))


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
        footL=(-0.115, -0.04), footR=(0.12, 0.05),
        shR=(0.27, 0, 1.40), elR=(0.33, -0.08, 1.14), haR=(0.15, -0.28, 1.13),
        shL=(-0.27, 0, 1.40), elL=(-0.28, -0.16, 1.16), haL=(-0.04, -0.33, 1.15),
    )
    Mh = humanoid(b, C, pose)
    # gorro e passamontanha (parent=Mh para acompanhar head_rot sem clipping)
    b.add(tbox(0.215, 0.235, 0.19, 0.21, 0.085), "brown_light", loc=(0, 0.0, 0.095), parent=Mh)
    b.add(box(0.222, 0.242, 0.04), "brown_light", loc=(0, 0.0, 0.060), parent=Mh)
    b.add(box(0.204, 0.238, 0.096), "mask", loc=(0, -0.004, -0.060), parent=Mh)
    b.add(box(0.206, 0.085, 0.195), "mask", loc=(0, 0.074, 0.004), parent=Mh)
    # colete com bolsas
    b.add(box(0.42, 0.035, 0.26), "olive_dark", loc=(0, -0.132, 1.27))
    for x in (-0.13, 0.0, 0.13):
        b.add(box(0.105, 0.055, 0.14), "dark", loc=(x, -0.158, 1.21))
        b.add(box(0.105, 0.02, 0.035), "olive_dark", loc=(x, -0.163, 1.27))
    # ombreira, joelheiras
    b.add(tbox(0.15, 0.21, 0.13, 0.19, 0.09), "dark", loc=(-0.27, 0.0, 1.46))
    b.add(box(0.13, 0.06, 0.13), "dark", loc=(-0.115, -0.085, 0.52))
    b.add(box(0.13, 0.06, 0.13), "dark", loc=(0.12, -0.055, 0.52))
    # mochila, radio e antena
    b.add(tbox(0.28, 0.15, 0.25, 0.13, 0.32), "olive_dark", loc=(0, 0.18, 1.24))
    b.add(box(0.14, 0.06, 0.18), "dark", loc=(0.06, 0.265, 1.30))
    b.add(cyl(0.008, 0.006, 0.34, 5), "black", loc=(-0.10, 0.21, 1.55), rot=(6, 0, 0))
    # braçadeira ferrugenta
    b.add(box(0.13, 0.135, 0.06), "rust", loc=(0.305, -0.04, 1.27), rot=(0, 12, 0))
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
    # casaco comprido fechado
    b.add(tbox(0.46, 0.27, 0.42, 0.25, 0.46), "brown", loc=(0, 0.0, 0.72))
    b.add(box(0.05, 0.022, 0.46), "brown_light", loc=(0, -0.136, 0.72))
    for s in (-1, 1):
        b.add(box(0.075, 0.025, 0.36), "brown_light", loc=(s * 0.085, -0.152, 1.24))
    for z in (1.02, 1.13, 1.24):
        b.add(box(0.035, 0.02, 0.035), "brass", loc=(0.03, -0.158, z))
    # cachecol ferrugem
    b.add(box(0.30, 0.27, 0.09), "rust_cloth", loc=(0, -0.005, 1.49))
    b.add(box(0.09, 0.04, 0.28), "rust_cloth", loc=(-0.10, -0.165, 1.33))
    # gorra (parent=Mh, cobre o cabelo no topo sem clipping)
    b.add(tbox(0.24, 0.26, 0.205, 0.225, 0.085), "brown", loc=(0, 0.005, 0.135), parent=Mh)
    b.add(box(0.245, 0.265, 0.032), "brown_light", loc=(0, 0.005, 0.092), parent=Mh)
    b.add(box(0.20, 0.10, 0.025), "brown", loc=(0, -0.14, 0.088), rot=(10, 0, 0), parent=Mh)
    # oculos e bigode (parent=Mh)
    for ex in (-0.05, 0.05):
        b.add(box(0.055, 0.014, 0.032), "mask", loc=(ex, -0.112, 0.020), parent=Mh)
    b.add(box(0.03, 0.014, 0.012), "mask", loc=(0, -0.112, 0.025), parent=Mh)
    b.add(box(0.11, 0.018, 0.028), "wood_dark", loc=(0, -0.116, -0.032), parent=Mh)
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
        footL=(-0.11, -0.03), footR=(0.115, 0.04),
        shR=(0.255, 0, 1.40), elR=(0.32, -0.08, 1.12), haR=(0.36, -0.19, 1.31),
        shL=(-0.255, 0, 1.40), elL=(-0.28, 0, 1.10), haL=(-0.28, -0.02, 0.83),
    )
    Mh = humanoid(b, C, pose)
    # manta/poncho sobre os ombros
    b.add(tbox(0.60, 0.34, 0.40, 0.26, 0.40, oy=0.04), "moss", loc=(0, 0.03, 1.24))
    b.add(box(0.44, 0.06, 0.50), "moss_dark", loc=(0, 0.17, 1.08))
    b.add(box(0.07, 0.30, 0.05), "moss_dark", loc=(0.26, 0.02, 1.44))
    # capuz (parent=Mh)
    b.add(box(0.26, 0.14, 0.28), "moss", loc=(0, 0.11, 0.015), parent=Mh)
    b.add(box(0.26, 0.28, 0.07), "moss", loc=(0, 0.01, 0.14), parent=Mh)
    for s in (-1, 1):
        b.add(box(0.05, 0.22, 0.24), "moss", loc=(s * 0.135, 0.01, 0.015), parent=Mh)
    # mochila grande, saco-cama e bolsa lateral
    b.add(tbox(0.34, 0.20, 0.30, 0.18, 0.44), "brown_light", loc=(0, 0.26, 1.22))
    b.add(box(0.32, 0.19, 0.06), "brown", loc=(0, 0.26, 1.45))
    b.add(cyl(0.075, 0.075, 0.42, 6), "khaki", loc=(0, 0.26, 1.51), rot=(0, 90, 0))
    b.add(box(0.10, 0.12, 0.18), "brown", loc=(0.20, 0.27, 1.12))
    for s in (-1, 1):
        b.add(box(0.045, 0.025, 0.30), "brown", loc=(s * 0.11, -0.128, 1.30))
    # cajado (passa pelo centro do punho direito ate ao chao)
    seg(b, (0.365, -0.20, 1.54), (0.395, -0.24, 0.0), 0.036, 0.036, "wood")


def build_boss(b):
    """Chefe do hospital: infectado gigante de bata ensanguentada com cutelo (2.15 m)."""
    C = dict(top="boss_skin", pants="dark", boots="black", skin="boss_skin", hair=None, eyes="blood",
             hands="boss_skin", foreL="boss_skin", foreR="boss_skin")
    pose = dict(
        shoulder_w=0.64, bulk=1.28, leg_x=0.15, lean=0.03,
        footL=(-0.17, -0.06), footR=(0.18, 0.07),
        head_rot=(8, 0, 5),
        shR=(0.37, 0.02, 1.40), elR=(0.40, -0.04, 1.24), haR=(0.40, -0.24, 1.42),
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
    # touca cirurgica (parent=Mh para acompanhar head_rot sem clipping)
    b.add(tbox(0.225, 0.245, 0.195, 0.215, 0.090), "dirty_white", loc=(0, 0.0, 0.102), parent=Mh)
    b.add(box(0.06, 0.016, 0.05), "blood", loc=(0.05, -0.116, 0.092), parent=Mh)
    # tumores nas costas e ombro
    b.add(box(0.18, 0.14, 0.18), "boss_skin", loc=(-0.12, 0.22, 1.36), rot=(0, 0, 15))
    b.add(box(0.13, 0.12, 0.13), "boss_skin", loc=(0.10, 0.21, 1.22), rot=(0, 0, -10))
    b.add(box(0.12, 0.06, 0.10), "blood", loc=(-0.12, 0.28, 1.38))
    b.add(box(0.17, 0.20, 0.12), "boss_skin", loc=(-0.39, 0.02, 1.48), rot=(0, 0, 0))
    # cutelo na mao direita (punho centrado na mao, gume virado para a frente -Y)
    Mc = frame((0.40, -0.27, 1.445), (0.04, -0.28, -0.96), up=(-0.05, 0.95, -0.25))
    b.add(cyl(0.026, 0.028, 0.26, 6), "wood_dark", loc=(0, 0.01, 0), rot=(90, 0, 0), parent=Mc)
    b.add(box(0.040, 0.48, 0.26), "steel", loc=(0, 0.35, -0.04), parent=Mc)
    b.add(box(0.044, 0.49, 0.055), "blood", loc=(0, 0.35, -0.17), parent=Mc)
    b.add(box(0.046, 0.06, 0.06), "rust", loc=(0, 0.16, 0.05), parent=Mc)
    b.add(cyl(0.030, 0.030, 0.045, 6), "black", loc=(0, 0.51, 0.03), rot=(0, 90, 0), parent=Mc)
    # escala global: 1.75 m -> ~2.16 m
    b.transform_all(Matrix.Scale(1.20, 4))


# ===========================================================================
# ARMAS (construidas com cano em +Y; rodadas 180 em Z => cano em -Y => +Z em glTF)
# ===========================================================================
def _weapon_finish(b, scale=1.0):
    if scale != 1.0:
        b.transform_all(Matrix.Scale(scale, 4))
    b.transform_all(Matrix.Rotation(math.pi, 4, "Z"))


def build_pistol(b):
    """Pistola 9mm (~0.21 m). Origem no punho, cano em +Z (glTF)."""
    b.add(box(0.030, 0.20, 0.036), "gunmetal", loc=(0, 0.05, 0.02))       # ferrolho
    b.add(box(0.028, 0.15, 0.020), "dark", loc=(0, 0.035, -0.002))        # armação
    b.add(cyl(0.010, 0.010, 0.030, 6), "black", loc=(0, 0.158, 0.02), rot=(90, 0, 0))
    b.add(tbox(0.030, 0.056, 0.030, 0.050, 0.115), "dark", loc=(0, -0.035, -0.072), rot=(-12, 0, 0))
    b.add(box(0.032, 0.052, 0.02), "gunmetal", loc=(0, -0.052, -0.12), rot=(-12, 0, 0))  # base carregador
    b.add(box(0.010, 0.060, 0.008), "dark", loc=(0, 0.005, -0.028))       # guarda-gatilho
    b.add(box(0.010, 0.008, 0.026), "dark", loc=(0, -0.024, -0.016))
    b.add(box(0.006, 0.010, 0.020), "steel", loc=(0, 0.006, -0.016), rot=(18, 0, 0))  # gatilho
    b.add(box(0.024, 0.014, 0.008), "black", loc=(0, -0.042, 0.042))      # mira tras
    b.add(box(0.006, 0.012, 0.009), "black", loc=(0, 0.132, 0.042))       # mira frente
    for y in (-0.02, -0.005, 0.01):                                       # serrilhado
        b.add(box(0.032, 0.006, 0.026), "dark", loc=(0, y, 0.02))
    _weapon_finish(b)


def build_rifle(b):
    """Rifle de assalto estilo AK (~0.90 m). Origem no punho, cano em +Z (glTF)."""
    rifle_parts(b, Matrix.Identity(4), s=0.85)
    _weapon_finish(b)


def build_shotgun(b):
    """Shotgun de bomba (~0.95 m). Origem no punho, cano em +Z (glTF)."""
    s = 0.92

    def A(geo, mat, loc, rot=(0, 0, 0)):
        b.add(geo, mat, loc=tuple(c * s for c in loc), rot=rot, scale=(s, s, s))

    A(box(0.044, 0.28, 0.095), "wood", (-0.0, -0.24, -0.025), rot=(-6, 0, 0))
    A(box(0.048, 0.022, 0.125), "black", (0, -0.385, -0.045), rot=(-6, 0, 0))
    A(tbox(0.044, 0.06, 0.046, 0.075, 0.12), "wood", (0, -0.075, 0.0), rot=(90, 0, 0))
    A(box(0.052, 0.22, 0.078), "gunmetal", (0, 0.02, 0.022))
    A(cyl(0.016, 0.016, 0.52, 8), "gunmetal", (0, 0.38, 0.046), rot=(90, 0, 0))
    A(cyl(0.014, 0.014, 0.44, 8), "dark", (0, 0.34, 0.004), rot=(90, 0, 0))
    A(box(0.058, 0.17, 0.058), "wood_dark", (0, 0.32, 0.004))
    for y in (0.26, 0.32, 0.38):
        A(box(0.062, 0.014, 0.062), "brown_light", (0, y, 0.004))
    A(box(0.010, 0.014, 0.014), "brass", (0, 0.635, 0.066))
    A(box(0.040, 0.03, 0.02), "gunmetal", (0, -0.02, -0.025))
    _weapon_finish(b)


def build_melee_axe(b):
    """Machado de lenha/corte (~0.72 m). Construido na vertical e deitado com o gume para cima."""
    # cabo ao longo de Z (punho em z=-0.25, cabeca em z=0.40)
    b.add(cyl(0.016, 0.021, 0.72, 6), "wood", loc=(0, 0, 0.11))
    b.add(cyl(0.023, 0.023, 0.17, 6), "dark", loc=(0, 0, -0.15))          # punho envolto
    b.add(box(0.045, 0.045, 0.025), "rust", loc=(0, 0, -0.245))            # pomo
    # olho e corpo do machado
    b.add(box(0.050, 0.058, 0.115), "rust_dark", loc=(0, 0.0, 0.40))
    b.add(tbox(0.036, 0.06, 0.010, 0.20, 0.17), "steel", loc=(0, -0.105, 0.40), rot=(90, 0, 0))
    b.add(box(0.014, 0.012, 0.205), "steel_light", loc=(0, -0.186, 0.40))  # fio
    b.add(tbox(0.032, 0.045, 0.014, 0.020, 0.075), "steel", loc=(0, 0.058, 0.40), rot=(-90, 0, 0))
    b.add(box(0.018, 0.02, 0.035), "steel", loc=(0, 0.095, 0.40))          # ponta traseira
    # deitar: cabeca para +Y, gume para +Z; depois rodar 180 em Z => +Y vira -Y (glTF +Z)
    b.transform_all(Matrix.Rotation(math.radians(-90), 4, "X"))
    _weapon_finish(b)


def build_knife(b):
    """Faca de combate (~0.29 m). Origem no punho, lamina em +Z (glTF)."""
    b.add(cyl(0.016, 0.018, 0.125, 6), "dark", loc=(0, -0.052, 0), rot=(90, 0, 0))
    for y in (-0.085, -0.055, -0.025):
        b.add(cyl(0.019, 0.019, 0.012, 6), "black", loc=(0, y, 0), rot=(90, 0, 0))
    b.add(box(0.050, 0.014, 0.062), "gunmetal", loc=(0, 0.018, 0))
    b.add(box(0.028, 0.026, 0.026), "steel", loc=(0, -0.125, 0))
    # lamina: corpo + ponta clip
    b.add(tbox(0.008, 0.042, 0.008, 0.034, 0.105), "steel", loc=(0, 0.088, 0.004), rot=(-90, 0, 0))
    b.add(tbox(0.008, 0.034, 0.002, 0.006, 0.055), "steel", loc=(0, 0.168, 0.006), rot=(-90, 0, 0))
    b.add(box(0.0045, 0.125, 0.010), "steel_light", loc=(0, 0.105, -0.016))  # fio
    b.add(box(0.006, 0.07, 0.008), "rust", loc=(0, 0.10, 0.021))             # sangue/ferrugem
    _weapon_finish(b)


# ===========================================================================
# ITENS DE LOOT / INVENTARIO (origem no centro da base, z=0 no chao)
# ===========================================================================
def build_medkit(b):
    b.add(box(0.34, 0.14, 0.20), "med_white", loc=(0, 0, 0.10))
    b.add(box(0.345, 0.145, 0.028), "apron", loc=(0, 0, 0.19))
    # cruz vermelha (frente e topo)
    b.add(box(0.14, 0.012, 0.045), "red", loc=(0, -0.072, 0.10))
    b.add(box(0.045, 0.012, 0.14), "red", loc=(0, -0.072, 0.10))
    b.add(box(0.14, 0.045, 0.010), "red", loc=(0, 0, 0.205))
    b.add(box(0.045, 0.14, 0.010), "red", loc=(0, 0, 0.205))
    # asa e fechos
    for s in (-1, 1):
        b.add(box(0.022, 0.03, 0.03), "dark", loc=(s * 0.085, 0, 0.212))
        b.add(box(0.04, 0.02, 0.05), "brass", loc=(s * 0.115, -0.075, 0.18))
    b.add(box(0.19, 0.03, 0.024), "dark", loc=(0, 0, 0.232))


def build_bandage(b):
    b.add(cyl(0.045, 0.045, 0.085, 8), "offwhite", loc=(0, 0, 0.0425))
    b.add(cyl(0.018, 0.018, 0.088, 6), "apron", loc=(0, 0, 0.0425))
    b.add(box(0.07, 0.008, 0.085), "offwhite", loc=(0.045, 0, 0.0425), rot=(0, 0, 20))
    b.add(box(0.008, 0.07, 0.03), "red", loc=(0.047, 0, 0.04))
    b.add(box(0.03, 0.025, 0.03), "steel", loc=(-0.03, -0.04, 0.07))


def build_ammo_box(b):
    b.add(box(0.18, 0.11, 0.12), "olive_dark", loc=(0, 0, 0.06))
    b.add(box(0.185, 0.115, 0.025), "olive", loc=(0, 0, 0.128))
    b.add(box(0.10, 0.012, 0.05), "yellow", loc=(0, -0.058, 0.062))
    b.add(box(0.04, 0.016, 0.035), "steel", loc=(0, -0.06, 0.118))
    b.add(box(0.05, 0.03, 0.02), "dark", loc=(0.07, 0, 0.148))
    for x in (0.115, 0.135, 0.155):
        b.add(cyl(0.009, 0.009, 0.05, 6), "brass", loc=(x, 0.0, 0.009), rot=(90, 0, 0))
        b.add(cyl(0.009, 0.004, 0.018, 6), "rust", loc=(x, 0.033, 0.009), rot=(90, 0, 0))


def build_backpack(b):
    b.add(tbox(0.32, 0.20, 0.28, 0.18, 0.44), "moss", loc=(0, 0, 0.22))
    b.add(tbox(0.30, 0.19, 0.25, 0.15, 0.10), "moss_dark", loc=(0, 0, 0.47))
    b.add(box(0.22, 0.07, 0.18), "khaki", loc=(0, -0.125, 0.16))
    b.add(box(0.23, 0.075, 0.05), "moss_dark", loc=(0, -0.128, 0.245))
    b.add(box(0.20, 0.04, 0.14), "khaki", loc=(0, 0.105, 0.16))
    for s in (-1, 1):
        b.add(box(0.05, 0.12, 0.16), "khaki", loc=(s * 0.175, 0.0, 0.15))
        b.add(box(0.04, 0.022, 0.34), "brown", loc=(s * 0.09, 0.108, 0.24))
        b.add(box(0.03, 0.02, 0.05), "brass", loc=(s * 0.07, -0.168, 0.25))
        b.add(box(0.028, 0.02, 0.16), "brown", loc=(s * 0.07, -0.163, 0.33))


def build_food_can(b):
    b.add(cyl(0.048, 0.048, 0.10, 8), "rust_cloth", loc=(0, 0, 0.058))
    b.add(cyl(0.050, 0.050, 0.012, 8), "steel", loc=(0, 0, 0.006))
    b.add(cyl(0.050, 0.050, 0.012, 8), "steel", loc=(0, 0, 0.110))
    b.add(cyl(0.043, 0.043, 0.010, 8), "steel_light", loc=(0, 0, 0.118))
    b.add(box(0.014, 0.062, 0.05), "paper", loc=(0.044, 0, 0.058))
    b.add(box(0.016, 0.03, 0.03), "red", loc=(0.045, 0, 0.058))
    b.add(box(0.012, 0.05, 0.022), "dark", loc=(0, 0, 0.122))


def build_water_bottle(b):
    b.add(cyl(0.045, 0.043, 0.20, 8), "plastic_blue", loc=(0, 0, 0.10))
    b.add(cyl(0.043, 0.020, 0.05, 8), "plastic_blue", loc=(0, 0, 0.225))
    b.add(cyl(0.022, 0.022, 0.035, 8), "offwhite", loc=(0, 0, 0.2675))
    b.add(cyl(0.047, 0.047, 0.075, 8), "moss", loc=(0, 0, 0.11))
    b.add(box(0.012, 0.045, 0.045), "paper", loc=(0.044, 0, 0.11))


def build_book(b):
    b.add(box(0.165, 0.225, 0.040), "rust", loc=(0, 0, 0.020))
    b.add(box(0.155, 0.210, 0.028), "paper", loc=(0.006, 0, 0.020))
    b.add(box(0.020, 0.226, 0.043), "rust_dark", loc=(-0.076, 0, 0.020))
    b.add(box(0.11, 0.035, 0.004), "gold", loc=(0.008, 0.065, 0.041))
    b.add(box(0.08, 0.022, 0.004), "paper", loc=(0.008, 0.015, 0.041))
    b.add(box(0.07, 0.02, 0.004), "paper", loc=(0.008, -0.075, 0.041))


def build_key(b):
    b.add(cyl(0.028, 0.028, 0.010, 8), "brass", loc=(0, 0.036, 0.005))
    b.add(cyl(0.013, 0.013, 0.012, 6), "black", loc=(0, 0.036, 0.0055))
    b.add(box(0.013, 0.09, 0.008), "brass", loc=(0, -0.026, 0.0045))
    b.add(box(0.024, 0.015, 0.008), "brass", loc=(0.014, -0.058, 0.0045))
    b.add(box(0.019, 0.012, 0.008), "brass", loc=(0.012, -0.036, 0.0045))
    b.add(cyl(0.008, 0.008, 0.008, 6), "steel", loc=(0, -0.073, 0.0045))


def build_gpu(b):
    b.add(box(0.27, 0.11, 0.040), "gpu_shroud", loc=(0, 0, 0.027))
    b.add(box(0.25, 0.10, 0.010), "steel", loc=(0, 0, 0.004))
    for x in (-0.065, 0.065):
        b.add(cyl(0.042, 0.042, 0.012, 8), "dark", loc=(x, 0, 0.049))
        b.add(cyl(0.015, 0.015, 0.016, 6), "steel", loc=(x, 0, 0.051))
        for ang in (0, 60, 120):
            b.add(box(0.072, 0.012, 0.006), "steel", loc=(x, 0, 0.056), rot=(0, 0, ang))
    b.add(box(0.014, 0.115, 0.060), "steel", loc=(-0.14, 0, 0.030))
    b.add(box(0.07, 0.014, 0.012), "brass", loc=(0.06, 0.055, 0.010))
    b.add(box(0.03, 0.025, 0.020), "black", loc=(0.10, 0.055, 0.050))
    b.add(box(0.05, 0.006, 0.014), "rust", loc=(0.10, -0.057, 0.032))


def build_laptop(b):
    b.add(box(0.34, 0.24, 0.022), "gunmetal", loc=(0, 0, 0.011))
    b.add(box(0.30, 0.12, 0.008), "dark", loc=(0, 0.035, 0.024))
    b.add(box(0.09, 0.055, 0.006), "steel", loc=(0, -0.075, 0.024))
    b.add(box(0.06, 0.008, 0.004), "steel_light", loc=(0.12, -0.112, 0.023))
    # ecra inclinado para tras (~18 graus)
    Ml = Matrix.Translation((0, 0.118, 0.022)) @ Matrix.Rotation(math.radians(-18), 4, "X")
    b.add(box(0.34, 0.018, 0.23), "gunmetal", loc=(0, 0, 0.115), parent=Ml)
    b.add(box(0.31, 0.006, 0.19), "screen", loc=(0, -0.011, 0.118), parent=Ml)
    b.add(box(0.20, 0.006, 0.012), "steel", loc=(0, -0.012, 0.222), parent=Ml)
    for s in (-1, 1):
        b.add(cyl(0.010, 0.010, 0.03, 6), "dark", loc=(s * 0.12, 0.118, 0.022), rot=(0, 90, 0))


def build_crypto_coin(b):
    b.add(cyl(0.045, 0.045, 0.008, 10), "gold", loc=(0, 0, 0.004))
    b.add(cyl(0.040, 0.040, 0.004, 10), "brass", loc=(0, 0, 0.010))
    b.add(cyl(0.031, 0.031, 0.004, 8), "gold", loc=(0, 0, 0.013))
    # simbolo "Z" em relevo
    b.add(box(0.032, 0.008, 0.004), "wood_dark", loc=(0, 0.012, 0.0165))
    b.add(box(0.034, 0.008, 0.004), "wood_dark", loc=(0, 0, 0.0165), rot=(0, 0, 42))
    b.add(box(0.032, 0.008, 0.004), "wood_dark", loc=(0, -0.012, 0.0165))


def build_drug_plant(b):
    b.add(tbox(0.13, 0.13, 0.17, 0.17, 0.16), "pot", loc=(0, 0, 0.08))
    b.add(tbox(0.185, 0.185, 0.19, 0.19, 0.035), "pot", loc=(0, 0, 0.165))
    b.add(box(0.16, 0.16, 0.02), "soil", loc=(0, 0, 0.19))
    b.add(cyl(0.014, 0.008, 0.24, 5), "moss_dark", loc=(0, 0, 0.31))
    # folhas
    leaves = [(-0.07, 0.0, 0.27, 0, 25), (0.07, 0.01, 0.29, 0, -25),
              (0.0, -0.07, 0.33, 0, 0), (0.0, 0.07, 0.35, 0, 0),
              (-0.06, -0.04, 0.38, 0, 30), (0.06, 0.04, 0.40, 0, -30)]
    for x, y, z, rx, rz in leaves:
        rz2 = rz if y == 0 else 0
        b.add(box(0.12, 0.045, 0.014), "leaf", loc=(x, y, z),
              rot=(rx + (35 if y < -0.03 else (-35 if y > 0.03 else 0)), rz2, 90 if y != 0 else 0))
    # brotos
    b.add(box(0.05, 0.05, 0.075), "purple_bud", loc=(0.0, 0.0, 0.455))
    b.add(box(0.038, 0.038, 0.055), "purple_bud", loc=(-0.045, -0.02, 0.41), rot=(0, -18, 0))
    b.add(box(0.038, 0.038, 0.055), "purple_bud", loc=(0.045, 0.02, 0.42), rot=(0, 18, 0))


def build_drug_pack(b):
    b.add(box(0.16, 0.10, 0.055), "tape", loc=(0, 0, 0.0275), rot=(0, 0, 4))
    b.add(box(0.15, 0.095, 0.05), "dirty_white", loc=(0.005, 0.005, 0.08), rot=(0, 0, -8))
    b.add(box(0.036, 0.105, 0.059), "black", loc=(-0.035, 0, 0.0275), rot=(0, 0, 4))
    b.add(box(0.034, 0.10, 0.054), "tape", loc=(0.03, 0.005, 0.08), rot=(0, 0, -8))
    b.add(box(0.035, 0.03, 0.006), "purple_bud", loc=(0.0, -0.02, 0.106), rot=(0, 0, -8))
    b.add(box(0.05, 0.012, 0.02), "leaf", loc=(-0.05, -0.052, 0.03), rot=(0, 0, 10))


def build_flashlight(b):
    # deitada ao longo de Y (lente para +Y)
    b.add(cyl(0.022, 0.022, 0.16, 8), "dark", loc=(0, 0.0, 0.022), rot=(-90, 0, 0))
    b.add(cyl(0.025, 0.025, 0.016, 8), "gunmetal", loc=(0, -0.02, 0.022), rot=(-90, 0, 0))
    b.add(cyl(0.025, 0.025, 0.016, 8), "gunmetal", loc=(0, 0.015, 0.022), rot=(-90, 0, 0))
    b.add(cyl(0.024, 0.040, 0.07, 8), "gunmetal", loc=(0, 0.115, 0.022), rot=(-90, 0, 0))
    b.add(cyl(0.036, 0.036, 0.012, 8), "yellow", loc=(0, 0.152, 0.022), rot=(-90, 0, 0))
    b.add(cyl(0.024, 0.024, 0.028, 8), "rust", loc=(0, -0.094, 0.022), rot=(-90, 0, 0))
    b.add(box(0.02, 0.035, 0.012), "rust", loc=(0, 0.0, 0.046))
    b.add(box(0.012, 0.03, 0.006), "steel", loc=(0.024, 0.115, 0.022))


def build_battery(b):
    b.add(box(0.24, 0.17, 0.19), "battery", loc=(0, 0, 0.095))
    b.add(box(0.245, 0.175, 0.028), "dark", loc=(0, 0, 0.204))
    b.add(box(0.13, 0.010, 0.09), "yellow", loc=(0, -0.088, 0.10))
    b.add(box(0.05, 0.010, 0.03), "rust", loc=(0.06, -0.088, 0.16))
    b.add(cyl(0.016, 0.016, 0.036, 6), "brass", loc=(-0.08, -0.05, 0.236))
    b.add(cyl(0.016, 0.016, 0.036, 6), "steel", loc=(0.08, -0.05, 0.236))
    for x in (-0.075, -0.025, 0.025, 0.075):
        b.add(cyl(0.014, 0.014, 0.012, 6), "rust", loc=(x, 0.045, 0.224))
    for s in (-1, 1):
        b.add(box(0.022, 0.03, 0.06), "black", loc=(s * 0.09, 0.0, 0.248))
    b.add(box(0.20, 0.03, 0.024), "black", loc=(0, 0.0, 0.286))
    for s in (-1, 1):
        b.add(box(0.02, 0.18, 0.06), "brown" if False else "dark", loc=(s * 0.122, 0, 0.18))


def build_tire(b):
    b.add(ring(10, 0.32, 0.19, 0.20), "rubber", loc=(0, 0, 0.32))
    b.add(cyl(0.19, 0.19, 0.12, 10), "steel", loc=(0, 0, 0.32), rot=(0, 90, 0))
    b.add(cyl(0.075, 0.075, 0.14, 8), "gunmetal", loc=(0, 0, 0.32), rot=(0, 90, 0))
    for i in range(10):
        a = 360.0 * i / 10.0
        r = 0.325
        y = r * math.cos(math.radians(a))
        z = 0.32 + r * math.sin(math.radians(a))
        b.add(box(0.215, 0.075, 0.04), "black", loc=(0, y, z), rot=(a - 90, 0, 0))
    for i in range(4):
        a = math.radians(45 + 90 * i)
        b.add(box(0.15, 0.03, 0.03), "dark", loc=(0, 0.10 * math.cos(a), 0.32 + 0.10 * math.sin(a)),
              rot=(math.degrees(a) - 90, 0, 0))


def build_fuel_can(b):
    b.add(box(0.16, 0.30, 0.36), "rust_cloth", loc=(0, 0, 0.18))
    b.add(tbox(0.16, 0.30, 0.12, 0.22, 0.07), "rust_cloth", loc=(0, 0.0, 0.395))
    b.add(cyl(0.028, 0.028, 0.035, 6), "steel", loc=(0.03, -0.06, 0.445))
    b.add(box(0.06, 0.15, 0.028), "rust", loc=(0, 0.085, 0.465))
    for y in (0.02, 0.15):
        b.add(box(0.05, 0.028, 0.055), "rust", loc=(0, y, 0.445))
    for s in (-1, 1):
        b.add(box(0.010, 0.26, 0.030), "rust_dark", loc=(s * 0.081, 0, 0.19), rot=(38, 0, 0))
        b.add(box(0.010, 0.26, 0.030), "rust_dark", loc=(s * 0.081, 0, 0.19), rot=(-38, 0, 0))
    b.add(box(0.17, 0.02, 0.03), "rust_dark", loc=(0, -0.15, 0.32))


def build_scrap_parts(b):
    b.add(box(0.26, 0.20, 0.025), "rust_dark", loc=(0, 0, 0.0125), rot=(0, 0, 10))
    # engrenagem
    b.add(cyl(0.085, 0.085, 0.03, 8), "steel", loc=(0.0, 0.0, 0.045), rot=(10, 6, 0))
    b.add(cyl(0.030, 0.030, 0.034, 6), "black", loc=(0.0, 0.0, 0.046), rot=(10, 6, 0))
    for i in range(6):
        a = math.radians(60 * i)
        b.add(box(0.035, 0.03, 0.03), "steel", loc=(0.095 * math.cos(a), 0.095 * math.sin(a), 0.047),
              rot=(10, 6, math.degrees(a)))
    # tubo torto
    b.add(cyl(0.022, 0.022, 0.30, 6), "rust", loc=(-0.02, 0.02, 0.085), rot=(70, 0, 55))
    b.add(cyl(0.028, 0.028, 0.03, 6), "rust_dark", loc=(-0.115, 0.115, 0.125), rot=(70, 0, 55))
    # chapa e parafuso
    b.add(box(0.16, 0.10, 0.016), "steel", loc=(-0.04, 0.06, 0.036), rot=(0, -12, 25))
    b.add(cyl(0.026, 0.026, 0.04, 6), "steel_light", loc=(0.10, -0.07, 0.03), rot=(0, 90, 20))
    b.add(box(0.07, 0.05, 0.03), "brass", loc=(-0.07, -0.07, 0.03), rot=(0, 0, -20))
    b.add(box(0.05, 0.06, 0.04), "rust_dark", loc=(0.09, 0.07, 0.035), rot=(0, 0, 30))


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
        if name not in ("pistol", "rifle", "shotgun", "melee_axe", "knife"):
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
