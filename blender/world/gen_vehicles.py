"""Gera os 5 veículos da Zona Morta:
    blender --background --python blender/world/gen_vehicles.py

Convenções:
- Frente do veículo virada para +Y em Blender (-Z em glTF).
- Origem no centro da base, z = 0 na base das rodas.
- Nenhum objeto tem nome a começar por "roof" (evita cutaway de edifícios).
- Low-poly flat shading, paleta sombria em lib.py, sem texturas externas.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402
from lib import (  # noqa: E402
    reset_scene,
    mat,
    export_glb,
    box,
    cyl,
    make_mesh,
    rbox,
    tbox,
    profile_x,
    profile_y,
)

HALF_PI = math.pi / 2.0


# ---------------------------------------------------------------------------
# Auxiliares de geometria automóvel e ferroviária
# ---------------------------------------------------------------------------
def strut(name, p1, p2, wx, wy, mat_ref):
    """Barra prismática orientada entre dois pontos 3D (pilares A/B/C, barras, etc.)."""
    v1 = Vector(p1)
    v2 = Vector(p2)
    d = v2 - v1
    length = d.length
    if length < 1e-5:
        return None
    u = d / length
    ref = Vector((1.0, 0.0, 0.0)) if abs(u.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    fy = u.cross(ref).normalized()
    fx = fy.cross(u).normalized()
    mid = (v1 + v2) * 0.5
    hx, hy, hl = wx * 0.5, wy * 0.5, length * 0.5
    signs = [
        (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1,  1), (1, -1,  1), (1, 1,  1), (-1, 1,  1),
    ]
    verts = [tuple(mid + fx * (sx * hx) + fy * (sy * hy) + u * (sz * hl))
             for sx, sy, sz in signs]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    return make_mesh(name, verts, faces, mat_ref=mat_ref)


def car_wheel(prefix, x, y, r, width, side, tire_m, rim_m, hub_m,
              verts=10, z_center=None, rim_ratio=0.58):
    """Roda detalhada: pneu com cava exterior reentrante, jante metálica e cubo central.

    side = -1 para roda esquerda (-X), +1 para roda direita (+X).
    Base do pneu assenta exatamente em z = 0 quando z_center é None.
    """
    zc = r if z_center is None else z_center
    hw = width * 0.5
    x_in = x - side * hw
    x_out = x + side * hw
    recess = min(0.036, width * 0.16)
    x_rec = x_out - side * recess
    r_rim = r * rim_ratio

    angles = [2.0 * math.pi * i / verts for i in range(verts)]
    sin_a = [math.sin(a) for a in angles]
    cos_a = [-math.cos(a) for a in angles]

    v_tire = []
    for i in range(verts):
        v_tire.append((x_in,  y + r * sin_a[i],     zc + r * cos_a[i]))
    for i in range(verts):
        v_tire.append((x_out, y + r * sin_a[i],     zc + r * cos_a[i]))
    for i in range(verts):
        v_tire.append((x_out, y + r_rim * sin_a[i], zc + r_rim * cos_a[i]))
    for i in range(verts):
        v_tire.append((x_rec, y + r_rim * sin_a[i], zc + r_rim * cos_a[i]))

    n = verts
    f_tire = [tuple(range(n - 1, -1, -1))]
    for i in range(n):
        j = (i + 1) % n
        f_tire.append((i, j, n + j, n + i))
        f_tire.append((n + i, n + j, 2 * n + j, 2 * n + i))
        f_tire.append((2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i))
    make_mesh(f"{prefix}_tire", v_tire, f_tire, mat_ref=tire_m, triangulate_ngons=True)

    # Jante reentrante metálica
    x_rim = x_rec + side * 0.004
    r_dish = r_rim * 0.98
    v_rim = [(x_rim, y + r_dish * sin_a[i], zc + r_dish * cos_a[i]) for i in range(n)]
    f_rim = [tuple(range(n)) if side > 0 else tuple(range(n - 1, -1, -1))]
    mesh = bpy.data.meshes.new(f"{prefix}_rim")
    mesh.from_pydata(v_rim, [], f_rim)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for f in bm.faces:
        if (f.normal.x > 0) != (side > 0):
            f.normal_flip()
    bm.to_mesh(mesh)
    bm.free()
    o_rim = bpy.data.objects.new(f"{prefix}_rim", mesh)
    bpy.context.collection.objects.link(o_rim)
    o_rim.data.materials.append(rim_m)

    # Cubo central hexagonal saliente
    x_hub_in = x_rec + side * 0.003
    x_hub_out = x_rec + side * 0.026
    r_hub = r * 0.22
    hn = 6
    ha = [2.0 * math.pi * i / hn for i in range(hn)]
    v_hub = (
        [(x_hub_in,  y + r_hub * math.sin(a), zc - r_hub * math.cos(a)) for a in ha]
        + [(x_hub_out, y + r_hub * 0.85 * math.sin(a), zc - r_hub * 0.85 * math.cos(a)) for a in ha]
    )
    f_hub = [tuple(range(hn, 2 * hn))]
    for i in range(hn):
        j = (i + 1) % hn
        f_hub.append((i, j, hn + j, hn + i))
    make_mesh(f"{prefix}_hub", v_hub, f_hub, mat_ref=hub_m, triangulate_ngons=True)


def fender_arch(name, x_center, y_center, z_bot, z_top, ry_half, width_x,
                thick, mat_ref):
    """Guarda-lamas / cava trapezoidal saliente sobre uma roda."""
    ry_t = ry_half * 0.56
    pts = [
        (y_center - ry_half, z_bot),
        (y_center - ry_t, z_top),
        (y_center + ry_t, z_top),
        (y_center + ry_half, z_bot),
        (y_center + ry_half + thick, z_bot),
        (y_center + ry_t + thick * 0.72, z_top + thick),
        (y_center - ry_t - thick * 0.72, z_top + thick),
        (y_center - ry_half - thick, z_bot),
    ]
    return profile_x(name, pts, width_x, x_center=x_center, mat_ref=mat_ref)


def add_side_mirror(prefix, x_attach, y, z, side, stalk_m, body_m, tall=False):
    """Espelho retrovisor lateral com haste curta."""
    stalk_x = x_attach + side * 0.032
    box(f"{prefix}_stalk", (0.065, 0.038, 0.034), (stalk_x, y, z), stalk_m)
    if tall:
        box(f"{prefix}_head", (0.055, 0.085, 0.16), (x_attach + side * 0.08, y - 0.02, z + 0.04), body_m)
    else:
        box(f"{prefix}_head", (0.075, 0.095, 0.08), (x_attach + side * 0.08, y - 0.02, z + 0.02), body_m)


def train_wheel(name, x_tread, y, r_tread, r_flange, w_tread, w_flange,
                side, mat_ref, verts=8):
    """Roda ferroviária metálica com piso + flange cónico interior, base exata em z = 0.

    x_tread = posição X do centro do piso (±0.70 m para bitola 1.40 m de src/world.ts).
    side = -1 (lado -X, flange para +X) ou +1 (lado +X, flange para -X).
    """
    zc = r_flange
    x_out = x_tread + side * (w_tread * 0.5)
    x_mid = x_tread - side * (w_tread * 0.5)
    x_in = x_mid - side * w_flange

    angles = [2.0 * math.pi * i / verts for i in range(verts)]
    sin_a = [math.sin(a) for a in angles]
    cos_a = [-math.cos(a) for a in angles]

    v = (
        [(x_out, y + r_tread * sin_a[i],  zc + r_tread * cos_a[i]) for i in range(verts)]
        + [(x_mid, y + r_tread * sin_a[i],  zc + r_tread * cos_a[i]) for i in range(verts)]
        + [(x_in,  y + r_flange * sin_a[i], zc + r_flange * cos_a[i]) for i in range(verts)]
    )
    n = verts
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(2 * n, 3 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
        faces.append((n + i, n + j, 2 * n + j, 2 * n + i))
    return make_mesh(name, v, faces, mat_ref=mat_ref, triangulate_ngons=True)


def train_buffer(name, x, y_base, z, sy, mat_ref, verts=8):
    """Tampão de choque ferroviário em peça única escalonada (haste + prato)."""
    y0 = y_base
    y1 = y_base + sy * 0.21
    y2 = y_base + sy * 0.28
    r0, r1 = 0.10, 0.185
    angles = [2.0 * math.pi * i / verts for i in range(verts)]
    v = (
        [(x + r0 * math.cos(a), y0, z + r0 * math.sin(a)) for a in angles]
        + [(x + r0 * math.cos(a), y1, z + r0 * math.sin(a)) for a in angles]
        + [(x + r1 * math.cos(a), y2, z + r1 * math.sin(a)) for a in angles]
    )
    n = verts
    faces = [tuple(range(2 * n, 3 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
        faces.append((n + i, n + j, 2 * n + j, 2 * n + i))
    return make_mesh(name, v, faces, mat_ref=mat_ref, triangulate_ngons=True)


def ring_y(name, cx, y_center, cz, r_in, r_out, thick_y, mat_ref, verts=8):
    """Anel oco no plano XZ (volante de travão ferroviário)."""
    y0 = y_center - thick_y * 0.5
    y1 = y_center + thick_y * 0.5
    angles = [2.0 * math.pi * i / verts for i in range(verts)]
    v = (
        [(cx + r_out * math.cos(a), y0, cz + r_out * math.sin(a)) for a in angles]
        + [(cx + r_out * math.cos(a), y1, cz + r_out * math.sin(a)) for a in angles]
        + [(cx + r_in * math.cos(a),  y1, cz + r_in * math.sin(a))  for a in angles]
        + [(cx + r_in * math.cos(a),  y0, cz + r_in * math.sin(a))  for a in angles]
    )
    n = verts
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
        faces.append((n + i, n + j, 2 * n + j, 2 * n + i))
        faces.append((2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i))
        faces.append((3 * n + i, 3 * n + j, j, i))
    return make_mesh(name, v, faces, mat_ref=mat_ref)


# ---------------------------------------------------------------------------
# 1. car_sedan — Sedan dos anos 90 (azul-acinzentado gasto)
#    Pegada alvo: ~1.95 x 4.50 m, altura ~1.48 m
# ---------------------------------------------------------------------------
def car_sedan():
    reset_scene()
    paint = mat("paint", "sign_blue", rough=0.62)
    trim = mat("trim", "metal_dark", rough=0.72)
    bumper_m = mat("bumper", "black_matte", rough=0.78)
    glass = mat("glass", "glass", rough=0.28, metal=0.15)
    interior = mat("interior", "interior_dark", rough=0.95)
    tire_m = mat("tire", "tire", rough=0.95)
    rim_m = mat("rim", "chrome_worn", rough=0.45, metal=0.55)
    hub_m = mat("hub", "metal_dark", rough=0.55, metal=0.4)
    light_m = mat("headlight", "white_off", rough=0.35)
    amber_m = mat("amber", "amber", rough=0.38)
    tail_m = mat("taillight", "red_cross", rough=0.38)
    chrome_m = mat("chrome", "chrome_worn", rough=0.42, metal=0.65)
    plate_m = mat("plate", "white_off", rough=0.68)

    body_pts = [
        (2.15, 0.36),
        (2.17, 0.72),
        (0.92, 0.89),
        (-1.28, 0.90),
        (-2.11, 0.84),
        (-2.17, 0.78),
        (-2.15, 0.38),
        (-1.76, 0.30),
        (-1.57, 0.65),
        (-1.11, 0.65),
        (-0.92, 0.25),
        (0.92, 0.25),
        (1.11, 0.65),
        (1.57, 0.65),
        (1.76, 0.30),
    ]
    profile_x("body_main", body_pts, 1.82, x_center=0.0, mat_ref=paint)
    box("underbody", (1.28, 3.94, 0.38), (0.0, 0.0, 0.44), interior)

    for sx in (-1, 1):
        for wy in (-1.34, 1.34):
            fender_arch(
                f"fender_{sx}_{wy}",
                x_center=sx * 0.915,
                y_center=wy,
                z_bot=0.28,
                z_top=0.66,
                ry_half=0.41,
                width_x=0.07,
                thick=0.055,
                mat_ref=paint,
            )

    tbox(
        "cabin_glass",
        bottom_size=(1.64, 2.14),
        top_size=(1.34, 1.12),
        height=0.52,
        loc=(0.0, -0.16, 0.88),
        mat_ref=glass,
        top_offset=(0.0, -0.04),
    )
    tbox(
        "cabin_roof",
        bottom_size=(1.44, 1.24),
        top_size=(1.32, 1.12),
        height=0.07,
        loc=(0.0, -0.20, 1.40),
        mat_ref=paint,
    )

    for sx in (-1, 1):
        strut(f"pillar_a_{sx}", (sx * 0.84, 0.90, 0.87), (sx * 0.69, 0.37, 1.41), 0.065, 0.075, paint)
        strut(f"pillar_b_{sx}", (sx * 0.84, -0.14, 0.87), (sx * 0.69, -0.16, 1.41), 0.06, 0.08, trim)
        strut(f"pillar_c_{sx}", (sx * 0.84, -1.20, 0.87), (sx * 0.69, -0.74, 1.41), 0.07, 0.17, paint)
        strut(f"cabin_rail_{sx}", (sx * 0.695, 0.38, 1.40), (sx * 0.695, -0.76, 1.40), 0.06, 0.06, paint)

    for sx in (-1, 1):
        box(f"side_trim_{sx}", (0.04, 1.76, 0.07), (sx * 0.92, 0.0, 0.56), trim)
        box(f"handle_f_{sx}", (0.035, 0.13, 0.038), (sx * 0.925, 0.05, 0.78), bumper_m)
        box(f"handle_r_{sx}", (0.035, 0.13, 0.038), (sx * 0.925, -0.78, 0.78), bumper_m)
        add_side_mirror(f"mirror_{sx}", sx * 0.86, 0.62, 0.93, sx, trim, paint)

    box("bumper_f", (1.90, 0.18, 0.21), (0.0, 2.15, 0.41), bumper_m)
    box("bumper_f_lip", (1.76, 0.12, 0.07), (0.0, 2.13, 0.28), trim)
    box("grille_bg", (0.86, 0.05, 0.18), (0.0, 2.16, 0.64), interior)
    for gz in (0.58, 0.64, 0.70):
        box(f"grille_slat_{gz:.2f}", (0.84, 0.04, 0.022), (0.0, 2.185, gz), chrome_m)
    box("plate_f", (0.38, 0.025, 0.10), (0.0, 2.245, 0.40), plate_m)

    for sx in (-1, 1):
        box(f"headlight_{sx}", (0.30, 0.05, 0.14), (sx * 0.60, 2.17, 0.65), light_m)
        box(f"blinker_f_{sx}", (0.13, 0.06, 0.13), (sx * 0.82, 2.15, 0.65), amber_m)

    box("bumper_r", (1.90, 0.18, 0.21), (0.0, -2.15, 0.42), bumper_m)
    box("plate_r", (0.38, 0.025, 0.10), (0.0, -2.245, 0.44), plate_m)
    box("trunk_trim", (0.86, 0.03, 0.045), (0.0, -2.17, 0.67), trim)
    for sx in (-1, 1):
        box(f"taillight_red_{sx}", (0.28, 0.05, 0.14), (sx * 0.74, -2.165, 0.68), tail_m)
        box(f"taillight_amber_{sx}", (0.15, 0.05, 0.07), (sx * 0.52, -2.165, 0.715), amber_m)
        box(f"taillight_rev_{sx}", (0.15, 0.05, 0.065), (sx * 0.52, -2.165, 0.645), light_m)

    cyl("exhaust", 0.038, 0.22, (0.56, -2.15, 0.27), chrome_m, verts=6, rot=(HALF_PI, 0.0, 0.0))

    for sx in (-1, 1):
        for wy in (-1.34, 1.34):
            car_wheel(f"w_{sx}_{wy}", sx * 0.82, wy, 0.33, 0.23, sx, tire_m, rim_m, hub_m, verts=10)

    export_glb("car_sedan")


# ---------------------------------------------------------------------------
# 2. car_pickup — Pick-up rural verde-musgo gasta
#    Pegada alvo: ~2.00 x 5.10 m, altura ~1.65 m
# ---------------------------------------------------------------------------
def car_pickup():
    reset_scene()
    paint = mat("paint", "moss", rough=0.68)
    trim = mat("trim", "metal_dark", rough=0.75)
    bumper_m = mat("bumper", "black_matte", rough=0.8)
    bed_liner = mat("bed_liner", "asphalt", rough=0.92)
    glass = mat("glass", "glass", rough=0.28, metal=0.15)
    interior = mat("interior", "interior_dark", rough=0.95)
    tire_m = mat("tire", "tire", rough=0.95)
    rim_m = mat("rim", "chrome_worn", rough=0.5, metal=0.55)
    hub_m = mat("hub", "metal_dark", rough=0.6, metal=0.45)
    light_m = mat("headlight", "white_off", rough=0.35)
    amber_m = mat("amber", "amber", rough=0.38)
    tail_m = mat("taillight", "red_cross", rough=0.38)
    chrome_m = mat("chrome", "chrome_worn", rough=0.45, metal=0.65)
    plate_m = mat("plate", "white_off", rough=0.68)

    front_pts = [
        (2.38, 0.44),
        (2.40, 0.96),
        (1.24, 1.07),
        (-0.04, 1.07),
        (-0.04, 0.36),
        (1.04, 0.36),
        (1.26, 0.78),
        (1.82, 0.78),
        (2.04, 0.40),
    ]
    profile_x("front_body", front_pts, 1.84, x_center=0.0, mat_ref=paint)

    # Caixa de carga aberta com fundo rebaixado e nervuras
    box("bed_floor", (1.68, 2.32, 0.14), (0.0, -1.24, 0.65), bed_liner)
    for rx in (-0.34, 0.34):
        box(f"bed_rib_{rx:.2f}", (0.07, 2.20, 0.025), (rx, -1.24, 0.73), trim)

    bed_side_pts = [
        (-0.06, 1.06),
        (-2.42, 1.06),
        (-2.42, 0.44),
        (-2.04, 0.42),
        (-1.82, 0.78),
        (-1.26, 0.78),
        (-1.04, 0.38),
        (-0.06, 0.38),
    ]
    for sx in (-1, 1):
        profile_x(f"bed_wall_{sx}", bed_side_pts, 0.13, x_center=sx * 0.855, mat_ref=paint)
        box(f"bed_rail_{sx}", (0.14, 2.36, 0.035), (sx * 0.855, -1.24, 1.075), trim)
        box(f"bed_inner_arch_{sx}", (0.18, 0.86, 0.20), (sx * 0.70, -1.54, 0.81), bed_liner)

    box("bed_front_wall", (1.66, 0.10, 0.38), (0.0, -0.10, 0.89), paint)
    box("tailgate", (1.84, 0.11, 0.48), (0.0, -2.37, 0.83), paint)
    box("tailgate_latch", (0.20, 0.04, 0.07), (0.0, -2.435, 0.94), chrome_m)
    box("underbody", (1.20, 4.34, 0.30), (0.0, 0.0, 0.50), interior)

    for sx in (-1, 1):
        for wy in (-1.54, 1.54):
            fender_arch(
                f"flare_{sx}_{wy}",
                x_center=sx * 0.945,
                y_center=wy,
                z_bot=0.39,
                z_top=0.79,
                ry_half=0.47,
                width_x=0.10,
                thick=0.065,
                mat_ref=trim,
            )

    tbox(
        "cab_glass",
        bottom_size=(1.70, 1.24),
        top_size=(1.46, 0.84),
        height=0.50,
        loc=(0.0, 0.60, 1.05),
        mat_ref=glass,
        top_offset=(0.0, -0.16),
    )
    tbox(
        "cabin_roof",
        bottom_size=(1.54, 0.94),
        top_size=(1.44, 0.84),
        height=0.09,
        loc=(0.0, 0.44, 1.55),
        mat_ref=paint,
    )

    for sx in (-1, 1):
        strut(f"pillar_a_{sx}", (sx * 0.86, 1.21, 1.05), (sx * 0.74, 0.86, 1.56), 0.07, 0.075, paint)
        strut(f"pillar_b_{sx}", (sx * 0.86, 0.01, 1.05), (sx * 0.74, 0.02, 1.56), 0.08, 0.14, paint)
        strut(f"cabin_rail_{sx}", (sx * 0.745, 0.88, 1.55), (sx * 0.745, 0.01, 1.55), 0.065, 0.065, paint)
        add_side_mirror(f"mirror_{sx}", sx * 0.87, 0.98, 1.12, sx, trim, trim, tall=True)
        box(f"handle_{sx}", (0.04, 0.14, 0.04), (sx * 0.935, 0.25, 0.93), bumper_m)
        box(f"step_bar_{sx}", (0.12, 1.36, 0.06), (sx * 0.92, 0.40, 0.34), trim)

    # Arco de proteção (rollbar) atrás da cabina + escoras inclinadas para a caixa
    for sx in (-1, 1):
        strut(f"rollbar_post_{sx}", (sx * 0.76, -0.18, 1.04), (sx * 0.68, -0.18, 1.62), 0.065, 0.065, bumper_m)
        strut(f"rollbar_brace_{sx}", (sx * 0.68, -0.18, 1.58), (sx * 0.78, -0.92, 1.07), 0.055, 0.055, bumper_m)
    box("rollbar_top", (1.42, 0.065, 0.065), (0.0, -0.18, 1.60), bumper_m)

    # Frente: grelha, faróis, piscas, para-choques + bullbar assente no topo do para-choques
    box("grille_bg", (1.02, 0.05, 0.25), (0.0, 2.39, 0.81), interior)
    for gz in (0.76, 0.86):
        box(f"grille_bar_{gz:.2f}", (1.00, 0.04, 0.03), (0.0, 2.415, gz), chrome_m)
    for sx in (-1, 1):
        box(f"headlight_{sx}", (0.28, 0.05, 0.16), (sx * 0.69, 2.40, 0.84), light_m)
        box(f"blinker_f_{sx}", (0.26, 0.05, 0.075), (sx * 0.70, 2.40, 0.70), amber_m)

    box("bumper_f", (1.94, 0.20, 0.22), (0.0, 2.42, 0.51), bumper_m)
    for sx in (-1, 1):
        box(f"bull_post_{sx}", (0.06, 0.06, 0.38), (sx * 0.46, 2.48, 0.80), trim)
    box("bull_top", (0.98, 0.055, 0.055), (0.0, 2.48, 0.96), trim)
    box("bull_mid", (0.96, 0.05, 0.05), (0.0, 2.48, 0.77), trim)

    # Traseira: farolins verticais, para-choques, matrícula e engate de reboque
    box("bumper_r", (1.94, 0.18, 0.20), (0.0, -2.44, 0.48), bumper_m)
    box("plate_r", (0.36, 0.025, 0.10), (0.0, -2.535, 0.48), plate_m)
    for sx in (-1, 1):
        box(f"taillight_red_{sx}", (0.14, 0.05, 0.24), (sx * 0.85, -2.43, 0.86), tail_m)
        box(f"taillight_amber_{sx}", (0.14, 0.05, 0.09), (sx * 0.85, -2.43, 0.69), amber_m)

    box("tow_receiver", (0.10, 0.24, 0.08), (0.0, -2.45, 0.35), trim)
    box("tow_ball", (0.07, 0.07, 0.09), (0.0, -2.54, 0.40), chrome_m)

    for sx in (-1, 1):
        for wy in (-1.54, 1.54):
            car_wheel(f"w_{sx}_{wy}", sx * 0.84, wy, 0.39, 0.28, sx,
                      tire_m, rim_m, hub_m, verts=10, rim_ratio=0.52)

    export_glb("car_pickup")


# ---------------------------------------------------------------------------
# 3. car_van — Carrinha comercial / sobrevivência branco-sujo
#    Pegada alvo: ~2.00 x 5.00 m, altura ~2.05 m
# ---------------------------------------------------------------------------
def car_van():
    reset_scene()
    paint = mat("paint", "white_off", rough=0.72)
    trim = mat("trim", "metal_dark", rough=0.76)
    bumper_m = mat("bumper", "black_matte", rough=0.82)
    glass = mat("glass", "glass", rough=0.30, metal=0.12)
    interior = mat("interior", "interior_dark", rough=0.95)
    tire_m = mat("tire", "tire", rough=0.95)
    rim_m = mat("rim", "chrome_worn", rough=0.48, metal=0.55)
    hub_m = mat("hub", "metal_dark", rough=0.6, metal=0.4)
    light_m = mat("headlight", "white_off", rough=0.35)
    amber_m = mat("amber", "amber", rough=0.38)
    tail_m = mat("taillight", "red_cross", rough=0.38)
    plate_m = mat("plate", "concrete", rough=0.68)

    # Corpo inferior com capô curto inclinado e cavas de roda (y = +1.55 e -1.52)
    lower_pts = [
        (2.40, 0.38),
        (2.42, 0.90),
        (1.94, 1.12),
        (-2.41, 1.12),
        (-2.41, 0.40),
        (-1.95, 0.34),
        (-1.76, 0.72),
        (-1.28, 0.72),
        (-1.08, 0.28),
        (1.12, 0.28),
        (1.32, 0.72),
        (1.80, 0.72),
        (1.99, 0.34),
    ]
    profile_x("body_lower", lower_pts, 1.88, x_center=0.0, mat_ref=paint)

    # Caixa superior de carga: APENAS atrás do pilar B (y ∈ [-2.41, +0.90])!
    # Deixa as janelas laterais da cabina (y ∈ [+0.90, +1.94]) completamente livres!
    tbox(
        "body_upper_cargo",
        bottom_size=(1.86, 3.31),
        top_size=(1.70, 3.26),
        height=0.78,
        loc=(0.0, -0.755, 1.12),
        mat_ref=paint,
        top_offset=(0.0, 0.02),
    )

    # Cabina frontal: núcleo de vidro reentrante (para-brisas inclinado + janelas laterais)
    tbox(
        "cab_glass",
        bottom_size=(1.76, 1.06),
        top_size=(1.58, 0.62),
        height=0.70,
        loc=(0.0, 1.40, 1.12),
        mat_ref=glass,
        top_offset=(0.0, -0.22),
    )

    # Tejadilho da cabina (liga o topo do para-brisas à caixa de carga; NUNCA roof*)
    tbox(
        "cabin_top",
        bottom_size=(1.72, 0.70),
        top_size=(1.70, 0.66),
        height=0.08,
        loc=(0.0, 1.21, 1.82),
        mat_ref=paint,
        top_offset=(0.0, -0.02),
    )

    # Pilares A e B, retrovisores e puxadores dianteiros
    for sx in (-1, 1):
        strut(f"pillar_a_{sx}", (sx * 0.90, 1.94, 1.12), (sx * 0.82, 1.50, 1.86), 0.075, 0.08, paint)
        strut(f"pillar_b_{sx}", (sx * 0.90, 0.90, 1.12), (sx * 0.82, 0.89, 1.86), 0.08, 0.09, paint)
        add_side_mirror(f"mirror_{sx}", sx * 0.90, 1.72, 1.24, sx, trim, bumper_m, tall=True)
        box(f"handle_f_{sx}", (0.04, 0.14, 0.04), (sx * 0.955, 1.08, 0.98), bumper_m)

    box("underbody", (1.30, 4.44, 0.34), (0.0, 0.0, 0.45), interior)

    # Friso/saia lateral escura + cavas de roda
    for sx in (-1, 1):
        box(f"side_skirt_{sx}", (0.04, 2.02, 0.20), (sx * 0.945, 0.02, 0.45), trim)
        for wy in (-1.52, 1.55):
            fender_arch(
                f"fender_{sx}_{wy}",
                x_center=sx * 0.94,
                y_center=wy,
                z_bot=0.31,
                z_top=0.73,
                ry_half=0.43,
                width_x=0.075,
                thick=0.055,
                mat_ref=trim,
            )

    # Porta lateral deslizante (+X): relevo, calha e puxador
    box("sliding_door_panel", (0.032, 1.24, 1.30), (0.945, 0.16, 1.18), paint)
    box("sliding_track", (0.05, 1.52, 0.05), (0.955, -1.22, 1.14), trim)
    box("sliding_handle", (0.04, 0.045, 0.13), (0.965, 0.66, 1.00), bumper_m)

    # Portas traseiras duplas com linha central, dobradiças, janelas e farolins verticais
    box("rear_seam", (0.03, 0.04, 1.32), (0.0, -2.415, 1.22), trim)
    for sx in (-1, 1):
        box(f"rear_win_{sx}", (0.58, 0.05, 0.42), (sx * 0.44, -2.37, 1.54), glass)
        box(f"rear_hinge_{sx}", (0.07, 0.05, 0.14), (sx * 0.84, -2.41, 1.48), trim)
        box(f"taillight_red_{sx}", (0.14, 0.05, 0.28), (sx * 0.85, -2.42, 0.90), tail_m)
        box(f"taillight_amber_{sx}", (0.14, 0.05, 0.10), (sx * 0.85, -2.42, 1.10), amber_m)
    box("plate_r", (0.36, 0.025, 0.10), (0.0, -2.505, 0.46), plate_m)

    # Escada traseira discreta na porta esquerda (-X)
    for lx in (-0.64, -0.34):
        box(f"rear_ladder_rail_{lx:.2f}", (0.035, 0.04, 1.24), (lx, -2.455, 1.30), trim)
    for lz in (0.86, 1.20, 1.54, 1.84):
        box(f"rear_ladder_rung_{lz:.2f}", (0.32, 0.035, 0.03), (-0.49, -2.46, lz), trim)

    # Frente: grelha, faróis, piscas, para-choques e matrícula
    box("bumper_f", (1.94, 0.18, 0.22), (0.0, 2.40, 0.44), bumper_m)
    box("bumper_r", (1.94, 0.18, 0.22), (0.0, -2.40, 0.44), bumper_m)
    box("grille_bg", (0.96, 0.05, 0.22), (0.0, 2.41, 0.78), interior)
    for gz in (0.74, 0.82):
        box(f"grille_slat_{gz:.2f}", (0.94, 0.04, 0.025), (0.0, 2.435, gz), trim)
    box("plate_f", (0.36, 0.025, 0.10), (0.0, 2.495, 0.44), plate_m)
    for sx in (-1, 1):
        box(f"headlight_{sx}", (0.28, 0.05, 0.16), (sx * 0.66, 2.42, 0.80), light_m)
        box(f"blinker_f_{sx}", (0.12, 0.06, 0.15), (sx * 0.86, 2.40, 0.80), amber_m)

    # Grade de tejadilho (cabin_rack — NUNCA roof*) + respiradouro traseiro
    for sx in (-1, 1):
        box(f"cabin_rack_rail_{sx}", (0.045, 3.04, 0.05), (sx * 0.74, -0.52, 2.02), trim)
        for fy in (-1.86, 0.82):
            box(f"cabin_rack_foot_{sx}_{fy:.2f}", (0.05, 0.06, 0.12), (sx * 0.74, fy, 1.94), trim)
    for cy in (-1.84, -0.52, 0.82):
        box(f"cabin_rack_bar_{cy:.2f}", (1.46, 0.045, 0.038), (0.0, cy, 2.01), trim)
    box("cabin_vent", (0.44, 0.44, 0.09), (0.0, -1.36, 1.945), trim)

    for sx in (-1, 1):
        for wy in (-1.52, 1.55):
            car_wheel(f"w_{sx}_{wy}", sx * 0.84, wy, 0.36, 0.25, sx, tire_m, rim_m, hub_m, verts=10)

    export_glb("car_van")


# ---------------------------------------------------------------------------
# 4. car_wreck — Carcaça enferrujada / pilhada de sedan
#    Pegada alvo: ~2.00–2.15 x 4.50 m, altura ~1.45 m
# ---------------------------------------------------------------------------
def car_wreck():
    reset_scene()
    rust = mat("rust", "rust_dark", rough=0.95)
    rust_m = mat("rust_mid", "roof_rust", rough=0.94)
    rust_l = mat("rust_light", "metal_rust", rough=0.92)
    soot = mat("soot", "black_matte", rough=0.96)
    interior = mat("interior", "interior_dark", rough=0.98)
    metal_d = mat("metal_dark", "metal_dark", rough=0.78, metal=0.25)
    metal_m = mat("metal", "metal", rough=0.65, metal=0.45)
    glass = mat("glass", "glass", rough=0.42)
    shard_m = mat("shard", "glass_lit", rough=0.35)
    tire_m = mat("tire", "tire", rough=0.96)
    rim_m = mat("rim", "rust_dark", rough=0.85, metal=0.25)
    hub_m = mat("hub", "metal_dark", rough=0.8, metal=0.3)
    conc_m = mat("concrete", "concrete", rough=0.95)
    seat_m = mat("seat", "wood_dark", rough=0.95)

    # Corpo principal de trás até ao corta-fogo (y ∈ [-2.16, +0.92]) — sem z-fighting no cofre!
    rear_body_pts = [
        (0.92, 0.23),
        (0.92, 0.86),
        (-1.26, 0.87),
        (-2.10, 0.82),
        (-2.16, 0.75),
        (-2.14, 0.36),
        (-1.76, 0.28),
        (-1.56, 0.63),
        (-1.12, 0.63),
        (-0.92, 0.23),
    ]
    profile_x("body_rear", rear_body_pts, 1.80, x_center=0.0, mat_ref=rust)

    # Guarda-lamas dianteiros laterais (emolduram o cofre do motor com cavas de roda limpas)
    front_wing_pts = [
        (2.14, 0.34),
        (2.16, 0.70),
        (0.92, 0.86),
        (0.92, 0.23),
        (1.12, 0.63),
        (1.56, 0.63),
        (1.76, 0.28),
    ]
    for sx in (-1, 1):
        profile_x(f"front_wing_{sx}", front_wing_pts, 0.19, x_center=sx * 0.805,
                  mat_ref=rust_m if sx < 0 else rust)

    # Frente (radiador + travessa frontal) + interior do cofre do motor
    box("front_nose", (1.44, 0.18, 0.36), (0.0, 2.06, 0.51), rust)
    box("engine_bay_floor", (1.44, 1.08, 0.08), (0.0, 1.46, 0.44), interior)
    box("engine_block", (0.56, 0.58, 0.32), (0.0, 1.46, 0.65), metal_d)
    box("engine_head", (0.44, 0.48, 0.10), (0.0, 1.46, 0.84), metal_m)
    box("radiator", (1.08, 0.10, 0.26), (0.0, 1.92, 0.62), rust_l)
    box("battery_box", (0.28, 0.20, 0.20), (-0.50, 1.24, 0.60), soot)

    # Capô aberto e empenado, articulado exatamente no corta-fogo (y = 0.90, z = 0.87)
    hood_len = 1.12
    pitch = math.radians(23.0)
    hood_y = 0.90 + (hood_len * 0.5) * math.cos(pitch)
    hood_z = 0.87 + (hood_len * 0.5) * math.sin(pitch)
    rbox("hood_open", (1.56, hood_len, 0.055), (0.01, hood_y, hood_z), rust_l,
         rot=(pitch, math.radians(3.0), math.radians(-1.5)))

    box("underbody", (1.26, 3.88, 0.30), (0.0, -0.02, 0.40), interior)

    # Cavas de roda salientes
    for sx in (-1, 1):
        for wy in (-1.34, 1.34):
            fender_arch(
                f"fender_{sx}_{wy}",
                x_center=sx * 0.905,
                y_center=wy,
                z_bot=0.26,
                z_top=0.64,
                ry_half=0.41,
                width_x=0.065,
                thick=0.05,
                mat_ref=rust_m if (sx < 0 and wy > 0) else rust,
            )

    # Interior da cabina (bancos, tablier e volante visíveis pelos vidros partidos)
    box("cabin_floor_dark", (1.54, 1.88, 0.16), (0.0, -0.18, 0.84), interior)
    box("seat_driver", (0.48, 0.42, 0.42), (-0.40, -0.04, 1.05), seat_m)
    box("seat_pass", (0.48, 0.42, 0.42), (0.40, -0.04, 1.05), seat_m)
    box("dash_board", (1.52, 0.28, 0.18), (0.0, 0.72, 0.96), soot)
    cyl("steering_wheel", 0.14, 0.04, (-0.40, 0.56, 1.04), soot, verts=8,
        rot=(math.radians(65.0), 0.0, 0.0))

    # Tejadilho enferrujado (cabin_roof — NUNCA roof*) + manchas de chamuscado/ferrugem
    tbox(
        "cabin_roof",
        bottom_size=(1.42, 1.22),
        top_size=(1.30, 1.10),
        height=0.065,
        loc=(0.0, -0.20, 1.37),
        mat_ref=rust_m,
    )
    box("soot_patch_top", (0.64, 0.48, 0.015), (-0.18, -0.05, 1.44), soot)
    box("rust_patch_trunk", (0.86, 0.52, 0.018), (0.22, -1.68, 0.855), rust_l)
    box("rust_patch_side", (0.025, 0.88, 0.34), (0.905, -0.62, 0.62), rust_m)

    # Pilares A, B, C
    for sx in (-1, 1):
        strut(f"pillar_a_{sx}", (sx * 0.83, 0.89, 0.85), (sx * 0.68, 0.36, 1.38), 0.065, 0.075, rust)
        strut(f"pillar_b_{sx}", (sx * 0.83, -0.15, 0.85), (sx * 0.68, -0.16, 1.38), 0.06, 0.075, soot)
        strut(f"pillar_c_{sx}", (sx * 0.83, -1.18, 0.85), (sx * 0.68, -0.73, 1.38), 0.07, 0.16, rust)
        strut(f"cabin_rail_{sx}", (sx * 0.685, 0.37, 1.37), (sx * 0.685, -0.75, 1.37), 0.06, 0.06, rust_m)

    # Estilhaços triangulares de vidro coplanares ao plano exato do para-brisas (45°)
    make_mesh(
        "ws_shard_l",
        [(-0.79, 0.86, 0.87), (-0.34, 0.86, 0.87), (-0.72, 0.60, 1.13),
         (-0.79, 0.84, 0.87), (-0.34, 0.84, 0.87), (-0.72, 0.58, 1.13)],
        [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)],
        mat_ref=shard_m,
    )
    make_mesh(
        "ws_shard_r",
        [(0.79, 0.86, 0.87), (0.67, 0.40, 1.33), (0.36, 0.56, 1.17),
         (0.79, 0.84, 0.87), (0.67, 0.38, 1.33), (0.36, 0.54, 1.17)],
        [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)],
        mat_ref=shard_m,
    )
    # Vidro traseiro parcialmente intacto + vidro lateral traseiro direito
    rbox("rw_glass_r", (0.72, 0.03, 0.46), (0.28, -0.96, 1.12), glass,
         rot=(math.radians(42.0), 0.0, 0.0))
    rbox("sw_glass_rr", (0.03, 0.68, 0.42), (0.76, -0.62, 1.12), glass,
         rot=(0.0, math.radians(-14.0), 0.0))

    # Porta do condutor (-X) entreaberta, articulada junto ao pilar A (largura total ~2.09 m)
    box("driver_door_gap", (0.06, 0.94, 0.52), (-0.885, 0.35, 0.59), interior)
    door_ang = math.radians(-11.0)
    door_len = 0.92
    # Articulação na dobradiça frontal (-0.90, +0.83)
    dx_c = -0.90 + (door_len * 0.5) * math.sin(door_ang) - 0.025
    dy_c = 0.83 - (door_len * 0.5) * math.cos(door_ang)
    rbox("driver_door_ajar", (0.065, door_len, 0.52), (dx_c, dy_c, 0.58), rust_m,
         rot=(math.radians(-2.5), 0.0, door_ang))

    # Para-choques dianteiro torto e caído de um lado
    rbox("bumper_f_bent", (1.84, 0.17, 0.19), (-0.04, 2.15, 0.34), soot,
         rot=(0.0, math.radians(6.5), math.radians(3.5)))
    box("bumper_r", (1.86, 0.17, 0.19), (0.0, -2.14, 0.40), soot)

    for sx in (-1, 1):
        box(f"headlight_socket_{sx}", (0.30, 0.06, 0.13), (sx * 0.62, 2.14, 0.59), interior)
        box(f"taillight_socket_{sx}", (0.34, 0.05, 0.12), (sx * 0.68, -2.155, 0.66), soot)

    # 3 rodas presentes + dianteira esquerda ausente (disco de travão + eixo + bloco de cimento)
    for sx, wy in ((-1, -1.34), (1, -1.34), (1, 1.34)):
        car_wheel(f"w_{sx}_{wy}", sx * 0.81, wy, 0.32, 0.23, sx, tire_m, rim_m, hub_m, verts=10)

    cyl("axle_stub_fl", 0.055, 0.30, (-0.68, 1.34, 0.29), metal_d, verts=6, rot=(0.0, HALF_PI, 0.0))
    cyl("brake_disc_fl", 0.19, 0.055, (-0.79, 1.34, 0.29), rust_l, verts=10, rot=(0.0, HALF_PI, 0.0))
    cyl("hub_fl", 0.075, 0.08, (-0.82, 1.34, 0.29), metal_m, verts=6, rot=(0.0, HALF_PI, 0.0))
    box("cinder_block", (0.22, 0.34, 0.24), (-0.76, 1.00, 0.12), conc_m, rot_z=0.18)

    # Pequenos destroços encostados ao carro (largura <= 2.12 m)
    rbox("debris_panel", (0.28, 0.40, 0.045), (-0.86, 1.78, 0.0225), rust_l, rot=(0.0, 0.0, 0.30))
    cyl("debris_hubcap", 0.15, 0.04, (0.84, -1.94, 0.02), metal_m, verts=8)

    export_glb("car_wreck")


# ---------------------------------------------------------------------------
# 5. train_wagon — Vagão de carga industrial enferrujado/cinzento
#    Pegada alvo: ~3.10 x 12.60 m, altura ~4.10 m
#    CRÍTICO: rodas em x = ±0.70 m (bitola 1.40 m de src/world.ts)
#    Orçamento: máx. 1500 tris
# ---------------------------------------------------------------------------
def train_wagon():
    reset_scene()
    # Paleta industrial sóbria: corpo cinzento/ferrugem escura, portas e nervuras oxidadas
    body_m = mat("body", "roof_rust", rough=0.90)
    body_d = mat("body_dark", "rust_dark", rough=0.92)
    top_m = mat("wagon_top_m", "concrete_dark", rough=0.86)
    steel_d = mat("steel_dark", "metal_dark", rough=0.72, metal=0.35)
    steel_m = mat("steel", "metal", rough=0.62, metal=0.45)
    chrome_m = mat("steel_worn", "chrome_worn", rough=0.52, metal=0.60)
    wheel_m = mat("wheel_steel", "asphalt", rough=0.55, metal=0.55)
    interior = mat("interior", "interior_dark", rough=0.98)
    wood_m = mat("wood_floor", "wood", rough=0.90)

    # --- Bogies realistas alinhados à bitola 1.40 m (x = ±0.70 m) ---
    sideframe_pts = [
        (-1.16, 0.56), (-1.16, 0.35), (-0.54, 0.35), (0.54, 0.35),
        (1.16, 0.35),  (1.16, 0.56),  (0.54, 0.72),  (-0.54, 0.72),
    ]
    for by in (-4.15, 4.15):
        box(f"bogie_bolster_{by:.2f}", (1.92, 0.46, 0.34), (0.0, by, 0.74), steel_d)
        for sx in (-1, 1):
            pts_shifted = [(y + by, z) for y, z in sideframe_pts]
            profile_x(f"bogie_frame_{sx}_{by:.2f}", pts_shifted, 0.14,
                      x_center=sx * 0.90, mat_ref=steel_d)
            box(f"bogie_springs_{sx}_{by:.2f}", (0.18, 0.42, 0.26),
                (sx * 0.90, by, 0.55), body_d)
        for dy in (-0.86, 0.86):
            wy = by + dy
            rbox(f"axle_{wy:.2f}", (1.88, 0.11, 0.11), (0.0, wy, 0.44), steel_m,
                 rot=(math.radians(45.0), 0.0, 0.0))
            for sx in (-1, 1):
                train_wheel(
                    f"tw_{sx}_{wy:.2f}",
                    x_tread=sx * 0.70,
                    y=wy,
                    r_tread=0.405,
                    r_flange=0.44,
                    w_tread=0.11,
                    w_flange=0.032,
                    side=sx,
                    mat_ref=wheel_m,
                    verts=8,
                )

    # --- Chassis em vigas de aço + reservatório cilíndrico de travão a ar ---
    for sx in (-1, 1):
        box(f"chassis_rail_{sx}", (0.18, 12.04, 0.28), (sx * 1.18, 0.0, 1.06), steel_d)
    box("chassis_center_sill", (0.42, 12.04, 0.26), (0.0, 0.0, 1.06), steel_d)
    for sy in (-1, 1):
        box(f"headstock_{sy}", (2.94, 0.20, 0.30), (0.0, sy * 5.96, 1.08), steel_d)
    cyl("air_tank", 0.22, 1.65, (-0.52, -0.30, 0.76), steel_m,
        verts=8, rot=(HALF_PI, 0.0, 0.0))
    box("brake_valve", (0.36, 0.56, 0.24), (0.46, 0.40, 0.80), steel_d)

    # --- Caixa de carga com porta entreaberta, interior escuro e soalho de madeira visível ---
    box("hull_back_half", (2.92, 4.70, 2.54), (0.0, -3.55, 2.47), body_m)
    box("hull_front_half", (2.92, 4.70, 2.54), (0.0, 3.55, 2.47), body_m)
    box("hull_center_left", (1.60, 2.40, 2.54), (-0.66, 0.0, 2.47), body_m)
    box("hull_interior_back", (0.14, 2.40, 2.40), (0.20, 0.0, 2.48), interior)
    box("hull_wood_floor", (1.36, 2.40, 0.16), (0.78, 0.0, 1.32), wood_m)
    box("hull_door_lintel", (1.36, 2.40, 0.26), (0.78, 0.0, 3.61), body_m)

    box("sill_bottom", (3.00, 11.86, 0.14), (0.0, 0.0, 1.27), steel_d)
    box("sill_top", (3.00, 11.86, 0.14), (0.0, 0.0, 3.67), steel_d)

    # Nervuras / pilares verticais regulares nas laterais (6 por lado) e topos (2 por topo)
    for sx in (-1, 1):
        for ry in (-5.62, -3.45, -1.24, 1.24, 3.45, 5.62):
            box(f"rib_s_{sx}_{ry:.2f}", (0.09, 0.14, 2.44), (sx * 1.485, ry, 2.47), body_d)
    for sy in (-1, 1):
        for rx in (-0.82, 0.82):
            box(f"rib_e_{sy}_{rx:.2f}", (0.13, 0.09, 2.44), (rx, sy * 5.925, 2.47), body_d)

    # Portas deslizantes sobre calhas superior e inferior (direita entreaberta ~0.95 m)
    for sx in (-1, 1):
        box(f"door_track_t_{sx}", (0.09, 5.20, 0.07), (sx * 1.505, 0.35, 3.55), steel_d)
        box(f"door_track_b_{sx}", (0.09, 5.20, 0.07), (sx * 1.505, 0.35, 1.33), steel_d)

    box("door_l", (0.09, 2.46, 2.18), (-1.505, 0.0, 2.44), body_d)
    box("door_l_bar", (0.05, 2.42, 0.10), (-1.55, 0.0, 2.44), steel_d)
    box("door_r", (0.09, 2.46, 2.18), (1.505, 1.00, 2.44), body_d)
    box("door_r_bar", (0.05, 2.42, 0.10), (1.55, 1.00, 2.44), steel_d)

    # --- Tejadilho abaulado / duas águas baixas (wagon_top — NUNCA roof*) ---
    top_pts = [
        (-1.54, 3.74), (-1.54, 3.80), (-0.75, 3.90), (0.0, 3.95),
        (0.75, 3.90),  (1.54, 3.80),  (1.54, 3.74),
    ]
    profile_y("wagon_top", top_pts, 11.96, y_center=0.0, mat_ref=top_m)

    # Passadiço central longitudinal (catwalk) + respiradouros
    box("wagon_catwalk_base", (0.44, 11.50, 0.06), (0.0, 0.0, 3.96), steel_d)
    box("wagon_catwalk", (0.56, 11.72, 0.045), (0.0, 0.0, 4.01), steel_m)
    for vy in (-3.2, 3.2):
        box(f"wagon_vent_{vy:.1f}", (0.46, 0.56, 0.14), (0.76, vy, 3.98), steel_d)

    # --- Topo +Y: escada metálica vertical + volante de travão manual (anel oco + raios) ---
    for lx in (-1.24, -0.82):
        box(f"end_ladder_rail_{lx:.2f}", (0.045, 0.05, 2.66), (lx, 5.98, 2.52), steel_d)
    for lz in (1.46, 1.98, 2.50, 3.02, 3.54):
        box(f"end_ladder_rung_{lz:.2f}", (0.42, 0.04, 0.035), (-1.03, 5.99, lz), steel_m)

    box("brake_shaft", (0.05, 0.05, 1.75), (0.98, 5.98, 2.28), steel_d)
    ring_y("brake_wheel_rim", 0.98, 6.03, 3.14, 0.18, 0.24, 0.045, chrome_m, verts=6)
    box("brake_wheel_spoke_h", (0.38, 0.035, 0.038), (0.98, 6.03, 3.14), steel_d)
    box("brake_wheel_spoke_v", (0.038, 0.035, 0.38), (0.98, 6.03, 3.14), steel_d)

    # --- Tampões de choque duplos e engate central nos dois extremos ---
    for sy in (-1, 1):
        for sx in (-1, 1):
            train_buffer(f"buffer_{sy}_{sx}", sx * 0.86, sy * 6.02, 1.06, sy, chrome_m, verts=6)
        box(f"coupler_bar_{sy}", (0.16, 0.34, 0.14), (0.0, sy * 6.08, 1.00), steel_d)
        box(f"coupler_head_{sy}", (0.24, 0.18, 0.22), (0.0, sy * 6.21, 1.00), chrome_m)

    export_glb("train_wagon")


if __name__ == "__main__":
    for fn in (car_sedan, car_pickup, car_van, car_wreck, train_wagon):
        fn()
    print("[zm] veículos concluídos")
