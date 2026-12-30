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
                 make_mesh, rbox, tbox, profile_x, profile_y,
                 wall_front, window, door, flat_roof)


# ---------------------------------------------------------------------------
# Auxiliares arquitetónicos (Lote 3 — edifícios rurais e hub)
# ---------------------------------------------------------------------------
def _append_box(verts, faces, cx, cy, cz, sx, sy, sz, skip_face=None):
    """Acrescenta uma caixa (ou 5 faces se skip_face) às listas verts/faces."""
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
    for k, q in quads.items():
        if k != skip_face:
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
    wall_front("wall_front", W, 0.24, H, base_z, wood, D * 0.5 - 0.12, 1.04, 2.08, 0.0)
    box("wall_back", (W, 0.24, H), (0, -(D * 0.5 - 0.12), base_z + H * 0.5), wood)
    box("wall_l", (0.24, D - 0.48, H), (-(W * 0.5 - 0.12), 0, base_z + H * 0.5), wood)
    box("wall_r", (0.24, D - 0.48, H), (W * 0.5 - 0.12, 0, base_z + H * 0.5), wood)

    # Pilares de canto em madeira escura e frisos horizontais de acabamento
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"corner_{sx}_{sy}", (0.18, 0.18, H + 0.04),
                (sx * (W * 0.5 - 0.04), sy * (D * 0.5 - 0.04), base_z + H * 0.5), wood_trim)
    box("trim_base_f", (W + 0.08, 0.05, 0.10), (0, D * 0.5 + 0.01, base_z + 0.05), wood_trim)
    box("trim_base_b", (W + 0.08, 0.05, 0.10), (0, -(D * 0.5 + 0.01), base_z + 0.05), wood_trim)
    for tag, sx in (("l", -1), ("r", 1)):
        box(f"trim_base_{tag}", (0.05, D + 0.08, 0.10),
            (sx * (W * 0.5 + 0.01), 0, base_z + 0.05), wood_trim)

    # Degrau frontal + pequeno alpendre sobre a entrada (mantém Y <= 4.22)
    box("porch_deck", (2.15, 0.46, 0.22), (0, 3.93, 0.11), conc_l)
    box("porch_step", (1.50, 0.22, 0.11), (0, 4.11, 0.055), conc)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"porch_post_{tag}", (0.11, 0.11, 2.22), (sx * 0.86, 4.02, 1.33), wood_trim)
        box(f"porch_post_base_{tag}", (0.16, 0.16, 0.08), (sx * 0.86, 4.02, 0.26), conc)
    # Pala do alpendre (roof_ para desaparecer no cutaway!)
    rbox("roof_house_a_porch", (2.35, 0.78, 0.09), (0, 3.98, 2.55),
         roof, rot=(-math.radians(18.0), 0.0, 0.0))
    box("roof_house_a_porch_fascia", (2.38, 0.07, 0.12), (0, 4.35, 2.43), wood_trim)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        rbox(f"roof_house_a_porch_brace_{tag}", (0.08, 0.42, 0.08),
             (sx * 0.86, 3.85, 2.34), wood_trim, rot=(math.radians(38.0), 0.0, 0.0))

    # Porta com painéis reentrantes, puxador metálico e aplique de luz
    panel_door("door", 0.0, D * 0.5, base_z, 0.96, 2.04, +1.0,
               wood_trim, wood_board, chrome, lintel_m=wood_trim)
    box("porch_lamp_base", (0.10, 0.07, 0.18), (0.74, D * 0.5 + 0.035, 2.08), gutter)
    box("porch_lamp_glow", (0.08, 0.08, 0.12), (0.74, D * 0.5 + 0.07, 2.06), amber)

    # Janelas com peitoris, vergas, cruzetas, portadas e uma janela entabuada (PZ)
    for x in (-1.85, 1.85):
        detailed_window(f"win_f_{x:.1f}", x, D * 0.5, 1.72, 0.88, 0.96, "X", +1.0,
                        glass, wood_floor, sill_m=wood_trim, lintel_m=wood_trim,
                        shutter_m=wood_trim, muntins="cross")
        detailed_window(f"win_b_{x:.1f}", x, -D * 0.5, 1.72, 0.88, 0.96, "X", -1.0,
                        glass, wood_floor, sill_m=wood_trim, lintel_m=wood_trim,
                        muntins="cross")
    for y in (-1.75, 1.75):
        detailed_window(f"win_l_{y:.1f}", -W * 0.5, y, 1.72, 0.88, 0.96, "Y", -1.0,
                        glass, wood_floor, sill_m=wood_trim, lintel_m=wood_trim,
                        muntins="cross", boarded=(y > 0), board_m=wood_board)
        detailed_window(f"win_r_{y:.1f}", W * 0.5, y, 1.72, 0.88, 0.96, "Y", +1.0,
                        glass, wood_floor, sill_m=wood_trim, lintel_m=wood_trim,
                        shutter_m=wood_trim, muntins="cross")

    # Telhado de duas águas com empenas fechadas, beirais, cumeeira e caleiras
    z_eave, _ = gable_roof(
        "roof_house_a", W, D, top_z, peak_h=1.85, overhang_x=0.38, overhang_y=0.36,
        thick=0.16, roof_m=roof, gable_m=wood, trim_m=wood_trim, gutter_m=gutter,
    )

    # Tubo de queda da caleira no canto traseiro esquerdo
    cyl("downspout", 0.045, top_z - 0.35, (-2.97, -3.65, 0.25 + (top_z - 0.35) * 0.5),
        gutter, verts=6)
    for z_s in (1.0, 2.2):
        box(f"downspout_strap_{z_s:.1f}", (0.12, 0.12, 0.05), (-2.94, -3.65, z_s), gutter)
    rbox("roof_house_a_elbow", (0.44, 0.08, 0.08), (-3.18, -3.65, z_eave - 0.06),
         gutter, rot=(0.0, math.radians(-26.0), 0.0))

    # Chaminé de pedra/betão na traseira com remate e chapéu metálico (Y >= -4.15)
    cx, cy = 1.78, -3.87
    box("chimney_base", (0.66, 0.56, 1.35), (cx, cy, 0.675), conc)
    box("chimney_shaft", (0.56, 0.48, 3.15), (cx, cy, 1.35 + 1.575), conc_l)
    box("chimney_cap", (0.68, 0.60, 0.14), (cx, cy, 4.57), conc)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"chimney_leg_{sx}_{sy}", (0.04, 0.04, 0.24),
                (cx + sx * 0.22, cy + sy * 0.18, 4.76), gutter)
    tbox("chimney_hood", (0.66, 0.56), (0.14, 0.12), 0.16, (cx, cy, 4.86), gutter)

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

    W, D, H = 7.8, 9.6, 5.5
    base_z = 0.24
    top_z = base_z + H

    # Soco de betão + piso interior limpo (cutaway)
    box("slab", (8.10, 9.90, base_z), (0, 0, base_z * 0.5), conc_d)
    box("floor_wood", (W - 0.36, D - 0.36, 0.04), (0, 0, base_z + 0.02), wood_f)
    box("interior_runner", (1.4, 3.2, 0.016), (0, 2.6, base_z + 0.048), tarp)

    # Paredes 2 pisos em tijolo (vão de porta centrado em x=0, frente +Y)
    wall_front("wall_front", W, 0.28, H, base_z, brick, D * 0.5 - 0.14, 1.08, 2.16, 0.0)
    box("wall_back", (W, 0.28, H), (0, -(D * 0.5 - 0.14), base_z + H * 0.5), brick)
    box("wall_l", (0.28, D - 0.56, H), (-(W * 0.5 - 0.14), 0, base_z + H * 0.5), brick)
    box("wall_r", (0.28, D - 0.56, H), (W * 0.5 - 0.14, 0, base_z + H * 0.5), brick)

    # Pilastras de canto em tijolo escuro + cornija entre pisos + friso superior
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"pilaster_{sx}_{sy}", (0.32, 0.32, H),
                (sx * (W * 0.5 - 0.08), sy * (D * 0.5 - 0.08), base_z + H * 0.5), brick_d)
    box("floor_band", (W + 0.30, D + 0.30, 0.22), (0, 0, base_z + 2.75), conc)
    box("eave_band", (W + 0.22, D + 0.22, 0.16), (0, 0, top_z - 0.08), conc_d)

    # Pórtico e degraus à entrada (x=0, mantém Y <= 5.20)
    box("portico_deck", (2.20, 0.42, 0.22), (0, 4.99, 0.11), conc)
    box("portico_step", (1.60, 0.20, 0.11), (0, 5.10, 0.055), conc_d)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"portico_col_{tag}", (0.14, 0.14, 2.38), (sx * 0.94, 5.10, 1.41), conc)
        box(f"portico_cap_{tag}", (0.20, 0.20, 0.09), (sx * 0.94, 5.10, 2.60), conc_d)
    box("roof_house_b_portico", (2.36, 0.72, 0.18), (0, 5.06, 2.74), conc_d)
    box("roof_house_b_portico_cap", (2.46, 0.80, 0.07), (0, 5.06, 2.86), roof)

    # Porta de entrada trabalhada com vidro superior + candeeiro exterior
    panel_door("door", 0.0, D * 0.5, base_z, 1.0, 2.12, +1.0,
               door_m, conc_d, chrome, glass_m=glass, lintel_m=conc)
    box("lamp_bracket", (0.09, 0.12, 0.18), (0.76, D * 0.5 + 0.06, 2.16), gutter)
    box("lamp_bulb", (0.10, 0.10, 0.14), (0.76, D * 0.5 + 0.11, 2.12), amber)

    # Janelas nos 2 pisos (peitoris e vergas em betão, cruzetas e portadas na frente)
    for z_f in (1.76, 4.46):
        for x in (-2.38, 2.38):
            detailed_window(f"win_f_{z_f:.1f}_{x:.1f}", x, D * 0.5, z_f, 0.98, 1.12, "X", +1.0,
                            glass, conc_d, sill_m=conc, lintel_m=conc,
                            shutter_m=door_m, muntins="cross")
            detailed_window(f"win_b_{z_f:.1f}_{x:.1f}", x, -D * 0.5, z_f, 0.98, 1.12, "X", -1.0,
                            glass, conc_d, sill_m=conc, lintel_m=conc, muntins="v")
        for y in (-2.65, 2.65):
            detailed_window(f"win_l_{z_f:.1f}_{y:.1f}", -W * 0.5, y, z_f, 0.96, 1.10, "Y", -1.0,
                            glass, conc_d, sill_m=conc, lintel_m=conc, muntins="v")
            detailed_window(f"win_r_{z_f:.1f}_{y:.1f}", W * 0.5, y, z_f, 0.96, 1.10, "Y", +1.0,
                            glass, conc_d, sill_m=conc, lintel_m=conc, muntins="v")
    # Janela central do piso superior acima do pórtico
    detailed_window("win_f_center", 0.0, D * 0.5, 4.46, 0.90, 1.10, "X", +1.0,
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
    box("chimney_base", (0.64, 1.14, 3.05), (cx, cy, 1.525), brick_d)
    tbox("chimney_shoulder", (0.64, 1.14), (0.56, 0.86), 0.55, (cx, cy, 3.05), brick_d)
    box("chimney_shaft", (0.56, 0.86, 4.10), (cx, cy, 3.60 + 2.05), brick_d)
    box("chimney_cap", (0.66, 0.98, 0.16), (cx, cy, 7.78), conc)
    for i, dy in enumerate((-0.20, 0.20)):
        cyl(f"chimney_flue_{i}", 0.105, 0.36, (cx, cy + dy, 8.04), brick_l, verts=6)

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
    box("station_counter", (3.2, 0.65, 0.96), (-3.2, -3.55, base_z + 0.48), wood_d)
    box("station_counter_top", (3.32, 0.76, 0.08), (-3.2, -3.55, base_z + 1.00), conc)
    box("station_in_bench", (2.2, 0.46, 0.44), (3.2, -3.75, base_z + 0.22), wood)

    # Paredes de tijolo com pilastras nos cantos e soco/cinta
    wall_front("wall_front", W, 0.28, H, base_z, brick, y_front - 0.14, 2.04, 2.46, 0.0)
    box("wall_back", (W, 0.28, H), (0, y_back + 0.14, base_z + H * 0.5), brick)
    box("wall_l", (0.28, D - 0.56, H), (-(W * 0.5 - 0.14), cy, base_z + H * 0.5), brick)
    box("wall_r", (0.28, D - 0.56, H), (W * 0.5 - 0.14, cy, base_z + H * 0.5), brick)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"pilaster_{sx}_{sy}", (0.34, 0.34, H),
                (sx * (W * 0.5 - 0.08), cy + sy * (D * 0.5 - 0.08), base_z + H * 0.5), brick_d)
    box("plinth_band", (W + 0.14, D + 0.14, 0.45), (0, cy, base_z + 0.225), conc_d)

    # Porta dupla central (x=0, virada para a plataforma +Y)
    box("door_frame_l", (0.09, 0.12, 2.46), (-1.02, y_front + 0.02, base_z + 1.23), metal)
    box("door_frame_r", (0.09, 0.12, 2.46), (1.02, y_front + 0.02, base_z + 1.23), metal)
    box("door_frame_m", (0.07, 0.10, 2.42), (0.0, y_front + 0.02, base_z + 1.21), metal)
    box("door_lintel", (2.30, 0.16, 0.16), (0.0, y_front + 0.04, base_z + 2.52), conc)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        dx = sx * 0.49
        box(f"door_leaf_{tag}", (0.92, 0.07, 2.40), (dx, y_front - 0.02, base_z + 1.20), wood_d)
        box(f"door_glass_{tag}", (0.64, 0.085, 1.15), (dx, y_front - 0.01, base_z + 1.66), glass)
        box(f"door_bar_{tag}", (0.58, 0.06, 0.05), (dx, y_front + 0.045, base_z + 1.05), chrome)

    # Janelas da bilheteira / sala de espera (frente, trás e laterais)
    for x in (-3.75, 3.75):
        detailed_window(f"win_f_{x:.1f}", x, y_front, 1.88, 1.65, 1.38, "X", +1.0,
                        glass, metal, sill_m=conc, lintel_m=conc, muntins="multi")
        detailed_window(f"win_b_{x:.1f}", x, y_back, 1.88, 1.50, 1.28, "X", -1.0,
                        glass, metal, sill_m=conc, lintel_m=conc, muntins="v")
    # Porta de serviço traseira e janelas laterais
    box("back_door_frame", (1.20, 0.10, 2.22), (0, y_back - 0.02, base_z + 1.11), conc)
    box("back_door_leaf", (1.02, 0.08, 2.12), (0, y_back - 0.04, base_z + 1.06), wood_d)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        detailed_window(f"win_{tag}", sx * W * 0.5, cy, 1.88, 1.30, 1.25, "Y", sx,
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
        box(f"hay_bale_{i}", (1.35, 1.05, 0.64), (hx, hy, hz), hay)
    box("stall_rail_1", (0.10, 4.8, 0.12), (-2.3, 1.0, base_z + 0.95), wood_d)
    box("stall_rail_2", (0.10, 4.8, 0.12), (-2.3, 1.0, base_z + 0.48), wood_d)
    for py in (-1.3, 1.0, 3.3):
        box(f"stall_post_{py:.1f}", (0.14, 0.14, 1.25), (-2.3, py, base_z + 0.625), wood_d)

    # Paredes do celeiro vermelho (vão de porta central x=0, frente +Y)
    wall_front("wall_front", W, 0.28, H, base_z, red, hd - 0.14, 3.30, 3.28, 0.0)
    box("wall_back", (W, 0.28, H), (0, -(hd - 0.14), base_z + H * 0.5), red)
    box("wall_l", (0.28, D - 0.56, H), (-(hw - 0.14), 0, base_z + H * 0.5), red)
    box("wall_r", (0.28, D - 0.56, H), (hw - 0.14, 0, base_z + H * 0.5), red)

    # Molduras brancas gastas nos cantos e beirais
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"corner_trim_{sx}_{sy}", (0.24, 0.24, H + 0.04),
                (sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5), white)
    box("eave_trim_f", (W + 0.18, 0.08, 0.16), (0, hd + 0.02, top_z - 0.08), white)
    box("eave_trim_b", (W + 0.18, 0.08, 0.16), (0, -(hd + 0.02), top_z - 0.08), white)

    # Portas duplas de correr em madeira escura com traves em X bem visíveis + calha metálica
    box("door_track", (6.50, 0.14, 0.14), (0, hd + 0.12, base_z + 3.44), metal_d)
    for hx in (-1.45, -0.30, 0.30, 1.45):
        box(f"door_hanger_{hx:.2f}", (0.10, 0.08, 0.26), (hx, hd + 0.14, base_z + 3.30), metal_d)
    dw, dh = 1.62, 3.20
    diag_len = math.hypot(dw - 0.22, dh - 0.22)
    diag_ang = math.atan2(dh - 0.22, dw - 0.22)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        dx = sx * 0.85
        dz = base_z + dh * 0.5
        box(f"barn_door_{tag}", (dw, 0.10, dh), (dx, hd + 0.05, dz), wood_d)
        # Moldura branca da folha
        box(f"barn_door_ft_{tag}", (dw + 0.02, 0.04, 0.12), (dx, hd + 0.11, base_z + dh - 0.06), white)
        box(f"barn_door_fb_{tag}", (dw + 0.02, 0.04, 0.12), (dx, hd + 0.11, base_z + 0.06), white)
        for st, s2 in (("l", -1.0), ("r", 1.0)):
            box(f"barn_door_fs_{tag}_{st}", (0.12, 0.04, dh),
                (dx + s2 * (dw * 0.5 - 0.06), hd + 0.11, dz), white)
        # Traves em X (rbox)
        rbox(f"barn_door_x1_{tag}", (diag_len, 0.045, 0.12), (dx, hd + 0.115, dz),
             white, rot=(0.0, diag_ang, 0.0))
        rbox(f"barn_door_x2_{tag}", (diag_len, 0.045, 0.12), (dx, hd + 0.115, dz),
             white, rot=(0.0, -diag_ang, 0.0))

    # Porta de serviço traseira + janelas laterais com caixilhos brancos
    box("back_door_frame", (2.10, 0.10, 2.50), (0, -(hd + 0.02), base_z + 1.25), white)
    box("back_door_leaf", (1.90, 0.08, 2.40), (0, -(hd + 0.04), base_z + 1.20), wood_d)
    box("back_door_mid", (0.08, 0.06, 2.40), (0, -(hd + 0.07), base_z + 1.20), white)
    for y in (-4.0, 0.0, 4.0):
        detailed_window(f"win_l_{y:.1f}", -hw, y, 2.25, 1.05, 1.05, "Y", -1.0,
                        glass, white, sill_m=white, lintel_m=white, muntins="cross")
    # Parede +X só tem janelas fora da ligação do silo (silo está em y=-3.0)
    for y in (0.6, 4.2):
        detailed_window(f"win_r_{y:.1f}", hw, y, 2.25, 1.05, 1.05, "Y", +1.0,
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
    lv, lf = [], []
    for dx in (-0.20, 0.20):
        _append_box(lv, lf, sx + dx, sy + 2.25, 4.05, 0.05, 0.05, 7.45)
    for rz_l in (1.1, 2.3, 3.5, 4.7, 5.9, 7.1):
        _append_box(lv, lf, sx, sy + 2.25, rz_l, 0.42, 0.04, 0.04, skip_face="-Y")
    make_mesh("silo_ladder", lv, lf, mat_ref=metal_d)
    # Ligação curta entre celeiro e silo
    box("silo_connector", (1.35, 1.65, 2.55), (5.35, sy, base_z + 1.275), red)
    box("silo_connector_roof", (1.45, 1.80, 0.14), (5.35, sy, base_z + 2.60), roof)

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
    box("kiosk_counter", (2.30, 0.65, 0.96), (-1.20, -3.95, base_z + 0.48), wood_d)
    box("kiosk_counter_top", (2.40, 0.74, 0.07), (-1.20, -3.95, base_z + 1.00), conc)
    box("kiosk_shelf", (1.85, 0.42, 1.72), (1.65, -4.92, base_z + 0.86), metal)

    # Paredes do quiosque (vão de porta centrado em x=0)
    wall_front("wall_front", kw, 0.28, kh, base_z, wall, y_kf - 0.14, 1.44, 2.26, 0.0)
    box("wall_back", (kw, 0.28, kh), (0, y_kb + 0.14, base_z + kh * 0.5), wall)
    box("wall_l", (0.28, kd - 0.56, kh), (-(kw * 0.5 - 0.14), ky, base_z + kh * 0.5), wall)
    box("wall_r", (0.28, kd - 0.56, kh), (kw * 0.5 - 0.14, ky, base_z + kh * 0.5), wall)
    # Rodapé de betão à volta do quiosque
    box("kiosk_plinth_b", (kw + 0.08, 0.08, 0.55), (0, y_kb - 0.02, base_z + 0.275), conc)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"kiosk_plinth_{tag}", (0.08, kd + 0.08, 0.55),
            (sx * (kw * 0.5 + 0.02), ky, base_z + 0.275), conc)

    # Porta envidraçada com barra antipânico
    box("door_frame_l", (0.08, 0.10, 2.26), (-0.70, y_kf + 0.01, base_z + 1.13), metal)
    box("door_frame_r", (0.08, 0.10, 2.26), (0.70, y_kf + 0.01, base_z + 1.13), metal)
    box("door_frame_t", (1.48, 0.12, 0.10), (0.0, y_kf + 0.01, base_z + 2.26), metal)
    box("door_glass", (1.28, 0.05, 1.80), (0.0, y_kf - 0.01, base_z + 1.28), glass)
    box("door_kick", (1.32, 0.08, 0.38), (0.0, y_kf - 0.01, base_z + 0.19), metal)
    box("door_panic_bar", (1.08, 0.07, 0.06), (0.0, y_kf + 0.04, base_z + 1.02), chrome)

    # Montras amplas com divisórias metálicas
    for x in (-1.92, 1.92):
        detailed_window(f"win_{x:.1f}", x, y_kf, 1.62, 1.64, 1.66, "X", +1.0,
                        glass, metal, sill_m=conc, lintel_m=metal, muntins="v")
    # Janela lateral + porta técnica e quadro elétrico atrás
    detailed_window("win_side_l", -kw * 0.5, ky + 0.3, 1.75, 1.25, 1.05, "Y", -1.0,
                    glass, metal, sill_m=conc, lintel_m=metal, muntins="v")
    box("back_service_door", (1.0, 0.08, 2.05), (1.3, y_kb - 0.03, base_z + 1.025), metal)
    box("electric_box", (0.55, 0.16, 0.72), (-1.4, y_kb - 0.08, base_z + 1.45), metal_l)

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
    wall_front("wall_front", W, 0.20, H, base_z, wood, hd - 0.10, 0.96, 1.94, 0.0)
    box("wall_back", (W, 0.20, H), (0, -(hd - 0.10), base_z + H * 0.5), wood)
    box("wall_l", (0.20, D - 0.40, H), (-(hw - 0.10), 0, base_z + H * 0.5), wood)
    box("wall_r", (0.20, D - 0.40, H), (hw - 0.10, 0, base_z + H * 0.5), wood)

    # Estrutura de postes de madeira escura nos cantos e vigas horizontais
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"post_{sx}_{sy}", (0.18, 0.18, H + 0.04),
                (sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5), wood_d)
    box("wall_plate_f", (W + 0.06, 0.12, 0.10), (0, hd + 0.01, top_z - 0.05), wood_d)
    box("wall_plate_b", (W + 0.06, 0.12, 0.10), (0, -(hd + 0.01), top_z - 0.05), wood_d)

    # Remendos improvisados de chapa metálica nas paredes
    box("patch_f", (0.95, 0.04, 1.15), (-1.22, hd + 0.025, base_z + 0.85), metal)
    box("patch_l", (0.04, 1.35, 1.05), (-(hw + 0.025), -1.10, base_z + 1.05), rust)
    box("patch_b", (1.25, 0.04, 0.95), (0.75, -(hd + 0.025), base_z + 0.95), metal)

    # Porta de madeira com trava em Z e ferragens + degrau de palete à entrada (x=0)
    dw, dh = 0.90, 1.90
    box("door_frame_l", (0.08, 0.09, dh), (-0.48, hd + 0.01, base_z + dh * 0.5), wood_d)
    box("door_frame_r", (0.08, 0.09, dh), (0.48, hd + 0.01, base_z + dh * 0.5), wood_d)
    box("door_frame_t", (1.08, 0.10, 0.09), (0.0, hd + 0.02, base_z + dh + 0.045), wood_d)
    box("door_leaf", (dw, 0.07, dh - 0.02), (0, hd - 0.02, base_z + dh * 0.5), wood_b)
    box("door_rail_t", (dw - 0.06, 0.04, 0.11), (0, hd + 0.025, base_z + dh - 0.24), wood_d)
    box("door_rail_b", (dw - 0.06, 0.04, 0.11), (0, hd + 0.025, base_z + 0.24), wood_d)
    rbox("door_zbrace", (1.42, 0.04, 0.11), (0, hd + 0.025, base_z + dh * 0.5),
         wood_d, rot=(0.0, math.radians(60.0), 0.0))
    box("door_handle", (0.04, 0.07, 0.13), (0.34, hd + 0.045, base_z + 0.95), chrome)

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
    detailed_window("win_l", -hw, 0.45, 1.48, 0.76, 0.66, "Y", -1.0,
                    glass, wood_d, sill_m=wood_d, lintel_m=wood_d, muntins="v")
    detailed_window("win_r", hw, 0.45, 1.48, 0.76, 0.66, "Y", +1.0,
                    glass, wood_d, sill_m=wood_d, lintel_m=wood_d,
                    muntins=None, boarded=True, board_m=wood_l)
    detailed_window("win_b", -0.65, -hd, 1.52, 0.64, 0.52, "X", -1.0,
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
