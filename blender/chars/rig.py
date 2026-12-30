"""Zona Morta — rigs (Armature) e animações Idle/Walk/Attack dos 8 personagens.

Uso (headless, a partir da raiz do projeto):
    blender --background --python blender/chars/rig.py
    blender --background --python blender/chars/rig.py -- survivor boss    # só alguns

Sobrescreve assets/models/{survivor,zombie_a,zombie_b,zombie_c,raider,trader,
scavenger,boss}.glb com um esqueleto e 3 clips glTF: "Idle", "Walk", "Attack".
Não toca em armas/itens/modelos de mundo (continuam no generate.py).

Pipeline:
  1. Reutiliza generate.py (paleta, primitivas, Builder, humanoid) para manter
     EXATAMENTE o mesmo aspeto e escala (1.75 m; boss 2.15 m via scale=1.23).
  2. A mesh única é separada em ilhas (componentes conexos = 1 por primitiva)
     e cada ilha é ligada a 100% a um osso (pesos rígidos, estilo low-poly).
  3. Armature com Root, Hips, Spine, Head, Arm.L/R, Leg.L/R (origem no chão,
     z=0; frente para -Y em Blender = +Z no glTF, igual ao generate.py).
  4. Três actions (Idle 2.0 s, Walk 0.833 s, Attack 0.583 s @ 24 fps),
     stashadas em tracks NLA e exportadas como clips glTF no mesmo GLB.

Validação: blender/chars/validate_rig.py (JSON chunk + reimport) e
blender/chars/rig_preview.py (frames renderizados).
"""
import math
import os
import re
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate as G  # noqa: E402  (paleta, primitivas, Builder, build_*)

OUT = G.OUT
FPS = 24
BONES = ["Root", "Hips", "Spine", "Head", "Arm.L", "Arm.R", "Leg.L", "Leg.R"]

# ---------------------------------------------------------------------------
# Parâmetros por personagem.
# pose/bulk/shoulder_w/lean/foot*/sh*/el*/ha* são COPIAS dos dicts de pose do
# generate.py (manter em sincronia se os builds mudarem). scale=1.23 no boss
# (aplicado dentro de build_boss) — tudo aqui está em coordenadas ANTES da
# escala e é multiplicado por `scale` no código.
# ---------------------------------------------------------------------------
def _sh(P, side, k):
    p = P["pose"]
    shw, bulk, lean = P["shoulder_w"], P["bulk"], P["lean"]
    ly = lean * 0.8
    return Vector(p.get("sh" + k, (side * (shw / 2.0 + 0.005) * bulk, ly, 1.40)))


def _ha(P, side, k):
    p = P["pose"]
    sh = _sh(P, side, k)
    bulk, lean = P["bulk"], P["lean"]
    ly = lean * 0.8
    el = Vector(p.get("el" + k, (sh.x + side * 0.02, sh.y, 1.10)))
    return Vector(p.get("ha" + k, (el.x, el.y - 0.01, 0.83)))


CHARS = {
    "survivor": dict(
        scale=1.0, bulk=1.0, shoulder_w=0.50, lean=0.0, lx=0.105, pose={},
        walk_leg=0.42, walk_arm=(0.32, 0.32),
        idle_spine=0.025, idle_head=0.015, idle_arms=0.035, idle_sway=0.0,
        attack="swing",
    ),
    "zombie_a": dict(
        scale=1.0, bulk=1.0, shoulder_w=0.48, lean=0.03, lx=0.105,
        pose=dict(footL=(-0.105, -0.14), footR=(0.115, 0.10),
                  shR=(0.25, 0, 1.40), haR=(0.25, -0.55, 1.38),
                  shL=(-0.25, 0, 1.40), haL=(-0.24, -0.36, 1.10)),
        walk_leg=0.30, walk_arm=(0.10, 0.10),
        idle_spine=0.045, idle_head=0.02, idle_arms=0.05, idle_sway=0.05,
        attack="lunge", lunge=0.15, lunge_lean=0.42, lunge_arms=-0.28,
        overrides=[((0.01, -0.006, 1.625), 0.08, "Head")],  # cabeça inclinada
    ),
    "zombie_b": dict(
        scale=1.0, bulk=1.18, shoulder_w=0.62, lean=0.07, lx=0.105,
        pose=dict(footL=(-0.13, 0.04), footR=(0.14, -0.06),
                  head_rot=(20, 0, -6), head_pos=(0.0, -0.02, 0.02),
                  shR=(0.33, 0.07, 1.39), haR=(0.34, -0.26, 0.86),
                  shL=(-0.33, 0.07, 1.39), haL=(-0.33, -0.12, 0.80)),
        walk_leg=0.26, walk_arm=(0.08, 0.08),
        idle_spine=0.04, idle_head=0.015, idle_arms=0.04, idle_sway=0.04,
        attack="lunge", lunge=0.15, lunge_lean=0.40, lunge_arms=-0.25,
        overrides=[((0.0, 0.026, 1.655), 0.08, "Head")],  # cabeça inclinada
    ),
    "zombie_c": dict(
        scale=1.0, bulk=0.88, shoulder_w=0.46, lean=0.12, lx=0.105,
        pose=dict(footL=(-0.09, -0.26), footR=(0.10, 0.20),
                  shR=(0.22, 0.11, 1.38), haR=(0.28, 0.02, 0.86),
                  shL=(-0.22, 0.11, 1.38), haL=(-0.22, -0.48, 1.50)),
        walk_leg=0.50, walk_arm=(0.10, 0.10),
        idle_spine=0.05, idle_head=0.02, idle_arms=0.05, idle_sway=0.06,
        attack="lunge", lunge=0.22, lunge_lean=0.55, lunge_arms=-0.45,
        overrides=[((0.0, 0.066, 1.635), 0.08, "Head")],  # cabeça inclinada
    ),
    "raider": dict(
        scale=1.0, bulk=1.0, shoulder_w=0.52, lean=0.0, lx=0.105,
        pose=dict(footL=(-0.115, -0.04), footR=(0.12, 0.05),
                  shR=(0.27, 0, 1.40), haR=(0.15, -0.28, 1.13),
                  shL=(-0.27, 0, 1.40), haL=(-0.04, -0.33, 1.15)),
        walk_leg=0.40, walk_arm=(0.06, 0.06),  # rifle agarrado com as duas mãos
        idle_spine=0.02, idle_head=0.015, idle_arms=0.02, idle_sway=0.0,
        attack="lunge", lunge=0.12, lunge_lean=0.25, lunge_arms=-0.05,  # empurrão com o rifle
        overrides=[((-0.10, 0.21, 1.55), 0.06, "Spine"),   # antena da mochila
                   ((0.0, -0.01, 1.635), 0.12, "Head"),    # cabeça + passamontanha
                   ((0.0, -0.132, 1.27), 0.03, "Spine"),   # colete
                   ((-0.13, -0.158, 1.21), 0.03, "Spine"),  # bolsas do colete
                   ((0.0, -0.158, 1.21), 0.03, "Spine"),
                   ((0.13, -0.158, 1.21), 0.03, "Spine"),
                   ((-0.13, -0.163, 1.27), 0.03, "Spine"),
                   ((0.0, -0.163, 1.27), 0.03, "Spine"),
                   ((0.13, -0.163, 1.27), 0.03, "Spine"),
                   ((-0.003, -0.356, 1.148), 0.05, "Arm.L"),  # mão esquerda no rifle
                   ((-0.160, -0.245, 1.155), 0.05, "Arm.L")], # antebraço esquerdo
        regions=[((-0.62, -0.56, 0.94), (0.62, -0.19, 1.36), "Arm.R", 0.0)],  # rifle inteiro
    ),
    "trader": dict(
        scale=1.0, bulk=1.12, shoulder_w=0.56, lean=0.0, lx=0.105,
        pose=dict(shR=(0.30, 0, 1.40), haR=(0.26, -0.22, 1.20),
                  shL=(-0.30, 0, 1.40), haL=(-0.33, -0.05, 0.78)),
        walk_leg=0.40, walk_arm=(0.05, 0.30),  # mala na mão esquerda
        idle_spine=0.02, idle_head=0.015, idle_arms=0.025, idle_sway=0.0,
        attack="swing",
    ),
    "scavenger": dict(
        scale=1.0, bulk=1.0, shoulder_w=0.50, lean=0.0, lx=0.105,
        pose=dict(footL=(-0.11, -0.03), footR=(0.115, 0.04),
                  shR=(0.255, 0, 1.40), haR=(0.36, -0.19, 1.31),
                  shL=(-0.255, 0, 1.40), haL=(-0.28, -0.02, 0.83)),
        walk_leg=0.40, walk_arm=(0.06, 0.30),  # cajado na mão direita
        idle_spine=0.02, idle_head=0.015, idle_arms=0.025, idle_sway=0.0,
        attack="swing",
        overrides=[((0.26, 0.02, 1.44), 0.03, "Spine"),   # fivela da manta
                   ((0.380, -0.22, 0.77), 0.12, "Arm.R"),  # cajado (ilha única)
                   ((0.0, 0.10, 1.65), 0.06, "Head")],     # capuz (costas)
    ),
    "boss": dict(
        scale=1.20, bulk=1.28, shoulder_w=0.64, lean=0.03, lx=0.15,
        pose=dict(footL=(-0.17, -0.06), footR=(0.18, 0.07),
                  shR=(0.37, 0.02, 1.40), elR=(0.40, -0.04, 1.24), haR=(0.40, -0.24, 1.42),
                  shL=(-0.37, 0.02, 1.40), elL=(-0.40, 0.0, 1.08), haL=(-0.38, -0.12, 0.82)),
        walk_leg=0.34, walk_arm=(0.18, 0.06),  # cutelo na mão direita
        idle_spine=0.035, idle_head=0.015, idle_arms=0.04, idle_sway=0.03,
        attack="lunge", lunge=0.20, lunge_lean=0.35, lunge_arms=-0.10,
        chop=True,
        overrides=[((-0.39, 0.02, 1.48), 0.06, "Spine"),  # tumor do ombro
                   ((0.0, 0.014, 1.635), 0.12, "Head")],  # cabeça + touca
        regions=[((0.28, -0.75, 0.72), (0.65, -0.175, 1.62), "Arm.R", 0.0)],  # cutelo
    ),
}
CHARS["survivor"]["overrides"] = [((-0.165, 0.0, 0.72), 0.03, "Hips"),
                                  ((0.165, 0.0, 0.72), 0.03, "Hips")]


# ---------------------------------------------------------------------------
# Ilhas (componentes conexos da mesh = 1 por primitiva)
# ---------------------------------------------------------------------------
def islands_of(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    n = len(bm.verts)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for e in bm.edges:
        ra, rb = find(e.verts[0].index), find(e.verts[1].index)
        if ra != rb:
            parent[ra] = rb
    groups = {}
    for v in bm.verts:
        groups.setdefault(find(v.index), []).append(v.index)
    out = []
    for idxs in groups.values():
        cs = [bm.verts[i].co for i in idxs]
        c = Vector((0, 0, 0))
        for p in cs:
            c += p
        c /= len(cs)
        mn = Vector((min(p.x for p in cs), min(p.y for p in cs), min(p.z for p in cs)))
        mx = Vector((max(p.x for p in cs), max(p.y for p in cs), max(p.z for p in cs)))
        out.append(dict(idxs=idxs, c=c, mn=mn, mx=mx, w=mx.x - mn.x))
    bm.free()
    out.sort(key=lambda i: (round(i["c"].z, 2), round(i["c"].x, 2)))
    return out


def dist_to_seg(p, a, b):
    ab = b - a
    L = ab.length
    if L < 1e-6:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / (L * L)))
    return (p - (a + ab * t)).length


def classify(name, islands, P):
    """Atribui cada ilha a um osso. Imprime a tabela para revisão manual."""
    s = P["scale"]
    arms = {"Arm.L": (_sh(P, -1, "L") * s, _ha(P, -1, "L") * s),
            "Arm.R": (_sh(P, 1, "R") * s, _ha(P, 1, "R") * s)}
    legs = {"Leg.L": Vector((-P["lx"] * s, 0, 0.5)),
            "Leg.R": Vector((P["lx"] * s, 0, 0.5))}
    over = [(Vector(t) * s, tol, bn) for t, tol, bn in P.get("overrides", [])]
    regions = [(Vector(a) * s, Vector(b) * s, bn, rd[0] * s)
               for a, b, bn, *rd in [r if len(r) == 4 else (*r, 0.0)
                                     for r in P.get("regions", [])]]

    def arm_near(c, lim):
        """Osso do braço mais próximo (segmento ombro->mão estendido 0.28*s
        para apanhar objetos pendurados na mão: mala, case, cutelo...)."""
        best, bd = None, 1e9
        for bn, (a, b) in arms.items():
            ext = b + (b - a).normalized() * 0.28 * s
            d = dist_to_seg(c, a, ext)
            if d < bd:
                best, bd = bn, d
        return best if bd < lim else None

    assign = []
    for isl in islands:
        c, mn, mx, w = isl["c"], isl["mn"], isl["mx"], isl["w"]
        depth = mx.y - mn.y
        bone = None
        for t, tol, bn in over:
            if (c - t).length <= tol:
                bone = bn
                break
        if bone is None:
            # Regiões explícitas (rifle, cutelo, etc.) ganham à proximidade
            # genérica dos braços, para peças compridas não se dividirem.
            for rmin, rmax, bn, rmin_d in regions:
                if (all(mn[i] >= rmin[i] - 1e-4 and mx[i] <= rmax[i] + 1e-4 for i in range(3))
                        and (mx.y - mn.y) >= rmin_d):
                    bone = bn
                    break
        if bone is None:
            bone = arm_near(c, 0.09 * s)  # mãos/antebraços
        if bone is None and ((mn.z >= 1.44 * s and w < 0.22 * s) or mn.z >= 1.60 * s):
            bone = "Head"  # cabeça/pescoço/chapéus; golas largas ficam na Spine
        if bone is None and mn.z < 0.31 * s:
            bone = "Leg.L" if c.x < 0 else "Leg.R"
        if bone is None and mx.z < 1.0 * s and mn.z >= 0.31 * s and w < 0.30 * s \
                and depth >= 0.055 * s and abs(c.x) > 0.5 * P["lx"] * s:
            for bn, lp in legs.items():
                if c.x * lp.x > 0 and abs(abs(c.x) - abs(lp.x)) < 0.13 * s:
                    bone = bn
                    break
        if bone is None:
            bone = arm_near(c, 0.17 * s)
        if bone is None:
            bone = "Hips" if c.z < 1.01 * s else "Spine"
        assign.append((bone, isl))
        print(f"[zm-rig] {name:10s} c=({c.x:+.3f},{c.y:+.3f},{c.z:+.3f}) "
              f"zmin={mn.z:.2f} w={w:.2f} -> {bone}")
    return assign


# ---------------------------------------------------------------------------
# Armature
# ---------------------------------------------------------------------------
def build_armature(name, P):
    s = P["scale"]
    ly = P["lean"] * 0.8
    arm = bpy.data.armatures.new(name + "_rig")
    arm_obj = bpy.data.objects.new(name + "_rig", arm)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    e = arm.edit_bones

    def add(n, head, tail, parent=None):
        b = e.new(n)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = e[parent]
        return b

    fl, fr = P["pose"].get("footL", (-P["lx"], 0.0)), P["pose"].get("footR", (P["lx"], 0.0))
    shL, haL = _sh(P, -1, "L") * s, _ha(P, -1, "L") * s
    shR, haR = _sh(P, 1, "R") * s, _ha(P, 1, "R") * s
    add("Root", (0, 0, 0), (0, 0, 0.10))
    add("Hips", (0, 0, 0.94 * s), (0, 0, 1.03 * s), "Root")
    add("Spine", (0, 0, 1.03 * s), (0, 0, 1.52 * s), "Hips")
    add("Head", (0, ly * s, 1.54 * s), (0, ly * s, 1.80 * s), "Spine")
    add("Arm.L", shL, haL, "Spine")
    add("Arm.R", shR, haR, "Spine")
    add("Leg.L", (-P["lx"] * s, 0, 0.94 * s), (fl[0] * s, (fl[1] + 0.015) * s, 0.19 * s), "Hips")
    add("Leg.R", (P["lx"] * s, 0, 0.94 * s), (fr[0] * s, (fr[1] + 0.015) * s, 0.19 * s), "Hips")
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def bind(mesh_obj, arm_obj, assign):
    for bone, isl in assign:
        vg = mesh_obj.vertex_groups.get(bone)
        if vg is None:
            vg = mesh_obj.vertex_groups.new(name=bone)
        vg.add(isl["idxs"], 1.0, "REPLACE")
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


# ---------------------------------------------------------------------------
# Pose: rotações/locações desejadas em espaço mundo -> matrix_basis local
# ---------------------------------------------------------------------------
class PoseSolver:
    """Converte 'rodar osso X sobre o eixo mundo A no ângulo t' e 'transladar
    o osso por T em espaço mundo' em matrix_basis, tendo em conta a pose atual
    dos pais (calculada aqui, sem depsgraph)."""

    def __init__(self, arm_obj):
        self.arm = arm_obj
        self.rest = {pb.name: pb.bone.matrix_local.copy() for pb in arm_obj.pose.bones}
        self.O = {}

    def reset(self):
        self.O = {n: m.copy() for n, m in self.rest.items()}
        for pb in self.arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)

    def set(self, name, rots=None, loc=None):
        pb = self.arm.pose.bones[name]
        rest = self.rest[name]
        head = rest.to_translation()
        O = rest.copy()
        for axis, ang in (rots or []):
            Rw = Matrix.Rotation(ang, 4, axis)
            O = Matrix.Translation(head) @ Rw @ Matrix.Translation(-head) @ O
        if loc is not None:
            O = Matrix.Translation(Vector(loc)) @ O
        self.O[name] = O
        if pb.parent is not None:
            lp = self.rest[pb.parent.name]
            local_rest = lp.inverted() @ rest
            Op = self.O[pb.parent.name]
            mb = local_rest.inverted() @ Op.inverted() @ O
        else:
            mb = rest.inverted() @ O
        pb.matrix_basis = mb
        return pb


def key_channels(solver, pbones, frame, channels):
    bpy.context.scene.frame_set(frame)
    # aplicar por ordem hierárquica para o solver conhecer as poses dos pais
    for bn in BONES:
        if bn in channels:
            ch = channels[bn]
            rots = ch.get("rots")
            if ch.get("angle"):
                rots = [(ch.get("axis", "X"), ch["angle"])]
            solver.set(bn, rots=rots, loc=ch.get("loc"))
            pb = pbones[bn]
            pb.keyframe_insert("location")
            pb.keyframe_insert("rotation_quaternion")


# ---------------------------------------------------------------------------
# Clips
# ---------------------------------------------------------------------------
def clip_idle(P):
    F, N = 48, 49
    keys = []
    for f in (1, 13, 25, 37, 49):
        ph = math.sin(2 * math.pi * (f - 1) / F)
        ph2 = math.sin(2 * 2 * math.pi * (f - 1) / F)
        ch = {}
        sp = [( "X", P["idle_spine"] * ph)]
        if P["idle_sway"]:
            sp.append(("Z", P["idle_sway"] * ph2))
        ch["Spine"] = dict(rots=sp)
        ch["Head"] = dict(rots=[("X", -P["idle_head"] * ph),
                                ("Z", 0.5 * P["idle_sway"] * ph2)])
        ch["Arm.L"] = dict(axis="X", angle=P["idle_arms"] * ph)
        ch["Arm.R"] = dict(axis="X", angle=P["idle_arms"] * 0.7 * ph)
        ch["Hips"] = dict(loc=(0, 0, P.get("idle_hips", 0.008) * ph))
        keys.append((f, ch))
    return keys, N


def clip_walk(P):
    F, N = 20, 21
    A = P["walk_leg"]
    aL, aR = P["walk_arm"]
    s = P["scale"]
    b, b2 = 0.028 * s, 0.015 * s
    keys = []
    for f in (1, 6, 11, 16, 21):
        t = f - 1
        ch = {}
        if t % 10 == 0:  # contacto: pernas esticadas
            fwd = -1 if t == 0 else 1  # f1: perna esquerda à frente
            ch["Leg.L"] = dict(axis="X", angle=fwd * -A)
            ch["Leg.R"] = dict(axis="X", angle=fwd * A)
            ch["Arm.L"] = dict(axis="X", angle=fwd * aL)
            ch["Arm.R"] = dict(axis="X", angle=fwd * -aR)
            ch["Hips"] = dict(loc=(0, 0, -b))
            ch["Spine"] = dict(axis="Z", angle=fwd * 0.05)
        else:  # passagem: pernas juntas
            ch["Leg.L"] = dict(axis="X", angle=0.0)
            ch["Leg.R"] = dict(axis="X", angle=0.0)
            ch["Arm.L"] = dict(axis="X", angle=0.0)
            ch["Arm.R"] = dict(axis="X", angle=0.0)
            ch["Hips"] = dict(loc=(0, 0, b2))
            ch["Spine"] = dict(axis="Z", angle=0.0)
        keys.append((f, ch))
    return keys, N


def clip_attack(P):
    N = 15
    keys = []
    if P["attack"] == "lunge":
        lg, ln, la = P["lunge"], P["lunge_lean"], P["lunge_arms"]
        s = P["scale"]
        for f, sp, ar, lunge, hz in ((1, 0, 0, 0, 0),
                                     (4, -0.10, 0.20, 0.0, 0.0),
                                     (8, ln, la, lg, -0.03 * s),
                                     (11, ln * 0.7, la * 0.7, lg * 0.6, -0.02 * s),
                                     (15, 0, 0, 0, 0)):
            ch = {"Spine": dict(axis="X", angle=sp),
                  "Arm.L": dict(axis="X", angle=ar * 0.8),
                  "Arm.R": dict(axis="X", angle=ar),
                  "Root": dict(loc=(0, -lunge, 0)),
                  "Hips": dict(loc=(0, 0, hz))}
            if P.get("chop"):
                ch["Arm.R"] = dict(axis="X", angle={4: 0.35, 8: -0.85, 11: -0.55}.get(f, 0.0))
                ch["Arm.L"] = dict(axis="X", angle=ar * 0.5)
            keys.append((f, ch))
    else:  # swing de corpo a corpo (braço direito)
        for f, aR, aL, spx, spz, ly in ((1, 0, 0, 0, 0, 0),
                                        (4, 0.55, -0.15, -0.06, 0.20, 0),
                                        (8, -0.60, 0.20, 0.20, -0.24, -0.06),
                                        (11, -0.45, 0.12, 0.10, -0.10, -0.04),
                                        (15, 0, 0, 0, 0, 0)):
            keys.append((f, {"Arm.R": dict(axis="X", angle=aR),
                             "Arm.L": dict(axis="X", angle=aL),
                             "Spine": dict(rots=[("X", spx), ("Z", spz)]),
                             "Hips": dict(loc=(0, ly, 0))}))
    return keys, N


CLIPS = [("Idle", clip_idle), ("Walk", clip_walk), ("Attack", clip_attack)]


# ---------------------------------------------------------------------------
# Exportação
# ---------------------------------------------------------------------------
def stash(arm_obj, action, start, end):
    ad = arm_obj.animation_data
    tr = ad.nla_tracks.new()
    tr.name = action.name
    tr.mute = True
    st = tr.strips.new(action.name, start, action)
    st.frame_end = end


def export_glb(arm_obj, mesh_obj, path):
    for pb in arm_obj.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    kw = dict(filepath=path, export_format="GLB", use_selection=True,
              export_apply=False, export_yup=True, export_materials="EXPORT",
              export_animations=True, export_animation_mode="ACTIONS",
              export_skins=True, export_optimize_animation_size=False,
              export_cameras=False, export_lights=False)
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError:
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True)


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for a in list(bpy.data.armatures):
        bpy.data.armatures.remove(a)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)


def build_character(name):
    P = CHARS[name]
    clear_scene()
    sc = bpy.context.scene
    sc.render.fps = FPS

    b = G.Builder(name)
    getattr(G, "build_" + name)(b)
    mesh_obj = b.finish()
    minz = min(v.co.z for v in mesh_obj.data.vertices)
    if abs(minz) > 1e-4:
        for v in mesh_obj.data.vertices:
            v.co.z -= minz
        mesh_obj.data.update()

    islands = islands_of(mesh_obj.data)
    assign = classify(name, islands, P)

    arm_obj = build_armature(name, P)
    bind(mesh_obj, arm_obj, assign)

    solver = PoseSolver(arm_obj)
    pbones = {pb.name: pb for pb in arm_obj.pose.bones}
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    ad = arm_obj.animation_data_create()
    for clip_name, fn in CLIPS:
        keys, n = fn(P)
        action = bpy.data.actions.new(clip_name)
        ad.action = action
        for f, ch in keys:
            solver.reset()
            key_channels(solver, pbones, f, ch)
        stash(arm_obj, action, 1, n)
    ad.action = None

    path = os.path.join(OUT, name + ".glb")
    export_glb(arm_obj, mesh_obj, path)
    tris = sum(len(p.vertices) - 2 for p in mesh_obj.data.polygons)
    print(f"[zm-rig] {name:10s} ilhas={len(islands)} tris={tris} "
          f"size={os.path.getsize(path)} -> {path}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    wanted = set(argv)
    os.makedirs(OUT, exist_ok=True)
    for name in CHARS:
        if wanted and name not in wanted:
            continue
        build_character(name)
    print("[zm-rig] concluído")


if __name__ == "__main__":
    main()
