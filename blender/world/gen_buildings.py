"""Gera os edifícios da Zona Morta: blender --background --python blender/world/gen_buildings.py

Todos os edifícios: origem no centro da base (z=0), frente (+Y) com porta/montra.
No cutaway, roof* identifica coberturas e wall_ext_* a envolvente a desvanecer.
O mobiliário interior_* e as escadas stair_ext_* ficam visíveis.
"""
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from lib import (reset_scene, mat, export_glb, box, cyl, cone, wedge,  # noqa: E402
                 make_mesh, rbox, tbox, profile_x, profile_y,
                 wall_front, window, door, flat_roof)


# ---------------------------------------------------------------------------
# Auxiliares arquitetónicos (Lote 3 — edifícios rurais e hub)
# ---------------------------------------------------------------------------
def _append_box(verts, faces, cx, cy, cz, sx, sy, sz, skip_face=None):
    """Acrescenta uma caixa (omitindo skip_face: str ou tuplo/set de faces) às listas verts/faces."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    b = len(verts)
    verts.extend([
        (cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz),
        (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz),
        (cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz),
        (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz),
    ])
    quads = {
        "-Z": (b + 0, b + 3, b + 2, b + 1),
        "+Z": (b + 4, b + 5, b + 6, b + 7),
        "-Y": (b + 0, b + 1, b + 5, b + 4),
        "+X": (b + 1, b + 2, b + 6, b + 5),
        "+Y": (b + 2, b + 3, b + 7, b + 6),
        "-X": (b + 3, b + 0, b + 4, b + 7),
    }
    skip = {skip_face} if isinstance(skip_face, str) else (set(skip_face) if skip_face else set())
    for k, q in quads.items():
        if k not in skip:
            faces.append(q)


def wall_quad(name, x, y, z, w, h, along, side, mat_ref):
    """Plano fino de 2 triângulos virado para fora (vidro recuado, ecrã, faixa)."""
    hw, hh = w * 0.5, h * 0.5
    if along == "X":
        verts = [(x - hw, y, z - hh), (x + hw, y, z - hh),
                 (x + hw, y, z + hh), (x - hw, y, z + hh)]
        faces = [(0, 1, 2, 3)] if side < 0 else [(0, 3, 2, 1)]
    else:
        verts = [(x, y - hw, z - hh), (x, y + hw, z - hh),
                 (x, y + hw, z + hh), (x, y - hw, z + hh)]
        faces = [(0, 1, 2, 3)] if side > 0 else [(0, 3, 2, 1)]
    return make_mesh(name, verts, faces, mat_ref=mat_ref)


def ring_band(name, r, height, loc, mat_ref, verts=10):
    """Faixa cilíndrica fechada lateralmente sem tampas (poupa triângulos em cintas)."""
    cx, cy, cz = loc
    hh = height * 0.5
    v = []
    for z_off in (-hh, hh):
        for i in range(verts):
            a = 2.0 * math.pi * i / verts
            v.append((cx + r * math.cos(a), cy + r * math.sin(a), cz + z_off))
    f = []
    for i in range(verts):
        j = (i + 1) % verts
        f.append((i, j, verts + j, verts + i))
    return make_mesh(name, v, f, mat_ref=mat_ref)


def detailed_window(prefix, x, y, z, w, h, along, side, glass_m, frame_m,
                    sill_m=None, lintel_m=None, shutter_m=None,
                    muntins="cross", boarded=False, board_m=None):
    """Janela reentrante otimizada (sem faces traseiras ocultas, sem z-fighting):
    vidro recuado (2 tris), ombreiras, peitoril, verga, cruzetas, portadas e entabuamento.
    """
    sm = sill_m or frame_m
    lm = lintel_m or frame_m
    jamb = 0.075
    back_face = ("-Y" if side > 0 else "+Y") if along == "X" else ("-X" if side > 0 else "+X")

    def add_bar(v_list, f_list, along_off, norm_off, z_off, span, depth, height):
        if along == "X":
            _append_box(v_list, f_list, x + along_off, y + side * norm_off, z + z_off,
                        span, depth, height, skip_face=back_face)
        else:
            _append_box(v_list, f_list, x + side * norm_off, y + along_off, z + z_off,
                        depth, span, height, skip_face=back_face)

    # Vidro recuado (2 tris, face exterior em +0.020)
    if along == "X":
        wall_quad(f"{prefix}_glass", x, y + side * 0.020, z, w, h, "X", side, glass_m)
    else:
        wall_quad(f"{prefix}_glass", x + side * 0.020, y, z, w, h, "Y", side, glass_m)

    # Malha única de caixilho (ombreiras + cruzetas planas 4mm à frente do vidro)
    fv, ff = [], []
    for sgn in (-1.0, 1.0):
        add_bar(fv, ff, sgn * (w * 0.5 + jamb * 0.5), 0.030, 0.0, jamb, 0.06, h)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)

    def add_muntin_quad(tag, along_off, z_off, mw, mh):
        if along == "X":
            wall_quad(f"{prefix}_{tag}", x + along_off, y + side * 0.026, z + z_off, mw, mh, "X", side, frame_m)
        else:
            wall_quad(f"{prefix}_{tag}", x + side * 0.026, y + along_off, z + z_off, mw, mh, "Y", side, frame_m)

    if muntins == "cross":
        add_muntin_quad("mv", 0.0, 0.0, 0.042, h - 0.01)
        add_muntin_quad("mh", 0.0, 0.0, w - 0.01, 0.042)
    elif muntins == "v":
        add_muntin_quad("mv", 0.0, 0.0, 0.042, h - 0.01)
    elif muntins == "multi":
        for off in (-w * 0.22, w * 0.22):
            add_muntin_quad(f"mv_{off:.2f}", off, 0.0, 0.042, h - 0.01)
        add_muntin_quad("mh", 0.0, 0.06, w - 0.01, 0.042)

    # Peitoril e verga (malha única quando partilham material)
    if sm == lm:
        sv, sf = [], []
        add_bar(sv, sf, 0.0, 0.0475, -(h * 0.5 + 0.045), w + jamb * 2 + 0.12, 0.095, 0.09)
        add_bar(sv, sf, 0.0, 0.040, h * 0.5 + 0.055, w + jamb * 2 + 0.10, 0.08, 0.11)
        make_mesh(f"{prefix}_trim", sv, sf, mat_ref=sm)
    else:
        sv, sf = [], []
        add_bar(sv, sf, 0.0, 0.0475, -(h * 0.5 + 0.045), w + jamb * 2 + 0.12, 0.095, 0.09)
        make_mesh(f"{prefix}_sill", sv, sf, mat_ref=sm)
        lv, lf = [], []
        add_bar(lv, lf, 0.0, 0.040, h * 0.5 + 0.055, w + jamb * 2 + 0.10, 0.08, 0.11)
        make_mesh(f"{prefix}_lintel", lv, lf, mat_ref=lm)

    # Portadas laterais (malha única, 5 faces cada)
    if shutter_m:
        shv, shf = [], []
        sw = min(0.38, w * 0.44)
        for sgn in (-1.0, 1.0):
            off = sgn * (w * 0.5 + jamb + sw * 0.5 + 0.015)
            add_bar(shv, shf, off, 0.025, 0.0, sw, 0.045, h + 0.02)
        make_mesh(f"{prefix}_shutters", shv, shf, mat_ref=shutter_m)

    # Entabuamento survival (tábuas pregadas sobre a janela)
    if boarded:
        bm = board_m or frame_m
        planks = [
            ("b1", 0.24,  0.07, w + 0.34, 0.14),
            ("b2", -0.04, -0.09, w + 0.38, 0.13),
            ("b3", -0.30,  0.05, w + 0.32, 0.13),
        ]
        for tag, zoff, ang, plen, ph in planks:
            if along == "X":
                rbox(f"{prefix}_{tag}", (plen, 0.04, ph),
                     (x, y + side * 0.085, z + zoff), bm, rot=(0.0, ang, 0.0))
            else:
                rbox(f"{prefix}_{tag}", (0.04, plen, ph),
                     (x + side * 0.085, y, z + zoff), bm, rot=(ang, 0.0, 0.0))


def panel_door(prefix, x, y_face, base_z, w, h, side, door_m, frame_m,
               handle_m, glass_m=None, lintel_m=None):
    """Porta centrada em x com moldura saliente, almofadas/vidro e puxador metálico."""
    lm = lintel_m or frame_m
    jamb = 0.085
    # Soleira
    box(f"{prefix}_thresh", (w + jamb * 2 + 0.08, 0.14, 0.05),
        (x, y_face + side * 0.03, base_z + 0.025), lm)
    # Ombreiras e verga
    for tag, sgn in (("jl", -1.0), ("jr", 1.0)):
        box(f"{prefix}_{tag}", (jamb, 0.10, h),
            (x + sgn * (w * 0.5 + jamb * 0.5), y_face + side * 0.02, base_z + h * 0.5), frame_m)
    box(f"{prefix}_head", (w + jamb * 2 + 0.12, 0.12, 0.12),
        (x, y_face + side * 0.03, base_z + h + 0.06), lm)
    # Folha da porta
    box(f"{prefix}_leaf", (w, 0.08, h - 0.02),
        (x, y_face - side * 0.03, base_z + h * 0.5), door_m)
    # Almofada inferior + superior (ou vidro)
    box(f"{prefix}_pan_lo", (w * 0.66, 0.03, h * 0.32),
        (x, y_face + side * 0.022, base_z + h * 0.26), frame_m)
    if glass_m:
        box(f"{prefix}_lite_f", (w * 0.68, 0.035, h * 0.34),
            (x, y_face + side * 0.02, base_z + h * 0.71), frame_m)
        box(f"{prefix}_lite_g", (w * 0.56, 0.04, h * 0.28),
            (x, y_face + side * 0.024, base_z + h * 0.71), glass_m)
    else:
        box(f"{prefix}_pan_hi", (w * 0.66, 0.03, h * 0.32),
            (x, y_face + side * 0.022, base_z + h * 0.71), frame_m)
    # Puxador metálico
    box(f"{prefix}_handle", (0.04, 0.08, 0.14),
        (x + w * 0.36, y_face + side * 0.045, base_z + 0.98), handle_m)


def gable_roof(prefix, w, d, wall_top_z, peak_h, overhang_x, overhang_y, thick,
               roof_m, gable_m, trim_m, gutter_m=None, center=(0.0, 0.0)):
    """Telhado de duas águas contínuo e estanque (todos os nós começam por `prefix`)."""
    cx, cy = center
    hw = w * 0.5
    hd = d * 0.5
    ex = hw + overhang_x
    slope = peak_h / hw
    thick_v = thick * math.hypot(1.0, slope)
    z_r_in = wall_top_z + peak_h
    z_r_out = z_r_in + thick_v
    z_e_in = wall_top_z - slope * overhang_x
    z_e_out = z_e_in + thick_v
    len_y = d + 2.0 * overhang_y

    # Empenas fechadas (sem frestas)
    g_pts = [(cx - hw, wall_top_z), (cx + hw, wall_top_z), (cx, z_r_in + 0.02)]
    profile_y(f"{prefix}_gable_f", g_pts, 0.24, y_center=cy + hd - 0.12, mat_ref=gable_m)
    profile_y(f"{prefix}_gable_b", g_pts, 0.24, y_center=cy - hd + 0.12, mat_ref=gable_m)

    # Duas águas com encontro exato na cumeeira
    l_pts = [(cx - ex, z_e_in), (cx, z_r_in), (cx, z_r_out), (cx - ex, z_e_out)]
    r_pts = [(cx, z_r_in), (cx + ex, z_e_in), (cx + ex, z_e_out), (cx, z_r_out)]
    profile_y(f"{prefix}_slope_l", l_pts, len_y, y_center=cy, mat_ref=roof_m)
    profile_y(f"{prefix}_slope_r", r_pts, len_y, y_center=cy, mat_ref=roof_m)

    # Cumeeira
    box(f"{prefix}_ridge", (0.24, len_y + 0.06, 0.14),
        (cx, cy, z_r_out + 0.04), trim_m)

    # Testeiras / fascia nos beirais laterais
    z_e_mid = 0.5 * (z_e_in + z_e_out)
    for tag, sgn in (("fascia_l", -1.0), ("fascia_r", 1.0)):
        box(f"{prefix}_{tag}", (0.06, len_y + 0.02, thick_v + 0.04),
            (cx + sgn * (ex + 0.02), cy, z_e_mid), trim_m)

    # Caleiras opcionais nos beirais laterais
    if gutter_m:
        for tag, sgn in (("gutter_l", -1.0), ("gutter_r", 1.0)):
            box(f"{prefix}_{tag}", (0.11, len_y + 0.04, 0.10),
                (cx + sgn * (ex + 0.09), cy, z_e_in + 0.03), gutter_m)

    return z_e_in, z_r_out


# ---------------------------------------------------------------------------
def perimeter_band(name, size, loc, material):
    """Friso vazado para não cobrir o interior quando a fachada desvanece."""
    w, d, h = size
    x, y, z = loc
    v, f = [], []
    for side in (-1, 1):
        _append_box(v, f, x, y + side * (d / 2 - 0.1), z, w, 0.2, h)
        _append_box(v, f, x + side * (w / 2 - 0.1), y, z, 0.2, d - 0.4, h)
    make_mesh(name, v, f, mat_ref=material)


def stair_flight(x, y, z, run, rise, width, steps, tread, rail, along_y=False):
    """Lanço em X ou Y, com longarinas e corrimãos. O sinal de run indica o sentido."""
    def point(u, v, h):
        return (x - v, y + u, z + h) if along_y else (x + u, y + v, z + h)

    v, f = [], []
    dx, dz = run / steps, rise / steps
    for i in range(steps):
        _append_box(v, f, *point(dx * (i + 0.5), 0, dz * (i + 1) - 0.04),
                    width if along_y else abs(dx), abs(dx) if along_y else width, 0.08)
    make_mesh("stair_ext_steps", v, f, mat_ref=tread)
    posts, faces = [], []
    for side in (-1, 1):
        ry = side * (width / 2 - 0.035)
        for i in range(0, steps + 1, 2):
            _append_box(posts, faces, *point(dx * i, ry, dz * i + 0.47), 0.045, 0.045, 0.94)
        for offset, h in ((0.08, 0.15), (0.94, 0.055)):
            rbox("stair_ext_rail", (math.hypot(run, rise), 0.055, h),
                 point(run / 2, ry, rise / 2 + offset), rail,
                 rot=(0, -math.atan(rise / run), math.pi / 2 if along_y else 0))
    make_mesh("stair_ext_posts", posts, faces, mat_ref=rail)


def landing(x, y, z, w, d, material, rail, side_y=1, side_x=1, base=0):
    """Guarda em L com montantes desde o patamar anterior ou desde o chão."""
    box("stair_ext_landing", (w, d, 0.12), (x, y, z - 0.06), material)
    v, f = [], []
    dx, dy = side_x * (w / 2 - 0.04), side_y * (d / 2 - 0.04)
    for px, py in ((x - dx, y + dy), (x + dx, y + dy), (x + dx, y - dy)):
        _append_box(v, f, px, py, (z + 0.94 + base) / 2, 0.07, 0.07, z + 0.94 - base)
    for h in (0.46, 0.94):
        _append_box(v, f, x, y + dy, z + h, w, 0.06, 0.06)
        _append_box(v, f, x + dx, y, z + h, 0.06, d, 0.06)
    make_mesh("stair_ext_guard", v, f, mat_ref=rail)


def bench(x, y, z, seat, frame):
    box("interior_bench_seat", (1.8, 0.5, 0.09), (x, y, z + 0.44), seat)
    box("interior_bench_back", (1.8, 0.08, 0.42), (x, y - 0.21, z + 0.69), seat)
    for dx in (-0.68, 0.68):
        box("interior_bench_leg", (0.1, 0.42, 0.4), (x + dx, y, z + 0.2), frame)


def living_room(z, wood, fabric, trim):
    box("interior_partition", (2.5, 0.12, 1.32), (-1.38, -0.5, z + 0.66), wood)
    box("interior_bed", (1.3, 2.12, 0.37), (-1.68, -2, z + 0.185), wood)
    box("interior_blanket", (1.32, 1.6, 0.18), (-1.68, -1.75, z + 0.46), fabric)
    box("interior_pillow", (1, 0.43, 0.2), (-1.68, -2.8, z + 0.47), trim)
    box("interior_table", (1.6, 0.84, 0.1), (1.58, 0.6, z + 0.77), wood)
    for x in (0.93, 2.23):
        for y in (0.3, 0.9):
            box("interior_table_leg", (0.09, 0.09, 0.72), (x, y, z + 0.36), wood)
    bench(1.58, -0.23, z, fabric, wood)
    interior_shelf("interior_pantry", 1.4, -2.95, z, 2, 0.48, 1.8, wood, wood, trim, fabric)


def house_a():
    reset_scene()
    wood = mat("wood_weathered", "wood_weathered")
    wood_trim = mat("wood_dark", "wood_dark")
    wood_floor = mat("wood_light", "wood_light")
    wood_board = mat("wood", "wood")
    roof = mat("roof_gray", "roof_gray")
    gutter = mat("gutter", "gutter", rough=0.6, metal=0.45)
    glass = mat("glass", "glass", rough=0.28)
    conc = mat("concrete_dark", "concrete_dark")
    conc_l = mat("concrete", "concrete")
    chrome = mat("chrome", "chrome_worn", rough=0.4, metal=0.8)
    amber = mat("amber", "amber", rough=0.4)
    tarp = mat("tarp", "tarp")

    W, D, H = 5.8, 7.4, 2.75
    base_z = 0.24
    top_z = base_z + H

    # Soco de betão + soalho interior de madeira (visível no cutaway)
    box("slab", (6.10, 7.70, base_z), (0, 0, base_z * 0.5), conc)
    box("floor_wood", (W - 0.28, D - 0.28, 0.04), (0, 0, base_z + 0.02), wood_floor)
    box("interior_rug", (1.35, 2.1, 0.016), (0, 1.35, base_z + 0.048), tarp)

    # Paredes principais (vão de porta centrado em x=0, frente +Y)
    wall_front("wall_ext_front", W, 0.24, H, base_z, wood, D * 0.5 - 0.12, 1.04, 2.08, 0.0)
    box("wall_ext_back", (W, 0.24, H), (0, -(D * 0.5 - 0.12), base_z + H * 0.5), wood)
    box("wall_ext_l", (0.24, D - 0.48, H), (-(W * 0.5 - 0.12), 0, base_z + H * 0.5), wood)
    box("wall_ext_r", (0.24, D - 0.48, H), (W * 0.5 - 0.12, 0, base_z + H * 0.5), wood)

    # Pilares de canto em madeira escura e frisos horizontais de acabamento
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"wall_ext_corner_{sx}_{sy}", (0.18, 0.18, H + 0.04),
                (sx * (W * 0.5 - 0.04), sy * (D * 0.5 - 0.04), base_z + H * 0.5), wood_trim)
    box("wall_ext_trim_base_f", (W + 0.08, 0.05, 0.10), (0, D * 0.5 + 0.01, base_z + 0.05), wood_trim)
    box("wall_ext_trim_base_b", (W + 0.08, 0.05, 0.10), (0, -(D * 0.5 + 0.01), base_z + 0.05), wood_trim)
    for tag, sx in (("l", -1), ("r", 1)):
        box(f"wall_ext_trim_base_{tag}", (0.05, D + 0.08, 0.10),
            (sx * (W * 0.5 + 0.01), 0, base_z + 0.05), wood_trim)

    # Degrau frontal + pequeno alpendre sobre a entrada (mantém Y <= 4.22)
    box("porch_deck", (2.15, 0.46, 0.22), (0, 3.93, 0.11), conc_l)
    box("porch_step", (1.50, 0.22, 0.11), (0, 4.11, 0.055), conc)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"wall_ext_porch_post_{tag}", (0.11, 0.11, 2.22), (sx * 0.86, 4.02, 1.33), wood_trim)
        box(f"wall_ext_porch_post_base_{tag}", (0.16, 0.16, 0.08), (sx * 0.86, 4.02, 0.26), conc)
    # Pala do alpendre (roof_ para desaparecer no cutaway!)
    rbox("roof_house_a_porch", (2.35, 0.78, 0.09), (0, 3.98, 2.55),
         roof, rot=(-math.radians(18.0), 0.0, 0.0))
    box("roof_house_a_porch_fascia", (2.38, 0.07, 0.12), (0, 4.35, 2.43), wood_trim)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        rbox(f"roof_house_a_porch_brace_{tag}", (0.08, 0.42, 0.08),
             (sx * 0.86, 3.85, 2.34), wood_trim, rot=(math.radians(38.0), 0.0, 0.0))

    # Porta com painéis reentrantes, puxador metálico e aplique de luz
    panel_door("wall_ext_door", 0.0, D * 0.5, base_z, 0.96, 2.04, +1.0,
               wood_trim, wood_board, chrome, lintel_m=wood_trim)
    box("wall_ext_porch_lamp_base", (0.10, 0.07, 0.18), (0.74, D * 0.5 + 0.035, 2.08), gutter)
    box("wall_ext_porch_lamp_glow", (0.08, 0.08, 0.12), (0.74, D * 0.5 + 0.07, 2.06), amber)

    # Janelas com peitoris, vergas, cruzetas, portadas e uma janela entabuada (PZ)
    for x in (-1.85, 1.85):
        detailed_window(f"wall_ext_win_f_{x:.1f}", x, D * 0.5, 1.72, 0.88, 0.96, "X", +1.0,
                        glass, wood_floor, sill_m=wood_trim, lintel_m=wood_trim,
                        shutter_m=wood_trim, muntins="cross")
        detailed_window(f"wall_ext_win_b_{x:.1f}", x, -D * 0.5, 1.72, 0.88, 0.96, "X", -1.0,
                        glass, wood_floor, sill_m=wood_trim, lintel_m=wood_trim,
                        muntins="cross")
    for y in (-1.75, 1.75):
        detailed_window(f"wall_ext_win_l_{y:.1f}", -W * 0.5, y, 1.72, 0.88, 0.96, "Y", -1.0,
                        glass, wood_floor, sill_m=wood_trim, lintel_m=wood_trim,
                        muntins="cross", boarded=(y > 0), board_m=wood_board)
        detailed_window(f"wall_ext_win_r_{y:.1f}", W * 0.5, y, 1.72, 0.88, 0.96, "Y", +1.0,
                        glass, wood_floor, sill_m=wood_trim, lintel_m=wood_trim,
                        shutter_m=wood_trim, muntins="cross")

    # Telhado de duas águas com empenas fechadas, beirais, cumeeira e caleiras
    z_eave, _ = gable_roof(
        "roof_house_a", W, D, top_z, peak_h=1.85, overhang_x=0.38, overhang_y=0.36,
        thick=0.16, roof_m=roof, gable_m=wood, trim_m=wood_trim, gutter_m=gutter,
    )

    # Tubo de queda da caleira no canto traseiro esquerdo
    cyl("wall_ext_downspout", 0.045, top_z - 0.35, (-2.97, -3.65, 0.25 + (top_z - 0.35) * 0.5),
        gutter, verts=6)
    for z_s in (1.0, 2.2):
        box(f"wall_ext_downspout_strap_{z_s:.1f}", (0.12, 0.12, 0.05), (-2.94, -3.65, z_s), gutter)
    rbox("roof_house_a_elbow", (0.44, 0.08, 0.08), (-3.18, -3.65, z_eave - 0.06),
         gutter, rot=(0.0, math.radians(-26.0), 0.0))

    # Chaminé de pedra/betão na traseira com remate e chapéu metálico (Y >= -4.15)
    cx, cy = 1.78, -3.87
    box("wall_ext_chimney_base", (0.66, 0.56, 1.35), (cx, cy, 0.675), conc)
    box("wall_ext_chimney_shaft", (0.56, 0.48, 3.15), (cx, cy, 1.35 + 1.575), conc_l)
    box("wall_ext_chimney_cap", (0.68, 0.60, 0.14), (cx, cy, 4.57), conc)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"wall_ext_chimney_leg_{sx}_{sy}", (0.04, 0.04, 0.24),
                (cx + sx * 0.22, cy + sy * 0.18, 4.76), gutter)
    tbox("wall_ext_chimney_hood", (0.66, 0.56), (0.14, 0.12), 0.16, (cx, cy, 4.86), gutter)

    living_room(base_z + 0.04, wood_trim, tarp, conc_l)

    export_glb("house_a")


# ---------------------------------------------------------------------------
def house_b():
    reset_scene()
    brick = mat("brick", "brick")
    brick_d = mat("brick_dark", "brick_dark")
    brick_l = mat("brick_light", "brick_light")
    roof = mat("roof_rust", "roof_rust")
    gutter = mat("gutter", "gutter", rough=0.6, metal=0.45)
    glass = mat("glass", "glass", rough=0.28)
    conc = mat("concrete", "concrete")
    conc_d = mat("concrete_dark", "concrete_dark")
    door_m = mat("door", "wood_dark")
    wood_f = mat("wood", "wood")
    chrome = mat("chrome", "chrome_worn", rough=0.4, metal=0.8)
    amber = mat("amber", "amber", rough=0.4)
    tarp = mat("tarp", "tarp")

    # Recuo das fachadas para reservar a faixa traseira da laje à escada.
    W, D, H = 7.8, 8.0, 5.5
    base_z = 0.24
    top_z = base_z + H

    # Soco de betão + piso interior limpo (cutaway)
    box("slab", (8.10, 9.90, base_z), (0, 0, base_z * 0.5), conc_d)
    box("floor_wood", (W - 0.36, D - 0.36, 0.04), (0, 0, base_z + 0.02), wood_f)
    box("interior_runner", (1.4, 3.2, 0.016), (0, 2.6, base_z + 0.048), tarp)

    # Paredes 2 pisos em tijolo (vão de porta centrado em x=0, frente +Y)
    wall_front("wall_ext_front", W, 0.28, H, base_z, brick, D * 0.5 - 0.14, 1.08, 2.16, 0.0)
    box("wall_ext_back", (W, 0.28, H), (0, -(D * 0.5 - 0.14), base_z + H * 0.5), brick)
    box("wall_ext_l", (0.28, D - 0.56, H), (-(W * 0.5 - 0.14), 0, base_z + H * 0.5), brick)
    box("wall_ext_r", (0.28, D - 0.56, H), (W * 0.5 - 0.14, 0, base_z + H * 0.5), brick)

    # Pilastras de canto em tijolo escuro + cornija entre pisos + friso superior
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"wall_ext_pilaster_{sx}_{sy}", (0.32, 0.32, H),
                (sx * (W * 0.5 - 0.08), sy * (D * 0.5 - 0.08), base_z + H * 0.5), brick_d)
    perimeter_band("wall_ext_floor_band", (W + 0.30, D + 0.30, 0.22), (0, 0, base_z + 2.75), conc)
    perimeter_band("wall_ext_eave_band", (W + 0.22, D + 0.22, 0.16), (0, 0, top_z - 0.08), conc_d)

    # Pórtico e degraus à entrada (x=0)
    box("portico_deck", (2.20, 0.42, 0.22), (0, 4.19, 0.11), conc)
    box("portico_step", (1.60, 0.20, 0.11), (0, 4.30, 0.055), conc_d)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"wall_ext_portico_col_{tag}", (0.14, 0.14, 2.38), (sx * 0.94, 4.30, 1.41), conc)
        box(f"wall_ext_portico_cap_{tag}", (0.20, 0.20, 0.09), (sx * 0.94, 4.30, 2.60), conc_d)
    box("roof_house_b_portico", (2.36, 0.72, 0.18), (0, 4.26, 2.74), conc_d)
    box("roof_house_b_portico_cap", (2.46, 0.80, 0.07), (0, 4.26, 2.86), roof)

    # Porta de entrada trabalhada com vidro superior + candeeiro exterior
    panel_door("wall_ext_door", 0.0, D * 0.5, base_z, 1.0, 2.12, +1.0,
               door_m, conc_d, chrome, glass_m=glass, lintel_m=conc)
    box("wall_ext_lamp_bracket", (0.09, 0.12, 0.18), (0.76, D * 0.5 + 0.06, 2.16), gutter)
    box("wall_ext_lamp_bulb", (0.10, 0.10, 0.14), (0.76, D * 0.5 + 0.11, 2.12), amber)

    # Janelas nos 2 pisos (peitoris e vergas em betão, cruzetas e portadas na frente)
    for z_f in (1.76, 4.46):
        for x in (-2.38, 2.38):
            detailed_window(f"wall_ext_win_f_{z_f:.1f}_{x:.1f}", x, D * 0.5, z_f, 0.98, 1.12, "X", +1.0,
                            glass, conc_d, sill_m=conc, lintel_m=conc,
                            shutter_m=door_m, muntins="cross")
            if z_f < 3 or x < 0:
                detailed_window(f"wall_ext_win_b_{z_f:.1f}_{x:.1f}", x, -D * 0.5, z_f, 0.98, 1.12, "X", -1.0,
                                glass, conc_d, sill_m=conc, lintel_m=conc, muntins="v")
        for y in (-2.65, 2.65):
            detailed_window(f"wall_ext_win_l_{z_f:.1f}_{y:.1f}", -W * 0.5, y, z_f, 0.96, 1.10, "Y", -1.0,
                            glass, conc_d, sill_m=conc, lintel_m=conc, muntins="v")
            detailed_window(f"wall_ext_win_r_{z_f:.1f}_{y:.1f}", W * 0.5, y, z_f, 0.96, 1.10, "Y", +1.0,
                            glass, conc_d, sill_m=conc, lintel_m=conc, muntins="v")
    # Janela central do piso superior acima do pórtico
    detailed_window("wall_ext_win_f_center", 0.0, D * 0.5, 4.46, 0.90, 1.10, "X", +1.0,
                    glass, conc_d, sill_m=conc, lintel_m=conc, muntins="cross")

    # Telhado de duas águas ferrugento/telha + respiradouros de sótão nas empenas
    gable_roof(
        "roof_house_b", W, D, top_z, peak_h=2.25, overhang_x=0.44, overhang_y=0.42,
        thick=0.18, roof_m=roof, gable_m=brick, trim_m=conc_d, gutter_m=gutter,
    )
    for tag, sy in (("f", 1.0), ("b", -1.0)):
        gy = sy * (D * 0.5)
        box(f"roof_house_b_attic_f_{tag}", (0.78, 0.09, 0.72), (0, gy + sy * 0.03, top_z + 1.05), conc)
        wall_quad(f"roof_house_b_attic_g_{tag}", 0, gy + sy * 0.08, top_z + 1.05, 0.56, 0.52, "X", sy, gutter)

    # Chaminé lateral em tijolo no centro da parede +X (sem colidir com janelas; X <= 4.50)
    cx, cy = 4.18, 0.0
    box("wall_ext_chimney_base", (0.64, 1.14, 3.05), (cx, cy, 1.525), brick_d)
    tbox("wall_ext_chimney_shoulder", (0.64, 1.14), (0.56, 0.86), 0.55, (cx, cy, 3.05), brick_d)
    box("wall_ext_chimney_shaft", (0.56, 0.86, 4.10), (cx, cy, 3.60 + 2.05), brick_d)
    box("wall_ext_chimney_cap", (0.66, 0.98, 0.16), (cx, cy, 7.78), conc)
    for i, dy in enumerate((-0.20, 0.20)):
        cyl(f"wall_ext_chimney_flue_{i}", 0.105, 0.36, (cx, cy + dy, 8.04), brick_l, verts=6)

    living_room(base_z + 0.04, door_m, tarp, conc)
    stair_flight(-2.6, -4.54, base_z, 4.4, 2.86, 0.82, 16, wood_f, gutter)
    landing(2.38, -4.54, 3.10, 1.16, 0.94, wood_f, gutter, side_y=-1)
    panel_door("wall_ext_upper", 2.38, -D / 2, 3.10, 0.95, 2, -1, door_m, conc, chrome)

    export_glb("house_b")


# ---------------------------------------------------------------------------
# Auxiliares arquitetónicos (Lote 4 — edifícios urbanos / POIs da cidade)
# ---------------------------------------------------------------------------
def _append_quad(verts, faces, x, y, z, w, h, along, side):
    """Acrescenta um quad exterior (2 tris) às listas verts/faces."""
    hw, hh = w * 0.5, h * 0.5
    b = len(verts)
    if along == "X":
        verts.extend([
            (x - hw, y, z - hh), (x + hw, y, z - hh),
            (x + hw, y, z + hh), (x - hw, y, z + hh),
        ])
        faces.append((b, b + 1, b + 2, b + 3) if side < 0 else (b, b + 3, b + 2, b + 1))
    else:
        verts.extend([
            (x, y - hw, z - hh), (x, y + hw, z - hh),
            (x, y + hw, z + hh), (x, y - hw, z + hh),
        ])
        faces.append((b, b + 1, b + 2, b + 3) if side > 0 else (b, b + 3, b + 2, b + 1))


def parapet_roof(prefix, w, d, top_z, slab_t, par_h, par_t,
                 roof_m, par_m, cop_m, center=(0.0, 0.0)):
    """Laje de telhado plano + platibanda perimetral + remate superior (tudo com prefixo roof*)."""
    cx, cy = center
    flat_roof(prefix, w, d, slab_t, top_z, roof_m, loc=(cx, cy))
    par_z = top_z + slab_t
    hw, hd = w * 0.5, d * 0.5

    pv, pf = [], []
    # Frente e trás
    _append_box(pv, pf, cx, cy + hd - par_t * 0.5, par_z + par_h * 0.5, w, par_t, par_h, skip_face="-Z")
    _append_box(pv, pf, cx, cy - hd + par_t * 0.5, par_z + par_h * 0.5, w, par_t, par_h, skip_face="-Z")
    # Laterais (entre frente e trás)
    side_d = max(0.05, d - 2.0 * par_t)
    _append_box(pv, pf, cx - hw + par_t * 0.5, cy, par_z + par_h * 0.5, par_t, side_d, par_h, skip_face="-Z")
    _append_box(pv, pf, cx + hw - par_t * 0.5, cy, par_z + par_h * 0.5, par_t, side_d, par_h, skip_face="-Z")
    make_mesh(f"{prefix}_parapet", pv, pf, mat_ref=par_m)

    # Remate superior (coping)
    cop_h = 0.08
    cop_t = par_t + 0.07
    cz = par_z + par_h + cop_h * 0.5
    cv, cf = [], []
    _append_box(cv, cf, cx, cy + hd - par_t * 0.5, cz, w + 0.08, cop_t, cop_h, skip_face="-Z")
    _append_box(cv, cf, cx, cy - hd + par_t * 0.5, cz, w + 0.08, cop_t, cop_h, skip_face="-Z")
    _append_box(cv, cf, cx - hw + par_t * 0.5, cy, cz, cop_t, side_d, cop_h, skip_face="-Z")
    _append_box(cv, cf, cx + hw - par_t * 0.5, cy, cz, cop_t, side_d, cop_h, skip_face="-Z")
    make_mesh(f"{prefix}_coping", cv, cf, mat_ref=cop_m)

    return par_z, par_z + par_h + cop_h


def rooftop_hvac(prefix, x, y, z_base, w, d, h, body_m, trim_m,
                 duct_dir=None, duct_len=0.0, twin_fans=False):
    """Unidade HVAC/AC detalhada para telhado (nome começa por roof* / rooftop_*)."""
    curb_h = 0.10
    box(f"{prefix}_curb", (w * 0.92, d * 0.92, curb_h),
        (x, y, z_base + curb_h * 0.5), trim_m)
    zb = z_base + curb_h
    box(f"{prefix}_body", (w, d, h), (x, y, zb + h * 0.5), body_m)
    # Grelha lateral e tampo
    box(f"{prefix}_grill", (w * 0.72, 0.05, h * 0.52),
        (x, y + d * 0.5 + 0.015, zb + h * 0.52), trim_m)
    if twin_fans:
        r = min(w * 0.20, d * 0.36)
        for tag, sx in (("l", -0.25), ("r", 0.25)):
            cyl(f"{prefix}_fan_{tag}", r, 0.08,
                (x + sx * w, y, zb + h + 0.04), trim_m, verts=6)
    else:
        r = min(w, d) * 0.34
        cyl(f"{prefix}_fan", r, 0.08, (x, y, zb + h + 0.04), trim_m, verts=6)
        box(f"{prefix}_fan_bar", (r * 1.9, 0.05, 0.03),
            (x, y, zb + h + 0.09), trim_m)
    if duct_dir and duct_len > 0.1:
        dx, dy = duct_dir
        dw = 0.32 if dy != 0 else duct_len
        dd = duct_len if dy != 0 else 0.32
        cx = x + dx * (w * 0.5 + duct_len * 0.5)
        cy = y + dy * (d * 0.5 + duct_len * 0.5)
        box(f"{prefix}_duct", (dw, dd, 0.30), (cx, cy, zb + h * 0.45), body_m)
        ex = x + dx * (w * 0.5 + duct_len - 0.16)
        ey = y + dy * (d * 0.5 + duct_len - 0.16)
        box(f"{prefix}_duct_drop", (0.34, 0.34, zb + h * 0.45 - z_base),
            (ex, ey, z_base + (zb + h * 0.45 - z_base) * 0.5), trim_m)


def storefront_bay(prefix, x, y_face, z_center, w, h, side,
                   glass_m, frame_m, mullions=2, transom_h=0.0):
    """Montra comercial com vidro recuado, caixilho saliente e divisórias metálicas."""
    wall_quad(f"{prefix}_glass", x, y_face + side * 0.022, z_center, w, h, "X", side, glass_m)
    fv, ff = [], []
    back_f = "-Y" if side > 0 else "+Y"
    t = 0.08
    # Moldura exterior (topo, base, lados)
    _append_box(fv, ff, x, y_face + side * 0.045, z_center + h * 0.5 + t * 0.5,
                w + 2 * t, 0.09, t, skip_face=back_f)
    _append_box(fv, ff, x, y_face + side * 0.055, z_center - h * 0.5 - t * 0.5,
                w + 2 * t + 0.06, 0.11, t + 0.02, skip_face=back_f)
    for sgn in (-1.0, 1.0):
        _append_box(fv, ff, x + sgn * (w * 0.5 + t * 0.5), y_face + side * 0.045, z_center,
                    t, 0.09, h, skip_face=back_f)
    # Montantes verticais (mullions)
    if mullions > 0:
        for i in range(1, mullions + 1):
            mx = x - w * 0.5 + w * i / (mullions + 1)
            _append_box(fv, ff, mx, y_face + side * 0.036, z_center,
                        0.055, 0.055, h, skip_face=back_f)
    if transom_h > 0.05:
        tz = z_center + h * 0.5 - transom_h
        _append_box(fv, ff, x, y_face + side * 0.038, tz, w, 0.06, 0.055, skip_face=back_f)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)


def double_glass_door(prefix, x, y_face, base_z, w, h, side,
                      glass_m, frame_m, handle_m, kick_h=0.34, transom_h=0.38):
    """Entrada comercial envidraçada dupla centrada em x com puxadores/barras."""
    door_h = h - transom_h if transom_h > 0.05 else h
    wall_quad(f"{prefix}_glass", x, y_face + side * 0.012, base_z + h * 0.5,
              w - 0.06, h - 0.06, "X", side, glass_m)
    fv, ff = [], []
    back_f = "-Y" if side > 0 else "+Y"
    jt = 0.09
    # Ombreiras e verga
    for sgn in (-1.0, 1.0):
        _append_box(fv, ff, x + sgn * (w * 0.5 + jt * 0.5), y_face + side * 0.035,
                    base_z + h * 0.5, jt, 0.11, h, skip_face=back_f)
    _append_box(fv, ff, x, y_face + side * 0.04, base_z + h + 0.05,
                w + 2 * jt + 0.08, 0.12, 0.10, skip_face=back_f)
    # Travessa central das duas folhas + rodapé metálico (kickplate) + travessa superior
    _append_box(fv, ff, x, y_face + side * 0.028, base_z + door_h * 0.5,
                0.08, 0.06, door_h, skip_face=back_f)
    _append_box(fv, ff, x, y_face + side * 0.026, base_z + kick_h * 0.5,
                w, 0.06, kick_h, skip_face=back_f)
    if transom_h > 0.05:
        _append_box(fv, ff, x, y_face + side * 0.032, base_z + door_h,
                    w, 0.08, 0.075, skip_face=back_f)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)

    # Puxadores / barras horizontais cromadas nas 2 folhas
    hv, hf = [], []
    leaf_w = w * 0.5
    for sgn in (-1.0, 1.0):
        # Barra horizontal + puxador vertical junto ao centro
        _append_box(hv, hf, x + sgn * (leaf_w * 0.5), y_face + side * 0.052,
                    base_z + 1.02, leaf_w * 0.62, 0.045, 0.05, skip_face=back_f)
        _append_box(hv, hf, x + sgn * 0.14, y_face + side * 0.062,
                    base_z + 1.12, 0.04, 0.05, 0.42, skip_face=back_f)
    make_mesh(f"{prefix}_handles", hv, hf, mat_ref=handle_m)


def sloped_awning(prefix, x, y_wall, z_top, w, proj, drop,
                  fabric_m, stripe_m, frame_m, brackets=4):
    """Toldo comercial inclinado com pala frontal, faixa e suportes metálicos."""
    y0 = y_wall
    y1 = y_wall + proj
    z0 = z_top
    z1 = z_top - drop
    t = 0.08
    # Corpo inclinado + aba vertical frontal via profile_x
    pts = [
        (y0, z0),
        (y1, z1),
        (y1, z1 - 0.24),
        (y1 - 0.07, z1 - 0.24),
        (y1 - 0.07, z1 - t),
        (y0, z0 - t),
    ]
    profile_x(f"{prefix}_body", pts, w, x_center=x, mat_ref=fabric_m)
    # Faixa contrastante na aba frontal
    box(f"{prefix}_valance", (w + 0.02, 0.03, 0.11),
        (x, y1 + 0.012, z1 - 0.14), stripe_m)
    # Estrutura superior e suportes metálicos ancorados na parede
    box(f"{prefix}_bar", (w + 0.06, 0.07, 0.08), (x, y0 + 0.035, z0 - 0.02), frame_m)
    if brackets > 0:
        for i in range(brackets):
            bx = x - w * 0.44 + (w * 0.88) * i / max(1, brackets - 1)
            rbox(f"{prefix}_brace_{i}", (0.055, proj * 0.82, 0.055),
                 (bx, y0 + proj * 0.38, z1 - 0.22),
                 frame_m, rot=(math.radians(24.0), 0.0, 0.0))


def cctv_camera(prefix, x, y, z, mount_m, body_m, lens_m, rot_z=0.0):
    """Câmara CCTV compacta de parede (~36 tris)."""
    box(f"{prefix}_plate", (0.14, 0.05, 0.18), (x, y, z), mount_m)
    rbox(f"{prefix}_arm", (0.05, 0.24, 0.05), (x, y + 0.12, z - 0.02),
         mount_m, rot=(-math.radians(12.0), 0.0, rot_z))
    rbox(f"{prefix}_body", (0.15, 0.30, 0.14), (x, y + 0.26, z - 0.08),
         body_m, rot=(-math.radians(22.0), 0.0, rot_z))
    rbox(f"{prefix}_lens", (0.11, 0.06, 0.10), (x, y + 0.40, z - 0.14),
         lens_m, rot=(-math.radians(22.0), 0.0, rot_z))


def cross_3d(prefix, x, y, z, arm_len, arm_w, depth, side, mat_ref):
    """Cruz 3D sem sobreposição coplanar (1 barra vertical + 2 braços laterais, zero z-fighting)."""
    v, f = [], []
    bf = "-Y" if side > 0 else "+Y"
    # Barra vertical contínua
    _append_box(v, f, x, y, z, arm_w, depth, arm_len, skip_face=bf)
    # Braço esquerdo e braço direito (sem cruzar o centro!)
    wing = (arm_len - arm_w) * 0.5
    off = arm_w * 0.5 + wing * 0.5
    _append_box(v, f, x - off, y, z, wing, depth, arm_w, skip_face=(bf, "+X"))
    _append_box(v, f, x + off, y, z, wing, depth, arm_w, skip_face=(bf, "-X"))
    return make_mesh(prefix, v, f, mat_ref=mat_ref)


def framed_door(prefix, x, y_face, base_z, w, h, side, leaf_m, frame_m,
                handle_m=None, bars=0, double_split=False):
    """Porta sólida com ombreiras/verga reais em U (sem z-fighting com a folha)."""
    bf = "-Y" if side > 0 else "+Y"
    jt = 0.09
    fv, ff = [], []
    for sgn in (-1.0, 1.0):
        _append_box(fv, ff, x + sgn * (w * 0.5 + jt * 0.5), y_face + side * 0.045,
                    base_z + h * 0.5, jt, 0.11, h, skip_face=(bf, "-Z"))
    _append_box(fv, ff, x, y_face + side * 0.05, base_z + h + jt * 0.5,
                w + 2 * jt + 0.04, 0.12, jt, skip_face=bf)
    if double_split:
        _append_box(fv, ff, x, y_face + side * 0.05, base_z + h * 0.5,
                    0.05, 0.06, h, skip_face=(bf, "-Z"))
    if bars > 0:
        for i in range(bars):
            bz = base_z + h * (0.30 + 0.42 * i / max(1, bars - 1)) if bars > 1 else base_z + h * 0.52
            _append_box(fv, ff, x, y_face + side * 0.065, bz, w - 0.04, 0.06, 0.14, skip_face=bf)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)
    lv, lf = [], []
    _append_box(lv, lf, x, y_face + side * 0.01, base_z + h * 0.5, w, 0.08, h, skip_face=(bf, "-Z"))
    make_mesh(f"{prefix}_leaf", lv, lf, mat_ref=leaf_m)
    if handle_m:
        box(f"{prefix}_handle", (0.05, 0.08, 0.16),
            (x + w * 0.36, y_face + side * 0.075, base_z + 1.02), handle_m)


def interior_shelf(prefix, x, y, z_base, w, d, h, frame_m, shelf_m,
                   stock_m1=None, stock_m2=None):
    """Estante interior para leitura no cutaway (moldura + prateleiras + caixas)."""
    fv, ff = [], []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _append_box(fv, ff, x + sx * (w * 0.5 - 0.03), y + sy * (d * 0.5 - 0.03),
                        z_base + h * 0.5, 0.06, 0.06, h, skip_face="-Z")
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)
    sv, sf = [], []
    levels = (0.12, h * 0.54, h - 0.03)
    for lz in levels:
        _append_box(sv, sf, x, y, z_base + lz, w - 0.04, d - 0.04, 0.05, skip_face="-Z")
    make_mesh(f"{prefix}_boards", sv, sf, mat_ref=shelf_m)
    if stock_m1:
        b1v, b1f = [], []
        _append_box(b1v, b1f, x - w * 0.22, y, z_base + h * 0.54 + 0.16,
                    w * 0.34, d * 0.70, 0.26, skip_face="-Z")
        _append_box(b1v, b1f, x + w * 0.24, y, z_base + h + 0.10,
                    w * 0.30, d * 0.68, 0.22, skip_face="-Z")
        make_mesh(f"{prefix}_stock1", b1v, b1f, mat_ref=stock_m1)
    if stock_m2:
        b2v, b2f = [], []
        _append_box(b2v, b2f, x + w * 0.20, y, z_base + h * 0.54 + 0.14,
                    w * 0.28, d * 0.65, 0.22, skip_face="-Z")
        _append_box(b2v, b2f, x - w * 0.18, y, z_base + h + 0.10,
                    w * 0.36, d * 0.66, 0.22, skip_face="-Z")
        make_mesh(f"{prefix}_stock2", b2v, b2f, mat_ref=stock_m2)


# ---------------------------------------------------------------------------
def shop_small():
    reset_scene()
    wall = mat("concrete", "concrete")
    conc_d = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.25)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.25)
    metal = mat("metal_dark", "metal_dark", rough=0.5, metal=0.55)
    metal_l = mat("metal", "metal", rough=0.5, metal=0.55)
    chrome = mat("chrome", "chrome_worn", rough=0.35, metal=0.8)
    sign = mat("sign", "white_off")
    accent = mat("accent", "yellow_faded")
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    amber = mat("amber", "amber", rough=0.35)
    tarp = mat("tarp", "tarp")
    brick = mat("brick", "brick")

    # Pegada sem roof* estritamente <= 10.4 x 9.5 m (usado no hub em src/world.ts!)
    W, D, H = 10.0, 8.0, 3.35
    base_z = 0.22
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Soco / passeio + pavimento interior limpo (cutaway)
    box("slab", (10.40, 8.40, base_z), (0, 0, base_z * 0.5), conc_d)
    box("floor_shop", (W - 0.36, D - 0.36, 0.04), (0, 0, base_z + 0.02), sign)
    # Interior legível no cutaway: balcão de caixa + 2 estantes de corredor
    box("interior_counter_base", (2.40, 0.72, 0.94), (-2.85, 1.45, base_z + 0.47), wood_d)
    box("interior_counter_top", (2.50, 0.80, 0.08), (-2.85, 1.45, base_z + 0.98), wall)
    box("interior_counter_reg", (0.42, 0.36, 0.28), (-2.35, 1.45, base_z + 1.16), metal)
    interior_shelf("interior_shelf_a", 1.35, -0.95, base_z + 0.04, 2.75, 0.62, 1.72,
                   metal, wood, stock_m1=accent, stock_m2=tarp)
    interior_shelf("interior_shelf_b", -1.95, -2.25, base_z + 0.04, 2.75, 0.62, 1.72,
                   metal, wood, stock_m1=brick, stock_m2=accent)

    # Paredes principais (vão de porta central x=0, frente +Y)
    wall_front("wall_ext_front", W, 0.30, H, base_z, wall, hd - 0.15, 2.24, 2.52, 0.0)
    box("wall_ext_back", (W, 0.30, H), (0, -(hd - 0.15), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.30, D - 0.60, H), (-(hw - 0.15), 0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.30, D - 0.60, H), (hw - 0.15, 0, base_z + H * 0.5), wall)

    # Embasamento escuro sob as montras + pilastras de canto + friso superior
    dv, df = [], []
    for sx in (-1.0, 1.0):
        _append_box(dv, df, sx * 3.15, hd + 0.025, base_z + 0.31, 3.65, 0.07, 0.62, skip_face="-Y")
        for sy in (-1.0, 1.0):
            _append_box(dv, df, sx * (hw - 0.04), sy * (hd - 0.04), base_z + H * 0.5,
                        0.26, 0.26, H, skip_face="-Z")
    _append_box(dv, df, 0, -(hd + 0.02), base_z + 0.24, W + 0.06, 0.06, 0.48, skip_face="+Y")
    for sx in (-1.0, 1.0):
        _append_box(dv, df, sx * (hw + 0.02), 0, base_z + 0.24, 0.06, D + 0.06, 0.48,
                    skip_face="-X" if sx > 0 else "+X")
    make_mesh("wall_ext_facade_dado", dv, df, mat_ref=conc_d)

    # Entrada central envidraçada dupla (x=0) com puxadores/barras
    double_glass_door("wall_ext_door", 0.0, hd, base_z, 2.20, 2.50, +1.0,
                      glass_lit, metal, chrome, kick_h=0.34, transom_h=0.36)
    # Montras amplas com divisórias metálicas (mullions)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        storefront_bay(f"wall_ext_storefront_{tag}", sx * 3.22, hd, base_z + 1.62,
                       2.88, 1.88, +1.0, glass, metal, mullions=2, transom_h=0.36)

    # Toldo inclinado amarelo desbotado com faixa e suportes (y_max = 4.0 + 1.12 = 5.12 -> prof <= 9.35 <= 9.5 m!)
    sloped_awning("wall_ext_awning", 0.0, hd, base_z + 2.86, 9.20, 1.12, 0.34,
                  accent, sign, metal, brackets=4)

    # Porta de serviço nas traseiras + pala compacta (dentro de y >= -4.20) + quadro elétrico + janelas altas laterais
    box("wall_ext_back_door_frame", (1.18, 0.10, 2.16), (-2.55, -(hd + 0.02), base_z + 1.08), metal)
    box("wall_ext_back_door_leaf", (1.02, 0.08, 2.08), (-2.55, -(hd + 0.04), base_z + 1.04), metal_l)
    box("wall_ext_back_door_handle", (0.04, 0.07, 0.14), (-2.18, -(hd + 0.09), base_z + 1.00), chrome)
    rbox("wall_ext_back_door_hood", (1.38, 0.22, 0.06), (-2.55, -(hd + 0.09), base_z + 2.24),
         metal, rot=(math.radians(14.0), 0.0, 0.0))
    box("wall_ext_elec_box", (0.48, 0.14, 0.66), (2.85, -(hd + 0.07), base_z + 1.50), metal_l)
    # Pequenas janelas altas laterais (dentro da pegada X <= 5.12)
    detailed_window("wall_ext_win_side_l", -hw, -1.65, base_z + 2.28, 1.55, 0.66, "Y", -1.0,
                    glass, metal, sill_m=conc_d, lintel_m=conc_d, muntins="v")
    detailed_window("wall_ext_win_side_r", hw, -1.65, base_z + 2.28, 1.55, 0.66, "Y", +1.0,
                    glass, metal, sill_m=conc_d, lintel_m=conc_d, muntins="v")

    # Telhado plano com platibanda + remate (tudo prefixado com roof*)
    par_z, cop_top = parapet_roof(
        "roof_shop_small", 10.32, 8.32, top_z, slab_t=0.24, par_h=0.44, par_t=0.22,
        roof_m=roof, par_m=wall, cop_m=metal,
    )
    # Letreiro emoldurado sobre a platibanda frontal + 3 apliques de luz (prefixo roof* para cutaway limpo!)
    sz = par_z + 0.56
    sy = hd + 0.16
    box("roof_shop_small_sign_frame", (5.56, 0.24, 0.96), (0, sy, sz), metal)
    box("roof_shop_small_sign_board", (5.32, 0.28, 0.78), (0, sy + 0.01, sz), sign)
    wall_quad("roof_shop_small_sign_band", 0, sy + 0.16, sz - 0.14, 5.12, 0.20, "X", +1.0, accent)
    wall_quad("roof_shop_small_sign_text", 0, sy + 0.16, sz + 0.14, 3.80, 0.16, "X", +1.0, metal)
    for lx in (-2.0, 0.0, 2.0):
        box(f"roof_shop_small_lamp_arm_{lx:.1f}", (0.06, 0.34, 0.06), (lx, sy + 0.20, sz + 0.54), metal)
        box(f"roof_shop_small_lamp_head_{lx:.1f}", (0.20, 0.16, 0.09), (lx, sy + 0.34, sz + 0.49), metal)
        box(f"roof_shop_small_lamp_glow_{lx:.1f}", (0.16, 0.12, 0.04), (lx, sy + 0.34, sz + 0.44), amber)

    # Unidade AC com ventilador + tubagem no telhado (prefixo rooftop_ -> some no cutaway)
    rooftop_hvac("rooftop_ac", 2.75, -1.75, par_z, 1.50, 1.08, 0.68,
                 metal_l, metal, duct_dir=(-1.0, 0.0), duct_len=1.35)
    cyl("rooftop_vent", 0.24, 0.42, (-3.15, -2.10, par_z + 0.21), metal_l, verts=8)
    cone("rooftop_vent_cap", 0.34, 0.04, 0.18, (-3.15, -2.10, par_z + 0.50), metal, verts=8)

    interior_shelf("interior_goods", 2.95, 1.65, base_z + 0.04, 2.5, 0.62, 1.35, metal, wood, accent, brick)

    export_glb("shop_small")


# ---------------------------------------------------------------------------
def pharmacy():
    reset_scene()
    wall = mat("wall", "white_off")
    conc = mat("concrete", "concrete")
    conc_d = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.25)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.25)
    metal = mat("metal_dark", "metal_dark", rough=0.5, metal=0.55)
    metal_l = mat("metal", "metal", rough=0.5, metal=0.55)
    chrome = mat("chrome", "chrome_worn", rough=0.35, metal=0.8)
    cross = mat("green_cross", "green_cross")
    moss = mat("moss", "moss")
    wood_d = mat("wood_dark", "wood_dark")

    W, D, H = 12.0, 10.0, 3.60
    base_z = 0.22
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Soco + pavimento limpo + interior de farmácia (cutaway)
    box("slab", (12.40, 10.40, base_z), (0, 0, base_z * 0.5), conc_d)
    box("floor_pharmacy", (W - 0.36, D - 0.36, 0.04), (0, 0, base_z + 0.02), conc)
    # Balcão de farmácia ao fundo + prateleiras de medicamentos
    box("interior_rx_counter", (5.40, 0.78, 1.00), (0.0, -2.25, base_z + 0.50), wall)
    box("interior_rx_counter_top", (5.52, 0.88, 0.08), (0.0, -2.25, base_z + 1.04), moss)
    wall_quad("interior_rx_divider", 0.0, -1.88, base_z + 1.34, 2.20, 0.52, "X", +1.0, glass_lit)
    interior_shelf("interior_rx_back_shelf", 0.0, -4.35, base_z + 0.04, 5.20, 0.54, 2.05,
                   metal, wall, stock_m1=cross, stock_m2=wall)
    interior_shelf("interior_rx_aisle_l", -3.45, 0.95, base_z + 0.04, 2.60, 0.60, 1.65,
                   metal, wall, stock_m1=moss)
    interior_shelf("interior_rx_aisle_r", 3.45, 0.95, base_z + 0.04, 2.60, 0.60, 1.65,
                   metal, wall, stock_m1=cross)

    # Paredes claras de betão (vão central x=0, frente +Y)
    wall_front("wall_ext_front", W, 0.30, H, base_z, wall, hd - 0.15, 2.26, 2.58, 0.0)
    box("wall_ext_back", (W, 0.30, H), (0, -(hd - 0.15), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.30, D - 0.60, H), (-(hw - 0.15), 0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.30, D - 0.60, H), (hw - 0.15, 0, base_z + H * 0.5), wall)

    # Pilastras de canto + embasamento escuro + faixa horizontal verde-musgo médica
    pv, pf = [], []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _append_box(pv, pf, sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5,
                        0.34, 0.34, H, skip_face="-Z")
        _append_box(pv, pf, sx * 3.65, hd + 0.03, base_z + 0.32, 4.35, 0.08, 0.64, skip_face="-Y")
    make_mesh("wall_ext_pilasters_dado", pv, pf, mat_ref=conc_d)

    # Faixa horizontal verde-musgo à volta da fachada superior (abaixo de top_z)
    bv, bf = [], []
    bz = base_z + 3.24
    _append_box(bv, bf, 0, hd + 0.035, bz, W + 0.24, 0.08, 0.38, skip_face="-Y")
    _append_box(bv, bf, 0, -(hd + 0.035), bz, W + 0.24, 0.08, 0.38, skip_face="+Y")
    _append_box(bv, bf, -(hw + 0.035), 0, bz, 0.08, D + 0.24, 0.38, skip_face="+X")
    _append_box(bv, bf, hw + 0.035, 0, bz, 0.08, D + 0.24, 0.38, skip_face="-X")
    make_mesh("wall_ext_medical_band", bv, bf, mat_ref=moss)

    # Entrada dupla central envidraçada (x=0) + montras amplas com mullions
    double_glass_door("wall_ext_door", 0.0, hd, base_z, 2.22, 2.54, +1.0,
                      glass_lit, metal, chrome, kick_h=0.34, transom_h=0.38)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        storefront_bay(f"wall_ext_storefront_{tag}", sx * 3.68, hd, base_z + 1.66,
                       3.52, 1.94, +1.0, glass, metal, mullions=2, transom_h=0.38)

    # Toldo inclinado verde-musgo com suportes metálicos
    sloped_awning("wall_ext_awning", 0.0, hd, base_z + 2.94, 11.10, 1.24, 0.36,
                  moss, wall, metal, brackets=4)

    # Pequena placa lateral saliente em bandeira com cruz verde no canto frontal direito (visível em isométrica!)
    fx, fy, fz = hw + 0.50, hd - 0.35, base_z + 2.62
    box("wall_ext_flag_frame", (0.78, 0.14, 0.78), (fx, fy, fz), metal)
    box("wall_ext_flag_panel", (0.68, 0.16, 0.68), (fx, fy, fz), wall)
    box("wall_ext_flag_bracket_t", (0.34, 0.06, 0.06), (hw + 0.14, fy, fz + 0.26), metal)
    box("wall_ext_flag_bracket_b", (0.34, 0.06, 0.06), (hw + 0.14, fy, fz - 0.26), metal)
    cross_3d("wall_ext_flag_cross_f", fx, fy + 0.095, fz, 0.46, 0.16, 0.05, +1.0, cross)
    cross_3d("wall_ext_flag_cross_b", fx, fy - 0.095, fz, 0.46, 0.16, 0.05, -1.0, cross)

    # Traseira: porta metálica de entregas com pala + janela gradeada + janelas altas laterais
    framed_door("wall_ext_back_door", -2.65, -hd, base_z, 1.20, 2.16, -1.0, metal_l, metal, chrome)
    rbox("wall_ext_back_door_canopy", (1.85, 0.68, 0.08), (-2.65, -(hd + 0.34), base_z + 2.42),
         metal, rot=(math.radians(14.0), 0.0, 0.0))
    detailed_window("wall_ext_win_back", 2.65, -hd, base_z + 1.85, 1.65, 1.05, "X", -1.0,
                    glass, metal, sill_m=conc_d, lintel_m=conc_d, muntins="v")
    gv, gf = [], []
    for i in range(4):
        bx = 2.65 - 0.54 + i * 0.36
        _append_box(gv, gf, bx, -(hd + 0.09), base_z + 1.85, 0.045, 0.045, 1.10, skip_face=("+Y", "-Z"))
    _append_box(gv, gf, 2.65, -(hd + 0.09), base_z + 1.85, 1.68, 0.05, 0.05, skip_face=("+Y", "-Z"))
    make_mesh("wall_ext_win_back_bars", gv, gf, mat_ref=metal)

    for tag, sx in (("l", -1.0), ("r", 1.0)):
        detailed_window(f"wall_ext_win_side_{tag}", sx * hw, -1.85, base_z + 2.25, 1.60, 0.78, "Y", sx,
                        glass, metal, sill_m=conc_d, lintel_m=conc_d, muntins="v")

    # Telhado com platibanda + remate (tudo prefixado com roof*)
    par_z, cop_top = parapet_roof(
        "roof_pharmacy", 12.36, 10.36, top_z, slab_t=0.26, par_h=0.46, par_t=0.24,
        roof_m=roof, par_m=wall, cop_m=metal,
    )

    # Grande placa branca emoldurada com CRUZ VERDE 3D sobre a fachada (prefixo roof* para cutaway!)
    sy = hd - 0.05
    sz = cop_top + 1.18
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"roof_pharmacy_sign_post_{tag}", (0.20, 0.22, 0.56), (sx * 1.05, sy, cop_top + 0.24), conc_d)
        rbox(f"roof_pharmacy_sign_strut_{tag}", (0.09, 1.30, 0.09),
             (sx * 1.05, sy - 0.65, cop_top + 0.58), metal, rot=(math.radians(40.0), 0.0, 0.0))
    box("roof_pharmacy_sign_frame", (2.92, 0.28, 2.12), (0, sy, sz), metal)
    box("roof_pharmacy_sign_board", (2.70, 0.34, 1.90), (0, sy, sz), wall)
    cross_3d("roof_pharmacy_cross_f", 0, sy + 0.20, sz, 1.38, 0.44, 0.12, +1.0, cross)
    cross_3d("roof_pharmacy_cross_b", 0, sy - 0.20, sz, 1.38, 0.44, 0.12, -1.0, cross)

    # 2 unidades HVAC com condutas no telhado + alçapão técnico (prefixo rooftop_*)
    rooftop_hvac("rooftop_hvac_l", -3.45, -2.05, par_z, 1.65, 1.15, 0.76,
                 metal_l, metal, duct_dir=(1.0, 0.0), duct_len=1.55)
    rooftop_hvac("rooftop_hvac_r", 3.45, -2.05, par_z, 1.35, 1.05, 0.72,
                 metal_l, metal, duct_dir=(0.0, 1.0), duct_len=1.20)
    box("rooftop_hatch", (1.05, 1.05, 0.26), (0.0, -3.20, par_z + 0.13), metal)

    for x in (-4.2, 4.2):
        bench(x, -2.35, base_z + 0.04, moss, metal)

    export_glb("pharmacy")


# ---------------------------------------------------------------------------
def electronics_shop():
    reset_scene()
    wall = mat("concrete_dark", "concrete_dark")
    conc = mat("concrete", "concrete")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.22)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.22)
    metal = mat("metal_dark", "metal_dark", rough=0.45, metal=0.6)
    metal_l = mat("metal", "metal", rough=0.45, metal=0.6)
    chrome = mat("chrome", "chrome_worn", rough=0.3, metal=0.85)
    blue = mat("sign_blue", "sign_blue")
    white = mat("white", "white_off")
    black = mat("black", "black_matte")
    amber = mat("amber", "amber", rough=0.35)

    W, D, H = 12.0, 10.0, 3.80
    base_z = 0.22
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Laje + chão interior + mesas de exposição e balcão de hardware (cutaway)
    box("slab", (12.40, 10.40, base_z), (0, 0, base_z * 0.5), conc)
    box("floor_elec", (W - 0.36, D - 0.36, 0.04), (0, 0, base_z + 0.02), conc)
    # 2 mesas de exposição com monitores/portáteis
    for tag, sx in (("l", -2.75), ("r", 2.75)):
        box(f"interior_display_table_{tag}", (2.40, 0.96, 0.84), (sx, 1.35, base_z + 0.42), white)
        box(f"interior_display_top_{tag}", (2.46, 1.02, 0.07), (sx, 1.35, base_z + 0.86), metal)
        for dx in (-0.65, 0.0, 0.65):
            rbox(f"interior_display_screen_{tag}_{dx:.2f}", (0.42, 0.06, 0.30),
                 (sx + dx, 1.30, base_z + 1.05), black, rot=(-math.radians(14.0), 0.0, 0.0))
    # Balcão de atendimento e estante de hardware ao fundo
    box("interior_hw_counter", (4.40, 0.74, 0.98), (0.0, -2.10, base_z + 0.49), metal)
    box("interior_hw_counter_top", (4.50, 0.82, 0.07), (0.0, -2.10, base_z + 1.01), blue)
    interior_shelf("interior_hw_rack", -3.20, -4.25, base_z + 0.04, 3.60, 0.58, 2.00,
                   metal, metal_l, stock_m1=blue, stock_m2=black)

    # Paredes ardósia/cinzento-escuro (vão de porta central x=0)
    wall_front("wall_ext_front", W, 0.30, H, base_z, wall, hd - 0.15, 2.46, 2.60, 0.0)
    box("wall_ext_back", (W, 0.30, H), (0, -(hd - 0.15), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.30, D - 0.60, H), (-(hw - 0.15), 0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.30, D - 0.60, H), (hw - 0.15, 0, base_z + H * 0.5), wall)

    # Aletas verticais modernas nos cantos frontais + frisos metálicos
    fv, ff = [], []
    for sx in (-1.0, 1.0):
        for off in (0.0, 0.28, 0.56):
            _append_box(fv, ff, sx * (hw - 0.08 - off), hd + 0.09, base_z + H * 0.5,
                        0.09, 0.18, H, skip_face="-Y")
        for off in (0.12, 0.42):
            _append_box(fv, ff, sx * (hw + 0.06), hd - 0.10 - off, base_z + H * 0.5,
                        0.12, 0.09, H, skip_face="-X" if sx > 0 else "+X")
        # Embasamento metálico sob montras
        _append_box(fv, ff, sx * 3.58, hd + 0.03, base_z + 0.26, 3.74, 0.08, 0.52, skip_face="-Y")
    make_mesh("wall_ext_facade_fins", fv, ff, mat_ref=metal)

    # Porta deslizante dupla central (x=0) + montras amplas com caixilhos metálicos
    double_glass_door("wall_ext_door", 0.0, hd, base_z, 2.40, 2.52, +1.0,
                      glass_lit, metal, chrome, kick_h=0.28, transom_h=0.34)
    box("wall_ext_door_sensor", (0.68, 0.10, 0.09), (0.0, hd + 0.08, base_z + 2.60), black)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        storefront_bay(f"wall_ext_storefront_{tag}", sx * 3.58, hd, base_z + 1.56,
                       3.58, 1.98, +1.0, glass, metal, mullions=2, transom_h=0.34)

    # Caixas de grade / estore metálico enrolado por cima das montras e porta
    sv, sf = [], []
    for sx in (-3.58, 3.58):
        _append_box(sv, sf, sx, hd + 0.14, base_z + 2.74, 3.84, 0.28, 0.30, skip_face="-Y")
    _append_box(sv, sf, 0.0, hd + 0.14, base_z + 2.74, 2.64, 0.28, 0.30, skip_face="-Y")
    make_mesh("wall_ext_shutter_boxes", sv, sf, mat_ref=metal_l)

    # Faixa luminosa azul com friso branco sobre a fachada (montada na parede abaixo de top_z!)
    sz = base_z + 3.36
    box("wall_ext_sign_band", (10.50, 0.24, 0.78), (0.0, hd + 0.11, sz), blue)
    box("wall_ext_sign_trim_top", (10.60, 0.28, 0.08), (0.0, hd + 0.12, sz + 0.42), white)
    box("wall_ext_sign_trim_bot", (10.60, 0.28, 0.08), (0.0, hd + 0.12, sz - 0.42), white)
    wall_quad("wall_ext_sign_stripe_l", -3.00, hd + 0.24, sz, 3.20, 0.14, "X", +1.0, white)
    wall_quad("wall_ext_sign_stripe_r", 3.00, hd + 0.24, sz, 3.20, 0.14, "X", +1.0, white)
    wall_quad("wall_ext_sign_logo_dot", 0.0, hd + 0.24, sz, 0.65, 0.32, "X", +1.0, amber)

    # Câmara CCTV no canto frontal direito
    cctv_camera("wall_ext_cctv_r", 5.20, hd + 0.02, base_z + 2.86, metal, white, black, rot_z=math.radians(22.0))

    # Traseira: porta dupla de carga + grelhas de ventilação laterais
    framed_door("wall_ext_cargo_door", 2.25, -hd, base_z, 2.36, 2.38, -1.0, metal_l, metal, double_split=True)
    rbox("wall_ext_cargo_hood", (2.80, 0.56, 0.08), (2.25, -(hd + 0.28), base_z + 2.60),
         metal, rot=(math.radians(14.0), 0.0, 0.0))
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"wall_ext_side_vent_{tag}", (0.08, 1.45, 0.72), (sx * (hw + 0.03), -2.20, base_z + 2.45), metal_l)

    # Telhado com platibanda + remate (tudo prefixado com roof*)
    par_z, cop_top = parapet_roof(
        "roof_electronics_shop", 12.36, 10.36, top_z, slab_t=0.26, par_h=0.44, par_t=0.22,
        roof_m=roof, par_m=wall, cop_m=metal_l,
    )

    # 2 condensadores AC detalhados com ventiladores e tubagens (rooftop_*)
    rooftop_hvac("rooftop_ac_l", -3.45, -1.85, par_z, 1.62, 1.18, 0.78,
                 conc, metal, duct_dir=(1.0, 0.0), duct_len=1.35)
    rooftop_hvac("rooftop_ac_r", 3.45, -1.85, par_z, 1.62, 1.18, 0.78,
                 conc, metal, duct_dir=(-1.0, 0.0), duct_len=1.35)

    # Antena parabólica inclinada em tripé (rooftop_dish_*)
    dx, dy = 0.25, -2.55
    box("rooftop_dish_pad", (1.20, 1.20, 0.14), (dx, dy, par_z + 0.07), conc)
    for i in range(3):
        ang = i * (2.0 * math.pi / 3.0) + 0.35
        lx = dx + 0.34 * math.cos(ang)
        ly = dy + 0.34 * math.sin(ang)
        rbox(f"rooftop_dish_leg_{i}", (0.06, 0.06, 0.92),
             (lx, ly, par_z + 0.48), metal,
             rot=(0.30 * math.sin(ang), -0.30 * math.cos(ang), 0.0))
    cyl("rooftop_dish_post", 0.06, 0.96, (dx, dy, par_z + 0.62), metal, verts=6)
    # Antena parabólica inclinada apontando limpo para (+Y, +Z) a 48°
    tilt_d = math.radians(-48.0)
    dish_c = (dx, dy + 0.06, par_z + 1.22)
    ny_d, nz_d = -math.sin(tilt_d), math.cos(tilt_d)  # direção +Z local após rot_x(tilt_d)
    cone("rooftop_dish_bowl", 0.16, 0.88, 0.28, dish_c,
         white, verts=10, rot=(tilt_d, 0.0, 0.0))
    rbox("rooftop_dish_arm", (0.045, 0.045, 0.68),
         (dish_c[0], dish_c[1] + ny_d * 0.34, dish_c[2] + nz_d * 0.34),
         chrome, rot=(tilt_d, 0.0, 0.0))
    rbox("rooftop_dish_lnb", (0.14, 0.14, 0.16),
         (dish_c[0], dish_c[1] + ny_d * 0.68, dish_c[2] + nz_d * 0.68),
         metal, rot=(tilt_d, 0.0, 0.0))

    # Mastro / antena de telecomunicações (rooftop_mast_*)
    mx, my = -4.25, 2.55
    box("rooftop_mast_base", (0.72, 0.72, 0.20), (mx, my, par_z + 0.10), conc)
    cyl("rooftop_mast_pole", 0.065, 2.65, (mx, my, par_z + 0.20 + 1.325), metal_l, verts=6)
    for tz, span in ((1.85, 1.10), (2.30, 0.82), (2.68, 0.56)):
        box(f"rooftop_mast_cross_{tz:.2f}", (span, 0.05, 0.05), (mx, my, par_z + tz), chrome)
    for sx in (-0.22, 0.22):
        box(f"rooftop_mast_panel_{sx:.2f}", (0.14, 0.08, 0.64), (mx + sx, my + 0.14, par_z + 1.55), white)
    box("rooftop_mast_tip", (0.10, 0.10, 0.14), (mx, my, par_z + 2.90), amber)

    interior_shelf("interior_audio", 3.2, -4.25, base_z + 0.04, 3.6, 0.58, 2, metal, metal_l, black, blue)

    export_glb("electronics_shop")


# ---------------------------------------------------------------------------
def gun_shop():
    reset_scene()
    wall = mat("concrete_dark", "concrete_dark")
    conc = mat("concrete", "concrete")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.22)
    metal = mat("metal_dark", "metal_dark", rough=0.45, metal=0.65)
    metal_l = mat("metal", "metal", rough=0.5, metal=0.6)
    black = mat("black", "black_matte")
    accent = mat("accent", "yellow_faded")
    door_m = mat("door", "metal_rust", rough=0.65, metal=0.4)
    wood_d = mat("wood_dark", "wood_dark")
    amber = mat("amber", "amber", rough=0.35)
    chrome = mat("chrome", "chrome_worn", rough=0.35, metal=0.8)

    W, D, H = 10.0, 8.0, 3.45
    base_z = 0.22
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Laje + interior fortificado para cutaway (balcão + expositores de parede + cofre)
    box("slab", (10.40, 8.40, base_z), (0, 0, base_z * 0.5), conc)
    box("floor_gun", (W - 0.36, D - 0.36, 0.04), (0, 0, base_z + 0.02), wall)
    box("interior_gun_counter", (4.20, 0.78, 1.00), (0.0, -0.55, base_z + 0.50), wood_d)
    box("interior_gun_counter_top", (4.30, 0.84, 0.08), (0.0, -0.55, base_z + 1.04), glass)
    # Expositores de parede (traseira e lateral esquerda)
    box("interior_gun_rack_back", (4.80, 0.16, 1.75), (-0.80, -(hd - 0.42), base_z + 1.15), wood_d)
    rv, rf = [], []
    for rz in (0.75, 1.25, 1.75):
        _append_box(rv, rf, -0.80, -(hd - 0.54), base_z + rz, 4.40, 0.08, 0.06, skip_face="-Y")
    make_mesh("interior_gun_rack_rails", rv, rf, mat_ref=metal)
    box("interior_gun_rack_side", (0.16, 3.20, 1.65), (-(hw - 0.42), -0.60, base_z + 1.15), wood_d)
    box("interior_gun_safe", (1.10, 0.88, 1.68), (3.45, -(hd - 0.86), base_z + 0.84), metal)

    # Paredes de betão escuro espesso (vão central x=0)
    wall_front("wall_ext_front", W, 0.34, H, base_z, wall, hd - 0.17, 1.34, 2.26, 0.0)
    box("wall_ext_back", (W, 0.34, H), (0, -(hd - 0.17), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.34, D - 0.68, H), (-(hw - 0.17), 0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.34, D - 0.68, H), (hw - 0.17, 0, base_z + H * 0.5), wall)

    # Pilastras grossas em betão + reforços metálicos laterais
    pv, pf = [], []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _append_box(pv, pf, sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5,
                        0.42, 0.42, H, skip_face="-Z")
        _append_box(pv, pf, sx * 1.18, hd + 0.02, base_z + H * 0.5,
                    0.34, 0.14, H, skip_face="-Y")
    make_mesh("wall_ext_fort_pilasters", pv, pf, mat_ref=conc)

    # Reforços metálicos laterais nos cantos e paredes
    av, af = [], []
    for sx in (-1.0, 1.0):
        for z_b in (base_z + 0.75, base_z + 2.55):
            _append_box(av, af, sx * (hw + 0.04), 0.0, z_b, 0.08, D - 0.70, 0.16,
                        skip_face="-X" if sx > 0 else "+X")
        for sy in (-1.0, 1.0):
            for z_b in (base_z + 0.85, base_z + 2.60):
                _append_box(av, af, sx * (hw + 0.06), sy * (hd - 0.12), z_b,
                            0.18, 0.36, 0.24)
    make_mesh("wall_ext_side_armor", av, af, mat_ref=metal)

    # Porta metálica blindada central (x=0) com barras de reforço e teclado/fechadura
    framed_door("wall_ext_door", 0.0, hd, base_z, 1.22, 2.20, +1.0, door_m, metal, chrome, bars=2)
    box("wall_ext_door_peep", (0.28, 0.06, 0.12), (0, hd + 0.07, base_z + 1.86), metal)
    box("wall_ext_door_keypad", (0.18, 0.08, 0.28), (0.84, hd + 0.05, base_z + 1.32), metal)
    wall_quad("wall_ext_door_keypad_led", 0.84, hd + 0.096, base_z + 1.39, 0.09, 0.06, "X", +1.0, amber)

    # Janelas laterais pequenas com peitoril grosso + grades verticais e barra horizontal de aço
    gv, gf = [], []
    for sx in (-3.05, 3.05):
        detailed_window(f"wall_ext_win_{sx:.1f}", sx, hd, base_z + 1.72, 1.62, 0.92, "X", +1.0,
                        glass, metal, sill_m=conc, lintel_m=conc, muntins="v")
        for i in range(5):
            bx = sx - 0.64 + i * 0.32
            _append_box(gv, gf, bx, hd + 0.105, base_z + 1.72, 0.048, 0.048, 1.04, skip_face="-Y")
        _append_box(gv, gf, sx, hd + 0.115, base_z + 1.72, 1.70, 0.055, 0.055, skip_face="-Y")
    make_mesh("wall_ext_window_bars", gv, gf, mat_ref=metal)

    # Pilaretes anti-intrusão em betão frente à fachada (deixam entrada x=0 livre!)
    for bx in (-3.85, -1.85, 1.85, 3.85):
        cyl(f"bollard_{bx:.2f}", 0.16, 0.88, (bx, hd + 0.44, 0.44), conc, verts=8)
        ring_band(f"bollard_band_{bx:.2f}", 0.166, 0.14, (bx, hd + 0.44, 0.72), accent, verts=8)

    # Foco exterior sobre a porta + câmara CCTV no canto frontal direito
    box("wall_ext_flood_bracket", (0.14, 0.24, 0.10), (0.0, hd + 0.12, base_z + 2.86), metal)
    rbox("wall_ext_flood_housing", (0.44, 0.20, 0.22), (0.0, hd + 0.24, base_z + 2.78),
         metal, rot=(-math.radians(28.0), 0.0, 0.0))
    rbox("wall_ext_flood_lens", (0.36, 0.05, 0.15), (0.0, hd + 0.31, base_z + 2.73),
         amber, rot=(-math.radians(28.0), 0.0, 0.0))
    cctv_camera("wall_ext_cctv_r", 4.18, hd + 0.02, base_z + 2.92, metal, metal_l, black, rot_z=math.radians(24.0))

    # Porta traseira blindada + pequena fresta gradeada
    framed_door("wall_ext_back_door", 0.0, -hd, base_z, 1.14, 2.12, -1.0, door_m, metal, chrome, bars=1)
    detailed_window("wall_ext_win_back", -2.95, -hd, base_z + 2.38, 1.20, 0.46, "X", -1.0,
                    glass, metal, sill_m=conc, lintel_m=conc, muntins=None)

    # Telhado com platibanda espessa + letreiro preto/amarelo com alvo + AC/exaustor (tudo roof*)
    par_z, cop_top = parapet_roof(
        "roof_gun_shop", 10.36, 8.36, top_z, slab_t=0.26, par_h=0.52, par_t=0.30,
        roof_m=roof, par_m=wall, cop_m=conc,
    )
    # Letreiro preto com moldura/faixas amarelas e símbolo geométrico de alvo/mira (roof_gun_shop_sign*)
    sy = hd + 0.14
    sz = par_z + 0.62
    box("roof_gun_shop_sign_frame", (5.10, 0.24, 1.04), (0.0, sy, sz), metal)
    box("roof_gun_shop_sign_board", (4.86, 0.30, 0.88), (0.0, sy, sz), black)
    wall_quad("roof_gun_shop_sign_st1", 0.32, sy + 0.16, sz + 0.24, 3.30, 0.14, "X", +1.0, accent)
    wall_quad("roof_gun_shop_sign_st2", 0.32, sy + 0.16, sz - 0.22, 3.30, 0.10, "X", +1.0, accent)
    wall_quad("roof_gun_shop_sign_bar", 0.32, sy + 0.16, sz + 0.01, 2.70, 0.14, "X", +1.0, conc)
    # Símbolo geométrico de alvo / mira à esquerda do letreiro
    tx = -1.78
    cyl("roof_gun_shop_target_ring", 0.30, 0.05, (tx, sy + 0.16, sz),
        accent, verts=8, rot=(math.pi * 0.5, 0.0, 0.0))
    cyl("roof_gun_shop_target_in", 0.21, 0.06, (tx, sy + 0.165, sz),
        black, verts=8, rot=(math.pi * 0.5, 0.0, 0.0))
    box("roof_gun_shop_target_h", (0.72, 0.05, 0.055), (tx, sy + 0.18, sz), accent)
    box("roof_gun_shop_target_v", (0.055, 0.05, 0.72), (tx, sy + 0.18, sz), accent)

    # Unidade AC e exaustor no telhado (rooftop_*)
    rooftop_hvac("rooftop_ac", 2.55, -1.65, par_z, 1.38, 1.02, 0.66, conc, metal)
    box("rooftop_exhaust_base", (0.76, 0.76, 0.44), (-2.75, -1.95, par_z + 0.22), metal_l)
    tbox("rooftop_exhaust_hood", (0.84, 0.84), (0.58, 0.58), 0.34,
         (-2.75, -1.95, par_z + 0.44), metal)

    interior_shelf("interior_ammo", 3.3, 1.7, base_z + 0.04, 2, 0.6, 1.45, metal, wood_d, wood_d, metal)

    export_glb("gun_shop")


# ---------------------------------------------------------------------------
def hospital_block():
    reset_scene()
    wall = mat("concrete", "concrete")
    wall_l = mat("white", "white_off")
    conc_d = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.22)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.22)
    metal = mat("metal_dark", "metal_dark", rough=0.45, metal=0.6)
    metal_l = mat("metal", "metal", rough=0.5, metal=0.55)
    chrome = mat("chrome", "chrome_worn", rough=0.35, metal=0.8)
    red = mat("red_cross", "red_cross")
    yellow = mat("yellow", "yellow_faded")
    amber = mat("amber", "amber", rough=0.35)
    wood_d = mat("wood_dark", "wood_dark")

    W, D, FH, NF = 20.0, 15.0, 3.0, 4
    H = FH * NF - 0.4  # 11.6 m
    base_z = 0.22
    top_z = base_z + H  # 11.82 m
    hw, hd = W * 0.5, D * 0.5

    # Laje + piso térreo com balcão de receção visível no cutaway
    box("slab", (20.60, 15.60, base_z), (0, 0, base_z * 0.5), conc_d)
    box("floor_hospital", (W - 0.44, D - 0.44, 0.04), (0, 0, base_z + 0.02), wall_l)
    box("floor_er_lane", (2.40, 8.60, 0.016), (0.0, 2.20, base_z + 0.048), red)
    # Balcão de receção + bancos de espera no piso térreo
    box("interior_reception_base", (5.40, 0.90, 1.02), (-1.20, -2.20, base_z + 0.51), wall)
    box("interior_reception_top", (5.56, 1.02, 0.09), (-1.20, -2.20, base_z + 1.06), wall_l)
    wall_quad("interior_reception_band", -1.20, -1.73, base_z + 0.56, 5.40, 0.24, "X", +1.0, red)
    wb_v, wb_f = [], []
    for sx in (-6.00, 4.60):
        _append_box(wb_v, wb_f, sx, -4.60, base_z + 0.24, 2.60, 0.58, 0.48, skip_face="-Z")
    make_mesh("interior_wait_benches", wb_v, wb_f, mat_ref=wood_d)

    # Paredes institucionais 4 pisos (vão ER centrado em x=0, frente +Y)
    wall_front("wall_ext_front", W, 0.36, H, base_z, wall, hd - 0.18, 3.10, 2.66, 0.0)
    box("wall_ext_back", (W, 0.36, H), (0, -(hd - 0.18), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.36, D - 0.72, H), (-(hw - 0.18), 0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.36, D - 0.72, H), (hw - 0.18, 0, base_z + H * 0.5), wall)

    # Soco, pilastras verticais entre vãos e faixas horizontais de piso (malha unificada!)
    sv, sf = [], []
    # Soco perimetral
    _append_box(sv, sf, 0.0, -(hd + 0.03), base_z + 0.35, W + 0.16, 0.08, 0.70, skip_face=("+Y", "-Z"))
    for sx in (-1.0, 1.0):
        _append_box(sv, sf, sx * 6.05, hd + 0.03, base_z + 0.35, 7.90, 0.08, 0.70, skip_face=("-Y", "-Z"))
        _append_box(sv, sf, sx * (hw + 0.03), 0.0, base_z + 0.35, 0.08, D + 0.16, 0.70,
                    skip_face=("-X" if sx > 0 else "+X", "-Z"))
    # Pilastras de canto unificadas + pilastras intermédias
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _append_box(sv, sf, sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5,
                        0.42, 0.42, H, skip_face="-Z")
    for px in (-6.20, -2.55, 2.55, 6.20):
        _append_box(sv, sf, px, hd + 0.05, base_z + H * 0.5, 0.34, 0.14, H, skip_face=("-Y", "-Z"))
        _append_box(sv, sf, px, -(hd + 0.05), base_z + H * 0.5, 0.34, 0.14, H, skip_face=("+Y", "-Z"))
    for py in (-2.45, 2.45):
        _append_box(sv, sf, -(hw + 0.05), py, base_z + H * 0.5, 0.14, 0.34, H, skip_face=("+X", "-Z"))
        _append_box(sv, sf, hw + 0.05, py, base_z + H * 0.5, 0.14, 0.34, H, skip_face=("-X", "-Z"))
    # Faixas horizontais de piso (4 níveis)
    for fz in (base_z + 2.98, base_z + 5.98, base_z + 8.98, top_z - 0.14):
        _append_box(sv, sf, 0.0, hd + 0.07, fz, W + 0.28, 0.16, 0.22, skip_face=("-Y", "-Z"))
        _append_box(sv, sf, 0.0, -(hd + 0.07), fz, W + 0.28, 0.16, 0.22, skip_face=("+Y", "-Z"))
        _append_box(sv, sf, -(hw + 0.07), 0.0, fz, 0.16, D + 0.28, 0.22, skip_face=("+X", "-Z"))
        _append_box(sv, sf, hw + 0.07, 0.0, fz, 0.16, D + 0.28, 0.22, skip_face=("-X", "-Z"))
    make_mesh("wall_ext_facade_structure", sv, sf, mat_ref=conc_d)

    # 4 pisos de janelas emolduradas com peitoris (alternando glass e glass_lit para atmosfera)
    gd_v, gd_f = [], []
    gl_v, gl_f = [], []
    wf_v, wf_f = [], []
    ws_v, ws_f = [], []
    lit_pattern = {(0, 1), (1, 0), (1, 3), (2, 1), (2, 2), (3, 0), (3, 2)}

    def add_hosp_win(x, y, z, w, h, along, side, is_lit):
        back_f = ("-Y" if side > 0 else "+Y") if along == "X" else ("-X" if side > 0 else "+X")
        gv, gf = (gl_v, gl_f) if is_lit else (gd_v, gd_f)
        # Moldura envolvente (1 quad atrás do vidro) + vidro + divisória central + peitoril 3D
        if along == "X":
            _append_quad(wf_v, wf_f, x, y + side * 0.016, z, w + 0.16, h + 0.16, "X", side)
            _append_quad(gv, gf, x, y + side * 0.025, z, w, h, "X", side)
            _append_quad(wf_v, wf_f, x, y + side * 0.034, z, 0.055, h, "X", side)
            _append_box(ws_v, ws_f, x, y + side * 0.06, z - h * 0.5 - 0.05,
                        w + 0.22, 0.12, 0.10, skip_face=(back_f, "-Z"))
        else:
            _append_quad(wf_v, wf_f, x + side * 0.016, y, z, w + 0.16, h + 0.16, "Y", side)
            _append_quad(gv, gf, x + side * 0.025, y, z, w, h, "Y", side)
            _append_quad(wf_v, wf_f, x + side * 0.034, y, z, 0.055, h, "Y", side)
            _append_box(ws_v, ws_f, x + side * 0.06, y, z - h * 0.5 - 0.05,
                        0.12, w + 0.22, 0.10, skip_face=(back_f, "-Z"))

    for fl in range(NF):
        z = base_z + fl * FH + 1.62
        for idx, x in enumerate((-8.05, -4.38, 4.38, 8.05)):
            if fl and idx == 2:
                continue
            add_hosp_win(x, hd, z, 1.85, 1.24, "X", +1.0, (fl, idx) in lit_pattern)
        for idx, x in enumerate((-7.00, 0.0, 7.00)):
            add_hosp_win(x, -hd, z, 2.10, 1.24, "X", -1.0, ((fl + 1) % 4, idx) in lit_pattern)
        if fl == 1:
            add_hosp_win(0.0, hd, z, 2.10, 1.24, "X", +1.0, True)
        # Laterais: +X tem 2 vãos amplos + centro nos pisos superiores; -X deixa o vão traseiro para a escada
        for j, y in enumerate((-4.90, 4.90)):
            add_hosp_win(hw, y, z, 2.15, 1.24, "Y", +1.0, (fl, j) in lit_pattern)
        if fl >= 1:
            add_hosp_win(hw, 0.0, z, 2.15, 1.24, "Y", +1.0, fl == 2)
        for j, y in enumerate((0.0, 4.90)):
            add_hosp_win(-hw, y, z, 1.85, 1.24, "Y", -1.0, (fl, (j + 1) % 4) in lit_pattern)

    make_mesh("wall_ext_windows_glass", gd_v, gd_f, mat_ref=glass)
    make_mesh("wall_ext_windows_glass_lit", gl_v, gl_f, mat_ref=glass_lit)
    make_mesh("wall_ext_windows_frames", wf_v, wf_f, mat_ref=metal)
    make_mesh("wall_ext_windows_sills", ws_v, ws_f, mat_ref=wall_l)

    # Portas automáticas duplas de urgências (x=0) + porta traseira de serviço
    double_glass_door("wall_ext_er_doors", 0.0, hd, base_z, 2.96, 2.56, +1.0,
                      glass_lit, metal, chrome, kick_h=0.30, transom_h=0.38)
    framed_door("wall_ext_back_er_door", 0.0, -hd, base_z, 2.24, 2.30, -1.0, metal_l, metal, double_split=True)
    rbox("wall_ext_back_er_hood", (2.80, 0.65, 0.10), (0.0, -(hd + 0.34), base_z + 2.52),
         conc_d, rot=(math.radians(10.0), 0.0, 0.0))

    # Grande PÓRTICO DE URGÊNCIAS / AMBULÂNCIAS (x=0, apoiado em pilares até z=0!)
    box("er_pad", (7.40, 2.15, base_z), (0.0, hd + 1.075, base_z * 0.5), conc_d)
    box("er_step", (3.60, 0.30, 0.11), (0.0, hd + 2.15, 0.055), wall)
    # Rampa lateral de macas/ambulâncias no lado esquerdo do pórtico
    profile_y("er_ramp", [(-3.70, 0.0), (-3.70, base_z), (-5.10, 0.0)],
              1.35, y_center=hd + 1.35, mat_ref=wall)
    # Pala cantilevered espessa com faixa vermelha de emergência e luzes sob a pala
    box("roof_er_canopy", (7.60, 2.35, 0.50), (0.0, hd + 1.175, 3.25), wall_l)
    box("roof_er_canopy_band", (7.70, 2.42, 0.22), (0.0, hd + 1.19, 3.25), red)
    lv_c, lf_c = [], []
    for lx in (-1.65, 1.65):
        _append_box(lv_c, lf_c, lx, hd + 1.20, 2.97, 1.50, 0.48, 0.05, skip_face="+Z")
    make_mesh("roof_er_canopy_lights", lv_c, lf_c, mat_ref=wall_l)
    # Pilares com bases de proteção + pilaretes vermelhos
    pb_v, pb_f = [], []
    pp_v, pp_f = [], []
    for sx in (-3.15, 3.15):
        _append_box(pb_v, pb_f, sx, hd + 1.98, base_z + 0.26, 0.62, 0.62, 0.52, skip_face="-Z")
        _append_box(pp_v, pp_f, sx, hd + 1.98, base_z + 0.52 + 1.24, 0.38, 0.38, 2.48, skip_face=("-Z", "+Z"))
        cyl(f"er_bollard_{sx:.2f}", 0.10, 0.82, (sx, hd + 2.35, 0.41), red, verts=6)
    make_mesh("wall_ext_er_pillar_bases", pb_v, pb_f, mat_ref=conc_d)
    make_mesh("wall_ext_er_pillars", pp_v, pp_f, mat_ref=wall_l)
    # Cruz vermelha mais pequena sobre a pala de urgências (sem z-fighting)
    box("wall_ext_er_cross_back", (1.16, 0.14, 1.16), (0.0, hd + 2.34, 3.55), wall_l)
    cross_3d("wall_ext_er_cross", 0.0, hd + 2.43, 3.55, 0.78, 0.24, 0.08, +1.0, red)

    # CRUZ VERMELHA PROEMINENTE na fachada superior (montada na parede abaixo de top_z!)
    box("wall_ext_main_cross_frame", (3.86, 0.16, 3.86), (0.0, hd + 0.06, 9.15), conc_d)
    box("wall_ext_main_cross_back", (3.62, 0.20, 3.62), (0.0, hd + 0.09, 9.15), wall_l)
    cross_3d("wall_ext_main_cross", 0.0, hd + 0.22, 9.15, 2.48, 0.76, 0.16, +1.0, red)

    # TELHADO HOSPITALAR (TODOS os objetos começam por roof* / rooftop_*)
    par_z, cop_top = parapet_roof(
        "roof_hospital_block", 20.56, 15.56, top_z, slab_t=0.34, par_h=0.58, par_t=0.28,
        roof_m=roof, par_m=wall, cop_m=conc_d,
    )

    # Casa de escadas / elevadores (roof_stairwell*)
    sx, sy = -5.80, -3.35
    box("roof_stairwell", (4.30, 3.30, 2.50), (sx, sy, par_z + 1.25), wall)
    box("roof_stairwell_cap", (4.54, 3.54, 0.18), (sx, sy, par_z + 2.59), conc_d)
    box("roof_stairwell_door", (1.10, 0.08, 2.10), (sx + 1.05, sy + 1.67, par_z + 1.05), metal)
    box("roof_stairwell_vent", (0.08, 1.50, 0.72), (sx + 2.17, sy, par_z + 1.65), metal)

    # Heliporto marcado com anel geométrico e "H" (roof_helipad*)
    hx, hy = 3.55, 0.35
    box("roof_helipad_pad", (6.90, 6.90, 0.18), (hx, hy, par_z + 0.09), conc_d)
    hz = par_z + 0.20
    # Anel circular (12 segmentos) em amarelo desbotado
    rv, rf = [], []
    segs = 12
    r_in, r_out = 2.48, 2.88
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        b = len(rv)
        rv.extend([
            (hx + r_in * math.cos(a0), hy + r_in * math.sin(a0), hz),
            (hx + r_out * math.cos(a0), hy + r_out * math.sin(a0), hz),
            (hx + r_out * math.cos(a1), hy + r_out * math.sin(a1), hz),
            (hx + r_in * math.cos(a1), hy + r_in * math.sin(a1), hz),
        ])
        rf.append((b, b + 1, b + 2, b + 3))
    make_mesh("roof_helipad_ring", rv, rf, mat_ref=yellow)
    # "H" geométrico centrado no heliporto
    hv, hf = [], []
    _append_box(hv, hf, hx - 0.92, hy, hz + 0.015, 0.44, 2.80, 0.04, skip_face="-Z")
    _append_box(hv, hf, hx + 0.92, hy, hz + 0.015, 0.44, 2.80, 0.04, skip_face="-Z")
    _append_box(hv, hf, hx, hy, hz + 0.015, 1.48, 0.44, 0.04, skip_face="-Z")
    make_mesh("roof_helipad_h", hv, hf, mat_ref=wall_l)
    # 4 luzes balizadoras de canto no heliporto
    lv, lf = [], []
    for ox in (-3.25, 3.25):
        for oy in (-3.25, 3.25):
            _append_box(lv, lf, hx + ox, hy + oy, par_z + 0.28, 0.22, 0.22, 0.20, skip_face="-Z")
    make_mesh("roof_helipad_lights", lv, lf, mat_ref=amber)

    # Bateria de unidades HVAC no telhado (rooftop_hvac_*)
    rooftop_hvac("rooftop_hvac_a", -5.50, 3.15, par_z, 2.80, 1.55, 0.95,
                 metal_l, metal, duct_dir=(1.0, 0.0), duct_len=1.50, twin_fans=True)
    rooftop_hvac("rooftop_hvac_b", -5.50, 0.85, par_z, 2.20, 1.30, 0.85,
                 metal_l, metal, twin_fans=False)

    # Mastro de comunicações sobre a casa das escadas (rooftop_mast_*)
    mx, my = sx - 1.25, sy - 0.85
    mz = par_z + 2.68
    cyl("rooftop_mast", 0.08, 3.00, (mx, my, mz + 1.50), metal_l, verts=6)
    box("rooftop_mast_arm1", (1.20, 0.06, 0.06), (mx, my, mz + 2.15), chrome)
    box("rooftop_mast_arm2", (0.80, 0.06, 0.06), (mx, my, mz + 2.62), chrome)
    box("rooftop_mast_beacon", (0.18, 0.18, 0.22), (mx, my, mz + 3.08), red)

    # Dois lanços por piso na ala direita do pórtico, com patamar intermédio.
    for fl in range(NF - 1):
        z = fl * FH
        stair_flight(5.5, 9.1, z, 2.4, 1.5, 0.9, 8, metal_l, red)
        stair_flight(7.9, 8.15, z + 1.5, -2.4, 1.5, 0.9, 8, metal_l, red)
        landing(8.45, 8.62, z + 1.5, 1.1, 1.9, metal, red, base=z - FH + 1.5 + 0.94 if fl else 0)
        landing(4.95, 8.62, z + FH, 1.1, 1.9, metal, red, side_x=-1, base=z + 0.94 if fl else 0)
        framed_door("wall_ext_fire_exit", 4.95, hd, z + FH, 1, 2.1, 1, red, metal, chrome)
    for x in (-6.5, 5.6):
        for y in (0, 2, 4):
            bench(x, y, base_z + 0.04, red, metal)
        interior_shelf("interior_files", x, -6.5, 0.26, 3.6, 0.65, 2, metal, wall, red, wall_l)
    for x in (-2.8, 0.4):
        box("interior_terminal", (0.72, 0.18, 0.48), (x, -2.2, 1.56), metal)

    export_glb("hospital_block")


# ---------------------------------------------------------------------------
def factory_warehouse():
    reset_scene()
    wall = mat("concrete", "concrete")
    conc_d = mat("concrete_dark", "concrete_dark")
    metal = mat("metal", "metal", rough=0.5, metal=0.6)
    metal_d = mat("metal_dark", "metal_dark", rough=0.45, metal=0.65)
    rust = mat("metal_rust", "metal_rust", rough=0.72, metal=0.35)
    rust_d = mat("rust_dark", "rust_dark", rough=0.75, metal=0.35)
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.28)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.28)
    yellow = mat("yellow", "yellow_faded")
    amber = mat("amber", "amber", rough=0.35)
    black = mat("black", "black_matte")
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")

    W, D, H = 20.0, 30.0, 8.0
    base_z = 0.24
    top_z = base_z + H  # 8.24 m
    hw, hd = W * 0.5, D * 0.5

    # Laje + piso interior industrial + pilares + 2 pilhas simples de caixotes/paletes (cutaway)
    box("slab", (20.60, 30.60, base_z), (0, 0, base_z * 0.5), conc_d)
    box("floor_factory", (W - 0.50, D - 0.50, 0.04), (0, 0, base_z + 0.02), conc_d)
    # 6 pilares metálicos interiores
    ic_v, ic_f = [], []
    for ix in (-5.60, 5.60):
        for iy in (-8.50, 0.0, 8.50):
            _append_box(ic_v, ic_f, ix, iy, base_z + 3.85, 0.44, 0.44, 7.70, skip_face="-Z")
    make_mesh("interior_columns", ic_v, ic_f, mat_ref=metal_d)
    # 2 pilhas simples de paletes e caixotes (visíveis no cutaway)
    pv, pf = [], []
    cv, cf = [], []
    for px, py in ((-6.60, -9.80), (6.40, 5.40)):
        _append_box(pv, pf, px, py, base_z + 0.12, 2.80, 2.40, 0.16, skip_face="-Z")
        _append_box(cv, cf, px - 0.65, py - 0.45, base_z + 0.72, 1.15, 1.10, 1.04, skip_face="-Z")
        _append_box(cv, cf, px + 0.65, py - 0.40, base_z + 0.68, 1.10, 1.05, 0.96, skip_face="-Z")
        _append_box(cv, cf, px - 0.15, py + 0.55, base_z + 0.70, 1.25, 0.95, 1.00, skip_face="-Z")
        _append_box(cv, cf, px - 0.20, py - 0.35, base_z + 1.66, 1.05, 1.00, 0.88, skip_face="-Z")
    make_mesh("interior_pallets", pv, pf, mat_ref=wood_d)
    make_mesh("interior_crates", cv, cf, mat_ref=wood)

    # Paredes principais (vão central do portão x=0, frente +Y)
    wall_front("wall_ext_front", W, 0.40, H, base_z, wall, hd - 0.20, 6.00, 5.50, 0.0)
    box("wall_ext_back", (W, 0.40, H), (0, -(hd - 0.20), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.40, D - 0.80, H), (-(hw - 0.20), 0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.40, D - 0.80, H), (hw - 0.20, 0, base_z + H * 0.5), wall)

    # Base em betão escuro (embasamento industrial) + nervuras horizontais
    dv, df = [], []
    dado_h = 2.10
    _append_box(dv, df, 0.0, -(hd + 0.04), base_z + dado_h * 0.5, W + 0.16, 0.10, dado_h, skip_face="+Y")
    for sx in (-1.0, 1.0):
        _append_box(dv, df, sx * 6.50, hd + 0.04, base_z + dado_h * 0.5, 7.00, 0.10, dado_h, skip_face="-Y")
        _append_box(dv, df, sx * (hw + 0.04), 0.0, base_z + dado_h * 0.5, 0.10, D + 0.16, dado_h,
                    skip_face="-X" if sx > 0 else "+X")
    make_mesh("wall_ext_industrial_base", dv, df, mat_ref=conc_d)

    # Pilares metálicos exteriores (contrafuertes / vigas I) rítmicos ao longo das paredes + nervuras
    bv, bf = [], []
    for py in (-12.5, -6.25, 0.0, 6.25, 12.5):
        for sx in (-1.0, 1.0):
            _append_box(bv, bf, sx * (hw + 0.16), py, base_z + H * 0.5,
                        0.32, 0.30, H, skip_face=("-X" if sx > 0 else "+X", "-Z"))
    for px in (-9.85, -3.55, 3.55, 9.85):
        _append_box(bv, bf, px, hd + 0.12, base_z + H * 0.5, 0.28, 0.26, H, skip_face=("-Y", "-Z"))
        _append_box(bv, bf, px, -(hd + 0.12), base_z + H * 0.5, 0.28, 0.26, H, skip_face=("+Y", "-Z"))
    # Faixas/nervuras metálicas horizontais
    for rz in (base_z + 4.45, top_z - 0.18):
        for sx in (-1.0, 1.0):
            _append_box(bv, bf, sx * (hw + 0.06), 0.0, rz, 0.12, D + 0.12, 0.18,
                        skip_face=("-X" if sx > 0 else "+X", "-Z"))
    make_mesh("wall_ext_exterior_buttresses", bv, bf, mat_ref=metal)

    # Cais de carga em betão + degraus laterais + faixas de segurança + para-choques
    dock_h = 0.68
    box("loading_dock", (9.60, 2.20, dock_h), (0.0, hd + 1.10, dock_h * 0.5), conc_d)
    box("dock_safety_stripe", (9.66, 0.14, 0.16), (0.0, hd + 2.18, dock_h - 0.08), yellow)
    for bx in (-2.40, 2.40):
        box(f"dock_bumper_{bx:.1f}", (0.48, 0.18, 0.42), (bx, hd + 2.26, dock_h - 0.22), black)

    # Grande portão de enrolar nervurado (x=0) + caixa superior + luzes de cais
    box("wall_ext_roller_frame_l", (0.22, 0.24, 5.55), (-3.05, hd + 0.06, base_z + 2.775), metal)
    box("wall_ext_roller_frame_r", (0.22, 0.24, 5.55), (3.05, hd + 0.06, base_z + 2.775), metal)
    box("wall_ext_roller_door", (5.92, 0.14, 5.42), (0.0, hd - 0.02, base_z + 2.71), metal_d)
    rr_v, rr_f = [], []
    for rz in (0.95, 1.65, 2.35, 3.05, 3.75, 4.45, 5.15):
        _append_box(rr_v, rr_f, 0.0, hd + 0.075, base_z + rz, 5.86, 0.07, 0.12, skip_face="-Y")
    make_mesh("wall_ext_roller_ribs", rr_v, rr_f, mat_ref=metal)
    box("wall_ext_roller_box", (6.45, 0.44, 0.54), (0.0, hd + 0.18, base_z + 5.78), metal)
    for lx in (-2.25, 2.25):
        box(f"wall_ext_dock_lamp_arm_{lx:.2f}", (0.14, 0.34, 0.12), (lx, hd + 0.24, base_z + 6.45), metal_d)
        box(f"wall_ext_dock_lamp_glow_{lx:.2f}", (0.36, 0.22, 0.12), (lx, hd + 0.38, base_z + 6.38), amber)

    # Porta secundária metálica com pala (+Y direita) + porta traseira industrial
    box("wall_ext_side_door_frame", (1.32, 0.14, 2.26), (7.10, hd + 0.03, base_z + 1.13), metal)
    box("wall_ext_side_door_leaf", (1.14, 0.10, 2.16), (7.10, hd + 0.01, base_z + 1.08), metal_d)
    rbox("wall_ext_side_door_canopy", (1.76, 0.72, 0.09), (7.10, hd + 0.36, base_z + 2.46),
         metal, rot=(-math.radians(14.0), 0.0, 0.0))
    box("wall_ext_back_cargo_door", (4.20, 0.14, 4.20), (0.0, -(hd + 0.02), base_z + 2.10), metal_d)
    box("wall_ext_back_cargo_box", (4.50, 0.32, 0.40), (0.0, -(hd + 0.12), base_z + 4.40), metal)

    # Janelas industriais altas com divisórias ao longo das laterais e fachadas
    wg_v, wg_f = [], []
    wf_v, wf_f = [], []

    def add_ind_win(x, y, z, w, h, along, side):
        back_f = ("-Y" if side > 0 else "+Y") if along == "X" else ("-X" if side > 0 else "+X")
        if along == "X":
            _append_quad(wf_v, wf_f, x, y + side * 0.018, z, w + 0.16, h + 0.16, "X", side)
            _append_quad(wg_v, wg_f, x, y + side * 0.026, z, w, h, "X", side)
            _append_box(wf_v, wf_f, x, y + side * 0.055, z - h * 0.5 - 0.05,
                        w + 0.20, 0.11, 0.10, skip_face=(back_f, "-Z"))
            for off in (-w * 0.22, w * 0.22):
                _append_quad(wf_v, wf_f, x + off, y + side * 0.036, z, 0.06, h, "X", side)
        else:
            _append_quad(wf_v, wf_f, x + side * 0.018, y, z, w + 0.16, h + 0.16, "Y", side)
            _append_quad(wg_v, wg_f, x + side * 0.026, y, z, w, h, "Y", side)
            _append_box(wf_v, wf_f, x + side * 0.055, y, z - h * 0.5 - 0.05,
                        0.11, w + 0.20, 0.10, skip_face=(back_f, "-Z"))
            for off in (-w * 0.22, w * 0.22):
                _append_quad(wf_v, wf_f, x + side * 0.036, y + off, z, 0.06, h, "Y", side)

    for py in (-9.35, -3.12, 3.12, 9.35):
        add_ind_win(-hw, py, base_z + 6.35, 4.10, 1.12, "Y", -1.0)
        add_ind_win(hw, py, base_z + 6.35, 4.10, 1.12, "Y", +1.0)
    for px in (-6.70, 6.70):
        add_ind_win(px, hd, base_z + 6.35, 3.20, 1.12, "X", +1.0)
        add_ind_win(px, -hd, base_z + 6.35, 3.20, 1.12, "X", -1.0)
    make_mesh("wall_ext_ind_windows_glass", wg_v, wg_f, mat_ref=glass)
    make_mesh("wall_ext_ind_windows_frame", wf_v, wf_f, mat_ref=metal_d)

    # TELHADO DE DUAS ÁGUAS + LANTERNIM/CLARABOIA ELEVADA + VENTILADORES ROTATIVOS (tudo roof*)
    _, z_ridge_out = gable_roof(
        "roof_factory_warehouse", W, D, top_z, peak_h=3.35,
        overhang_x=0.55, overhang_y=0.52, thick=0.22,
        roof_m=roof, gable_m=wall, trim_m=metal_d,
    )
    # Lanternim / claraboia elevada ao longo da cumeeira (roof_factory_monitor*)
    mon_w, mon_d, mon_h = 3.50, 21.60, 1.24
    mon_z0 = z_ridge_out - 0.56
    box("roof_factory_monitor_f", (mon_w, 0.22, mon_h), (0.0, mon_d * 0.5, mon_z0 + mon_h * 0.5), metal)
    box("roof_factory_monitor_b", (mon_w, 0.22, mon_h), (0.0, -mon_d * 0.5, mon_z0 + mon_h * 0.5), metal)
    box("roof_factory_monitor_body", (mon_w - 0.12, mon_d - 0.12, mon_h * 0.92),
        (0.0, 0.0, mon_z0 + mon_h * 0.46), glass_lit)
    # Divisórias verticais ao longo das janelas do lanternim
    mv, mf = [], []
    for my in (-7.2, -2.4, 2.4, 7.2):
        for sx in (-1.0, 1.0):
            _append_box(mv, mf, sx * (mon_w * 0.5 - 0.02), my, mon_z0 + mon_h * 0.5,
                        0.12, 0.14, mon_h, skip_face=("-X" if sx > 0 else "+X", "-Z"))
    make_mesh("roof_factory_monitor_ribs", mv, mf, mat_ref=metal_d)
    gable_roof(
        "roof_factory_monitor_cap", mon_w + 0.10, mon_d + 0.20, mon_z0 + mon_h - 0.04,
        peak_h=0.58, overhang_x=0.28, overhang_y=0.24, thick=0.12,
        roof_m=roof, gable_m=metal, trim_m=metal_d,
    )
    # 4 ventiladores rotativos no telhado (rooftop_vent_*)
    for vy in (-8.5, -2.8, 2.8, 8.5):
        vx = 5.40 if vy > 0 else -5.40
        vz = top_z + 3.35 * (1.0 - abs(vx) / hw) + 0.28
        cyl(f"rooftop_vent_base_{vy:.1f}", 0.36, 0.52, (vx, vy, vz + 0.22), metal, verts=6)
        cone(f"rooftop_vent_turb_{vy:.1f}", 0.52, 0.38, 0.34, (vx, vy, vz + 0.62), metal_d, verts=6)
        cone(f"rooftop_vent_cap_{vy:.1f}", 0.54, 0.08, 0.20, (vx, vy, vz + 0.88), metal, verts=6)

    # DUAS CHAMINÉS METÁLICAS ENFERRUJADAS ALTAS com anéis de reforço e condutas (-X)
    for idx, cy in enumerate((4.20, 9.80)):
        cx = -11.45
        box(f"chimney_base_{idx}", (1.56, 1.56, 0.90), (cx, cy, 0.45), conc_d)
        cyl(f"chimney_shaft_{idx}", 0.64, 11.90, (cx, cy, 0.90 + 5.95), rust, verts=8)
        for bz in (3.20, 6.80, 10.40):
            ring_band(f"chimney_ring_{idx}_{bz:.0f}", 0.71, 0.22, (cx, cy, bz), rust_d, verts=8)
        cone(f"chimney_cap_{idx}", 0.84, 0.16, 0.38, (cx, cy, 13.15), metal_d, verts=8)
        # Conduta horizontal de ligação à parede da fábrica
        box(f"chimney_flue_{idx}", (1.65, 0.66, 0.66), (-10.62, cy, 5.10), rust_d)

    # DOIS TANQUES INDUSTRIAIS EXTERIORES ligados à parede por tubagens elevadas (+X)
    for idx, ty in enumerate((-9.20, -5.60)):
        tx = 11.85
        box(f"tank_pad_{idx}", (2.70, 2.70, 0.34), (tx, ty, 0.17), conc_d)
        cyl(f"tank_body_{idx}", 1.24, 3.25, (tx, ty, 0.34 + 1.625), metal, verts=8)
        for rz in (1.15, 2.65):
            ring_band(f"tank_ring_{idx}_{rz:.1f}", 1.29, 0.14, (tx, ty, rz), metal_d, verts=8)
        cone(f"tank_dome_{idx}", 1.26, 0.32, 0.56, (tx, ty, 3.59 + 0.28), metal, verts=8)
        # Tubagem elevada do topo do tanque até à parede +X
        cyl(f"tank_riser_{idx}", 0.14, 0.95, (tx - 0.55, ty, 4.10), rust, verts=6)
        box(f"tank_pipe_{idx}", (1.55, 0.28, 0.28), (10.68, ty, 4.52), rust)
        box(f"tank_flange_{idx}", (0.14, 0.44, 0.44), (hw + 0.06, ty, 4.52), metal_d)
    # Tubo de ligação entre os dois tanques
    cyl("tank_bridge_pipe", 0.12, 3.60, (11.85, -7.40, 2.65), metal_d,
        verts=6, rot=(math.pi * 0.5, 0.0, 0.0))

    stair_flight(6.4, 16.4, 0, -1.6, dock_h, 1.28, 4, metal, yellow)
    stair_flight(-11.25, -7.2, 0, 5, 3.6, 1.2, 18, metal, yellow, along_y=True)
    landing(-11.1, -1.5, 3.6, 2.2, 1.4, metal_d, yellow, side_x=-1)
    box("wall_ext_gallery_door", (0.15, 1.18, 2.2), (-10.12, -1.5, 4.7), rust)
    box("wall_ext_gallery_lintel", (0.25, 1.35, 0.1), (-10.13, -1.5, 5.85), metal_d)
    box("wall_ext_gallery_bar", (0.08, 0.8, 0.08), (-10.23, -1.5, 4.68), yellow)
    box("interior_walkway", (1.9, 20, 0.18), (-8.8, 0, 3.51), metal)
    box("interior_guard", (0.08, 20, 0.08), (-7.9, 0, 4.54), yellow)
    for y in range(-10, 11, 2):
        box("interior_post", (0.07, 0.07, 0.94), (-7.9, y, 4.07), yellow)
    for x in (-5, 0, 5):
        interior_shelf("interior_stock", x, -13, 0.28, 4, 1, 2.8, metal, wood, rust, yellow)

    export_glb("factory_warehouse")


# ---------------------------------------------------------------------------
def mall_entrance():
    reset_scene()
    wall = mat("concrete_dark", "concrete_dark")
    conc = mat("concrete", "concrete")
    roof = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.2)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.2)
    metal = mat("metal_dark", "metal_dark", rough=0.45, metal=0.6)
    metal_l = mat("metal", "metal", rough=0.45, metal=0.6)
    chrome = mat("chrome", "chrome_worn", rough=0.3, metal=0.85)
    blue = mat("sign_blue", "sign_blue")
    accent = mat("accent", "yellow_faded")
    white = mat("white", "white_off")
    wood_d = mat("wood_dark", "wood_dark")
    red = mat("red", "red_cross")

    W, D, H = 15.0, 10.0, 6.60
    base_z = 0.22
    top_z = base_z + H  # 6.82 m
    hw, hd = W * 0.5, D * 0.5

    # Laje + pavimento de átrio + 4 pilares estruturais + quiosque central (cutaway)
    box("slab", (15.60, 10.60, base_z), (0, 0, base_z * 0.5), conc)
    box("floor_mall", (W - 0.44, D - 0.44, 0.04), (0, 0, base_z + 0.02), white)
    box("floor_walkway", (4.20, 7.20, 0.016), (0.0, 1.0, base_z + 0.048), conc)
    cv, cf = [], []
    cb_v, cb_f = [], []
    for ix in (-4.10, 4.10):
        for iy in (-2.05, 2.05):
            _append_box(cb_v, cb_f, ix, iy, base_z + 0.24, 0.78, 0.78, 0.48, skip_face="-Z")
            _append_box(cv, cf, ix, iy, base_z + 3.30, 0.58, 0.58, 6.12, skip_face="-Z")
    make_mesh("interior_col_bases", cb_v, cb_f, mat_ref=wall)
    make_mesh("interior_columns", cv, cf, mat_ref=conc)
    # Quiosque / balcão central de informações (cutaway)
    box("interior_info_kiosk_base", (2.80, 1.60, 1.02), (0.0, -0.75, base_z + 0.51), wood_d)
    box("interior_info_kiosk_top", (2.96, 1.76, 0.10), (0.0, -0.75, base_z + 1.06), conc)
    box("interior_info_kiosk_panel", (2.20, 0.06, 0.56), (0.0, 0.07, base_z + 0.58), blue)
    box("interior_info_kiosk_screen", (0.85, 0.10, 0.46), (0.0, -0.75, base_z + 1.34), metal)

    # Paredes principais (vão central x=0 de portas automáticas)
    wall_front("wall_ext_front", W, 0.36, H, base_z, wall, hd - 0.18, 4.08, 3.20, 0.0)
    box("wall_ext_back", (W, 0.36, H), (0, -(hd - 0.18), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.36, D - 0.72, H), (-(hw - 0.18), 0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.36, D - 0.72, H), (hw - 0.18, 0, base_z + H * 0.5), wall)

    # Grande parede-cortina em vidro com grelha estrutural de montantes metálicos
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        wall_quad(f"wall_ext_curtain_lo_{tag}", sx * 3.85, hd + 0.025, base_z + 1.75, 3.45, 2.95, "X", +1.0, glass)
        wall_quad(f"wall_ext_curtain_hi_{tag}", sx * 3.85, hd + 0.025, base_z + 4.88, 3.45, 2.65, "X", +1.0, glass_lit)
    wall_quad("wall_ext_curtain_center_hi", 0.0, hd + 0.025, base_z + 4.88, 4.00, 2.65, "X", +1.0, glass_lit)

    mv, mf = [], []
    # Montantes verticais da parede-cortina
    for mx in (-5.62, -3.85, -2.06, 2.06, 3.85, 5.62):
        _append_box(mv, mf, mx, hd + 0.075, base_z + 3.28, 0.16, 0.16, 6.26, skip_face="-Y")
    # Travessas horizontais da parede-cortina
    for mz in (base_z + 0.16, base_z + 3.26, base_z + 4.85, base_z + 6.32):
        _append_box(mv, mf, 0.0, hd + 0.07, mz, 11.40, 0.14, 0.15, skip_face="-Y")
    make_mesh("wall_ext_curtain_grid", mv, mf, mat_ref=metal)

    # Portas automáticas duplas centrais (x=0)
    double_glass_door("wall_ext_auto_doors", 0.0, hd, base_z, 3.96, 3.12, +1.0,
                      glass_lit, metal, chrome, kick_h=0.26, transom_h=0.46)

    # Alas laterais em betão com frisos verticais e vitrines / painéis de anúncio
    rv, rf = [], []
    for sx in (-1.0, 1.0):
        for dx in (0.0, 0.36, 0.72):
            _append_box(rv, rf, sx * (hw - 0.16 - dx), hd + 0.06, base_z + H * 0.5,
                        0.16, 0.14, H, skip_face="-Y")
        # Vitrines de anúncio nas alas frontais
        ax = sx * 6.56
        box(f"wall_ext_ad_frame_{sx:.0f}", (1.36, 0.14, 2.15), (ax, hd + 0.08, base_z + 2.05), metal)
        wall_quad(f"wall_ext_ad_poster_{sx:.0f}", ax, hd + 0.16, base_z + 2.05, 1.16, 1.92, "X", +1.0, white)
        wall_quad(f"wall_ext_ad_banner_{sx:.0f}", ax, hd + 0.168, base_z + 2.65, 1.10, 0.42, "X", +1.0,
                  red if sx < 0 else blue)
        wall_quad(f"wall_ext_ad_accent_{sx:.0f}", ax, hd + 0.168, base_z + 1.50, 0.96, 0.34, "X", +1.0, accent)
        # Janelas verticais nas fachadas laterais (-X e +X)
        for sy_w in (-2.40, 2.40):
            detailed_window(f"wall_ext_win_side_{sx:.0f}_{sy_w:.1f}", sx * hw, sy_w, base_z + 3.80,
                            1.45, 3.60, "Y", sx, glass, metal, sill_m=conc, lintel_m=conc, muntins="v")
    make_mesh("wall_ext_wing_ribs", rv, rf, mat_ref=conc)

    # Entrada traseira de serviço + janelas superiores
    box("wall_ext_back_doors", (3.20, 0.14, 2.60), (0.0, -(hd + 0.02), base_z + 1.30), metal)
    for px in (-4.40, 4.40):
        detailed_window(f"wall_ext_win_back_{px:.1f}", px, -hd, base_z + 4.55, 2.80, 1.55, "X", -1.0,
                        glass, metal, sill_m=conc, lintel_m=conc, muntins="v")

    # PALA CANTILEVERED MARCANTE com vigas/nervuras, luzes por baixo e 2 colunas robustas
    box("entry_plaza", (10.40, 2.35, base_z), (0.0, hd + 1.175, base_z * 0.5), conc)
    can_z = 3.75
    box("roof_canopy_deck", (7.20, 2.65, 0.32), (0.0, hd + 1.325, can_z), conc)
    box("roof_canopy_fascia", (7.32, 2.74, 0.12), (0.0, hd + 1.34, can_z + 0.12), blue)
    box("roof_canopy_trim", (7.36, 2.78, 0.06), (0.0, hd + 1.34, can_z - 0.14), metal)
    # Vigas / nervuras sob a pala + painéis de luz
    tv, tf = [], []
    for tx in (-3.1, -1.55, 0.0, 1.55, 3.1):
        _append_box(tv, tf, tx, hd + 1.32, can_z - 0.24, 0.16, 2.48, 0.18, skip_face="+Z")
    _append_box(tv, tf, 0.0, hd + 2.22, can_z - 0.24, 6.6, 0.16, 0.16, skip_face="+Z")
    make_mesh("roof_canopy_trusses", tv, tf, mat_ref=metal)
    for lx in (-2.2, 0, 2.2):
        box(f"roof_canopy_light_{lx:.2f}", (1.55, 0.62, 0.05), (lx, hd + 1.35, can_z - 0.17), white)
    # 2 colunas robustas com bases em betão
    for sx in (-3.1, 3.1):
        box(f"wall_ext_canopy_base_{sx:.2f}", (0.72, 0.72, 0.58), (sx, hd + 2.22, base_z + 0.29), conc)
        box(f"wall_ext_canopy_col_{sx:.2f}", (0.36, 0.36, 2.86), (sx, hd + 2.22, base_z + 0.58 + 1.43), metal)
        box(f"wall_ext_canopy_cap_{sx:.2f}", (0.56, 0.56, 0.14), (sx, hd + 2.22, can_z - 0.22), conc)

    # TELHADO + CLARABOIA LONGITUDINAL + LETREIRO AZUL-E-AMARELO + HVAC (tudo roof*)
    par_z, cop_top = parapet_roof(
        "roof_mall_entrance", 15.56, 10.56, top_z, slab_t=0.34, par_h=0.56, par_t=0.28,
        roof_m=roof, par_m=wall, cop_m=conc,
    )
    # Grande letreiro azul-e-amarelo no topo (roof_mall_sign*)
    sy = hd + 0.08
    sz = cop_top + 0.76
    box("roof_mall_sign_frame", (9.44, 0.30, 1.42), (0.0, sy, sz), metal)
    box("roof_mall_sign_board", (9.16, 0.36, 1.24), (0.0, sy, sz), blue)
    wall_quad("roof_mall_sign_st1", 0.0, sy + 0.19, sz - 0.34, 8.80, 0.22, "X", +1.0, accent)
    wall_quad("roof_mall_sign_st2", 0.0, sy + 0.19, sz + 0.18, 6.80, 0.28, "X", +1.0, white)
    for sx in (-3.60, 0.0, 3.60):
        rbox(f"roof_mall_sign_strut_{sx:.1f}", (0.10, 1.25, 0.10),
             (sx, sy - 0.62, cop_top + 0.44), metal, rot=(math.radians(38.0), 0.0, 0.0))

    # Claraboia longitudinal envidraçada no telhado (roof_mall_skylight*)
    sk_w, sk_d, sk_h = 8.80, 3.20, 1.12
    sk_y = 0.25
    sk_z0 = par_z + 0.34
    box("roof_mall_skylight_curb", (sk_w + 0.20, sk_d + 0.20, 0.34), (0.0, sk_y, par_z + 0.17), conc)
    profile_x("roof_mall_skylight_glass",
              [(sk_y - sk_d * 0.5, sk_z0), (sk_y + sk_d * 0.5, sk_z0), (sk_y, sk_z0 + sk_h)],
              sk_w, x_center=0.0, mat_ref=glass_lit)
    # Nervuras metálicas triangulares da claraboia + cumeeira
    box("roof_mall_skylight_ridge", (sk_w + 0.18, 0.16, 0.12), (0.0, sk_y, sk_z0 + sk_h + 0.02), metal)
    rib_pts = [(sk_y - sk_d * 0.5 - 0.04, sk_z0), (sk_y + sk_d * 0.5 + 0.04, sk_z0), (sk_y, sk_z0 + sk_h + 0.05)]
    for i, sx in enumerate((-4.40, -2.20, 0.0, 2.20, 4.40)):
        profile_x(f"roof_mall_skylight_rib_{i}", rib_pts, 0.14, x_center=sx, mat_ref=metal)

    # 2 unidades HVAC atrás da claraboia (rooftop_hvac_*)
    rooftop_hvac("rooftop_hvac_l", -4.45, -3.15, par_z, 1.90, 1.35, 0.85,
                 metal_l, metal, duct_dir=(1.0, 0.0), duct_len=1.20)
    rooftop_hvac("rooftop_hvac_r", 4.45, -3.15, par_z, 1.90, 1.35, 0.85,
                 metal_l, metal, duct_dir=(-1.0, 0.0), duct_len=1.20)

    stair_flight(2.1, 5.8, base_z, 4.02, 2.78, 0.94, 14, metal_l, accent)
    landing(6.72, 5.8, 3, 1.2, 1.3, metal, accent)
    framed_door("wall_ext_service", 6.72, hd + 0.16, 3, 1, 2.1, 1, blue, metal, chrome)
    plant = mat("foliage", "plant")
    for side in (-1, 1):
        bench(side * 2.85, 0, 0.26, wood_d, metal)
        for y in (-3.2, 3.2):
            x = side * 3
            cyl("interior_pot", 0.36, 0.58, (x, y, 0.55), conc, verts=8)
            cone("interior_shrub", 0.48, 0.18, 0.86, (x, y, 1.27), plant, verts=7)
            interior_shelf("interior_boutique", side * 5.85, y, 0.26, 2.2, 0.62, 2, metal, white, blue, red)
        box("interior_shop_counter", (0.68, 3, 1), (side * 5.2, 0, 0.76), blue)

    export_glb("mall_entrance")


# ---------------------------------------------------------------------------
def train_station():
    reset_scene()
    brick = mat("brick", "brick")
    brick_d = mat("brick_dark", "brick_dark")
    conc = mat("concrete", "concrete")
    conc_d = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_gray", "roof_gray")
    canopy_m = mat("roof_rust", "roof_rust")
    glass = mat("glass", "glass", rough=0.25)
    metal = mat("metal_dark", "metal_dark", rough=0.55, metal=0.5)
    metal_l = mat("metal", "metal", rough=0.55, metal=0.5)
    gutter = mat("gutter", "gutter", rough=0.55, metal=0.45)
    chrome = mat("chrome", "chrome_worn", rough=0.35, metal=0.8)
    blue = mat("sign_blue", "sign_blue")
    white = mat("white", "white_off")
    yellow = mat("yellow", "yellow_faded")
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    black = mat("black", "black_matte")

    # Edifício da estação 12.0 x 4.8 centrado em y=-2.0 (y=-4.4..0.4, base z=0.20, topo z=3.45)
    W, D, H = 12.0, 4.8, 3.25
    cy = -2.0
    base_z = 0.20
    top_z = base_z + H
    y_front = cy + D * 0.5   # +0.40
    y_back = cy - D * 0.5    # -4.40

    box("slab", (12.30, 5.20, base_z), (0, cy, base_z * 0.5), conc_d)
    box("floor_station", (W - 0.4, D - 0.4, 0.04), (0, cy, base_z + 0.02), conc)
    # Interior limpo para cutaway: balcão de bilheteira + banco interior
    box("interior_station_counter", (3.2, 0.65, 0.96), (-3.2, -3.55, base_z + 0.48), wood_d)
    box("interior_station_counter_top", (3.32, 0.76, 0.08), (-3.2, -3.55, base_z + 1.00), conc)
    box("interior_station_in_bench", (2.2, 0.46, 0.44), (3.2, -3.75, base_z + 0.22), wood)

    # Paredes de tijolo com pilastras nos cantos e soco/cinta
    wall_front("wall_ext_front", W, 0.28, H, base_z, brick, y_front - 0.14, 2.04, 2.46, 0.0)
    box("wall_ext_back", (W, 0.28, H), (0, y_back + 0.14, base_z + H * 0.5), brick)
    box("wall_ext_l", (0.28, D - 0.56, H), (-(W * 0.5 - 0.14), cy, base_z + H * 0.5), brick)
    box("wall_ext_r", (0.28, D - 0.56, H), (W * 0.5 - 0.14, cy, base_z + H * 0.5), brick)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"wall_ext_pilaster_{sx}_{sy}", (0.34, 0.34, H),
                (sx * (W * 0.5 - 0.08), cy + sy * (D * 0.5 - 0.08), base_z + H * 0.5), brick_d)
    perimeter_band("wall_ext_plinth_band", (W + 0.14, D + 0.14, 0.45), (0, cy, base_z + 0.225), conc_d)

    # Porta dupla central (x=0, virada para a plataforma +Y)
    box("wall_ext_door_frame_l", (0.09, 0.12, 2.46), (-1.02, y_front + 0.02, base_z + 1.23), metal)
    box("wall_ext_door_frame_r", (0.09, 0.12, 2.46), (1.02, y_front + 0.02, base_z + 1.23), metal)
    box("wall_ext_door_frame_m", (0.07, 0.10, 2.42), (0.0, y_front + 0.02, base_z + 1.21), metal)
    box("wall_ext_door_lintel", (2.30, 0.16, 0.16), (0.0, y_front + 0.04, base_z + 2.52), conc)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        dx = sx * 0.49
        box(f"wall_ext_door_leaf_{tag}", (0.92, 0.07, 2.40), (dx, y_front - 0.02, base_z + 1.20), wood_d)
        box(f"wall_ext_door_glass_{tag}", (0.64, 0.085, 1.15), (dx, y_front - 0.01, base_z + 1.66), glass)
        box(f"wall_ext_door_bar_{tag}", (0.58, 0.06, 0.05), (dx, y_front + 0.045, base_z + 1.05), chrome)

    # Janelas da bilheteira / sala de espera (frente, trás e laterais)
    for x in (-3.75, 3.75):
        detailed_window(f"wall_ext_win_f_{x:.1f}", x, y_front, 1.88, 1.65, 1.38, "X", +1.0,
                        glass, metal, sill_m=conc, lintel_m=conc, muntins="multi")
        detailed_window(f"wall_ext_win_b_{x:.1f}", x, y_back, 1.88, 1.50, 1.28, "X", -1.0,
                        glass, metal, sill_m=conc, lintel_m=conc, muntins="v")
    # Porta de serviço traseira e janelas laterais
    box("wall_ext_back_door_frame", (1.20, 0.10, 2.22), (0, y_back - 0.02, base_z + 1.11), conc)
    box("wall_ext_back_door_leaf", (1.02, 0.08, 2.12), (0, y_back - 0.04, base_z + 1.06), wood_d)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        detailed_window(f"wall_ext_win_{tag}", sx * W * 0.5, cy, 1.88, 1.30, 1.25, "Y", sx,
                        glass, metal, sill_m=conc, lintel_m=conc, muntins="v")

    # TELHADO DO EDIFÍCIO CORRIGIDO: assente EXATAMENTE em y=-2.0 (roof_station*)
    flat_roof("roof_station", 12.24, 5.04, 0.24, top_z, roof, loc=(0.0, cy))
    par_z = top_z + 0.24
    # Platibanda perimetral + remate superior
    box("roof_station_par_f", (12.26, 0.22, 0.42), (0, y_front + 0.01, par_z + 0.21), brick)
    box("roof_station_par_b", (12.26, 0.22, 0.42), (0, y_back - 0.01, par_z + 0.21), brick)
    box("roof_station_par_l", (0.22, 4.64, 0.42), (-6.02, cy, par_z + 0.21), brick)
    box("roof_station_par_r", (0.22, 4.64, 0.42), (6.02, cy, par_z + 0.21), brick)
    box("roof_station_cop_f", (12.36, 0.30, 0.08), (0, y_front + 0.01, par_z + 0.44), conc)
    box("roof_station_cop_b", (12.36, 0.30, 0.08), (0, y_back - 0.01, par_z + 0.44), conc)
    # Pequena chaminé e ventilador no telhado (prefixo roof)
    box("roof_station_chimney", (0.62, 0.62, 1.05), (-4.4, -3.2, par_z + 0.525), brick_d)
    box("roof_station_chimney_cap", (0.74, 0.74, 0.10), (-4.4, -3.2, par_z + 1.08), conc)
    box("rooftop_vent_base", (0.85, 0.85, 0.36), (4.2, -2.7, par_z + 0.18), metal_l)

    # Placa de nome azul + relógio analógico saliente na platibanda frontal (prefixo roof)
    sign_y = y_front + 0.18
    sign_z = par_z + 0.34
    box("roof_station_sign", (4.30, 0.18, 0.76), (0, sign_y, sign_z), blue)
    wall_quad("roof_station_sign_bar_l", -1.22, sign_y + 0.10, sign_z, 1.25, 0.14, "X", +1.0, white)
    wall_quad("roof_station_sign_bar_r", 1.22, sign_y + 0.10, sign_z, 1.25, 0.14, "X", +1.0, white)
    cyl("roof_station_clock_rim", 0.42, 0.14, (0, sign_y + 0.14, sign_z),
        metal, verts=10, rot=(math.pi * 0.5, 0, 0))
    cyl("roof_station_clock_face", 0.35, 0.16, (0, sign_y + 0.15, sign_z),
        white, verts=10, rot=(math.pi * 0.5, 0, 0))
    box("roof_station_clock_hv", (0.045, 0.04, 0.24), (0, sign_y + 0.24, sign_z + 0.08), black)
    box("roof_station_clock_hh", (0.19, 0.04, 0.045), (0.075, sign_y + 0.24, sign_z), black)

    # Plataforma 18.0 x 4.9 m (y=0.60..5.50, X=-9..9 -> pegada exata <= 18.0 x 10.10 m)
    plat_z = 0.36
    box("platform", (18.0, 4.70, plat_z), (0, 2.95, plat_z * 0.5), conc)
    box("platform_edge", (18.0, 0.22, plat_z + 0.01), (0, 5.39, (plat_z + 0.01) * 0.5), yellow)
    box("platform_edge_line", (18.0, 0.08, plat_z + 0.014), (0, 5.20, (plat_z + 0.014) * 0.5), white)

    # Cobertura metálica da plataforma (roof_station_canopy*) com treliças e candeeiros
    can_y = 2.75
    can_z = 3.60
    rbox("roof_station_canopy", (13.0, 4.20, 0.14), (0, can_y, can_z),
         canopy_m, rot=(-math.radians(3.0), 0.0, 0.0))
    for i in (-5.2, -2.6, 0.0, 2.6, 5.2):
        rbox(f"roof_station_canopy_rib_{i:.1f}", (0.08, 4.24, 0.07), (i, can_y, can_z + 0.09),
             gutter, rot=(-math.radians(3.0), 0.0, 0.0))
    box("roof_station_canopy_fascia_f", (13.08, 0.10, 0.22), (0, can_y + 2.10, can_z - 0.12), metal)
    box("roof_station_canopy_fascia_b", (13.08, 0.10, 0.22), (0, can_y - 2.10, can_z + 0.10), metal)
    for tx in (-5.6, -2.0, 2.0, 5.6):
        box(f"roof_station_canopy_truss_{tx:.1f}", (0.14, 3.85, 0.20), (tx, can_y, can_z - 0.16), metal)
    for lx in (-3.8, 0.0, 3.8):
        box(f"roof_station_canopy_lamp_{lx:.1f}", (1.10, 0.20, 0.08), (lx, can_y, can_z - 0.12), white)

    # Colunas metálicas com soco e mãos-francesas (deixando vão central x=0 livre)
    cbv, cbf = [], []
    cv, cf = [], []
    for cx_col in (-5.6, -2.0, 2.0, 5.6):
        for cy_col, sgn_y in ((1.15, 1.0), (4.35, -1.0)):
            _append_box(cbv, cbf, cx_col, cy_col, plat_z + 0.12, 0.32, 0.32, 0.24, skip_face="-Z")
            _append_box(cv, cf, cx_col, cy_col, plat_z + 1.53, 0.17, 0.17, 3.06, skip_face="-Z")
            rbox(f"col_brace_{cx_col:.1f}_{cy_col:.1f}", (0.08, 0.72, 0.08),
                 (cx_col, cy_col + sgn_y * 0.28, plat_z + 2.74),
                 metal, rot=(sgn_y * math.radians(42.0), 0.0, 0.0))
    make_mesh("col_bases", cbv, cbf, mat_ref=conc_d)
    make_mesh("col_shafts", cv, cf, mat_ref=metal)

    # 2 bancos detalhados de madeira e ferro fundido na plataforma
    blv, blf = [], []
    for bx in (-3.8, 3.8):
        by = 2.05
        box(f"bench_seat_{bx:.1f}", (2.25, 0.44, 0.08), (bx, by + 0.02, plat_z + 0.48), wood)
        rbox(f"bench_back_{bx:.1f}", (2.25, 0.07, 0.38), (bx, by - 0.23, plat_z + 0.82),
             wood, rot=(-math.radians(12.0), 0.0, 0.0))
        for lx in (bx - 0.92, bx + 0.92):
            _append_box(blv, blf, lx, by + 0.02, plat_z + 0.23, 0.08, 0.48, 0.46, skip_face="-Z")
            _append_box(blv, blf, lx, by - 0.20, plat_z + 0.72, 0.06, 0.07, 0.56, skip_face="-Z")
    make_mesh("bench_frames", blv, blf, mat_ref=metal)

    # Painel de horários na plataforma (lado esquerdo) + caixote do lixo (lado direito)
    tx, ty = -7.35, 2.55
    for dx in (-0.65, 0.65):
        box(f"timetable_post_{dx:.2f}", (0.08, 0.08, 2.05), (tx + dx, ty, plat_z + 1.025), metal)
    box("timetable_frame", (1.52, 0.14, 1.12), (tx, ty, plat_z + 1.48), metal)
    wall_quad("timetable_face_f", tx, ty + 0.075, plat_z + 1.48, 1.36, 0.96, "X", +1.0, white)
    wall_quad("timetable_head_f", tx, ty + 0.080, plat_z + 1.85, 1.36, 0.18, "X", +1.0, blue)
    wall_quad("timetable_face_b", tx, ty - 0.075, plat_z + 1.48, 1.36, 0.96, "X", -1.0, white)
    box("timetable_cap", (1.62, 0.34, 0.07), (tx, ty, plat_z + 2.08), gutter)

    box("trash_bin", (0.44, 0.44, 0.78), (7.25, 2.25, plat_z + 0.39), metal)

    bench(3.2, -1.42, base_z + 0.04, wood, metal)
    box("interior_ticket_screen", (2.4, 0.1, 0.7), (-3.2, -3.4, 1.59), glass)

    export_glb("train_station")


# ---------------------------------------------------------------------------
def farm_barn():
    reset_scene()
    red = mat("barn_red", "barn_red")
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    conc = mat("concrete", "concrete")
    conc_d = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_rust", "roof_rust")
    metal = mat("metal", "metal", rough=0.55, metal=0.5)
    metal_d = mat("metal_dark", "metal_dark", rough=0.5, metal=0.6)
    rust = mat("metal_rust", "metal_rust", rough=0.7, metal=0.35)
    white = mat("white", "white_off")
    glass = mat("glass", "glass", rough=0.3)
    hay = mat("hay", "yellow_faded")

    W, D, H = 9.8, 13.8, 4.0
    base_z = 0.22
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Laje + soalho de madeira interior + fardos de palha discretos (cutaway)
    box("slab", (10.30, 14.30, base_z), (0, 0, base_z * 0.5), conc_d)
    box("floor_wood", (W - 0.36, D - 0.36, 0.04), (0, 0, base_z + 0.02), wood)
    for i, (hx, hy, hz) in enumerate(((-3.2, -5.0, 0.58), (-3.2, -3.7, 0.58), (-3.15, -4.35, 1.22))):
        box(f"interior_hay_bale_{i}", (1.35, 1.05, 0.64), (hx, hy, hz), hay)
    box("interior_stall_rail_1", (0.10, 4.8, 0.12), (-2.3, 1.0, base_z + 0.95), wood_d)
    box("interior_stall_rail_2", (0.10, 4.8, 0.12), (-2.3, 1.0, base_z + 0.48), wood_d)
    for py in (-1.3, 1.0, 3.3):
        box(f"interior_stall_post_{py:.1f}", (0.14, 0.14, 1.25), (-2.3, py, base_z + 0.625), wood_d)

    # Paredes do celeiro vermelho (vão de porta central x=0, frente +Y)
    wall_front("wall_ext_front", W, 0.28, H, base_z, red, hd - 0.14, 3.30, 3.28, 0.0)
    box("wall_ext_back", (W, 0.28, H), (0, -(hd - 0.14), base_z + H * 0.5), red)
    box("wall_ext_l", (0.28, D - 0.56, H), (-(hw - 0.14), 0, base_z + H * 0.5), red)
    box("wall_ext_r", (0.28, D - 0.56, H), (hw - 0.14, 0, base_z + H * 0.5), red)

    # Molduras brancas gastas nos cantos e beirais
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"wall_ext_corner_trim_{sx}_{sy}", (0.24, 0.24, H + 0.04),
                (sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5), white)
    box("wall_ext_eave_trim_f", (W + 0.18, 0.08, 0.16), (0, hd + 0.02, top_z - 0.08), white)
    box("wall_ext_eave_trim_b", (W + 0.18, 0.08, 0.16), (0, -(hd + 0.02), top_z - 0.08), white)

    # Portas duplas de correr em madeira escura com traves em X bem visíveis + calha metálica
    box("wall_ext_door_track", (6.50, 0.14, 0.14), (0, hd + 0.12, base_z + 3.44), metal_d)
    for hx in (-1.45, -0.30, 0.30, 1.45):
        box(f"wall_ext_door_hanger_{hx:.2f}", (0.10, 0.08, 0.26), (hx, hd + 0.14, base_z + 3.30), metal_d)
    dw, dh = 1.62, 3.20
    diag_len = math.hypot(dw - 0.22, dh - 0.22)
    diag_ang = math.atan2(dh - 0.22, dw - 0.22)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        dx = sx * 0.85
        dz = base_z + dh * 0.5
        box(f"wall_ext_barn_door_{tag}", (dw, 0.10, dh), (dx, hd + 0.05, dz), wood_d)
        # Moldura branca da folha
        box(f"wall_ext_barn_door_ft_{tag}", (dw + 0.02, 0.04, 0.12), (dx, hd + 0.11, base_z + dh - 0.06), white)
        box(f"wall_ext_barn_door_fb_{tag}", (dw + 0.02, 0.04, 0.12), (dx, hd + 0.11, base_z + 0.06), white)
        for st, s2 in (("l", -1.0), ("r", 1.0)):
            box(f"wall_ext_barn_door_fs_{tag}_{st}", (0.12, 0.04, dh),
                (dx + s2 * (dw * 0.5 - 0.06), hd + 0.11, dz), white)
        # Traves em X (rbox)
        rbox(f"wall_ext_barn_door_x1_{tag}", (diag_len, 0.045, 0.12), (dx, hd + 0.115, dz),
             white, rot=(0.0, diag_ang, 0.0))
        rbox(f"wall_ext_barn_door_x2_{tag}", (diag_len, 0.045, 0.12), (dx, hd + 0.115, dz),
             white, rot=(0.0, -diag_ang, 0.0))

    # Porta de serviço traseira + janelas laterais com caixilhos brancos
    box("wall_ext_back_door_frame", (2.10, 0.10, 2.50), (0, -(hd + 0.02), base_z + 1.25), white)
    box("wall_ext_back_door_leaf", (1.90, 0.08, 2.40), (0, -(hd + 0.04), base_z + 1.20), wood_d)
    box("wall_ext_back_door_mid", (0.08, 0.06, 2.40), (0, -(hd + 0.07), base_z + 1.20), white)
    for y in (-4.0, 0.0, 4.0):
        detailed_window(f"wall_ext_win_l_{y:.1f}", -hw, y, 2.25, 1.05, 1.05, "Y", -1.0,
                        glass, white, sill_m=white, lintel_m=white, muntins="cross")
    # Parede +X só tem janelas fora da ligação do silo (silo está em y=-3.0)
    for y in (0.6, 4.2):
        detailed_window(f"wall_ext_win_r_{y:.1f}", hw, y, 2.25, 1.05, 1.05, "Y", +1.0,
                        glass, white, sill_m=white, lintel_m=white, muntins="cross")

    # TELHADO GAMBREL CONTÍNUO via profile_y (4 planos convexos, ZERO z-fighting!)
    ex, ez = 5.38, top_z - 0.26
    kx, kz = 3.45, top_z + 2.10
    rx, rz = 0.00, top_z + 3.46
    t_roof = 0.18
    # Normais unitárias exteriores para cada inclinação (em XZ, X >= 0)
    dx_lo, dz_lo = kx - ex, kz - ez
    l_lo = math.hypot(dx_lo, dz_lo)
    nx_lo, nz_lo = dz_lo / l_lo, -dx_lo / l_lo  # (+, +)
    dx_hi, dz_hi = rx - kx, rz - kz
    l_hi = math.hypot(dx_hi, dz_hi)
    nx_hi, nz_hi = dz_hi / l_hi, -dx_hi / l_hi  # (+, +)

    # Interseção das retas exteriores no nó (knuckle) e na cumeeira (ridge)
    ex_o, ez_o = ex + nx_lo * t_roof, ez + nz_lo * t_roof
    # Na cumeeira (x=0): reta superior passa por (0, rz) + (nx_hi, nz_hi)*t
    rz_o = rz + t_roof / nz_hi
    # No knuckle: interseção entre reta exterior inferior e reta exterior superior
    # Reta inf: nx_lo*(x - ex) + nz_lo*(z - ez) = t_roof
    # Reta sup: nx_hi*(x - kx) + nz_hi*(z - kz) = t_roof
    det = nx_lo * nz_hi - nz_lo * nx_hi
    rhs1 = t_roof + nx_lo * ex + nz_lo * ez
    rhs2 = t_roof + nx_hi * kx + nz_hi * kz
    kx_o = (rhs1 * nz_hi - nz_lo * rhs2) / det
    kz_o = (nx_lo * rhs2 - rhs1 * nx_hi) / det

    roof_len = D + 0.90
    profile_y("roof_barn_slope_rl",
              [(ex, ez), (kx, kz), (kx_o, kz_o), (ex_o, ez_o)],
              roof_len, y_center=0.0, mat_ref=roof)
    profile_y("roof_barn_slope_ru",
              [(kx, kz), (rx, rz), (0.0, rz_o), (kx_o, kz_o)],
              roof_len, y_center=0.0, mat_ref=roof)
    profile_y("roof_barn_slope_ll",
              [(-kx, kz), (-ex, ez), (-ex_o, ez_o), (-kx_o, kz_o)],
              roof_len, y_center=0.0, mat_ref=roof)
    profile_y("roof_barn_slope_lu",
              [(rx, rz), (-kx, kz), (-kx_o, kz_o), (0.0, rz_o)],
              roof_len, y_center=0.0, mat_ref=roof)

    # Empenas gambrel fechadas (pentágono convexo, sem frestas)
    g_pts = [(-hw, top_z), (hw, top_z), (kx, kz), (0.0, rz + 0.02), (-kx, kz)]
    profile_y("roof_barn_gable_f", g_pts, 0.26, y_center=hd - 0.13, mat_ref=red)
    profile_y("roof_barn_gable_b", g_pts, 0.26, y_center=-(hd - 0.13), mat_ref=red)
    # Cumeeira
    box("roof_barn_ridge", (0.28, roof_len + 0.08, 0.14), (0, 0, rz_o + 0.04), metal_d)

    # Porta de palheiro (loft hatch) no piso superior + viga de roldana sob a empena
    lh_z = top_z + 1.25
    box("roof_barn_loft_frame", (1.60, 0.12, 1.60), (0, hd + 0.03, lh_z), white)
    box("roof_barn_loft_door", (1.40, 0.10, 1.40), (0, hd + 0.06, lh_z), wood_d)
    rbox("roof_barn_loft_x1", (1.76, 0.04, 0.10), (0, hd + 0.12, lh_z),
         white, rot=(0.0, math.pi * 0.25, 0.0))
    rbox("roof_barn_loft_x2", (1.76, 0.04, 0.10), (0, hd + 0.12, lh_z),
         white, rot=(0.0, -math.pi * 0.25, 0.0))
    # Viga saliente + roldana
    box("roof_barn_hoist_beam", (0.22, 1.25, 0.22), (0, hd + 0.45, rz - 0.52), wood_d)
    cyl("roof_barn_pulley", 0.16, 0.08, (0, hd + 0.90, rz - 0.78),
        metal_d, verts=8, rot=(0.0, math.pi * 0.5, 0.0))
    box("roof_barn_pulley_hook", (0.06, 0.06, 0.20), (0, hd + 0.90, rz - 0.65), metal_d)

    # Cúpula de ventilação no topo do celeiro (roof_barn_cupola*)
    cup_z = rz_o
    box("roof_barn_cupola_base", (1.50, 1.50, 0.72), (0, 0, cup_z + 0.20), red)
    box("roof_barn_cupola_trim", (1.62, 1.62, 0.10), (0, 0, cup_z + 0.58), white)
    box("roof_barn_cupola_mid", (1.28, 1.28, 0.62), (0, 0, cup_z + 0.92), metal_d)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"roof_barn_cupola_p_{sx}_{sy}", (0.14, 0.14, 0.66),
                (sx * 0.62, sy * 0.62, cup_z + 0.93), white)
    cone("roof_barn_cupola_cap", 1.24, 0.06, 0.72, (0, 0, cup_z + 1.58),
         roof, verts=4, rot=(0.0, 0.0, math.pi * 0.25))

    # SILO cilíndrico em betão com 4 cintas metálicas, conduta/escada, ligação e cúpula enferrujada
    sx, sy = 7.35, -3.0
    cyl("silo_base", 2.06, 0.34, (sx, sy, 0.17), conc_d, verts=12)
    cyl("silo_body", 1.94, 7.66, (sx, sy, 0.34 + 3.83), conc, verts=12)
    for i, bz in enumerate((1.5, 3.3, 5.1, 6.9)):
        ring_band(f"silo_band_{i}", 2.00, 0.14, (sx, sy, bz), metal_d, verts=12)
    # Cúpula metálica facetada enferrujada em 2 níveis
    cone("silo_dome_lo", 2.06, 1.46, 0.92, (sx, sy, 8.46), rust, verts=12)
    cone("silo_dome_hi", 1.46, 0.38, 0.74, (sx, sy, 9.29), rust, verts=12)
    cyl("silo_dome_vent", 0.30, 0.26, (sx, sy, 9.75), metal_d, verts=6)
    # Conduta e escada lateral de acesso (no lado +Y do silo, mantendo X <= 9.41)
    box("silo_chute", (0.62, 0.44, 7.55), (sx, sy + 1.98, 4.10), metal)
    # Ligação curta entre celeiro e silo
    box("silo_connector", (1.35, 1.65, 2.55), (5.35, sy, base_z + 1.275), red)
    box("roof_silo_connector_roof", (1.45, 1.80, 0.14), (5.35, sy, base_z + 2.60), roof)

    # Escada vertical com aros e montantes de proteção.
    for dx in (-0.26, 0.26):
        box("stair_ext_ladder", (0.055, 0.06, 8.4), (sx + dx, -0.62, 4.3), metal_d)
    lv, lf = [], []
    for i in range(27):
        _append_box(lv, lf, sx, -0.62, 0.3 + i * 0.3, 0.54, 0.06, 0.045)
    for h in (0.5, 2.9, 5.3, 7.7):
        for dx in (-0.26, 0.26):
            _append_box(lv, lf, sx + dx, -0.82, h, 0.06, 0.4, 0.06)
    make_mesh("stair_ext_rungs", lv, lf, mat_ref=metal)
    for i in range(8):
        ring_band("stair_ext_cage", 0.45, 0.075, (sx, -0.28, 2.7 + i * 0.8), rust)
    for dx, dy in ((0, 0.45), (-0.43, 0.14), (0.43, 0.14)):
        box("stair_ext_cage_post", (0.04, 0.04, 5.6), (sx + dx, -0.28 + dy, 5.5), rust)
    for y in (-1.3, 1, 3.3):
        for z in (0.7, 1.17):
            box("interior_stall", (2.34, 0.1, 0.12), (-3.47, y, z), wood_d)
    box("interior_loft", (5.8, 2.4, 0.18), (0, 5.4, 4.56), wood_d)
    for x in (-2, -0.6, 0.8):
        box("interior_hay", (1.3, 1, 0.66), (x, 5.45, 4.98), hay)
    for x in (1.85, 2.49):
        box("interior_ladder", (0.07, 0.08, 4.8), (x, 4.12, 2.66), wood_d)
    for i in range(14):
        box("interior_rung", (0.66, 0.09, 0.07), (2.17, 4.12, 0.55 + i * 0.31), wood)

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
    glass = mat("glass", "glass", rough=0.25)
    metal = mat("metal_dark", "metal_dark", rough=0.5, metal=0.55)
    metal_l = mat("metal", "metal", rough=0.5, metal=0.55)
    chrome = mat("chrome", "chrome_worn", rough=0.35, metal=0.8)
    blue = mat("sign_blue", "sign_blue")
    red = mat("red", "red_cross")
    wood_d = mat("wood_dark", "wood_dark")
    amber = mat("amber", "amber", rough=0.4)
    black = mat("black", "black_matte")

    # QUIOSQUE 6.0 x 5.0 atrás (y=-5.5..-0.5, centro y=-3.0, base z=0.20, topo z=3.20)
    kw, kd, kh = 6.0, 5.0, 3.0
    ky = -3.0
    base_z = 0.20
    top_z = base_z + kh
    y_kf = ky + kd * 0.5   # -0.50
    y_kb = ky - kd * 0.5   # -5.50

    box("slab", (6.50, 5.40, base_z), (0, ky, base_z * 0.5), conc_d)
    box("floor_kiosk", (kw - 0.36, kd - 0.36, 0.04), (0, ky, base_z + 0.02), conc)
    # Interior visível pela montra e no cutaway: balcão + prateleira
    box("interior_kiosk_counter", (2.30, 0.65, 0.96), (-1.20, -3.95, base_z + 0.48), wood_d)
    box("interior_kiosk_counter_top", (2.40, 0.74, 0.07), (-1.20, -3.95, base_z + 1.00), conc)
    box("interior_kiosk_shelf", (1.85, 0.42, 1.72), (1.65, -4.92, base_z + 0.86), metal)

    # Paredes do quiosque (vão de porta centrado em x=0)
    wall_front("wall_ext_front", kw, 0.28, kh, base_z, wall, y_kf - 0.14, 1.44, 2.26, 0.0)
    box("wall_ext_back", (kw, 0.28, kh), (0, y_kb + 0.14, base_z + kh * 0.5), wall)
    box("wall_ext_l", (0.28, kd - 0.56, kh), (-(kw * 0.5 - 0.14), ky, base_z + kh * 0.5), wall)
    box("wall_ext_r", (0.28, kd - 0.56, kh), (kw * 0.5 - 0.14, ky, base_z + kh * 0.5), wall)
    # Rodapé de betão à volta do quiosque
    box("wall_ext_kiosk_plinth_b", (kw + 0.08, 0.08, 0.55), (0, y_kb - 0.02, base_z + 0.275), conc)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"wall_ext_kiosk_plinth_{tag}", (0.08, kd + 0.08, 0.55),
            (sx * (kw * 0.5 + 0.02), ky, base_z + 0.275), conc)

    # Porta envidraçada com barra antipânico
    box("wall_ext_door_frame_l", (0.08, 0.10, 2.26), (-0.70, y_kf + 0.01, base_z + 1.13), metal)
    box("wall_ext_door_frame_r", (0.08, 0.10, 2.26), (0.70, y_kf + 0.01, base_z + 1.13), metal)
    box("wall_ext_door_frame_t", (1.48, 0.12, 0.10), (0.0, y_kf + 0.01, base_z + 2.26), metal)
    box("wall_ext_door_glass", (1.28, 0.05, 1.80), (0.0, y_kf - 0.01, base_z + 1.28), glass)
    box("wall_ext_door_kick", (1.32, 0.08, 0.38), (0.0, y_kf - 0.01, base_z + 0.19), metal)
    box("wall_ext_door_panic_bar", (1.08, 0.07, 0.06), (0.0, y_kf + 0.04, base_z + 1.02), chrome)

    # Montras amplas com divisórias metálicas
    for x in (-1.92, 1.92):
        detailed_window(f"wall_ext_win_{x:.1f}", x, y_kf, 1.62, 1.64, 1.66, "X", +1.0,
                        glass, metal, sill_m=conc, lintel_m=metal, muntins="v")
    # Janela lateral + porta técnica e quadro elétrico atrás
    detailed_window("wall_ext_win_side_l", -kw * 0.5, ky + 0.3, 1.75, 1.25, 1.05, "Y", -1.0,
                    glass, metal, sill_m=conc, lintel_m=metal, muntins="v")
    box("wall_ext_back_service_door", (1.0, 0.08, 2.05), (1.3, y_kb - 0.03, base_z + 1.025), metal)
    box("wall_ext_electric_box", (0.55, 0.16, 0.72), (-1.4, y_kb - 0.08, base_z + 1.45), metal_l)

    # Arca de gelo encostada à fachada direita (dentro da pegada)
    box("ice_chest", (1.08, 0.52, 0.94), (2.15, -0.22, base_z + 0.47), wall)
    box("ice_chest_lid", (1.12, 0.56, 0.10), (2.15, -0.22, base_z + 0.98), blue)
    box("ice_chest_stripe", (0.84, 0.04, 0.18), (2.15, 0.05, base_z + 0.62), blue)

    # TELHADO DO QUIOSQUE CORRIGIDO: assente EXATAMENTE em y=-3.0!
    flat_roof("roof_gas_kiosk", 6.24, 5.24, 0.24, top_z, roof, loc=(0.0, ky))
    par_z = top_z + 0.24
    # Platibanda + rebordo
    box("roof_gas_kiosk_par_f", (6.26, 0.20, 0.38), (0, y_kf + 0.02, par_z + 0.19), wall)
    box("roof_gas_kiosk_par_b", (6.26, 0.20, 0.38), (0, y_kb - 0.02, par_z + 0.19), wall)
    box("roof_gas_kiosk_par_l", (0.20, 4.84, 0.38), (-3.03, ky, par_z + 0.19), wall)
    box("roof_gas_kiosk_par_r", (0.20, 4.84, 0.38), (3.03, ky, par_z + 0.19), wall)
    box("roof_gas_kiosk_cop_f", (6.34, 0.26, 0.07), (0, y_kf + 0.02, par_z + 0.40), metal)
    box("roof_gas_kiosk_cop_b", (6.34, 0.26, 0.07), (0, y_kb - 0.02, par_z + 0.40), metal)
    box("roof_gas_kiosk_cop_l", (0.26, 4.84, 0.07), (-3.03, ky, par_z + 0.40), metal)
    box("roof_gas_kiosk_cop_r", (0.26, 4.84, 0.07), (3.03, ky, par_z + 0.40), metal)
    # Unidade AC no telhado (prefixo roof)
    box("rooftop_ac_body", (1.28, 0.96, 0.62), (1.45, ky - 0.75, par_z + 0.31), conc)
    cyl("rooftop_ac_fan", 0.32, 0.08, (1.45, ky - 0.75, par_z + 0.65), metal, verts=8)
    box("rooftop_ac_vent", (0.86, 0.06, 0.36), (1.45, ky - 0.25, par_z + 0.34), metal)
    # Letreiro do quiosque fixo na platibanda frontal (prefixo roof para cutaway limpo)
    box("roof_gas_kiosk_sign", (4.70, 0.20, 0.68), (0, y_kf + 0.14, par_z + 0.28), blue)
    box("roof_gas_kiosk_sign_stripe", (4.76, 0.06, 0.14), (0, y_kf + 0.25, par_z + 0.28), accent)

    # COBERTURA DAS BOMBAS (centro y=4.5 — TODOS os objetos começam por roof!)
    can_y = 4.5
    box("roof_gas_canopy", (10.60, 7.60, 0.44), (0, can_y, 4.68), canopy)
    box("roof_gas_canopy_band", (10.72, 7.72, 0.16), (0, can_y, 4.68), accent)
    box("roof_gas_canopy_trim", (10.76, 7.76, 0.08), (0, can_y, 4.86), metal)
    box("roof_gas_canopy_deck", (10.42, 7.42, 0.06), (0, can_y, 4.91), canopy)
    box("roof_gas_canopy_soffit", (10.10, 7.10, 0.06), (0, can_y, 4.44), conc)
    for lx in (-1.8, 1.8):
        for ly in (3.3, 5.7):
            box(f"roof_gas_canopy_lights_{lx:.1f}_{ly:.1f}", (1.35, 0.52, 0.05),
                (lx, ly, 4.40), wall)

    # Pilares metálicos com base reforçada + pilaretes de proteção amarelos
    for px in (-4.20, 4.20):
        box(f"pillar_base_{px:.1f}", (0.72, 0.88, 0.44), (px, can_y, 0.22), conc_d)
        box(f"pillar_{px:.1f}", (0.36, 0.36, 4.02), (px, can_y, 2.45), conc)
        box(f"pillar_cap_{px:.1f}", (0.64, 0.64, 0.12), (px, can_y, 4.40), metal)
        for by in (can_y - 0.78, can_y + 0.78):
            cyl(f"bollard_p_{px:.1f}_{by:.1f}", 0.085, 0.92, (px, by, 0.46), accent, verts=6)

    # Duas ilhas com lancil + 4 bombas detalhadas + caixote do lixo
    for ix in (-1.75, 1.75):
        box(f"island_{ix:.2f}", (1.14, 3.85, 0.18), (ix, can_y, 0.09), conc_d)
        box(f"island_curb_{ix:.2f}", (1.18, 3.89, 0.06), (ix, can_y, 0.16), accent)
        for by in (can_y - 1.70, can_y + 1.70):
            cyl(f"bollard_i_{ix:.2f}_{by:.1f}", 0.075, 0.82, (ix, by, 0.18 + 0.41), accent, verts=6)
        for py, sgn_y in ((3.82, -1.0), (5.18, 1.0)):
            tag = f"{ix:.2f}_{py:.2f}"
            box(f"pump_base_{tag}", (0.66, 0.52, 0.42), (ix, py, 0.18 + 0.21), metal)
            box(f"pump_body_{tag}", (0.60, 0.46, 0.96), (ix, py, 0.60 + 0.48), wall)
            box(f"pump_top_{tag}", (0.68, 0.54, 0.24), (ix, py, 1.56 + 0.12), blue)
            # Ecrãs planos de ambos os lados da bomba (2 tris cada)
            for sx in (-1.0, 1.0):
                wall_quad(f"pump_bezel_{tag}_{sx:.0f}", ix + sx * 0.305, py, 1.24, 0.34, 0.34, "Y", sx, black)
                wall_quad(f"pump_screen_{tag}_{sx:.0f}", ix + sx * 0.312, py, 1.26, 0.26, 0.22, "Y", sx, amber)
            # Suporte e mangueira estilizada lateral
            hy = py + sgn_y * 0.26
            box(f"pump_nozzle_{tag}", (0.10, 0.09, 0.24), (ix, hy, 1.20), metal)
            rbox(f"pump_hose_{tag}", (0.055, 0.055, 0.72), (ix, hy + sgn_y * 0.06, 0.76),
                 black, rot=(sgn_y * math.radians(14.0), 0.0, 0.0))
    box("island_trash", (0.42, 0.42, 0.72), (-1.75, 4.50, 0.18 + 0.36), metal)
    box("island_trash_lid", (0.46, 0.46, 0.08), (-1.75, 4.50, 0.18 + 0.74), blue)

    # Poste de preços com estrutura dupla (dentro da pegada existente: x~-6.35, y~8.35)
    px, py = -6.35, 8.35
    box("price_plinth", (1.62, 0.54, 0.22), (px, py, 0.11), conc_d)
    for dx in (-0.58, 0.58):
        cyl(f"price_pole_{dx:.2f}", 0.08, 4.45, (px + dx, py, 0.22 + 2.225), metal, verts=6)
    box("price_board", (1.84, 0.28, 1.92), (px, py, 4.96), blue)
    box("price_frame", (1.92, 0.20, 2.00), (px, py, 4.96), metal)
    for sy in (-1.0, 1.0):
        fy = py + sy * 0.148
        wall_quad(f"price_top_{sy:.0f}", px, fy, 5.62, 1.72, 0.36, "X", sy, red)
        wall_quad(f"price_row1_{sy:.0f}", px, fy, 5.10, 1.64, 0.32, "X", sy, accent)
        wall_quad(f"price_row2_{sy:.0f}", px, fy, 4.62, 1.64, 0.32, "X", sy, wall)
        wall_quad(f"price_row3_{sy:.0f}", px, fy, 4.22, 1.64, 0.24, "X", sy, conc)

    interior_shelf("interior_snacks", 1.65, -2.65, base_z + 0.04, 1.8, 0.5, 1.45, metal, wall, red, accent)

    export_glb("gas_station")


# ---------------------------------------------------------------------------
def hideout_shack():
    reset_scene()
    wood = mat("wood_weathered", "wood_weathered")
    wood_d = mat("wood_dark", "wood_dark")
    wood_l = mat("wood_light", "wood_light")
    wood_b = mat("wood", "wood")
    conc = mat("concrete_dark", "concrete_dark")
    roof = mat("roof_rust", "roof_rust")
    metal = mat("metal", "metal", rough=0.55, metal=0.55)
    metal_d = mat("metal_dark", "metal_dark", rough=0.55, metal=0.55)
    rust = mat("metal_rust", "metal_rust", rough=0.72, metal=0.35)
    chrome = mat("chrome", "chrome_worn", rough=0.4, metal=0.8)
    glass = mat("glass", "glass", rough=0.3)
    tarp = mat("tarp", "tarp")
    solar_m = mat("solar_blue", "sign_blue", rough=0.2, metal=0.3)

    W, D, H = 4.0, 5.0, 2.30
    base_z = 0.16
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Laje + soalho interior de madeira + tapete/colchonete no canto (cutaway)
    box("slab", (4.24, 5.20, base_z), (0, 0, base_z * 0.5), conc)
    box("floor_wood", (W - 0.32, D - 0.32, 0.04), (0, 0, base_z + 0.02), wood_l)
    box("interior_mat", (0.85, 1.80, 0.05), (-1.15, -1.15, base_z + 0.065), tarp)

    # Paredes de tábuas (vão de porta centrado em x=0, frente +Y)
    wall_front("wall_ext_front", W, 0.20, H, base_z, wood, hd - 0.10, 0.96, 1.94, 0.0)
    box("wall_ext_back", (W, 0.20, H), (0, -(hd - 0.10), base_z + H * 0.5), wood)
    box("wall_ext_l", (0.20, D - 0.40, H), (-(hw - 0.10), 0, base_z + H * 0.5), wood)
    box("wall_ext_r", (0.20, D - 0.40, H), (hw - 0.10, 0, base_z + H * 0.5), wood)

    # Estrutura de postes de madeira escura nos cantos e vigas horizontais
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"wall_ext_post_{sx}_{sy}", (0.18, 0.18, H + 0.04),
                (sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5), wood_d)
    box("wall_ext_plate_f", (W + 0.06, 0.12, 0.10), (0, hd + 0.01, top_z - 0.05), wood_d)
    box("wall_ext_plate_b", (W + 0.06, 0.12, 0.10), (0, -(hd + 0.01), top_z - 0.05), wood_d)

    # Remendos improvisados de chapa metálica nas paredes
    box("wall_ext_patch_f", (0.95, 0.04, 1.15), (-1.22, hd + 0.025, base_z + 0.85), metal)
    box("wall_ext_patch_l", (0.04, 1.35, 1.05), (-(hw + 0.025), -1.10, base_z + 1.05), rust)
    box("wall_ext_patch_b", (1.25, 0.04, 0.95), (0.75, -(hd + 0.025), base_z + 0.95), metal)

    # Porta de madeira com trava em Z e ferragens + degrau de palete à entrada (x=0)
    dw, dh = 0.90, 1.90
    box("wall_ext_door_frame_l", (0.08, 0.09, dh), (-0.48, hd + 0.01, base_z + dh * 0.5), wood_d)
    box("wall_ext_door_frame_r", (0.08, 0.09, dh), (0.48, hd + 0.01, base_z + dh * 0.5), wood_d)
    box("wall_ext_door_frame_t", (1.08, 0.10, 0.09), (0.0, hd + 0.02, base_z + dh + 0.045), wood_d)
    box("wall_ext_door_leaf", (dw, 0.07, dh - 0.02), (0, hd - 0.02, base_z + dh * 0.5), wood_b)
    box("wall_ext_door_rail_t", (dw - 0.06, 0.04, 0.11), (0, hd + 0.025, base_z + dh - 0.24), wood_d)
    box("wall_ext_door_rail_b", (dw - 0.06, 0.04, 0.11), (0, hd + 0.025, base_z + 0.24), wood_d)
    rbox("wall_ext_door_zbrace", (1.42, 0.04, 0.11), (0, hd + 0.025, base_z + dh * 0.5),
         wood_d, rot=(0.0, math.radians(60.0), 0.0))
    box("wall_ext_door_handle", (0.04, 0.07, 0.13), (0.34, hd + 0.045, base_z + 0.95), chrome)

    # Degrau de palete de madeira à frente da porta (Y <= 2.94)
    for px_s in (-0.48, 0.0, 0.48):
        box(f"pallet_str_{px_s:.2f}", (0.09, 0.44, 0.09), (px_s, 2.72, 0.045), wood_d)
    for i, py_s in enumerate((2.56, 2.67, 2.78, 2.89)):
        box(f"pallet_slat_{i}", (1.16, 0.085, 0.035), (0, py_s, 0.108), wood_l)

    # Pala / lona camuflada sobre a porta (prefixo roof para desaparecer no cutaway)
    rbox("roof_shack_tarp", (1.56, 0.86, 0.045), (0, 2.82, 2.24),
         tarp, rot=(-math.radians(18.0), 0.0, 0.0))
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        rbox(f"roof_shack_tarp_pole_{tag}", (0.055, 0.78, 0.055),
             (sx * 0.68, 2.78, 2.04), wood_d, rot=(math.radians(26.0), 0.0, 0.0))

    # Janelas laterais (direita reforçada com tábuas pregadas na diagonal!) + pequena atrás
    detailed_window("wall_ext_win_l", -hw, 0.45, 1.48, 0.76, 0.66, "Y", -1.0,
                    glass, wood_d, sill_m=wood_d, lintel_m=wood_d, muntins="v")
    detailed_window("wall_ext_win_r", hw, 0.45, 1.48, 0.76, 0.66, "Y", +1.0,
                    glass, wood_d, sill_m=wood_d, lintel_m=wood_d,
                    muntins=None, boarded=True, board_m=wood_l)
    detailed_window("wall_ext_win_b", -0.65, -hd, 1.52, 0.64, 0.52, "X", -1.0,
                    glass, wood_d, sill_m=wood_d, lintel_m=wood_d, muntins="v")

    # TELHADO INCLINADO DE CHAPA ONDULADA/NERVURADA (prefixo roof*)
    # Sem frestas: inclina de trás (y=-2.5, z=top_z) para a frente (y=+2.5, z=top_z+0.66)
    tilt = math.radians(7.5)
    tan_t = math.tan(tilt)
    z_front_top = top_z + D * tan_t
    z_mid_under = 0.5 * (top_z + z_front_top)

    # Cunhas de fecho sob o telhado (encostam à face inferior da chapa, somem no cutaway)
    z_back_deck = top_z + 0.11
    z_front_deck = z_front_top + 0.11
    wedge_pts = [(-hd, top_z), (hd, top_z), (hd, z_front_deck), (-hd, z_back_deck)]
    profile_x("roof_shack_fill_l", wedge_pts, 0.20, x_center=-(hw - 0.10), mat_ref=wood)
    profile_x("roof_shack_fill_r", wedge_pts, 0.20, x_center=(hw - 0.10), mat_ref=wood)
    box("roof_shack_fill_f", (W, 0.20, z_front_deck - top_z),
        (0, hd - 0.10, top_z + (z_front_deck - top_z) * 0.5), wood)
    box("roof_shack_fill_b", (W, 0.20, z_back_deck - top_z),
        (0, -(hd - 0.10), top_z + (z_back_deck - top_z) * 0.5), wood)

    # Vigas à vista nos beirais
    for rx_i in (-1.85, -0.92, 0.0, 0.92, 1.85):
        rbox(f"roof_shack_rafter_{rx_i:.2f}", (0.09, D + 0.80, 0.11),
             (rx_i, 0.0, z_mid_under + 0.05), wood_d, rot=(tilt, 0.0, 0.0))

    # Chapa de cobertura + nervuras longitudinais
    z_deck = z_mid_under + 0.14
    rbox("roof_shack_deck", (4.76, 5.76, 0.07), (0, 0, z_deck), roof, rot=(tilt, 0.0, 0.0))
    for i, rib_x in enumerate((-2.0, -1.0, 0.0, 1.0, 2.0)):
        m_rib = metal if i % 2 else roof
        rbox(f"roof_shack_rib_{i}", (0.08, 5.80, 0.055),
             (rib_x, 0.0, z_deck + 0.055), m_rib, rot=(tilt, 0.0, 0.0))

    # Chaminé de salamandra no telhado (prefixo roof)
    ch_x, ch_y = -1.15, -1.35
    ch_z0 = z_deck + ch_y * tan_t
    cyl("roof_shack_chimney_base", 0.16, 0.14, (ch_x, ch_y, ch_z0 + 0.04), metal_d, verts=6)
    cyl("roof_shack_chimney", 0.085, 1.15, (ch_x, ch_y, ch_z0 + 0.60), metal_d, verts=6)
    cone("roof_shack_chimney_cap", 0.19, 0.02, 0.15, (ch_x, ch_y, ch_z0 + 1.24), metal, verts=6)

    # Painel solar improvisado + pequena antena no telhado (prefixo roof)
    sp_x, sp_y = 0.85, 0.45
    sp_z0 = z_deck + sp_y * tan_t + 0.06
    for dx in (-0.36, 0.36):
        box(f"rooftop_solar_leg_f_{dx:.2f}", (0.05, 0.05, 0.14), (sp_x + dx, sp_y + 0.22, sp_z0 + 0.07), metal_d)
        box(f"rooftop_solar_leg_b_{dx:.2f}", (0.05, 0.05, 0.36), (sp_x + dx, sp_y - 0.22, sp_z0 + 0.18), metal_d)
    rbox("rooftop_solar_frame", (1.06, 0.66, 0.05), (sp_x, sp_y, sp_z0 + 0.24),
         chrome, rot=(-math.radians(22.0), 0.0, 0.0))
    rbox("rooftop_solar_panel", (0.96, 0.56, 0.056), (sp_x, sp_y, sp_z0 + 0.245),
         solar_m, rot=(-math.radians(22.0), 0.0, 0.0))
    # Antena de rádio improvisada
    ax, ay = 1.38, -1.35
    az0 = z_deck + ay * tan_t
    cyl("rooftop_antenna", 0.022, 1.05, (ax, ay, az0 + 0.52), metal, verts=6)
    box("rooftop_antenna_bar", (0.48, 0.03, 0.03), (ax, ay, az0 + 0.86), metal)

    # Bidão metálico de recolha de água + tábuas encostadas à lateral direita (X <= 2.72, z >= 0)
    dx_b, dy_b = 2.42, 1.45
    cyl("drum_body", 0.29, 0.88, (dx_b, dy_b, 0.44), metal_d, verts=8)
    for rz_d in (0.28, 0.60):
        ring_band(f"drum_rib_{rz_d:.2f}", 0.305, 0.05, (dx_b, dy_b, rz_d), rust, verts=8)
    ring_band("drum_rim", 0.30, 0.04, (dx_b, dy_b, 0.88), metal, verts=8)
    for i, (py_p, h_p, ang_p, m_p) in enumerate((
        (-0.55, 1.85, 0.14, wood_l),
        (-0.82, 1.62, 0.18, wood_b),
        (-1.08, 1.75, 0.12, wood_d),
    )):
        rbox(f"lean_plank_{i}", (0.045, 0.22, h_p),
             (hw + 0.16, py_p, h_p * 0.5 + 0.02), m_p, rot=(0.0, -ang_p, 0.0))

    interior_shelf("interior_supplies", 0.9, -1.85, 0.2, 1.4, 0.55, 1.6, metal, wood, tarp, rust)
    bench(0.82, 0, 0.2, wood_b, metal_d)

    export_glb("hideout_shack")


# ---------------------------------------------------------------------------
BUILDERS = {
    "house_a": house_a,
    "house_b": house_b,
    "shop_small": shop_small,
    "pharmacy": pharmacy,
    "electronics_shop": electronics_shop,
    "gun_shop": gun_shop,
    "hospital_block": hospital_block,
    "factory_warehouse": factory_warehouse,
    "mall_entrance": mall_entrance,
    "train_station": train_station,
    "farm_barn": farm_barn,
    "gas_station": gas_station,
    "hideout_shack": hideout_shack,
}

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv if argv else list(BUILDERS.keys())
    for n in names:
        if n not in BUILDERS:
            raise SystemExit(f"Edifício desconhecido: {n}")
        BUILDERS[n]()
    print("[zm] edifícios concluídos")
