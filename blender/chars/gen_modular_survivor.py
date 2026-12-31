"""Zona Morta — gerador de personagens jogáveis modulares (survivor_male e survivor_female).

Gera 2 modelos GLB articulados com 1 Armature de 14 ossos (idêntica a rig.py),
3 clips de animação (Idle, Walk, Attack) e 26 SkinnedMesh filhos nomeados
individualmente (corpo base nu em roupa interior + cabelo + 20 peças vestíveis).

Uso (a partir de zona-morta/):
    blender --background --python blender/chars/gen_modular_survivor.py
    blender --background --python blender/chars/gen_modular_survivor.py -- --render
    blender --background --python blender/chars/gen_modular_survivor.py -- --only male
    blender --background --python blender/chars/gen_modular_survivor.py -- --validate-only

Convenções:
  * 1 unidade = 1 metro. Frente em -Y no Blender (= +Z em glTF/Three.js).
  * Base dos pés assente em z = 0 (minY ≈ 0.0000 em glTF).
  * survivor_male ~1.78 m, survivor_female ~1.70 m.
  * Flat shading, materiais Principled BSDF coerentes com generate.SPECS.
  * Camadas com folga progressiva garantida (corpo < roupa interior < roupa base
    < coletes/cinto/calçado/cabeça < mochilas) e 0 vértices sem peso.
"""
import dataclasses
import json
import math
import os
import struct
import subprocess
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import generate as G  # noqa: E402

OUT = G.OUT
RENDERS_DIR = os.path.join(ROOT, "gallery", "renders", "lote17_survivors_modulares")
FPS = 24

# ---------------------------------------------------------------------------
# Lista canónica dos 26 slots/malhas modulares
# ---------------------------------------------------------------------------
SLOT_NAMES = [
    # Corpo base e roupa interior (5)
    "body_head",
    "body_torso",
    "body_arms",
    "body_legs",
    "underwear",
    # Cabelo base (1)
    "hair_default",
    # Cabeça / Rosto (5)
    "head_beanie",
    "head_cap",
    "head_hat",
    "face_sunglasses",
    "face_mask",
    # Tronco (3)
    "top_tshirt",
    "top_jacket",
    "top_coat",
    # Colete / Rig (2)
    "vest_rig",
    "vest_armor",
    # Cintura (3)
    "waist_belt",
    "waist_pouch",
    "waist_holster",
    # Pernas (2)
    "pants_jeans",
    "pants_police",
    # Pés (2)
    "shoes_sneakers",
    "shoes_boots",
    # Costas (3)
    "bag_small",
    "bag_medium",
    "bag_large",
]

BASE_SLOTS = {"body_head", "body_torso", "body_arms", "body_legs", "underwear", "hair_default"}

PARENTS = {
    "Root": None,
    "Hips": "Root",
    "Spine": "Hips",
    "Chest": "Spine",
    "Head": "Chest",
    "Arm.R": "Forearm.R",
}
for _side in ("L", "R"):
    PARENTS.update({
        "UpperArm." + _side: "Chest",
        "Forearm." + _side: "UpperArm." + _side,
        "Thigh." + _side: "Hips",
        "Shin." + _side: "Thigh." + _side,
    })
BONES = set(PARENTS)
CLIPS = {"Idle", "Walk", "Attack"}

# ---------------------------------------------------------------------------
# Materiais (reutiliza generate.SPECS + tons semânticos locais coerentes)
# ---------------------------------------------------------------------------
EXTRA_SPECS = {
    "skin_f": ("#c9a286", 0.86, 0.0),
    "hair_male": ("#3c2b1e", 0.92, 0.0),
    "hair_female": ("#4a3022", 0.88, 0.0),
    "lip_subtle": ("#a97664", 0.82, 0.0),
    "sunglass_lens": ("#1b2228", 0.14, 0.35),
    "denim_seam": ("#1f3447", 0.94, 0.0),
    "sneaker_canvas": ("#52585c", 0.93, 0.0),
    "under_band": ("#464c50", 0.92, 0.0),
}

_local_mats = {}


def get_mat(name):
    if name in _local_mats:
        try:
            _ = _local_mats[name].name
            return _local_mats[name]
        except ReferenceError:
            del _local_mats[name]
    spec = EXTRA_SPECS.get(name) or G.SPECS[name]
    hexcol, rough, metal = spec
    h = hexcol.lstrip("#")
    r, g, b = (G._lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))
    m = bpy.data.materials.new("zm_" + name)
    if m.node_tree is None:
        m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    m.diffuse_color = (r, g, b, 1.0)
    _local_mats[name] = m
    return m


# ---------------------------------------------------------------------------
# Primitivas e Builder por slot (suporta vários grupos de osso por malha)
# ---------------------------------------------------------------------------
box = G.box
tbox = G.tbox
cyl = G.cyl
tube = G.tube
loft = G.loft
lathe = G.lathe


def profile_asym(*rows, n=8, cap_start=True, cap_end=True):
    """Loft com secções assimétricas: cada linha = (z, rx, ry_front, ry_back, y_off).
    Com n=8 as faces frontais (-Y), traseiras (+Y) e laterais (±X) ficam exatamente
    a -ry_front, +ry_back e ±rx."""
    angles = [math.tau * (i + 0.5) / n for i in range(n)]
    cs = 1.0 / math.cos(math.pi / n)
    rings = []
    for z, rx, ry_f, ry_b, y0 in rows:
        ring = []
        for a in angles:
            sa, ca = math.sin(a), math.cos(a)
            ry = ry_f if ca < 0.0 else ry_b
            ring.append((rx * sa * cs, y0 + ry * ca * cs, z))
        rings.append(ring)
    return loft(rings, cap_start=cap_start, cap_end=cap_end)


def offset_rows(rows, drx, dry_f=None, dry_b=None, dz_first=0.0, dz_last=0.0):
    """Desloca radialmente todas as estações (z, rx, ry_f, ry_b, y0) para folga limpa."""
    if dry_f is None:
        dry_f = drx
    if dry_b is None:
        dry_b = dry_f
    out = []
    last = len(rows) - 1
    for idx, (z, rx, ry_f, ry_b, y0) in enumerate(rows):
        dz = dz_first if idx == 0 else (dz_last if idx == last else 0.0)
        out.append((z + dz, rx + drx, ry_f + dry_f, ry_b + dry_b, y0))
    return out


class SlotBuilder:
    """Acumula geometria de um único SkinnedMesh com partições por osso."""

    def __init__(self, name, default_bone="Chest"):
        self.name = name
        self.verts = []
        self.faces = []
        self.fmats = []
        self.matnames = []
        self.parts = []
        self._cur_bone = default_bone

    def bone(self, bone_name):
        self._cur_bone = bone_name
        self.parts.append((len(self.verts), bone_name))

    def _midx(self, m):
        if m not in self.matnames:
            self.matnames.append(m)
        return self.matnames.index(m)

    def add(self, geo, m, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None, bone=None):
        if bone is not None and bone != self._cur_bone:
            self.bone(bone)
        elif not self.parts:
            self.parts.append((0, self._cur_bone))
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

    def seg(self, p1, p2, w, d, m, w2=None, d2=None, roll=0.0, bone=None):
        if bone is not None and bone != self._cur_bone:
            self.bone(bone)
        elif not self.parts:
            self.parts.append((0, self._cur_bone))
        p1, p2 = Vector(p1), Vector(p2)
        axis = p2 - p1
        L = axis.length
        if L < 1e-6:
            return
        geo = tbox(w, d, w if w2 is None else w2, d if d2 is None else d2, L)
        q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
        M = (Matrix.Translation((p1 + p2) / 2.0)
             @ q.to_matrix().to_4x4()
             @ Matrix.Rotation(math.radians(roll), 4, "Z"))
        v, f = geo
        base = len(self.verts)
        self.verts.extend(tuple(M @ Vector(p)) for p in v)
        mi = self._midx(m)
        for face in f:
            self.faces.append(tuple(base + i for i in face))
            self.fmats.append(mi)

    def finish(self, arm_obj):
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

        # Atribui 100% do peso de cada partição ao respetivo osso
        parts = self.parts or [(0, self._cur_bone)]
        for (start, bname), (end, _) in zip(parts, parts[1:] + [(len(self.verts), None)]):
            if start < end:
                vg = obj.vertex_groups.get(bname) or obj.vertex_groups.new(name=bname)
                vg.add(list(range(start, end)), 1.0, "REPLACE")

        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        obj.hide_viewport = False
        obj.hide_render = False
        return obj


# ---------------------------------------------------------------------------
# Especificação anatómica paramétrica (Masculino ~1.78 m / Feminino ~1.70 m)
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class BodySpec:
    gender: str          # "male" ou "female"
    model_name: str      # "survivor_male" ou "survivor_female"
    skin: str
    hair: str
    under_main: str
    under_trim: str
    # Alturas das articulações (m)
    z_ankle: float
    z_knee: float
    z_hip: float
    z_spine: float
    z_chest: float
    z_neck_base: float
    z_head_joint: float
    z_head_center: float
    z_head_top: float
    # Pernas / pés
    leg_x: float
    foot_rx: float
    foot_toe_y: float
    foot_heel_y: float
    foot_instep_z: float
    # Perfis (z, rx, ry_f, ry_b, y0)
    hips_rows: list
    spine_rows: list
    chest_rows: list
    thigh_rows: list
    shin_rows: list
    # Pescoço e cabeça
    neck_r0: float
    neck_r1: float
    neck_h: float
    head_rows: list
    head_rx: float
    head_ry_f: float
    head_ry_b: float
    head_chin_z: float
    head_crown_z: float
    # Braços
    sh_pos: tuple        # lado direito (+X)
    el_pos: tuple
    ha_pos: tuple
    upper_arm_r: tuple   # (cap_top, bicep_hi, bicep_lo, cap_elbow)
    forearm_r: tuple     # (cap_elbow, fore_hi, wrist, cap_wrist)
    hand_size: tuple     # (w, d, h)
    palm_offset: float
    # Busto feminino (None para masculino)
    bust: tuple = None   # (x_off, y_front, z_center, rx, ry, rz)


def make_male_spec():
    return BodySpec(
        gender="male",
        model_name="survivor_male",
        skin="skin",
        hair="hair_male",
        under_main="charcoal",
        under_trim="under_band",
        z_ankle=0.095,
        z_knee=0.505,
        z_hip=0.935,
        z_spine=1.030,
        z_chest=1.215,
        z_neck_base=1.500,
        z_head_joint=1.535,
        z_head_center=1.662,
        z_head_top=1.778,
        leg_x=0.100,
        foot_rx=0.047,
        foot_toe_y=-0.145,
        foot_heel_y=0.048,
        foot_instep_z=0.064,
        hips_rows=[
            (0.840, 0.148, 0.084, 0.096, 0.002),
            (0.925, 0.162, 0.094, 0.108, 0.003),
            (1.005, 0.156, 0.092, 0.098, 0.000),
            (1.050, 0.148, 0.088, 0.092, 0.000),
        ],
        spine_rows=[
            (0.985, 0.152, 0.090, 0.094, 0.000),
            (1.095, 0.148, 0.092, 0.092, 0.000),
            (1.185, 0.166, 0.098, 0.096, -0.002),
            (1.245, 0.178, 0.104, 0.100, -0.002),
        ],
        chest_rows=[
            (1.155, 0.158, 0.096, 0.094, -0.002),
            (1.275, 0.194, 0.116, 0.106, -0.004),
            (1.365, 0.218, 0.120, 0.108, -0.004),
            (1.445, 0.208, 0.098, 0.094, 0.002),
            (1.495, 0.108, 0.072, 0.074, 0.002),
        ],
        thigh_rows=[
            (0.455, 0.046, 0.045, 0.045, 0.000),
            (0.530, 0.062, 0.064, 0.062, -0.002),
            (0.735, 0.079, 0.084, 0.082, -0.002),
            (0.865, 0.082, 0.084, 0.088, 0.002),
            (0.950, 0.060, 0.062, 0.066, 0.002),
        ],
        shin_rows=[
            (0.036, 0.033, 0.036, 0.036, 0.002),
            (0.088, 0.037, 0.041, 0.041, 0.002),
            (0.165, 0.041, 0.043, 0.047, 0.004),
            (0.345, 0.056, 0.054, 0.066, 0.008),
            (0.495, 0.056, 0.058, 0.058, 0.000),
            (0.548, 0.042, 0.042, 0.042, 0.000),
        ],
        neck_r0=0.058,
        neck_r1=0.050,
        neck_h=0.115,
        head_rows=[
            (-0.112, 0.050, 0.056, 0.046, -0.036),
            (-0.068, 0.078, 0.092, 0.072, -0.012),
            (-0.008, 0.090, 0.100, 0.098, -0.002),
            (0.058, 0.094, 0.102, 0.105, 0.003),
            (0.102, 0.076, 0.084, 0.088, 0.006),
            (0.116, 0.042, 0.048, 0.050, 0.008),
        ],
        head_rx=0.094,
        head_ry_f=0.102,
        head_ry_b=0.105,
        head_chin_z=-0.112,
        head_crown_z=0.116,
        sh_pos=(0.228, 0.002, 1.405),
        el_pos=(0.256, 0.010, 1.115),
        ha_pos=(0.268, -0.014, 0.845),
        upper_arm_r=(0.040, 0.060, 0.050, 0.038),
        forearm_r=(0.039, 0.048, 0.034, 0.028),
        hand_size=(0.064, 0.080, 0.100),
        palm_offset=0.046,
        bust=None,
    )


def make_female_spec():
    return BodySpec(
        gender="female",
        model_name="survivor_female",
        skin="skin_f",
        hair="hair_female",
        under_main="olive_dark",
        under_trim="charcoal",
        z_ankle=0.088,
        z_knee=0.478,
        z_hip=0.892,
        z_spine=0.985,
        z_chest=1.162,
        z_neck_base=1.430,
        z_head_joint=1.462,
        z_head_center=1.588,
        z_head_top=1.698,
        leg_x=0.094,
        foot_rx=0.041,
        foot_toe_y=-0.132,
        foot_heel_y=0.043,
        foot_instep_z=0.056,
        hips_rows=[
            (0.800, 0.148, 0.080, 0.098, 0.004),
            (0.885, 0.168, 0.088, 0.114, 0.005),
            (0.958, 0.146, 0.082, 0.096, 0.002),
            (1.002, 0.122, 0.076, 0.082, 0.000),
        ],
        spine_rows=[
            (0.955, 0.134, 0.078, 0.088, 0.002),
            (1.055, 0.116, 0.076, 0.080, 0.000),
            (1.135, 0.136, 0.084, 0.086, -0.002),
            (1.190, 0.150, 0.090, 0.090, -0.002),
        ],
        chest_rows=[
            (1.115, 0.128, 0.080, 0.084, -0.002),
            (1.225, 0.158, 0.094, 0.092, -0.003),
            (1.318, 0.174, 0.096, 0.094, -0.002),
            (1.380, 0.168, 0.082, 0.082, 0.002),
            (1.428, 0.088, 0.062, 0.064, 0.002),
        ],
        thigh_rows=[
            (0.432, 0.041, 0.040, 0.040, 0.000),
            (0.502, 0.056, 0.058, 0.056, -0.002),
            (0.700, 0.075, 0.079, 0.080, 0.000),
            (0.822, 0.078, 0.078, 0.086, 0.003),
            (0.905, 0.056, 0.058, 0.064, 0.002),
        ],
        shin_rows=[
            (0.032, 0.029, 0.032, 0.032, 0.002),
            (0.082, 0.033, 0.036, 0.036, 0.002),
            (0.152, 0.036, 0.038, 0.042, 0.003),
            (0.322, 0.050, 0.048, 0.059, 0.007),
            (0.468, 0.050, 0.052, 0.052, 0.000),
            (0.518, 0.037, 0.038, 0.038, 0.000),
        ],
        neck_r0=0.046,
        neck_r1=0.040,
        neck_h=0.105,
        head_rows=[
            (-0.104, 0.040, 0.048, 0.040, -0.034),
            (-0.060, 0.068, 0.084, 0.068, -0.010),
            (-0.005, 0.082, 0.092, 0.092, -0.002),
            (0.054, 0.086, 0.094, 0.098, 0.003),
            (0.096, 0.070, 0.078, 0.082, 0.006),
            (0.110, 0.038, 0.044, 0.046, 0.008),
        ],
        head_rx=0.086,
        head_ry_f=0.094,
        head_ry_b=0.098,
        head_chin_z=-0.104,
        head_crown_z=0.110,
        sh_pos=(0.188, 0.002, 1.342),
        el_pos=(0.212, 0.008, 1.072),
        ha_pos=(0.224, -0.012, 0.818),
        upper_arm_r=(0.033, 0.049, 0.041, 0.032),
        forearm_r=(0.033, 0.040, 0.029, 0.024),
        hand_size=(0.055, 0.068, 0.088),
        palm_offset=0.042,
        bust=(0.054, -0.098, 1.268, 0.048, 0.036, 0.046),
    )


def arm_frame(start, end):
    start, end = Vector(start), Vector(end)
    axis = end - start
    M = Matrix.Translation(start) @ Vector((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix().to_4x4()
    return M, axis.length


def limb_tube(radii, lengths, n=6, scale_y=1.06):
    """Tubo articular fechado ao longo do eixo local Z do osso do braço."""
    rows = [(z, r, r * scale_y, r * scale_y, 0.0) for z, r in zip(lengths, radii)]
    return profile_asym(*rows, n=n)


def head_matrix(spec):
    return Matrix.Translation((0.0, -0.006, spec.z_head_center))


def chest_front_y(spec):
    """Coordenada Y frontal (negativa) mais avançada do tronco base (incluindo busto)."""
    base_y = min(r[4] - r[2] for r in spec.chest_rows)
    if spec.bust:
        _, by, _, _, bry, _ = spec.bust
        base_y = min(base_y, by - bry * 0.85)
    return base_y


def chest_back_y(spec):
    """Coordenada Y traseira (positiva) mais recuada do tronco base."""
    return max(r[4] + r[3] for r in spec.chest_rows)


def chest_max_rx(spec):
    return max(r[1] for r in spec.chest_rows)


def hips_max_rx(spec):
    return max(r[1] for r in spec.hips_rows)


def hips_front_y(spec):
    return min(r[4] - r[2] for r in spec.hips_rows)


def hips_back_y(spec):
    return max(r[4] + r[3] for r in spec.hips_rows)


# ---------------------------------------------------------------------------
# Construção da Armature (14 ossos idênticos a rig.py)
# ---------------------------------------------------------------------------
def build_armature(spec):
    arm = bpy.data.armatures.new(spec.model_name + "_rig")
    obj = bpy.data.objects.new(arm.name, arm)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")

    joints = {
        "Root": ((0, 0, 0.0), (0, 0, 0.10), None),
        "Hips": ((0, 0, spec.z_hip), (0, 0, spec.z_spine), "Root"),
        "Spine": ((0, 0, spec.z_spine), (0, 0, spec.z_chest), "Hips"),
        "Chest": ((0, 0, spec.z_chest), (0, 0, spec.z_head_joint), "Spine"),
        "Head": ((0, 0, spec.z_head_joint), (0, 0, spec.z_head_top), "Chest"),
    }
    for side, k in ((-1, "L"), (1, "R")):
        lx = side * spec.leg_x
        joints["Thigh." + k] = ((lx, 0, spec.z_hip), (lx, 0, spec.z_knee), "Hips")
        joints["Shin." + k] = ((lx, 0, spec.z_knee), (lx, 0, spec.z_ankle), "Thigh." + k)

        sh = Vector((side * spec.sh_pos[0], spec.sh_pos[1], spec.sh_pos[2]))
        el = Vector((side * spec.el_pos[0], spec.el_pos[1], spec.el_pos[2]))
        ha = Vector((side * spec.ha_pos[0], spec.ha_pos[1], spec.ha_pos[2]))
        joints["UpperArm." + k] = (sh, el, "Chest")
        joints["Forearm." + k] = (el, ha, "UpperArm." + k)

    # Osso auxiliar Arm.R compatível com entities.ts (punho a +0.57 m no eixo local Y)
    elbow, wrist, _ = joints["Forearm.R"]
    axis = (Vector(wrist) - Vector(elbow)).normalized()
    palm = Vector(wrist) + axis * spec.palm_offset
    joints["Arm.R"] = (palm - axis * 0.57, palm, "Forearm.R")

    for name, (head, tail, parent) in joints.items():
        b = arm.edit_bones.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = arm.edit_bones[parent]

    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


# ---------------------------------------------------------------------------
# Builders dos 26 slots modulares
# ---------------------------------------------------------------------------

# --- 1. Corpo base & roupa interior (5) ---
def build_body_head(spec):
    b = SlotBuilder("body_head", "Head")
    Mh = head_matrix(spec)
    # Pescoço ligado à cabeça (sobrepõe ligeiramente a base do tronco para evitar fenda)
    b.add(cyl(spec.neck_r0, spec.neck_r1, spec.neck_h, 8), spec.skin,
          loc=(0, -0.004, spec.z_neck_base + spec.neck_h * 0.42), bone="Chest")
    b.bone("Head")
    b.add(profile_asym(*spec.head_rows, n=8), spec.skin, parent=Mh)
    # Nariz
    if spec.gender == "male":
        b.add(tbox(0.028, 0.030, 0.015, 0.016, 0.052), spec.skin, loc=(0, -spec.head_ry_f - 0.008, -0.008), parent=Mh)
    else:
        b.add(tbox(0.022, 0.024, 0.012, 0.013, 0.044), spec.skin, loc=(0, -spec.head_ry_f - 0.007, -0.006), parent=Mh)
    # Olhos, sobrancelhas, orelhas e boca discreta
    eye_x = 0.039 if spec.gender == "male" else 0.035
    eye_y = -spec.head_ry_f - 0.003
    for s in (-1, 1):
        b.add(box(0.028 if spec.gender == "male" else 0.026, 0.010, 0.016), "black",
              loc=(s * eye_x, eye_y, 0.016), parent=Mh)
        b.add(box(0.044 if spec.gender == "male" else 0.038, 0.011, 0.010 if spec.gender == "male" else 0.007),
              spec.hair, loc=(s * eye_x, eye_y - 0.001, 0.032), rot=(0, -s * 6, 0), parent=Mh)
        ear_w = 0.016 if spec.gender == "male" else 0.013
        b.add(tbox(ear_w, 0.024, ear_w * 1.3, 0.032, 0.046), spec.skin,
              loc=(s * (spec.head_rx - 0.002), 0.004, -0.008), parent=Mh)
    if spec.gender == "female":
        b.add(box(0.034, 0.008, 0.010), "lip_subtle", loc=(0, -spec.head_ry_f + 0.004, -0.052), parent=Mh)
    else:
        b.add(box(0.038, 0.008, 0.009), "skin_tan", loc=(0, -spec.head_ry_f + 0.003, -0.056), parent=Mh)
    return b


def build_body_torso(spec):
    b = SlotBuilder("body_torso", "Hips")
    b.add(profile_asym(*spec.hips_rows, n=8), spec.skin, bone="Hips")
    b.add(profile_asym(*spec.spine_rows, n=8), spec.skin, bone="Spine")
    b.add(profile_asym(*spec.chest_rows, n=8), spec.skin, bone="Chest")
    if spec.bust:
        bx, by, bz, brx, bry, brz = spec.bust
        # Busto low-poly discreto e natural integrado no peito feminino
        bust_rows = [
            (bz - brz, brx * 0.65, bry * 0.55, bry * 0.35, 0.0),
            (bz - brz * 0.25, brx, bry, bry * 0.45, 0.0),
            (bz + brz * 0.35, brx * 0.90, bry * 0.88, bry * 0.40, 0.0),
            (bz + brz, brx * 0.55, bry * 0.45, bry * 0.30, 0.0),
        ]
        for s in (-1, 1):
            b.add(profile_asym(*bust_rows, n=6), spec.skin, loc=(s * bx, by + 0.012, 0.0), bone="Chest")
    return b


def build_body_arms(spec):
    b = SlotBuilder("body_arms", "UpperArm.L")
    hw, hd, hh = spec.hand_size
    for side, k in ((-1, "L"), (1, "R")):
        sh = Vector((side * spec.sh_pos[0], spec.sh_pos[1], spec.sh_pos[2]))
        el = Vector((side * spec.el_pos[0], spec.el_pos[1], spec.el_pos[2]))
        ha = Vector((side * spec.ha_pos[0], spec.ha_pos[1], spec.ha_pos[2]))

        M_up, L_up = arm_frame(sh, el)
        u_heights = (-0.048, 0.035, L_up - 0.015, L_up + 0.030)
        b.add(limb_tube(spec.upper_arm_r, u_heights, n=6), spec.skin, parent=M_up, bone="UpperArm." + k)

        M_fo, L_fo = arm_frame(el, ha)
        f_heights = (-0.034, 0.032, L_fo - 0.012, L_fo + 0.024)
        b.add(limb_tube(spec.forearm_r, f_heights, n=6), spec.skin, parent=M_fo, bone="Forearm." + k)
        # Mão esculpida com polegar
        b.add(tbox(hw, hd, hw * 0.84, hd * 0.78, hh), spec.skin,
              loc=(0, 0, L_fo + hh * 0.44), parent=M_fo, bone="Forearm." + k)
        b.add(box(hw * 0.42, hd * 0.48, hh * 0.56), spec.skin,
              loc=(-side * (hw * 0.52), -hd * 0.28, L_fo + hh * 0.30), parent=M_fo, bone="Forearm." + k)
    return b


def _bare_foot_geo(spec):
    """Pé descalço low-poly assente em z = 0.001 (sola plana, peito do pé inclinado, calcanhar)."""
    rx = spec.foot_rx
    toe = spec.foot_toe_y
    heel = spec.foot_heel_y
    z0 = 0.001
    z_instep = spec.foot_instep_z
    # Loft ao longo de Y (calcanhar -> arco -> antepé -> dedos)
    stations = [
        (heel, rx * 0.74, z0, z_instep * 0.82),
        (0.010, rx * 0.86, z0, z_instep * 1.15),
        (-0.045, rx * 0.94, z0, z_instep * 0.76),
        (-0.105, rx * 1.00, z0, 0.030),
        (toe, rx * 0.80, z0 + 0.002, 0.020),
    ]
    rings = []
    for y, hw, zb, zt in stations:
        rings.append([
            (-hw * 0.88, y, zb),
            (hw * 0.88, y, zb),
            (hw, y, zb + (zt - zb) * 0.45),
            (hw * 0.75, y, zt),
            (-hw * 0.75, y, zt),
            (-hw, y, zb + (zt - zb) * 0.45),
        ])
    return loft(rings)


def build_body_legs(spec):
    b = SlotBuilder("body_legs", "Thigh.L")
    foot_geo = _bare_foot_geo(spec)
    for side, k in ((-1, "L"), (1, "R")):
        x = side * spec.leg_x
        b.add(profile_asym(*spec.thigh_rows, n=6), spec.skin, loc=(x, 0, 0), bone="Thigh." + k)
        b.add(profile_asym(*spec.shin_rows, n=6), spec.skin, loc=(x, 0, 0), bone="Shin." + k)
        b.add(foot_geo, spec.skin, loc=(x, 0, 0), bone="Shin." + k)
    return b


def build_underwear(spec):
    """Roupa interior sem clipping: male = boxers; female = cuecas + sutiã/top desportivo."""
    b = SlotBuilder("underwear", "Hips")
    if spec.gender == "male":
        # Boxers: cintura/pelve em Hips (+6 mm) + pernas curtas em Thigh.L/R (+6 mm)
        hip_boxer = offset_rows(spec.hips_rows[:3], 0.006, 0.006, 0.007, dz_first=-0.014, dz_last=0.016)
        b.add(profile_asym(*hip_boxer, n=8), spec.under_main, bone="Hips")
        # Elástico da cintura contrastante
        z_top = hip_boxer[-1][0]
        band_rows = [
            (z_top - 0.024, hip_boxer[-1][1] + 0.0015, hip_boxer[-1][2] + 0.0015, hip_boxer[-1][3] + 0.0015, hip_boxer[-1][4]),
            (z_top + 0.006, hip_boxer[-1][1] + 0.0015, hip_boxer[-1][2] + 0.0015, hip_boxer[-1][3] + 0.0015, hip_boxer[-1][4]),
        ]
        b.add(profile_asym(*band_rows, n=8), spec.under_trim, bone="Hips")
        # Pernas dos boxers (+6 mm sobre thigh_rows -> 6+ mm livres dentro de pants_jeans)
        boxer_leg = [
            (0.750, 0.086, 0.090, 0.089, -0.001),
            (0.865, 0.088, 0.090, 0.094, 0.002),
            (0.950, 0.068, 0.070, 0.074, 0.002),
        ]
        for side, k in ((-1, "L"), (1, "R")):
            b.add(profile_asym(*boxer_leg, n=6), spec.under_main, loc=(side * spec.leg_x, 0, 0), bone="Thigh." + k)
    else:
        # Cuecas femininas estilo desportivo (+5 mm sobre hips_rows -> 7+ mm livres dentro de pants_jeans)
        brief_rows = [
            (0.795, 0.136, 0.084, 0.102, 0.004),
            (0.840, 0.163, 0.089, 0.113, 0.004),
            (0.885, 0.173, 0.093, 0.119, 0.005),
            (0.955, 0.151, 0.087, 0.101, 0.002),
            (0.985, 0.134, 0.082, 0.090, 0.001),
        ]
        b.add(profile_asym(*brief_rows, n=8), spec.under_main, bone="Hips")
        # Elástico fino das cuecas
        b.add(profile_asym(
            (0.968, 0.144, 0.086, 0.096, 0.001),
            (0.990, 0.135, 0.083, 0.091, 0.001),
        n=8), spec.under_trim, bone="Hips")
        # Cobertura curta anatómica no topo das coxas (+5 mm sobre thigh_rows -> 7 mm livres sob jeans!)
        brief_leg = [
            (0.775, 0.081, 0.083, 0.087, 0.001),
            (0.822, 0.083, 0.083, 0.091, 0.003),
            (0.905, 0.063, 0.065, 0.071, 0.002),
        ]
        for side, k in ((-1, "L"), (1, "R")):
            b.add(profile_asym(*brief_leg, n=6), spec.under_main, loc=(side * spec.leg_x, 0, 0), bone="Thigh." + k)
        # Top / sutiã desportivo em Chest (+7 mm sobre tronco e busto)
        bx, by, bz, brx, bry, brz = spec.bust
        bra_front = abs(by) + bry + 0.007
        bra_rows = [
            (1.196, 0.158, 0.102, 0.099, -0.002),
            (1.230, 0.168, bra_front * 0.94, 0.101, -0.003),
            (1.275, 0.174, bra_front, 0.102, -0.003),
            (1.318, 0.176, bra_front * 0.88, 0.102, -0.002),
            (1.340, 0.166, 0.106, 0.100, -0.002),
        ]
        b.add(profile_asym(*bra_rows, n=8), spec.under_main, bone="Chest")
        # Banda elástica inferior do top desportivo
        b.add(profile_asym(
            (1.194, 0.160, 0.104, 0.101, -0.002),
            (1.216, 0.166, 0.108, 0.102, -0.002),
        n=8), spec.under_trim, bone="Chest")
        # Alças desportivas contínuas por fora dos ombros (frente, topo e costas limpas)
        for s in (-1, 1):
            pts = [
                (s * 0.088, -0.106, 1.326),
                (s * 0.096, -0.084, 1.384),
                (s * 0.094, -0.018, 1.414),
                (s * 0.082, 0.068, 1.404),
                (s * 0.068, 0.104, 1.365),
                (s * 0.060, 0.104, 1.322),
            ]
            for i in range(len(pts) - 1):
                b.seg(pts[i], pts[i + 1], 0.028, 0.011, spec.under_main, bone="Chest")
    return b


# --- 2. Cabelo base (1) ---
def build_hair_default(spec):
    b = SlotBuilder("hair_default", "Head")
    Mh = head_matrix(spec)
    rx, ryf, ryb = spec.head_rx, spec.head_ry_f, spec.head_ry_b
    if spec.gender == "male":
        # Cabelo curto tático bem moldado ao crânio (sem fenda na testa; coberto por chapéus)
        b.add(profile_asym(
            (0.038, rx + 0.005, ryf + 0.005, ryb + 0.006, 0.004),
            (0.068, rx + 0.005, ryf + 0.005, ryb + 0.006, 0.005),
            (0.098, rx * 0.89, ryf * 0.91, ryb * 0.95, 0.006),
            (0.123, rx * 0.56, ryf * 0.60, ryb * 0.66, 0.008),
        n=8), spec.hair, parent=Mh)
        # Nuca e laterais aparadas
        b.add(tbox(rx * 1.62, 0.042, rx * 1.90, 0.068, 0.112), spec.hair,
              loc=(0, ryb * 0.72, 0.010), parent=Mh)
        for s in (-1, 1):
            b.add(box(0.016, 0.052, 0.064), spec.hair,
                  loc=(s * (rx + 0.001), 0.010, 0.024), parent=Mh)
    else:
        # Cabelo feminino preso em rabo-de-cavalo elegante (coroa compacta sob boné/chapéu + cauda atrás)
        b.add(profile_asym(
            (0.038, rx + 0.005, ryf + 0.005, ryb + 0.006, 0.004),
            (0.066, rx + 0.005, ryf + 0.005, ryb + 0.006, 0.005),
            (0.094, rx * 0.91, ryf * 0.92, ryb * 0.96, 0.006),
            (0.118, rx * 0.58, ryf * 0.62, ryb * 0.68, 0.008),
        n=8), spec.hair, parent=Mh)
        # Laterais e nuca bem moldadas
        b.add(tbox(rx * 1.74, 0.048, rx * 1.94, 0.072, 0.118), spec.hair,
              loc=(0, ryb * 0.74, 0.006), parent=Mh)
        for s in (-1, 1):
            b.add(tbox(0.018, 0.064, 0.022, 0.074, 0.088), spec.hair,
                  loc=(s * (rx + 0.002), 0.010, 0.012), rot=(0, 0, s * -5), parent=Mh)
        # Elástico e rabo-de-cavalo estilizado saindo baixo na nuca (passa limpo sob boné/chapéu!)
        b.add(cyl(0.026, 0.026, 0.018, 8), "charcoal_dark",
              loc=(0, ryb + 0.018, -0.006), rot=(78, 0, 0), parent=Mh)
        tail_pts = [
            (0, ryb + 0.018, -0.006),
            (0, ryb + 0.052, -0.026),
            (0, ryb + 0.068, -0.074),
            (0, ryb + 0.058, -0.132),
            (0, ryb + 0.044, -0.172),
        ]
        widths = [(0.046, 0.042), (0.062, 0.054), (0.056, 0.048), (0.036, 0.032), (0.018, 0.016)]
        for i in range(len(tail_pts) - 1):
            b.seg(
                Mh @ Vector(tail_pts[i]),
                Mh @ Vector(tail_pts[i + 1]),
                widths[i][0], widths[i][1], spec.hair,
                w2=widths[i + 1][0], d2=widths[i + 1][1], bone="Head"
            )
    return b


# --- 3. Cabeça / Rosto (5) ---
def build_head_beanie(spec):
    b = SlotBuilder("head_beanie", "Head")
    Mh = head_matrix(spec)
    rx, ryf, ryb = spec.head_rx + 0.013, spec.head_ry_f + 0.013, spec.head_ry_b + 0.014
    # Dobra elástica da aba do gorro
    b.add(profile_asym(
        (0.042, rx + 0.005, ryf + 0.005, ryb + 0.005, 0.004),
        (0.080, rx + 0.004, ryf + 0.004, ryb + 0.004, 0.005),
    n=8), "brown", parent=Mh)
    # Copa de malha ligeiramente inclinada para trás
    b.add(profile_asym(
        (0.074, rx, ryf, ryb, 0.005),
        (0.126, rx * 0.88, ryf * 0.88, ryb * 0.92, 0.012),
        (0.156, rx * 0.56, ryf * 0.56, ryb * 0.62, 0.018),
        (0.168, rx * 0.24, ryf * 0.24, ryb * 0.28, 0.022),
    n=8), "brown_light", parent=Mh)
    return b


def build_head_cap(spec):
    b = SlotBuilder("head_cap", "Head")
    Mh = head_matrix(spec)
    rx, ryf, ryb = spec.head_rx + 0.014, spec.head_ry_f + 0.014, spec.head_ry_b + 0.015
    # Copa tática do boné
    b.add(profile_asym(
        (0.046, rx, ryf, ryb, 0.004),
        (0.106, rx * 0.92, ryf * 0.90, ryb * 0.94, 0.006),
        (0.140, rx * 0.62, ryf * 0.62, ryb * 0.66, 0.008),
        (0.146, rx * 0.25, ryf * 0.25, ryb * 0.25, 0.008),
    n=8), "olive_dark", parent=Mh)
    # Botão no topo e patch frontal velcro
    b.add(cyl(0.010, 0.010, 0.008, 6), "gunmetal", loc=(0, 0.008, 0.148), parent=Mh)
    b.add(box(0.056, 0.010, 0.030), "khaki", loc=(0, -ryf + 0.002, 0.088), rot=(12, 0, 0), parent=Mh)
    # Pala frontal curva (-Y)
    b.add(tbox(rx * 1.72, 0.085, rx * 1.48, 0.092, 0.014), "charcoal",
          loc=(0, -ryf - 0.040, 0.052), rot=(10, 0, 0), parent=Mh)
    b.add(tbox(rx * 1.48, 0.044, rx * 1.12, 0.042, 0.012), "charcoal",
          loc=(0, -ryf - 0.092, 0.042), rot=(16, 0, 0), parent=Mh)
    # Tira de ajuste traseira
    b.add(box(0.072, 0.014, 0.018), "charcoal_dark", loc=(0, ryb + 0.004, 0.052), parent=Mh)
    return b


def build_head_hat(spec):
    """Chapéu boonie / aba larga de sobrevivência."""
    b = SlotBuilder("head_hat", "Head")
    Mh = head_matrix(spec)
    rx, ryf, ryb = spec.head_rx + 0.014, spec.head_ry_f + 0.014, spec.head_ry_b + 0.015
    # Copa cilíndrica-afunilada do boonie
    b.add(profile_asym(
        (0.048, rx, ryf, ryb, 0.004),
        (0.118, rx * 0.90, ryf * 0.88, ryb * 0.92, 0.006),
        (0.146, rx * 0.78, ryf * 0.76, ryb * 0.80, 0.006),
    n=8), "khaki", parent=Mh)
    # Fita de camuflagem/ramos em torno da copa
    b.add(profile_asym(
        (0.068, rx + 0.003, ryf + 0.003, ryb + 0.003, 0.004),
        (0.092, rx * 0.97 + 0.003, ryf * 0.96 + 0.003, ryb * 0.97 + 0.003, 0.005),
    n=8), "olive_dark", parent=Mh)
    # Aba larga inclinada ligeiramente para baixo (limpa acima dos olhos e do rabo-de-cavalo)
    brim_r = rx + 0.072
    b.add(profile_asym(
        (0.048, rx * 0.98, ryf * 0.98, ryb * 0.98, 0.004),
        (0.058, rx + 0.005, ryf + 0.005, ryb + 0.005, 0.004),
        (0.036, brim_r, brim_r * 1.04, brim_r * 1.00, 0.002),
        (0.028, brim_r, brim_r * 1.04, brim_r * 1.00, 0.002),
    n=10), "khaki", parent=Mh)
    return b


def build_face_sunglasses(spec):
    b = SlotBuilder("face_sunglasses", "Head")
    Mh = head_matrix(spec)
    rx = spec.head_rx
    yf = -spec.head_ry_f - 0.017
    lens_x = 0.040 if spec.gender == "male" else 0.036
    lens_w = 0.052 if spec.gender == "male" else 0.046
    lens_h = 0.030 if spec.gender == "male" else 0.027
    # Armação superior e ponte nasal
    b.add(box(lens_x * 2 + lens_w + 0.012, 0.014, 0.009), "black", loc=(0, yf, 0.029), parent=Mh)
    b.add(box(0.022, 0.012, 0.010), "black", loc=(0, yf - 0.002, 0.022), parent=Mh)
    # Lentes escuras reflexivas + aros inferiores
    for s in (-1, 1):
        b.add(box(lens_w, 0.010, lens_h), "sunglass_lens",
              loc=(s * lens_x, yf - 0.002, 0.016), rot=(0, 0, s * -6), parent=Mh)
        b.add(box(lens_w + 0.006, 0.012, 0.006), "black",
              loc=(s * lens_x, yf, 0.016 - lens_h * 0.52), rot=(0, 0, s * -6), parent=Mh)
        # Hastes laterais até acima das orelhas (limpas fora do rosto e da máscara)
        tx = s * (rx + 0.011)
        b.seg(
            Mh @ Vector((s * (lens_x + lens_w * 0.50), yf + 0.004, 0.024)),
            Mh @ Vector((tx, 0.016, 0.022)),
            0.007, 0.009, "black", bone="Head"
        )
        b.seg(
            Mh @ Vector((tx, 0.016, 0.022)),
            Mh @ Vector((tx, 0.044, 0.004)),
            0.007, 0.008, "black", bone="Head"
        )
    return b


def build_face_mask(spec):
    """Passamontanha / máscara tática (folga +8 mm sobre cabeça; deixa fenda limpa nos olhos)."""
    b = SlotBuilder("face_mask", "Head")
    Mh = head_matrix(spec)
    rx, ryf, ryb = spec.head_rx + 0.008, spec.head_ry_f + 0.009, spec.head_ry_b + 0.008
    # Parte inferior: cobre nariz, boca, queixo e pescoço superior
    b.add(profile_asym(
        (spec.head_chin_z - 0.026, spec.neck_r1 + 0.012, spec.neck_r1 + 0.014, spec.neck_r1 + 0.012, -0.006),
        (spec.head_chin_z + 0.004, rx * 0.72, ryf * 0.88, ryb * 0.68, -0.020),
        (-0.045, rx * 0.94, ryf * 1.02, ryb * 0.86, -0.008),
        (-0.002, rx * 0.98, ryf * 1.03, ryb * 0.96, -0.004),
    n=8), "mask", parent=Mh)
    # Painel frontal reforçado sobre boca/nariz
    b.add(tbox(0.072, 0.016, 0.056, 0.014, 0.068), "charcoal",
          loc=(0, -ryf - 0.003, -0.036), rot=(-8, 0, 0), parent=Mh)
    # Parte traseira e lateral da balaclava (para abaixo da aba de chapéus/bonés)
    b.add(tbox(rx * 1.98, ryb * 0.92, rx * 1.96, ryb * 0.96, 0.078), "mask",
          loc=(0, ryb * 0.48, 0.026), parent=Mh)
    # Testa superior discreta (para logo abaixo da copa do gorro/chapéu)
    b.add(profile_asym(
        (0.036, rx, ryf * 0.99, ryb, 0.003),
        (0.068, rx * 0.98, ryf * 0.96, ryb * 0.98, 0.004),
    n=8), "mask", parent=Mh)
    return b


# --- 4. Tronco (3) ---
def _chest_with_bust(spec, drx, dry_f, dry_b):
    """Retorna estações do tronco com folga que engloba também o busto feminino."""
    rows = offset_rows(spec.chest_rows, drx, dry_f, dry_b)
    if spec.bust:
        _, by, _, _, bry, _ = spec.bust
        min_front_needed = abs(by) + bry + dry_f
        adjusted = []
        for idx, (z, rx, ry_f, ry_b, y0) in enumerate(rows):
            if idx in (1, 2):
                need = min_front_needed * (0.98 if idx == 1 else 0.92) + y0
                ry_f = max(ry_f, need)
            adjusted.append((z, rx, ry_f, ry_b, y0))
        return adjusted
    return rows


def build_top_tshirt(spec):
    """T-shirt manga curta gasta em cinzento-oliva (+11 mm sobre o corpo)."""
    b = SlotBuilder("top_tshirt", "Spine")
    d = 0.011
    spine_r = offset_rows(spec.spine_rows, d, d, d, dz_first=-0.026, dz_last=0.006)
    # Folga ligeira na bainha inferior para cobrir o cós das calças mesmo em rotação
    z0, rx0, ryf0, ryb0, y0 = spine_r[0]
    spine_r[0] = (z0, rx0 + 0.006, ryf0 + 0.006, ryb0 + 0.006, y0)
    chest_r = _chest_with_bust(spec, d, d, d)
    b.add(profile_asym(*spine_r, n=8), "olive", bone="Spine")
    b.add(profile_asym(*chest_r, n=8), "olive", bone="Chest")
    # Bainha inferior e gola redonda contrastante
    z0 = spine_r[0][0]
    b.add(profile_asym(
        (z0 - 0.004, spine_r[0][1] + 0.002, spine_r[0][2] + 0.002, spine_r[0][3] + 0.002, spine_r[0][4]),
        (z0 + 0.022, spine_r[0][1] + 0.002, spine_r[0][2] + 0.002, spine_r[0][3] + 0.002, spine_r[0][4]),
    n=8), "olive_dark", bone="Spine")
    b.add(cyl(spec.neck_r0 + 0.026, spec.neck_r0 + 0.020, 0.026, 8), "olive_dark",
          loc=(0, 0.0, spec.z_neck_base - 0.004), bone="Chest")
    # Mangas curtas em UpperArm.L/R (até meio do bíceps)
    for side, k in ((-1, "L"), (1, "R")):
        sh = Vector((side * spec.sh_pos[0], spec.sh_pos[1], spec.sh_pos[2]))
        el = Vector((side * spec.el_pos[0], spec.el_pos[1], spec.el_pos[2]))
        M_up, L_up = arm_frame(sh, el)
        ur = spec.upper_arm_r
        s_radii = (ur[0] + 0.011, ur[1] + 0.012, ur[1] * 0.94 + 0.012)
        s_heights = (-0.052, 0.036, L_up * 0.56)
        b.add(limb_tube(s_radii, s_heights, n=6), "olive", parent=M_up, bone="UpperArm." + k)
        # Bainha da manga curta
        b.add(limb_tube((s_radii[-1] + 0.002, s_radii[-1] + 0.002), (L_up * 0.50, L_up * 0.58), n=6),
              "olive_dark", parent=M_up, bone="UpperArm." + k)
    return b


def build_top_jacket(spec):
    """Casaco tático militar manga comprida com gola, bolsos de peito e fecho (+14 mm)."""
    b = SlotBuilder("top_jacket", "Spine")
    d = 0.014
    spine_r = offset_rows(spec.spine_rows, d, d + 0.002, d, dz_first=-0.032, dz_last=0.008)
    z0, rx0, ryf0, ryb0, y0 = spine_r[0]
    spine_r[0] = (z0, rx0 + 0.005, ryf0 + 0.005, ryb0 + 0.005, y0)
    chest_r = _chest_with_bust(spec, d, d + 0.002, d)
    b.add(profile_asym(*spine_r, n=8), "olive", bone="Spine")
    b.add(profile_asym(*chest_r, n=8), "olive", bone="Chest")

    # Bainha inferior do casaco
    z0 = spine_r[0][0]
    b.add(profile_asym(
        (z0 - 0.004, spine_r[0][1] + 0.003, spine_r[0][2] + 0.003, spine_r[0][3] + 0.003, spine_r[0][4]),
        (z0 + 0.026, spine_r[0][1] + 0.003, spine_r[0][2] + 0.003, spine_r[0][3] + 0.003, spine_r[0][4]),
    n=8), "olive_dark", bone="Spine")

    # Carcela e fecho metálico frontal
    yf_chest = chest_r[2][4] - chest_r[2][2]
    yf_spine = spine_r[1][4] - spine_r[1][2]
    z_mid_c = (chest_r[1][0] + chest_r[3][0]) * 0.5
    b.add(box(0.034, 0.012, chest_r[3][0] - chest_r[1][0] + 0.04), "olive_dark",
          loc=(0, yf_chest - 0.003, z_mid_c), bone="Chest")
    b.add(box(0.012, 0.014, chest_r[3][0] - chest_r[1][0] + 0.04), "gunmetal",
          loc=(0, yf_chest - 0.005, z_mid_c), bone="Chest")
    b.add(box(0.034, 0.012, spine_r[-1][0] - spine_r[0][0] - 0.02), "olive_dark",
          loc=(0, yf_spine - 0.003, (spine_r[0][0] + spine_r[-1][0]) * 0.5), bone="Spine")

    # 2 bolsos de peito com abas castanhas e botões de latão
    px = chest_r[2][1] * 0.44
    pz = chest_r[1][0] + (chest_r[2][0] - chest_r[1][0]) * 0.55
    for s in (-1, 1):
        b.add(box(0.082, 0.016, 0.090), "olive_dark", loc=(s * px, yf_chest - 0.006, pz), bone="Chest")
        b.add(box(0.086, 0.020, 0.026), "brown", loc=(s * px, yf_chest - 0.008, pz + 0.036), bone="Chest")
        b.add(cyl(0.006, 0.006, 0.010, 6), "brass", loc=(s * px, yf_chest - 0.018, pz + 0.032),
              rot=(90, 0, 0), bone="Chest")

    # Gola dobrada e reforços acolchoados nos ombros
    b.add(tbox(spec.neck_r0 * 3.1, spec.neck_r0 * 2.9, spec.neck_r0 * 3.5, spec.neck_r0 * 3.1, 0.068),
          "olive_dark", loc=(0, 0.004, spec.z_neck_base + 0.014), bone="Chest")
    for s in (-1, 1):
        b.add(box(0.092, 0.112, 0.022), "brown",
              loc=(s * (chest_r[2][1] * 0.68), 0.004, chest_r[3][0] + 0.012),
              rot=(0, s * 14, 0), bone="Chest")

    # Mangas compridas (UpperArm + Forearm) com punhos e reforços de cotovelo
    for side, k in ((-1, "L"), (1, "R")):
        sh = Vector((side * spec.sh_pos[0], spec.sh_pos[1], spec.sh_pos[2]))
        el = Vector((side * spec.el_pos[0], spec.el_pos[1], spec.el_pos[2]))
        ha = Vector((side * spec.ha_pos[0], spec.ha_pos[1], spec.ha_pos[2]))

        M_up, L_up = arm_frame(sh, el)
        ur = spec.upper_arm_r
        b.add(limb_tube([r + 0.014 for r in ur], (-0.056, 0.035, L_up - 0.012, L_up + 0.034), n=6),
              "olive", parent=M_up, bone="UpperArm." + k)

        M_fo, L_fo = arm_frame(el, ha)
        fr = spec.forearm_r
        b.add(limb_tube([r + 0.014 for r in fr], (-0.038, 0.032, L_fo - 0.018, L_fo + 0.006), n=6),
              "olive", parent=M_fo, bone="Forearm." + k)
        # Punho reforçado
        b.add(limb_tube((fr[2] + 0.017, fr[2] + 0.016), (L_fo - 0.044, L_fo - 0.006), n=6),
              "brown", parent=M_fo, bone="Forearm." + k)
        # Cotoveleira de tecido escuro
        b.add(box(fr[1] * 1.4, 0.022, 0.068), "olive_dark",
              loc=(0, fr[1] + 0.014, 0.025), parent=M_fo, bone="Forearm." + k)
    return b


def build_top_coat(spec):
    """Sobretudo survival comprido estilo o survivor clássico com cachecol verde musgo (+16 mm)."""
    b = SlotBuilder("top_coat", "Spine")
    d = 0.016
    spine_r = offset_rows(spec.spine_rows, d, d + 0.002, d, dz_first=-0.020, dz_last=0.008)
    chest_r = _chest_with_bust(spec, d, d + 0.002, d)
    b.add(profile_asym(*spine_r, n=8), "charcoal", bone="Spine")
    b.add(profile_asym(*chest_r, n=8), "charcoal", bone="Chest")

    yf_c = chest_r[2][4] - chest_r[2][2]
    # Camisa interior visível na abertura frontal + lapelas abertas
    b.add(box(0.072, 0.014, chest_r[3][0] - spine_r[0][0] - 0.02), "dark",
          loc=(0, yf_c - 0.002, (chest_r[3][0] + spine_r[0][0]) * 0.5), bone="Chest")
    for s in (-1, 1):
        b.add(box(0.072, 0.016, chest_r[3][0] - chest_r[0][0] + 0.04), "charcoal",
              loc=(s * 0.088, yf_c - 0.006, (chest_r[3][0] + chest_r[0][0]) * 0.5), bone="Chest")
        b.add(box(0.056, 0.018, 0.145), "charcoal_dark",
              loc=(s * 0.078, yf_c - 0.012, chest_r[3][0] - 0.075),
              rot=(0, s * -10, 0), bone="Chest")

    # Gola alta, capuz caído atrás e cachecol verde musgo característico
    b.add(tbox(spec.neck_r0 * 3.5, spec.neck_r0 * 3.3, spec.neck_r0 * 4.0, spec.neck_r0 * 3.5, 0.076),
          "charcoal", loc=(0, 0.004, spec.z_neck_base + 0.014), bone="Chest")
    b.add(box(spec.neck_r0 * 3.2, spec.neck_r0 * 3.0, 0.062), "moss",
          loc=(0, -0.004, spec.z_neck_base + 0.022), bone="Chest")
    b.add(box(0.072, 0.024, 0.245), "moss",
          loc=(-0.068, yf_c - 0.015, chest_r[2][0] - 0.045), rot=(0, 4, 0), bone="Chest")
    b.add(tbox(chest_r[2][1] * 1.15, 0.065, chest_r[2][1] * 0.92, 0.055, 0.125), "charcoal_dark",
          loc=(0, chest_r[3][4] + chest_r[3][3] + 0.020, chest_r[3][0] - 0.018), bone="Chest")

    # Abas compridas do sobretudo até perto do joelho (traseira em Hips, laterais em Thigh.L/R para andar sem rasgar!)
    hip_rx = hips_max_rx(spec) + 0.026
    hip_yb = hips_back_y(spec) + 0.028
    coat_len = spec.z_hip - spec.z_knee - 0.04
    coat_z = spec.z_hip - coat_len * 0.50
    b.add(tbox(hip_rx * 2.02, 0.036, hip_rx * 1.88, 0.034, coat_len), "charcoal",
          loc=(0, hip_yb + 0.012, coat_z), rot=(5, 0, 0), bone="Hips")
    # Faixa superior da cintura do sobretudo em Hips
    hip_c = offset_rows(spec.hips_rows[1:3], 0.018, 0.016, 0.018)
    b.add(profile_asym(*hip_c, n=8), "charcoal", bone="Hips")
    # Abas laterais-frontais em Thigh.L/R (acompanham a passada das coxas com caimento ajustado!)
    for side, k in ((-1, "L"), (1, "R")):
        x = side * spec.leg_x
        tx = x + side * (spec.thigh_rows[2][1] + 0.024)
        b.add(tbox(0.024, 0.175, 0.028, 0.190, coat_len), "charcoal",
              loc=(tx, 0.008, coat_z), rot=(0, side * -3, 0), bone="Thigh." + k)

    # Mangas compridas do sobretudo
    for side, k in ((-1, "L"), (1, "R")):
        sh = Vector((side * spec.sh_pos[0], spec.sh_pos[1], spec.sh_pos[2]))
        el = Vector((side * spec.el_pos[0], spec.el_pos[1], spec.el_pos[2]))
        ha = Vector((side * spec.ha_pos[0], spec.ha_pos[1], spec.ha_pos[2]))

        M_up, L_up = arm_frame(sh, el)
        ur = spec.upper_arm_r
        b.add(limb_tube([r + 0.016 for r in ur], (-0.058, 0.035, L_up - 0.012, L_up + 0.036), n=6),
              "charcoal", parent=M_up, bone="UpperArm." + k)

        M_fo, L_fo = arm_frame(el, ha)
        fr = spec.forearm_r
        b.add(limb_tube([r + 0.016 for r in fr], (-0.040, 0.032, L_fo - 0.016, L_fo + 0.008), n=6),
              "charcoal", parent=M_fo, bone="Forearm." + k)
        b.add(limb_tube((fr[2] + 0.019, fr[2] + 0.018), (L_fo - 0.042, L_fo - 0.004), n=6),
              "charcoal_dark", parent=M_fo, bone="Forearm." + k)
    return b


# --- 5. Colete / Rig (2) — limpo acima de top_jacket (+14) e top_coat (+16) ---
def build_vest_rig(spec):
    """Chest rig tático leve com arnês em H e 4 bolsas frontais (+25 mm sobre corpo base)."""
    b = SlotBuilder("vest_rig", "Chest")
    rx = chest_max_rx(spec) + 0.024
    yf = chest_front_y(spec) - 0.025
    yb = chest_back_y(spec) + 0.024
    z_mid = spec.z_chest + 0.065
    z_sh = spec.chest_rows[3][0] + 0.032

    # Painel frontal do chest rig (em Chest)
    pw = rx * 1.56
    b.add(box(pw, 0.020, 0.145), "khaki", loc=(0, yf - 0.006, z_mid), bone="Chest")

    # 4 bolsas de carregador frontais
    pouch_w = pw * 0.215
    spacing = pw * 0.24
    for idx in (-1.5, -0.5, 0.5, 1.5):
        px = idx * spacing
        b.add(tbox(pouch_w, 0.036, pouch_w * 0.94, 0.032, 0.125), "olive",
              loc=(px, yf - 0.028, z_mid - 0.004), bone="Chest")
        b.add(box(pouch_w + 0.004, 0.040, 0.022), "olive_dark",
              loc=(px, yf - 0.028, z_mid + 0.046), bone="Chest")
        b.add(box(pouch_w * 0.72, 0.020, 0.026), "gunmetal",
              loc=(px, yf - 0.026, z_mid + 0.068), bone="Chest")

    # Rádio tático à direita + bolsa utilitária à esquerda
    b.add(tbox(0.038, 0.064, 0.034, 0.060, 0.115), "olive_dark",
          loc=(rx + 0.008, yf * 0.35, z_mid + 0.008), bone="Chest")
    b.add(cyl(0.005, 0.003, 0.120, 6), "black",
          loc=(rx + 0.012, yf * 0.35, z_mid + 0.120), bone="Chest")
    b.add(tbox(0.034, 0.062, 0.030, 0.058, 0.105), "moss_dark",
          loc=(-rx - 0.006, yf * 0.35, z_mid), bone="Chest")

    # Alças em H sobre os ombros + travessa traseira + fivelas frontais
    sx = rx * 0.50
    for s in (-1, 1):
        ox = s * sx
        b.seg((ox, yf - 0.004, z_mid + 0.068), (ox, yf + 0.004, z_sh - 0.028), 0.038, 0.012, "olive_dark", bone="Chest")
        b.seg((ox, yf + 0.004, z_sh - 0.028), (ox, 0.002, z_sh + 0.014), 0.038, 0.014, "olive_dark", bone="Chest")
        b.seg((ox, 0.002, z_sh + 0.014), (ox, yb + 0.006, z_sh - 0.030), 0.038, 0.014, "olive_dark", bone="Chest")
        b.seg((ox, yb + 0.006, z_sh - 0.030), (ox, yb + 0.008, z_mid - 0.035), 0.036, 0.012, "olive_dark", bone="Chest")
        # Fivela rápida frontal
        b.add(box(0.038, 0.016, 0.030), "black", loc=(ox, yf - 0.008, z_mid + 0.095), bone="Chest")
        b.add(box(0.022, 0.020, 0.010), "gunmetal", loc=(ox, yf - 0.010, z_mid + 0.095), bone="Chest")
    b.add(box(sx * 2.15, 0.014, 0.036), "olive", loc=(0, yb + 0.008, z_mid + 0.088), bone="Chest")

    # Faixa lombar/lateral ligada a Spine para acompanhar flexão do tronco
    s_rx = spec.spine_rows[2][1] + 0.024
    s_yb = spec.spine_rows[2][4] + spec.spine_rows[2][3] + 0.024
    s_z = spec.z_chest - 0.022
    b.add(box(s_rx * 1.92, 0.018, 0.044), "olive_dark", loc=(0, s_yb + 0.004, s_z), bone="Spine")
    for s in (-1, 1):
        b.seg((s * (s_rx + 0.002), yf + 0.012, s_z), (s * (s_rx + 0.002), s_yb + 0.004, s_z),
              0.016, 0.042, "brown", bone="Spine")
    return b


def build_vest_armor(spec):
    """Colete balístico plate carrier com placas chanfradas e 3 bolsas MOLLE (+26 mm)."""
    b = SlotBuilder("vest_armor", "Chest")
    rx = chest_max_rx(spec) + 0.026
    yf = chest_front_y(spec) - 0.026
    yb = chest_back_y(spec) + 0.026
    z_top = spec.chest_rows[3][0] + 0.004
    z_bot = spec.z_chest - 0.045
    z_mid = (z_top + z_bot) * 0.5
    h_plate = z_top - z_bot
    w_plate = rx * 1.38

    # Placa balística frontal chanfrada (SAPI)
    b.add(tbox(w_plate, 0.028, w_plate * 0.80, 0.026, h_plate), "charcoal",
          loc=(0, yf - 0.008, z_mid), bone="Chest")
    # Painel de velcro superior frontal
    b.add(box(w_plate * 0.66, 0.010, 0.052), "charcoal_dark",
          loc=(0, yf - 0.024, z_top - 0.048), bone="Chest")
    # 3 bolsas MOLLE frontais
    pw = w_plate * 0.29
    for s in (-1, 0, 1):
        px = s * (pw + 0.010)
        b.add(tbox(pw, 0.040, pw * 0.94, 0.036, 0.125), "dark",
              loc=(px, yf - 0.034, z_bot + 0.070), bone="Chest")
        b.add(box(pw + 0.004, 0.044, 0.024), "olive_dark",
              loc=(px, yf - 0.034, z_bot + 0.124), bone="Chest")
        b.add(box(0.014, 0.010, 0.052), "khaki",
              loc=(px, yf - 0.055, z_bot + 0.095), bone="Chest")

    # Placa balística traseira chanfrada + pega de evacuação + tiras MOLLE
    b.add(tbox(w_plate, 0.026, w_plate * 0.82, 0.024, h_plate), "charcoal",
          loc=(0, yb + 0.008, z_mid), bone="Chest")
    b.add(box(0.095, 0.018, 0.020), "black", loc=(0, yb + 0.024, z_top - 0.022), bone="Chest")
    for mz in (z_bot + 0.055, z_bot + 0.105, z_bot + 0.155):
        b.add(box(w_plate * 0.82, 0.008, 0.016), "olive_dark", loc=(0, yb + 0.022, mz), bone="Chest")

    # Ombreiras acolchoadas espessas
    sx = w_plate * 0.34
    z_sh = spec.chest_rows[3][0] + 0.034
    for s in (-1, 1):
        ox = s * sx
        b.seg((ox, yf - 0.004, z_top - 0.015), (ox, 0.002, z_sh + 0.016), 0.056, 0.022, "dark", bone="Chest")
        b.seg((ox, 0.002, z_sh + 0.016), (ox, yb + 0.006, z_top - 0.015), 0.056, 0.022, "dark", bone="Chest")

    # Cummerbund lateral ligado a Spine (envolve os flancos sem clipping no casaco)
    s_rx = spec.spine_rows[2][1] + 0.026
    s_z = z_bot + 0.048
    for s in (-1, 1):
        b.add(box(0.024, abs(yf) + yb + 0.004, 0.092), "olive_dark",
              loc=(s * (s_rx + 0.004), (yf + yb) * 0.5, s_z), bone="Spine")
        b.add(box(0.028, 0.088, 0.018), "charcoal_dark",
              loc=(s * (s_rx + 0.006), (yf + yb) * 0.5, s_z), bone="Spine")
    return b


# --- 6. Cintura (3) ---
def build_waist_belt(spec):
    """Cinto tático de couro/nylon com fivela de latão em Hips (+22 mm sobre corpo base)."""
    b = SlotBuilder("waist_belt", "Hips")
    z_w = spec.hips_rows[2][0] - 0.008
    rx = spec.hips_rows[2][1] + 0.022
    ry_f = spec.hips_rows[2][2] + 0.022
    ry_b = spec.hips_rows[2][3] + 0.022
    y0 = spec.hips_rows[2][4]
    b.add(profile_asym(
        (z_w - 0.024, rx, ry_f, ry_b, y0),
        (z_w + 0.024, rx, ry_f, ry_b, y0),
    n=8), "brown_light", bone="Hips")
    # Fivela de latão à frente (-Y)
    yf = y0 - ry_f
    b.add(box(0.056, 0.018, 0.054), "brass", loc=(0, yf - 0.006, z_w), bone="Hips")
    b.add(box(0.032, 0.022, 0.028), "brown", loc=(0, yf - 0.008, z_w), bone="Hips")
    # 4 presilhas escuras
    for sx in (-0.095, 0.095):
        b.add(box(0.016, 0.014, 0.056), "brown", loc=(sx, yf - 0.002, z_w), bone="Hips")
        b.add(box(0.016, 0.014, 0.056), "brown", loc=(sx, y0 + ry_b + 0.002, z_w), bone="Hips")
    return b


def build_waist_pouch(spec):
    """Pouch tática presa na anca direita/traseira (em Hips, fora do cinto e do coldre)."""
    b = SlotBuilder("waist_pouch", "Hips")
    z_w = spec.hips_rows[2][0] - 0.038
    rx = spec.hips_rows[2][1] + 0.026
    ry_b = spec.hips_rows[2][3] + 0.026
    # Montada na anca direita-traseira (+X, +Y), rodada ~40° para acompanhar o contorno da anca
    Mp = (Matrix.Translation((rx * 0.88, ry_b * 0.78, z_w))
          @ Matrix.Rotation(math.radians(-42), 4, "Z"))
    # Corpo principal da pouch
    b.add(tbox(0.118, 0.068, 0.110, 0.062, 0.125), "khaki", loc=(0, 0.034, 0), parent=Mp, bone="Hips")
    # Tampa/aba superior + fivela de latão
    b.add(box(0.122, 0.072, 0.028), "moss_dark", loc=(0, 0.034, 0.056), parent=Mp, bone="Hips")
    b.add(box(0.022, 0.014, 0.062), "brown", loc=(0, 0.070, 0.024), parent=Mp, bone="Hips")
    b.add(box(0.028, 0.018, 0.024), "brass", loc=(0, 0.072, 0.002), parent=Mp, bone="Hips")
    # Presilha MOLLE encostada ao cinto
    b.add(box(0.048, 0.022, 0.068), "olive_dark", loc=(0, -0.006, 0.024), parent=Mp, bone="Hips")
    return b


def build_waist_holster(spec):
    """Coldre tático lateral na coxa/anca direita (presa ao cinto + cinta na coxa direita)."""
    b = SlotBuilder("waist_holster", "Hips")
    x_hip = spec.hips_rows[1][1] + 0.026
    z_belt = spec.hips_rows[2][0] - 0.008
    # Presilha superior no cinto (em Hips)
    b.add(box(0.022, 0.044, 0.064), "charcoal_dark", loc=(x_hip + 0.002, -0.016, z_belt), bone="Hips")

    # Coldre moldado + cinta envolvente na coxa superior direita (em Thigh.R para articular sem clipping!)
    b.bone("Thigh.R")
    tx = spec.leg_x
    z_hol = spec.z_hip - 0.145
    # Raio da coxa com calças táticas (+14 mm) + folga da cinta (+4 mm)
    tr_x = spec.thigh_rows[2][1] + 0.019
    tr_yf = spec.thigh_rows[2][2] + 0.019
    tr_yb = spec.thigh_rows[2][3] + 0.019
    # Cinta elástica à volta da coxa direita
    b.add(profile_asym(
        (z_hol - 0.026, tr_x, tr_yf, tr_yb, 0.000),
        (z_hol + 0.026, tr_x, tr_yf, tr_yb, 0.000),
    n=6), "black", loc=(tx, 0, 0), bone="Thigh.R")
    # Tira vertical de ligação à anca
    hx = tx + tr_x + 0.008
    b.add(box(0.016, 0.036, 0.135), "black", loc=(hx, -0.012, z_hol + 0.072), bone="Thigh.R")
    # Corpo moldado do coldre + aba de retenção + botão metálico
    b.add(tbox(0.038, 0.074, 0.048, 0.092, 0.155), "charcoal_dark",
          loc=(hx + 0.018, -0.014, z_hol - 0.006), rot=(8, 0, 0), bone="Thigh.R")
    b.add(box(0.042, 0.026, 0.044), "brown",
          loc=(hx + 0.018, -0.028, z_hol + 0.068), rot=(8, 0, 0), bone="Thigh.R")
    b.add(cyl(0.007, 0.007, 0.010, 6), "gunmetal",
          loc=(hx + 0.040, -0.016, z_hol + 0.056), rot=(0, 90, 0), bone="Thigh.R")
    return b


# --- 7. Pernas (2) ---
def build_pants_jeans(spec):
    """Calças de ganga azul-escuro gastas (+12 mm sobre o corpo base)."""
    b = SlotBuilder("pants_jeans", "Hips")
    d = 0.012
    # Pelve / cós em Hips
    hip_r = offset_rows(spec.hips_rows, d, d, d, dz_first=-0.010, dz_last=0.008)
    b.add(profile_asym(*hip_r, n=8), "blue_dark", bone="Hips")
    # Cós reforçado + botão de latão + costura frontal
    z_top = hip_r[-1][0]
    b.add(profile_asym(
        (z_top - 0.030, hip_r[-1][1] + 0.002, hip_r[-1][2] + 0.002, hip_r[-1][3] + 0.002, hip_r[-1][4]),
        (z_top + 0.004, hip_r[-1][1] + 0.002, hip_r[-1][2] + 0.002, hip_r[-1][3] + 0.002, hip_r[-1][4]),
    n=8), "denim_seam", bone="Hips")
    yf_h = hip_r[-1][4] - hip_r[-1][2]
    b.add(cyl(0.009, 0.009, 0.008, 6), "brass", loc=(0, yf_h - 0.005, z_top - 0.012), rot=(90, 0, 0), bone="Hips")
    # Bolsos traseiros em relevo discreto
    yb_h = hip_r[1][4] + hip_r[1][3]
    for s in (-1, 1):
        b.add(box(0.088, 0.008, 0.092), "denim_seam",
              loc=(s * (spec.leg_x * 0.85), yb_h + 0.002, spec.z_hip - 0.015), bone="Hips")

    # Coxas e canelas (encaixam limpas dentro de shoes_sneakers e shoes_boots)
    thigh_r = offset_rows(spec.thigh_rows, d, d, d, dz_first=-0.004, dz_last=0.006)
    shin_r = offset_rows(spec.shin_rows[1:], d, d, d, dz_first=-0.008, dz_last=0.006)
    for side, k in ((-1, "L"), (1, "R")):
        x = side * spec.leg_x
        b.add(profile_asym(*thigh_r, n=6), "blue_dark", loc=(x, 0, 0), bone="Thigh." + k)
        b.add(profile_asym(*shin_r, n=6), "blue_dark", loc=(x, 0, 0), bone="Shin." + k)
        # Bainha dobrada no fundo da perna
        b.add(profile_asym(
            (shin_r[0][0] - 0.002, shin_r[0][1] + 0.003, shin_r[0][2] + 0.003, shin_r[0][3] + 0.003, shin_r[0][4]),
            (shin_r[0][0] + 0.024, shin_r[0][1] + 0.003, shin_r[0][2] + 0.003, shin_r[0][3] + 0.003, shin_r[0][4]),
        n=6), "denim_seam", loc=(x, 0, 0), bone="Shin." + k)
    return b


def build_pants_police(spec):
    """Calças táticas cargo de polícia em carvão escuro com bolsos laterais e joelheiras (+13 mm)."""
    b = SlotBuilder("pants_police", "Hips")
    d = 0.013
    hip_r = offset_rows(spec.hips_rows, d, d, d, dz_first=-0.012, dz_last=0.010)
    b.add(profile_asym(*hip_r, n=8), "charcoal", bone="Hips")
    # Cós tático escuro com presilhas
    z_top = hip_r[-1][0]
    b.add(profile_asym(
        (z_top - 0.032, hip_r[-1][1] + 0.002, hip_r[-1][2] + 0.002, hip_r[-1][3] + 0.002, hip_r[-1][4]),
        (z_top + 0.004, hip_r[-1][1] + 0.002, hip_r[-1][2] + 0.002, hip_r[-1][3] + 0.002, hip_r[-1][4]),
    n=8), "charcoal_dark", bone="Hips")

    thigh_r = offset_rows(spec.thigh_rows, d, d, d, dz_first=-0.005, dz_last=0.006)
    shin_r = offset_rows(spec.shin_rows[1:], d, d, d, dz_first=-0.008, dz_last=0.006)
    # Posição dos bolsos cargo (meio-inferior da coxa, abaixo do coldre lateral!)
    z_cargo = spec.z_knee + (spec.z_hip - spec.z_knee) * 0.34
    cargo_rx = thigh_r[2][1]
    for side, k in ((-1, "L"), (1, "R")):
        x = side * spec.leg_x
        b.add(profile_asym(*thigh_r, n=6), "charcoal", loc=(x, 0, 0), bone="Thigh." + k)
        # Bolso cargo lateral saliente com aba e botões metálicos
        cx = x + side * (cargo_rx + 0.008)
        b.add(tbox(0.026, 0.106, 0.022, 0.100, 0.125), "charcoal_dark",
              loc=(cx, 0.004, z_cargo), bone="Thigh." + k)
        b.add(box(0.030, 0.110, 0.024), "dark",
              loc=(cx + side * 0.002, 0.004, z_cargo + 0.056), bone="Thigh." + k)
        for by in (-0.028, 0.034):
            b.add(cyl(0.005, 0.005, 0.008, 6), "gunmetal",
                  loc=(cx + side * 0.016, by, z_cargo + 0.056), rot=(0, 90, 0), bone="Thigh." + k)

        # Canela + joelheira tática moldada na frente do joelho
        b.add(profile_asym(*shin_r, n=6), "charcoal", loc=(x, 0, 0), bone="Shin." + k)
        knee_yf = -shin_r[3][2] - 0.006
        b.add(tbox(0.096, 0.028, 0.088, 0.024, 0.108), "dark",
              loc=(x, knee_yf, spec.z_knee - 0.008), bone="Shin." + k)
        for rz in (-0.028, 0.0, 0.028):
            b.add(box(0.078, 0.032, 0.012), "black",
                  loc=(x, knee_yf - 0.002, spec.z_knee - 0.008 + rz), bone="Shin." + k)
    return b


# --- 8. Pés (2) — sola em z = 0.000, cano envolve limpo fora de pants_* ---
def build_shoes_sneakers(spec):
    """Ténis gastos com sola clara em Shin.L/R (z = 0.000)."""
    b = SlotBuilder("shoes_sneakers", "Shin.L")
    rx = spec.foot_rx + 0.015
    toe = spec.foot_toe_y - 0.018
    heel = spec.foot_heel_y + 0.014
    ankle_r = spec.shin_rows[1][1] + 0.020  # limpa acima das calças (+13 mm)
    ankle_yf = spec.shin_rows[1][2] + 0.021
    ankle_yb = spec.shin_rows[1][3] + 0.020
    yc = (toe + heel) * 0.5
    foot_len = heel - toe

    for side, k in ((-1, "L"), (1, "R")):
        x = side * spec.leg_x
        b.bone("Shin." + k)
        # Sola clara assente exatamente em z = 0.000
        b.add(tbox(rx * 2.02, foot_len, rx * 1.98, foot_len * 0.98, 0.026), "dirty_white",
              loc=(x, yc, 0.013), bone="Shin." + k)
        # Biqueira de borracha clara
        b.add(tbox(rx * 1.88, 0.056, rx * 1.62, 0.044, 0.032), "offwhite",
              loc=(x, toe + 0.028, 0.036), bone="Shin." + k)
        # Parte superior em lona gasta
        b.add(tbox(rx * 1.94, foot_len * 0.88, rx * 1.54, foot_len * 0.62, 0.056, oy=0.024),
              "sneaker_canvas", loc=(x, yc + 0.012, 0.050), bone="Shin." + k)
        # Colarinho acolchoado do tornozelo (envolve a bainha das calças sem clipping)
        b.add(profile_asym(
            (0.062, ankle_r, ankle_yf + 0.010, ankle_yb, 0.000),
            (0.112, ankle_r + 0.002, ankle_yf + 0.002, ankle_yb + 0.002, 0.002),
        n=6), "charcoal", loc=(x, 0, 0), bone="Shin." + k)
        # Atacadores claros
        for ly, lz in ((-0.072, 0.054), (-0.052, 0.068), (-0.034, 0.082)):
            b.add(box(rx * 1.15, 0.012, 0.009), "offwhite", loc=(x, ly, lz), bone="Shin." + k)
    return b


def build_shoes_boots(spec):
    """Botas militares pretas de cano médio em Shin.L/R (z = 0.000; envolve pants_*)."""
    b = SlotBuilder("shoes_boots", "Shin.L")
    rx = spec.foot_rx + 0.017
    toe = spec.foot_toe_y - 0.020
    heel = spec.foot_heel_y + 0.016
    yc = (toe + heel) * 0.5
    foot_len = heel - toe
    z_top = 0.255 if spec.gender == "male" else 0.240
    r_lo = spec.shin_rows[1][1] + 0.021
    r_hi = spec.shin_rows[2][1] + 0.023

    for side, k in ((-1, "L"), (1, "R")):
        x = side * spec.leg_x
        b.bone("Shin." + k)
        # Sola tratorada preta assente exatamente em z = 0.000
        b.add(tbox(rx * 2.08, foot_len + 0.008, rx * 2.02, foot_len, 0.030), "black",
              loc=(x, yc, 0.015), bone="Shin." + k)
        # Biqueira e contraforte reforçados em couro preto
        b.add(tbox(rx * 1.98, foot_len * 0.94, rx * 1.60, foot_len * 0.64, 0.062, oy=0.024),
              "charcoal_dark", loc=(x, yc + 0.008, 0.058), bone="Shin." + k)
        b.add(tbox(rx * 1.92, 0.062, rx * 1.66, 0.048, 0.036), "black",
              loc=(x, toe + 0.030, 0.042), bone="Shin." + k)
        # Cano militar médio (envolve com folga de ~8 mm sobre pants_police)
        b.add(profile_asym(
            (0.072, r_lo, r_lo + 0.008, r_lo + 0.006, 0.002),
            (0.165, r_hi, r_hi + 0.006, r_hi + 0.008, 0.004),
            (z_top, r_hi + 0.004, r_hi + 0.006, r_hi + 0.008, 0.005),
        n=6), "charcoal_dark", loc=(x, 0, 0), bone="Shin." + k)
        # Colarinho superior + pala frontal com atacadores/ilhós metálicos
        b.add(profile_asym(
            (z_top - 0.024, r_hi + 0.007, r_hi + 0.009, r_hi + 0.010, 0.005),
            (z_top + 0.006, r_hi + 0.007, r_hi + 0.009, r_hi + 0.010, 0.005),
        n=6), "black", loc=(x, 0, 0), bone="Shin." + k)
        for lz in (0.115, 0.155, 0.195, 0.228):
            b.add(box(0.052, 0.012, 0.010), "black", loc=(x, -(r_hi + 0.006), lz), bone="Shin." + k)
            for s in (-1, 1):
                b.add(box(0.009, 0.010, 0.009), "gunmetal", loc=(x + s * 0.028, -(r_hi + 0.005), lz), bone="Shin." + k)
    return b


# --- 9. Costas / Mochilas (3) — folga limpa atrás de vest_armor (+48 mm sobre corpo base) ---
def _add_pack_straps(b, spec, pack_y_front, z_top, z_bot, mat="brown"):
    """Alças de mochila que contornam por fora dos ombros e laterais sem cortar peito nem colete."""
    rx = chest_max_rx(spec)
    sx_top = rx * 0.68
    sx_side = rx + 0.036
    yf_sh = chest_front_y(spec) - 0.034
    z_sh = spec.chest_rows[3][0] + 0.046
    for s in (-1, 1):
        # Topo das costas -> por cima do ombro -> contorno frontal-lateral limpo -> base da mochila
        p0 = (s * sx_top, pack_y_front + 0.006, z_top - 0.018)
        p1 = (s * sx_top, 0.020, z_sh + 0.016)
        p2 = (s * (sx_top + 0.016), yf_sh * 0.96, z_sh - 0.022)
        p3 = (s * sx_side, yf_sh * 0.68, spec.z_chest + 0.072)
        p4 = (s * sx_side, pack_y_front * 0.62, z_bot + 0.032)
        p5 = (s * sx_top, pack_y_front + 0.008, z_bot + 0.024)
        pts = (p0, p1, p2, p3, p4, p5)
        for i in range(len(pts) - 1):
            b.seg(pts[i], pts[i + 1], 0.032, 0.013, mat, bone="Chest")


def build_bag_small(spec):
    """Mala/mochila pequena compacta urbana em Chest."""
    b = SlotBuilder("bag_small", "Chest")
    yb = chest_back_y(spec) + 0.050  # limpa atrás de vest_armor!
    scale = 1.0 if spec.gender == "male" else 0.90
    w, d, h = 0.25 * scale, 0.115 * scale, 0.27 * scale
    zc = spec.z_chest + 0.060

    b.add(tbox(w, d, w * 0.92, d * 0.90, h), "brown", loc=(0, yb + d * 0.5, zc), bone="Chest")
    # Aba superior e frente (+Y na mochila)
    b.add(tbox(w * 1.02, d * 1.04, w * 0.90, d * 0.88, 0.038), "brown_light",
          loc=(0, yb + d * 0.5, zc + h * 0.50), bone="Chest")
    b.add(box(w * 0.94, 0.022, h * 0.56), "brown_light",
          loc=(0, yb + d + 0.006, zc + h * 0.12), rot=(-5, 0, 0), bone="Chest")
    # 2 correias e fivelas de latão
    for s in (-1, 1):
        b.add(box(0.022, 0.012, h * 0.68), "charcoal_dark",
              loc=(s * w * 0.26, yb + d + 0.014, zc + 0.004), bone="Chest")
        b.add(box(0.028, 0.018, 0.024), "brass",
              loc=(s * w * 0.26, yb + d + 0.018, zc - h * 0.12), bone="Chest")
    # Pega superior
    b.add(box(0.095, 0.016, 0.026), "charcoal_dark", loc=(0, yb + d * 0.45, zc + h * 0.58), bone="Chest")
    _add_pack_straps(b, spec, yb, zc + h * 0.44, zc - h * 0.42, mat="charcoal_dark")
    return b


def build_bag_medium(spec):
    """Mochila tática média verde-musgo em Chest."""
    b = SlotBuilder("bag_medium", "Chest")
    yb = chest_back_y(spec) + 0.050
    scale = 1.0 if spec.gender == "male" else 0.92
    w, d, h = 0.29 * scale, 0.150 * scale, 0.36 * scale
    zc = spec.z_chest + 0.055

    # Compartimento principal + base reforçada
    b.add(tbox(w, d, w * 0.92, d * 0.88, h), "moss", loc=(0, yb + d * 0.5, zc), bone="Chest")
    b.add(box(w * 1.02, d * 1.02, 0.040), "charcoal_dark", loc=(0, yb + d * 0.5, zc - h * 0.46), bone="Chest")
    # Tampa superior
    b.add(tbox(w * 0.96, d * 0.96, w * 0.86, d * 0.82, 0.052), "olive_dark",
          loc=(0, yb + d * 0.52, zc + h * 0.48), bone="Chest")
    # Bolso utilitário traseiro (+Y) com tiras MOLLE
    b.add(tbox(w * 0.78, 0.055, w * 0.72, 0.048, h * 0.46), "moss_dark",
          loc=(0, yb + d + 0.024, zc - h * 0.12), bone="Chest")
    for mz in (-0.035, 0.015, 0.065):
        b.add(box(w * 0.66, 0.010, 0.014), "olive_dark", loc=(0, yb + d + 0.052, zc - 0.04 + mz), bone="Chest")
    # Correias laterais e fivelas
    for s in (-1, 1):
        b.add(box(0.024, 0.016, h * 0.74), "brown",
              loc=(s * w * 0.26, yb + d + 0.046, zc + 0.020), bone="Chest")
        b.add(box(0.030, 0.020, 0.026), "brass",
              loc=(s * w * 0.26, yb + d + 0.050, zc + 0.045), bone="Chest")
        b.add(box(0.028, d * 0.62, 0.130), "olive_dark",
              loc=(s * (w * 0.52), yb + d * 0.50, zc - 0.040), bone="Chest")
    _add_pack_straps(b, spec, yb, zc + h * 0.44, zc - h * 0.40, mat="brown")
    return b


def build_bag_large(spec):
    """Mochilão militar grande com armação, colchonete no topo e cantil em Chest."""
    b = SlotBuilder("bag_large", "Chest")
    yb = chest_back_y(spec) + 0.052
    scale = 1.0 if spec.gender == "male" else 0.92
    w, d, h = 0.33 * scale, 0.195 * scale, 0.48 * scale
    zc = spec.z_chest + 0.068

    # Armação metálica externa encostada à face anterior do mochilão
    for s in (-1, 1):
        b.seg((s * w * 0.44, yb + 0.010, zc - h * 0.48),
              (s * w * 0.42, yb + 0.010, zc + h * 0.56), 0.018, 0.018, "gunmetal", bone="Chest")
    for fz in (zc - h * 0.46, zc, zc + h * 0.46):
        b.seg((-w * 0.44, yb + 0.010, fz), (w * 0.44, yb + 0.010, fz), 0.016, 0.016, "gunmetal", bone="Chest")

    # Base reforçada + compartimento principal alto
    b.add(tbox(w * 1.02, d * 1.02, w, d, 0.052), "charcoal_dark",
          loc=(0, yb + d * 0.52, zc - h * 0.45), bone="Chest")
    b.add(tbox(w, d, w * 0.90, d * 0.90, h), "olive",
          loc=(0, yb + d * 0.52, zc), bone="Chest")

    # Aba superior (storm flap)
    b.add(tbox(w * 0.98, d * 0.98, w * 0.86, d * 0.84, 0.078), "olive_dark",
          loc=(0, yb + d * 0.55, zc + h * 0.48), bone="Chest")

    # Bolsos traseiros (+Y): inferior grande + superior MOLLE
    b.add(tbox(w * 0.82, 0.072, w * 0.78, 0.064, h * 0.34), "moss_dark",
          loc=(0, yb + d + 0.032, zc - h * 0.24), bone="Chest")
    b.add(tbox(w * 0.74, 0.054, w * 0.70, 0.048, h * 0.32), "khaki",
          loc=(0, yb + d + 0.026, zc + h * 0.14), bone="Chest")
    for mz in (-0.040, 0.0, 0.040):
        b.add(box(w * 0.64, 0.008, 0.012), "olive_dark",
              loc=(0, yb + d + 0.054, zc + h * 0.14 + mz), bone="Chest")

    # Correias verticais e fivelas de latão
    for s in (-1, 1):
        b.add(box(0.026, 0.014, h * 0.78), "brown",
              loc=(s * w * 0.24, yb + d + 0.058, zc + 0.010), bone="Chest")
        b.add(box(0.034, 0.020, 0.028), "brass",
              loc=(s * w * 0.24, yb + d + 0.062, zc - 0.050), bone="Chest")
        b.add(box(0.034, 0.020, 0.026), "brass",
              loc=(s * w * 0.24, yb + d + 0.062, zc + 0.100), bone="Chest")

    # 2 bolsos laterais de expedição
    for s in (-1, 1):
        b.add(tbox(0.056, d * 0.68, 0.050, d * 0.62, h * 0.56), "khaki",
              loc=(s * (w * 0.54), yb + d * 0.52, zc - 0.050), bone="Chest")
        b.add(box(0.060, d * 0.70, 0.028), "olive_dark",
              loc=(s * (w * 0.54), yb + d * 0.52, zc + h * 0.23 - 0.050), bone="Chest")

    # Cantil metálico azul-esmalte preso no lado direito (+X)
    b.add(cyl(0.030, 0.030, 0.115, 8), "enamel_blue",
          loc=(w * 0.56, yb + d * 0.88, zc - 0.100), bone="Chest")
    b.add(cyl(0.012, 0.012, 0.024, 6), "steel",
          loc=(w * 0.56, yb + d * 0.88, zc - 0.034), bone="Chest")
    b.add(box(0.066, 0.018, 0.022), "brown",
          loc=(w * 0.56, yb + d * 0.88, zc - 0.110), bone="Chest")

    # Colchonete enrolado no topo do mochilão
    z_mat = zc + h * 0.62
    b.add(cyl(0.056, 0.056, w * 1.16, 10), "khaki",
          loc=(0, yb + d * 0.52, z_mat), rot=(0, 90, 0), bone="Chest")
    b.add(tube(0.044, 0.022, w * 1.18, 10), "brown_light",
          loc=(0, yb + d * 0.52, z_mat), rot=(0, 90, 0), bone="Chest")
    for s in (-1, 1):
        b.add(cyl(0.060, 0.060, 0.020, 10), "brown",
              loc=(s * w * 0.34, yb + d * 0.52, z_mat), rot=(0, 90, 0), bone="Chest")
        b.add(box(0.022, 0.018, 0.022), "brass",
              loc=(s * w * 0.34, yb + d * 0.52 + 0.054, z_mat), bone="Chest")

    _add_pack_straps(b, spec, yb, zc + h * 0.44, zc - h * 0.42, mat="brown")
    return b


SLOT_BUILDERS = {
    "body_head": build_body_head,
    "body_torso": build_body_torso,
    "body_arms": build_body_arms,
    "body_legs": build_body_legs,
    "underwear": build_underwear,
    "hair_default": build_hair_default,
    "head_beanie": build_head_beanie,
    "head_cap": build_head_cap,
    "head_hat": build_head_hat,
    "face_sunglasses": build_face_sunglasses,
    "face_mask": build_face_mask,
    "top_tshirt": build_top_tshirt,
    "top_jacket": build_top_jacket,
    "top_coat": build_top_coat,
    "vest_rig": build_vest_rig,
    "vest_armor": build_vest_armor,
    "waist_belt": build_waist_belt,
    "waist_pouch": build_waist_pouch,
    "waist_holster": build_waist_holster,
    "pants_jeans": build_pants_jeans,
    "pants_police": build_pants_police,
    "shoes_sneakers": build_shoes_sneakers,
    "shoes_boots": build_shoes_boots,
    "bag_small": build_bag_small,
    "bag_medium": build_bag_medium,
    "bag_large": build_bag_large,
}


# ---------------------------------------------------------------------------
# Animações (idênticas ao pipeline de rig.py: Idle 48f, Walk 20f, Attack 14f)
# ---------------------------------------------------------------------------
def sample_pose(gender, clip, t):
    """Ângulos relativos ao pai em graus, com flexão real de joelhos, cotovelos e peito."""
    walk = clip == "Walk"
    phase = math.tau * t
    sway = math.sin(phase)
    breath = sway if clip == "Idle" else 0.0
    wind = hit = 0.0
    if clip == "Attack":
        wind = math.sin(math.pi * t * 1.75) ** 2 if t < 4 / 7 else 0.0
        if t >= 0.5:
            hit = math.cos(math.pi * (t - 0.5)) ** 2
        else:
            hit = max(0.0, (t - 2 / 7) / (1.5 / 7)) ** 2

    twist = 7.0 * math.cos(phase) if walk else 0.0
    lean = 2.0
    bend = lean + 1.4 * breath - 9.0 * wind + 12.0 * hit
    turn = 24.0 * (wind - hit)
    hip_roll = (2.4 if gender == "female" else 2.0) if walk else 1.0
    pose = {
        "Hips": (0.0, hip_roll * sway, twist),
        "Spine": (bend * 0.45, 0.0, turn * 0.35),
        "Chest": (bend * 0.55, 1.0 * breath, turn * 0.65 - 2.0 * twist),
        "Head": (-bend * 0.65, -2.0 * breath, twist - turn * 0.60),
    }
    for side, k in ((-1, "L"), (1, "R")):
        p = (t + (0.5 if side < 0 else 0.0)) % 1.0
        swing = math.cos(math.tau * p) if walk else 0.0
        knee = 5.0 + 6.0 * hit
        if walk:
            knee += 43.0 * max(0.0, -math.sin(math.tau * p)) ** 2 + 9.0 * max(0.0, math.sin(math.tau * p)) ** 2
        pose["Thigh." + k] = (-19.0 * swing - knee * 0.53, -side * 2.0, 0.0)
        pose["Shin." + k] = (knee, 0.0, 0.0)

        upper, fore = ((-4.0, -19.0), (-17.0, -48.0))[int(side > 0)]
        upper += 17.0 * swing + 2.0 * breath
        fore -= 3.0 * breath + 9.0 * max(0.0, -swing)
        if side > 0:
            upper += 36.0 * wind - 86.0 * hit
            fore += -27.0 * wind + 45.0 * hit
        pose["UpperArm." + k] = (upper, 0.0, 0.0)
        pose["Forearm." + k] = (fore, 0.0, 0.0)
    return pose


def stash_action(arm_obj, action, start, end):
    ad = arm_obj.animation_data
    tr = ad.nla_tracks.new()
    tr.name = action.name
    tr.mute = True
    st = tr.strips.new(action.name, start, action)
    st.frame_end = end


def animate(arm_obj, spec, sole_verts):
    ad = arm_obj.animation_data_create()
    bones = arm_obj.pose.bones
    rest = {pb.name: pb.bone.matrix_local.to_quaternion() for pb in bones}
    for clip, length in (("Idle", 48), ("Walk", 20), ("Attack", 14)):
        action = bpy.data.actions.new(clip)
        ad.action = action
        for f in range(length + 1):
            pose = sample_pose(spec.gender, clip, f / length)
            for name, angles in pose.items():
                pb = bones[name]
                q = Euler(tuple(map(math.radians, angles))).to_quaternion()
                pb.rotation_quaternion = rest[name].inverted() @ q @ rest[name]
                pb.keyframe_insert("rotation_quaternion", frame=f)
            hips = bones["Hips"]
            hips.location = (0.0, 0.0, 0.0)
            bpy.context.view_layer.update()
            deform = {
                n: bones[n].matrix @ bones[n].bone.matrix_local.inverted()
                for n in ("Shin.L", "Shin.R")
            }
            floor = min((deform[n] @ v).z for n, v in sole_verts)
            hips.location = rest["Hips"].inverted() @ Vector((0.0, 0.0, -floor))
            hips.keyframe_insert("location", frame=f)
        stash_action(arm_obj, action, 0, length)
    ad.action = None


# ---------------------------------------------------------------------------
# Limpeza de cena, construção e exportação GLB
# ---------------------------------------------------------------------------
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions, bpy.data.materials):
        for d in list(coll):
            coll.remove(d)
    _local_mats.clear()


def export_modular_glb(arm_obj, mesh_objs, path):
    for pb in arm_obj.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for m in mesh_objs:
        m.hide_viewport = False
        m.hide_render = False
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    kw = dict(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=False,
        export_yup=True,
        export_materials="EXPORT",
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_skins=True,
        export_all_influences=False,
        export_def_bones=False,
        export_optimize_animation_size=False,
        export_cameras=False,
        export_lights=False,
    )
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError:
        kw.pop("export_all_influences", None)
        kw.pop("export_def_bones", None)
        bpy.ops.export_scene.gltf(**kw)


def build_modular_survivor(spec):
    clear_scene()
    bpy.context.scene.render.fps = FPS
    arm_obj = build_armature(spec)

    mesh_objs = []
    tris_by_slot = {}
    sole_verts = []

    for slot in SLOT_NAMES:
        builder = SLOT_BUILDERS[slot](spec)
        obj = builder.finish(arm_obj)
        mesh_objs.append(obj)
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        tris_by_slot[slot] = tris
        if slot in ("body_legs", "shoes_boots"):
            for x, y, z in builder.verts:
                if z < 0.005 and abs(x) < 0.30:
                    sole_verts.append(("Shin.R" if x > 0 else "Shin.L", Vector((x, y, z))))

    animate(arm_obj, spec, sole_verts)

    path = os.path.join(OUT, spec.model_name + ".glb")
    export_modular_glb(arm_obj, mesh_objs, path)

    base_tris = sum(tris_by_slot[s] for s in BASE_SLOTS)
    total_tris = sum(tris_by_slot.values())
    size = os.path.getsize(path)
    print(f"[modular] {spec.model_name:16s} slots={len(mesh_objs)} "
          f"base_tris={base_tris:4d} total_tris={total_tris:4d} "
          f"size={size:6d} B -> {path}")
    return {"base_tris": base_tris, "total_tris": total_tris, "slots": tris_by_slot, "size": size}


# ---------------------------------------------------------------------------
# Validação rigorosa (GLB JSON+BIN + reimport Blender)
# ---------------------------------------------------------------------------
COMPONENT_FMT = {
    5120: ("b", 1),
    5121: ("B", 1),
    5122: ("h", 2),
    5123: ("H", 2),
    5125: ("I", 4),
    5126: ("f", 4),
}
TYPE_COUNT = {
    "SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4,
    "MAT2": 4, "MAT3": 9, "MAT4": 16,
}


def parse_glb(path):
    with open(path, "rb") as f:
        magic = f.read(4)
        version, length = struct.unpack("<II", f.read(8))
        clen, _ = struct.unpack("<II", f.read(8))
        js = json.loads(f.read(clen))
        bin_data = b""
        if f.tell() < length:
            blen, btype = struct.unpack("<II", f.read(8))
            if btype == 0x004E4942:
                bin_data = f.read(blen)
    return magic, version, js, bin_data


def read_accessor(js, bin_data, acc_idx):
    acc = js["accessors"][acc_idx]
    bv = js["bufferViews"][acc["bufferView"]]
    fmt_char, comp_size = COMPONENT_FMT[acc["componentType"]]
    num_comp = TYPE_COUNT[acc["type"]]
    count = acc["count"]
    stride = bv.get("byteStride", comp_size * num_comp)
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    elem_fmt = "<" + fmt_char * num_comp
    out = []
    for i in range(count):
        vals = struct.unpack_from(elem_fmt, bin_data, offset + i * stride)
        out.append(vals[0] if num_comp == 1 else vals)
    return out


def validate_modular_glbs(names=("survivor_male", "survivor_female")):
    print("\n=== VALIDAÇÃO MODULAR (JSON + BIN + REIMPORT BLENDER) ===")
    all_ok = True
    expected_slots = set(SLOT_NAMES)

    for name in names:
        path = os.path.join(OUT, name + ".glb")
        errors = []
        if not os.path.exists(path):
            print(f"[FALHA] {name}: ficheiro não encontrado em {path}")
            all_ok = False
            continue

        magic, _, js, bin_data = parse_glb(path)
        if magic != b"glTF":
            errors.append("magic bytes inválidos")

        skins = js.get("skins", [])
        if len(skins) != 1:
            errors.append(f"skins={len(skins)} (esperado 1)")
        joints = [js["nodes"][j].get("name") for j in skins[0]["joints"]] if skins else []
        if len(joints) != 14 or set(joints) != BONES:
            errors.append(f"ossos inválidos ({len(joints)}): {sorted(joints)}")

        anims = sorted(a.get("name") for a in js.get("animations", []))
        if anims != ["Attack", "Idle", "Walk"]:
            errors.append(f"clips={anims} != ['Attack', 'Idle', 'Walk']")

        # Verificar movimento real em Walk + fecho de ciclo em Idle/Walk
        moving_bones = set()
        for clip in js.get("animations", []):
            cname = clip["name"]
            dur = {"Walk": 20, "Idle": 48, "Attack": 14}.get(cname, 0) / FPS
            for ch in clip["channels"]:
                tgt = ch["target"]
                samp = clip["samplers"][ch["sampler"]]
                times = read_accessor(js, bin_data, samp["input"])
                vals = read_accessor(js, bin_data, samp["output"])
                if abs(times[0]) > 1e-4 or abs(times[-1] - dur) > 1e-3:
                    errors.append(f"duração inválida em {cname}")
                    break
                if cname in ("Idle", "Walk") and any(abs(a - b_) > 1e-4 for a, b_ in zip(vals[0], vals[-1])):
                    errors.append(f"ciclo não fechado em {cname}")
                    break
                if cname == "Walk" and tgt["path"] == "rotation":
                    if any(abs(sum(a * b_ for a, b_ in zip(vals[0], q))) < 0.999 for q in vals):
                        moving_bones.add(js["nodes"][tgt["node"]]["name"])
        if not ({"Thigh.L", "Thigh.R", "Shin.L", "Shin.R", "UpperArm.L", "UpperArm.R", "Chest"} <= moving_bones):
            errors.append(f"ossos sem movimento em Walk: {sorted(moving_bones)}")

        # Verificar todos os 26 nós/malhas, pesos e bounding box
        mesh_nodes = {n.get("name"): n for n in js.get("nodes", []) if "mesh" in n}
        missing = sorted(expected_slots - set(mesh_nodes))
        extra = sorted(set(mesh_nodes) - expected_slots)
        if missing:
            errors.append(f"slots em falta: {missing}")
        if extra:
            errors.append(f"slots extra inesperados: {extra}")

        unbound = 0
        mn = [1e9, 1e9, 1e9]
        mx = [-1e9, -1e9, -1e9]
        base_mn_y, base_mx_y = 1e9, -1e9
        base_tris = 0
        total_tris = 0

        for sname, node in mesh_nodes.items():
            if node.get("skin") != 0:
                errors.append(f"{sname}: skin={node.get('skin')} (esperado 0)")
            m = js["meshes"][node["mesh"]]
            for prim in m.get("primitives", []):
                idx_acc = prim.get("indices")
                tris = js["accessors"][idx_acc]["count"] // 3 if idx_acc is not None else 0
                total_tris += tris
                if sname in BASE_SLOTS:
                    base_tris += tris
                attrs = prim.get("attributes", {})
                pos_acc = js["accessors"][attrs["POSITION"]]
                pmin = pos_acc.get("min")
                pmax = pos_acc.get("max")
                if pmin and pmax:
                    for i in range(3):
                        mn[i] = min(mn[i], pmin[i])
                        mx[i] = max(mx[i], pmax[i])
                    if sname in BASE_SLOTS:
                        base_mn_y = min(base_mn_y, pmin[1])
                        base_mx_y = max(base_mx_y, pmax[1])
                if "WEIGHTS_0" not in attrs:
                    unbound += pos_acc["count"]
                else:
                    for w in read_accessor(js, bin_data, attrs["WEIGHTS_0"]):
                        if sum(w) <= 1e-6:
                            unbound += 1

        if unbound > 0:
            errors.append(f"{unbound} vértices sem peso (WEIGHTS_0)")
        if abs(mn[1]) > 0.005:
            errors.append(f"minY global={mn[1]:+.4f} (esperado ~0)")
        if abs(base_mn_y) > 0.005:
            errors.append(f"minY base={base_mn_y:+.4f} (esperado ~0)")

        # Reimport no Blender para validar hierarquia de ossos e chão em todos os frames
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=path)
        arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
        meshes = {
            o.name: o for o in bpy.data.objects
            if o.type == "MESH" and (o.parent == arm or o.modifiers or o.vertex_groups)
        }
        if arm is None:
            errors.append("reimport: armature em falta")
        else:
            b_parents = {pb.name: pb.parent.name if pb.parent else None for pb in arm.pose.bones}
            if b_parents != PARENTS:
                errors.append(f"reimport: hierarquia de ossos diferente: {b_parents}")
            if set(meshes) != expected_slots:
                errors.append(f"reimport: malhas={len(meshes)} (esperado 26)")
            for mname, mobj in meshes.items():
                u = sum(1 for v in mobj.data.vertices if not any(g.weight > 0.0 for g in v.groups))
                if u > 0:
                    errors.append(f"reimport: {mname} tem {u} vértices sem peso")
            # Verificar chão no Walk (frame 0..20)
            sc = bpy.context.scene
            for tr in arm.animation_data.nla_tracks:
                tr.mute = True
            arm.animation_data.action = bpy.data.actions["Walk"]
            boots_obj = meshes["shoes_boots"]
            legs_obj = meshes["body_legs"]
            max_floor_err = 0.0
            for f in range(0, 21, 5):
                sc.frame_set(f)
                dg = bpy.context.evaluated_depsgraph_get()
                fl = min(
                    min(v.co.z for v in boots_obj.evaluated_get(dg).data.vertices),
                    min(v.co.z for v in legs_obj.evaluated_get(dg).data.vertices),
                )
                max_floor_err = max(max_floor_err, abs(fl))
            if max_floor_err > 0.012:
                errors.append(f"reimport Walk: desvio máximo do chão = {max_floor_err:.4f} m")

        status = "OK " if not errors else "BAD"
        if errors:
            all_ok = False
        print(f"[{status}] {name:16s} skins={len(skins)} joints={len(joints)} "
              f"slots={len(mesh_nodes)} clips={anims} "
              f"base_tris={base_tris} total_tris={total_tris} "
              f"minY={mn[1]:+.4f} baseH={base_mx_y - base_mn_y:.3f}m "
              f"unbound={unbound} size={os.path.getsize(path)}B")
        for e in errors:
            print(f"       -> ERRO: {e}")

    print("VALIDAÇÃO:", "TUDO OK" if all_ok else "FALHAS DETETADAS")
    return all_ok


# ---------------------------------------------------------------------------
# Renders Cycles comparativos obrigatórios
# ---------------------------------------------------------------------------
LOOKS = [
    ("Base (roupa interior)", BASE_SLOTS, "Idle", 1),
    (
        "Civil",
        BASE_SLOTS | {"top_tshirt", "pants_jeans", "shoes_sneakers", "bag_small", "head_cap"},
        "Idle",
        1,
    ),
    (
        "Polícia / Sobrevivente",
        BASE_SLOTS | {
            "top_jacket", "pants_police", "shoes_boots",
            "waist_belt", "waist_pouch", "vest_rig",
            "bag_medium", "head_beanie", "face_sunglasses",
        },
        "Idle",
        1,
    ),
    (
        "Tático Completo (Walk)",
        BASE_SLOTS | {
            "top_jacket", "vest_armor", "pants_police", "shoes_boots",
            "waist_pouch", "bag_large", "head_hat", "face_mask",
        },
        "Walk",
        18,
    ),
]


def _setup_render_scene(res_x=520, res_y=700, samples=16):
    clear_scene()
    sc = bpy.context.scene
    # Chão neutro escuro
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    floor = bpy.context.active_object
    fm = bpy.data.materials.new("render_floor")
    if fm.node_tree is None:
        fm.use_nodes = True
    bsdf = next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.11, 0.12, 0.13, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.94
    floor.data.materials.append(fm)

    # Iluminação de estúdio 3 pontos (key solar + fill suave + rim)
    bpy.ops.object.light_add(type="SUN", location=(4, -6, 10))
    key = bpy.context.active_object
    key.data.energy = 3.6
    key.data.angle = math.radians(3.0)
    key.rotation_euler = (math.radians(46), math.radians(10), math.radians(32))

    bpy.ops.object.light_add(type="AREA", location=(-4.0, -3.5, 3.2))
    fill = bpy.context.active_object
    fill.data.energy = 85.0
    fill.data.size = 3.5
    fill.rotation_euler = (Vector((0, 0, 0.95)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="AREA", location=(1.5, 4.5, 3.0))
    rim = bpy.context.active_object
    rim.data.energy = 95.0
    rim.data.size = 2.8
    rim.rotation_euler = (Vector((0, 0, 1.0)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("render_world")
    sc.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.28, 0.31, 0.35, 1.0)
    bg.inputs[1].default_value = 0.85

    cam_data = bpy.data.cameras.new("render_cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.35
    cam = bpy.data.objects.new("render_cam", cam_data)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.view_settings.view_transform = "Standard"
    return sc, cam


def _remove_imported():
    for o in list(bpy.data.objects):
        if o.type in ("ARMATURE", "MESH") and o.name != "Plane":
            bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)


def _load_pose_and_filter(model_name, visible_slots, clip, frame):
    _remove_imported()
    path = os.path.join(OUT, model_name + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    if arm.animation_data:
        for tr in arm.animation_data.nla_tracks:
            tr.mute = True
        arm.animation_data.action = bpy.data.actions[clip]
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name != "Plane":
            vis = o.name in visible_slots
            o.hide_viewport = not vis
            o.hide_render = not vis
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def _aim_camera(cam, angle_deg, target_z=0.92, elev=0.22, ortho_scale=2.25):
    a = math.radians(angle_deg)
    direction = Vector((math.sin(a), -math.cos(a), elev)).normalized()
    target = Vector((0.0, 0.0, target_z))
    cam.location = target + direction * 6.0
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = ortho_scale


def render_comparison_sheets():
    os.makedirs(RENDERS_DIR, exist_ok=True)
    tmp_dir = "/tmp/zm_lote17_frames"
    os.makedirs(tmp_dir, exist_ok=True)

    # 1) survivors_base_underwear.png: frente-3/4 e trás-3/4 lado a lado (Male + Female)
    sc, cam = _setup_render_scene(res_x=480, res_y=700, samples=18)
    base_panels = []
    for model_name, label_gender in (("survivor_male", "Masculino"), ("survivor_female", "Feminino")):
        for angle, view_lbl in ((28, "Frente 3/4"), (152, "Trás 3/4")):
            _load_pose_and_filter(model_name, BASE_SLOTS, "Idle", 1)
            _aim_camera(cam, angle, target_z=0.92, elev=0.18, ortho_scale=2.15)
            out_tile = os.path.join(tmp_dir, f"base_{model_name}_{angle}.png")
            sc.render.filepath = out_tile
            bpy.ops.render.render(write_still=True)
            base_panels.extend(["-label", f"{label_gender} — {view_lbl}", out_tile])

    base_out = os.path.join(RENDERS_DIR, "survivors_base_underwear.png")
    subprocess.run([
        "magick", "montage",
        "-font", "Adwaita-Sans", "-pointsize", "20",
        "-background", "#1d2126", "-fill", "#ebe8dc",
        *base_panels,
        "-tile", "4x1", "-geometry", "+4+8",
        base_out,
    ], check=True)
    print(f"[render] {base_out}")

    # 2) survivors_dressed_progression.png: grelha 4×2 (linha 1 = masculino, linha 2 = feminino)
    sc, cam = _setup_render_scene(res_x=500, res_y=680, samples=16)
    prog_panels = []
    for model_name, g_lbl in (("survivor_male", "Masculino"), ("survivor_female", "Feminino")):
        for idx, (look_lbl, slots, clip, frame) in enumerate(LOOKS, 1):
            _load_pose_and_filter(model_name, slots, clip, frame)
            angle = 56 if clip == "Walk" else 28
            _aim_camera(cam, angle, target_z=0.94, elev=0.22, ortho_scale=2.30)
            out_tile = os.path.join(tmp_dir, f"prog_{model_name}_{idx}.png")
            sc.render.filepath = out_tile
            bpy.ops.render.render(write_still=True)
            prog_panels.extend(["-label", f"{g_lbl} — {idx}. {look_lbl}", out_tile])

    prog_out = os.path.join(RENDERS_DIR, "survivors_dressed_progression.png")
    subprocess.run([
        "magick", "montage",
        "-font", "Adwaita-Sans", "-pointsize", "18",
        "-background", "#1d2126", "-fill", "#ebe8dc",
        *prog_panels,
        "-tile", "4x2", "-geometry", "+4+8",
        prog_out,
    ], check=True)
    print(f"[render] {prog_out}")


def render_diag_extras():
    """Render temporário em /tmp para validar top_coat, waist_holster, combo total e Attack."""
    tmp_dir = "/tmp/zm_lote17_frames"
    os.makedirs(tmp_dir, exist_ok=True)
    sc, cam = _setup_render_scene(res_x=480, res_y=660, samples=12)
    diag_looks = [
        ("Coat + Holster (M)", "survivor_male",
         BASE_SLOTS | {"top_coat", "pants_jeans", "shoes_boots", "waist_belt", "waist_holster", "bag_small"},
         "Walk", 18, 38),
        ("Coat + Holster (F)", "survivor_female",
         BASE_SLOTS | {"top_coat", "pants_jeans", "shoes_boots", "waist_belt", "waist_holster", "bag_small"},
         "Walk", 18, 38),
        ("Combo Cap+Sunglass (M)", "survivor_male",
         BASE_SLOTS | {
             "top_jacket", "vest_armor", "bag_large", "pants_police",
             "shoes_boots", "waist_pouch", "waist_holster", "head_cap", "face_sunglasses",
         },
         "Attack", 7, 36),
        ("Combo Cap+Sunglass (F)", "survivor_female",
         BASE_SLOTS | {
             "top_jacket", "vest_armor", "bag_large", "pants_police",
             "shoes_boots", "waist_pouch", "waist_holster", "head_cap", "face_sunglasses",
         },
         "Attack", 7, 36),
    ]
    panels = []
    for i, (lbl, mname, slots, clip, fr, ang) in enumerate(diag_looks):
        _load_pose_and_filter(mname, slots, clip, fr)
        _aim_camera(cam, ang, target_z=0.94, elev=0.22, ortho_scale=2.30)
        tile = os.path.join(tmp_dir, f"diag_{i}.png")
        sc.render.filepath = tile
        bpy.ops.render.render(write_still=True)
        panels.extend(["-label", lbl, tile])
    out = os.path.join(tmp_dir, "diag_extras.png")
    subprocess.run([
        "magick", "montage",
        "-font", "Adwaita-Sans", "-pointsize", "18",
        "-background", "#1d2126", "-fill", "#ebe8dc",
        *panels,
        "-tile", "4x1", "-geometry", "+4+8",
        out,
    ], check=True)
    print(f"[diag] {out}")


# ---------------------------------------------------------------------------
# Ponto de entrada
# ---------------------------------------------------------------------------
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = None
    do_render = "--render" in argv
    do_diag = "--diag" in argv
    validate_only = "--validate-only" in argv
    if "--only" in argv:
        i = argv.index("--only")
        if i + 1 < len(argv):
            only = argv[i + 1]

    os.makedirs(OUT, exist_ok=True)
    specs = []
    if only in (None, "male", "survivor_male"):
        specs.append(make_male_spec())
    if only in (None, "female", "survivor_female"):
        specs.append(make_female_spec())

    if not validate_only:
        for sp in specs:
            build_modular_survivor(sp)

    names = tuple(sp.model_name for sp in specs)
    ok = validate_modular_glbs(names)
    if not ok:
        sys.exit(1)

    if do_render:
        render_comparison_sheets()
    if do_diag:
        render_diag_extras()


if __name__ == "__main__":
    main()
