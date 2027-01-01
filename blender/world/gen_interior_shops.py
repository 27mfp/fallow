"""Set 15D. Without a filter, builds everything. Example selection: -- metal_shelf gun_rack."""

import sys
sys.dont_write_bytecode = True
from pathlib import Path
from math import pi, sin, cos

import bpy

sys.path.insert(0, str(Path(__file__).parent))
from lib import box, cyl, mat, make_mesh, reset_scene, export_glb, tbox

D, S, A, W = "interior_dark", "metal", "chrome_worn", "white_off"
R, B, Y, G = "red_cross", "sign_blue", "amber", "green_cross"
X_AXIS, FRONT = (0, pi / 2, 0), (pi / 2, 0, 0)


def material(key):
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = mat(key, key, 0.42, 0.48) if key in (S, A, "metal_rust") else mat(key, key)
    shader = m.node_tree.nodes["Principled BSDF"]
    if key == "chem_glass":
        shader.inputs["Alpha"].default_value = 0.14
        m.surface_render_method = "BLENDED"
    if key == "yellow_faded":
        shader.inputs["Emission Color"].default_value = (1, 0.62, 0.09, 1)
        shader.inputs["Emission Strength"].default_value = 1.4
    return m


def block(key, x, y, z, w, d, h):
    return box(key, (w, d, h), (x, y, z), material(key))


def drum(key, x, y, z, r, h, n=8, axis=(0, 0, 0)):
    return cyl(key, r, h, (x, y, z), material(key), n, axis)


def band(key, x, y, z, r, inner, n):
    # Flat cap at the front of the drum or spool.
    verts = [
        (x + a * cos(i * 2 * pi / n), y, z + a * sin(i * 2 * pi / n))
        for a in (r, inner)
        for i in range(n)
    ]
    faces = [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    make_mesh(key, verts, faces, material(key))


def tool_cabinet():
    for x in (-0.34, 0.34):
        for y in (-0.17, 0.17):
            drum(D, x, y, 0.065, 0.065, 0.056, 12, X_AXIS)
            drum(A, x, y, 0.065, 0.032, 0.066, 8, X_AXIS)
            block(S, x, y, 0.127, 0.046, 0.054, 0.064)
        block("barn_red", x, -0.232, 0.59, 0.041, 0.016, 0.78)
    block("barn_red", 0, -0.01, 0.59, 0.86, 0.44, 0.88)
    block(D, 0, 0.212, 0.59, 0.80, 0.02, 0.81)
    z = 0.19
    for h in (0.2, 0.17, 0.14, 0.12, 0.095, 0.075):
        z += h
        block(R, 0, 0.229, z - h / 2, 0.77, 0.03, h - 0.011)
        block(A, 0, 0.256, z - 0.032, 0.63, 0.03, 0.021)
        block(D, 0, 0.247, z - 0.05, 0.61, 0.012, 0.014)
    for y in (-0.16, 0.16):
        block(S, 0.465, y, 0.95, 0.08, 0.033, 0.032)
    drum(D, 0.5, 0, 0.95, 0.021, 0.35, 8, FRONT)
    block(R, 0, 0, 1.036, 0.89, 0.49, 0.038)
    block(D, 0, 0, 1.06, 0.83, 0.44, 0.014)
    block("wood_light", -0.17, 0, 1.081, 0.032, 0.3, 0.028)
    block(S, -0.17, 0.132, 1.087, 0.15, 0.051, 0.04)
    block(Y, 0.133, -0.068, 1.084, 0.05, 0.14, 0.034)
    block(A, 0.133, 0.067, 1.076, 0.014, 0.14, 0.018)


def metal_shelf():
    for x in (-0.675, 0.675):
        for y in (-0.235, 0.235):
            block(S, x, y, 0.95, 0.05, 0.05, 1.9)
            if y > 0:
                for i in range(8):
                    block(D, x, 0.261, 0.1 + i * 0.23, 0.017, 0.004, 0.039)
        block("metal_dark", 0, -0.245, 0.96, 0.035, 0.022, 2.14).rotation_euler.y = (
            0.66 if x > 0 else -0.66
        )
    for z in (0.12, 0.56, 1, 1.44):
        block(S, 0, 0, z - 0.025, 1.34, 0.47, 0.05)
        for i in range(5):
            block(D, -0.56 + i * 0.28, 0.236, z - 0.025, 0.056, 0.004, 0.013)
    block(G, -0.43, 0, 0.28, 0.3, 0.24, 0.32)
    for x in (-0.53, -0.39):
        block(G, x, 0, 0.47, 0.034, 0.06, 0.065)
    block(G, -0.46, 0, 0.505, 0.174, 0.06, 0.035)
    drum(D, -0.325, 0, 0.46, 0.033, 0.04)
    block("yellow_faded", -0.43, 0.123, 0.295, 0.13, 0.01, 0.078)
    for x, z, w in (
        (0.26, 0.12, 0.47),
        (-0.32, 0.56, 0.52),
        (0.34, 1, 0.43),
        (-0.39, 1.44, 0.37),
    ):
        block("wood_light", x, 0, z + 0.126, w, 0.34, 0.252)
        block("wood", x, 0, z + 0.237, w + 0.02, 0.36, 0.04)
        block(W, x, 0.173, z + 0.14, 0.14, 0.012, 0.065)
    for x, z, k in ((0.16, 0.56, B), (0.42, 0.56, R), (0.37, 1.44, Y), (0.1, 1.44, G)):
        drum(k, x, 0, z + 0.133, 0.11, 0.266)
        drum(A, x, 0, z + 0.27, 0.116, 0.016)
    drum(D, -0.31, 0, 1.185, 0.185, 0.21, 12, FRONT)
    for r in (0.172, 0.123, 0.073):
        band("metal_rust", -0.31, 0.107, 1.185, r, r - 0.027, 12)


def basement_boiler():
    rust = "metal_rust"
    for x in (-0.22, 0.22):
        for y in (-0.19, 0.19):
            block("rust_dark", x, y, 0.11, 0.09, 0.09, 0.22)
    drum(rust, 0, 0, 0.86, 0.36, 1.32, 16)
    for z in (0.22, 0.48, 1.28, 1.51):
        drum(S, 0, 0, z, 0.371, 0.052, 16)
    drum("rust_dark", 0, 0, 1.551, 0.29, 0.066, 12)
    drum(S, -0.25, -0.13, 1.43, 0.09, 0.35, 8, X_AXIS)
    drum("metal_dark", -0.415, -0.13, 1.6, 0.09, 0.5)
    drum(D, -0.415, -0.13, 1.851, 0.069, 0.004)
    for x, z in ((0.427, 1.77), (-0.407, 1.68)):
        drum("amber", x, 0.135, (z + 0.34) / 2, 0.035, z - 0.34)
        for h in (0.34, z):
            drum(Y, x / 2, 0.135, h, 0.035, abs(x), 8, X_AXIS)
            drum(S, x, 0.135, h, 0.05, 0.09)
        drum(Y, x * 0.24, 0.135, z - 0.095, 0.035, 0.19)
    drum(D, 0, 0.366, 1.09, 0.135, 0.09, 16, FRONT)
    drum(W, 0, 0.415, 1.09, 0.113, 0.012, 16, FRONT)
    block(R, 0.023, 0.425, 1.116, 0.013, 0.01, 0.095).rotation_euler.y = 0.73
    for i in range(-3, 4):
        block(
            D,
            0.092 * sin(i * 0.57),
            0.423,
            1.09 + 0.092 * cos(i * 0.57),
            0.012,
            0.006,
            0.014,
        )
    drum(S, 0, 0.387, 0.73, 0.041, 0.12, 8, FRONT)
    band(R, 0, 0.45, 0.73, 0.112, 0.085, 12)
    for a in (0, pi / 2):
        block(R, 0, 0.45, 0.73, 0.024, 0.024, 0.184).rotation_euler.y = a


def washing_machine():
    block(D, 0, 0, 0.042, 0.59, 0.52, 0.084)
    block(W, 0, -0.015, 0.449, 0.64, 0.56, 0.798)
    block(A, 0, 0, 0.862, 0.65, 0.6, 0.036)
    for y, r, d, k in (
        (0.27, 0.243, 0.054, S),
        (0.302, 0.217, 0.039, A),
        (0.324, 0.183, 0.022, D),
        (0.337, 0.149, 0.01, "glass"),
    ):
        drum(k, 0, y, 0.404, r, d, 24, FRONT)
    band("metal_dark", 0, 0.345, 0.404, 0.15, 0.124, 24)
    block(W, -0.218, 0.329, 0.407, 0.057, 0.046, 0.124)
    block(A, 0, 0.274, 0.772, 0.626, 0.024, 0.134)
    block(W, 0.185, 0.298, 0.775, 0.222, 0.035, 0.098)
    block(S, 0.185, 0.318, 0.79, 0.162, 0.01, 0.022)
    block(D, -0.185, 0.294, 0.772, 0.184, 0.023, 0.083)
    for i in range(3):
        block((G, Y, R)[i], -0.235 + 0.05 * i, 0.31, 0.772, 0.026, 0.01, 0.026)
    for x in (-0.035, 0.051):
        drum(S, x, 0.305, 0.77, 0.039, 0.043, 12, FRONT)
        block(W, x, 0.329, 0.79, 0.008, 0.006, 0.023)
    block(A, 0, 0.27, 0.12, 0.612, 0.02, 0.012)
    drum(S, 0, -0.298, 0.408, 0.206, 0.019, 12, FRONT)
    for x in (-0.23, 0.23):
        drum("metal_dark", x, -0.295, 0.742, 0.033, 0.06, 8, FRONT)


def cash_register_counter():
    block("wood_dark", 0, 0, 0.065, 1.58, 0.65, 0.13)
    for x in (-0.79, -0.29, 0.79):
        block("wood", x, 0, 0.48, 0.054, 0.66, 0.76)
    for z in (0.14, 0.47):
        block("wood_light", 0, 0, z, 1.55, 0.62, 0.034)
    for i in range(5):
        block("wood_light", -0.165 + i * 0.204, 0.304, 0.49, 0.195, 0.04, 0.73)
    block("chem_glass", -0.54, 0.313, 0.49, 0.45, 0.016, 0.73)
    for z in (0.157, 0.487):
        for x, k in ((-0.64, B), (-0.465, R)):
            block(k, x, 0.104, z + 0.078, 0.137, 0.24, 0.156)
            block(W, x, 0.226, z + 0.081, 0.086, 0.01, 0.039)
    block(D, 0, 0, 0.875, 1.65, 0.72, 0.066)
    block(A, 0, 0.36, 0.867, 1.65, 0.008, 0.022)
    for i in range(4):
        block(
            "wood_light" if i % 2 else "wood",
            -0.49 + i * 0.016,
            0,
            0.922 + i * 0.028,
            0.34,
            0.45,
            0.028,
        )
    block(S, 0.297, 0, 0.968, 0.48, 0.414, 0.12)
    block(D, 0.297, 0.21, 0.97, 0.44, 0.17, 0.057)
    for i in range(5):
        block(A, 0.12 + i * 0.088, 0.244, 1, 0.009, 0.087, 0.024)
    block(A, 0.297, 0.304, 0.969, 0.46, 0.03, 0.084)
    block(D, 0.297, 0.321, 0.97, 0.182, 0.014, 0.017)
    block(W, 0.297, 0, 1.056, 0.454, 0.384, 0.056)
    for i in range(6):
        for j in range(3):
            block(
                Y if i == 0 else D,
                0.147 + i * 0.06,
                0.048 + j * 0.05,
                1.095,
                0.049,
                0.04,
                0.022,
            )
    block(D, 0.297, -0.111, 1.166, 0.379, 0.078, 0.164)
    block("glass", 0.297, -0.068, 1.17, 0.334, 0.014, 0.117)
    for i in range(4):
        block("glass_lit", 0.218 + i * 0.04, -0.058, 1.17, 0.021, 0.009, 0.053)


def product(x, z, k, bottle=False):
    # Connected sections without inner caps, to reduce geometry in rows.
    rings = (
        [(0.062, 0), (0.062, 0.178), (0.029, 0.223), (0.029, 0.29)]
        if bottle
        else [(0.071, 0), (0.071, 0.151), (0.069, 0.17)]
    )
    verts = [
        (x + r * cos(i * pi / 3), 0.115 + r * sin(i * pi / 3), z + h)
        for r, h in rings
        for i in range(6)
    ]
    faces = [
        (j + i, j + (i + 1) % 6, j + (i + 1) % 6 + 6, j + i + 6)
        for j in range(0, len(verts) - 6, 6)
        for i in range(6)
    ]
    faces.append(tuple(range(len(verts) - 6, len(verts))))
    obj = make_mesh("produto", verts, faces, material(k))
    obj.data.materials.append(material(A if not bottle else W))
    for face in list(obj.data.polygons)[-7:]:
        face.material_index = 1


def store_fridge():
    block(D, 0, -0.309, 1, 1.29, 0.08, 2)
    for x in (-0.618, 0.618):
        block(B, x, -0.018, 1, 0.064, 0.66, 2)
    block(S, 0, 0, 0.125, 1.3, 0.694, 0.25)
    for i in range(5):
        block(D, 0, 0.348, 0.052 + i * 0.036, 1.17, 0.009, 0.019)
    block(B, 0, 0, 1.876, 1.3, 0.696, 0.248)
    block("yellow_faded", 0, 0.349, 1.877, 1.154, 0.012, 0.135)
    for x in (-0.306, 0.306):
        block("chem_glass", x, 0.297, 1, 0.57, 0.009, 1.5)
        block(A, x * 0.25, 0.342, 1, 0.031, 0.083, 0.46)
    for x in (-0.593, 0, 0.593):
        block(D, x, 0.303, 1, 0.036, 0.042, 1.5)
    for i in range(4):
        z = 0.28 + i * 0.363
        block(A, 0, 0, z - 0.017, 1.18, 0.54, 0.034)
        for j in range(6):
            product(-0.475 + j * 0.19, z, (R, G, Y, B)[(i + j // 3) % 4], i % 2 == 1)
    for i in range(5):
        block(S, 0, -0.352, 0.08 + i * 0.043, 1.08, 0.015, 0.02)


def store_shelf():
    block("metal_dark", 0, -0.257, 0.875, 1.6, 0.066, 1.75)
    block(B, 0, 0, 0.072, 1.6, 0.58, 0.144)
    for x in (-0.77, 0.77):
        block(A, x, -0.208, 0.875, 0.046, 0.054, 1.75)
    for i in range(4):
        z = 0.18 + i * 0.395
        block(S, 0, 0, z - 0.026, 1.6, 0.55, 0.052)
        block(W, 0, 0.28, z - 0.021, 1.6, 0.016, 0.044)
        for j in range(9):
            x = -0.68 + 0.17 * j
            if (i, j) in ((0, 3), (1, 5), (1, 6), (2, 0), (2, 1), (3, 7)):
                continue
            k = (G, Y, R, B, "wood_light")[(i + j // 3) % 5]
            if i == 1 or (i == 3 and j < 3):
                product(x, z, k, i == 3)
            else:
                h = 0.3 - 0.035 * ((i + j // 3) % 3)
                block(k, x, 0.092, z + h / 2, 0.149, 0.246, h)
                block(W, x, 0.218, z + h * 0.62, 0.113, 0.01, 0.063)
        for x in (-0.5, 0.04, 0.52):
            block(Y, x, 0.291, z - 0.02, 0.088, 0.007, 0.024)


def gun_rack():
    block("metal_dark", 0, 0, 0.236, 1.35, 0.5, 0.472)
    block(S, 0, -0.211, 1.145, 1.35, 0.078, 1.41)
    for x in (-0.331, 0.331):
        block("tarp", x, 0.25, 0.24, 0.632, 0.026, 0.394)
        block(D, x, 0.273, 0.342, 0.21, 0.038, 0.045)
        block("yellow_faded", x, 0.266, 0.156, 0.124, 0.01, 0.053)
    for x in (-0.648, 0.648):
        block("metal_dark", x, 0, 1.15, 0.054, 0.46, 1.4)
    for z in (0.77, 1.31, 1.813):
        block("metal_dark", 0, -0.137, z, 1.3, 0.081, 0.072)
    block("metal_dark", 0, 0, 1.816, 1.35, 0.48, 0.068)
    for i, x in enumerate((-0.45, -0.15, 0.15, 0.45)):
        wood = "wood" if i % 2 else "rust_dark"
        tbox(
            "coronha",
            (0.136, 0.082),
            (0.054, 0.064),
            0.357,
            (x, 0, 0.472),
            material(wood),
            (0.044, 0),
        )
        block(D, x + 0.04, 0, 0.96, 0.092, 0.078, 0.29)
        block(D, x - 0.027, 0, 0.997, 0.081, 0.052, 0.098).rotation_euler.y = -0.24
        block(wood, x + 0.04, 0, 1.193, 0.084, 0.085, 0.244)
        drum(D, x + 0.04, 0, 1.45, 0.026, 0.52 + i * 0.031, 6)
        block(D, x + 0.019, 0, 1.64 + i * 0.015, 0.056, 0.031, 0.034)
        for h in (0.77, 1.31):
            block(A, x + 0.04, -0.064, h, 0.155, 0.235, 0.029)
    for i in range(11):
        block("metal_dark", -0.6 + i * 0.12, 0.213, 1.14, 0.017, 0.024, 1.35)
    for z in (0.55, 1.145, 1.745):
        block("metal_dark", 0, 0.216, z, 1.32, 0.031, 0.024)
    block(Y, 0, 0.237, 1.144, 0.082, 0.043, 0.116)


PROPS = {
    f.__name__: f
    for f in (
        tool_cabinet,
        metal_shelf,
        basement_boiler,
        washing_machine,
        cash_register_counter,
        store_fridge,
        store_shelf,
        gun_rack,
    )
}

if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    for name in names or PROPS:
        reset_scene()
        PROPS[name]()
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.join()
        bpy.context.object.name = name
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        export_glb(name)
