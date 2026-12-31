"""Retargeting dos clips CC0 da Quaternius Universal Animation Library para o rig de 16 ossos do Zona Morta.

A fonte (`blender/chars/ual/AnimationLibrary_Godot_Standard.gltf`) partilha os mesmos eixos de mundo
(+X esquerda, -Y frente, +Z cima) e proporções quase 1:1 com os personagens do Zona Morta.
Preserva a oscilação real da anca e as fases aéreas (voo na corrida/salto), mantendo os pés
de apoio cravados no chão sem penetração.
"""
import math
import os

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
UAL_PATH = os.path.join(HERE, "ual", "AnimationLibrary_Godot_Standard.gltf")

# Ossos da UAL que amostramos em espaço de mundo (rotação e posições-chave).
SRC_BONES = (
    "DEF-hips", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-head",
    "DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L",
    "DEF-upper_arm.R", "DEF-forearm.R", "DEF-hand.R",
    "DEF-thigh.L", "DEF-shin.L", "DEF-foot.L",
    "DEF-thigh.R", "DEF-shin.R", "DEF-foot.R",
)

# Mapa (nome_clip_zm -> (action_ual, f_start, f_end, loop, allow_air, crouch_lift))
# `crouch_lift`: eleva ligeiramente a anca em agachamentos profundos e resolve as pernas por IK aos tornozelos
# reais da UAL, mantendo ambos os pés cravados no chão e folga limpa na roupa modular.
CLIP_MAP = {
    "Idle": ("Idle_Loop", 0, 60, True, False, 0.0),
    "Walk": ("Walk_Loop", 0, 32, True, False, 0.0),
    "Jog": ("Jog_Fwd_Loop", 0, 22, True, True, 0.0),
    "Run": ("Sprint_Loop", 0, 16, True, True, 0.0),
    "CrouchIdle": ("Crouch_Idle_Loop", 0, 70, True, False, 0.22),
    "CrouchWalk": ("Crouch_Fwd_Loop", 0, 48, True, False, 0.22),
    "Jump": ("Jump_Start", 3, 19, False, True, 0.0),
    "JumpLand": ("Jump_Land", 0, 18, False, False, 0.20),
    "Attack": ("Sword_Attack", 0, 28, False, False, 0.0),
    "AttackStab": ("Punch_Cross", 2, 22, False, False, 0.0),
    "PistolIdle": ("Pistol_Idle_Loop", 0, 40, True, False, 0.0),
    "PistolShoot": ("Pistol_Shoot", 0, 15, False, False, 0.0),
}

# Personagens que usam o pipeline híbrido (clips CC0 retargetados + disparos táticos procedurais).
UAL_KINDS = {"survivor", "survivor_male", "survivor_female"}

_CACHE = None


def _basis_from_axes(primary, hint):
    """Base ortonormal 3×3 cujas colunas são (primary, ortho_hint, primary × ortho_hint)."""
    a = primary.normalized()
    b = hint - a * a.dot(hint)
    if b.length < 1e-6:
        b = Vector((0, -1, 0)) if abs(a.y) < 0.9 else Vector((0, 0, 1))
        b = b - a * a.dot(b)
    b.normalize()
    c = a.cross(b).normalized()
    return Matrix((a, b, c)).transposed()


def load_ual():
    """Importa a biblioteca UAL uma única vez numa cena isolada e guarda as amostras em memória."""
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    if not os.path.exists(UAL_PATH):
        raise FileNotFoundError(f"Falta a biblioteca CC0 UAL: {UAL_PATH}")

    prev_scene = bpy.context.scene
    tmp_scene = bpy.data.scenes.new("_ual_retarget_tmp")
    bpy.context.window.scene = tmp_scene

    before_objs = set(bpy.data.objects)
    before_meshes = set(bpy.data.meshes)
    before_arms = set(bpy.data.armatures)
    before_acts = set(bpy.data.actions)
    before_mats = set(bpy.data.materials)

    bpy.ops.import_scene.gltf(filepath=UAL_PATH)
    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    arm = next(o for o in new_objs if o.type == "ARMATURE")

    # Rest pose mundial de cada osso UAL.
    rest_rot = {}
    rest_head = {}
    rest_tail = {}
    for nm in SRC_BONES:
        b = arm.data.bones[nm]
        rest_rot[nm] = b.matrix_local.to_3x3().copy()
        rest_head[nm] = b.head_local.copy()
        rest_tail[nm] = b.tail_local.copy()

    ual_leg_len = (rest_head["DEF-thigh.L"] - rest_head["DEF-foot.L"]).length
    ual_foot_ground_z = rest_head["DEF-foot.L"].z  # ~0.104 m

    # Amostra cada ação necessária.
    actions_needed = {spec[0] for spec in CLIP_MAP.values()}
    sampled = {}
    for act_name in actions_needed:
        act = bpy.data.actions[act_name]
        arm.animation_data.action = act
        if act.slots:
            arm.animation_data.action_slot = act.slots[0]
        f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
        frames = []
        for f in range(f0, f1 + 1):
            tmp_scene.frame_set(f)
            bpy.context.view_layer.update()
            deltas = {}
            heads = {}
            for nm in SRC_BONES:
                pb = arm.pose.bones[nm]
                r_pose = pb.matrix.to_3x3()
                deltas[nm] = (r_pose @ rest_rot[nm].transposed()).to_quaternion()
                heads[nm] = pb.head.copy()
            frames.append({
                "deltas": deltas,
                "hips": heads["DEF-hips"],
                "kneeL": heads["DEF-shin.L"],
                "kneeR": heads["DEF-shin.R"],
                "footL": heads["DEF-foot.L"],
                "footR": heads["DEF-foot.R"],
            })
        sampled[act_name] = frames

    # Limpa todos os objetos temporários para não contaminar o GLB do personagem.
    bpy.context.window.scene = prev_scene
    bpy.data.scenes.remove(tmp_scene)
    for o in new_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    for coll, before in (
        (bpy.data.meshes, before_meshes),
        (bpy.data.armatures, before_arms),
        (bpy.data.actions, before_acts),
        (bpy.data.materials, before_mats),
    ):
        for item in list(coll):
            if item not in before:
                coll.remove(item)

    _CACHE = {
        "rest_rot": rest_rot,
        "rest_head": rest_head,
        "rest_tail": rest_tail,
        "ual_leg_len": ual_leg_len,
        "ual_foot_ground_z": ual_foot_ground_z,
        "sampled": sampled,
    }
    return _CACHE


def _arm_rest_align(body, side, ual):
    """Rotação fixa que leva o braço em repouso do Zona Morta (braços abaixo) para a T-pose da UAL."""
    s = 1 if side == "L" else -1
    sh = Vector((body.sh.x * s, body.sh.y, body.sh.z))
    el = Vector((body.el.x * s, body.el.y, body.el.z))
    wr = Vector((body.wr.x * s, body.wr.y, body.wr.z))

    u_zm = (el - sh).normalized()
    f_zm = (wr - el).normalized()
    fwd = Vector((0, -1, 0))

    u_src = (ual["rest_tail"]["DEF-upper_arm." + side] - ual["rest_head"]["DEF-upper_arm." + side]).normalized()
    f_src = (ual["rest_tail"]["DEF-forearm." + side] - ual["rest_head"]["DEF-forearm." + side]).normalized()

    q_up = (_basis_from_axes(u_src, fwd) @ _basis_from_axes(u_zm, fwd).transposed()).to_quaternion()
    q_fo = (_basis_from_axes(f_src, fwd) @ _basis_from_axes(f_zm, fwd).transposed()).to_quaternion()
    return q_up, q_fo


def _hand_rest_align(body, side, ual):
    """Rotação fixa que alinha o osso da mão do Zona Morta (pulso->palma) com `DEF-hand` da UAL em T-pose."""
    s = 1 if side == "L" else -1
    wr = Vector((body.wr.x * s, body.wr.y, body.wr.z))
    palm = Vector((body.palm.x * s, body.palm.y, body.palm.z))
    h_zm = (palm - wr).normalized()
    h_src = (ual["rest_tail"]["DEF-hand." + side] - ual["rest_head"]["DEF-hand." + side]).normalized()
    fwd = Vector((0, -1, 0))
    return (_basis_from_axes(h_src, fwd) @ _basis_from_axes(h_zm, fwd).transposed()).to_quaternion()


def _hand_r_align(ual):
    """Alinha o referencial de `Arm.R` (cano -Y, topo +Z) com `DEF-hand.R` em T-pose."""
    r_rest = ual["rest_rot"]["DEF-hand.R"]
    # Em T-pose: rest_z = -Y (polegar/cano), -rest_y = +X (lado do pulso -> vira +Z quando braço desce).
    src_b = _basis_from_axes(r_rest.col[2], -r_rest.col[1])
    zm_b = _basis_from_axes(Vector((0, -1, 0)), Vector((0, 0, 1)))
    return (src_b @ zm_b.transposed()).to_quaternion()


def _solve_leg_ik(hip_pos, ankle_tgt, knee_pole, u_rest, f_rest):
    """IK analítico de 2 ossos para alinhar tornozelo ao alvo UAL mantendo o plano do joelho."""
    la = u_rest.length
    lb = f_rest.length
    d = ankle_tgt - hip_pos
    raw_dist = d.length
    if raw_dist < 1e-5:
        return Quaternion(), Quaternion()
    dist = max(abs(la - lb) + 0.01, min(la + lb - 0.004, raw_dist))
    u_dir = d / raw_dist
    ca = max(-1.0, min(1.0, (la * la + dist * dist - lb * lb) / (2.0 * la * dist)))
    side = knee_pole - u_dir * knee_pole.dot(u_dir)
    if side.length < 1e-5:
        side = Vector((0.0, -1.0, 0.0)) - u_dir * u_dir.y * (-1.0)
    side.normalize()
    knee = hip_pos + u_dir * (la * ca) + side * (la * math.sqrt(max(0.0, 1.0 - ca * ca)))
    ankle = hip_pos + u_dir * dist

    u_vec = (knee - hip_pos).normalized()
    f_vec = (ankle - knee).normalized()
    h_posed = u_vec.cross(f_vec)
    if h_posed.length < 1e-5:
        h_posed = side.cross(u_dir)
    h_posed.normalize()

    ur = u_rest.normalized()
    fr = f_rest.normalized()
    h_rest = ur.cross(fr)
    if h_rest.length < 1e-5:
        h_rest = Vector((-1.0, 0.0, 0.0))
    else:
        h_rest.normalize()
    # Garante a mesma orientação de dobradiça (eixo do joelho para a direita/-X quando dobrado para a frente).
    if h_rest.dot(h_posed) < 0:
        h_rest = -h_rest

    q_th = (_basis_from_axes(u_vec, h_posed) @ _basis_from_axes(ur, h_rest).transposed()).to_quaternion()
    q_sh = (_basis_from_axes(f_vec, h_posed) @ _basis_from_axes(fr, h_rest).transposed()).to_quaternion()
    return q_th, q_sh


def _clamp_local_angle(q_parent, q_world, max_deg):
    """Limita o ângulo local de um osso em relação ao pai para evitar colapso LBS em flexões extremas."""
    q_rel = q_parent.inverted() @ q_world
    ang = q_rel.angle
    if ang > math.pi:
        ang = math.tau - ang
        q_rel = -q_rel
    lim = math.radians(max_deg)
    if ang <= lim:
        return q_world
    return q_parent @ Quaternion(q_rel.axis, lim)


def _clamp_forearm_twist(q_up, q_fo, axis_rest, max_deg=65.0):
    """Limita a torção axial excessiva do antebraço relativa ao braço superior para evitar pinças no cotovelo."""
    q_rel = q_up.inverted() @ q_fo
    ax = axis_rest.normalized()
    # Decomposição swing-twist em torno do eixo do antebraço.
    proj = ax * (q_rel.x * ax.x + q_rel.y * ax.y + q_rel.z * ax.z)
    twist = Quaternion((q_rel.w, proj.x, proj.y, proj.z))
    if twist.magnitude < 1e-6:
        return q_fo
    twist.normalize()
    swing = q_rel @ twist.inverted()
    angle = twist.angle
    if angle > math.pi:
        angle -= math.tau
    lim = math.radians(max_deg)
    if abs(angle) <= lim:
        return q_fo
    clamped = Quaternion(twist.axis, math.copysign(lim, angle))
    return q_up @ swing @ clamped


def retarget_clip(body, soles, clip_name):
    """Gera a lista de `(D, P)` por fotograma para `clip_name` no esqueleto do `body`."""
    ual = load_ual()
    act_name, f_start, f_end, is_loop, allow_air, crouch_lift = CLIP_MAP[clip_name]
    src_frames = ual["sampled"][act_name]
    n_out = f_end - f_start

    s = body.scale
    rest = {n: (a * s, b * s) for n, (a, b, _) in body.joints.items()}
    parent = {n: p for n, (_, _, p) in body.joints.items()}
    palm_r = Vector((-body.palm.x, body.palm.y, body.palm.z)) * s

    zm_leg_len = (rest["Thigh.L"][0] - rest["Foot.L"][0]).length
    s_leg = zm_leg_len / ual["ual_leg_len"]
    foot_ground = ual["ual_foot_ground_z"]

    q_up_L, q_fo_L = _arm_rest_align(body, "L", ual)
    q_up_R, q_fo_R = _arm_rest_align(body, "R", ual)
    q_hand_L = _hand_rest_align(body, "L", ual)
    q_hand_R = _hand_rest_align(body, "R", ual)
    q_hand_R_weapon = _hand_r_align(ual)

    # Centro horizontal médio da anca no clip para manter o personagem centrado em (x=0, y=0).
    hip_slice = [src_frames[min(len(src_frames) - 1, f_start + i)]["hips"] for i in range(n_out + 1)]
    mean_x = sum(h.x for h in hip_slice) / len(hip_slice)
    mean_y = sum(h.y for h in hip_slice) / len(hip_slice)

    # Referência de sola em repouso (mínimo Z da sola).
    rest_foot_z = min(v.z for k in ("L", "R") for v in soles[k])

    # Fase 1: calcula todas as poses com a curva vertical suave original da UAL.
    raw = []
    min_soles = []
    for i in range(n_out + 1):
        idx = f_start + (i % n_out if is_loop else i)
        idx = min(len(src_frames) - 1, idx)
        fr = src_frames[idx]
        d = fr["deltas"]

        D, P = {}, {}
        D["Root"] = Quaternion()
        P["Root"] = rest["Root"][0].copy()

        def set_bone(name, q_world):
            par = parent[name]
            D[name] = q_world
            P[name] = P[par] + D[par] @ (rest[name][0] - rest[par][0])

        # Anca: curva vertical/horizontal suave original da UAL escalada ao comprimento das pernas.
        q_hips = d["DEF-hips"].copy()
        if crouch_lift > 1e-4:
            q_hips = q_hips.slerp(Quaternion(), 0.25)
        D["Hips"] = q_hips
        hx = (fr["hips"].x - mean_x) * s_leg
        hy = (fr["hips"].y - mean_y) * s_leg
        hz = fr["hips"].z * s_leg + crouch_lift * s
        P["Hips"] = Vector((hx, hy, hz))

        # Coluna, peito e cabeça.
        q_spine = d["DEF-spine.001"].slerp(d["DEF-spine.002"], 0.55)
        q_chest = d["DEF-spine.003"].copy()
        if crouch_lift > 1e-4:
            q_spine = q_spine.slerp(Quaternion(), 0.20)
            q_chest = q_chest.slerp(Quaternion(), 0.20)
        set_bone("Spine", q_spine)
        set_bone("Chest", q_chest)
        set_bone("Head", d["DEF-head"].copy())

        # Pernas: em agachamentos resolvemos por IK aos tornozelos exatos da UAL para manter ambos
        # os pés cravados no chão sem "perna no ar" e com flexão natural limpa na roupa modular.
        for side in ("L", "R"):
            if crouch_lift > 1e-4:
                hip_pos = P["Hips"] + D["Hips"] @ (rest["Thigh." + side][0] - rest["Hips"][0])
                ft = fr["foot" + side]
                kn = fr["knee" + side]
                ankle_tgt = Vector(((ft.x - mean_x) * s_leg, (ft.y - mean_y) * s_leg, ft.z * s_leg))
                knee_ual = Vector(((kn.x - mean_x) * s_leg, (kn.y - mean_y) * s_leg, kn.z * s_leg))
                pole = knee_ual - (hip_pos + ankle_tgt) * 0.5
                u_rest = rest["Shin." + side][0] - rest["Thigh." + side][0]
                f_rest = rest["Foot." + side][0] - rest["Shin." + side][0]
                q_th, q_sh = _solve_leg_ik(hip_pos, ankle_tgt, pole, u_rest, f_rest)
            else:
                q_th = _clamp_local_angle(D["Hips"], d["DEF-thigh." + side].copy(), 65.0)
                q_sh = d["DEF-shin." + side].copy()
            q_ft = d["DEF-foot." + side].copy()
            set_bone("Thigh." + side, q_th)
            set_bone("Shin." + side, q_sh)
            set_bone("Foot." + side, q_ft)

        # Braços (retargeting exato de T-pose UAL para A-pose Zona Morta, com limite de torção no cotovelo
        # e limite suave no ombro para evitar colapso da manga sobre o peito em guardas fechadas).
        q_ul = _clamp_local_angle(D["Chest"], d["DEF-upper_arm.L"] @ q_up_L, 98.0)
        q_fl = _clamp_forearm_twist(q_ul, d["DEF-forearm.L"] @ q_fo_L, rest["Forearm.L"][1] - rest["Forearm.L"][0])
        q_ur = _clamp_local_angle(D["Chest"], d["DEF-upper_arm.R"] @ q_up_R, 108.0)
        q_fr = _clamp_forearm_twist(q_ur, d["DEF-forearm.R"] @ q_fo_R, rest["Forearm.R"][1] - rest["Forearm.R"][0])
        set_bone("UpperArm.L", q_ul)
        set_bone("Forearm.L", q_fl)
        set_bone("UpperArm.R", q_ur)
        set_bone("Forearm.R", q_fr)
        set_bone("Hand.L", d["DEF-hand.L"] @ q_hand_L)
        set_bone("Hand.R", d["DEF-hand.R"] @ q_hand_R)

        # Arm.R acompanha a mão direita real na palma.
        palm = P["Hand.R"] + D["Hand.R"] @ (palm_r - rest["Hand.R"][0])
        D["Arm.R"] = d["DEF-hand.R"] @ q_hand_R_weapon
        P["Arm.R"] = palm + D["Arm.R"] @ (rest["Arm.R"][0] - rest["Arm.R"][1])

        min_sole = min(
            min((P["Foot." + k] + D["Foot." + k] @ (v - rest["Foot." + k][0])).z for v in soles[k])
            for k in ("L", "R")
        )
        raw.append((D, P))
        min_soles.append(min_sole)

    # Fase 2: deslocamento vertical CONSTANTE por clip (preserva 100% da curva suave da anca e
    # das fases aéreas reais em Jog/Sprint/Jump sem criar solavancos fotograma a fotograma).
    clip_bias = (rest_foot_z - min(min_soles)) if allow_air else None
    out = []
    for (D, P), ms in zip(raw, min_soles):
        shift_z = clip_bias if allow_air else (rest_foot_z - ms)
        for n in P:
            if n != "Root":
                P[n].z += shift_z
        out.append((D, P))

    # Garante fecho exato do ciclo em clips em loop (fotograma final == fotograma 0).
    if is_loop and len(out) > 1:
        out[-1] = ({k: q.copy() for k, q in out[0][0].items()}, {k: v.copy() for k, v in out[0][1].items()})
    return out
