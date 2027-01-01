"""Street furniture. Run Blender in the background with -- [prop names]."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_props import finish_module, limb_chain, ring_z, strut
from lib import (
    box,
    cone,
    cyl,
    export_glb,
    make_mesh,
    mat,
    profile_x,
    profile_y,
    rbox,
    reset_scene,
    tbox,
)

X = (0, math.pi / 2, 0)
Y = (math.pi / 2, 0, 0)


def glass():
    m = mat("vidro", "chem_glass", 0.24)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.31
    m.surface_render_method = "BLENDED"
    return m


def fire_hydrant():
    red = mat("esmalte", "red_cross")
    for z, r, h, m in [
        (0, 0.185, 0.055, rust),
        (0.055, 0.122, 0.53, red),
        (0.086, 0.145, 0.038, red),
        (0.518, 0.133, 0.026, rust),
        (0.585, 0.155, 0.04, red),
        (0.759, 0.059, 0.034, iron),
    ]:
        cyl("barrel", r, h, (0, 0, z + h / 2), m, 12)
    for i in range(8):
        a = i * math.pi / 4
        c, s = math.cos(a), math.sin(a)
        cyl("bolt", 0.017, 0.02, (0.155 * c, 0.155 * s, 0.065), steel, 6)
        box("rib", (0.019, 0.024, 0.205), (0.12 * c, 0.12 * s, 0.224), red, a)
    for s in (-1, 1):
        cyl("outlet", 0.074, 0.095, (s * 0.143, 0, 0.406), red, 10, X)
        cyl("cap", 0.082, 0.038, (s * 0.185, 0, 0.406), rust, 10, X)
        cyl("nut", 0.046, 0.028, (s * 0.213, 0, 0.406), red, 6, X)
        chain = []
        for i in range(9):
            t = i / 8
            chain.append(
                (
                    (
                        s * (0.19 - 0.11 * t),
                        0.046 + 0.041 * t,
                        0.35 - 0.11 * math.sin(t * math.pi) - 0.06 * t,
                    ),
                    0.008 if i % 2 else 0.013,
                )
            )
        limb_chain("chain", chain, iron, verts=4)
    cyl("main", 0.103, 0.108, (0, 0.142, 0.394), red, 12, Y)
    cyl("rim", 0.109, 0.021, (0, 0.192, 0.394), iron, 12, Y)
    cyl("plug", 0.075, 0.034, (0, 0.214, 0.394), red, 6, Y)
    cone("dome", 0.146, 0.119, 0.079, (0, 0, 0.6645), red, 12)
    cone("crown", 0.119, 0.053, 0.055, (0, 0, 0.7315), red, 12)
    cyl("stem", 0.039, 0.057, (0, 0, 0.8215), steel, 5)


def mailbox():
    blue = mat("azul", "sign_blue")
    for s in (-1, 1):
        for t in (-1, 1):
            box("leg", (0.056, 0.057, 0.225), (s * 0.192, t * 0.201, 0.1125), iron)
            box("shoe", (0.074, 0.073, 0.04), (s * 0.192, t * 0.201, 0.02), rust)
        box("seam", (0.018, 0.51, 0.73), (s * 0.232, 0, 0.581), iron)
    arc = [(0.25 * math.cos(i * math.pi / 10), 1 + 0.25 * math.sin(i * math.pi / 10)) for i in range(11)]
    profile_x("shell", [(-0.25, 0.185), (0.25, 0.185)] + arc, 0.47, 0, blue)
    box("sill", (0.48, 0.507, 0.035), (0, 0, 0.207), rust)
    for z, h in ((0.475, 0.46), (0.91, 0.268)):
        box("recess", (0.411, 0.018, h), (0, 0.254, z), black)
        box("door", (0.386, 0.023, h - 0.032), (0, 0.264, z - 0.004), blue)
    for z in (0.32, 0.622):
        cyl("hinge", 0.015, 0.071, (0.191, 0.278, z), steel, 8)
    cyl("lock", 0.026, 0.018, (-0.143, 0.281, 0.589), steel, 8, Y)
    box("key", (0.007, 0.005, 0.021), (-0.143, 0.292, 0.589), black)
    box("schedule", (0.186, 0.007, 0.139), (0, 0.28, 0.46), white)
    for i in range(5):
        box("line", (0.15 if i < 4 else 0.091, 0.003, 0.009), (0, 0.285, 0.503 - 0.021 * i), iron)
    for s in (-1, 1):
        box("grip", (0.026, 0.05, 0.024), (s * 0.128, 0.293, 0.969), steel)
    cyl("handle", 0.014, 0.28, (0, 0.317, 0.969), steel, 8, X)
    box("slot", (0.334, 0.01, 0.038), (0, 0.277, 0.849), black)


def trash_bin():
    cyl("foot", 0.25, 0.087, (0, 0, 0.0435), iron, 16)
    cone("liner", 0.202, 0.238, 0.657, (0, 0, 0.414), black, 16)
    for i in range(20):
        a = i * math.pi / 10
        x, y = math.cos(a), math.sin(a)
        strut(
            "slat",
            (0.21 * x, 0.21 * y, 0.075),
            (0.24 * x, 0.24 * y, 0.724),
            0.034,
            0.046,
            steel if i % 7 else rust,
        )
    for z, r in ((0.113, 0.23), (0.682, 0.257)):
        cyl("band", r, 0.04, (0, 0, z), iron, 16)
    ring_z("lip", 0, 0, 0.718, 0.758, 0.211, 0.26, steel, 16)
    cone("bag", 0.209, 0.109, 0.043, (0, 0, 0.76), black, 11)
    for s in (-1, 1):
        box("support", (0.045, 0.15, 0.197), (s * 0.212, 0, 0.812), iron)
    cone("lid", 0.262, 0.217, 0.078, (0, 0, 0.902), iron, 16, (-0.13, 0, 0))
    cyl("top", 0.215, 0.018, (0, 0.005, 0.942), steel, 16, (-0.13, 0, 0))


def road_barrier():
    for s in (-1, 1):
        x = s * 0.743
        for t in (-1, 1):
            box("shoe", (0.197, 0.154, 0.052), (x, t * 0.247, 0.026), black)
            strut("leg", (x, t * 0.247, 0.042), (x, 0, 0.849), 0.081, 0.084, iron)
        box("tie", (0.061, 0.423, 0.052), (x, 0, 0.23), steel)
        cyl("pivot", 0.05, 0.132, (x, 0, 0.81), steel, 8, X)
    for z in (0.359, 0.713):
        box("panel", (2, 0.078, 0.217), (0, 0.19, z), black)
        for i in range(7):
            x = -0.977 + i * 0.28
            profile_y(
                "stripe",
                [(x, z - 0.104), (x + 0.135, z - 0.104), (x + 0.258, z + 0.104), (x + 0.123, z + 0.104)],
                0.004,
                0.23,
                yellow,
            )
        for s in (-1, 1):
            box("bracket", (0.08, 0.174, 0.075), (s * 0.743, 0.08, z), iron)
            cyl("bolt", 0.022, 0.013, (s * 0.743, 0.236, z), steel, 6, Y)
    cyl("socket", 0.086, 0.072, (0.743, 0, 0.87), black, 10)
    cone("beacon", 0.072, 0.053, 0.133, (0.743, 0, 0.9725), mat("luz", "amber"), 10)
    cyl("cap", 0.055, 0.014, (0.743, 0, 1.046), yellow, 10)


def vending_machine():
    red = mat("tinta", "red_cross")
    box("plinth", (0.95, 0.73, 0.11), (0, 0, 0.055), iron)
    box("cabinet", (1.04, 0.579, 1.84), (0, -0.106, 1.03), red)
    box("interior", (0.74, 0.023, 1.16), (0.087, 0.19, 1.165), black)
    for x, w in ((-0.396, 0.248), (0.478, 0.084)):
        box("column", (w, 0.22, 1.833), (x, 0.294, 1.03), red)
    box("base", (1.03, 0.22, 0.48), (0, 0.293, 0.35), iron)
    box("header", (1.034, 0.218, 0.2), (0, 0.294, 1.847), red)
    box("light", (0.81, 0.014, 0.078), (0, 0.408, 1.843), white)
    for i in range(4):
        z = 0.602 + i * 0.282
        box("shelf", (0.704, 0.19, 0.035), (0.082, 0.295, z), steel)
        for j in range(5):
            x = 0.356 - j * 0.136
            cyl("can", 0.055, 0.181, (x, 0.298, z + 0.108), [red, yellow, blue, white][(i + j // 2) % 4], 6)
            make_mesh(
                "lid",
                [
                    (
                        x + 0.05 * math.cos(a * math.pi / 3),
                        0.298 + 0.05 * math.sin(a * math.pi / 3),
                        z + 0.199,
                    )
                    for a in range(6)
                ],
                [tuple(range(6))],
                steel,
            )
    box("window", (0.704, 0.009, 1.15), (0.082, 0.395, 1.17), glass())
    box("controls", (0.19, 0.035, 0.78), (-0.396, 0.413, 1.234), black)
    box("lcd", (0.139, 0.009, 0.071), (-0.396, 0.434, 1.529), blue)
    for i in range(3):
        for j in range(3):
            box("key", (0.032, 0.014, 0.033), (-0.45 + 0.054 * i, 0.435, 1.22 + j * 0.062), white)
    box("coin_plate", (0.1, 0.015, 0.128), (-0.396, 0.437, 1.044), steel)
    box("coin", (0.014, 0.007, 0.082), (-0.396, 0.447, 1.044), black)
    box("chute", (0.586, 0.021, 0.235), (0.111, 0.407, 0.375), black)
    rbox("flap", (0.55, 0.025, 0.165), (0.111, 0.42, 0.401), steel, rot=(0.17, 0, 0))
    for i in range(7):
        box("vent", (0.206, 0.017, 0.013), (-0.362, 0.409, 0.267 + i * 0.031), black)
    for i in range(3):
        box("wear", (0.029, 0.006, 0.065 + i * 0.03), (0.459 + i * 0.021, 0.406, 0.196 + i * 0.014), rust)


def bus_stop():
    pane = glass()
    wood = mat("ripas", "wood")
    for x in (-1.48, -0.56, 0.36, 1.28):
        box("post", (0.075, 0.085, 2.25), (x, -0.69, 1.125), iron)
        box("anchor", (0.156, 0.166, 0.074), (x, -0.69, 0.037), steel)
    for z in (0.178, 1.14, 2.151):
        box("rail", (2.83, 0.061, 0.055), (-0.1, -0.69, z), steel)
    # The third bay has lost its glass.
    for x in (-1.02, -0.1):
        box("pane", (0.844, 0.015, 1.931), (x, -0.69, 1.161), pane)
        box("safety", (0.843, 0.024, 0.052), (x, -0.69, 1.32), white)
    for x in (-1.48, 1.28):
        box("post", (0.08, 0.084, 2.36), (x, 0.615, 1.18), iron)
        strut("brace", (x, 0.61, 1.89), (x, 0.189, 2.294), 0.059, 0.061, steel)
    rbox("shelter_top", (2.96, 1.64, 0.114), (-0.1, 0, 2.297), iron, rot=(0.087, 0, 0))
    box("fascia", (2.965, 0.059, 0.145), (-0.1, 0.787, 2.357), blue)
    box("map_case", (0.107, 1.266, 1.59), (1.28, -0.04, 1.28), iron)
    for s in (-1, 1):
        box("poster", (0.015, 1.16, 1.48), (1.337 if s > 0 else 1.223, -0.04, 1.28), white)
        box("title", (0.016, 1.14, 0.185), (1.28 + s * 0.066, -0.04, 1.898), blue)
        for i, m in enumerate((yellow, blue, rust)):
            rbox(
                "route",
                (0.014, 0.064, 0.911),
                (1.28 + s * (0.075 + 0.005 * i), -0.32 + i * 0.26, 1.187),
                m,
                rot=(0.35 - i * 0.3, 0, 0),
            )
    for x in (-0.94, 0.496):
        box("seat_leg", (0.093, 0.39, 0.45), (x, -0.34, 0.225), iron)
        box("back", (0.079, 0.067, 0.494), (x, -0.54, 0.665), iron)
    for i in range(4):
        box("seat", (2.03, 0.099, 0.057), (-0.22, -0.492 + i * 0.115, 0.478), wood)
    for z in (0.682, 0.84):
        box("backrest", (2.03, 0.064, 0.119), (-0.22, -0.479, z), wood)
    cyl("pole", 0.036, 2.33, (-1.64, 0.55, 1.165), steel, 8)
    box("sign", (0.348, 0.065, 0.331), (-1.64, 0.55, 2.38), blue)
    box("bus", (0.231, 0.012, 0.137), (-1.64, 0.589, 2.399), white)
    box("screen", (0.188, 0.01, 0.065), (-1.64, 0.599, 2.415), blue)
    for x in (-1.72, -1.56):
        cyl("wheel", 0.026, 0.015, (x, 0.59, 2.32), white, 6, Y)


def trash_pile():
    for k, (x, y, r, h) in enumerate(
        ((-0.282, -0.177, 0.331, 0.61), (0.291, -0.181, 0.298, 0.487), (0.029, 0.232, 0.287, 0.449))
    ):
        points = []
        faces = []
        for j, (z, w) in enumerate(
            ((0, 0.75), (0.17, 0.976), (0.51, 1), (0.72, 0.734), (0.852, 0.124), (0.911, 0.109), (1, 0.266))
        ):
            for i in range(10):
                a = i * math.pi / 5 + j * 0.08
                d = r * w * (1 + 0.098 * math.sin(4 * i + j + k))
                points.append((x + d * math.cos(a) + 0.045 * z, y + d * math.sin(a), z * h))
                if j:
                    p = j * 10 + i
                    q = j * 10 + (i + 1) % 10
                    faces.append((p - 10, q - 10, q, p))
        faces.extend([tuple(range(10)), tuple(range(60, 70))])
        make_mesh("sack", points, faces, black if k != 1 else iron)
        cyl("knot", r * 0.16, 0.024, (x + 0.04, y, h * 0.877), yellow, 7)
    tbox("crushed", (0.408, 0.312), (0.38, 0.264), 0.161, (-0.407, 0.26, 0), card, (0.064, -0.018))
    rbox("flap", (0.365, 0.202, 0.009), (-0.344, 0.387, 0.179), card, rot=(0.24, 0, 0))
    rbox("flap", (0.373, 0.173, 0.01), (-0.362, 0.196, 0.183), tape, rot=(-0.17, 0, 0))
    cyl("can", 0.055, 0.186, (0.492, 0.217, 0.055), rust, 8, X)
    for x in (0.399, 0.585):
        cyl("rim", 0.055, 0.012, (x, 0.217, 0.055), steel, 8, X)


def cardboard_boxes():
    for x, y, z, w, d, h in (
        (0.236, -0.026, 0, 0.573, 0.729, 0.431),
        (0.243, -0.042, 0.431, 0.466, 0.499, 0.391),
    ):
        box("carton", (w, d, h), (x, y, z + h / 2), card)
        box("tape", (0.083, d + 0.007, h + 0.004), (x, y, z + h / 2 + 0.002), tape)
        box("label", (0.134, 0.006, 0.094), (x + 0.138, y + d / 2, z + h * 0.63), white)
        for i in range(6):
            box(
                "barcode",
                (0.005 + i % 3 * 0.004, 0.004, 0.046),
                (x + 0.09 + i * 0.018, y + d / 2 + 0.005, z + h * 0.63),
                black,
            )
        for s in (-1, 1):
            box("fold", (0.014, d + 0.002, h - 0.006), (x + s * (w / 2 - 0.012), y, z + h / 2), tape)
    x = -0.279
    box("bottom", (0.406, 0.526, 0.026), (x, 0.01, 0.013), card)
    for s in (-1, 1):
        box("wall", (0.411, 0.017, 0.361), (x, 0.01 + s * 0.257, 0.181), card)
        box("side", (0.016, 0.497, 0.36), (x + s * 0.196, 0.01, 0.18), card)
        rbox("flap", (0.411, 0.193, 0.013), (x, 0.01 + s * 0.335, 0.418), card, rot=(s * 0.64, 0, 0))
        rbox("ear", (0.166, 0.487, 0.012), (x + s * 0.123, 0.01, 0.398), tape, rot=(0, s * 0.49, 0))
    for y in (-0.117, 0.106):
        cyl("tin", 0.095, 0.297, (x, y, 0.1745), iron, 8)
        cyl("lid", 0.096, 0.016, (x, y, 0.331), steel, 8)


PROPS = {
    f.__name__: f
    for f in (
        fire_hydrant,
        mailbox,
        trash_bin,
        road_barrier,
        vending_machine,
        bus_stop,
        trash_pile,
        cardboard_boxes,
    )
}

if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    for name in names or PROPS:
        reset_scene()
        iron = mat("ferro", "metal_dark", 0.65, 0.42)
        steel = mat("aço", "chrome_worn", 0.51, 0.52)
        black = mat("preto", "interior_dark")
        white = mat("branco", "white_off")
        rust = mat("ferrugem", "metal_rust")
        yellow = mat("amarelo", "yellow_faded")
        blue = mat("azul", "sign_blue")
        card = mat("cartão", "wood_light")
        tape = mat("fita", "wood_weathered")
        PROPS[name]()
        finish_module("shelter_top" if name == "bus_stop" else name)
        export_glb(name)
