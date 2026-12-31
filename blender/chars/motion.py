"""Cinemática e clips `Idle`, `Walk`, `Run`, `Attack*`, `CrouchIdle`, `CrouchWalk` e `Jump` dos dez personagens, a 24 fps.

Uma pose é um dicionário de números. As ancas, o tronco e a cabeça usam graus
relativos ao pai. As pernas usam a inclinação da coxa e da canela no mundo, para
os pés ficarem assentes. Os braços usam flexão ou alvos de mão resolvidos por IK.
`Arm.R` é animado de forma independente e mantém a arma ou o adereço orientado.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import retarget_ual as UAL  # noqa: E402

FPS = 24
LENGTH = {
    "Idle": 48, "Walk": 20, "Jog": 22, "Run": 16, "Attack": 18, "AttackStab": 16,
    "AttackShoot": 24, "AttackShotgun": 28, "CrouchIdle": 48, "CrouchWalk": 20,
    "Jump": 18, "JumpLand": 14, "PistolIdle": 40, "PistolShoot": 15,
}
# Clips que só existem nos personagens com retarget UAL (jogáveis).
UAL_ONLY_CLIPS = {"Jog", "PistolIdle", "PistolShoot"}
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
ORDER = ("Root", "Hips", "Spine", "Chest", "Head", "UpperArm.L", "Forearm.L", "Hand.L",
         "UpperArm.R", "Forearm.R", "Hand.R", "Arm.R",
         "Thigh.L", "Shin.L", "Foot.L", "Thigh.R", "Shin.R", "Foot.R")
SIGN = {"L": 1, "R": -1}

# Parâmetros neutros. hx/hy/hz: anca. *x inclina para a frente, *y para +X, *z roda.
# ftL/ftR: inclinação do pé no mundo (0° = plano no chão, + = biqueira erguida / calcanhar, - = impulso na ponta).
NEUTRAL = dict(
    hx=0, hy=0, hz=0, hrx=0, hry=0, hrz=0,
    sx=2, sy=0, sz=0, cx=1, cy=0, cz=0, nx=-3, ny=0, nz=0,
    thL=5, shL=0, ftL=0, abL=3, yawL=6, thR=-5, shR=0, ftR=0, abR=3, yawR=9,
    flL=2, adL=3, elL=8, twL=0, flR=4, adR=3, elR=16, twR=0,
    wp=0, wy=0, wr=0, plant=1,
)


def rot(axis, deg):
    return Quaternion(axis, math.radians(deg))


def euler(x, y, z):
    return rot(Z, z) @ rot(Y, y) @ rot(X, x)


def periodic(keys, t):
    """Catmull-Rom periódica sobre valores igualmente espaçados."""
    n = len(keys)
    f = (t % 1) * n
    i = int(f)
    u = f - i
    a, b, c, d = (keys[(i + k) % n] for k in (-1, 0, 1, 2))
    return b + .5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))


EASE = {
    "io": lambda u: u * u * (3 - 2 * u),
    "in": lambda u: u * u * (1.6 * u - .6) if u < 1 else 1,
    "out": lambda u: 1 - (1 - u) ** 2.4,
    "lin": lambda u: u,
}


def keyed(frames, f, base):
    """Interpola poses-chave [(fotograma, curva de entrada, {parâmetros})] sobre a pose base."""
    keys = set(base)
    for _, _, p in frames:
        keys.update(p)
    defaults = {k: base.get(k, 0.0) for k in keys}
    poses = [(k, e, {**defaults, **p}) for k, e, p in frames]
    for (f0, _, a), (f1, ease, b) in zip(poses, poses[1:]):
        if f <= f1:
            u = EASE[ease]((f - f0) / (f1 - f0))
            return {k: a[k] + (b[k] - a[k]) * u for k in a}
    return poses[-1][2]


class Solver:
    """Converte parâmetros em matrizes de osso, sem depender do depsgraph."""

    def __init__(self, body, soles):
        s = body.scale
        self.rest = {n: (a * s, b * s) for n, (a, b, _) in body.joints.items()}
        self.parent = {n: p for n, (_, _, p) in body.joints.items()}
        self.soles = soles
        self.palm = {}
        for k, sg in SIGN.items():
            self.palm[k] = Vector((body.palm.x * sg, body.palm.y, body.palm.z)) * s
        self.scale = s

    def limb_frame(self, upper, lower):
        u, f = upper.normalized(), lower.normalized()
        h = u.cross(f)
        h = h.normalized() if h.length > 1e-5 else X.copy()
        def basis(d):
            return Matrix((d, h, d.cross(h))).transposed()
        return basis(u), basis(f)

    def ik(self, k, shoulder, target, pole):
        """Rotações do braço para a palma atingir `target`, com o cotovelo na direção `pole`."""
        s0, e0 = self.rest["UpperArm." + k][0], self.rest["Forearm." + k][0]
        p0 = self.palm[k]
        la, lb = (e0 - s0).length, (p0 - e0).length
        d = target - shoulder
        dist = max(abs(la - lb) + .01, min(la + lb - .002, d.length))
        d = d.normalized()
        ca = (la * la + dist * dist - lb * lb) / (2 * la * dist)
        side = (pole - d * pole.dot(d)).normalized()
        elbow = shoulder + d * la * ca + side * la * math.sqrt(max(0, 1 - ca * ca))
        rest_u, rest_f = self.limb_frame(e0 - s0, p0 - e0)
        u, f = self.limb_frame(elbow - shoulder, shoulder + d * dist - elbow)
        return ((u @ rest_u.transposed()).to_quaternion(), (f @ rest_f.transposed()).to_quaternion())

    def solve(self, p, style):
        rest, D, P = self.rest, {}, {}
        D["Root"], P["Root"] = Quaternion(), rest["Root"][0].copy()

        def child(name, q, world=False):
            par = self.parent[name]
            D[name] = q if world else D[par] @ q
            P[name] = P[par] + D[par] @ (rest[name][0] - rest[par][0])

        child("Hips", euler(p["hrx"], p["hry"], p["hrz"]))
        P["Hips"] += Vector((p["hx"], p["hy"], p["hz"])) * self.scale
        child("Spine", euler(p["sx"], p["sy"], p["sz"]))
        child("Chest", euler(p["cx"], p["cy"], p["cz"]))
        child("Head", euler(p["nx"], p["ny"], p["nz"]))

        def legs(q):
            for k, sg in SIGN.items():
                yaw = rot(Z, sg * q["yaw" + k] + p["hrz"] * .35)
                child("Thigh." + k, yaw @ rot(Y, -sg * q["ab" + k]) @ rot(X, -q["th" + k]), True)
                child("Shin." + k, yaw @ rot(Y, -sg * q.get("sab" + k, q["ab" + k] * .4)) @ rot(X, -q["sh" + k]), True)
                child("Foot." + k, yaw @ rot(Y, -sg * q.get("fab" + k, q["ab" + k] * .20)) @ rot(X, -q.get("ft" + k, 0.0)), True)

        def low(k):
            n = "Foot." + k
            return min((P[n] + D[n] @ (v - rest[n][0])).z for v in self.soles[k])

        q = dict(p)
        legs(q)
        if p["plant"] > .5:
            # Os dois pés no chão: afasta a coxa da perna que chega mais abaixo.
            for _ in range(40):
                gap = low("L") - low("R")
                if abs(gap) < 1e-4:
                    break
                k = "R" if gap > 0 else "L"
                th = q["th" + k]
                away = 1 if th > 0 or (th == 0 and k == "L") else -1
                reach = .42 * self.scale * max(.10, math.sin(math.radians(abs(th))))
                q["th" + k] += away * min(5, math.degrees(abs(gap) / reach) * .8)
                legs(q)
        ground = min(low("L"), low("R"))
        for n in P:
            if n != "Root":
                P[n].z -= ground

        weapon_fk = euler(-p["wp"], 0, p["wy"]) @ rot(Y, p["wr"])
        weapon = weapon_fk
        grip = None
        ik_w = 0.0
        support_off = None
        if "gx" in p:
            # Adereço ancorado ao peito (rifle do raider) ou ao mundo (cajado).
            ik_w = p.get("ik", 1.0)
            g = Vector((p["gx"], p["gy"], p["gz"])) * self.scale
            if style.get("anchor") == "world":
                grip = g
            else:
                grip = P["Chest"] + D["Chest"] @ (g - rest["Chest"][0])
                weapon = weapon_fk.slerp(D["Chest"] @ weapon_fk, ik_w)
            if "support" in style:
                support_off = Vector(style["support"])
        elif p.get("ik", 0.0) > 1e-4:
            # Pega tática a duas mãos em espaço do peito, proporcional à altura do ombro e ao braço.
            ik_w = p["ik"]
            sh_r = rest["UpperArm.R"][0]
            arm_len = (rest["Forearm.R"][0] - sh_r).length + (self.palm["R"] - rest["Forearm.R"][0]).length
            k_arm = arm_len / (.527 * self.scale)
            rel = Vector((p["rgx"] * k_arm * self.scale, p["rgy"] * k_arm * self.scale,
                          (sh_r.z - rest["Chest"][0].z) + p["rgz"] * k_arm * self.scale))
            grip = P["Chest"] + D["Chest"] @ rel
            weapon = weapon_fk.slerp(D["Chest"] @ weapon_fk, ik_w)
            if p.get("sup", 0.0) > 1e-4:
                support_off = Vector((p.get("supx", 0.0), p.get("supy", 0.0), p.get("supz", 0.0))) * k_arm

        for k, sg in SIGN.items():
            up, fo = "UpperArm." + k, "Forearm." + k
            shoulder = P["Chest"] + D["Chest"] @ (rest[up][0] - rest["Chest"][0])
            # Pose FK de base
            q_up_fk = D["Chest"] @ (rot(Z, sg * p["tw" + k]) @ rot(Y, -sg * p["ad" + k]) @ rot(X, -p["fl" + k]))
            s0, e0, w0 = rest[up][0], rest[fo][0], rest[fo][1]
            hinge = (e0 - s0).cross(w0 - e0).normalized()
            q_fo_fk = q_up_fk @ Quaternion(hinge, math.radians(p["el" + k]))

            target = None
            if grip is not None and ik_w > 1e-4 and (k == "R" or support_off is not None):
                off = support_off if k == "L" else Vector(style.get("grip", (0, 0, 0)))
                target = grip + weapon @ (off * self.scale)
            if target is not None:
                pole = D["Chest"] @ Vector((sg * p.get("pole" + k, .55), .45, -.8))
                a, b = self.ik(k, shoulder, target, pole)
                if ik_w < .999:
                    a = q_up_fk.slerp(a, ik_w)
                    b = q_fo_fk.slerp(b, ik_w)
                child(up, a, True)
                child(fo, b, True)
            else:
                child(up, q_up_fk, True)
                child(fo, q_fo_fk, True)
            child("Hand." + k, Quaternion())
        palm = P["Forearm.R"] + D["Forearm.R"] @ (self.palm["R"] - rest["Forearm.R"][0])
        D["Arm.R"] = weapon
        P["Arm.R"] = palm + weapon @ (rest["Arm.R"][0] - rest["Arm.R"][1])
        return D, P


# ---------------------------------------------------------------------------
# Marcha: curvas de coxa, joelho e pé em oito fases a partir do contacto do calcanhar
# ---------------------------------------------------------------------------
GAITS = {
    "human": dict(
        hip=(30, 22, 5, -12, -24, -6, 24, 36),
        knee=(8, 22, 12, 6, 24, 62, 72, 26),
        foot=(18, 0, 0, -6, -32, -22, -6, 12),
    ),
    "shamble": dict(
        hip=(17, 15, 8, 0, -8, -3, 12, 19),
        knee=(6, 15, 13, 10, 17, 40, 43, 20),
        foot=(8, 0, 0, -3, -14, -12, -4, 4),
    ),
    "drag": dict(
        hip=(8, 7, 3, -4, -14, -15, -4, 6),
        knee=(4, 8, 7, 5, 9, 17, 15, 7),
        foot=(4, 0, 0, -2, -8, -6, -2, 2),
    ),
    "heavy": dict(
        hip=(20, 19, 11, 1, -10, -3, 20, 26),
        knee=(8, 20, 17, 11, 18, 44, 56, 27),
        foot=(12, 0, 0, -4, -22, -16, -4, 8),
    ),
    "run": dict(
        hip=(33, 23, 4, -13, -25, -6, 34, 46),
        knee=(17, 33, 28, 15, 18, 68, 92, 52),
        foot=(8, 0, -6, -24, -32, -24, -8, 6),
    ),
    "sprint": dict(
        hip=(38, 22, -2, -24, -30, -2, 44, 48),
        knee=(24, 42, 24, 12, 46, 94, 96, 44),
        foot=(6, 0, -10, -34, -38, -28, -10, 4),
    ),
    "crouch": dict(
        hip=(50, 46, 30, 12, -10, 10, 40, 52),
        knee=(50, 58, 58, 48, 42, 80, 86, 62),
        foot=(8, 0, 0, -10, -34, -26, -12, 4),
    ),
}


def walk(t, st):
    """Passada bípede: anca, contra-rotação do peito, joelhos, rolamento de pé e braços com atraso natural."""
    p = {}
    amp = st.get("amp", 1)
    for k, off in (("L", 0), ("R", .5)):
        g = GAITS[st.get("gait" + k, st.get("gait", "human"))]
        ph = t + off
        hip = periodic(g["hip"], ph) * amp
        p["th" + k] = hip + st.get("crouch", 0) * .5
        p["sh" + k] = p["th" + k] - periodic(g["knee"], ph) * amp - st.get("crouch", 0)
        p["ft" + k] = periodic(g["foot"], ph) * amp
        p["ab" + k] = st.get("wide", 1.5)
        p["yaw" + k] = st.get("toe", 5)
    c, s = math.cos(math.tau * t), math.sin(math.tau * t)
    c2 = math.cos(2 * math.tau * t)
    s2 = math.sin(2 * math.tau * t)
    tw = st.get("twist", 8)
    # Perna esquerda à frente: anca roda para -X e o peito contraria.
    p.update(
        plant=0, hx=.020 * s * st.get("sway", 1), hrz=-tw * c, hry=-st.get("roll", 3.6) * s,
        sy=st.get("roll", 3.6) * .72 * s, sz=tw * .9 * c, cz=tw * 1.1 * c, cy=st.get("roll", 3.6) * .55 * s,
        nz=-tw * .85 * c, ny=-st.get("roll", 3.6) * .35 * s,
    )
    p["hrx"] = st.get("pitch", 0) + 1.6 * c2
    lean, base = st.get("lean", 4), st["base"]
    p["sx"] = lean * .5 - 1.4 * c2 + .6 * s2
    p["cx"] = lean * .5 - 1.0 * c2 + .4 * s2
    p["nx"] = base["nx"] - lean * .65 + 1.8 * c2 - p["hrx"] * .7
    arm = st.get("arm", 24)
    # Atraso de fase (~28°) no antebraço para gerar follow-through orgânico em vez de pêndulo rígido.
    c_lag = math.cos(math.tau * (t - .08))
    for k, sg in (("L", -1), ("R", 1)):
        a = sg * c
        al = sg * c_lag
        scale = st.get("arm" + k, 1)
        p["fl" + k] = base["fl" + k] + arm * a * scale
        p["el" + k] = base["el" + k] + st.get("elbow", 16) * max(0, al + .45) * scale
    p["wp"] = base["wp"] + 6 * c_lag
    return p


# ---------------------------------------------------------------------------
# Personalidades
# ---------------------------------------------------------------------------
def osc(t, k=1, ph=0.0):
    return math.sin(math.tau * (k * t + ph))


def breathe(base, t, chest=1.6, sway=.007, head=3.0, arms=1.2):
    """Respiração, transferência de peso e olhar atento."""
    b, w = osc(t, 1, -.25), osc(t, 1)
    look = osc(t, 1, .1) + .35 * osc(t, 2, .3)
    p = dict(base)
    p["cx"] += -chest * b
    p["sx"] += chest * .35 * b
    p["nx"] += chest * .7 * b
    p["hx"] += sway * w
    p["hry"] += sway * 130 * w
    p["sy"] -= sway * 95 * w
    # As coxas acompanham a anca para os pés não deslizarem.
    slide = math.degrees(sway * w / .44)
    p["abL"] += -slide
    p["abR"] += slide
    p["nz"] += head * look
    p["cz"] += head * .15 * look
    for k in "LR":
        p["ad" + k] += arms * .8 * b
        p["fl" + k] += arms * .6 * b
        p["el" + k] += arms * b
    return p


SURVIVOR = {**NEUTRAL, "sx": 2, "cx": 1, "wp": -22, "wy": 8, "adR": 8, "elR": 26, "flR": 8, "elL": 10}
FEMALE = {**SURVIVOR, "abL": 1, "abR": 1.5, "adL": 4, "adR": 9, "hry": -1.5, "sy": 1.2}


def strike(base, f):
    """Golpe corpo a corpo: ergue a arma sobre o ombro direito, roda o tronco e descarrega em arco descendente."""
    return keyed([
        (0, "lin", {}),
        (5, "io", dict(hrz=-14, sz=-12, cz=-20, sx=-3, cx=-5, nz=24, nx=3, hy=.03,
                       flR=104, adR=28, elR=56, twR=-8, flL=42, adL=10, elL=46,
                       thL=10, shL=0, thR=0, shR=-10, wp=52, wy=8, wr=-10)),
        (9, "in", dict(hrz=14, sz=12, cz=26, sx=10, cx=10, nz=-30, nx=-12, hy=-.06,
                       flR=76, adR=-8, elR=14, twR=14, flL=-24, adL=12, elL=48,
                       thL=28, shL=-2, thR=-14, shR=-26, wp=-16, wy=22, wr=18)),
        (12, "out", dict(hrz=15, sz=13, cz=28, sx=11, cx=11, nz=-32, nx=-12, hy=-.055,
                         flR=52, adR=-14, elR=24, twR=18, flL=-26, adL=12, elL=50,
                         thL=28, shL=-2, thR=-14, shR=-26, wp=-36, wy=30, wr=22)),
        (18, "io", {}),
    ], f, base)


Z_A = {**NEUTRAL, "sx": 9, "cx": 13, "cy": -7, "sy": -4, "nx": 2, "ny": -13, "nz": 7, "hry": 3,
       "flL": 32, "elL": 38, "adL": 6, "flR": 12, "elR": 14, "adR": 5, "thL": 9, "shL": -1, "thR": -7, "shR": -2, "yawR": 20}
Z_B = {**NEUTRAL, "sx": 15, "cx": 20, "nx": -20, "ny": 5, "cy": 3, "flL": 20, "elL": 30, "adL": 13, "flR": 26, "elR": 22, "adR": 15,
       "thL": 13, "shL": -3, "thR": -9, "shR": -3, "abL": 6, "abR": 6, "yawL": 12, "yawR": 12}
Z_C = {**NEUTRAL, "sx": 14, "cx": 18, "nx": -24, "nz": 0, "flL": 38, "elL": 62, "adL": 14, "flR": 24, "elR": 74, "adR": 15,
       "thL": 24, "shL": -4, "thR": -14, "shR": -14, "abL": 4, "abR": 4}
BOSS = {**NEUTRAL, "sx": 7, "cx": 9, "nx": -9, "cy": -3, "flL": 8, "elL": 26, "adL": 9, "flR": 10, "elR": 34, "adR": 13,
        "thL": 9, "shL": 0, "thR": -8, "shR": 0, "abL": 5, "abR": 5, "yawL": 12, "yawR": 14, "wp": -24, "wy": 4}
RAIDER = {**NEUTRAL, "sx": 4, "cx": 5, "nx": -7, "cz": -14, "sz": -6, "nz": 18, "thL": 13, "shL": 0, "thR": -11, "shR": -2,
          "abL": 4, "abR": 5, "yawR": 18, "gx": -.085, "gy": -.235, "gz": 1.285, "wp": -20, "wy": 30, "wr": 0,
          "poleL": .5, "poleR": .75}
TRADER = {**NEUTRAL, "sx": 1, "cx": 1, "nx": -2, "flL": 0, "elL": 2, "adL": 6, "flR": 16, "elR": 84, "adR": 4, "twR": -22,
          "sy": -2}
SCAV = {**NEUTRAL, "sx": 5, "cx": 5, "nx": -7, "gx": -.36, "gy": -.27, "gz": 1.17, "wp": 0, "wr": 0, "flL": 5, "elL": 18,
        "thL": 9, "shL": 0, "thR": -8, "shR": -1, "poleR": .6}

BASES = {
    "survivor": SURVIVOR, "survivor_male": SURVIVOR, "survivor_female": FEMALE,
    "zombie_a": Z_A, "zombie_b": Z_B, "zombie_c": Z_C, "boss": BOSS,
    "raider": RAIDER, "trader": TRADER, "scavenger": SCAV,
}


def crouch_stance(base):
    """Agachamento furtivo real: base baixa e escalonada, pé esquerdo plano, calcanhar direito erguido, tronco inclinado e olhar atento."""
    p = dict(base)
    p.update(sx=base["sx"] + 22, cx=base["cx"] + 16, nx=base["nx"] - 30, plant=1, hrz=-6, cz=6, nz=-4)
    p["thL"], p["shL"], p["ftL"] = 56, -8, 0
    p["thR"], p["shR"], p["ftR"] = 36, -42, -22
    p["abL"], p["abR"] = base.get("abL", 2) + 3, base.get("abR", 2) + 4
    p["yawL"], p["yawR"] = base.get("yawL", 6) + 2, base.get("yawR", 6) + 10
    p["flL"] = base["flL"] + 14
    p["adL"] = base["adL"] + 12
    p["elL"] = base["elL"] + 46
    p["flR"] = base["flR"] + 8
    p["adR"] = base["adR"] + 10
    p["elR"] = base["elR"] + 38
    p["wp"] = -14
    p["wy"] = 10
    return p


def run(base, t):
    """Corrida atlética: braços simétricos a bombear, contra-rotação viva, contacto elástico e impulso real na ponta do pé."""
    w = walk(t, dict(base=base, gait="sprint", twist=14, roll=4.2, sway=1.1, wide=3.0, toe=4, lean=16,
                     arm=40, armL=1.0, armR=1.0, elbow=20, pitch=5))
    c = math.cos(math.tau * t)
    c_lag = math.cos(math.tau * (t - .08))
    # Ambos os braços bombeiam simetricamente com cotovelos fletidos a ~80-95°.
    w["flL"] = 4 - 40 * c
    w["elL"] = 80 + 18 * max(0, -c_lag + .15)
    w["adL"] = base["adL"] + 4
    w["flR"] = 4 + 40 * c
    w["elR"] = 80 + 18 * max(0, c_lag + .15)
    w["adR"] = base["adR"] + 5
    w["wp"] = -18 + 14 * c_lag
    w["wy"] = base["wy"] + 4
    w["sx"] += 7
    w["cx"] += 6
    w["nx"] -= 13
    return {**base, **w}


def stab(base, f):
    """Facada: recolhe o cotovelo direito junto às costelas, avança em estocada nivelada e recupera."""
    return keyed([
        (0, "lin", {}),
        (4, "io", dict(hrz=-14, sz=-10, cz=-18, nz=22, sx=base["sx"] - 2, cx=base["cx"] - 2, hy=.03,
                       flR=-22, adR=14, elR=104, twR=-8, wp=4, wy=4, wr=0,
                       flL=46, adL=-4, elL=74, thL=10, shL=0, thR=-2, shR=-10)),
        (7, "in", dict(hrz=14, sz=12, cz=24, nz=-26, sx=base["sx"] + 8, cx=base["cx"] + 8, nx=base["nx"] - 10, hy=-.065,
                       flR=88, adR=-8, elR=6, twR=10, wp=-2, wy=8, wr=6,
                       flL=-14, adL=8, elL=62, thL=26, shL=-2, thR=-14, shR=-26)),
        (10, "out", dict(hrz=14, sz=12, cz=25, nz=-27, sx=base["sx"] + 8, cx=base["cx"] + 8, nx=base["nx"] - 10, hy=-.06,
                         flR=84, adR=-10, elR=10, twR=12, wp=-6, wy=12, wr=10,
                         flL=-16, adL=8, elL=64, thL=26, shL=-2, thR=-14, shR=-26)),
        (16, "io", {}),
    ], f, base)


def shoot(base, f, heavy=False):
    """Disparo com ritmo completo: apontar, pausa na mira, disparar com recuo, manter mira e voltar a Idle."""
    if "gx" in base:
        # Raider e Scavenger já têm o seu próprio ponto de pega em `base`.
        return keyed([
            (0, "lin", {}),
            (5, "io", dict(wp=4, sx=base["sx"] + 2, cx=base["cx"] + 1)),
            (8, "lin", dict(wp=4, sx=base["sx"] + 2, cx=base["cx"] + 1)),
            (11 if heavy else 10, "out", dict(wp=12 if heavy else 9, sx=base["sx"] - 4, cx=base["cx"] - 4, hy=.03)),
            (19 if heavy else 16, "io", dict(wp=4, sx=base["sx"] + 2, cx=base["cx"] + 1)),
            (28 if heavy else 24, "io", {}),
        ], f, base)
    if not heavy:
        aim = dict(
            ik=1.0, rgx=-.095, rgy=-.275, rgz=-.055, sup=1.0, supx=.012, supy=-.115, supz=-.010,
            poleL=.45, poleR=.65,
            hrz=-6, sz=-6, cz=-14, nz=24, sx=base["sx"] + 3, cx=base["cx"] + 3, nx=base["nx"] - 4, hy=-.015,
            wp=0, wy=26, wr=0, thL=18, shL=-2, thR=-8, shR=-14,
        )
        # Micro-respiração na mira (nunca congelado em estátua) e absorção de recuo na anca.
        aim_settle = {**aim, "rgz": -.051, "cx": base["cx"] + 2.2, "wp": 0.6}
        aim_hold = {**aim, "rgz": -.058, "cx": base["cx"] + 3.6, "wp": -0.5}
        rest_ik = dict(ik=0.0, rgx=-.095, rgy=-.275, rgz=-.055, sup=1.0, supx=.012, supy=-.115, supz=-.010)
        return keyed([
            (0, "lin", rest_ik),
            (5, "io", aim),
            (8, "io", aim_settle),
            (10, "out", {**aim, "rgy": -.238, "rgz": -.034, "wp": 8, "hrx": -2.5, "sx": base["sx"] + 0.5,
                         "cx": base["cx"] - 1.5, "nx": base["nx"] - 1, "hy": .012}),
            (12, "io", aim),
            (15, "io", aim_hold),
            (17, "io", aim_settle),
            (24, "io", rest_ik),
        ], f, base)
    aim = dict(
        ik=1.0, rgx=-.105, rgy=-.215, rgz=-.055, sup=1.0, supx=.000, supy=-.320, supz=.010,
        poleL=.45, poleR=.72,
        hrz=-8, sz=-8, cz=-18, nz=32, sx=base["sx"] + 5, cx=base["cx"] + 4, nx=base["nx"] - 5, hy=-.02,
        wp=0, wy=34, wr=0, thL=22, shL=-2, thR=-12, shR=-18,
    )
    aim_settle = {**aim, "rgz": -.051, "cx": base["cx"] + 3.2, "wp": 0.8}
    rest_ik = dict(ik=0.0, rgx=-.105, rgy=-.215, rgz=-.055, sup=1.0, supx=.000, supy=-.320, supz=.010)
    return keyed([
        (0, "lin", rest_ik),
        (5, "io", aim),
        (8, "io", aim_settle),
        (11, "out", {**aim, "rgy": -.160, "rgz": -.026, "wp": 12, "hrx": -4.0, "sx": base["sx"] - 1,
                     "cx": base["cx"] - 3, "nx": base["nx"] + 2, "hy": .030, "thR": -16, "shR": -24}),
        (14, "io", aim),
        # Bomba envolve tronco, ombro e mão direita — não só o antebraço esquerdo.
        (17, "io", {**aim, "rgy": -.204, "rgz": -.064, "wp": 4, "wr": -5, "cz": -14, "sx": base["sx"] + 6,
                    "supy": -.230}),
        (20, "io", {**aim, "rgy": -.222, "rgz": -.052, "wp": -1, "wr": 2, "cz": -19}),
        (28, "io", rest_ik),
    ], f, base)


def crouch_walk(base, t):
    """Marcha furtiva agachada: passada real com extensão da perna de trás e impulso de ponta, transferência de peso e braços soltos."""
    w = walk(t, dict(base=base, gait="crouch", twist=11, roll=4.0, sway=1.5, wide=3.5, toe=6, lean=16,
                     arm=18, armL=1.0, armR=1.0, elbow=14, pitch=-2))
    c = math.cos(math.tau * t)
    c_lag = math.cos(math.tau * (t - .08))
    c2 = math.cos(2 * math.tau * t)
    w["sx"] = base["sx"] + 16 - 1.6 * c2
    w["cx"] = base["cx"] + 15 - 1.2 * c2
    w["nx"] = base["nx"] - 26 + 2.0 * c2
    # Braços relaxados mais baixos e assimétricos em oposição às pernas (sem postura T-Rex).
    w["flL"] = 10 - 18 * c
    w["adL"] = base["adL"] + 11
    w["elL"] = 42 + 16 * max(0, -c_lag + .3)
    w["flR"] = 8 + 18 * c
    w["adR"] = base["adR"] + 10
    w["elR"] = 40 + 16 * max(0, c_lag + .3)
    w["wp"] = -14 + 8 * c_lag
    w["wy"] = 10
    return {**base, **w}


def jump_pose(base, f):
    """Salto atlético: antecipação profunda com braços atrás, impulsão nas pontas, voo assimétrico natural, preparação e aterragem elástica."""
    return keyed([
        (0, "lin", {}),
        # Antecipação / compressão: joelhos fletidos, tronco inclinado, ambos os braços puxados atrás para ganhar balanço.
        (3, "io", dict(sx=base["sx"] + 20, cx=base["cx"] + 14, nx=base["nx"] - 24, hy=.025,
                       thL=54, shL=-14, ftL=0, thR=46, shR=-16, ftR=0, plant=1,
                       abL=base["abL"] + 3, abR=base["abR"] + 3, yawL=base["yawL"] + 2, yawR=base["yawR"] + 4,
                       flL=-36, adL=12, elL=34, flR=-30, adR=12, elR=36, wp=-34, wy=8)),
        # Impulsão explosiva: extensão da perna traseira na ponta do pé, joelho da frente a subir, braços a projetar para cima/fora.
        (5, "out", dict(sx=base["sx"] - 4, cx=base["cx"] - 4, nx=base["nx"] + 4, hy=-.025, hrz=-6, cz=6, nz=-4,
                        thL=38, shL=-16, ftL=-20, thR=-12, shR=-26, ftR=-36, plant=0,
                        flL=56, adL=18, elL=62, flR=30, adR=16, elR=66, wp=-14, wy=10)),
        # Vértice no ar: silhueta atlética assimétrica (joelho esquerdo alto à frente, perna direita recolhida atrás, pés soltos, braços abertos em equilíbrio).
        (9, "io", dict(sx=base["sx"] + 6, cx=base["cx"] + 4, nx=base["nx"] - 6, hrz=6, cz=-8, nz=8,
                       thL=56, shL=-44, ftL=-26, thR=10, shR=-72, ftR=-34, plant=0,
                       abL=base["abL"] + 4, abR=base["abR"] + 4,
                       flL=32, adL=24, elL=76, flR=-12, adR=22, elR=72, wp=-18, wy=10)),
        # Descida: pernas abrem para baixo prontas a receber o chão, braços descem lateralmente para estabilidade.
        (12, "in", dict(sx=base["sx"] + 10, cx=base["cx"] + 6, nx=base["nx"] - 10, hrz=2, cz=-2, nz=2,
                        thL=32, shL=-6, ftL=-16, thR=14, shR=-20, ftR=-18, plant=0,
                        abL=base["abL"] + 3, abR=base["abR"] + 3,
                        flL=12, adL=24, elL=42, flR=6, adR=20, elR=46, wp=-20, wy=10)),
        # Impacto / amortecimento: pés planos assentes, flexão profunda de joelhos e ancas, braços compensam atrás.
        (14, "out", dict(sx=base["sx"] + 20, cx=base["cx"] + 14, nx=base["nx"] - 24, hy=.02,
                         thL=56, shL=-14, ftL=0, thR=48, shR=-16, ftR=0, plant=1,
                         abL=base["abL"] + 4, abR=base["abR"] + 4, yawL=base["yawL"] + 3, yawR=base["yawR"] + 5,
                         flL=-14, adL=16, elL=48, flR=-8, adR=16, elR=50, wp=-22, wy=10)),
        # Recuperação elástica para de pé.
        (16, "io", dict(sx=base["sx"] + 8, cx=base["cx"] + 5, nx=base["nx"] - 9,
                        thL=24, shL=-5, ftL=0, thR=18, shR=-6, ftR=0, plant=1,
                        flL=4, adL=8, elL=24, flR=4, adR=9, elR=26, wp=-22, wy=8)),
        (18, "io", {}),
    ], f, base)


def jump_land_pose(base, f):
    """Receção elástica da aterragem para personagens procedurais (zombies e NPCs)."""
    return keyed([
        (0, "lin", dict(sx=base["sx"] + 10, cx=base["cx"] + 6, nx=base["nx"] - 10,
                        thL=30, shL=-8, ftL=0, thR=24, shR=-10, ftR=0, plant=1,
                        flL=10, adL=18, elL=42, flR=8, adR=16, elR=44)),
        (4, "out", dict(sx=base["sx"] + 20, cx=base["cx"] + 14, nx=base["nx"] - 24, hy=.02,
                        thL=54, shL=-14, ftL=0, thR=46, shR=-16, ftR=0, plant=1,
                        flL=-12, adL=16, elL=48, flR=-6, adR=16, elR=50)),
        (9, "io", dict(sx=base["sx"] + 8, cx=base["cx"] + 5, nx=base["nx"] - 9,
                       thL=22, shL=-5, ftL=0, thR=16, shR=-6, ftR=0, plant=1,
                       flL=4, adL=8, elL=22, flR=4, adR=9, elR=24)),
        (14, "io", {}),
    ], f, base)


def zombie_swipe(base, f, reach=122, dive=16, claws=0):
    return keyed([
        (0, "lin", {}),
        (4, "io", dict(sx=-4, cx=-9, nx=-14, ny=8, hy=.03, flL=66, elL=88, adL=22, flR=52, elR=98, adR=26, cz=-10, thL=6, shL=-6)),
        (8, "in", dict(sx=dive + 4, cx=dive + 6, nx=-dive - 14, ny=-6, hy=-.07, flL=reach, elL=10, adL=-1, flR=reach + 8 + claws, elR=14, adR=-3,
                       cz=9, thL=26, shL=-3, thR=-10, shR=-30)),
        (11, "out", dict(sx=dive + 7, cx=dive + 9, nx=-dive - 16, ny=-9, hy=-.07, flL=reach - 26, elL=26, adL=-4, flR=reach - 34, elR=30, adR=-6,
                         cz=14, thL=26, shL=-3, thR=-10, shR=-30)),
        (18, "io", {}),
    ], f, base)


def pose(kind, clip, f):
    """Parâmetros da pose de `kind` no fotograma `f` do `clip`."""
    t = f / LENGTH[clip]
    if clip in ("CrouchIdle", "CrouchWalk", "Jump", "JumpLand", "Run", "AttackStab", "AttackShoot", "AttackShotgun"):
        base = BASES[kind]
        if clip == "CrouchIdle":
            return breathe(crouch_stance(base), t, chest=1.5, sway=.004, head=4, arms=1.4)
        if clip == "CrouchWalk":
            return crouch_walk(base, t)
        if clip == "Jump":
            return jump_pose(base, f)
        if clip == "JumpLand":
            return jump_land_pose(base, f)
        if clip == "Run":
            return run(base, t)
        if clip == "AttackStab":
            return stab(base, f)
        return shoot(base, f, heavy=clip == "AttackShotgun")
    if kind in ("survivor", "survivor_male", "survivor_female"):
        base = FEMALE if kind == "survivor_female" else SURVIVOR
        if clip == "Idle":
            return breathe(base, t, head=5)
        if clip == "Walk":
            fem = kind == "survivor_female"
            w = walk(t, dict(base=base, twist=10 if fem else 9, roll=5.0 if fem else 3.8, sway=1.35 if fem else 1.2,
                             wide=0.5 if fem else 1.5, arm=26, armL=1.0, armR=1.0, elbow=18, lean=5))
            c_lag = math.cos(math.tau * (t - .08))
            # Ambos os braços balançam naturalmente em oposição às pernas; o antebraço atrasa ~28°.
            w["flL"] = 2 - 26 * math.cos(math.tau * t)
            w["elL"] = 10 + 18 * max(0, -c_lag + .45)
            w["flR"] = 2 + 26 * math.cos(math.tau * t)
            w["elR"] = 10 + 18 * max(0, c_lag + .45)
            w["adR"] = base["adR"] - 3
            w["wp"] = base["wp"] + 10 * c_lag
            w["wy"] = base["wy"] + 2
            return {**base, **w}
        return strike(base, f)

    if kind == "zombie_a":
        if clip == "Idle":
            p = breathe(Z_A, t, chest=2.4, sway=.012, head=2, arms=3)
            p["ny"] += 5 * osc(t, 1, .15) + 2.5 * osc(t, 3)
            p["nx"] += 4 * osc(t, 2, .1)
            p["cy"] += 3 * osc(t, 1, .05)
            p["flL"] += 5 * osc(t, 1, .3)
            return p
        if clip == "Walk":
            w = walk(t, dict(base=Z_A, gaitL="shamble", gaitR="drag", twist=6, roll=6, sway=1.8, wide=2, toe=8, lean=23, arm=9, elbow=5))
            w["yawR"] = 24
            w["cy"] += Z_A["cy"] - 3
            w["sy"] += Z_A["sy"]
            w["ny"] += Z_A["ny"] + 5 * osc(t, 1, .2)
            w["nx"] += 5 + 5 * osc(t, 1, .4)
            return {**Z_A, **w}
        return zombie_swipe(Z_A, f)

    if kind == "zombie_b":
        if clip == "Idle":
            p = breathe(Z_B, t, chest=3.4, sway=.014, head=3, arms=3.5)
            p["ny"] += 4 * osc(t, 1, .4)
            p["cz"] += 3 * osc(t, 1, .2)
            return p
        if clip == "Walk":
            w = walk(t, dict(base=Z_B, gaitL="heavy", gaitR="shamble", amp=.82, twist=9, roll=7, sway=2.3, wide=6, toe=13, lean=34, arm=13, elbow=6,
                             crouch=5))
            w["nx"] += 9
            return {**Z_B, **w}
        return keyed([
            (0, "lin", {}),
            (4, "io", dict(sx=-2, cx=-6, nx=-8, hy=.04, flL=128, elL=62, adL=22, flR=134, elR=58, adR=24, thL=8, shL=-9)),
            (8, "in", dict(sx=25, cx=30, nx=-34, hy=-.07, flL=104, elL=10, adL=3, flR=100, elR=12, adR=4, thL=30, shL=-6, thR=-6, shR=-32)),
            (11, "out", dict(sx=28, cx=33, nx=-37, hy=-.07, flL=62, elL=18, adL=4, flR=58, elR=20, adR=5, thL=30, shL=-6, thR=-6, shR=-32)),
            (18, "io", {}),
        ], f, Z_B)

    if kind == "zombie_c":
        if clip == "Idle":
            p = breathe(Z_C, t, chest=3.0, sway=.008, head=5, arms=3)
            twitch = max(0, osc(t, 1, -.55)) ** 8
            p["nz"] += 13 * twitch
            p["ny"] += 9 * twitch - 3 * osc(t, 2)
            p["elL"] += 4 * osc(t, 3)
            p["elR"] += 4 * osc(t, 3, .4)
            return p
        if clip == "Walk":
            w = walk(t, dict(base=Z_C, gait="run", twist=11, roll=4, sway=.8, wide=0, toe=3, lean=40, arm=43, elbow=20, pitch=4))
            w["nx"] += 6
            w["flL"] += 4
            w["flR"] += 12
            w["elL"] += 12
            return {**Z_C, **w}
        return zombie_swipe(Z_C, f, reach=134, dive=17, claws=8)

    if kind == "boss":
        if clip == "Idle":
            p = breathe(BOSS, t, chest=3.2, sway=.012, head=4, arms=2.4)
            p["wp"] += 4 * osc(t, 1, .2)
            return p
        if clip == "Walk":
            w = walk(t, dict(base=BOSS, gait="heavy", twist=8, roll=6, sway=2.2, wide=4.5, toe=12, lean=18, arm=13, elbow=6, crouch=3))
            return {**BOSS, **w}
        return keyed([
            (0, "lin", {}),
            (5, "io", dict(hrz=-8, sz=-8, cz=-14, sx=-6, cx=-10, nx=4, nz=18, hy=.05, flR=158, elR=62, adR=16, flL=46, elL=48, adL=16,
                           wp=128, wy=0, thL=10, shL=0, thR=2, shR=-10)),
            (9, "in", dict(hrz=8, sz=9, cz=17, sx=22, cx=23, nx=-24, nz=-18, hy=-.07, flR=64, elR=6, adR=-8, flL=-18, elL=40, adL=16,
                           wp=-44, wy=5, thL=31, shL=0, thR=-10, shR=-30)),
            (12, "out", dict(hrz=9, sz=10, cz=20, sx=25, cx=26, nx=-28, nz=-20, hy=-.07, flR=47, elR=8, adR=-12, flL=-20, elL=42, adL=16,
                             wp=-62, wy=6, thL=31, shL=0, thR=-10, shR=-30)),
            (18, "io", {}),
        ], f, BOSS)

    if kind == "raider":
        if clip == "Idle":
            p = breathe(RAIDER, t, chest=1.5, sway=.006, head=9)
            p["wp"] += 1.8 * osc(t, 1, .1)
            p["wy"] += 2.5 * osc(t, 1, .35)
            return p
        if clip == "Walk":
            w = walk(t, dict(base=RAIDER, twist=6, roll=2.6, lean=10, crouch=4, wide=2, toe=8))
            w["cz"] = w["cz"] * .9 + RAIDER["cz"]
            w["sz"] += RAIDER["sz"]
            w["nz"] += RAIDER["nz"]
            w["wp"] = RAIDER["wp"] + 2 * osc(t, 2)
            w["gz"] = RAIDER["gz"] + .007 * osc(t, 2, .1)
            return {**RAIDER, **w}
        # Leva a arma à cara, dispara no fotograma 7 e absorve dois coices.
        aim = dict(gx=-.105, gy=-.300, gz=1.425, wp=5, wy=20, cz=-14, sz=-6, nz=17, nx=2, ny=-7, sx=7, cx=4, thL=20, shL=-1, thR=-7, shR=-18, hy=-.02)
        return keyed([
            (0, "lin", {}),
            (5, "io", aim),
            (6, "io", {**aim, "sx": 8}),
            (7, "out", {**aim, "gy": -.258, "gz": 1.440, "wp": 13, "cx": 0, "sx": 4, "nx": 0, "cz": -18}),
            (9, "io", {**aim, "gz": 1.427}),
            (11, "out", {**aim, "gy": -.268, "gz": 1.436, "wp": 11, "cx": 1, "sx": 5, "cz": -17}),
            (13, "io", aim),
            (18, "io", {}),
        ], f, RAIDER)

    if kind == "trader":
        if clip == "Idle":
            p = breathe(TRADER, t, chest=1.5, sway=.009, head=9)
            p["elR"] += 9 * osc(t, 2, .2) * max(0, osc(t, 1))
            return p
        if clip == "Walk":
            w = walk(t, dict(base=TRADER, twist=6, roll=3.4, lean=3, arm=16, armL=.35, armR=.5, elbow=5, toe=9))
            w["sy"] += TRADER["sy"]
            w["elL"] = 2
            return {**TRADER, **w}
        return keyed([
            (0, "lin", {}),
            (4, "io", dict(sz=-8, cz=-12, nz=15, sx=-2, flR=10, elR=112, adR=16, thL=6)),
            (8, "in", dict(sz=8, cz=17, nz=-20, sx=8, cx=7, nx=-10, hy=-.04, flR=78, elR=8, adR=-4, twR=0, thL=21, shL=0, thR=-9, shR=-22, flL=-8)),
            (11, "out", dict(sz=9, cz=18, nz=-21, sx=8, cx=8, nx=-11, hy=-.04, flR=72, elR=14, adR=-4, twR=0, thL=21, shL=0, thR=-9, shR=-22, flL=-9)),
            (18, "io", {}),
        ], f, TRADER)

    if kind == "scavenger":
        if clip == "Idle":
            return breathe(SCAV, t, chest=1.9, sway=.010, head=8, arms=1.5)
        if clip == "Walk":
            w = walk(t, dict(base=SCAV, twist=5, roll=3, lean=11, arm=19, toe=6))
            # O cajado avança com a perna esquerda e apoia o peso na passada.
            c = math.cos(math.tau * t)
            lift = max(0, -math.sin(math.tau * t)) ** 1.5
            w.update(gy=SCAV["gy"] - .13 * c, wp=-10 * c, gz=SCAV["gz"] + .055 * lift)
            return {**SCAV, **w}
        return keyed([
            (0, "lin", {}),
            (4, "io", dict(sz=-10, cz=-14, nz=18, sx=-1, cx=-2, gx=-.34, gy=-.10, gz=1.34, wp=-22, flL=36, elL=42, thL=8)),
            (8, "in", dict(sz=9, cz=17, nz=-22, sx=11, cx=11, nx=-16, hy=-.05, gx=-.10, gy=-.60, gz=1.30, wp=58, flL=-16, elL=36,
                           thL=26, shL=1, thR=-11, shR=-26)),
            (11, "out", dict(sz=10, cz=19, nz=-24, sx=12, cx=12, nx=-17, hy=-.05, gx=-.09, gy=-.60, gz=1.24, wp=68, flL=-18, elL=38,
                             thL=26, shL=1, thR=-11, shR=-26)),
            (18, "io", {}),
        ], f, SCAV)
    raise ValueError(kind)


# Pontos de pega no referencial da arma (x lateral, -y para o cano, z para cima).
STYLES = {
    "raider": dict(support=(0, -.215, .012), anchor="chest"),
    "scavenger": dict(anchor="world"),
}


def skinning(body, kind, soles, clip, f):
    """Função de deformação linear para um fotograma, em coordenadas do corpo sem escala."""
    solver = Solver(body, soles)
    D, P = solver.solve(pose(kind, clip, f), STYLES.get(kind, {}))
    rest = {n: solver.rest[n][0] for n in ORDER}

    def deform(v, w):
        total = sum(w.values())
        return sum(((P[n] + D[n] @ (v * body.scale - rest[n])) * (k / total) for n, k in w.items()), Vector())
    return deform


def animate(arm, body, kind, soles):
    """Grava os onze clips em pistas NLA (híbrido CC0 Quaternius nos sobreviventes + procedural nos restantes)."""
    solver = Solver(body, soles)
    bones = arm.pose.bones
    rest = {n: bones[n].bone.matrix_local.copy() for n in ORDER}
    inverse = {n: m.inverted() for n, m in rest.items()}
    ad = arm.animation_data_create()
    style = STYLES.get(kind, {})
    for pb in bones:
        pb.rotation_mode = "QUATERNION"

    def apply_dp(D, P):
        M = {n: Matrix.Translation(P[n]) @ D[n].to_matrix().to_4x4() @ rest[n].to_3x3().to_4x4() for n in ORDER}
        for n in ORDER:
            par = solver.parent[n]
            local = (inverse[n] @ rest[par] @ M[par].inverted() @ M[n]) if par else inverse[n] @ M[n]
            loc, q, _ = local.decompose()
            pb = bones[n]
            if q.dot(pb.rotation_quaternion) < 0:
                q.negate()
            pb.rotation_quaternion = q
            pb.location = loc if n in ("Hips", "Arm.R") else (0, 0, 0)

    def apply(p):
        apply_dp(*solver.solve(p, style))

    use_ual = kind in UAL.UAL_KINDS
    idle0_dp = None
    for clip, length in LENGTH.items():
        if clip in UAL_ONLY_CLIPS and not use_ual:
            continue  # Trote e pistola só existem nos personagens com retarget UAL (jogáveis).
        action = bpy.data.actions.new(clip)
        ad.action = action
        if use_ual and clip in UAL.CLIP_MAP:
            seq = UAL.retarget_clip(body, soles, clip)
            end_frame = len(seq) - 1
            if clip == "Idle":
                idle0_dp = seq[0]
            for f, (D, P) in enumerate(seq):
                apply_dp(D, P)
                for n in ORDER:
                    if n == "Root":
                        continue
                    bones[n].keyframe_insert("rotation_quaternion", frame=f)
                    if n in ("Hips", "Arm.R"):
                        bones[n].keyframe_insert("location", frame=f)
        else:
            end_frame = length
            one_shot = clip in ("Attack", "AttackStab", "AttackShoot", "AttackShotgun", "Jump", "JumpLand")
            for f in range(length + 1):
                apply(pose(kind, clip, f if one_shot else f % length))
                for n in ORDER:
                    if n == "Root":
                        continue
                    bones[n].keyframe_insert("rotation_quaternion", frame=f)
                    if n in ("Hips", "Arm.R"):
                        bones[n].keyframe_insert("location", frame=f)
        track = ad.nla_tracks.new()
        track.name = clip
        track.mute = True
        track.strips.new(clip, 0, action).frame_end = end_frame
    ad.action = None
    if idle0_dp is not None:
        apply_dp(*idle0_dp)
    else:
        apply(pose(kind, "Idle", 0))
    bpy.context.view_layer.update()
