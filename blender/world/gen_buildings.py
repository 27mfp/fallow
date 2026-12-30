"""Gera os edifícios da Zona Morta: blender --background --python blender/world/gen_buildings.py

Todos os edifícios: origem no centro da base (z=0), frente (+Y) com porta/montra.
Telhados são objetos separados com nome a começar por "roof" (cutaway no motor).
"""
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from lib import (reset_scene, mat, export_glb, box, cyl, cone, wedge,  # noqa: E402
                 wall_front, window, door, flat_roof)


# ---------------------------------------------------------------------------
def house_a():
    reset_scene()
    wood = mat("wood", "wood")
    wood_dark = mat("wood_dark", "wood_dark")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.35)
    frame = mat("frame", "wood_light")
    conc = mat("concrete_dark", "concrete_dark")
    # base + paredes 6 x 8, altura 2.7
    box("slab", (6.4, 8.4, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", 6, 0.25, 2.7, 0.2, wood, 3.875, 1.0, 2.05, 0.0)
    box("wall_back", (6, 0.25, 2.7), (0, -3.875, 1.55), wood)
    box("wall_l", (0.25, 7.75, 2.7), (-2.875, 0, 1.55), wood)
    box("wall_r", (0.25, 7.75, 2.7), (2.875, 0, 1.55), wood)
    door("door", 0, 3.88, 0.95, 2.0, wood_dark)
    for x in (-1.9, 1.9):
        window(f"win_f_{x}", x, 3.9, 1.75, 0.9, 0.9, "X", glass, frame)
        window(f"win_b_{x}", x, -3.9, 1.75, 0.9, 0.9, "X", glass, frame)
    for x in (-2.92, 2.92):
        for y in (-1.8, 1.8):
            window(f"win_s_{x}_{y}", x, y, 1.75, 0.9, 0.9, "Y", glass, frame)
    wedge("roof_house_a", (6.7, 8.7, 1.9), (0, 0, 2.9), roof)
    box("chimney", (0.55, 0.7, 4.6), (1.9, -4.1, 2.4), conc)
    export_glb("house_a")


# ---------------------------------------------------------------------------
def house_b():
    reset_scene()
    brick = mat("brick", "brick")
    brick_d = mat("brick_dark", "brick_dark")
    roof = mat("roof_rust", "roof_rust")
    glass = mat("glass", "glass", rough=0.35)
    frame = mat("frame", "concrete")
    conc = mat("concrete_dark", "concrete_dark")
    door_m = mat("door", "wood_dark")
    W, D, H = 8, 10, 5.5
    box("slab", (8.4, 10.4, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.3, H, 0.2, brick, 4.85, 1.0, 2.1, 0.0)
    box("wall_back", (W, 0.3, H), (0, -4.85, 0.2 + H / 2), brick)
    box("wall_l", (0.3, 9.7, H), (-3.85, 0, 0.2 + H / 2), brick)
    box("wall_r", (0.3, 9.7, H), (3.85, 0, 0.2 + H / 2), brick)
    # cinta entre pisos
    box("floor_band", (8.25, 10.25, 0.22), (0, 0, 0.2 + 2.75), conc)
    door("door", 0, 4.9, 0.95, 2.05, door_m)
    for z in (1.8, 4.45):
        for x in (-2.4, 2.4):
            window(f"win_f_{z}_{x}", x, 4.92, z, 1.0, 1.0, "X", glass, frame)
            window(f"win_b_{z}_{x}", x, -4.92, z, 1.0, 1.0, "X", glass, frame)
        for y in (-2.6, 2.6):
            window(f"win_s_{z}_{y}_l", -3.92, y, z, 1.0, 1.0, "Y", glass, frame)
            window(f"win_s_{z}_{y}_r", 3.92, y, z, 1.0, 1.0, "Y", glass, frame)
    wedge("roof_house_b", (8.9, 10.9, 2.3), (0, 0, 0.2 + H), roof)
    box("chimney", (0.55, 0.75, 7.4), (4.32, -2.5, 3.9), brick_d)
    export_glb("house_b")


# ---------------------------------------------------------------------------
def shop_small():
    reset_scene()
    wall = mat("concrete", "concrete")
    conc = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.3)
    metal = mat("metal_dark", "metal_dark")
    sign = mat("sign", "white_off")
    accent = mat("accent", "yellow_faded")
    door_m = mat("door", "wood_dark")
    W, D, H = 10, 8, 3.3
    box("slab", (10.4, 8.4, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.3, H, 0.2, wall, 3.85, 2.4, 2.55, 0.0)
    box("wall_back", (W, 0.3, H), (0, -3.85, 0.2 + H / 2), wall)
    box("wall_l", (0.3, 7.7, H), (-4.85, 0, 0.2 + H / 2), wall)
    box("wall_r", (0.3, 7.7, H), (4.85, 0, 0.2 + H / 2), wall)
    for x in (-3.3, 3.3):
        box(f"storefront_frame_{x}", (2.9, 0.12, 2.45), (x, 3.9, 1.65), metal)
        box(f"storefront_glass_{x}", (2.6, 0.14, 2.15), (x, 3.9, 1.65), glass)
    box("door_frame", (2.5, 0.1, 2.6), (0, 3.9, 1.5), metal)
    box("door_glass", (2.25, 0.14, 2.5), (0, 3.9, 1.47), glass)
    # toldo + letreiro
    box("awning", (9.2, 1.5, 0.12), (0, 4.55, 2.9), accent)
    box("sign_board", (5.2, 0.28, 0.85), (0, 4.15, 3.9), sign)
    box("sign_stripe", (5.26, 0.06, 0.18), (0, 4.31, 3.9), accent)
    flat_roof("roof_shop_small", 10.4, 8.4, 0.3, 3.5, roof)
    box("rooftop_unit", (1.4, 1.0, 0.7), (3.0, -2.2, 4.15), metal)
    export_glb("shop_small")


# ---------------------------------------------------------------------------
def pharmacy():
    reset_scene()
    wall = mat("concrete", "concrete")
    conc = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.3)
    metal = mat("metal_dark", "metal_dark")
    white = mat("white", "white_off")
    cross = mat("green_cross", "green_cross")
    moss = mat("moss", "moss")
    W, D, H = 12, 10, 3.6
    box("slab", (12.4, 10.4, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.3, H, 0.2, wall, 4.85, 2.2, 2.6, 0.0)
    box("wall_back", (W, 0.3, H), (0, -4.85, 0.2 + H / 2), wall)
    box("wall_l", (0.3, 9.7, H), (-5.85, 0, 0.2 + H / 2), wall)
    box("wall_r", (0.3, 9.7, H), (5.85, 0, 0.2 + H / 2), wall)
    for x in (-3.6, 3.6):
        box(f"storefront_frame_{x}", (3.5, 0.12, 2.35), (x, 4.9, 1.65), metal)
        box(f"storefront_glass_{x}", (3.2, 0.14, 2.05), (x, 4.9, 1.65), glass)
    box("door_frame", (2.3, 0.1, 2.65), (0, 4.9, 1.52), metal)
    box("door_glass", (2.05, 0.14, 2.5), (0, 4.9, 1.48), glass)
    box("awning", (11.2, 1.4, 0.14), (0, 5.6, 3.05), moss)
    # tabuleiro com cruz verde por cima da entrada
    box("sign_board", (2.6, 0.3, 2.0), (0, 5.1, 4.85), white)
    box("cross_v", (0.42, 0.12, 1.35), (0, 5.29, 4.85), cross)
    box("cross_h", (1.35, 0.12, 0.42), (0, 5.29, 4.85), cross)
    box("sign_post_l", (0.18, 0.18, 1.0), (-1.0, 5.1, 3.95), conc)
    box("sign_post_r", (0.18, 0.18, 1.0), (1.0, 5.1, 3.95), conc)
    flat_roof("roof_pharmacy", 12.4, 10.4, 0.3, 3.8, roof)
    box("rooftop_unit", (1.6, 1.1, 0.8), (-3.5, -2.5, 4.5), metal)
    box("rooftop_unit_b", (1.2, 1.1, 0.8), (3.5, -2.5, 4.5), metal)
    export_glb("pharmacy")


# ---------------------------------------------------------------------------
def electronics_shop():
    reset_scene()
    wall = mat("concrete_dark", "concrete_dark")
    conc = mat("concrete", "concrete")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.25)
    metal = mat("metal_dark", "metal_dark")
    blue = mat("sign_blue", "sign_blue")
    white = mat("white", "white_off")
    W, D, H = 12, 10, 3.8
    box("slab", (12.4, 10.4, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.3, H, 0.2, wall, 4.85, 2.4, 2.6, 0.0)
    box("wall_back", (W, 0.3, H), (0, -4.85, 0.2 + H / 2), wall)
    box("wall_l", (0.3, 9.7, H), (-5.85, 0, 0.2 + H / 2), wall)
    box("wall_r", (0.3, 9.7, H), (5.85, 0, 0.2 + H / 2), wall)
    for x in (-3.5, 3.5):
        box(f"storefront_frame_{x}", (3.6, 0.12, 2.4), (x, 4.9, 1.65), metal)
        box(f"storefront_glass_{x}", (3.3, 0.14, 2.1), (x, 4.9, 1.65), glass)
    box("door_frame", (2.5, 0.1, 2.65), (0, 4.9, 1.52), metal)
    box("door_glass", (2.25, 0.14, 2.5), (0, 4.9, 1.48), glass)
    # faixa luminosa azul sobre a montra
    box("sign_band", (10.5, 0.28, 0.95), (0, 4.95, 3.6), blue)
    box("sign_stripe", (10.56, 0.08, 0.16), (0, 5.1, 3.6), white)
    flat_roof("roof_electronics_shop", 12.4, 10.4, 0.3, 4.0, roof)
    for x in (-3.5, 3.5):
        box(f"ac_{x}", (1.5, 1.1, 0.8), (x, -2.5, 4.7), conc)
        cyl(f"ac_fan_{x}", 0.38, 0.08, (x, -2.5, 5.14), metal, verts=8)
    box("sat_dish", (0.9, 0.9, 0.25), (0.5, -3.2, 4.35), white)
    export_glb("electronics_shop")


# ---------------------------------------------------------------------------
def gun_shop():
    reset_scene()
    wall = mat("concrete_dark", "concrete_dark")
    conc = mat("concrete", "concrete")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.2)
    metal = mat("metal_dark", "metal_dark")
    black = mat("black", "black_matte")
    accent = mat("accent", "yellow_faded")
    door_m = mat("door", "metal_rust", metal=0.3)
    W, D, H = 10, 8, 3.4
    box("slab", (10.4, 8.4, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.3, H, 0.2, wall, 3.85, 1.3, 2.25, 0.0)
    box("wall_back", (W, 0.3, H), (0, -3.85, 0.2 + H / 2), wall)
    box("wall_l", (0.3, 7.7, H), (-4.85, 0, 0.2 + H / 2), wall)
    box("wall_r", (0.3, 7.7, H), (4.85, 0, 0.2 + H / 2), wall)
    door("door", 0, 3.9, 1.15, 2.15, door_m, thick=0.14)
    box("door_band", (1.2, 0.18, 0.25), (0, 3.9, 1.6), metal)
    for x in (-2.9, 2.9):
        window(f"win_{x}", x, 3.92, 1.85, 1.7, 1.0, "X", glass, metal)
        for i in range(5):
            bx = x - 0.64 + i * 0.32
            box(f"bar_{x}_{i}", (0.05, 0.06, 1.15), (bx, 4.06, 1.85), metal)
    box("sign_board", (4.4, 0.3, 0.8), (0, 4.1, 3.85), black)
    box("sign_stripe", (4.46, 0.08, 0.16), (0, 4.26, 3.85), accent)
    box("sign_stripe2", (4.46, 0.08, 0.08), (0, 4.26, 3.65), accent)
    flat_roof("roof_gun_shop", 10.4, 8.4, 0.3, 3.6, roof)
    box("camera", (0.18, 0.35, 0.18), (3.8, 4.1, 3.15), metal)
    export_glb("gun_shop")


# ---------------------------------------------------------------------------
def hospital_block():
    reset_scene()
    wall = mat("concrete", "concrete")
    conc = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.25)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.25)
    red = mat("red_cross", "red_cross")
    white = mat("white", "white_off")
    W, D, FH, NF = 20, 15, 3.0, 4
    H = FH * NF - 0.4  # 11.6
    top = 0.2 + H
    box("slab", (20.5, 15.5, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.35, H, 0.2, wall, 7.325, 3.0, 2.6, 0.0)
    box("wall_back", (W, 0.35, H), (0, -7.325, 0.2 + H / 2), wall)
    box("wall_l", (0.35, 14.65, H), (-9.825, 0, 0.2 + H / 2), wall)
    box("wall_r", (0.35, 14.65, H), (9.825, 0, 0.2 + H / 2), wall)
    box("door_glass", (2.9, 0.14, 2.5), (0, 7.42, 1.45), glass_lit)
    box("door_frame", (3.2, 0.12, 2.65), (0, 7.38, 1.5), conc)
    # janelas (4 pisos)
    for f in range(NF):
        z = 0.2 + f * FH + 1.75
        for x in (-4.5, -8.0, 4.5, 8.0):
            window(f"win_f_{f}_{x}", x, 7.55, z, 1.4, 1.1, "X", glass)
            window(f"win_b_{f}_{x}", x, -7.55, z, 1.4, 1.1, "X", glass)
        for y in (-4.5, 4.5):
            window(f"win_l_{f}_{y}", -10.05, y, z, 1.4, 1.1, "Y", glass)
            window(f"win_r_{f}_{y}", 10.05, y, z, 1.4, 1.1, "Y", glass)
    # cruz vermelha na fachada
    box("sign_back", (3.6, 0.18, 3.6), (0, 7.56, 9.6), white)
    box("cross_v", (0.75, 0.16, 2.4), (0, 7.68, 9.6), red)
    box("cross_h", (2.4, 0.16, 0.75), (0, 7.68, 9.6), red)
    # entrada: pala + pilares
    box("entrance_canopy", (6.5, 2.4, 0.25), (0, 8.6, 3.0), conc)
    box("entrance_step", (6.5, 2.2, 0.25), (0, 8.5, 0.125), conc)
    for x in (-2.8, 2.8):
        box(f"entrance_pillar_{x}", (0.3, 0.3, 2.7), (x, 9.5, 1.35), conc)
    flat_roof("roof_hospital_block", 20.6, 15.6, 0.35, top, roof)
    box("roof_stairwell", (4.0, 3.0, 2.2), (-5.0, -3.0, top + 1.45), conc)
    export_glb("hospital_block")


# ---------------------------------------------------------------------------
def factory_warehouse():
    reset_scene()
    wall = mat("concrete", "concrete")
    conc = mat("concrete_dark", "concrete_dark")
    metal = mat("metal", "metal")
    metal_d = mat("metal_dark", "metal_dark")
    rust = mat("metal_rust", "metal_rust")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.3)
    W, D, H = 20, 30, 8.0
    box("slab", (20.6, 30.6, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.4, H, 0.2, wall, 14.8, 6.0, 5.5, 0.0)
    box("wall_back", (W, 0.4, H), (0, -14.8, 0.2 + H / 2), wall)
    box("wall_l", (0.4, 29.6, H), (-9.8, 0, 0.2 + H / 2), wall)
    box("wall_r", (0.4, 29.6, H), (9.8, 0, 0.2 + H / 2), wall)
    # portão de enrolar
    box("roller_door", (5.9, 0.14, 5.4), (0, 15.0, 2.9), metal_d)
    box("roller_door_top", (6.2, 0.3, 0.4), (0, 15.05, 5.75), metal)
    # janelas altas laterais
    for y in (-10, -3.5, 3.5, 10):
        window(f"win_l_{y}", -10.05, y, 6.3, 2.6, 0.9, "Y", glass)
        window(f"win_r_{y}", 10.05, y, 6.3, 2.6, 0.9, "Y", glass)
    # porta secundária
    box("side_door", (1.1, 0.12, 2.1), (7.0, 15.0, 1.25), metal_d)
    # cais de carga
    box("loading_dock", (9.0, 2.2, 0.5), (0, 16.3, 0.25), conc)
    wedge("roof_factory_warehouse", (21.0, 31.0, 3.4), (0, 0, 0.2 + H), roof)
    # chaminés + tanques exteriores
    for y in (4.0, 9.5):
        cyl(f"chimney_{y}", 0.65, 12.5, (-11.3, y, 6.25), rust, verts=8)
    for y in (-9.0, -5.5):
        cyl(f"tank_{y}", 1.3, 3.0, (11.9, y, 1.5), metal, verts=10)
    export_glb("factory_warehouse")


# ---------------------------------------------------------------------------
def mall_entrance():
    reset_scene()
    wall = mat("concrete_dark", "concrete_dark")
    conc = mat("concrete", "concrete")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.2)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.2)
    metal = mat("metal_dark", "metal_dark")
    blue = mat("sign_blue", "sign_blue")
    accent = mat("accent", "yellow_faded")
    W, D, H = 15, 10, 6.6
    box("slab", (15.5, 10.5, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.35, H, 0.2, wall, 4.825, 4.0, 3.2, 0.0)
    box("wall_back", (W, 0.35, H), (0, -4.825, 0.2 + H / 2), wall)
    box("wall_l", (0.35, 9.65, H), (-7.325, 0, 0.2 + H / 2), wall)
    box("wall_r", (0.35, 9.65, H), (7.325, 0, 0.2 + H / 2), wall)
    # fachada de vidro
    for x in (-4.6, 4.6):
        box(f"glass_{x}", (4.4, 0.14, 4.8), (x, 4.95, 2.7), glass)
    for x in (-2.25, 2.25, -6.8, 6.8):
        box(f"mullion_{x}", (0.18, 0.26, 6.2), (x, 4.95, 3.3), metal)
    box("door_glass", (3.9, 0.16, 3.1), (0, 4.95, 1.75), glass_lit)
    box("door_frame_top", (4.3, 0.3, 0.2), (0, 4.95, 3.3), metal)
    box("upper_glass", (13.4, 0.14, 1.5), (0, 4.95, 5.65), glass_lit)
    # pala de entrada
    box("canopy", (10.0, 2.6, 0.25), (0, 6.2, 3.7), conc)
    for x in (-4.6, 4.6):
        box(f"canopy_pillar_{x}", (0.3, 0.3, 3.5), (x, 7.3, 1.9), metal)
    # letreiro
    box("sign_board", (9.0, 0.35, 1.25), (0, 5.15, 7.35), blue)
    box("sign_stripe", (9.06, 0.1, 0.22), (0, 5.36, 7.35), accent)
    # pilares interiores (visíveis no cutaway)
    for x in (-4.0, 4.0):
        for y in (-2.0, 2.0):
            box(f"column_{x}_{y}", (0.6, 0.6, 6.4), (x, y, 3.4), conc)
    flat_roof("roof_mall_entrance", 15.6, 10.6, 0.35, 0.2 + H, roof)
    export_glb("mall_entrance")


# ---------------------------------------------------------------------------
def train_station():
    reset_scene()
    brick = mat("brick", "brick")
    conc = mat("concrete", "concrete")
    conc_d = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_gray", "roof_gray")
    canopy_m = mat("roof_rust", "roof_rust")
    glass = mat("glass", "glass", rough=0.3)
    frame = mat("frame", "concrete_dark")
    metal = mat("metal_dark", "metal_dark")
    blue = mat("sign_blue", "sign_blue")
    white = mat("white", "white_off")
    wood = mat("wood", "wood")
    # edifício 12 x 5 atrás (y de -4.5 a 0.5)
    box("slab", (12.4, 5.4, 0.2), (0, -2.0, 0.1), conc_d)
    wall_front("wall_front", 12, 0.3, 3.2, 0.2, brick, 0.35, 2.0, 2.4, 0.0)
    box("wall_back", (12, 0.3, 3.2), (0, -4.35, 1.8), brick)
    box("wall_l", (0.3, 4.4, 3.2), (-5.85, -2.0, 1.8), brick)
    box("wall_r", (0.3, 4.4, 3.2), (5.85, -2.0, 1.8), brick)
    box("door", (1.9, 0.1, 2.35), (0, 0.42, 1.375), conc_d)
    for x in (-3.8, 3.8):
        window(f"win_{x}", x, 0.42, 1.95, 1.5, 1.3, "X", glass, frame)
    flat_roof("roof_station", 12.5, 5.5, 0.3, 3.4, roof)
    # plataforma 18 x 5 à frente (y 0.5..5.5, topo z=0.35)
    box("platform", (18, 5.0, 0.35), (0, 3.0, 0.175), conc)
    box("platform_edge", (18, 0.25, 0.36), (0, 5.42, 0.18), white)
    # cobertura da plataforma + colunas
    box("roof_station_canopy", (12.5, 4.2, 0.25), (0, 3.0, 3.55), canopy_m)
    for x in (-5.6, 5.6):
        for y in (1.3, 4.6):
            cyl(f"col_{x}_{y}", 0.12, 3.05, (x, y, 1.875), metal, verts=8)
    # relógio/letreiro na empena
    box("sign_board", (3.8, 0.22, 0.75), (0, 0.58, 3.85), blue)
    cyl("clock", 0.34, 0.12, (0, 0.72, 3.85), white, verts=10, rot=(math.pi / 2, 0, 0))
    box("clock_hand_v", (0.05, 0.05, 0.24), (0, 0.79, 3.92), metal)
    box("clock_hand_h", (0.18, 0.05, 0.05), (0.08, 0.79, 3.85), metal)
    # banco na plataforma
    box("bench_seat", (2.2, 0.5, 0.1), (3.2, 2.4, 0.82), wood)
    box("bench_back", (2.2, 0.1, 0.45), (3.2, 2.18, 1.12), wood)
    for x in (2.3, 4.1):
        box(f"bench_leg_{x}", (0.1, 0.45, 0.45), (x, 2.4, 0.575), metal)
    export_glb("train_station")


# ---------------------------------------------------------------------------
def farm_barn():
    reset_scene()
    red = mat("barn_red", "barn_red")
    wood = mat("wood_dark", "wood_dark")
    conc = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_rust", "roof_rust")
    metal = mat("metal", "metal")
    rust = mat("metal_rust", "metal_rust")
    white = mat("white", "white_off")
    W, D, H = 10, 14, 4.0
    box("slab", (10.5, 14.5, 0.2), (0, 0, 0.1), conc)
    wall_front("wall_front", W, 0.3, H, 0.2, red, 6.85, 3.2, 3.3, 0.0)
    box("wall_back", (W, 0.3, H), (0, -6.85, 0.2 + H / 2), red)
    box("wall_l", (0.3, 13.7, H), (-4.85, 0, 0.2 + H / 2), red)
    box("wall_r", (0.3, 13.7, H), (4.85, 0, 0.2 + H / 2), red)
    # portas duplas do celeiro
    for x in (-0.82, 0.82):
        box(f"barn_door_{x}", (1.58, 0.12, 3.2), (x, 6.92, 1.8), wood)
        box(f"barn_door_brace_{x}", (0.12, 0.05, 3.0), (x, 7.0, 1.8), white)
    box("door_header", (3.4, 0.2, 0.22), (0, 6.95, 3.5), white)
    # telhado gambrel: duas águas sobrepostas (empenas desalinhadas para evitar z-fighting)
    wedge("roof_barn_lower", (11.0, 15.0, 1.7), (0, 0, 0.2 + H), roof)
    wedge("roof_barn_upper", (7.4, 14.94, 2.7), (0, 0, 0.2 + H), roof)
    # silo
    cyl("silo", 2.0, 8.0, (7.4, -3.0, 4.0), conc, verts=12)
    cone("silo_top", 2.15, 0.25, 1.3, (7.4, -3.0, 8.65), rust, verts=12)
    cyl("silo_band", 2.06, 0.25, (7.4, -3.0, 5.0), metal, verts=12)
    export_glb("farm_barn")


# ---------------------------------------------------------------------------
def gas_station():
    reset_scene()
    conc = mat("concrete", "concrete")
    conc_d = mat("concrete_dark", "concrete_dark")
    wall = mat("wall", "white_off")
    roof = mat("roof_gray", "roof_gray")
    canopy = mat("canopy", "roof_rust")
    accent = mat("accent", "yellow_faded")
    glass = mat("glass", "glass", rough=0.3)
    frame = mat("frame", "concrete_dark")
    metal = mat("metal_dark", "metal_dark")
    blue = mat("sign_blue", "sign_blue")
    red = mat("red", "red_cross")
    # quiosque 6 x 5 atrás (y -5.5..-0.5)
    box("slab", (6.4, 5.4, 0.2), (0, -3.0, 0.1), conc_d)
    wall_front("wall_front", 6, 0.3, 3.0, 0.2, wall, -0.65, 1.4, 2.2, 0.0)
    box("wall_back", (6, 0.3, 3.0), (0, -5.35, 1.7), wall)
    box("wall_l", (0.3, 4.4, 3.0), (-2.85, -3.0, 1.7), wall)
    box("wall_r", (0.3, 4.4, 3.0), (2.85, -3.0, 1.7), wall)
    box("door", (1.3, 0.1, 2.15), (0, -0.58, 1.275), metal)
    for x in (-1.9, 1.9):
        window(f"win_{x}", x, -0.56, 1.9, 1.3, 1.1, "X", glass, frame)
    flat_roof("roof_gas_kiosk", 6.4, 5.4, 0.3, 3.2, roof)
    box("kiosk_sign", (4.6, 0.22, 0.65), (0, -0.5, 3.65), blue)
    box("kiosk_sign_stripe", (4.66, 0.06, 0.14), (0, -0.38, 3.65), accent)
    # cobertura das bombas (centro y=4.5)
    box("roof_gas_canopy", (11.0, 8.0, 0.45), (0, 4.5, 4.75), canopy)
    box("canopy_band", (11.12, 8.12, 0.18), (0, 4.5, 4.75), accent)
    for x in (-4.4, 4.4):
        cyl(f"pillar_{x}", 0.18, 4.35, (x, 4.5, 2.175), conc, verts=8)
    # ilhas + bombas
    for x in (-1.8, 1.8):
        box(f"island_{x}", (1.0, 3.0, 0.18), (x, 4.5, 0.09), conc_d)
        box(f"pump_{x}", (0.6, 0.55, 1.6), (x, 4.2, 0.98), metal)
        box(f"pump_top_{x}", (0.66, 0.6, 0.28), (x, 4.2, 1.92), blue)
        box(f"pump_screen_{x}", (0.42, 0.05, 0.3), (x, 4.5, 1.35), accent)
        box(f"pump_side_{x}", (0.6, 0.55, 1.6), (x, 4.9, 0.98), metal)
    # poste de preços
    cyl("price_pole", 0.1, 4.6, (-6.5, 8.8, 2.3), metal, verts=8)
    box("price_board", (1.8, 0.3, 1.5), (-6.5, 8.8, 5.2), blue)
    box("price_stripe", (1.86, 0.08, 0.3), (-6.5, 8.97, 5.55), red)
    box("price_stripe2", (1.86, 0.08, 0.3), (-6.5, 8.97, 4.95), accent)
    export_glb("gas_station")


# ---------------------------------------------------------------------------
def hideout_shack():
    reset_scene()
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    conc = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_rust", "roof_rust")
    glass = mat("glass", "glass", rough=0.3)
    tarp = mat("tarp", "tarp")
    metal = mat("metal_dark", "metal_dark")
    W, D, H = 4, 5, 2.2
    box("slab", (4.3, 5.3, 0.15), (0, 0, 0.075), conc)
    wall_front("wall_front", W, 0.2, H, 0.15, wood, 2.4, 0.9, 1.9, 0.0)
    box("wall_back", (W, 0.2, H), (0, -2.4, 0.15 + H / 2), wood)
    box("wall_l", (0.2, 4.8, H), (-1.9, 0, 0.15 + H / 2), wood)
    box("wall_r", (0.2, 4.8, H), (1.9, 0, 0.15 + H / 2), wood)
    box("door_tarp", (0.85, 0.08, 1.85), (0, 2.46, 1.075), tarp)
    window("win_l", -1.94, 0.6, 1.45, 0.7, 0.6, "Y", glass, wood_d)
    window("win_r", 1.94, 0.6, 1.45, 0.7, 0.6, "Y", glass, wood_d)
    # telhado de chapa inclinado para trás (objeto separado)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 2.78))
    r = bpy.context.active_object
    r.name = "roof_shack"
    r.scale = (4.9, 5.9, 0.12)
    r.rotation_euler[0] = math.radians(9.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    r.data.materials.append(roof)
    # prancha de madeira + bidão decorativo junto à parede
    box("plank", (0.25, 0.05, 2.0), (1.2, 2.53, 1.0), wood_d)
    cyl("drum", 0.3, 0.9, (2.6, 1.9, 0.45), metal, verts=10)
    export_glb("hideout_shack")


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    for fn in (house_a, house_b, shop_small, pharmacy, electronics_shop,
               gun_shop, hospital_block, factory_warehouse, mall_entrance,
               train_station, farm_barn, gas_station, hideout_shack):
        fn()
    print("[zm] edifícios concluídos")
