"""Cinemática e clips `Idle`, `Walk`, `Run`, `Attack*`, `CrouchIdle`, `CrouchWalk` e `Jump` dos dez personagens, a 24 fps.

Uma pose é um dicionário de números. As ancas, o tronco e a cabeça usam graus
relativos ao pai. As pernas usam a inclinação da coxa e da canela no mundo, para
os pés ficarem assentes. Os braços usam flexão ou alvos de mão resolvidos por IK.
`Arm.R` é animado de forma independente e mantém a arma ou o adereço orientado.
"""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector

FPS = 24
LENGTH = {
    "Idle": 48, "Walk": 20, "Run": 16, "Attack": 14, "AttackStab": 12,
    "AttackShoot": 10, "AttackShotgun": 12, "CrouchIdle": 48, "CrouchWalk": 20, "Jump": 18,
}
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
ORDER = ("Root", "Hips", "Spine", "Chest", "Head", "UpperArm.L", "Forearm.L", "UpperArm.R", "Forearm.R",
         "Arm.R", "Thigh.L", "Shin.L", "Thigh.R", "Shin.R")
SIGN = {"L": 1, "R": -1}

# Parâmetros neutros. hx/hy/hz: anca. *x inclina para a frente, *y para +X, *z roda.
NEUTRAL = dict(
    hx=0, hy=0, hz=0, hrx=0, hry=0, hrz=0,
    sx=2, sy=0, sz=0, cx=1, cy=0, cz=0, nx=-3, ny=0, nz=0,
    thL=5, shL=0, abL=3, yawL=6, thR=-5, shR=0, abR=3, yawR=9,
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
    poses = [(k, e, {**base, **p}) for k, e, p in frames]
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

        def low(k):
            n = "Shin." + k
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

        weapon = euler(-p["wp"], 0, p["wy"]) @ rot(Y, p["wr"])
        grip = None
        if "gx" in p:
            # Adereço ancorado ao peito (rifle) ou ao mundo (cajado).
            g = Vector((p["gx"], p["gy"], p["gz"])) * self.scale
            if style.get("anchor") == "world":
                grip = g
            else:
                grip = P["Chest"] + D["Chest"] @ (g - rest["Chest"][0])
                weapon = D["Chest"] @ weapon
        for k, sg in SIGN.items():
            up, fo = "UpperArm." + k, "Forearm." + k
            shoulder = P["Chest"] + D["Chest"] @ (rest[up][0] - rest["Chest"][0])
            target = None
            if grip is not None and (k == "R" or "support" in style):
                off = Vector(style["support"]) if k == "L" else Vector(style.get("grip", (0, 0, 0)))
                target = grip + weapon @ (off * self.scale)
            if target is not None:
                pole = D["Chest"] @ Vector((sg * p.get("pole" + k, .55), .45, -.8))
                a, b = self.ik(k, shoulder, target, pole)
                child(up, a, True)
                child(fo, b, True)
            else:
                child(up, rot(Z, sg * p["tw" + k]) @ rot(Y, -sg * p["ad" + k]) @ rot(X, -p["fl" + k]))
                # O cotovelo roda no seu próprio eixo de dobradiça.
                s0, e0, w0 = rest[up][0], rest[fo][0], rest[fo][1]
                hinge = (e0 - s0).cross(w0 - e0).normalized()
                child(fo, Quaternion(hinge, math.radians(p["el" + k])))
        palm = P["Forearm.R"] + D["Forearm.R"] @ (self.palm["R"] - rest["Forearm.R"][0])
        D["Arm.R"] = weapon
        P["Arm.R"] = palm + weapon @ (rest["Arm.R"][0] - rest["Arm.R"][1])
        return D, P


# ---------------------------------------------------------------------------
# Marcha: curvas de coxa e joelho em oito fases a partir do contacto do calcanhar
# ---------------------------------------------------------------------------
GAITS = {
    "human": dict(hip=(34, 27, 8, -10, -26, -10, 28, 42), knee=(8, 22, 16, 6, 20, 58, 80, 40)),
    "shamble": dict(hip=(17, 15, 8, 0, -8, -3, 12, 19), knee=(6, 15, 13, 10, 17, 40, 43, 20)),
    "drag": dict(hip=(8, 7, 3, -4, -14, -15, -4, 6), knee=(4, 8, 7, 5, 9, 17, 15, 7)),
    "heavy": dict(hip=(20, 19, 11, 1, -10, -3, 20, 26), knee=(8, 20, 17, 11, 18, 44, 56, 27)),
    "run": dict(hip=(33, 23, 4, -13, -25, -6, 34, 46), knee=(17, 33, 28, 15, 18, 68, 92, 52)),
    "sprint": dict(hip=(42, 30, 6, -18, -34, -10, 44, 58), knee=(14, 34, 28, 14, 20, 76, 104, 58)),
}


def walk(t, st):
    """Passada bípede: anca, contra-rotação do peito, joelhos e braços opostos."""
    p = {}
    amp = st.get("amp", 1)
    for k, off in (("L", 0), ("R", .5)):
        g = GAITS[st.get("gait" + k, st.get("gait", "human"))]
        ph = t + off
        hip = periodic(g["hip"], ph) * amp
        p["th" + k] = hip + st.get("crouch", 0) * .5
        p["sh" + k] = p["th" + k] - periodic(g["knee"], ph) * amp - st.get("crouch", 0)
        p["ab" + k] = st.get("wide", 1.5)
        p["yaw" + k] = st.get("toe", 5)
    c, s = math.cos(math.tau * t), math.sin(math.tau * t)
    c2 = math.cos(2 * math.tau * t)
    tw = st.get("twist", 7)
    # Perna esquerda à frente: anca roda para -X e o peito contraria.
    p.update(
        plant=0, hx=.016 * s * st.get("sway", 1), hrz=-tw * c, hry=-st.get("roll", 3) * s,
        sy=st.get("roll", 3) * .7 * s, sz=tw * .9 * c, cz=tw * 1.0 * c, cy=st.get("roll", 3) * .5 * s,
        nz=-tw * .8 * c, ny=-st.get("roll", 3) * .3 * s,
    )
    p["hrx"] = st.get("pitch", 0) + 1.2 * c2
    lean, base = st.get("lean", 3), st["base"]
    p["sx"] = lean * .5 - 1.0 * c2
    p["cx"] = lean * .5 - .8 * c2
    p["nx"] = base["nx"] - lean * .6 + 1.4 * c2 - p["hrx"] * .7
    arm = st.get("arm", 22)
    for k, sg in (("L", -1), ("R", 1)):
        a = sg * c
        p["fl" + k] = base["fl" + k] + arm * a * st.get("arm" + k, 1)
        p["el" + k] = base["el" + k] + st.get("elbow", 13) * max(0, a + .35) * st.get("arm" + k, 1)
    p["wp"] = base["wp"] + 5 * c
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


SURVIVOR = {**NEUTRAL, "sx": 2, "cx": 1, "wp": -14, "elR": 20, "flR": 2, "elL": 9}
FEMALE = {**SURVIVOR, "abL": 1, "abR": 1.5, "adL": 4, "adR": 4, "hry": -1.5, "sy": 1.2}


def strike(base, f):
    """Golpe do jogador: carrega o ombro direito, avança a perna esquerda e estica o braço."""
    return keyed([
        (0, "lin", {}),
        (3, "io", dict(hrz=-9, sz=-9, cz=-15, sx=-3, cx=-4, nz=22, nx=2, hy=.02, flR=22, adR=22, elR=98, flL=34, elL=52,
                       thL=8, shL=2, thR=2, shR=-8, wp=38, adL=10)),
        (6, "in", dict(hrz=10, sz=10, cz=22, sx=9, cx=9, nz=-30, nx=-10, hy=-.05, flR=108, adR=-4, elR=6, flL=-22, elL=44,
                       thL=27, shL=1, thR=-12, shR=-27, wp=0, adL=12)),
        (8, "out", dict(hrz=11, sz=11, cz=24, sx=10, cx=10, nz=-32, nx=-11, hy=-.05, flR=100, adR=-9, elR=10, flL=-24, elL=46,
                        thL=27, shL=1, thR=-12, shR=-27, wp=-12, adL=12)),
        (14, "io", {}),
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
    """Base agachada: anca baixa, joelhos fletidos e afastados, tronco inclinado e mãos à frente."""
    p = dict(base)
    p.update(sx=base["sx"] + 18, cx=base["cx"] + 12, nx=base["nx"] - 20, plant=1)
    for k, th, knee, ab, yaw in (("L", 52, 76, 2, 2), ("R", 44, 68, 2, 2)):
        p["th" + k] = th
        p["sh" + k] = th - knee
        p["ab" + k] = base.get("ab" + k, 2) + ab
        p["yaw" + k] = base.get("yaw" + k, 6) + yaw
    p["flL"] = base["flL"] + 40
    p["flR"] = base["flR"] + 34
    p["elL"] = base["elL"] + 58
    p["elR"] = base["elR"] + 52
    p["wp"] = base["wp"] - 10
    return p


def run(base, t):
    """Corrida: passada ampla, tronco inclinado e braços dobrados."""
    w = walk(t, dict(base=base, gait="sprint", twist=10, roll=3, sway=.8, wide=4, toe=5, lean=15, arm=34, elbow=24, pitch=4))
    c = math.cos(math.tau * t)
    for k, sg in (("L", -1), ("R", 1)):
        w["el" + k] = base["el" + k] + 30 + 18 * max(0, sg * c + .2)
    w["sx"] += 10
    w["cx"] += 7
    w["nx"] -= 14
    return {**base, **w}


def stab(base, f):
    """Facada: recua o braço, estica-o à frente à altura do peito e recupera."""
    return keyed([
        (0, "lin", {}),
        (2, "io", dict(hrz=-8, sz=-9, cz=-14, nz=16, sx=base["sx"] - 2, cx=base["cx"] - 2, hy=.03,
                       flR=base["flR"] + 24, adR=base["adR"] + 16, elR=base["elR"] + 70, wp=base["wp"] + 20,
                       flL=base["flL"] + 24, elL=base["elL"] + 34, adL=base["adL"] + 6, thL=base["thL"] + 6)),
        (4, "in", dict(hrz=9, sz=10, cz=16, nz=-18, sx=base["sx"] + 4, cx=base["cx"] + 4, hy=-.055,
                       flR=base["flR"] + 92, adR=base["adR"] - 6, elR=base["elR"] - 14, wp=base["wp"] + 22,
                       flL=base["flL"] + 8, elL=base["elL"] + 26, adL=base["adL"] + 2, thL=base["thL"] + 14,
                       shL=base["shL"] + 1, thR=base["thR"] - 5, shR=base["shR"] - 20)),
        (6, "out", dict(hrz=10, sz=11, cz=17, nz=-19, sx=base["sx"] + 4, cx=base["cx"] + 4, hy=-.05,
                        flR=base["flR"] + 88, adR=base["adR"] - 6, elR=base["elR"] - 10, wp=base["wp"] + 18,
                        flL=base["flL"] + 8, elL=base["elL"] + 26, adL=base["adL"] + 2, thL=base["thL"] + 14,
                        shL=base["shL"] + 1, thR=base["thR"] - 5, shR=base["shR"] - 20)),
        (12, "io", {}),
    ], f, base)


def shoot(base, f, heavy=False):
    """Hip fire com recuo; a caçadeira tem um coice mais forte e recuperação mais lenta."""
    if not heavy:
        return keyed([
            (0, "lin", {}),
            (2, "io", dict(flR=base["flR"] + 78, elR=base["elR"] + 12, adR=base["adR"] + 2, wp=base["wp"] + 14,
                           flL=base["flL"] + 58, elL=base["elL"] + 48, adL=base["adL"] + 6, nz=6)),
            (3, "out", dict(sx=base["sx"] - 4, cx=base["cx"] - 5, nx=base["nx"] + 8, hy=.025,
                            flR=base["flR"] + 88, elR=base["elR"] + 8, adR=base["adR"] - 6, wp=base["wp"] + 22,
                            flL=base["flL"] + 64, elL=base["elL"] + 54, adL=base["adL"] + 4,
                            thL=base["thL"] + 6, thR=base["thR"] - 8)),
            (5, "io", dict(sx=base["sx"] - 1, cx=base["cx"] - 1, flR=base["flR"] + 80, elR=base["elR"] + 12,
                           adR=base["adR"] + 2, wp=base["wp"] + 14, flL=base["flL"] + 58, elL=base["elL"] + 48,
                           adL=base["adL"] + 6, nz=6)),
            (10, "io", {}),
        ], f, base)
    return keyed([
        (0, "lin", {}),
        (2, "io", dict(flR=base["flR"] + 80, elR=base["elR"] + 12, adR=base["adR"] + 2, wp=base["wp"] + 14,
                       flL=base["flL"] + 62, elL=base["elL"] + 50, adL=base["adL"] + 6, nz=7)),
        (4, "out", dict(sx=base["sx"] - 8, cx=base["cx"] - 9, nx=base["nx"] + 12, hy=.045,
                        flR=base["flR"] + 96, elR=base["elR"] + 4, adR=base["adR"] - 10, wp=base["wp"] + 26,
                        flL=base["flL"] + 70, elL=base["elL"] + 58, adL=base["adL"] + 4,
                        thL=base["thL"] + 8, thR=base["thR"] - 12, shR=base["shR"] - 28)),
        (8, "io", dict(sx=base["sx"] - 2, cx=base["cx"] - 2, flR=base["flR"] + 82, elR=base["elR"] + 12,
                       adR=base["adR"] + 2, wp=base["wp"] + 14, flL=base["flL"] + 62, elL=base["elL"] + 50,
                       adL=base["adL"] + 6, nz=7)),
        (12, "io", {}),
    ], f, base)


def crouch_walk(base, t):
    """Marcha agachada: parte da pose de agachamento e faz passos curtos sem endireitar."""
    p = dict(base)
    c = math.cos(math.tau * t)
    p.update(sx=base["sx"] + 18, cx=base["cx"] + 14, nx=base["nx"] - 20, plant=1)
    for k, off, th0, knee0, ab, yaw in (("L", 0, 52, 76, 2, 2), ("R", .5, 44, 68, 2, 3)):
        swing = math.sin(math.tau * (t + off))
        th = th0 + 2 * swing
        knee = knee0 + 2 * swing
        p["th" + k] = th
        p["sh" + k] = th - knee
        p["ab" + k] = base.get("ab" + k, 2) + ab
        p["yaw" + k] = base.get("yaw" + k, 6) + yaw
    p["flL"] = base["flL"] + 38 + 6 * c
    p["flR"] = base["flR"] + 32 - 6 * c
    p["elL"] = base["elL"] + 54
    p["elR"] = base["elR"] + 50
    p["wp"] = base["wp"] - 10
    return p


def jump_pose(base, f):
    """Salto: agachamento, impulsão, voo com joelhos fletidos e aterragem."""
    return keyed([
        (0, "lin", {}),
        (3, "io", dict(sx=base["sx"] + 18, cx=base["cx"] + 12, nx=base["nx"] - 20, hy=.02,
                       thL=52, shL=-24, thR=44, shR=-24, plant=1,
                       abL=base["abL"] + 2, abR=base["abR"] + 2, yawL=base["yawL"] + 2, yawR=base["yawR"] + 2,
                       flL=base["flL"] - 26, flR=base["flR"] - 26, elL=base["elL"] + 12, elR=base["elR"] + 12)),
        (6, "out", dict(sx=base["sx"] - 6, cx=base["cx"] - 4, nx=base["nx"] + 4, hy=-.02,
                        thL=6, shL=6, thR=-4, shR=-2, plant=0,
                        flL=base["flL"] + 92, flR=base["flR"] + 98, elL=base["elL"] + 8, elR=base["elR"] + 10)),
        (10, "io", dict(sx=base["sx"] + 3, cx=base["cx"] + 2, nx=base["nx"] - 2,
                        thL=24, shL=-12, thR=18, shR=-16, plant=0,
                        flL=base["flL"] + 62, flR=base["flR"] + 68, elL=base["elL"] + 28, elR=base["elR"] + 26)),
        (14, "in", dict(sx=base["sx"] + 18, cx=base["cx"] + 12, nx=base["nx"] - 20,
                        thL=52, shL=-24, thR=44, shR=-24, plant=1,
                        abL=base["abL"] + 2, abR=base["abR"] + 2, yawL=base["yawL"] + 2, yawR=base["yawR"] + 2,
                        flL=base["flL"] + 24, flR=base["flR"] + 20, elL=base["elL"] + 18, elR=base["elR"] + 16)),
        (18, "io", {}),
    ], f, base)


def zombie_swipe(base, f, reach=122, dive=16, claws=0):
    return keyed([
        (0, "lin", {}),
        (3, "io", dict(sx=-4, cx=-9, nx=-14, ny=8, hy=.03, flL=66, elL=88, adL=22, flR=52, elR=98, adR=26, cz=-10, thL=6, shL=-6)),
        (6, "in", dict(sx=dive + 4, cx=dive + 6, nx=-dive - 14, ny=-6, hy=-.07, flL=reach, elL=10, adL=-1, flR=reach + 8 + claws, elR=14, adR=-3,
                       cz=9, thL=26, shL=-3, thR=-10, shR=-30)),
        (9, "out", dict(sx=dive + 7, cx=dive + 9, nx=-dive - 16, ny=-9, hy=-.07, flL=reach - 26, elL=26, adL=-4, flR=reach - 34, elR=30, adR=-6,
                        cz=14, thL=26, shL=-3, thR=-10, shR=-30)),
        (14, "io", {}),
    ], f, base)


def pose(kind, clip, f):
    """Parâmetros da pose de `kind` no fotograma `f` do `clip`."""
    t = f / LENGTH[clip]
    if clip in ("CrouchIdle", "CrouchWalk", "Jump", "Run", "AttackStab", "AttackShoot", "AttackShotgun"):
        base = BASES[kind]
        if clip == "CrouchIdle":
            return breathe(crouch_stance(base), t, chest=1.5, sway=.004, head=4, arms=1.4)
        if clip == "CrouchWalk":
            return crouch_walk(base, t)
        if clip == "Jump":
            return jump_pose(base, f)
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
            return {**base, **walk(t, dict(base=base, twist=8 if fem else 7, roll=4.6 if fem else 3, wide=0 if fem else 1.2,
                                           arm=21, elbow=16, lean=5))}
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
            (3, "io", dict(sx=-2, cx=-6, nx=-8, hy=.04, flL=128, elL=62, adL=22, flR=134, elR=58, adR=24, thL=8, shL=-9)),
            (6, "in", dict(sx=25, cx=30, nx=-34, hy=-.07, flL=104, elL=10, adL=3, flR=100, elR=12, adR=4, thL=30, shL=-6, thR=-6, shR=-32)),
            (9, "out", dict(sx=28, cx=33, nx=-37, hy=-.07, flL=62, elL=18, adL=4, flR=58, elR=20, adR=5, thL=30, shL=-6, thR=-6, shR=-32)),
            (14, "io", {}),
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
            (4, "io", dict(hrz=-8, sz=-8, cz=-14, sx=-6, cx=-10, nx=4, nz=18, hy=.05, flR=158, elR=62, adR=16, flL=46, elL=48, adL=16,
                           wp=128, wy=0, thL=10, shL=0, thR=2, shR=-10)),
            (7, "in", dict(hrz=8, sz=9, cz=17, sx=22, cx=23, nx=-24, nz=-18, hy=-.07, flR=64, elR=6, adR=-8, flL=-18, elL=40, adL=16,
                           wp=-44, wy=5, thL=31, shL=0, thR=-10, shR=-30)),
            (9, "out", dict(hrz=9, sz=10, cz=20, sx=25, cx=26, nx=-28, nz=-20, hy=-.07, flR=47, elR=8, adR=-12, flL=-20, elL=42, adL=16,
                            wp=-62, wy=6, thL=31, shL=0, thR=-10, shR=-30)),
            (14, "io", {}),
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
        # Leva a arma à cara, dispara no fotograma 6 e absorve dois coices.
        aim = dict(gx=-.105, gy=-.300, gz=1.425, wp=5, wy=20, cz=-14, sz=-6, nz=17, nx=2, ny=-7, sx=7, cx=4, thL=20, shL=-1, thR=-7, shR=-18, hy=-.02)
        return keyed([
            (0, "lin", {}),
            (4, "io", aim),
            (5, "io", {**aim, "sx": 8}),
            (6, "out", {**aim, "gy": -.258, "gz": 1.440, "wp": 13, "cx": 0, "sx": 4, "nx": 0, "cz": -18}),
            (8, "io", {**aim, "gz": 1.427}),
            (9, "out", {**aim, "gy": -.268, "gz": 1.436, "wp": 11, "cx": 1, "sx": 5, "cz": -17}),
            (14, "io", {}),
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
            (3, "io", dict(sz=-8, cz=-12, nz=15, sx=-2, flR=10, elR=112, adR=16, thL=6)),
            (6, "in", dict(sz=8, cz=17, nz=-20, sx=8, cx=7, nx=-10, hy=-.04, flR=78, elR=8, adR=-4, twR=0, thL=21, shL=0, thR=-9, shR=-22, flL=-8)),
            (8, "out", dict(sz=9, cz=18, nz=-21, sx=8, cx=8, nx=-11, hy=-.04, flR=72, elR=14, adR=-4, twR=0, thL=21, shL=0, thR=-9, shR=-22, flL=-9)),
            (14, "io", {}),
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
            (3, "io", dict(sz=-10, cz=-14, nz=18, sx=-1, cx=-2, gx=-.34, gy=-.10, gz=1.34, wp=-22, flL=36, elL=42, thL=8)),
            (6, "in", dict(sz=9, cz=17, nz=-22, sx=11, cx=11, nx=-16, hy=-.05, gx=-.10, gy=-.60, gz=1.30, wp=58, flL=-16, elL=36,
                           thL=26, shL=1, thR=-11, shR=-26)),
            (8, "out", dict(sz=10, cz=19, nz=-24, sx=12, cx=12, nx=-17, hy=-.05, gx=-.09, gy=-.60, gz=1.24, wp=68, flL=-18, elL=38,
                            thL=26, shL=1, thR=-11, shR=-26)),
            (14, "io", {}),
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
    """Grava os dez clips em pistas NLA e deixa o rig no fotograma 0 de `Idle`."""
    solver = Solver(body, soles)
    bones = arm.pose.bones
    rest = {n: bones[n].bone.matrix_local.copy() for n in ORDER}
    inverse = {n: m.inverted() for n, m in rest.items()}
    ad = arm.animation_data_create()
    style = STYLES.get(kind, {})
    for pb in bones:
        pb.rotation_mode = "QUATERNION"

    def apply(p):
        D, P = solver.solve(p, style)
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

    for clip, length in LENGTH.items():
        action = bpy.data.actions.new(clip)
        ad.action = action
        for f in range(length + 1):
            apply(pose(kind, clip, f if clip in ("Attack", "AttackStab", "AttackShoot", "AttackShotgun", "Jump") else f % length))
            for n in ORDER:
                if n == "Root":
                    continue
                bones[n].keyframe_insert("rotation_quaternion", frame=f)
                if n in ("Hips", "Arm.R"):
                    bones[n].keyframe_insert("location", frame=f)
        track = ad.nla_tracks.new()
        track.name = clip
        track.mute = True
        track.strips.new(clip, 0, action).frame_end = length
    ad.action = None
    apply(pose(kind, "Idle", 0))
    bpy.context.view_layer.update()
