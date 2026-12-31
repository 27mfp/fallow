"""Mobília de interiores. Exemplo: blender -b -P blender/world/gen_interior_rooms.py -- bed_poor"""

import os
import sys
from math import cos, pi, sin

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import C, cyl, export_glb, mat, rbox, reset_scene, tbox

C.update(
    nogueira="24110d",
    mogno="472219",
    latao="bd7725",
    vinho="521321",
    linho="eee2c9",
    azul="174071",
    aco="455b61",
    tecido="101922",
    borracha="080a0c",
    marfim="d1d6c9",
    manchas="644122",
    musgo="353b21",
)
materials = {}
SIDES = (-1, 1)


def material(key):
    if key not in materials:
        metal = key in ("latao", "chrome_worn", "metal")
        m = mat(key, key, 0.36 if metal else 0.85, 0.62 if metal else 0)
        if key == "chem_glass":
            m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.18
        materials[key] = m
    return materials[key]


def part(key, x, y, z, w, d, h, edge=0, tilt=0, yaw=0):
    obj = rbox(key, (w, d, h), (x, y, z), material(key), (tilt, 0, yaw))
    if edge:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=edge, segments=1, affect="EDGES"
        )
        bm.to_mesh(obj.data)
        bm.free()
    return obj


def tube(key, x, y, z, r, length, rot=(0, 0, 0), n=8):
    return cyl(key, r, length, (x, y, z), material(key), n, rot)


def handle(key, x, y, z, w=0.15):
    for s in SIDES:
        part(key, x + s * (w / 2 - 0.01), y + 0.016, z, 0.018, 0.036, 0.022)
    part(key, x, y + 0.035, z, w, 0.018, 0.022)


def bed_poor():
    for x in (-0.43, 0, 0.43):
        part("wood_weathered", x, 0, 0.017, 0.14, 2, 0.034)
        for y in (-0.89, 0, 0.89):
            part("wood_dark", x, y, 0.078, 0.115, 0.15, 0.09)
    for i in range(12):
        part(
            ("wood", "wood_weathered", "wood_light")[i % 3],
            0,
            (i - 5.5) * 0.167,
            0.14,
            1.05,
            0.133,
            0.036,
            yaw=0.009 * (-1) ** i,
        )
    part("wood_light", 0, 0, 0.213, 0.99, 1.93, 0.115, 0.034)
    part("white_off", 0.01, -0.05, 0.279, 0.92, 1.77, 0.035, 0.012, yaw=0.074)
    for x, y, r in (
        (0.26, -0.33, 0.102),
        (0.17, -0.28, 0.046),
        (-0.32, 0.19, 0.075),
        (0.3, -0.17, 0.028),
    ):
        stain = tube("manchas", x, y, 0.297, r, 0.003, n=7)
        stain.scale.y = 0.68
    part("white_off", -0.06, -0.69, 0.34, 0.65, 0.36, 0.088, 0.04, 0.04, -0.13)
    part("musgo", -0.15, 0.51, 0.328, 0.72, 0.68, 0.069, 0.028, yaw=-0.16)
    part("musgo", -0.504, 0.56, 0.235, 0.055, 0.65, 0.243, 0.022)
    for i in range(3):
        part(
            "tarp",
            -0.29 + i * 0.156,
            0.52,
            0.368,
            0.09,
            0.62,
            0.045,
            0.02,
            yaw=-0.16 + i * 0.06,
        )
    part("wood_light", -0.12, 0.72, 0.394, 0.69, 0.038, 0.012, yaw=-0.16)


def bed_luxury():
    for s in SIDES:
        for y in (-0.9, 0.91):
            x = s * 0.806
            tbox(
                "pe", (0.09, 0.09), (0.15, 0.15), 0.19, (x, y, 0), material("nogueira")
            )
            part("latao", x, y, 0.066, 0.123, 0.123, 0.032)
        part("nogueira", s * 0.86, -0.99, 0.64, 0.12, 0.15, 0.96, 0.02)
        part("latao", s * 0.86, -0.99, 1.119, 0.13, 0.16, 0.045, 0.01)
    part("nogueira", 0, 0, 0.25, 1.85, 2.15, 0.22, 0.032)
    part("latao", 0, 0, 0.307, 1.854, 2.154, 0.02)
    part("nogueira", 0, -1, 0.74, 1.69, 0.13, 0.82, 0.03)
    part("latao", 0, -0.927, 0.807, 1.62, 0.038, 0.597, 0.016)
    for i in range(6):
        part("vinho", (i - 2.5) * 0.258, -0.89, 0.81, 0.255, 0.096, 0.545, 0.038)
    part("linho", 0, 0.055, 0.478, 1.76, 1.98, 0.25, 0.055)
    for s in SIDES:
        part("linho", s * 0.414, -0.655, 0.712, 0.79, 0.459, 0.199, 0.078, -0.29)
        part(
            "vinho", s * 0.33, -0.421, 0.722, 0.426, 0.25, 0.27, 0.078, -0.35, s * 0.09
        )
        part("latao", s * 0.33, -0.293, 0.72, 0.051, 0.018, 0.051)
    part("linho", 0, 0.402, 0.633, 1.84, 1.345, 0.145, 0.061)
    part("vinho", 0, 0.726, 0.718, 1.83, 0.439, 0.052, 0.022)
    for y in (0.556, 0.896):
        part("latao", 0, y, 0.745, 1.799, 0.026, 0.006)
    part("white_off", 0, -0.164, 0.715, 1.821, 0.229, 0.096, 0.043)


def dresser_poor():
    for s in SIDES:
        for t in SIDES:
            part("wood_dark", s * 0.37, t * 0.156, 0.065, 0.09, 0.088, 0.13)
        part("wood_weathered", s * 0.422, -0.016, 0.479, 0.054, 0.416, 0.765)
    part("nogueira", 0, -0.075, 0.48, 0.8, 0.298, 0.76)
    part("wood_dark", 0, 0, 0.119, 0.9, 0.455, 0.072)
    for i, key in enumerate(("wood", "wood_weathered", "wood_light")):
        z = 0.267 + i * 0.232
        y = 0.209 + 0.082 * (i == 1)
        if i == 1:
            part("wood_dark", 0, 0.154, z, 0.742, 0.229, 0.166)
        part(key, 0, y, z, 0.782, 0.054, 0.217, 0.009, yaw=0.036 * (i == 1))
        for s in SIDES:
            x = s * 0.234
            front = y + 0.026 + x * 0.036 * (i == 1)
            if s == 1 and i != 0:
                tube("metal_rust", x, front + 0.022, z, 0.03, 0.046, (pi / 2, 0, 0))
            else:
                handle("metal_dark", x, front, z, 0.112)
    part("wood", 0, 0, 0.868, 0.92, 0.48, 0.064, 0.012)
    for i in range(5):
        part(
            "wood_light",
            -0.24 + 0.107 * i,
            0.082 * cos(i),
            0.901,
            0.179 - 0.02 * i,
            0.009,
            0.003,
            yaw=0.32 + i * 0.16,
        )


def wardrobe_luxury():
    part("nogueira", 0, -0.029, 1.013, 1.35, 0.526, 1.912)
    for z, w, h, key in (
        (0.059, 1.399, 0.118, "mogno"),
        (0.408, 1.37, 0.029, "latao"),
        (1.971, 1.383, 0.071, "mogno"),
        (2.016, 1.42, 0.022, "latao"),
        (2.063, 1.45, 0.074, "nogueira"),
    ):
        part(key, 0, 0, z, w, 0.62, h, 0.008)
    for s in SIDES:
        x = s * 0.299
        part("mogno", x, 0.252, 1.176, 0.582, 0.055, 1.487, 0.017)
        part("latao", x, 0.284, 1.176, 0.48, 0.018, 1.352)
        part("nogueira", x, 0.297, 1.176, 0.452, 0.02, 1.322)
        if s == 1:
            part("chrome_worn", x, 0.31, 1.176, 0.327, 0.013, 1.233)
            for z in (1.47, 1.54):
                part(
                    "marfim", x, 0.318, z, 0.319, 0.004, 0.03, tilt=0
                ).rotation_euler.y = 0.44
        else:
            part("mogno", x, 0.31, 1.176, 0.394, 0.044, 1.247, 0.019)
        part("latao", s * 0.065, 0.32, 1.102, 0.028, 0.075, 0.233, 0.01)
        part("mogno", s * 0.634, 0.246, 1.175, 0.072, 0.076, 1.511, 0.012)
        part("mogno", s * 0.321, 0.25, 0.263, 0.626, 0.063, 0.245, 0.017)
        handle("latao", s * 0.321, 0.282, 0.263)


def caster(x, y, r, angle):
    tube("borracha", x, y, r, r, r * 0.79, (0, pi / 2, angle))
    tube("chrome_worn", x, y, r, r * 0.46, r * 0.91, (0, pi / 2, angle), 6)
    tube("metal", x, y, r * 2.15, r * 0.35, r * 1.5, n=6)


def hospital_bed():
    for s in SIDES:
        for t in SIDES:
            caster(0.374 * s, 0.814 * t, 0.069, t * 0.36)
            part("metal", s * 0.374, t * 0.814, 0.311, 0.071, 0.071, 0.25)
            tube("marfim", s * 0.416, t * 1.035, 0.706, 0.031, 0.583, n=6)
        tube("marfim", 0, s * 1.035, 0.986, 0.032, 0.875, (0, pi / 2, 0), 6)
        part("marfim", 0, s * 1.035, 0.81, 0.795, 0.041, 0.201, 0.019)
        part("azul", 0, s * 1.059, 0.81, 0.65, 0.012, 0.06)
        part("marfim", s * 0.374, 0, 0.224, 0.082, 1.727, 0.078)
        for z in (0.748, 0.914):
            tube("chrome_worn", s * 0.484, 0.038, z, 0.022, 1.431, (pi / 2, 0, 0), 6)
        for y in (-0.624, -0.18, 0.27, 0.711):
            part("marfim", s * 0.484, y, 0.69, 0.038, 0.038, 0.468, tilt=0.104)
    part("marfim", 0, 0, 0.469, 0.972, 2.079, 0.115)
    part("azul", 0, 0.357, 0.604, 0.902, 1.295, 0.16, 0.038)
    part("azul", 0, -0.624, 0.709, 0.902, 0.713, 0.16, 0.038, -0.308)
    part("marfim", 0, -0.738, 0.866, 0.683, 0.323, 0.124, 0.048, -0.308)
    tube("metal", 0.49, -0.821, 1, 0.017, 1.1)
    part("chrome_worn", 0.402, -0.821, 1.531, 0.213, 0.026, 0.023)
    part("marfim", 0.326, -0.821, 1.487, 0.022, 0.024, 0.088)
    part("chem_glass", 0.326, -0.821, 1.325, 0.157, 0.082, 0.268, 0.03)
    part("chem_glass", 0.326, -0.821, 1.175, 0.025, 0.025, 0.047)
    part("marfim", 0.326, -0.821, 1.284, 0.135, 0.071, 0.153)
    part("azul", 0.326, -0.775, 1.323, 0.082, 0.012, 0.036)


def medical_cabinet():
    part("aco", 0, 0, 0.431, 0.917, 0.413, 0.862)
    part("aco", 0, -0.193, 1.325, 0.896, 0.055, 0.974)
    for s in SIDES:
        part("marfim", s * 0.448, 0, 1.326, 0.048, 0.449, 0.975)
        part("marfim", s * 0.226, 0.209, 0.456, 0.443, 0.045, 0.737, 0.012)
        part("metal", s * 0.063, 0.25, 0.678, 0.025, 0.052, 0.143)
        part("chem_glass", s * 0.222, 0.212, 1.323, 0.408, 0.013, 0.909)
        part("marfim", s * 0.021, 0.222, 1.33, 0.038, 0.04, 0.94)
    for z in (0.856, 1.822):
        part("marfim", 0, 0, z, 0.95, 0.48, 0.056)
    for i, z in enumerate((0.884, 1.184, 1.484)):
        if i:
            part("white_off", 0, 0.012, z - 0.014, 0.856, 0.385, 0.028)
        for s in SIDES:
            x = s * 0.281
            part("linho", x, 0.049, z + 0.078, 0.198, 0.146, 0.156)
            part(
                ("azul", "red_cross", "green_cross")[i],
                x,
                0.124,
                z + 0.103,
                0.196,
                0.007,
                0.038,
            )
            tube("rust_dark", s * 0.106, 0.086, z + 0.071, 0.051, 0.142, n=6)
            tube("marfim", s * 0.106, 0.086, z + 0.155, 0.04, 0.028, n=6)
            part("white_off", s * 0.106, 0.132, z + 0.069, 0.063, 0.01, 0.062)
    tube("metal_dark", 0.064, 0.239, 0.536, 0.024, 0.022, (pi / 2, 0, 0))
    for w, h in ((0.167, 0.052), (0.052, 0.167)):
        part("red_cross", -0.254, 0.233, 0.569, w, 0.009, h)


def office_desk():
    part("wood", 0, 0, 0.733, 1.55, 0.78, 0.068, 0.013)
    part("metal_dark", 0, -0.301, 0.522, 1.43, 0.049, 0.366)
    for y in (-0.31, 0.31):
        part("metal_dark", -0.693, y, 0.351, 0.069, 0.069, 0.702)
    part("metal_dark", 0.486, 0, 0.35, 0.454, 0.677, 0.7)
    for i in range(3):
        z = 0.158 + i * 0.213
        part("wood_weathered", 0.486, 0.351, z, 0.434, 0.039, 0.194)
        handle("chrome_worn", 0.486, 0.371, z)
    part("borracha", -0.133, -0.182, 0.782, 0.272, 0.165, 0.03)
    part("metal_dark", -0.133, -0.182, 0.886, 0.059, 0.054, 0.21)
    part("borracha", -0.133, -0.162, 0.996, 0.539, 0.06, 0.322, 0.014)
    part("glass", -0.133, -0.128, 1.003, 0.502, 0.011, 0.268)
    part("green_cross", -0.133, -0.13, 0.853, 0.024, 0.012, 0.008)
    part("borracha", -0.157, 0.161, 0.785, 0.438, 0.164, 0.035, 0.01)
    for i in range(4):
        for x, w in ((-0.202, 0.306), (0.009, 0.077)):
            part("metal_dark", x, 0.108 + i * 0.034, 0.807, w, 0.024, 0.012)
    part("metal_dark", 0.189, 0.177, 0.791, 0.076, 0.113, 0.048, 0.022)
    for i, key in enumerate(("wood_light", "linho", "sign_blue", "linho")):
        part(
            key,
            0.514,
            0.033,
            0.78 + i * 0.025,
            0.312,
            0.401,
            0.025,
            yaw=0.09 * (-1) ** i,
        )
    for i in range(4):
        part("metal", 0.526, -0.062 + i * 0.036, 0.869, 0.199, 0.008, 0.003, yaw=-0.09)
    tube("green_cross", -0.589, 0.113, 0.83, 0.056, 0.126)
    tube("nogueira", -0.589, 0.113, 0.893, 0.045, 0.003)
    part("green_cross", -0.655, 0.113, 0.839, 0.052, 0.023, 0.067)


def office_chair():
    for i in range(5):
        a = 2 * pi * i / 5
        x, y = cos(a), sin(a)
        caster(0.278 * x, 0.278 * y, 0.036, a + pi / 2)
        part("metal_dark", 0.142 * x, 0.142 * y, 0.114, 0.302, 0.048, 0.039, yaw=a)
    tube("borracha", 0, 0, 0.188, 0.064, 0.209)
    tube("chrome_worn", 0, 0, 0.351, 0.038, 0.148)
    part("borracha", 0, 0, 0.42, 0.413, 0.409, 0.065, 0.028)
    part("tecido", 0, 0.018, 0.481, 0.497, 0.486, 0.106, 0.049)
    part("borracha", 0, -0.242, 0.677, 0.088, 0.05, 0.491, tilt=0.126)
    part("tecido", 0, -0.216, 0.83, 0.463, 0.119, 0.436, 0.057, 0.131)
    part("sign_blue", 0, -0.154, 0.796, 0.342, 0.055, 0.308, 0.024, 0.131)
    for s in SIDES:
        part("metal_dark", s * 0.252, 0, 0.442, 0.096, 0.06, 0.042)
        part("metal_dark", s * 0.277, 0, 0.551, 0.039, 0.064, 0.234)
        part("borracha", s * 0.277, 0.014, 0.675, 0.066, 0.288, 0.053, 0.022)


def filing_cabinet():
    part("metal_dark", 0, -0.054, 0.653, 0.505, 0.487, 1.306)
    for s in SIDES:
        part("aco", s * 0.244, 0, 0.661, 0.031, 0.621, 1.312)
    part("aco", 0, 0, 1.303, 0.52, 0.64, 0.034)
    for i in range(4):
        z = 1.124 - i * 0.308
        y = 0.302 + 0.137 * (i == 1)
        if i == 1:
            for s in SIDES:
                part("metal", s * 0.21, 0.303, z - 0.042, 0.017, 0.243, 0.188)
            for j, key in enumerate(("wood_light", "linho", "green_cross", "amber")):
                part(key, 0, 0.274 + j * 0.039, z + 0.032, 0.389, 0.022, 0.21)
                part(
                    key,
                    0.124 - j * 0.077,
                    0.274 + j * 0.039,
                    z + 0.144,
                    0.092,
                    0.02,
                    0.034,
                )
        part("aco", 0, y, z, 0.449, 0.038, 0.294, 0.009)
        part("chrome_worn", 0, y + 0.024, z + 0.072, 0.192, 0.013, 0.074)
        part("linho", 0, y + 0.032, z + 0.072, 0.163, 0.006, 0.052)
        part("metal_dark", -0.013, y + 0.036, z + 0.072, 0.105, 0.004, 0.009)
        handle("chrome_worn", 0, y + 0.019, z - 0.046, 0.196)


PROPS = {
    fn.__name__: fn
    for fn in (
        bed_poor,
        bed_luxury,
        hospital_bed,
        dresser_poor,
        wardrobe_luxury,
        medical_cabinet,
        office_desk,
        office_chair,
        filing_cabinet,
    )
}

if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else PROPS
    for name in names:
        reset_scene()
        materials.clear()
        PROPS[name]()
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.join()
        bpy.context.object.name = name
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        export_glb(name)
