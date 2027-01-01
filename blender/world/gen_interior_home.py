"""Home furniture. Without a filter, builds the whole set; or use -- fridge stove."""

import sys
from itertools import pairwise
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from lib import C, cone, cyl, export_glb, make_mesh, mat, rbox, reset_scene

C.update(
    enamel="d4d1bd",
    linen="c5a77c",
    leather="481619",
    wine="632426",
    olive="625634",
    faded="82734a",
    brass="b78943",
    walnut="422a20",
    screen="0c151e",
    mirror="84a2a8",
)
FINISH = {
    "chrome_worn": (0.26, 0.65),
    "brass": (0.35, 0.52),
    "enamel": (0.33, 0),
    "leather": (0.38, 0),
    "wine": (0.4, 0),
    "mirror": (0.16, 0.42),
    "screen": (0.19, 0.25),
}


def material(key):
    return bpy.data.materials.get(key) or mat(key, key, *FINISH.get(key, (0.85, 0)))


def block(name, key, size, pos, edge=0, rot=(0, 0, 0)):
    obj = rbox(name, size, pos, material(key), rot)
    if edge:
        mod = obj.modifiers.new("Chanfro", "BEVEL")
        mod.width = edge
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


def rod(name, key, a, b, r=0.014, n=6):
    a, b = Vector(a), Vector(b)
    return cyl(
        name,
        r,
        (b - a).length,
        (a + b) / 2,
        material(key),
        n,
        (b - a).to_track_quat("Z", "Y").to_euler(),
    )


def pull(x, y, z, w=0.16, key="chrome_worn"):
    for dx in (-w * 0.4, w * 0.4):
        block("apoio", key, (0.022, 0.04, 0.022), (x + dx, y + 0.018, z))
    block("puxador", key, (w, 0.024, 0.024), (x, y + 0.04, z))


def fridge():
    block("corpo", "white_off", (0.78, 0.63, 1.77), (0, -0.065, 0.935), 0.025)
    block("base", "metal_dark", (0.72, 0.61, 0.12), (0, -0.02, 0.06))
    block("junta", "tire", (0.75, 0.04, 1.66), (0, 0.257, 0.96))
    for z, h, grip in ((0.665, 1.06, 1.0), (1.512, 0.59, 1.41)):
        block("porta", "enamel", (0.77, 0.1, h), (0, 0.31, z), 0.023)
        for dz in (-0.115, 0.115):
            block(
                "suporte", "metal_dark", (0.04, 0.053, 0.037), (0.29, 0.38, grip + dz)
            )
        block("pega", "chrome_worn", (0.035, 0.035, 0.28), (0.29, 0.408, grip), 0.006)
    for i in range(4):
        block("grelha", "metal", (0.66, 0.035, 0.012), (0, 0.298, 0.03 + i * 0.024))
    for x, z, key, angle in (
        (-0.18, 1.54, "red_cross", 0.18),
        (0.05, 1.38, "sign_blue", -0.14),
    ):
        block("nota", "linen", (0.127, 0.006, 0.155), (x, 0.364, z), rot=(0, angle, 0))
        rod("iman", key, (x, 0.366, z + 0.05), (x, 0.385, z + 0.05), 0.026, 8)
        for i in range(3):
            block(
                "texto",
                "wood_weathered",
                (0.074 - i * 0.012, 0.003, 0.006),
                (x, 0.369, z - 0.02 * i),
                rot=(0, angle, 0),
            )
    for x, z, w in (
        (-0.308, 0.165, 0.074),
        (-0.26, 0.158, 0.024),
        (0.335, 1.237, 0.043),
    ):
        block(
            "ferrugem", "metal_rust", (w, 0.004, 0.013), (x, 0.361, z), rot=(0, 0.09, 0)
        )


def stove():
    block("base", "tire", (0.7, 0.57, 0.1), (0, 0, 0.05))
    block("forno", "white_off", (0.75, 0.61, 0.78), (0, -0.025, 0.445), 0.015)
    block("placa", "metal_dark", (0.76, 0.64, 0.035), (0, -0.02, 0.846))
    block(
        "painel", "enamel", (0.75, 0.084, 0.144), (0, -0.297, 0.899), rot=(0.32, 0, 0)
    )
    for i in range(5):
        x = (i - 2) * 0.138
        rod("botao", "tire", (x, -0.272, 0.907), (x, -0.215, 0.927), 0.038, 8)
        block(
            "marca",
            "enamel",
            (0.008, 0.009, 0.023),
            (x, -0.215, 0.944),
            rot=(0.32, 0, 0),
        )
    for x in (-0.18, 0.18):
        for y in (-0.116, 0.153):
            radius = 0.092 if x * y > 0 else 0.073
            for z, r, key in (
                (0.873, radius, "chrome_worn"),
                (0.885, radius * 0.7, "tire"),
            ):
                cyl("boca", r, 0.018, (x, y, z), material(key), 10)
            for angle in (-pi / 4, pi / 4):
                block(
                    "grelha",
                    "interior_dark",
                    (0.25, 0.019, 0.023),
                    (x, y, 0.902),
                    rot=(0, 0, angle),
                )
    block("porta", "enamel", (0.73, 0.042, 0.552), (0, 0.298, 0.523), 0.014)
    block("aro", "tire", (0.617, 0.02, 0.37), (0, 0.322, 0.482))
    block("vidro", "glass", (0.55, 0.012, 0.305), (0, 0.337, 0.482))
    pull(0, 0.32, 0.736, 0.62, "metal_dark")
    block("gaveta", "enamel", (0.73, 0.053, 0.158), (0, 0.303, 0.149))
    block("rebaixo", "metal_dark", (0.39, 0.012, 0.031), (0, 0.333, 0.19))


def basin(key, x, y, levels, oval=False, ring=False, inset=False):
    """Closed profile from the outer base to the inner bottom, with 16-sided sections."""
    verts = []
    for level, (w, d, z) in enumerate(levels):
        for i in range(16):
            a = 2 * pi * i / 16
            u, v = cos(a), sin(a)
            if inset and level in (1, 2):
                scale = max(abs(u), abs(v))
                u, v = u / scale, v / scale
            elif not oval:
                u, v = (v0**0.45 if v0 >= 0 else -((-v0) ** 0.45) for v0 in (u, v))
            verts.append((x + w * u / 2, y + d * v / 2, z))
    end = len(verts) - 16
    faces = [tuple(range(15, -1, -1)), tuple(range(end, end + 16))]
    if ring:
        faces = [(end + i, end + (i + 1) % 16, (i + 1) % 16, i) for i in range(16)]
    for j in range(0, end, 16):
        for i in range(16):
            a, b = j + i, j + (i + 1) % 16
            faces.append((a, b, b + 16, a + 16))
    make_mesh("louca", verts, faces, material(key))


def tap(x, y, z, angle=0):
    def point(d, h):
        return (x - sin(angle) * d, y + cos(angle) * d, z + h)

    path = [
        (0, 0),
        (0, 0.147),
        (0.034, 0.196),
        (0.109, 0.196),
        (0.15, 0.16),
        (0.15, 0.126),
    ]
    for a, b in pairwise(path):
        rod("torneira", "chrome_worn", point(*a), point(*b), 0.017)
    for s in (-1, 1):
        p = (x + s * 0.083 * cos(angle), y + s * 0.083 * sin(angle), z)
        rod("manipulo", "chrome_worn", p, (*p[:2], z + 0.054), 0.028, 8)
        cyl(
            "marca",
            0.015,
            0.004,
            (*p[:2], z + 0.055),
            material("sign_blue" if s < 0 else "red_cross"),
            6,
        )


def cabinet(bath):
    w, d, h = (0.65, 0.5, 0.84) if bath else (1.5, 0.65, 0.92)
    x = 0 if bath else 0.237
    key = "enamel" if bath else "wood_light"
    block("rodape", "wood_dark", (w - 0.1, d - 0.12, 0.105), (0, -0.02, 0.0525))
    block(
        "movel",
        "wood_weathered",
        (w - 0.04, d - 0.08, h - 0.315),
        (0, -0.02, (h - 0.115) / 2),
    )
    for s in (-1, 1):
        block(
            "lateral",
            key,
            (0.033, d - 0.08, 0.17),
            (s * (w / 2 - 0.036), -0.02, h - 0.13),
        )
        span = (w - 0.06) / 2 if bath else 0.462
        block(
            "porta",
            key,
            (span - 0.009, 0.044, h - 0.176),
            (x + s * span / 2, d / 2 - 0.04, h / 2 + 0.025),
            0.01,
        )
        pull(x + s * 0.088, d / 2 - 0.018, h - 0.16, 0.104, "metal_dark")
    block("costas", key, (w - 0.064, 0.035, 0.17), (0, -d / 2 + 0.038, h - 0.13))
    if not bath:
        for i in range(3):
            z = 0.23 + i * 0.246
            y = 0.285 + (0.113 if i == 2 else 0)
            if i == 2:
                block(
                    "interior",
                    "interior_dark",
                    (0.457, 0.164, 0.125),
                    (-0.476, 0.309, z - 0.031),
                )
                for s in (-1, 1):
                    block(
                        "ilharga",
                        "wood",
                        (0.019, 0.15, 0.166),
                        (-0.476 + s * 0.226, 0.312, z),
                    )
            block("gaveta", key, (0.473, 0.044, 0.234), (-0.476, y, z), 0.009)
            pull(-0.476, y + 0.022, z + 0.025, 0.194, "metal_dark")
    bw, bd = (0.49, 0.31) if bath else (0.66, 0.408)
    surface = "enamel" if bath else "concrete"
    for s in (-1, 1):
        length = w / 2 - s * x - bw / 2
        block(
            "tampo",
            surface,
            (length, d, 0.06),
            (x + s * (bw + length) / 2, 0, h - 0.03),
        )
        block(
            "tampo",
            surface,
            (bw, (d - bd) / 2 - s * 0.03, 0.06),
            (x, s * (d + bd) / 4 + 0.015, h - 0.03),
        )
    basin(
        "enamel" if bath else "chrome_worn",
        x,
        0.03,
        [
            (bw - 0.1, bd - 0.1, h - 0.19),
            (bw + 0.052, bd + 0.052, h),
            (bw + 0.04, bd + 0.04, h + 0.016),
            (bw - 0.042, bd - 0.042, h + 0.016),
            (bw - 0.13, bd - 0.13, h - 0.155),
        ],
        inset=True,
    )
    cyl("ralo", 0.032, 0.006, (x, 0.03, h - 0.153), material("metal_dark"), 10)
    tap(x, -d / 2 + 0.065, h)
    if bath:
        block("armario", "white_off", (0.59, 0.108, 0.54), (0, -0.196, 1.38), 0.012)
        block("aro", "metal_dark", (0.552, 0.024, 0.494), (0, -0.133, 1.38))
        block("espelho", "mirror", (0.52, 0.01, 0.46), (0, -0.116, 1.38))
        block("prateleira", "enamel", (0.632, 0.192, 0.032), (0, -0.154, 1.101))
        rod("fecho", "chrome_worn", (0.226, -0.115, 1.19), (0.226, -0.079, 1.19), 0.018)


def toilet():
    block("pe", "enamel", (0.303, 0.41, 0.075), (0, -0.063, 0.0375), 0.03)
    basin(
        "enamel",
        0,
        0.055,
        [
            (0.24, 0.33, 0.06),
            (0.215, 0.32, 0.176),
            (0.365, 0.497, 0.26),
            (0.434, 0.566, 0.4),
            (0.335, 0.463, 0.4),
            (0.152, 0.195, 0.214),
        ],
        True,
    )
    basin(
        "white_off",
        0,
        0.055,
        [
            (0.44, 0.576, 0.401),
            (0.45, 0.584, 0.435),
            (0.324, 0.446, 0.435),
            (0.319, 0.438, 0.399),
        ],
        True,
        ring=True,
    )
    block("coluna", "enamel", (0.23, 0.16, 0.46), (0, -0.25, 0.23), 0.022)
    block("autoclismo", "enamel", (0.413, 0.184, 0.314), (0, -0.253, 0.61), 0.027)
    block("tampa", "white_off", (0.434, 0.198, 0.04), (0, -0.251, 0.774), 0.012)
    cyl("botao", 0.036, 0.01, (0, -0.25, 0.795), material("chrome_worn"), 10)


def bathtub():
    basin(
        "enamel",
        0,
        0,
        [
            (1.49, 0.63, 0),
            (1.61, 0.722, 0.505),
            (1.65, 0.76, 0.53),
            (1.65, 0.76, 0.575),
            (1.61, 0.72, 0.6),
            (1.395, 0.59, 0.6),
            (1.35, 0.55, 0.561),
            (1.13, 0.415, 0.16),
            (1.04, 0.38, 0.133),
        ],
    )
    tap(0.751, 0, 0.6, pi / 2)
    cyl("ralo", 0.043, 0.006, (0.442, 0, 0.135), material("metal_dark"), 12)
    for i in range(5):
        a = 2 * pi * i / 5
        cyl(
            "furo",
            0.007,
            0.004,
            (0.442 + 0.023 * cos(a), 0.023 * sin(a), 0.139),
            material("interior_dark"),
            6,
        )


def dining_table():
    block("tampo", "wood_light", (1.6, 0.95, 0.077), (0, 0, 0.7415), 0.016)
    for s in (-1, 1):
        block("saia", "wood", (1.44, 0.048, 0.125), (0, s * 0.389, 0.646))
        block("saia", "wood", (0.048, 0.755, 0.125), (s * 0.706, 0, 0.646))
        for t in (-1, 1):
            block(
                "perna",
                "wood_dark",
                (0.085, 0.085, 0.706),
                (s * 0.704, t * 0.383, 0.353),
                0.007,
            )
        angle = 0.123 if s > 0 else -0.072

        def chair(name, size, u, v, z, key="wood", s=s, angle=angle):
            pos = (
                s * 0.327 + u * cos(angle) - v * sin(angle),
                0.432 + u * sin(angle) + v * cos(angle),
                z,
            )
            block(name, key, size, pos, rot=(0, 0, angle))

        chair("assento", (0.428, 0.42, 0.048), 0, 0, 0.433, "wood_light")
        for t in (-1, 1):
            chair("perna", (0.042, 0.042, 0.42), t * 0.175, -0.167, 0.21)
            chair("montante", (0.044, 0.045, 0.882), t * 0.175, 0.178, 0.441)
            chair("travessa", (0.032, 0.35, 0.034), t * 0.175, 0, 0.197)
        for z in (0.655, 0.813):
            chair("encosto", (0.32, 0.039, 0.084), 0, 0.178, z, "wood_light")


def sofa(luxury):
    w, d = (2.2, 0.95) if luxury else (1.95, 0.88)
    key, seat = ("leather", "wine") if luxury else ("olive", "faded")
    for s in (-1, 1):
        x = s * (w / 2 - 0.133)
        for t in (-1, 1):
            y = t * (d / 2 - 0.123)
            if luxury:
                cyl("ponteira", 0.041, 0.039, (x, y, 0.0195), material("brass"), 6)
                cone("pe", 0.039, 0.07, 0.092, (x, y, 0.085), material("walnut"), 6)
            else:
                block("pe", "wood_dark", (0.091, 0.091, 0.13), (x, y, 0.065))
        block("braco", key, (0.247, d - 0.015, 0.458), (x, 0, 0.383), 0.048)
        if luxury:
            rod("rolo", seat, (x, -0.456, 0.618), (x, 0.475, 0.618), 0.126, 12)
            rod("botao", "brass", (x, 0.468, 0.618), (x, 0.484, 0.618), 0.032, 8)
            block(
                "almofada",
                "linen",
                (0.344, 0.155, 0.323),
                (s * 0.658, 0.014, 0.585),
                0.063,
                (0.24, s * 0.31, s * 0.18),
            )
        else:
            block("apoio", seat, (0.254, 0.816, 0.109), (x, 0.009, 0.592), 0.036)
    block("base", key, (w - 0.073, d - 0.043, 0.192), (0, 0, 0.205), 0.034)
    block("costas", key, (w - 0.04, 0.216, 0.624), (0, -d / 2 + 0.108, 0.503), 0.047)
    span = (w - 0.532) / 3
    for i in (-1, 0, 1):
        skew = 0 if luxury else i * 0.042
        block(
            "assento",
            seat if i or luxury else "olive",
            (span - 0.006, d - 0.244, 0.157),
            (i * span, 0.109, 0.369 if i or luxury else 0.345),
            0.035,
            (0, skew * 0.42, skew),
        )
        if not luxury:
            block(
                "encosto",
                seat,
                (span - 0.009, 0.169, 0.45),
                (i * span, -0.183, 0.604 + i * 0.008),
                0.04,
                (0.107, 0, -skew),
            )
    if luxury:
        block("filete", "brass", (1.706, 0.018, 0.016), (0, 0.454, 0.185))
        for i in range(-2, 3):
            block(
                "capitone",
                seat,
                (0.335, 0.158, 0.48),
                (i * 0.338, -0.199, 0.616),
                0.041,
                (0.094, 0, 0),
            )
            for z in (0.532, 0.719):
                y = -0.12 - (z - 0.616) * 0.094
                rod(
                    "ponto",
                    key,
                    (i * 0.338, y - 0.008, z),
                    (i * 0.338, y + 0.013, z),
                    0.021,
                    4,
                )
    else:
        block(
            "remendo",
            "wood_weathered",
            (0.156, 0.186, 0.008),
            (0.52, 0.249, 0.451),
            rot=(0, 0.018, 0.24),
        )
        for i in range(4):
            block(
                "ponto",
                "linen",
                (0.028, 0.009, 0.005),
                (0.444 + i * 0.03, 0.314 + i * 0.007, 0.457),
                rot=(0, 0, 1.8),
            )
        block(
            "rasgo",
            "soil",
            (0.123, 0.008, 0.042),
            (-0.851, 0.417, 0.602),
            rot=(0, 0.14, 0),
        )


def bookshelf():
    block("costas", "walnut", (1.04, 0.036, 1.8), (0, -0.169, 0.913))
    for s in (-1, 1):
        block("lateral", "wood", (0.06, 0.36, 1.85), (s * 0.514, 0, 0.925))
    colors = [
        "barn_red",
        "sign_blue",
        "yellow_faded",
        "tarp",
        "wood_dark",
        "green_cross",
        "brick_light",
    ]
    for row in range(6):
        z = 0.05 + row * 0.356
        block("prateleira", "wood_light", (1.1, 0.38, 0.04), (0, 0, z - 0.02))
        if row == 5:
            break
        for i in range(8):
            h = 0.20 + ((i * 3 + row) % 5) * 0.021
            x = -0.444 + i * 0.066
            y = 0.019 * (i % 3)
            block(
                "livro", colors[(i + row * 2) % 7], (0.063, 0.224, h), (x, y, z + h / 2)
            )
            if i % 2:
                block(
                    "etiqueta",
                    "linen",
                    (0.048, 0.005, 0.023),
                    (x, y + 0.113, z + 0.058),
                )
        block(
            "livro_inclinado",
            colors[row],
            (0.062, 0.21, 0.261),
            (0.13, 0, z + 0.133),
            rot=(0, -0.32, 0),
        )
        if row == 2:
            block("caixa", "wood_weathered", (0.263, 0.25, 0.159), (0.34, 0, z + 0.08))
            block("tampa", "wood_light", (0.274, 0.268, 0.032), (0.34, 0, z + 0.164))
            block("fecho", "brass", (0.05, 0.016, 0.06), (0.34, 0.134, z + 0.133))
        else:
            for i in range(2 + row % 3):
                block(
                    "livro_deitado",
                    colors[(row + i) % 7],
                    (0.245, 0.206, 0.055),
                    (0.337, 0.023, z + 0.028 + i * 0.056),
                    rot=(0, 0, 0.075 * (-1) ** i),
                )


def tv_stand():
    for s in (-1, 1):
        for t in (-1, 1):
            block("pe", "walnut", (0.083, 0.084, 0.093), (s * 0.573, t * 0.173, 0.0465))
        block("lateral", "wood", (0.044, 0.46, 0.39), (s * 0.628, 0, 0.268))
        block(
            "gaveta",
            "wood_light",
            (0.333, 0.456, 0.325),
            (s * 0.433, 0.013, 0.271),
            0.012,
        )
        pull(s * 0.433, 0.241, 0.293, 0.154, "metal_dark")
    for z in (0.091, 0.454):
        block("tampo", "wood", (1.35, 0.5, 0.051), (0, 0, z), 0.011)
    block("fundo", "walnut", (1.23, 0.035, 0.329), (0, -0.21, 0.273))
    block("prateleira", "wood", (0.547, 0.427, 0.03), (0, 0, 0.254))
    block("leitor", "tire", (0.433, 0.285, 0.092), (0, 0.044, 0.315), 0.009)
    block("ranhura", "metal", (0.245, 0.009, 0.01), (0.052, 0.19, 0.319))
    block("led", "green_cross", (0.023, 0.011, 0.013), (-0.165, 0.19, 0.319))
    block("base", "metal_dark", (0.423, 0.211, 0.027), (0, -0.041, 0.493), 0.009)
    block("haste", "tire", (0.114, 0.077, 0.14), (0, -0.077, 0.555))
    block("moldura", "interior_dark", (1.116, 0.081, 0.639), (0, -0.065, 0.89), 0.017)
    block("ecra", "screen", (1.053, 0.014, 0.562), (0, -0.019, 0.896))
    block("marca", "chrome_worn", (0.064, 0.005, 0.01), (0, -0.022, 0.593))
    for path in [
        [(-0.38, 1.176), (-0.314, 1.027), (-0.34, 0.99), (-0.233, 0.88)],
        [(-0.314, 1.027), (-0.206, 1.054), (-0.178, 1.039)],
    ]:
        for a, b in pairwise(path):
            rod(
                "fissura", "metal", (a[0], -0.011, a[1]), (b[0], -0.011, b[1]), 0.003, 4
            )
    for s in (-1, 1):
        rod("antena", "metal_dark", (0, -0.12, 1.092), (s * 0.165, -0.13, 1.273), 0.007)
    block(
        "comando", "tire", (0.183, 0.06, 0.025), (0.425, 0.143, 0.492), rot=(0, 0, 0.21)
    )
    for i in range(5):
        block(
            "tecla",
            "red_cross" if not i else "metal",
            (0.015, 0.031, 0.006),
            (0.36 + 0.03 * i, 0.129 + 0.0064 * i, 0.506),
            rot=(0, 0, 0.21),
        )


PROPS = {
    "fridge": fridge,
    "stove": stove,
    "kitchen_counter": lambda: cabinet(False),
    "dining_table": dining_table,
    "toilet": toilet,
    "bathroom_sink": lambda: cabinet(True),
    "bathtub": bathtub,
    "sofa_worn": lambda: sofa(False),
    "sofa_luxury": lambda: sofa(True),
    "bookshelf": bookshelf,
    "tv_stand": tv_stand,
}

if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else PROPS
    for name in names:
        reset_scene()
        PROPS[name]()
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.join()
        obj = bpy.context.object
        obj.name = obj.data.name = name
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        export_glb(name)
