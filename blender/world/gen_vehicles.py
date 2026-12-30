"""Gera os veículos da Zona Morta: blender --background --python blender/world/gen_vehicles.py

Orientação: frente do veículo para +Y, origem no centro da base (z=0).
"""
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from lib import reset_scene, mat, export_glb, box, cyl  # noqa: E402

HALF_PI = math.pi / 2


def wheel(name, x, y, z, r, w, mat_ref):
    # cilindro com eixo ao longo de X (rodas)
    return cyl(name, r, w, (x, y, z), mat_ref, verts=10, rot=(0, HALF_PI, 0))


# ---------------------------------------------------------------------------
def car_sedan():
    reset_scene()
    paint = mat("paint", "sign_blue", rough=0.55)
    paint_d = mat("paint_dark", "metal_dark", rough=0.6)
    glass = mat("glass", "glass", rough=0.2)
    tire = mat("tire", "tire", rough=0.95)
    hub = mat("hub", "metal", rough=0.5, metal=0.4)
    light = mat("light", "white_off", rough=0.4)
    tail = mat("tail", "red_cross", rough=0.4)
    # carroçaria 1.9 x 4.4
    box("body", (1.9, 4.4, 0.62), (0, 0, 0.63), paint)
    box("cabin_glass", (1.68, 2.1, 0.46), (0, -0.25, 1.17), glass)
    box("cabin_roof", (1.74, 2.2, 0.09), (0, -0.25, 1.445), paint)
    box("bumper_f", (1.94, 0.2, 0.22), (0, 2.2, 0.46), paint_d)
    box("bumper_r", (1.94, 0.2, 0.22), (0, -2.2, 0.46), paint_d)
    box("grille", (0.9, 0.06, 0.16), (0, 2.21, 0.72), paint_d)
    for x in (-0.66, 0.66):
        box(f"headlight_{x}", (0.34, 0.06, 0.14), (x, 2.21, 0.8), light)
        box(f"taillight_{x}", (0.34, 0.06, 0.12), (x, -2.21, 0.8), tail)
    for x in (-0.86, 0.86):
        for y in (-1.35, 1.35):
            wheel(f"tire_{x}_{y}", x, y, 0.33, 0.33, 0.24, tire)
            wheel(f"hub_{x}_{y}", x * 1.02, y, 0.33, 0.16, 0.26, hub)
    export_glb("car_sedan")


# ---------------------------------------------------------------------------
def car_pickup():
    reset_scene()
    paint = mat("paint", "moss", rough=0.6)
    paint_d = mat("paint_dark", "metal_dark", rough=0.6)
    glass = mat("glass", "glass", rough=0.2)
    tire = mat("tire", "tire", rough=0.95)
    hub = mat("hub", "metal", rough=0.5, metal=0.4)
    light = mat("light", "white_off", rough=0.4)
    tail = mat("tail", "red_cross", rough=0.4)
    # 1.95 x 5.0
    box("body", (1.95, 5.0, 0.6), (0, 0, 0.65), paint)
    box("cab_glass", (1.8, 1.6, 0.5), (0, 0.75, 1.2), glass)
    box("cab_roof", (1.86, 1.72, 0.09), (0, 0.75, 1.495), paint)
    box("bed_l", (0.12, 2.4, 0.42), (-0.915, -1.25, 1.16), paint)
    box("bed_r", (0.12, 2.4, 0.42), (0.915, -1.25, 1.16), paint)
    box("tailgate", (1.95, 0.12, 0.42), (0, -2.44, 1.16), paint)
    box("bumper_f", (1.98, 0.2, 0.24), (0, 2.5, 0.48), paint_d)
    box("bumper_r", (1.98, 0.2, 0.22), (0, -2.5, 0.46), paint_d)
    box("grille", (1.0, 0.06, 0.22), (0, 2.51, 0.78), paint_d)
    for x in (-0.68, 0.68):
        box(f"headlight_{x}", (0.34, 0.06, 0.16), (x, 2.51, 0.82), light)
        box(f"taillight_{x}", (0.28, 0.06, 0.16), (x, -2.51, 0.82), tail)
    for x in (-0.88, 0.88):
        for y in (-1.55, 1.55):
            wheel(f"tire_{x}_{y}", x, y, 0.38, 0.38, 0.26, tire)
            wheel(f"hub_{x}_{y}", x * 1.02, y, 0.38, 0.18, 0.28, hub)
    export_glb("car_pickup")


# ---------------------------------------------------------------------------
def car_van():
    reset_scene()
    paint = mat("paint", "white_off", rough=0.65)
    paint_d = mat("paint_dark", "metal_dark", rough=0.6)
    glass = mat("glass", "glass", rough=0.2)
    tire = mat("tire", "tire", rough=0.95)
    hub = mat("hub", "metal", rough=0.5, metal=0.4)
    light = mat("light", "white_off", rough=0.4)
    tail = mat("tail", "red_cross", rough=0.4)
    # 1.95 x 4.9, altura 2.0
    box("body", (1.95, 4.9, 1.6), (0, 0, 1.15), paint)
    box("windshield", (1.72, 0.08, 0.6), (0, 2.44, 1.6), glass)
    for x in (-0.98, 0.98):
        box(f"side_window_{x}", (0.06, 1.1, 0.52), (x, 1.45, 1.6), glass)
    box("side_stripe", (1.97, 4.6, 0.2), (0, 0, 0.82), paint_d)
    box("bumper_f", (1.98, 0.2, 0.26), (0, 2.45, 0.48), paint_d)
    box("bumper_r", (1.98, 0.2, 0.26), (0, -2.45, 0.48), paint_d)
    for x in (-0.68, 0.68):
        box(f"headlight_{x}", (0.34, 0.06, 0.16), (x, 2.46, 0.86), light)
        box(f"taillight_{x}", (0.2, 0.06, 0.36), (x * 1.2, -2.46, 1.0), tail)
    for x in (-0.88, 0.88):
        for y in (-1.6, 1.6):
            wheel(f"tire_{x}_{y}", x, y, 0.36, 0.36, 0.26, tire)
            wheel(f"hub_{x}_{y}", x * 1.02, y, 0.36, 0.17, 0.28, hub)
    export_glb("car_van")


# ---------------------------------------------------------------------------
def car_wreck():
    reset_scene()
    rust = mat("rust", "rust_dark", rough=0.95)
    rust_l = mat("rust_light", "metal_rust", rough=0.95)
    dark = mat("dark", "black_matte", rough=0.9)
    glass = mat("glass", "glass", rough=0.5)
    tire = mat("tire", "tire", rough=0.95)
    # carcaça abandonada 1.85 x 4.3, capô aberto, sem roda dianteira esquerda
    box("body", (1.85, 4.3, 0.6), (0, 0, 0.62), rust)
    box("cabin_glass", (1.62, 2.0, 0.44), (0, -0.3, 1.14), glass)
    box("cabin_roof", (1.68, 2.1, 0.08), (0, -0.3, 1.4), rust_l)
    # capô aberto (dobradiça junto ao para-brisas, ponta levantada)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.78, 1.12))
    hood = bpy.context.active_object
    hood.name = "hood_open"
    hood.scale = (1.7, 1.25, 0.08)
    hood.rotation_euler[0] = math.radians(22.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    hood.data.materials.append(rust_l)
    box("engine_bay", (1.5, 1.2, 0.1), (0, 1.72, 0.93), dark)
    box("bumper_f", (1.88, 0.18, 0.2), (0.05, 2.12, 0.42), dark)
    box("bumper_r", (1.88, 0.18, 0.2), (0, -2.12, 0.44), dark)
    box("door_missing_gap", (0.04, 0.95, 0.5), (-0.93, 0.2, 0.7), dark)
    for x in (-0.84, 0.84):
        box(f"taillight_{x}", (0.3, 0.06, 0.1), (x, -2.16, 0.76), dark)
    # rodas: 3 presentes, falta a dianteira esquerda (eixo à vista)
    for x, y in ((-0.84, -1.3), (0.84, -1.3), (0.84, 1.3)):
        wheel(f"tire_{x}_{y}", x, y, 0.32, 0.32, 0.24, tire)
    cyl("brake_disc", 0.2, 0.08, (-0.78, 1.3, 0.32), rust_l, verts=8, rot=(0, HALF_PI, 0))
    # sucata no chão junto ao carro
    box("debris_a", (0.6, 0.4, 0.12), (-1.25, 1.0, 0.06), rust_l, rot_z=0.4)
    box("debris_b", (0.35, 0.3, 0.1), (1.2, -1.6, 0.05), rust, rot_z=-0.3)
    export_glb("car_wreck")


# ---------------------------------------------------------------------------
def train_wagon():
    reset_scene()
    body_m = mat("body", "metal_rust", rough=0.9)
    body_d = mat("body_dark", "rust_dark", rough=0.9)
    roof_m = mat("roof", "roof_gray", rough=0.85)
    metal_d = mat("metal_dark", "metal_dark", rough=0.7, metal=0.3)
    tire = mat("tire", "tire", rough=0.95)
    # vagão de mercadorias 3.0 x 12.0, frente +Y
    box("chassis", (2.7, 11.9, 0.3), (0, 0, 1.15), metal_d)
    box("body", (3.0, 12.0, 2.6), (0, 0, 2.6), body_m)
    box("top", (3.06, 12.06, 0.16), (0, 0, 3.98), roof_m)
    box("band_top", (3.05, 12.05, 0.16), (0, 0, 3.3), body_d)
    box("band_bottom", (3.05, 12.05, 0.16), (0, 0, 1.7), body_d)
    # portas deslizantes laterais (uma entreaberta)
    box("door_l", (0.1, 2.8, 2.2), (-1.53, 0.0, 2.55), body_d)
    box("door_r", (0.1, 2.8, 2.2), (1.53, 0.8, 2.55), body_d)
    box("door_opening", (0.06, 1.6, 2.0), (1.52, -0.8, 2.55), mat("dark", "black_matte"))
    # bogies + rodas
    for y in (-4.2, 4.2):
        box(f"bogie_{y}", (2.1, 2.4, 0.5), (0, y, 0.75), metal_d)
        for dy in (-0.8, 0.8):
            for x in (-1.05, 1.05):
                cyl(f"wheel_{x}_{y}_{dy}", 0.45, 0.2, (x, y + dy, 0.45), tire,
                    verts=10, rot=(0, HALF_PI, 0))
    # tampões / engates
    for x in (-0.8, 0.8):
        cyl(f"buffer_f_{x}", 0.18, 0.45, (x, 6.15, 1.15), metal_d,
            verts=8, rot=(HALF_PI, 0, 0))
        cyl(f"buffer_r_{x}", 0.18, 0.45, (x, -6.15, 1.15), metal_d,
            verts=8, rot=(HALF_PI, 0, 0))
    export_glb("train_wagon")


if __name__ == "__main__":
    for fn in (car_sedan, car_pickup, car_van, car_wreck, train_wagon):
        fn()
    print("[zm] veículos concluídos")
