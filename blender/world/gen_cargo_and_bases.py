"""Gera os 10 assets do Lote 21 (6 Cargo + 2 Estações Incrementais + 2 Bases T1/T3):
    blender --background --python blender/world/gen_cargo_and_bases.py
    blender --background --python blender/world/gen_cargo_and_bases.py -- cargo_safe trailer_base

Convenções:
- 1 unidade Blender = 1 metro, origem centrada na base, chão em z = 0 (minY = 0.0000 em glTF).
- Frente virada para +Y em Blender (-Z em glTF).
- Low-poly flat shading, Principled BSDF sem texturas, paleta sombria coerente com lib.py.
- 0 nós 'roof*' nos 6 Cargo e 2 estações.
- Nas 2 bases: roof* (cobertura/AC/solares/antenas), wall_ext_* (envolvente exterior),
  interior_* (mobiliário/divisórias interiores), stair_ext_* (escadas exteriores), floor_* (piso).
"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402
from lib import (  # noqa: E402
    _rgb,
    reset_scene,
    mat,
    export_glb,
    box,
    cyl,
    cone,
    make_mesh,
    rbox,
    tbox,
    profile_x,
    profile_y,
    flat_roof,
)
from gen_buildings import _append_box, wall_quad  # noqa: E402
from gen_props import strut  # noqa: E402

HALF_PI = math.pi * 0.5
TWO_PI = math.pi * 2.0


# ---------------------------------------------------------------------------
# Materiais locais (sem modificar lib.py)
# ---------------------------------------------------------------------------
def local_mat(name, hex_rgb, rough=0.85, metal=0.0, emission=None, emission_strength=0.0):
    """Cria ou reutiliza um material Principled BSDF local com cor hex sRGB."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    m = bpy.data.materials.new(name)
    if not m.use_nodes:
        m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = _rgb(hex_rgb)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emission is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = _rgb(emission)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return m


# ---------------------------------------------------------------------------
# Auxiliares geométricos reutilizáveis
# ---------------------------------------------------------------------------
def rod(name, p1, p2, r, mat_ref, verts=6):
    """Cilindro exatamente entre p1 e p2."""
    v1, v2 = Vector(p1), Vector(p2)
    d = v2 - v1
    length = d.length
    if length < 1e-5:
        return None
    rot = d.to_track_quat("Z", "Y").to_euler()
    return cyl(name, r, length, tuple((v1 + v2) * 0.5), mat_ref, verts=verts, rot=tuple(rot))


def _append_octa(verts, faces, cx, cy, cz, rx, ry, rz):
    """Acrescenta um octaedro facetado (8 tris) para botões/gemas/flores."""
    b = len(verts)
    verts.extend([
        (cx, cy, cz + rz),
        (cx + rx, cy, cz),
        (cx, cy + ry, cz),
        (cx - rx, cy, cz),
        (cx, cy - ry, cz),
        (cx, cy, cz - rz),
    ])
    faces.extend([
        (b + 0, b + 1, b + 2), (b + 0, b + 2, b + 3),
        (b + 0, b + 3, b + 4), (b + 0, b + 4, b + 1),
        (b + 5, b + 2, b + 1), (b + 5, b + 3, b + 2),
        (b + 5, b + 4, b + 3), (b + 5, b + 1, b + 4),
    ])


def _append_leaflet(verts, faces, origin, fwd, right, up, length, width, droop=0.015):
    """Folha pontiaguda de canábis em losango arqueado (2 tris) para silhueta serrilhada."""
    o = Vector(origin)
    f = fwd.normalized()
    r = right.normalized()
    u = up.normalized()
    p0 = o
    p1 = o + f * (length * 0.42) - r * (width * 0.50) + u * (width * 0.10)
    p2 = o + f * (length * 0.42) + r * (width * 0.50) + u * (width * 0.10)
    p3 = o + f * length - u * droop
    b = len(verts)
    verts.extend([tuple(p) for p in (p0, p1, p2, p3)])
    faces.extend([
        (b + 0, b + 1, b + 3),
        (b + 0, b + 3, b + 2),
    ])


def add_cannabis_fan(verts, faces, base_pt, yaw, pitch, scale=1.0, num_leaflets=5):
    """Acrescenta uma folha palmada de canábis (3 ou 5 folíolos irradiados em leque)."""
    origin = Vector(base_pt)
    rot_m = Euler((pitch, 0.0, yaw), "XYZ").to_matrix()
    spread = [(-0.88, 0.54, 0.58), (-0.44, 0.80, 0.78), (0.0, 1.00, 0.92),
              (0.44, 0.80, 0.78), (0.88, 0.54, 0.58)]
    if num_leaflets == 3:
        spread = [(-0.62, 0.72, 0.74), (0.0, 1.00, 0.92), (0.62, 0.72, 0.74)]
    for ang, l_mul, w_mul in spread:
        local_f = Vector((math.sin(ang), math.cos(ang), 0.0))
        local_r = Vector((math.cos(ang), -math.sin(ang), 0.0))
        local_u = Vector((0.0, 0.0, 1.0))
        fwd = rot_m @ local_f
        right = rot_m @ local_r
        up = rot_m @ local_u
        _append_leaflet(
            verts, faces,
            origin + fwd * (0.005 * scale),
            fwd, right, up,
            length=0.130 * scale * l_mul,
            width=0.032 * scale * w_mul,
            droop=0.020 * scale * l_mul,
        )


def loft_rings(name, rings, mat_ref, cap_bottom=True, cap_top=True):
    """Superfície fechada a partir de uma lista de anéis com o mesmo nº de pontos."""
    n = len(rings[0])
    verts = []
    for ring in rings:
        verts.extend(ring)
    faces = []
    for r in range(len(rings) - 1):
        base0 = r * n
        base1 = (r + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((base0 + i, base0 + j, base1 + j, base1 + i))
    if cap_bottom:
        faces.append(tuple(range(n - 1, -1, -1)))
    if cap_top:
        top0 = (len(rings) - 1) * n
        faces.append(tuple(range(top0, top0 + n)))
    return make_mesh(name, verts, faces, mat_ref=mat_ref, triangulate_ngons=True)


def finish_module(name):
    """Junta as malhas ainda não agrupadas num único nó glTF com nome exato."""
    parts = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.get("assembled")]
    if not parts:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    module = bpy.context.active_object
    for v in module.data.vertices:
        if abs(v.co.z) < 1e-6:
            v.co.z = 0.0
    module.name = name
    module["assembled"] = True
    return module


def snap_min_z_to_zero():
    """Garante min_z == 0.0000 exato no conjunto de malhas da cena."""
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        return
    min_z = min((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices)
    if abs(min_z) > 1e-7:
        for o in meshes:
            o.location.z -= min_z
        bpy.ops.object.select_all(action="DESELECT")
        for o in meshes:
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
            o.select_set(False)
    for o in meshes:
        for v in o.data.vertices:
            if abs(v.co.z) < 1e-6:
                v.co.z = 0.0


# ---------------------------------------------------------------------------
# Auxiliares arquitetónicos locais (para trailer_base e mansion_base)
# ---------------------------------------------------------------------------
def detailed_window(prefix, x, y, z, w, h, along, side, glass_m, frame_m,
                    sill_m=None, lintel_m=None, muntins="cross"):
    sm = sill_m or frame_m
    lm = lintel_m or frame_m
    jamb = 0.075
    back_face = ("-Y" if side > 0 else "+Y") if along == "X" else ("-X" if side > 0 else "+X")

    def add_bar(vl, fl, along_off, norm_off, z_off, span, depth, height):
        if along == "X":
            _append_box(vl, fl, x + along_off, y + side * norm_off, z + z_off,
                        span, depth, height, skip_face=back_face)
        else:
            _append_box(vl, fl, x + side * norm_off, y + along_off, z + z_off,
                        depth, span, height, skip_face=back_face)

    if along == "X":
        wall_quad(f"{prefix}_glass", x, y + side * 0.022, z, w, h, "X", side, glass_m)
    else:
        wall_quad(f"{prefix}_glass", x + side * 0.022, y, z, w, h, "Y", side, glass_m)

    fv, ff = [], []
    for sgn in (-1.0, 1.0):
        add_bar(fv, ff, sgn * (w * 0.5 + jamb * 0.5), 0.032, 0.0, jamb, 0.065, h)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)

    def add_muntin(tag, along_off, z_off, mw, mh):
        if along == "X":
            wall_quad(f"{prefix}_{tag}", x + along_off, y + side * 0.028, z + z_off, mw, mh, "X", side, frame_m)
        else:
            wall_quad(f"{prefix}_{tag}", x + side * 0.028, y + along_off, z + z_off, mw, mh, "Y", side, frame_m)

    if muntins == "cross":
        add_muntin("mv", 0.0, 0.0, 0.04, h - 0.01)
        add_muntin("mh", 0.0, 0.0, w - 0.01, 0.04)
    elif muntins == "v":
        add_muntin("mv", 0.0, 0.0, 0.04, h - 0.01)
    elif muntins == "multi":
        for off in (-w * 0.25, w * 0.25):
            add_muntin(f"mv_{off:.2f}", off, 0.0, 0.04, h - 0.01)
        add_muntin("mh", 0.0, 0.05, w - 0.01, 0.04)

    sv, sf = [], []
    add_bar(sv, sf, 0.0, 0.048, -(h * 0.5 + 0.045), w + jamb * 2 + 0.12, 0.10, 0.09)
    if sm == lm:
        add_bar(sv, sf, 0.0, 0.042, h * 0.5 + 0.055, w + jamb * 2 + 0.10, 0.085, 0.11)
        make_mesh(f"{prefix}_trim", sv, sf, mat_ref=sm)
    else:
        make_mesh(f"{prefix}_sill", sv, sf, mat_ref=sm)
        lv, lf = [], []
        add_bar(lv, lf, 0.0, 0.042, h * 0.5 + 0.055, w + jamb * 2 + 0.10, 0.085, 0.11)
        make_mesh(f"{prefix}_lintel", lv, lf, mat_ref=lm)


def panel_door(prefix, x, y_face, base_z, w, h, side, door_m, frame_m,
               handle_m, glass_m=None, lintel_m=None, double=False):
    lm = lintel_m or frame_m
    jamb = 0.085
    box(f"{prefix}_thresh", (w + jamb * 2 + 0.08, 0.14, 0.05),
        (x, y_face + side * 0.03, base_z + 0.025), lm)
    for tag, sgn in (("jl", -1.0), ("jr", 1.0)):
        box(f"{prefix}_{tag}", (jamb, 0.10, h),
            (x + sgn * (w * 0.5 + jamb * 0.5), y_face + side * 0.02, base_z + h * 0.5), frame_m)
    box(f"{prefix}_head", (w + jamb * 2 + 0.14, 0.13, 0.13),
        (x, y_face + side * 0.03, base_z + h + 0.065), lm)
    box(f"{prefix}_leaf", (w, 0.08, h - 0.02),
        (x, y_face - side * 0.03, base_z + h * 0.5), door_m)
    if double:
        box(f"{prefix}_center_seam", (0.04, 0.03, h - 0.04),
            (x, y_face + side * 0.020, base_z + h * 0.5), frame_m)
        for tag, sgn in (("l", -1.0), ("r", 1.0)):
            lx = x + sgn * (w * 0.25)
            pw = w * 0.34
            box(f"{prefix}_pan_lo_{tag}", (pw, 0.03, h * 0.32),
                (lx, y_face + side * 0.022, base_z + h * 0.26), frame_m)
            if glass_m:
                box(f"{prefix}_lite_f_{tag}", (pw + 0.04, 0.032, h * 0.34),
                    (lx, y_face + side * 0.020, base_z + h * 0.70), frame_m)
                box(f"{prefix}_lite_g_{tag}", (pw - 0.04, 0.038, h * 0.28),
                    (lx, y_face + side * 0.025, base_z + h * 0.70), glass_m)
            box(f"{prefix}_handle_{tag}", (0.035, 0.08, 0.18),
                (x + sgn * 0.09, y_face + side * 0.048, base_z + 1.04), handle_m)
    else:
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
        box(f"{prefix}_handle", (0.04, 0.08, 0.14),
            (x + w * 0.36, y_face + side * 0.045, base_z + 0.98), handle_m)


def perimeter_band(name, size, loc, material):
    w, d, h = size
    x, y, z = loc
    v, f = [], []
    for side in (-1, 1):
        _append_box(v, f, x, y + side * (d * 0.5 - 0.12), z, w, 0.24, h)
        _append_box(v, f, x + side * (w * 0.5 - 0.12), y, z, 0.24, d - 0.48, h)
    make_mesh(name, v, f, mat_ref=material)


def gable_roof(prefix, w, d, wall_top_z, peak_h, overhang_x, overhang_y, thick,
               roof_m, gable_m, trim_m, gutter_m=None, center=(0.0, 0.0), along_x=False):
    cx, cy = center
    if along_x:
        # Cumeeira ao longo de X (águas caem em +Y e -Y)
        hd = d * 0.5
        ey = hd + overhang_y
        slope = peak_h / hd
        thick_v = thick * math.hypot(1.0, slope)
        z_r_in = wall_top_z + peak_h
        z_r_out = z_r_in + thick_v
        z_e_in = wall_top_z - slope * overhang_y
        z_e_out = z_e_in + thick_v
        len_x = w + 2.0 * overhang_x
        g_pts = [(cy - hd, wall_top_z), (cy + hd, wall_top_z), (cy, z_r_in + 0.02)]
        profile_x(f"{prefix}_gable_l", g_pts, 0.26, x_center=cx - w * 0.5 + 0.13, mat_ref=gable_m)
        profile_x(f"{prefix}_gable_r", g_pts, 0.26, x_center=cx + w * 0.5 - 0.13, mat_ref=gable_m)
        f_pts = [(cy, z_r_in), (cy + ey, z_e_in), (cy + ey, z_e_out), (cy, z_r_out)]
        b_pts = [(cy - ey, z_e_in), (cy, z_r_in), (cy, z_r_out), (cy - ey, z_e_out)]
        profile_x(f"{prefix}_slope_f", f_pts, len_x, x_center=cx, mat_ref=roof_m)
        profile_x(f"{prefix}_slope_b", b_pts, len_x, x_center=cx, mat_ref=roof_m)
        box(f"{prefix}_ridge", (len_x + 0.06, 0.24, 0.14), (cx, cy, z_r_out + 0.04), trim_m)
        z_e_mid = 0.5 * (z_e_in + z_e_out)
        for tag, sgn in (("fascia_b", -1.0), ("fascia_f", 1.0)):
            box(f"{prefix}_{tag}", (len_x + 0.02, 0.06, thick_v + 0.04),
                (cx, cy + sgn * (ey + 0.02), z_e_mid), trim_m)
        if gutter_m:
            for tag, sgn in (("gutter_b", -1.0), ("gutter_f", 1.0)):
                box(f"{prefix}_{tag}", (len_x + 0.04, 0.11, 0.10),
                    (cx, cy + sgn * (ey + 0.09), z_e_in + 0.03), gutter_m)
        return z_e_in, z_r_out
    else:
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
        g_pts = [(cx - hw, wall_top_z), (cx + hw, wall_top_z), (cx, z_r_in + 0.02)]
        profile_y(f"{prefix}_gable_f", g_pts, 0.26, y_center=cy + hd - 0.13, mat_ref=gable_m)
        profile_y(f"{prefix}_gable_b", g_pts, 0.26, y_center=cy - hd + 0.13, mat_ref=gable_m)
        l_pts = [(cx - ex, z_e_in), (cx, z_r_in), (cx, z_r_out), (cx - ex, z_e_out)]
        r_pts = [(cx, z_r_in), (cx + ex, z_e_in), (cx + ex, z_e_out), (cx, z_r_out)]
        profile_y(f"{prefix}_slope_l", l_pts, len_y, y_center=cy, mat_ref=roof_m)
        profile_y(f"{prefix}_slope_r", r_pts, len_y, y_center=cy, mat_ref=roof_m)
        box(f"{prefix}_ridge", (0.24, len_y + 0.06, 0.14), (cx, cy, z_r_out + 0.04), trim_m)
        z_e_mid = 0.5 * (z_e_in + z_e_out)
        for tag, sgn in (("fascia_l", -1.0), ("fascia_r", 1.0)):
            box(f"{prefix}_{tag}", (0.06, len_y + 0.02, thick_v + 0.04),
                (cx + sgn * (ex + 0.02), cy, z_e_mid), trim_m)
        if gutter_m:
            for tag, sgn in (("gutter_l", -1.0), ("gutter_r", 1.0)):
                box(f"{prefix}_{tag}", (0.11, len_y + 0.04, 0.10),
                    (cx + sgn * (ex + 0.09), cy, z_e_in + 0.03), gutter_m)
        return z_e_in, z_r_out


def build_potted_weed_plant(prefix, cx, cy, base_z, scale=1.0, yaw_off=0.0,
                            with_stakes=True, dense=True):
    """Constrói uma planta de canábis em vaso plástico industrial com estacas e flores.
    Usado tanto em cargo_weed_plant como nos 4 slots de grow_table."""
    pot_m = local_mat("weed_pot_dark", "1e2124", rough=0.84)
    pot_rim_m = local_mat("weed_pot_rim", "2a2e32", rough=0.80)
    soil_m = mat("soil", "soil", rough=0.95)
    stem_m = local_mat("weed_stem", "45592b", rough=0.88)
    leaf_a = local_mat("weed_leaf_a", "366e2f", rough=0.82)
    leaf_b = local_mat("weed_leaf_b", "48853a", rough=0.80)
    bud_g = local_mat("weed_bud_green", "538f40", rough=0.86)
    bud_p = local_mat("weed_bud_purple", "63396e", rough=0.86)
    pistil_m = local_mat("weed_pistil", "bd7228", rough=0.84)
    bamboo_m = local_mat("bamboo_stake", "9e854d", rough=0.84)
    tie_m = local_mat("plant_tie", "2c3b28", rough=0.88)

    s = scale
    # 1) Vaso plástico escuro com corpo cónico e rebordo largo
    pot_h = 0.255 * s
    pv = 8 if dense else 6
    cone(f"{prefix}_pot_body", 0.126 * s, 0.174 * s, pot_h,
         (cx, cy, base_z + pot_h * 0.5), pot_m, verts=pv)
    if dense:
        cyl(f"{prefix}_pot_rim", 0.184 * s, 0.032 * s,
            (cx, cy, base_z + pot_h - 0.004 * s), pot_rim_m, verts=pv)
        for i in range(4):
            ang = yaw_off + i * HALF_PI + 0.35
            rx = cx + math.cos(ang) * 0.150 * s
            ry = cy + math.sin(ang) * 0.150 * s
            rbox(f"{prefix}_pot_rib_{i}", (0.016 * s, 0.022 * s, 0.19 * s),
                 (rx, ry, base_z + 0.135 * s), pot_rim_m, rot=(0.0, 0.0, ang))
    else:
        # Rebordo superior de 6 lados em caixa simples (poupa tris nos 4 slots)
        cyl(f"{prefix}_pot_rim", 0.184 * s, 0.028 * s,
            (cx, cy, base_z + pot_h - 0.004 * s), pot_rim_m, verts=6)
    # Terra escura com pequeno relevo no topo
    soil_z = base_z + pot_h - 0.016 * s
    if dense:
        cyl(f"{prefix}_soil", 0.165 * s, 0.026 * s, (cx, cy, soil_z), soil_m, verts=pv)
        cone(f"{prefix}_soil_mound", 0.112 * s, 0.03 * s, 0.024 * s,
             (cx, cy, soil_z + 0.017 * s), soil_m, verts=6)
    else:
        # Disco poligonal plano no topo do vaso (4 tris)
        sv_d = [(cx + 0.165 * s * math.cos(TWO_PI * i / pv),
                 cy + 0.165 * s * math.sin(TWO_PI * i / pv), soil_z + 0.010 * s) for i in range(pv)]
        make_mesh(f"{prefix}_soil", sv_d, [tuple(range(pv))], mat_ref=soil_m, triangulate_ngons=True)

    # 2) Caule principal articulado + ramos laterais
    p0 = Vector((cx, cy, soil_z + 0.005 * s))
    p1 = Vector((cx + 0.007 * s, cy - 0.004 * s, base_z + 0.44 * s))
    p2 = Vector((cx - 0.005 * s, cy + 0.006 * s, base_z + 0.66 * s))
    p3 = Vector((cx + 0.002 * s, cy - 0.002 * s, base_z + 0.86 * s))
    if dense:
        rod(f"{prefix}_stem_0", p0, p1, 0.016 * s, stem_m, verts=5)
        rod(f"{prefix}_stem_1", p1, p2, 0.013 * s, stem_m, verts=5)
        rod(f"{prefix}_stem_2", p2, p3, 0.010 * s, stem_m, verts=5)
    else:
        cone(f"{prefix}_stem_0", 0.016 * s, 0.008 * s, (p3.z - p0.z),
             (cx, cy, 0.5 * (p0.z + p3.z)), stem_m, verts=4)

    # 2 estacas de bambu espetadas na terra e atadas ao caule
    if with_stakes:
        for idx, (dx0, dy0, dx1, dy1, h_top) in enumerate((
            (-0.088, -0.055, -0.052, -0.035, 0.83),
            (0.082, 0.052, 0.048, 0.032, 0.77),
        )):
            c_a, s_a = math.cos(yaw_off), math.sin(yaw_off)
            bx0 = cx + (dx0 * c_a - dy0 * s_a) * s
            by0 = cy + (dx0 * s_a + dy0 * c_a) * s
            bx1 = cx + (dx1 * c_a - dy1 * s_a) * s
            by1 = cy + (dx1 * s_a + dy1 * c_a) * s
            rod(f"{prefix}_bamboo_{idx}", (bx0, by0, soil_z - 0.01 * s),
                (bx1, by1, base_z + h_top * s), 0.009 * s, bamboo_m, verts=4)
            for t_h in (0.48, 0.66):
                t_frac = (t_h - 0.24) / (h_top - 0.24)
                mx = bx0 + (bx1 - bx0) * t_frac
                my = by0 + (by1 - by0) * t_frac
                rod(f"{prefix}_tie_{idx}_{t_h:.2f}",
                    (mx, my, base_z + t_h * s),
                    (cx, cy, base_z + t_h * s), 0.006 * s, tie_m, verts=4)

    # Ramos laterais e recolha de folhas/flores
    lv_a, lf_a = [], []
    lv_b, lf_b = [], []
    bv_g, bf_g = [], []
    bv_p, bf_p = [], []
    pv_o, pf_o = [], []

    tiers = [
        # (z_start, z_tip, radius_out, angles, fan_scale, has_bud)
        (0.36, 0.45, 0.118, (0.2, 1.45, 2.75, 4.05, 5.25), 1.08, False),
        (0.50, 0.61, 0.122, (0.75, 2.00, 3.30, 4.55, 5.80), 0.98, True),
        (0.65, 0.74, 0.095, (0.15, 1.70, 3.25, 4.80), 0.80, True),
        (0.76, 0.84, 0.062, (0.90, 2.95, 5.05), 0.60, True),
    ]
    if not dense:
        # Versão compacta e frondosa para os 4 slots da grow_table (~190 tris cada)
        tiers = [
            (0.38, 0.48, 0.115, (0.3, 2.4, 4.5), 1.15, False),
            (0.55, 0.66, 0.105, (1.35, 3.45, 5.55), 1.02, True),
            (0.71, 0.80, 0.070, (0.6, 3.7), 0.82, True),
        ]

    for t_i, (zs, zt, rad, angles, f_sc, has_bud) in enumerate(tiers):
        for a_i, ang0 in enumerate(angles):
            ang = ang0 + yaw_off
            b_start = (cx, cy, base_z + zs * s)
            tip_x = cx + math.cos(ang) * rad * s
            tip_y = cy + math.sin(ang) * rad * s
            tip_z = base_z + zt * s
            b_tip = (tip_x, tip_y, tip_z)
            if dense:
                rod(f"{prefix}_br_{t_i}_{a_i}", b_start, b_tip, 0.0065 * s, stem_m, verts=4)

            fan_yaw = ang - HALF_PI
            fan_pitch = -0.24 - 0.05 * t_i
            use_b = ((t_i + a_i) % 2 == 1)
            n_lf = 5 if (dense or t_i < 2) else 3
            add_cannabis_fan(
                lv_b if use_b else lv_a,
                lf_b if use_b else lf_a,
                b_tip, fan_yaw, fan_pitch, scale=f_sc * s, num_leaflets=n_lf,
            )

            if has_bud:
                if dense:
                    _append_octa(bv_g, bf_g, tip_x, tip_y, tip_z + 0.018 * s,
                                 0.024 * s, 0.024 * s, 0.042 * s)
                    _append_octa(bv_p, bf_p,
                                 tip_x + math.cos(ang) * 0.010 * s,
                                 tip_y + math.sin(ang) * 0.010 * s,
                                 tip_z + 0.026 * s,
                                 0.018 * s, 0.018 * s, 0.030 * s)
                elif t_i == 1:
                    _append_octa(bv_g, bf_g, tip_x, tip_y, tip_z + 0.018 * s,
                                 0.026 * s, 0.026 * s, 0.044 * s)

    # Cola principal no topo da planta (ponto focal inconfundível)
    top_x, top_y, top_z = p3.x, p3.y, p3.z
    top_buds = ((0.01, 0.042, 0.058), (0.048, 0.032, 0.048), (0.080, 0.020, 0.034)) if dense else ((0.02, 0.040, 0.062),)
    for dz, r_xy, r_z in top_buds:
        _append_octa(bv_g, bf_g, top_x, top_y, top_z + dz * s, r_xy * s, r_xy * s, r_z * s)
    n_p = 4 if dense else 2
    for k in range(n_p):
        ka = yaw_off + k * (TWO_PI / n_p) + 0.4
        _append_octa(bv_p, bf_p,
                     top_x + math.cos(ka) * 0.020 * s,
                     top_y + math.sin(ka) * 0.020 * s,
                     top_z + (0.024 + 0.014 * (k % 2)) * s,
                     0.021 * s, 0.021 * s, 0.032 * s)
    if dense:
        for k in range(3):
            ka = yaw_off + k * (TWO_PI / 3.0)
            _append_octa(pv_o, pf_o,
                         top_x + math.cos(ka) * 0.014 * s,
                         top_y + math.sin(ka) * 0.014 * s,
                         top_z + (0.055 + 0.012 * k) * s,
                         0.008 * s, 0.008 * s, 0.016 * s)
        for k in range(3):
            add_cannabis_fan(lv_b, lf_b, (top_x, top_y, top_z - 0.02 * s),
                             yaw_off + k * (TWO_PI / 3.0), -0.18, scale=0.45 * s, num_leaflets=3)

    if lv_a:
        make_mesh(f"{prefix}_leaves_a", lv_a, lf_a, mat_ref=leaf_a)
    if lv_b:
        make_mesh(f"{prefix}_leaves_b", lv_b, lf_b, mat_ref=leaf_b)
    if bv_g:
        make_mesh(f"{prefix}_buds_green", bv_g, bf_g, mat_ref=bud_g)
    if bv_p:
        make_mesh(f"{prefix}_buds_purple", bv_p, bf_p, mat_ref=bud_p)
    if pv_o:
        make_mesh(f"{prefix}_pistils", pv_o, pf_o, mat_ref=pistil_m)


# ===========================================================================
# A) 6 OBJETOS DE CARGO (0 nós roof*, frente +Y, ~450-950 tris)
# ===========================================================================
def cargo_weed_plant():
    """Planta de canábis em vaso industrial com estacas de bambu e botões roxo-verde."""
    reset_scene()
    build_potted_weed_plant("weed", 0.0, 0.0, 0.0, scale=0.98, yaw_off=0.25,
                            with_stakes=True, dense=True)
    snap_min_z_to_zero()
    export_glb("cargo_weed_plant")


def cargo_safe():
    """Cofre blindado portátil (~0.52 x 0.46 x 0.56 m) com roda de 3 raios, mostrador e pegas."""
    reset_scene()
    steel_d = local_mat("safe_steel_dark", "33373c", rough=0.68, metal=0.55)
    steel_m = local_mat("safe_steel_mid", "494f57", rough=0.62, metal=0.58)
    iron = local_mat("safe_iron", "24272b", rough=0.76, metal=0.45)
    chrome = mat("chrome_worn", "chrome_worn", rough=0.32, metal=0.82)
    brass = local_mat("safe_brass", "b88e3d", rough=0.38, metal=0.74)
    dial_face = local_mat("safe_dial_face", "1a1d20", rough=0.55, metal=0.20)
    red_mark = local_mat("safe_mark_red", "a3342c", rough=0.70, metal=0.0)

    # 4 pés em borracha/ferro reforçados assentes em z=0
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"foot_{sx}_{sy}", (0.075, 0.075, 0.036),
                (sx * 0.195, sy * 0.165, 0.018), iron)

    # Corpo blindado principal (0.48 x 0.42 x 0.52 m, z=0.036..0.556)
    bz = 0.036
    W, D, H = 0.48, 0.42, 0.52
    box("safe_body", (W, D - 0.03, H), (0.0, -0.015, bz + H * 0.5), steel_d)
    # Moldura frontal chanfrada/reentrante em +Y (4 barras à volta da porta)
    fy = D * 0.5
    box("front_top", (W, 0.035, 0.048), (0.0, fy - 0.0175, bz + H - 0.024), steel_d)
    box("front_bot", (W, 0.035, 0.048), (0.0, fy - 0.0175, bz + 0.024), steel_d)
    box("front_l", (0.048, 0.035, H - 0.096), (-W * 0.5 + 0.024, fy - 0.0175, bz + H * 0.5), steel_d)
    box("front_r", (0.048, 0.035, H - 0.096), (W * 0.5 - 0.024, fy - 0.0175, bz + H * 0.5), steel_d)

    # Porta blindada reentrante + chanfro frontal
    door_w, door_h = W - 0.108, H - 0.108
    box("door_slab", (door_w, 0.026, door_h), (0.0, fy - 0.015, bz + H * 0.5), steel_m)
    tbox("door_bevel", (door_w - 0.02, door_h - 0.02), (door_w - 0.06, door_h - 0.06),
         0.016, (0.0, fy - 0.002, bz + H * 0.5), steel_m, rot=(-HALF_PI, 0.0, 0.0))

    # Dobradiças externas grossas na direita (+X, +Y)
    for hz in (bz + 0.13, bz + H - 0.13):
        cyl(f"hinge_pin_{hz:.2f}", 0.018, 0.088, (W * 0.5 - 0.032, fy + 0.012, hz), iron, verts=8)
        box(f"hinge_strap_{hz:.2f}", (0.055, 0.018, 0.042),
            (W * 0.5 - 0.060, fy + 0.008, hz), iron)

    # Mostrador numérico de combinação (esquerda-centro)
    dx, dz = -0.068, bz + H * 0.54
    cyl("dial_ring", 0.056, 0.018, (dx, fy + 0.012, dz), chrome, verts=10, rot=(HALF_PI, 0.0, 0.0))
    cyl("dial_face", 0.044, 0.021, (dx, fy + 0.014, dz), dial_face, verts=10, rot=(HALF_PI, 0.0, 0.0))
    cyl("dial_knob", 0.022, 0.026, (dx, fy + 0.024, dz), chrome, verts=8, rot=(HALF_PI, 0.0, 0.0))
    box("dial_tick", (0.010, 0.010, 0.020), (dx, fy + 0.022, dz + 0.054), red_mark)
    # Plaqueta de marca/fechadura em latão no topo da porta
    box("brand_plate", (0.12, 0.010, 0.032), (0.0, fy + 0.014, bz + H - 0.095), brass)
    cyl("key_cyl", 0.014, 0.016, (-0.068, fy + 0.015, bz + H * 0.30), brass, verts=8, rot=(HALF_PI, 0.0, 0.0))

    # Roda de combinação metálica de 3 raios (direita-centro)
    wx, wz = 0.078, bz + H * 0.46
    cyl("wheel_base", 0.030, 0.032, (wx, fy + 0.018, wz), iron, verts=8, rot=(HALF_PI, 0.0, 0.0))
    cyl("wheel_hub", 0.024, 0.030, (wx, fy + 0.038, wz), chrome, verts=8, rot=(HALF_PI, 0.0, 0.0))
    for i in range(3):
        ang = i * (TWO_PI / 3.0) + 0.52
        ex = wx + math.cos(ang) * 0.078
        ez = wz + math.sin(ang) * 0.078
        rod(f"wheel_spoke_{i}", (wx, fy + 0.044, wz), (ex, fy + 0.044, ez), 0.0085, chrome, verts=6)
        cyl(f"wheel_grip_{i}", 0.012, 0.028, (ex, fy + 0.054, ez), iron, verts=6, rot=(HALF_PI, 0.0, 0.0))

    # 8 cantoneiras rebitadas (malha única para eficiência)
    cv, cf = [], []
    rv, rf = [], []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                cx_c = sx * (W * 0.5 - 0.012)
                cy_c = sy * (D * 0.5 - 0.012)
                cz_c = bz + H * 0.5 + sz * (H * 0.5 - 0.012)
                _append_box(cv, cf, cx_c, cy_c, cz_c, 0.048, 0.048, 0.048)
                # Rebite saliente em cada canto
                _append_box(rv, rf,
                            sx * (W * 0.5 + 0.011), cy_c, cz_c,
                            0.008, 0.014, 0.014)
    make_mesh("corner_guards", cv, cf, mat_ref=iron)
    make_mesh("corner_rivets", rv, rf, mat_ref=chrome)

    # Pegas laterais duplas (-X e +X) para carregar com as 2 mãos
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        px = sx * (W * 0.5)
        for dy in (-0.075, 0.075):
            box(f"handle_brk_{tag}_{dy:.2f}", (0.032, 0.028, 0.032),
                (px + sx * 0.014, dy, bz + H * 0.54), iron)
        rod(f"handle_bar_{tag}",
            (px + sx * 0.030, -0.075, bz + H * 0.54),
            (px + sx * 0.030,  0.075, bz + H * 0.54),
            0.011, chrome, verts=6)

    snap_min_z_to_zero()
    export_glb("cargo_safe")


def cargo_weapon_case():
    """Mala rígida militar estilo Pelican (~0.88 x 0.36 x 0.24 m) verde-oliva tático."""
    reset_scene()
    olive = local_mat("pelican_olive", "46523c", rough=0.82)
    olive_d = local_mat("pelican_olive_dark", "353f2e", rough=0.85)
    rubber = local_mat("pelican_rubber", "1e2022", rough=0.88)
    latch_m = mat("metal_dark", "metal_dark", rough=0.58, metal=0.55)
    chrome = mat("chrome_worn", "chrome_worn", rough=0.35, metal=0.78)
    hazard_y = local_mat("hazard_yellow", "c4a032", rough=0.75)
    seal_red = local_mat("seal_red", "9e312b", rough=0.72)

    W, D, H_bot, H_lid = 0.84, 0.33, 0.132, 0.078
    # 4 patins/apoios moldados na base (z=0..0.018)
    for sx in (-0.31, 0.31):
        box(f"skid_{sx:.2f}", (0.14, D - 0.04, 0.018), (sx, 0.0, 0.009), rubber)

    z0 = 0.018
    # Corpo inferior + junta de vedação + tampa superior
    box("case_lower", (W, D, H_bot), (0.0, 0.0, z0 + H_bot * 0.5), olive)
    z_seam = z0 + H_bot
    box("case_gasket", (W + 0.014, D + 0.014, 0.016), (0.0, 0.0, z_seam), rubber)
    z_lid_mid = z_seam + 0.008 + H_lid * 0.5
    box("case_lid", (W, D, H_lid), (0.0, 0.0, z_lid_mid), olive)
    z_top = z_seam + 0.008 + H_lid

    # 5 nervuras estruturais longitudinais na tampa (estilo Pelican)
    rv, rf = [], []
    for ry in (-0.112, -0.056, 0.0, 0.056, 0.112):
        _append_box(rv, rf, 0.0, ry, z_top + 0.008, W - 0.10, 0.024, 0.016, skip_face="-Z")
    # 2 nervuras transversais laterais na tampa
    for rx in (-0.28, 0.28):
        _append_box(rv, rf, rx, 0.0, z_top + 0.006, 0.036, D - 0.05, 0.012, skip_face="-Z")
    make_mesh("lid_ribs", rv, rf, mat_ref=olive_d)

    # Cantos reforçados pretos (8 cantoneiras de borracha pesada)
    cv, cf = [], []
    for sx in (-1, 1):
        for sy in (-1, 1):
            _append_box(cv, cf, sx * (W * 0.5 - 0.018), sy * (D * 0.5 - 0.018),
                        z0 + 0.035, 0.072, 0.072, 0.072)
            _append_box(cv, cf, sx * (W * 0.5 - 0.018), sy * (D * 0.5 - 0.018),
                        z_top - 0.024, 0.072, 0.072, 0.058)
    make_mesh("corner_bumpers", cv, cf, mat_ref=rubber)

    # 4 fechos metálicos frontais em +Y
    fy = D * 0.5
    for lx in (-0.30, -0.15, 0.15, 0.30):
        box(f"latch_body_{lx:.2f}", (0.044, 0.026, 0.088), (lx, fy + 0.012, z_seam - 0.002), latch_m)
        box(f"latch_clip_{lx:.2f}", (0.034, 0.014, 0.024), (lx, fy + 0.024, z_seam - 0.032), chrome)
    # 3 dobradiças traseiras (-Y)
    for hx in (-0.28, 0.0, 0.28):
        box(f"rear_hinge_{hx:.2f}", (0.056, 0.022, 0.058), (hx, -fy - 0.010, z_seam), rubber)

    # Pega central frontal moldada (+Y) com guardas protetoras
    for sx in (-0.085, 0.085):
        box(f"handle_guard_{sx:.2f}", (0.026, 0.038, 0.068), (sx, fy + 0.018, z0 + H_bot * 0.52), rubber)
    box("front_handle", (0.16, 0.022, 0.028), (0.0, fy + 0.034, z0 + H_bot * 0.52), rubber)
    # Pegas laterais curtas (-X e +X)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        box(f"side_handle_{tag}", (0.022, 0.12, 0.026),
            (sx * (W * 0.5 + 0.016), 0.0, z0 + H_bot * 0.55), rubber)

    # Válvula de equalização de pressão + etiqueta amarela de perigo + selo vermelho
    cyl("pressure_valve", 0.018, 0.014, (-0.065, fy + 0.010, z0 + 0.042), rubber, verts=8, rot=(HALF_PI, 0.0, 0.0))
    box("hazard_label_top", (0.13, 0.075, 0.006), (0.16, 0.055, z_top + 0.018), hazard_y)
    box("hazard_stripe_top", (0.11, 0.016, 0.007), (0.16, 0.055, z_top + 0.020), rubber)
    box("hazard_label_front", (0.095, 0.008, 0.044), (0.22, fy + 0.005, z0 + 0.052), hazard_y)
    box("hazard_stripe_front", (0.080, 0.009, 0.010), (0.22, fy + 0.006, z0 + 0.052), rubber)
    box("tamper_seal", (0.018, 0.012, 0.036), (0.30, fy + 0.026, z_seam - 0.048), seal_red)

    snap_min_z_to_zero()
    export_glb("cargo_weapon_case")


def cargo_money_bag():
    """Saco bojudinho de lona bege-gasta (~0.52 x 0.44 x 0.48 m) com maços de notas e símbolo '$'."""
    reset_scene()
    canvas = local_mat("bag_canvas", "a69472", rough=0.92)
    canvas_d = local_mat("bag_patch", "7f6e50", rough=0.94)
    rope_m = local_mat("bag_rope", "6c5335", rough=0.90)
    bill_g = local_mat("cash_green", "4c7842", rough=0.84)
    bill_edge = local_mat("cash_edge", "789968", rough=0.86)
    band_m = local_mat("cash_band", "ccb67a", rough=0.82)
    ink_m = local_mat("bag_ink", "2c3028", rough=0.90)

    # Corpo bojudinho loftado com 12 lados (base assente em z=0, pescoço apertado, boca franzida)
    profile = [
        # (z, rx, ry, ox, oy, wave)
        (0.000, 0.185, 0.155,  0.000,  0.000, 0.004),
        (0.055, 0.245, 0.205,  0.005,  0.004, 0.010),
        (0.145, 0.262, 0.218, -0.004,  0.006, 0.014),
        (0.240, 0.232, 0.192,  0.003, -0.002, 0.012),
        (0.315, 0.148, 0.128,  0.000,  0.000, 0.008),
        (0.348, 0.118, 0.104,  0.000,  0.000, 0.006),
        (0.398, 0.155, 0.132,  0.000,  0.002, 0.016),
        (0.432, 0.172, 0.146,  0.000,  0.002, 0.020),
    ]
    n_seg = 12
    rings = []
    for z, rx, ry, ox, oy, wave in profile:
        ring = []
        for i in range(n_seg):
            a = TWO_PI * i / n_seg
            ripple = 1.0 + wave / max(rx, 0.05) * math.sin(3.0 * a + z * 9.0)
            ring.append((ox + rx * ripple * math.cos(a),
                         oy + ry * ripple * math.sin(a), z))
        rings.append(ring)
    loft_rings("bag_body", rings, canvas, cap_bottom=True, cap_top=True)

    # Interior escuro no fundo da boca entreaberta
    cyl("bag_mouth_inner", 0.128, 0.018, (0.0, 0.002, 0.425), canvas_d, verts=10)

    # Corda atada ao pescoço (z ≈ 0.344) + nó frontal + 2 pontas caídas
    r_pts = []
    for i in range(12):
        a = TWO_PI * i / 12
        r_pts.append((0.126 * math.cos(a), 0.112 * math.sin(a), 0.344 + 0.005 * math.sin(2 * a)))
    for i in range(12):
        rod(f"rope_seg_{i}", r_pts[i], r_pts[(i + 1) % 12], 0.013, rope_m, verts=5)
    box("rope_knot", (0.044, 0.036, 0.036), (0.0, 0.118, 0.344), rope_m)
    rod("rope_tail_l", (-0.012, 0.124, 0.338), (-0.052, 0.165, 0.245), 0.010, rope_m, verts=5)
    rod("rope_tail_r", (0.014, 0.124, 0.338), (0.046, 0.172, 0.262), 0.010, rope_m, verts=5)

    # 6 maços de notas verdes com faixa de papel a espreitar da boca (z=0.39..0.48)
    stacks = [
        ((-0.052,  0.020, 0.438), ( 0.22, -0.32,  0.28)),
        (( 0.048,  0.032, 0.446), ( 0.28,  0.26, -0.35)),
        (( 0.000, -0.026, 0.456), (-0.18,  0.12,  0.10)),
        ((-0.072, -0.035, 0.422), (-0.25, -0.45,  0.55)),
        (( 0.074, -0.022, 0.428), (-0.22,  0.42, -0.40)),
        (( 0.008,  0.054, 0.430), ( 0.46,  0.05,  0.08)),
    ]
    for idx, (pos, rot) in enumerate(stacks):
        rbox(f"cash_stack_{idx}", (0.115, 0.056, 0.030), pos, bill_g, rot=rot)
        rbox(f"cash_edge_{idx}", (0.117, 0.058, 0.014), pos, bill_edge, rot=rot)
        rbox(f"cash_band_{idx}", (0.028, 0.060, 0.034), pos, band_m, rot=rot)

    # Remendo cosido embutido na lateral frente-esquerda (acompanhando a curvatura do saco)
    rbox("bag_patch", (0.088, 0.018, 0.070), (-0.132, 0.148, 0.195), canvas_d, rot=(0.24, -0.10, 0.62))
    for k, dz in enumerate((-0.020, 0.020)):
        rbox(f"patch_stitch_{k}", (0.096, 0.022, 0.007), (-0.133, 0.150, 0.195 + dz),
             rope_m, rot=(0.24, -0.10, 0.62))

    # Símbolo '$' discreto em relevo geométrico bem assente na barriga frontal (+Y)
    sy = 0.204
    sz = 0.158
    t_dol = 0.026
    r_dol = (-0.12, 0.0, 0.0)
    rbox("dollar_bar", (0.014, t_dol, 0.132), (0.0, sy, sz), ink_m, rot=r_dol)
    rbox("dollar_s_top", (0.072, t_dol, 0.015), (0.0, sy - 0.006, sz + 0.046), ink_m, rot=r_dol)
    rbox("dollar_s_mid", (0.072, t_dol, 0.015), (0.0, sy, sz), ink_m, rot=r_dol)
    rbox("dollar_s_bot", (0.072, t_dol, 0.015), (0.0, sy + 0.004, sz - 0.046), ink_m, rot=r_dol)
    rbox("dollar_s_lu", (0.015, t_dol, 0.048), (-0.029, sy - 0.003, sz + 0.023), ink_m, rot=r_dol)
    rbox("dollar_s_rd", (0.015, t_dol, 0.048), (0.029, sy + 0.002, sz - 0.023), ink_m, rot=r_dol)

    snap_min_z_to_zero()
    export_glb("cargo_money_bag")


def cargo_art_statue():
    """Caixa de transporte de museu em madeira (~0.48 x 0.48 x 0.85 m) com busto dourado sobre mármore."""
    reset_scene()
    wood = mat("wood", "wood", rough=0.90)
    wood_l = mat("wood_light", "wood_light", rough=0.88)
    wood_d = mat("wood_dark", "wood_dark", rough=0.92)
    iron = mat("metal_dark", "metal_dark", rough=0.62, metal=0.55)
    marble = local_mat("marble_dark", "262a30", rough=0.42, metal=0.05)
    marble_trim = local_mat("marble_vein", "3d434c", rough=0.46, metal=0.05)
    gold = local_mat("antique_gold", "ba923c", rough=0.34, metal=0.76)
    gold_d = local_mat("antique_gold_dark", "8f6d29", rough=0.42, metal=0.70)
    fragile_r = local_mat("fragile_red", "9e352e", rough=0.82)

    W, D, H = 0.48, 0.48, 0.85
    # Patins de base (z=0..0.050) + plataforma sólida (z=0.050..0.082)
    for sx in (-0.18, 0.18):
        box(f"crate_skid_{sx:.2f}", (0.075, D, 0.050), (sx, 0.0, 0.025), wood_d)
    box("crate_deck", (W, D, 0.032), (0.0, 0.0, 0.066), wood)

    # 4 postes de canto mais elegantes + aro superior (z=0.082..0.85)
    post_h = H - 0.082 - 0.036
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"crate_post_{sx}_{sy}", (0.034, 0.034, post_h),
                (sx * (W * 0.5 - 0.017), sy * (D * 0.5 - 0.017), 0.082 + post_h * 0.5), wood_l)
    # Moldura superior
    for sy in (-1, 1):
        box(f"crate_top_x_{sy}", (W, 0.036, 0.036), (0.0, sy * (D * 0.5 - 0.018), H - 0.018), wood_l)
    for sx in (-1, 1):
        box(f"crate_top_y_{sx}", (0.036, D - 0.072, 0.036), (sx * (W * 0.5 - 0.018), 0.0, H - 0.018), wood_l)

    # Ripas protetoras abertas nas laterais e traseira (frente +Y bem aberta para exibir o busto!)
    for rz in (0.20, 0.46, 0.70):
        box(f"crate_back_slat_{rz:.2f}", (W - 0.02, 0.018, 0.062), (0.0, -D * 0.5 + 0.009, rz), wood)
    for sx in (-1, 1):
        for rz in (0.20, 0.70):
            box(f"crate_side_slat_{sx}_{rz:.2f}", (0.018, D - 0.02, 0.058),
                (sx * (W * 0.5 - 0.009), 0.0, rz), wood)
        # Contraventamento diagonal nas laterais
        strut(f"crate_diag_{sx}",
              (sx * (W * 0.5 - 0.012), -0.19, 0.22),
              (sx * (W * 0.5 - 0.012),  0.19, 0.68), 0.016, 0.036, wood_d)
    # Ripa baixa frontal + etiqueta vermelha de transporte de arte
    box("crate_front_low", (W - 0.02, 0.018, 0.058), (0.0, D * 0.5 - 0.009, 0.145), wood)
    box("crate_fragile_tag", (0.11, 0.008, 0.038), (0.12, D * 0.5 + 0.002, 0.145), fragile_r)
    # Cantoneiras metálicas no topo
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"crate_bracket_{sx}_{sy}", (0.052, 0.052, 0.052),
                (sx * (W * 0.5 - 0.018), sy * (D * 0.5 - 0.018), H - 0.020), iron)

    # Pedestal escalonado em mármore escuro (z=0.082..0.285)
    box("plinth_base", (0.27, 0.27, 0.036), (0.0, 0.0, 0.100), marble_trim)
    box("plinth_core", (0.22, 0.22, 0.138), (0.0, 0.0, 0.187), marble)
    box("plinth_cap", (0.26, 0.26, 0.028), (0.0, 0.0, 0.270), marble_trim)
    box("plinth_plaque", (0.11, 0.010, 0.038), (0.0, 0.113, 0.190), gold_d)

    # Busto clássico dourado-antigo sobre o pedestal (z=0.284..0.775)
    z_p = 0.284
    # Pé torneado (socle)
    cyl("bust_socle_a", 0.072, 0.024, (0.0, 0.0, z_p + 0.012), gold_d, verts=10)
    cone("bust_socle_b", 0.055, 0.038, 0.048, (0.0, 0.0, z_p + 0.048), gold_d, verts=10)
    cone("bust_socle_c", 0.038, 0.068, 0.034, (0.0, 0.0, z_p + 0.089), gold, verts=10)
    # Tronco/ombros esculpidos com drapeado de toga
    tbox("bust_chest", (0.145, 0.105), (0.255, 0.135), 0.145, (0.0, 0.0, z_p + 0.102), gold)
    tbox("bust_shoulders", (0.255, 0.135), (0.215, 0.115), 0.048, (0.0, 0.0, z_p + 0.247), gold)
    # Dobra diagonal da toga
    rbox("bust_toga_fold", (0.22, 0.042, 0.036), (0.0, 0.058, z_p + 0.205), gold_d, rot=(0.15, -0.45, 0.0))
    # Pescoço robusto
    cyl("bust_neck", 0.046, 0.068, (0.0, 0.008, z_p + 0.315), gold, verts=8)
    # Cabeça clássica facetada virada para +Y
    hz = z_p + 0.415
    tbox("bust_jaw", (0.088, 0.095), (0.114, 0.122), 0.068, (0.0, 0.014, hz - 0.072), gold)
    tbox("bust_cranium", (0.116, 0.124), (0.096, 0.104), 0.078, (0.0, 0.010, hz - 0.004), gold)
    # Traços faciais estilizados (arco supraciliar, nariz, queixo)
    box("bust_brow", (0.086, 0.022, 0.018), (0.0, 0.074, hz + 0.016), gold_d)
    tbox("bust_nose", (0.022, 0.026), (0.014, 0.012), 0.042, (0.0, 0.076, hz - 0.026), gold)
    # Cabeleira clássica / coroa de louros
    cyl("bust_hair_crown", 0.066, 0.048, (0.0, -0.002, hz + 0.055), gold_d, verts=8)
    rbox("bust_laurel_l", (0.022, 0.085, 0.024), (-0.056, 0.016, hz + 0.042), gold, rot=(0.22, 0.0, -0.18))
    rbox("bust_laurel_r", (0.022, 0.085, 0.024), ( 0.056, 0.016, hz + 0.042), gold, rot=(0.22, 0.0,  0.18))

    snap_min_z_to_zero()
    export_glb("cargo_art_statue")


def cargo_jewelry_box():
    """Maleta reforçada de joalharia (~0.44 x 0.34 x 0.26 m) entreaberta com veludo bordô e diamantes."""
    reset_scene()
    leather = local_mat("jewel_leather", "2c2123", rough=0.62)
    leather_d = local_mat("jewel_leather_d", "1f1719", rough=0.70)
    gold = local_mat("jewel_gold", "c69d3b", rough=0.30, metal=0.78)
    velvet = local_mat("jewel_velvet", "631a26", rough=0.92)
    velvet_d = local_mat("jewel_velvet_d", "47111a", rough=0.94)
    diamond = local_mat("jewel_diamond", "80d8f2", rough=0.10, metal=0.12)
    ruby = local_mat("jewel_ruby", "a82636", rough=0.18, metal=0.10)
    silver = local_mat("jewel_silver", "b6bcc2", rough=0.25, metal=0.82)
    watch_face = local_mat("watch_face", "181c22", rough=0.25, metal=0.20)

    W, D, H_base = 0.42, 0.31, 0.125
    # 4 pezinhos de latão (z=0..0.012)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl(f"foot_{sx}_{sy}", 0.016, 0.012,
                (sx * (W * 0.5 - 0.032), sy * (D * 0.5 - 0.032), 0.006), gold, verts=6)

    z0 = 0.012
    # Caixa base oca (4 paredes + fundo) para o interior aveludado ter profundidade real
    wall_t = 0.024
    box("box_floor", (W, D, 0.026), (0.0, 0.0, z0 + 0.013), leather)
    box("box_wall_f", (W, wall_t, H_base - 0.026), (0.0, D * 0.5 - wall_t * 0.5, z0 + 0.026 + (H_base - 0.026) * 0.5), leather)
    box("box_wall_b", (W, wall_t, H_base - 0.026), (0.0, -D * 0.5 + wall_t * 0.5, z0 + 0.026 + (H_base - 0.026) * 0.5), leather)
    box("box_wall_l", (wall_t, D - wall_t * 2, H_base - 0.026), (-W * 0.5 + wall_t * 0.5, 0.0, z0 + 0.026 + (H_base - 0.026) * 0.5), leather)
    box("box_wall_r", (wall_t, D - wall_t * 2, H_base - 0.026), (W * 0.5 - wall_t * 0.5, 0.0, z0 + 0.026 + (H_base - 0.026) * 0.5), leather)

    # Cantoneiras douradas inferiores + cintas escuras + fechos frontais + pega frontal (+Y)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"corner_lo_{sx}_{sy}", (0.044, 0.044, 0.040),
                (sx * (W * 0.5 - 0.015), sy * (D * 0.5 - 0.015), z0 + 0.020), gold)
            box(f"corner_hi_{sx}_{sy}", (0.042, 0.042, 0.028),
                (sx * (W * 0.5 - 0.015), sy * (D * 0.5 - 0.015), z0 + H_base - 0.014), gold)
    for sx in (-0.12, 0.12):
        box(f"clasp_lo_{sx:.2f}", (0.032, 0.014, 0.034), (sx, D * 0.5 + 0.006, z0 + H_base - 0.017), gold)
    # Pega frontal (+Y)
    for sx in (-0.062, 0.062):
        box(f"hdl_post_{sx:.2f}", (0.016, 0.024, 0.018), (sx, D * 0.5 + 0.010, z0 + 0.056), gold)
    box("hdl_bar", (0.140, 0.018, 0.022), (0.0, D * 0.5 + 0.026, z0 + 0.056), leather_d)

    # Interior em veludo bordô (bandeja elevada e divisórias)
    z_tray = z0 + 0.084
    box("velvet_bed", (W - 0.052, D - 0.052, 0.032), (0.0, 0.0, z_tray - 0.016), velvet)
    box("velvet_div_x", (0.014, D - 0.056, 0.030), (-0.055, 0.0, z_tray + 0.014), velvet_d)
    box("velvet_div_y", (0.215, 0.014, 0.030), (0.062, -0.010, z_tray + 0.014), velvet_d)

    # 2 relógios de luxo na secção esquerda (sobre almofadas bordô)
    for i, (wy, rim_m) in enumerate(((-0.058, gold), (0.056, silver))):
        wx = -0.122
        box(f"watch_pillow_{i}", (0.066, 0.072, 0.024), (wx, wy, z_tray + 0.012), velvet_d)
        cyl(f"watch_strap_{i}", 0.025, 0.044, (wx, wy, z_tray + 0.026), leather_d, verts=8, rot=(0.0, HALF_PI, 0.0))
        cyl(f"watch_bezel_{i}", 0.024, 0.012, (wx, wy, z_tray + 0.046), rim_m, verts=10)
        cyl(f"watch_dial_{i}", 0.018, 0.014, (wx, wy, z_tray + 0.047), watch_face, verts=10)

    # Colar dourado em arco elevado sobre almofada inclinada no compartimento traseiro-direito
    rbox("necklace_stand", (0.19, 0.095, 0.024), (0.068, -0.068, z_tray + 0.026), velvet_d, rot=(0.24, 0.0, 0.0))
    neck_pts = [
        (-0.010, -0.098, z_tray + 0.044),
        ( 0.020, -0.056, z_tray + 0.042),
        ( 0.068, -0.042, z_tray + 0.040),
        ( 0.118, -0.056, z_tray + 0.042),
        ( 0.146, -0.098, z_tray + 0.044),
    ]
    for i in range(len(neck_pts) - 1):
        rod(f"necklace_seg_{i}", neck_pts[i], neck_pts[i + 1], 0.0085, gold, verts=6)
    dv, df = [], []
    # Pingente rubi no centro do colar
    rv, rf = [], []
    _append_octa(rv, rf, 0.068, -0.042, z_tray + 0.048, 0.018, 0.020, 0.016)
    make_mesh("necklace_ruby", rv, rf, mat_ref=ruby)

    # 5 diamantes facetados azul-claros brilhantes no compartimento frontal-direito
    gems = [
        (0.008, 0.058, 0.022, 0.020),
        (0.058, 0.072, 0.026, 0.024),
        (0.112, 0.055, 0.023, 0.021),
        (0.152, 0.076, 0.019, 0.018),
        (0.082, 0.032, 0.020, 0.019),
    ]
    for gx, gy, gr, gh in gems:
        _append_octa(dv, df, gx, gy, z_tray + 0.022, gr, gr, gh)
    make_mesh("diamonds", dv, df, mat_ref=diamond)

    # Tampa ligeiramente entreaberta (+22° rodada em torno da dobradiça traseira y=-D/2, z=z0+H_base)
    pivot = Vector((0.0, -D * 0.5, z0 + H_base))
    open_ang = math.radians(22.0)
    rot_m = Matrix.Rotation(open_ang, 4, "X")

    def add_lid_box(name, size, local_center, mat_ref):
        o = box(name, size, (0.0, 0.0, 0.0), mat_ref)
        lc = Vector(local_center)
        for v in o.data.vertices:
            v.co = pivot + (rot_m @ (Vector(v.co) + lc))
        o.data.update()
        return o

    lid_h = 0.038
    add_lid_box("lid_shell", (W + 0.004, D + 0.004, lid_h), (0.0, D * 0.5, lid_h * 0.5), leather)
    add_lid_box("lid_velvet", (W - 0.046, D - 0.046, 0.012), (0.0, D * 0.5, 0.004), velvet)
    add_lid_box("lid_band_l", (0.026, D + 0.008, lid_h + 0.006), (-0.12, D * 0.5, lid_h * 0.5), leather_d)
    add_lid_box("lid_band_r", (0.026, D + 0.008, lid_h + 0.006), ( 0.12, D * 0.5, lid_h * 0.5), leather_d)
    for sx in (-1, 1):
        for ly in (0.018, D - 0.018):
            add_lid_box(f"lid_corner_{sx}_{ly:.2f}", (0.044, 0.044, lid_h + 0.008),
                        (sx * (W * 0.5 - 0.015), ly, lid_h * 0.5), gold)
    for sx in (-0.12, 0.12):
        add_lid_box(f"lid_clasp_{sx:.2f}", (0.030, 0.014, 0.022), (sx, D + 0.006, 0.012), gold)
    # 2 dobradiças traseiras douradas
    for hx in (-0.12, 0.12):
        box(f"rear_hinge_{hx:.2f}", (0.038, 0.018, 0.026), (hx, -D * 0.5 - 0.006, z0 + H_base), gold)

    snap_min_z_to_zero()
    export_glb("cargo_jewelry_box")


# ===========================================================================
# B) 2 ESTAÇÕES DE BASE INCREMENTAIS (nós cumulativos, 0 nós roof*, 900-1500 tris)
# ===========================================================================
def cargo_workbench():
    """Bancada pesada de arrombamento de Cargo (~1.85 x 0.90 x 1.35 m) com upgrades incrementais."""
    reset_scene()
    steel_d = local_mat("cwb_steel_dark", "2d3136", rough=0.72, metal=0.55)
    steel_top = local_mat("cwb_steel_top", "4c5259", rough=0.58, metal=0.62)
    steel_m = mat("metal", "metal", rough=0.60, metal=0.55)
    chrome = mat("chrome_worn", "chrome_worn", rough=0.34, metal=0.80)
    vise_blue = local_mat("vise_blue", "31495e", rough=0.70, metal=0.40)
    saw_orange = local_mat("saw_orange", "a84e24", rough=0.72, metal=0.25)
    caution_y = local_mat("caution_yellow", "b89532", rough=0.76)
    red_tank = local_mat("torch_red", "963029", rough=0.70, metal=0.20)
    brass = local_mat("cwb_brass", "b8903e", rough=0.36, metal=0.74)
    glass_m = mat("chem_glass", "chem_glass", rough=0.18, metal=0.05)
    lamp_glow = local_mat("lamp_warm", "e6d5a8", rough=0.35, emission="ffe8b0", emission_strength=0.9)
    screen_m = local_mat("laptop_screen", "2da890", rough=0.25, emission="38cca8", emission_strength=0.8)
    rubber = local_mat("cwb_rubber", "1d1f21", rough=0.88)

    W, D, TOP_Z = 1.84, 0.86, 0.880
    # --- MÓDULO 1: base_frame (pernas reforçadas, prateleira inferior, travessas) ---
    leg_h = TOP_Z - 0.055
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx = sx * (W * 0.5 - 0.075)
            ly = sy * (D * 0.5 - 0.075)
            box(f"leg_{sx}_{sy}", (0.068, 0.068, leg_h - 0.018), (lx, ly, 0.018 + (leg_h - 0.018) * 0.5), steel_d)
            box(f"footpad_{sx}_{sy}", (0.098, 0.098, 0.018), (lx, ly, 0.009), rubber)
    # Travessas superiores sob o tampo
    for sy in (-1, 1):
        box(f"rail_top_x_{sy}", (W - 0.16, 0.048, 0.068), (0.0, sy * (D * 0.5 - 0.075), leg_h - 0.034), steel_d)
    for sx in (-1, 1):
        box(f"rail_top_y_{sx}", (0.048, D - 0.16, 0.068), (sx * (W * 0.5 - 0.075), 0.0, leg_h - 0.034), steel_d)
        # Travessas laterais inferiores + diagonal
        box(f"rail_bot_y_{sx}", (0.044, D - 0.16, 0.044), (sx * (W * 0.5 - 0.075), 0.0, 0.22), steel_d)
    # Prateleira inferior reforçada em z=0.22
    box("lower_shelf", (W - 0.18, D - 0.18, 0.032), (0.0, 0.0, 0.22), steel_m)
    box("lower_shelf_lip_f", (W - 0.18, 0.022, 0.048), (0.0, (D - 0.18) * 0.5, 0.244), steel_d)
    # Contraventamento traseiro em X
    strut("brace_b1", (-0.82, -0.355, 0.24), (0.82, -0.355, 0.78), 0.026, 0.026, steel_d)
    strut("brace_b2", ( 0.82, -0.355, 0.24), (-0.82, -0.355, 0.78), 0.026, 0.026, steel_d)
    finish_module("base_frame")

    # --- MÓDULO 2: base_top (tampo de aço espesso com zona central plana livre em z=0.880 m) ---
    box("steel_top", (W, D, 0.055), (0.0, 0.0, TOP_Z - 0.0275), steel_top)
    # Bordo frontal reforçado com cantos amarelos industriais
    box("top_bumper_mid", (W - 0.30, 0.020, 0.046), (0.0, D * 0.5 + 0.010, TOP_Z - 0.028), steel_d)
    for sx in (-1, 1):
        box(f"top_bumper_caut_{sx}", (0.15, 0.022, 0.048),
            (sx * (W * 0.5 - 0.075), D * 0.5 + 0.011, TOP_Z - 0.028), caution_y)
    # Placa central de apoio (rente ao tampo, marca subtil da zona livre para pousar Cargo)
    box("cargo_pad_outline_f", (0.76, 0.016, 0.004), (0.0, 0.28, TOP_Z + 0.002), caution_y)
    box("cargo_pad_outline_b", (0.76, 0.016, 0.004), (0.0, -0.18, TOP_Z + 0.002), caution_y)
    finish_module("base_top")

    # --- MÓDULO 3: base_light (pórtico traseiro e barra de iluminação de suporte em z≈1.33 m) ---
    by = -D * 0.5 + 0.055
    for sx in (-0.86, 0.86):
        box(f"gantry_post_{sx:.2f}", (0.045, 0.045, 0.45), (sx, by, TOP_Z + 0.225), steel_d)
        strut(f"gantry_arm_{sx:.2f}", (sx, by, TOP_Z + 0.445), (sx, by + 0.26, TOP_Z + 0.455), 0.036, 0.036, steel_d)
    box("gantry_top_bar", (1.765, 0.042, 0.038), (0.0, by, TOP_Z + 0.445), steel_d)
    # Travessa frontal contínua que liga os 2 braços e sustenta a luminária (zero partes flutuantes!)
    box("gantry_front_bar", (1.765, 0.036, 0.034), (0.0, by + 0.26, TOP_Z + 0.455), steel_d)
    # Luminária industrial de trabalho fixada diretamente sob a travessa frontal
    box("work_lamp_hood", (1.05, 0.13, 0.046), (0.0, by + 0.26, TOP_Z + 0.422), steel_d)
    box("work_lamp_tube", (0.94, 0.065, 0.020), (0.0, by + 0.26, TOP_Z + 0.395), lamp_glow)
    finish_module("base_light")

    # --- MÓDULO 4: upgrade_01_vise (torno industrial grande na lateral esquerda do tampo) ---
    vx, vy, vz = -0.68, 0.16, TOP_Z
    cyl("vise_swivel", 0.125, 0.026, (vx, vy - 0.02, vz + 0.013), steel_d, verts=8)
    box("vise_body", (0.15, 0.22, 0.155), (vx, vy - 0.04, vz + 0.102), vise_blue)
    box("vise_anvil", (0.12, 0.095, 0.030), (vx, vy - 0.12, vz + 0.188), chrome)
    box("vise_slide", (0.085, 0.26, 0.075), (vx, vy + 0.08, vz + 0.088), steel_d)
    box("vise_jaw_fix", (0.20, 0.048, 0.120), (vx, vy + 0.045, vz + 0.158), vise_blue)
    box("vise_jaw_mov", (0.20, 0.048, 0.120), (vx, vy + 0.165, vz + 0.158), vise_blue)
    box("vise_plate_1", (0.195, 0.016, 0.054), (vx, vy + 0.075, vz + 0.184), chrome)
    box("vise_plate_2", (0.195, 0.016, 0.054), (vx, vy + 0.135, vz + 0.184), chrome)
    cyl("vise_screw", 0.024, 0.085, (vx, vy + 0.220, vz + 0.102), chrome, verts=6, rot=(HALF_PI, 0.0, 0.0))
    rbox("vise_handle", (0.26, 0.020, 0.020), (vx, vy + 0.252, vz + 0.102), chrome, rot=(0.0, 0.38, 0.0))
    finish_module("upgrade_01_vise")

    # --- MÓDULO 5: upgrade_02_saw (serra circular / rebarbadora em braço articulado à direita) ---
    sx, sy, sz = 0.67, 0.02, TOP_Z
    box("saw_base", (0.34, 0.34, 0.032), (sx, sy, sz + 0.016), steel_d)
    box("saw_fence", (0.26, 0.026, 0.075), (sx, sy - 0.10, sz + 0.068), steel_m)
    # Suporte traseiro + articulação + braço inclinado
    box("saw_pivot_post", (0.095, 0.085, 0.165), (sx + 0.04, sy - 0.12, sz + 0.114), steel_d)
    cyl("saw_pivot_pin", 0.026, 0.12, (sx + 0.04, sy - 0.12, sz + 0.185), chrome, verts=6, rot=(0.0, HALF_PI, 0.0))
    strut("saw_arm", (sx + 0.04, sy - 0.12, sz + 0.185), (sx, sy + 0.04, sz + 0.295), 0.055, 0.062, steel_d)
    # Motor + guarda superior + disco metálico de corte bem visível!
    cyl("saw_motor", 0.068, 0.155, (sx + 0.095, sy + 0.03, sz + 0.295), saw_orange, verts=8, rot=(0.0, HALF_PI, 0.0))
    cyl("saw_guard_outer", 0.148, 0.042, (sx - 0.015, sy + 0.04, sz + 0.295), saw_orange, verts=10, rot=(0.0, HALF_PI, 0.0))
    cyl("saw_disc", 0.142, 0.010, (sx - 0.015, sy + 0.06, sz + 0.245), chrome, verts=12, rot=(0.0, HALF_PI, 0.0))
    cyl("saw_disc_hub", 0.036, 0.022, (sx - 0.015, sy + 0.06, sz + 0.245), steel_d, verts=8, rot=(0.0, HALF_PI, 0.0))
    # Punho ergonómico frontal
    strut("saw_grip", (sx, sy + 0.14, sz + 0.30), (sx, sy + 0.26, sz + 0.25), 0.030, 0.032, rubber)
    finish_module("upgrade_02_saw")

    # --- MÓDULO 6: upgrade_03_locksmith (painel traseiro, ferramentas, maçarico, lupa, portátil) ---
    # Painel traseiro perfurado entre os pilares do pórtico
    box("lock_pegboard", (1.66, 0.024, 0.39), (0.0, by, TOP_Z + 0.22), steel_m)
    py = by + 0.024
    # Conjunto de ferramentas de arrombamento penduradas
    box("tool_prybar", (0.026, 0.016, 0.28), (-0.52, py, TOP_Z + 0.24), saw_orange)
    box("tool_pry_tip", (0.065, 0.018, 0.026), (-0.50, py, TOP_Z + 0.37), chrome)
    for i, tx in enumerate((-0.34, -0.28, -0.22, -0.16)):
        box(f"lockpick_{i}", (0.014, 0.010, 0.16 + 0.02 * (i % 2)), (tx, py, TOP_Z + 0.24), chrome)
    # Estetoscópio de arrombamento de cofres (arco + disco)
    rod("steth_l", (-0.02, py, TOP_Z + 0.34), (-0.07, py, TOP_Z + 0.23), 0.008, rubber, verts=5)
    rod("steth_r", (-0.02, py, TOP_Z + 0.34), ( 0.03, py, TOP_Z + 0.23), 0.008, rubber, verts=5)
    cyl("steth_disc", 0.026, 0.014, (-0.02, py + 0.008, TOP_Z + 0.17), chrome, verts=8, rot=(HALF_PI, 0.0, 0.0))
    # Berbequim/aparafusadora pendurado
    box("drill_body", (0.14, 0.044, 0.056), (0.16, py + 0.018, TOP_Z + 0.30), caution_y)
    box("drill_grip", (0.040, 0.036, 0.115), (0.14, py + 0.018, TOP_Z + 0.22), rubber)
    cyl("drill_chuck", 0.016, 0.055, (0.255, py + 0.018, TOP_Z + 0.30), chrome, verts=6, rot=(0.0, HALF_PI, 0.0))

    # Maçarico com botija pequena de gás (esquerda-traseira do tampo)
    tx, ty = -0.58, -0.22
    cyl("torch_bottle", 0.052, 0.22, (tx, ty, TOP_Z + 0.11), red_tank, verts=8)
    cone("torch_shoulder", 0.052, 0.018, 0.045, (tx, ty, TOP_Z + 0.242), red_tank, verts=8)
    cyl("torch_valve", 0.016, 0.038, (tx, ty, TOP_Z + 0.282), brass, verts=6)
    rod("torch_nozzle", (tx, ty, TOP_Z + 0.295), (tx + 0.11, ty + 0.06, TOP_Z + 0.32), 0.009, brass, verts=5)
    cone("torch_tip", 0.014, 0.006, 0.030, (tx + 0.125, ty + 0.068, TOP_Z + 0.325), chrome, verts=6, rot=(0.0, 1.35, 0.45))

    # Lupa articulada de precisão presa no painel
    strut("mag_arm_1", (-0.32, by + 0.02, TOP_Z + 0.36), (-0.28, -0.14, TOP_Z + 0.42), 0.016, 0.016, chrome)
    strut("mag_arm_2", (-0.28, -0.14, TOP_Z + 0.42), (-0.20, -0.02, TOP_Z + 0.34), 0.014, 0.014, chrome)
    cyl("mag_rim", 0.068, 0.018, (-0.18, 0.02, TOP_Z + 0.32), steel_d, verts=10, rot=(0.35, 0.15, 0.0))
    cyl("mag_lens", 0.056, 0.008, (-0.18, 0.02, TOP_Z + 0.32), glass_m, verts=10, rot=(0.35, 0.15, 0.0))

    # Portátil robusto de decodificação bem legível no centro-direita-traseiro (virado para +Y)
    lx, ly = 0.25, -0.20
    rbox("laptop_base", (0.28, 0.20, 0.022), (lx, ly, TOP_Z + 0.011), rubber, rot=(0.0, 0.0, -0.18))
    rbox("laptop_keys", (0.23, 0.11, 0.008), (lx, ly + 0.01, TOP_Z + 0.024), steel_d, rot=(0.0, 0.0, -0.18))
    rbox("laptop_lid", (0.28, 0.018, 0.19), (lx - 0.018, ly - 0.095, TOP_Z + 0.105), rubber, rot=(-0.22, 0.0, -0.18))
    rbox("laptop_screen", (0.24, 0.008, 0.152), (lx - 0.016, ly - 0.084, TOP_Z + 0.107), screen_m, rot=(-0.22, 0.0, -0.18))
    finish_module("upgrade_03_locksmith")

    snap_min_z_to_zero()
    export_glb("cargo_workbench")


def grow_table():
    """Mesa hidropónica / estufa de cultivo (~1.90 x 0.95 x 1.75 m) com 4 slots de plantas + UV."""
    reset_scene()
    frame_m = local_mat("grow_frame", "4e545b", rough=0.62, metal=0.58)
    dark_m = mat("metal_dark", "metal_dark", rough=0.72, metal=0.45)
    tray_m = local_mat("grow_tray", "25292d", rough=0.78)
    tank_m = local_mat("grow_tank", "334c5e", rough=0.75)
    water_m = local_mat("grow_water", "4a8aa0", rough=0.25)
    pipe_m = local_mat("grow_pvc", "8f9496", rough=0.78)
    brass = local_mat("grow_brass", "b8903e", rough=0.38, metal=0.72)
    pump_m = local_mat("grow_pump", "282c30", rough=0.74, metal=0.35)
    hood_m = local_mat("uv_hood", "383d44", rough=0.52, metal=0.62)
    uv_led = local_mat("uv_led_glow", "d84cf0", rough=0.20, emission="e64cff", emission_strength=3.2)
    timer_m = local_mat("timer_box", "b2b5ae", rough=0.75)
    timer_led = local_mat("timer_green", "3ec25c", rough=0.30, emission="45d466", emission_strength=0.9)
    rubber = local_mat("grow_rubber", "1d1f21", rough=0.88)

    W, D, TRAY_Z = 1.88, 0.92, 0.80
    GANTRY_Z = 1.73

    # --- MÓDULO 1: base_frame (estrutura metálica + pórtico superior em arco) ---
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx = sx * (W * 0.5 - 0.06)
            ly = sy * (D * 0.5 - 0.06)
            box(f"gleg_{sx}_{sy}", (0.052, 0.052, TRAY_Z - 0.016), (lx, ly, 0.016 + (TRAY_Z - 0.016) * 0.5), frame_m)
            box(f"gfoot_{sx}_{sy}", (0.080, 0.080, 0.016), (lx, ly, 0.008), rubber)
    # Travessas sob tabuleiro e prateleira do reservatório
    for sy in (-1, 1):
        box(f"grail_hi_x_{sy}", (W - 0.12, 0.042, 0.048), (0.0, sy * (D * 0.5 - 0.06), TRAY_Z - 0.024), frame_m)
        box(f"grail_lo_x_{sy}", (W - 0.12, 0.036, 0.036), (0.0, sy * (D * 0.5 - 0.06), 0.16), frame_m)
    for sx in (-1, 1):
        box(f"grail_hi_y_{sx}", (0.042, D - 0.12, 0.048), (sx * (W * 0.5 - 0.06), 0.0, TRAY_Z - 0.024), frame_m)
        box(f"grail_lo_y_{sx}", (0.036, D - 0.12, 0.036), (sx * (W * 0.5 - 0.06), 0.0, 0.16), frame_m)
    box("hydro_shelf", (W - 0.18, D - 0.22, 0.024), (0.0, 0.0, 0.16), dark_m)

    # Pórtico superior em arco metálico nas extremidades (-X e +X) + barra de topo
    for sx in (-1, 1):
        px = sx * (W * 0.5 - 0.055)
        for sy in (-1, 1):
            py = sy * (D * 0.5 - 0.075)
            # Sobe reto até z=1.52 e afunila em arco até z=1.73 no centro Y
            strut(f"arch_lo_{sx}_{sy}", (px, py, TRAY_Z), (px, py, 1.54), 0.036, 0.036, frame_m)
            strut(f"arch_hi_{sx}_{sy}", (px, py, 1.54), (px, sy * 0.12, GANTRY_Z), 0.034, 0.034, frame_m)
        strut(f"arch_top_{sx}", (px, -0.12, GANTRY_Z), (px, 0.12, GANTRY_Z), 0.036, 0.036, frame_m)
        box(f"arch_brace_{sx}", (0.030, D - 0.18, 0.030), (px, 0.0, 1.52), frame_m)
    # Barra longitudinal superior ligando os dois arcos
    box("gantry_ridge", (W - 0.08, 0.040, 0.040), (0.0, 0.0, GANTRY_Z), frame_m)
    finish_module("base_frame")

    # --- MÓDULO 2: base_tray (tabuleiro impermeável com canais de drenagem) ---
    box("tray_bottom", (W - 0.04, D - 0.04, 0.030), (0.0, 0.0, TRAY_Z + 0.015), tray_m)
    for sy in (-1, 1):
        box(f"tray_wall_x_{sy}", (W - 0.02, 0.035, 0.105), (0.0, sy * (D * 0.5 - 0.035), TRAY_Z + 0.0525), tray_m)
    for sx in (-1, 1):
        box(f"tray_wall_y_{sx}", (0.035, D - 0.06, 0.105), (sx * (W * 0.5 - 0.035), 0.0, TRAY_Z + 0.0525), tray_m)
    # Canais longitudinais no fundo do tabuleiro
    for ry in (-0.24, -0.08, 0.08, 0.24):
        box(f"tray_rib_{ry:.2f}", (W - 0.16, 0.022, 0.012), (0.0, ry, TRAY_Z + 0.034), dark_m)
    finish_module("base_tray")

    # --- MÓDULO 3: base_hydro (reservatório de água/nutrientes, bomba, tubagens e válvulas) ---
    box("hydro_tank", (0.86, 0.54, 0.40), (-0.18, 0.0, 0.372), tank_m)
    box("hydro_tank_lid", (0.90, 0.58, 0.032), (-0.18, 0.0, 0.588), dark_m)
    # Visor de nível de água na frente do reservatório (+Y)
    box("water_sight_bg", (0.055, 0.018, 0.28), (-0.18, 0.275, 0.38), dark_m)
    box("water_sight_lvl", (0.032, 0.022, 0.20), (-0.18, 0.278, 0.34), water_m)
    # Bomba externa + garrafão de nutrientes à direita do tanque
    box("hydro_pump", (0.24, 0.18, 0.18), (0.48, 0.04, 0.262), pump_m)
    cyl("pump_motor", 0.065, 0.16, (0.48, 0.04, 0.275), dark_m, verts=8, rot=(0.0, HALF_PI, 0.0))
    box("nutrient_jug", (0.18, 0.16, 0.28), (0.48, -0.18, 0.312), local_mat("jug_amber", "b07a32", rough=0.72))
    cyl("nutrient_cap", 0.026, 0.028, (0.48, -0.18, 0.466), dark_m, verts=6)
    # Tubagens PVC de alimentação e retorno ligando reservatório <-> bomba <-> tabuleiro
    rod("pipe_tank_pump", (0.24, 0.04, 0.26), (0.37, 0.04, 0.26), 0.018, pipe_m, verts=6)
    rod("pipe_supply_up", (0.48, 0.04, 0.35), (0.48, 0.04, TRAY_Z + 0.01), 0.016, pipe_m, verts=6)
    rod("pipe_drain_dn", (-0.50, -0.12, TRAY_Z + 0.01), (-0.50, -0.12, 0.58), 0.020, pipe_m, verts=6)
    cyl("valve_brass", 0.026, 0.036, (0.48, 0.04, 0.56), brass, verts=6)
    box("valve_handle", (0.075, 0.016, 0.014), (0.51, 0.04, 0.56), local_mat("valve_red", "9c3029", rough=0.72))
    finish_module("base_hydro")

    # --- MÓDULOS 4..7: slot_plant_01 .. slot_plant_04 (4 vasos lado a lado de -X para +X) ---
    slot_specs = [
        ("slot_plant_01", -0.63,  0.01, 0.68, 0.15),
        ("slot_plant_02", -0.21, -0.02, 0.72, 1.40),
        ("slot_plant_03",  0.21,  0.02, 0.70, 2.75),
        ("slot_plant_04",  0.63, -0.01, 0.66, 4.10),
    ]
    pot_base_z = TRAY_Z + 0.032
    for slot_name, px, py, sc, yaw in slot_specs:
        build_potted_weed_plant(slot_name, px, py, pot_base_z, scale=sc, yaw_off=yaw,
                                with_stakes=False, dense=False)
        finish_module(slot_name)

    # --- MÓDULO 8: upgrade_uv_lights (barra LED/UV roxo-rosado suspensa + ventoinha + temporizador) ---
    lz = 1.54
    # Refletor metálico trapezoidal escuro + 2 barras LED/UV roxo-rosado + friso UV visível em 3/4
    tbox("uv_reflector", (1.52, 0.34), (1.36, 0.18), 0.082, (0.0, 0.0, lz), hood_m)
    box("uv_led_strip_f", (1.46, 0.024, 0.028), (0.0,  0.168, lz + 0.002), uv_led)
    box("uv_led_strip_b", (1.46, 0.024, 0.028), (0.0, -0.168, lz + 0.002), uv_led)
    box("uv_led_panel", (1.42, 0.24, 0.018), (0.0, 0.0, lz - 0.008), uv_led)
    # 2 hastes de suspensão do pórtico até ao refletor (otimizado em tris)
    for sx in (-0.64, 0.64):
        box(f"uv_hanger_{sx:.2f}", (0.014, 0.014, GANTRY_Z - (lz + 0.07)),
            (sx, 0.0, 0.5 * (GANTRY_Z + lz + 0.07)), dark_m)
    # Ventoinha de circulação montada no poste direito (+X)
    fx, fy, fz = W * 0.5 - 0.075, 0.16, 1.32
    box("fan_clamp", (0.06, 0.08, 0.06), (fx + 0.02, fy, fz), dark_m)
    cyl("fan_cage", 0.105, 0.042, (fx - 0.05, fy, fz), dark_m, verts=8, rot=(0.0, 1.35, -0.25))
    cyl("fan_hub", 0.028, 0.052, (fx - 0.05, fy, fz), frame_m, verts=6, rot=(0.0, 1.35, -0.25))
    for k in range(3):
        ang = k * (TWO_PI / 3.0)
        rbox(f"fan_blade_{k}", (0.012, 0.082, 0.030),
             (fx - 0.055, fy + math.cos(ang) * 0.044, fz + math.sin(ang) * 0.044),
             frame_m, rot=(ang, 0.35, -0.25))
    # Caixa de temporizador/controlador digital no poste esquerdo (-X)
    tx, ty, tz = -W * 0.5 + 0.055, 0.24, 1.18
    box("timer_body", (0.075, 0.12, 0.16), (tx, ty, tz), timer_m)
    box("timer_screen", (0.010, 0.075, 0.045), (tx - 0.038, ty, tz + 0.032), dark_m)
    box("timer_led", (0.012, 0.020, 0.016), (tx - 0.038, ty + 0.025, tz - 0.025), timer_led)
    finish_module("upgrade_uv_lights")

    snap_min_z_to_zero()
    export_glb("grow_table")


# ===========================================================================
# C) 2 EDIFÍCIOS DE BASE EVOLUÍVEL (Tier 1 e Tier 3 — cutaway completo)
# ===========================================================================
def _add_wheel(prefix, x, y, z_center, r_tire, width, tire_m, rim_m, hub_m):
    """Roda de reboque com eixo em Y (pneu assenta em z = z_center - r_tire)."""
    cyl(f"{prefix}_tire", r_tire, width, (x, y, z_center), tire_m, verts=12, rot=(HALF_PI, 0.0, 0.0))
    cyl(f"{prefix}_rim", r_tire * 0.58, width + 0.016, (x, y, z_center), rim_m, verts=10, rot=(HALF_PI, 0.0, 0.0))
    cyl(f"{prefix}_hub", r_tire * 0.22, width + 0.034, (x, y, z_center), hub_m, verts=6, rot=(HALF_PI, 0.0, 0.0))


def trailer_base():
    """Base Tier 1 (~8.2 x 3.8 x 3.2 m): rulote/caravana sobrevivente sobre 2 eixos + 4 macacos."""
    reset_scene()
    chassis_m = mat("metal_dark", "metal_dark", rough=0.78, metal=0.45)
    tire_m = mat("tire", "tire", rough=0.90)
    rim_m = mat("metal_rust", "metal_rust", rough=0.76, metal=0.40)
    chrome = mat("chrome_worn", "chrome_worn", rough=0.38, metal=0.76)
    body_top = local_mat("trailer_cream", "a8a393", rough=0.80, metal=0.12)
    body_bot = local_mat("trailer_teal", "486066", rough=0.82, metal=0.15)
    stripe_m = mat("metal_rust", "metal_rust", rough=0.82)
    trim_m = mat("gutter", "gutter", rough=0.68, metal=0.45)
    glass = mat("glass", "glass", rough=0.22, metal=0.10)
    roof_m = local_mat("trailer_roof", "6c7074", rough=0.80, metal=0.20)
    ac_m = local_mat("trailer_ac", "b8bab4", rough=0.80)
    awning_a = local_mat("awning_a", "5c5342", rough=0.90)
    awning_b = local_mat("awning_b", "7d4b34", rough=0.90)
    floor_m = local_mat("trailer_lino", "7a6b54", rough=0.88)
    wood_m = mat("wood", "wood", rough=0.90)
    wood_d = mat("wood_dark", "wood_dark", rough=0.92)
    blanket_m = mat("tarp", "tarp", rough=0.92)
    pillow_m = mat("white_off", "white_off", rough=0.90)
    propane_m = local_mat("propane_tank", "9fa19b", rough=0.75, metal=0.25)
    amber = local_mat("trailer_amber", "c47a28", rough=0.38, emission="ffb84d", emission_strength=0.6)

    # Cabina: x ∈ [-3.00, +3.90] (L=6.90 m, centro x=+0.45), y ∈ [-1.52, +1.52] (W=3.04 m)
    # Lança de reboque em -X: x = -3.00 .. -4.22 → comprimento total X ≈ 8.12 m
    # Porta frontal centrada em x = 0.0 na fachada +Y (largura limpa = 1.08 m >= 1.0 m)
    X0, X1 = -3.00, 3.90
    CX = 0.5 * (X0 + X1)
    L_CAB = X1 - X0
    W_CAB = 3.04
    HY = W_CAB * 0.5
    BASE_Z = 0.58
    WALL_H = 2.08
    TOP_Z = BASE_Z + WALL_H  # 2.66 m

    # --- 1) CHASSIS, 2 EIXOS / 4 RODAS, 4 MACACOS ESTABILIZADORES, LANÇA DE REBOQUE (-X) ---
    # Longarinas e travessas de aço
    for sy in (-1.05, 1.05):
        box(f"chassis_beam_{sy:.2f}", (L_CAB - 0.25, 0.12, 0.16), (CX, sy, BASE_Z - 0.09), chassis_m)
    for cx_b in (-2.75, -0.75, 1.15, 3.60):
        box(f"chassis_cross_{cx_b:.2f}", (0.12, W_CAB - 0.22, 0.12), (cx_b, 0.0, BASE_Z - 0.09), chassis_m)
    # Sub-chassis / fundo metálico
    box("chassis_underpan", (L_CAB - 0.04, W_CAB - 0.04, 0.05), (CX, 0.0, BASE_Z - 0.025), chassis_m)

    # 2 eixos tandem + 4 rodas (r=0.33 m, tocam z=0.000, posicionados livres dos degraus da porta!)
    r_wheel = 0.33
    for i, ax in enumerate((1.12, 2.02)):
        cyl(f"chassis_axle_{i}", 0.042, W_CAB - 0.24, (ax, 0.0, r_wheel), chassis_m, verts=6, rot=(HALF_PI, 0.0, 0.0))
        for tag, sy in (("l", -1.0), ("r", 1.0)):
            _add_wheel(f"chassis_wheel_{i}_{tag}", ax, sy * (HY - 0.10), r_wheel, r_wheel, 0.22,
                       tire_m, rim_m, chassis_m)

    # 4 macacos estabilizadores nos 4 cantos assentes em z = 0.000
    for jx in (X0 + 0.32, X1 - 0.32):
        for jy in (-HY + 0.22, HY - 0.22):
            box(f"chassis_jack_pad_{jx:.1f}_{jy:.1f}", (0.18, 0.18, 0.026), (jx, jy, 0.013), chassis_m)
            cyl(f"chassis_jack_leg_{jx:.1f}_{jy:.1f}", 0.032, BASE_Z - 0.08,
                (jx, jy, 0.026 + (BASE_Z - 0.08) * 0.5), chrome, verts=6)
            box(f"chassis_jack_top_{jx:.1f}_{jy:.1f}", (0.12, 0.12, 0.08),
                (jx, jy, BASE_Z - 0.06), chassis_m)

    # Lança de reboque em A à frente (-X) + roda/pé de apoio + 2 botijas de propano
    strut("chassis_tongue_l", (X0 + 0.05, -0.78, BASE_Z - 0.10), (-4.18, -0.04, 0.42), 0.075, 0.10, chassis_m)
    strut("chassis_tongue_r", (X0 + 0.05,  0.78, BASE_Z - 0.10), (-4.18,  0.04, 0.42), 0.075, 0.10, chassis_m)
    box("chassis_coupler", (0.20, 0.14, 0.10), (-4.20, 0.0, 0.42), chassis_m)
    # Pé/macaco da lança a tocar z=0
    cyl("chassis_jockey_post", 0.028, 0.64, (-3.92, 0.0, 0.34), chrome, verts=6)
    box("chassis_jockey_pad", (0.14, 0.14, 0.022), (-3.92, 0.0, 0.011), chassis_m)
    box("chassis_jockey_crank", (0.12, 0.025, 0.025), (-3.92, 0.05, 0.67), rim_m)
    # Tabuleiro + 2 botijas de propano na lança
    box("chassis_gas_tray", (0.42, 0.78, 0.04), (-3.34, 0.0, 0.48), chassis_m)
    for py in (-0.19, 0.19):
        cyl(f"chassis_propane_{py:.2f}", 0.145, 0.48, (-3.34, py, 0.74), propane_m, verts=10)
        cyl(f"chassis_propane_cap_{py:.2f}", 0.070, 0.09, (-3.34, py, 1.02), rim_m, verts=8)

    # --- 2) DEGRAUS METÁLICOS EXTERIORES (stair_ext_*) NA PORTA +Y (x = 0.0) ---
    step_w = 1.24
    # 3 degraus metálicos abertos de z=0.0 até z=0.58 em frente à porta
    steps = [
        (HY + 0.56, 0.16),
        (HY + 0.34, 0.34),
        (HY + 0.12, 0.52),
    ]
    sv, sf = [], []
    for sy_s, sz_s in steps:
        _append_box(sv, sf, 0.0, sy_s, sz_s, step_w, 0.22, 0.042)
    make_mesh("stair_ext_steps", sv, sf, mat_ref=trim_m)
    # Longarinas inclinadas a tocar z=0.000
    for sx_s in (-step_w * 0.5 + 0.03, step_w * 0.5 - 0.03):
        strut(f"stair_ext_stringer_{sx_s:.2f}",
              (sx_s, HY + 0.64, 0.02), (sx_s, HY + 0.02, BASE_Z - 0.02),
              0.042, 0.085, chassis_m)
        box(f"stair_ext_foot_{sx_s:.2f}", (0.07, 0.12, 0.022), (sx_s, HY + 0.64, 0.011), chassis_m)
    # Corrimão lateral direito de entrada (+X)
    rx = step_w * 0.5 - 0.03
    strut("stair_ext_rail_post_lo", (rx, HY + 0.60, 0.16), (rx, HY + 0.60, 0.98), 0.034, 0.034, chrome)
    strut("stair_ext_rail_post_hi", (rx, HY + 0.06, 0.54), (rx, HY + 0.06, 1.40), 0.034, 0.034, chrome)
    strut("stair_ext_handrail", (rx, HY + 0.60, 0.98), (rx, HY + 0.02, 1.40), 0.032, 0.032, chrome)

    # --- 3) PISO INTERIOR (floor_trailer) E MOBILIÁRIO INTERIOR (interior_*) ---
    box("floor_trailer", (L_CAB - 0.24, W_CAB - 0.24, 0.04), (CX, 0.0, BASE_Z + 0.02), floor_m)
    fz = BASE_Z + 0.04  # 0.62 m

    # Tapete gasto à entrada (centro livre para andar!)
    box("interior_rug", (1.28, 0.85, 0.014), (0.0, 0.62, fz + 0.007), blanket_m)

    # Extremo esquerdo (-X, x ∈ [-2.84, -1.62]): cama estreita encostada ao fundo
    box("interior_bed_base", (1.16, 2.15, 0.34), (-2.24, -0.26, fz + 0.17), wood_d)
    box("interior_bed_mattress", (1.12, 2.10, 0.14), (-2.24, -0.26, fz + 0.41), pillow_m)
    box("interior_bed_blanket", (1.15, 1.42, 0.16), (-2.24, 0.06, fz + 0.43), blanket_m)
    box("interior_bed_pillow", (0.76, 0.36, 0.13), (-2.24, -1.04, fz + 0.53), pillow_m)
    # Pequena divisória baixa junto aos pés da cama
    box("interior_divider_bed", (0.09, 1.25, 1.12), (-1.58, -0.74, fz + 0.56), wood_m)

    # Extremo direito (+X, x ∈ [+2.45, +3.75]): balcão/armário de cozinha compacto
    box("interior_counter_base", (1.18, 0.68, 0.82), (3.12, -1.02, fz + 0.41), wood_m)
    box("interior_counter_top", (1.22, 0.72, 0.05), (3.12, -1.02, fz + 0.845), trim_m)
    box("interior_sink", (0.44, 0.38, 0.04), (2.86, -1.02, fz + 0.875), chrome)
    box("interior_stove", (0.42, 0.36, 0.03), (3.42, -1.02, fz + 0.875), chassis_m)
    # Armário vertical / frigorífico pequeno na parede direita +X
    box("interior_cabinet_tall", (0.64, 0.84, 1.56), (3.42, 0.62, fz + 0.78), wood_d)
    box("interior_cabinet_door", (0.03, 0.74, 1.42), (3.09, 0.62, fz + 0.78), wood_m)
    # Mesinha dobrável + banco pequeno encostados à parede traseira -Y (centro super livre!)
    box("interior_wall_desk", (1.30, 0.46, 0.05), (0.55, -1.14, fz + 0.76), wood_m)
    for dx in (0.05, 1.05):
        box(f"interior_desk_leg_{dx:.2f}", (0.05, 0.05, 0.74), (dx, -0.96, fz + 0.37), wood_d)
    box("interior_stool_top", (0.36, 0.36, 0.05), (0.55, -0.82, fz + 0.44), wood_d)
    box("interior_stool_base", (0.28, 0.28, 0.42), (0.55, -0.82, fz + 0.21), chassis_m)

    # --- 4) PAREDES EXTERIORES BICOLOR CANELADAS (wall_ext_*) ---
    wt = 0.14
    h_lo = 0.92
    h_hi = WALL_H - h_lo
    z_lo_mid = BASE_Z + h_lo * 0.5
    z_hi_mid = BASE_Z + h_lo + h_hi * 0.5

    # Parede frontal (+Y) com vão limpo de porta em x=0.0 (door_w=1.08 m, door_h=1.90 m)
    door_w, door_h = 1.08, 1.90
    fy = HY - wt * 0.5
    # Lado esquerdo da porta (x ∈ [X0, -0.54])
    lw = (-door_w * 0.5) - X0
    lx_c = 0.5 * (X0 - door_w * 0.5)
    box("wall_ext_f_lo_l", (lw, wt, h_lo), (lx_c, fy, z_lo_mid), body_bot)
    box("wall_ext_f_hi_l", (lw, wt, h_hi), (lx_c, fy, z_hi_mid), body_top)
    # Lado direito da porta (x ∈ [+0.54, X1])
    rw = X1 - (door_w * 0.5)
    rx_c = 0.5 * (door_w * 0.5 + X1)
    box("wall_ext_f_lo_r", (rw, wt, h_lo), (rx_c, fy, z_lo_mid), body_bot)
    box("wall_ext_f_hi_r", (rw, wt, h_hi), (rx_c, fy, z_hi_mid), body_top)
    # Verga acima da porta
    box("wall_ext_f_lintel", (door_w, wt, WALL_H - door_h), (0.0, fy, BASE_Z + door_h + (WALL_H - door_h) * 0.5), body_top)

    # Parede traseira (-Y) e topo/laterais (-X, +X) bicolor
    box("wall_ext_b_lo", (L_CAB, wt, h_lo), (CX, -fy, z_lo_mid), body_bot)
    box("wall_ext_b_hi", (L_CAB, wt, h_hi), (CX, -fy, z_hi_mid), body_top)
    for tag, wx_c in (("l", X0 + wt * 0.5), ("r", X1 - wt * 0.5)):
        box(f"wall_ext_{tag}_lo", (wt, W_CAB - wt * 2, h_lo), (wx_c, 0.0, z_lo_mid), body_bot)
        box(f"wall_ext_{tag}_hi", (wt, W_CAB - wt * 2, h_hi), (wx_c, 0.0, z_hi_mid), body_top)

    # Faixa horizontal de contraste + nervuras metálicas caneladas exteriores
    stripe_z = BASE_Z + h_lo
    rv, rf = [], []
    # Faixa traseira e laterais
    _append_box(rv, rf, CX, -HY - 0.012, stripe_z, L_CAB + 0.04, 0.024, 0.11)
    _append_box(rv, rf, X0 - 0.012, 0.0, stripe_z, 0.024, W_CAB + 0.04, 0.11)
    _append_box(rv, rf, X1 + 0.012, 0.0, stripe_z, 0.024, W_CAB + 0.04, 0.11)
    # Faixa frontal dividida pela porta
    _append_box(rv, rf, lx_c, HY + 0.012, stripe_z, lw + 0.02, 0.024, 0.11)
    _append_box(rv, rf, rx_c, HY + 0.012, stripe_z, rw + 0.02, 0.024, 0.11)
    make_mesh("wall_ext_stripe", rv, rf, mat_ref=stripe_m)

    # Frisos canelados finos (horizontais) na frente e trás
    cv, cf = [], []
    for rz in (BASE_Z + 0.30, BASE_Z + 0.62, BASE_Z + 1.32, BASE_Z + 1.88):
        _append_box(cv, cf, CX, -HY - 0.008, rz, L_CAB - 0.10, 0.016, 0.028)
        _append_box(cv, cf, lx_c, HY + 0.008, rz, lw - 0.08, 0.016, 0.028)
        _append_box(cv, cf, rx_c, HY + 0.008, rz, rw - 0.08, 0.016, 0.028)
    make_mesh("wall_ext_ribs", cv, cf, mat_ref=trim_m)

    # Cavas de roda metálicas sobre as rodas (+Y e -Y)
    for tag, sy in (("b", -1.0), ("f", 1.0)):
        box(f"wall_ext_fender_{tag}", (1.76, 0.09, 0.12), (1.57, sy * (HY + 0.04), BASE_Z + 0.18), trim_m)

    # Porta exterior de caravana em +Y (x = 0.0) com janelinha e luz exterior
    panel_door("wall_ext_door", 0.0, HY, BASE_Z, 0.98, 1.86, +1.0,
               body_top, trim_m, chrome, glass_m=glass, lintel_m=trim_m)
    box("wall_ext_porch_lamp", (0.11, 0.07, 0.13), (0.72, HY + 0.035, BASE_Z + 1.72), amber)

    # Janelas horizontais de caravana com moldura metálica
    detailed_window("wall_ext_win_f_l", -1.78, HY, BASE_Z + 1.34, 1.18, 0.68, "X", +1.0,
                    glass, trim_m, muntins="v")
    detailed_window("wall_ext_win_f_r", 2.15, HY, BASE_Z + 1.34, 1.32, 0.68, "X", +1.0,
                    glass, trim_m, muntins="multi")
    detailed_window("wall_ext_win_b_l", -1.55, -HY, BASE_Z + 1.34, 1.24, 0.68, "X", -1.0,
                    glass, trim_m, muntins="v")
    detailed_window("wall_ext_win_b_r", 1.85, -HY, BASE_Z + 1.34, 1.36, 0.68, "X", -1.0,
                    glass, trim_m, muntins="multi")
    detailed_window("wall_ext_win_end_r", X1, 0.0, BASE_Z + 1.34, 1.25, 0.68, "Y", +1.0,
                    glass, trim_m, muntins="v")
    # Janela frontal (-X) com proteção de pedra inclinada
    detailed_window("wall_ext_win_nose", X0, 0.0, BASE_Z + 1.36, 1.35, 0.62, "Y", -1.0,
                    glass, trim_m, muntins="v")
    rbox("wall_ext_stone_guard", (0.04, 1.48, 0.56), (X0 - 0.16, 0.0, BASE_Z + 1.68),
         trim_m, rot=(0.0, -0.52, 0.0))

    # Toldo estendido na fachada frontal (+Y) com listras e 2 escoras diagonais
    aw_x0, aw_x1 = -1.15, 3.35
    aw_cx = 0.5 * (aw_x0 + aw_x1)
    aw_w = aw_x1 - aw_x0
    box("wall_ext_awning_roller", (aw_w + 0.12, 0.10, 0.10), (aw_cx, HY + 0.05, TOP_Z - 0.12), trim_m)
    n_stripes = 7
    sw = aw_w / n_stripes
    for i in range(n_stripes):
        sx_i = aw_x0 + (i + 0.5) * sw
        rbox(f"wall_ext_awning_s_{i}", (sw + 0.002, 0.86, 0.025),
             (sx_i, HY + 0.44, TOP_Z - 0.22), awning_a if i % 2 == 0 else awning_b, rot=(-0.22, 0.0, 0.0))
    box("wall_ext_awning_bar", (aw_w + 0.08, 0.055, 0.055), (aw_cx, HY + 0.85, TOP_Z - 0.32), chrome)
    for sx_a in (aw_x0 + 0.12, aw_x1 - 0.12):
        strut(f"wall_ext_awning_strut_{sx_a:.2f}",
              (sx_a, HY + 0.04, BASE_Z + 0.88), (sx_a, HY + 0.84, TOP_Z - 0.32),
              0.028, 0.028, chrome)

    # Roda sobresselente e escada traseira no topo +X
    cyl("wall_ext_spare_tire", 0.31, 0.20, (X1 + 0.12, -0.76, BASE_Z + 0.68), tire_m, verts=10, rot=(0.0, HALF_PI, 0.0))
    cyl("wall_ext_spare_rim", 0.17, 0.22, (X1 + 0.12, -0.76, BASE_Z + 0.68), rim_m, verts=8, rot=(0.0, HALF_PI, 0.0))
    for ly in (0.72, 1.12):
        box(f"wall_ext_ladder_rail_{ly:.2f}", (0.035, 0.035, 2.02), (X1 + 0.12, ly, BASE_Z + 1.06), chrome)
    for rz in (0.82, 1.18, 1.54, 1.90, 2.26):
        box(f"wall_ext_ladder_rung_{rz:.2f}", (0.028, 0.40, 0.028), (X1 + 0.12, 0.92, rz), chrome)

    # --- 5) TEJADILHO (roof_*) COM PERFIL ABAULADO, AC, CLARABOIA E ANTENA ---
    # Tejadilho metálico ligeiramente abaulado (extrudido ao longo de X)
    roof_pts = [
        (-HY - 0.08, TOP_Z - 0.02),
        ( HY + 0.08, TOP_Z - 0.02),
        ( HY + 0.02, TOP_Z + 0.14),
        ( 0.85,      TOP_Z + 0.20),
        (-0.85,      TOP_Z + 0.20),
        (-HY - 0.02, TOP_Z + 0.14),
    ]
    profile_x("roof_shell", roof_pts, L_CAB + 0.18, x_center=CX, mat_ref=roof_m)
    # Frisos laterais do tejadilho
    for sy in (-1, 1):
        box(f"roof_drip_{sy}", (L_CAB + 0.20, 0.06, 0.06), (CX, sy * (HY + 0.06), TOP_Z), trim_m)
    # Unidade AC de tejadilho (caravana clássica)
    box("roof_ac_base", (1.06, 0.82, 0.10), (0.72, 0.0, TOP_Z + 0.24), trim_m)
    tbox("roof_ac_hood", (1.02, 0.78), (0.86, 0.64), 0.24, (0.72, 0.0, TOP_Z + 0.29), ac_m)
    box("roof_ac_grille", (0.48, 0.04, 0.14), (0.72, 0.36, TOP_Z + 0.39), chassis_m)
    # Claraboia/respiradouro + chaminé pequena do fogão
    tbox("roof_vent", (0.52, 0.52), (0.44, 0.44), 0.12, (-1.65, 0.0, TOP_Z + 0.20), ac_m)
    cyl("roof_flue", 0.065, 0.30, (2.85, -0.58, TOP_Z + 0.32), trim_m, verts=8)
    cone("roof_flue_cap", 0.12, 0.02, 0.08, (2.85, -0.58, TOP_Z + 0.49), trim_m, verts=8)
    # Antena de TV/rádio no tejadilho (altura final ≈ 3.22 m)
    cyl("roof_ant_mast", 0.022, 0.42, (-0.55, -0.75, TOP_Z + 0.39), chrome, verts=6)
    box("roof_ant_boom", (0.68, 0.024, 0.024), (-0.55, -0.75, TOP_Z + 0.58), chrome)
    for dx in (-0.28, 0.0, 0.28):
        box(f"roof_ant_el_{dx:.2f}", (0.018, 0.56 - abs(dx) * 0.5, 0.018),
            (-0.55 + dx, -0.75, TOP_Z + 0.58), chrome)

    snap_min_z_to_zero()
    export_glb("trailer_base")


def mansion_base():
    """Base Tier 3 (~15.0 x 12.5 x 7.6 m): mansão fortificada de 2 pisos com garagem e solares."""
    reset_scene()
    stone_d = local_mat("mansion_stone_d", "3a3e44", rough=0.88)
    stone_m = local_mat("mansion_stone_m", "585d63", rough=0.86)
    plaster = local_mat("mansion_plaster", "9c988c", rough=0.86)
    plaster_d = local_mat("mansion_plaster_d", "7d7a70", rough=0.88)
    trim_d = local_mat("mansion_trim", "32363b", rough=0.72, metal=0.35)
    roof_slate = local_mat("mansion_roof", "3c4147", rough=0.80, metal=0.18)
    metal_d = mat("metal_dark", "metal_dark", rough=0.68, metal=0.52)
    chrome = mat("chrome_worn", "chrome_worn", rough=0.38, metal=0.75)
    glass = mat("glass", "glass", rough=0.20, metal=0.12)
    wood_walnut = local_mat("mansion_walnut", "4a3122", rough=0.84)
    wood_floor = local_mat("mansion_floor", "6e553b", rough=0.84)
    conc_floor = mat("concrete_dark", "concrete_dark", rough=0.90)
    garage_door_m = local_mat("garage_metal", "686e75", rough=0.66, metal=0.45)
    solar_m = local_mat("solar_cell", "22354d", rough=0.28, metal=0.30)
    sofa_m = local_mat("mansion_sofa", "4c574d", rough=0.90)
    rug_m = local_mat("mansion_rug", "6e3632", rough=0.92)
    amber = local_mat("mansion_amber", "c47a28", rough=0.35, emission="ffbe55", emission_strength=0.7)
    beacon_r = local_mat("comm_beacon", "c42d27", rough=0.30, emission="e0342d", emission_strength=1.2)

    # Layout em planta:
    # - Ala principal 2 pisos: x ∈ [-5.80, +3.40] (W=9.20 m, centro x=-1.20), y ∈ [-4.80, +4.40] (D=9.20 m, centro y=-0.20)
    #   Entrada principal centrada em x = 0.0 na fachada +Y (y = +4.40), vão duplo limpo = 1.80 m (>= 1.6 m!)
    # - Garagem integrada em +X: x ∈ [+3.40, +7.60] (W=4.20 m, centro x=+5.50), y ∈ [-4.40, +3.80] (D=8.20 m, centro y=-0.30)
    # - Escada exterior lateral em -X: x ∈ [-7.20, -5.80] (largura 1.40 m) → X total = 14.80 m
    # - Alpendre/escada frontal +Y: y = +4.40..+6.25, varanda/pátio traseiro -Y: y = -4.80..-5.80 → Y total ≈ 12.1 m
    # - Alturas: soco z=0.30, Piso 1 z=0.30..3.60 (H1=3.30), Piso 2 z=3.60..6.35 (H2=2.75), cobertura+antena z≈7.55 m
    MX0, MX1 = -5.80, 3.40
    MY0, MY1 = -4.80, 4.40
    MW, MD = MX1 - MX0, MY1 - MY0
    MCX, MCY = 0.5 * (MX0 + MX1), 0.5 * (MY0 + MY1)

    GX0, GX1 = 3.40, 7.60
    GY0, GY1 = -4.40, 3.80
    GW, GD = GX1 - GX0, GY1 - GY0
    GCX, GCY = 0.5 * (GX0 + GX1), 0.5 * (GY0 + GY1)

    BASE_Z = 0.30
    F2_Z = 3.60
    TOP_Z = 6.35
    WT = 0.30

    # --- 1) FUNDAÇÕES / SOCO E PISOS (foundation_* e floor_*) ---
    box("foundation_main", (MW + 0.36, MD + 0.36, BASE_Z), (MCX, MCY, BASE_Z * 0.5), stone_d)
    box("foundation_garage", (GW + 0.24, GD + 0.24, 0.14), (GCX, GCY, 0.07), stone_d)
    # Rampa de acesso à garagem a tocar z=0
    tbox("foundation_garage_ramp", (3.50, 0.72), (3.50, 0.06), 0.14,
         (GCX, GY1 + 0.36, 0.0), conc_floor, top_offset=(0.0, -0.33))
    # Terraço traseiro de pedra
    box("foundation_patio_b", (7.40, 1.05, 0.22), (MCX, MY0 - 0.525, 0.11), stone_m)
    # Plataforma do alpendre frontal centrado em x=0.0
    box("foundation_porch", (4.30, 1.45, BASE_Z), (0.0, MY1 + 0.725, BASE_Z * 0.5), stone_m)

    # Pisos interiores (floor_* reconhecido pelo motor!)
    box("floor_mansion", (MW - 0.44, MD - 0.44, 0.04), (MCX, MCY, BASE_Z + 0.02), wood_floor)
    box("floor_garage", (GW - 0.36, GD - 0.36, 0.04), (GCX, GCY, 0.16), conc_floor)
    fz = BASE_Z + 0.04

    # --- 2) ESCADAS EXTERIORES (stair_ext_*) ---
    # 2a) Degraus frontais largos do alpendre em +Y (centrados em x=0.0)
    box("stair_ext_front_1", (2.90, 0.42, 0.15), (0.0, MY1 + 1.66, 0.075), stone_d)
    box("stair_ext_front_2", (2.60, 0.34, 0.24), (0.0, MY1 + 1.42, 0.12), stone_m)

    # 2b) Escada exterior lateral em -X (x ∈ [-7.12, -5.82]) do chão z=0 até patamar 2º piso z=3.60
    sx_st = -6.48
    st_w = 1.18
    n_steps = 15
    y_bot, y_top = 2.60, -2.50
    run_y = y_top - y_bot
    rise_z = F2_Z
    sv, sf = [], []
    for i in range(n_steps):
        sy_i = y_bot + (i + 0.5) * (run_y / n_steps)
        sz_i = (i + 1) * (rise_z / n_steps) - 0.04
        _append_box(sv, sf, sx_st, sy_i, sz_i, st_w, abs(run_y / n_steps) + 0.03, 0.08)
    make_mesh("stair_ext_side_steps", sv, sf, mat_ref=stone_m)
    # Longarinas, pilares de suporte até z=0 e guarda-corpos da escada lateral
    for side_x in (-st_w * 0.5 + 0.04, st_w * 0.5 - 0.04):
        strut(f"stair_ext_stringer_{side_x:.2f}",
              (sx_st + side_x, y_bot + 0.10, 0.06),
              (sx_st + side_x, y_top, F2_Z - 0.06), 0.07, 0.18, metal_d)
        strut(f"stair_ext_handrail_{side_x:.2f}",
              (sx_st + side_x, y_bot + 0.05, 0.96),
              (sx_st + side_x, y_top, F2_Z + 0.94), 0.048, 0.048, metal_d)
        for k in range(0, 6):
            frac = k / 5.0
            py_k = y_bot + run_y * frac
            pz_k = rise_z * frac
            box(f"stair_ext_post_{side_x:.2f}_{k}", (0.048, 0.048, 0.94),
                (sx_st + side_x, py_k, pz_k + 0.47), metal_d)
    # Patamar do 2º piso + pilares até z=0 + guarda-corpos
    ly_c = -3.28
    ld_y = 1.56
    box("stair_ext_landing", (st_w + 0.14, ld_y, 0.14), (sx_st, ly_c, F2_Z - 0.07), stone_d)
    for py_p in (ly_c - ld_y * 0.44, ly_c + ld_y * 0.44):
        box(f"stair_ext_support_{py_p:.2f}", (0.14, 0.14, F2_Z - 0.10),
            (sx_st - st_w * 0.46, py_p, (F2_Z - 0.10) * 0.5), stone_d)
    # Guarda-corpos do patamar superior
    gv, gf = [], []
    gx_out = sx_st - st_w * 0.5 - 0.02
    gy_back = ly_c - ld_y * 0.5 + 0.04
    for hz in (F2_Z + 0.48, F2_Z + 0.96):
        _append_box(gv, gf, gx_out, ly_c, hz, 0.055, ld_y, 0.055)
        _append_box(gv, gf, sx_st, gy_back, hz, st_w + 0.12, 0.055, 0.055)
    for px_g, py_g in ((gx_out, gy_back), (gx_out, ly_c + ld_y * 0.46), (sx_st + st_w * 0.46, gy_back)):
        _append_box(gv, gf, px_g, py_g, F2_Z + 0.48, 0.06, 0.06, 0.98)
    make_mesh("stair_ext_landing_guard", gv, gf, mat_ref=metal_d)

    # --- 3) INTERIOR ESPAÇOSO DO PISO TÉRREO (interior_*) ---
    # Grande corredor central/hall limpo para montar múltiplas estações de base!
    box("interior_hall_rug", (2.20, 4.40, 0.016), (0.0, 1.35, fz + 0.008), rug_m)
    # Arco/divisória baixa estrutural separando zona lounge (-X) do hall central aberto (sem sobreposição coplanar!)
    box("interior_arch_pillar_a", (0.28, 0.36, 2.58), (-2.35, 1.40, fz + 1.29), plaster_d)
    box("interior_arch_pillar_b", (0.28, 0.36, 2.58), (-2.35, -1.60, fz + 1.29), plaster_d)
    box("interior_arch_beam", (0.30, 3.36, 0.34), (-2.35, -0.10, fz + 2.75), wood_walnut)
    box("interior_low_wall_f", (0.18, 2.10, 1.05), (-2.35, 2.85, fz + 0.525), plaster_d)
    box("interior_low_wall_cap", (0.24, 2.14, 0.06), (-2.35, 2.85, fz + 1.08), wood_walnut)

    # Zona lounge à esquerda (-X, x ∈ [-5.3, -2.7])
    box("interior_sofa_base", (0.90, 2.40, 0.42), (-4.95, -0.35, fz + 0.21), sofa_m)
    box("interior_sofa_back", (0.22, 2.40, 0.52), (-5.28, -0.35, fz + 0.62), sofa_m)
    box("interior_sofa_l", (1.35, 0.85, 0.42), (-4.28, -1.12, fz + 0.21), sofa_m)
    box("interior_coffee_table", (0.76, 1.25, 0.08), (-3.80, 0.05, fz + 0.42), wood_walnut)
    for tx in (-4.10, -3.50):
        for ty in (-0.48, 0.58):
            box(f"interior_ct_leg_{tx:.1f}_{ty:.1f}", (0.06, 0.06, 0.38), (tx, ty, fz + 0.19), metal_d)
    # Estante/armário contra a parede traseira-esquerda
    box("interior_bookshelf", (1.85, 0.44, 1.95), (-4.20, -4.25, fz + 0.975), wood_walnut)

    # Balcão de comando / arrumação encostado à parede traseira central (-Y)
    box("interior_cmd_counter", (3.20, 0.66, 0.90), (-0.40, -4.12, fz + 0.45), wood_walnut)
    box("interior_cmd_top", (3.26, 0.72, 0.06), (-0.40, -4.12, fz + 0.93), stone_m)
    # Divisória parcial entre hall e garagem com passagem larga aberta (2.2 m!)
    box("interior_gar_div_f", (0.24, 2.45, 2.95), (3.40, 2.75, fz + 1.475), plaster_d)
    box("interior_gar_div_b", (0.24, 2.45, 2.95), (3.40, -3.05, fz + 1.475), plaster_d)
    box("interior_gar_lintel", (0.24, 3.36, 0.42), (3.40, -0.15, fz + 2.75), stone_m)
    # Estante industrial dentro da garagem contra a parede +X (deixando o centro livre!)
    box("interior_gar_rack", (0.55, 2.80, 1.85), (7.02, -0.40, 0.18 + 0.925), metal_d)
    for sz in (0.65, 1.25, 1.85):
        box(f"interior_gar_shelf_{sz:.2f}", (0.52, 2.74, 0.04), (7.02, -0.40, sz), wood_floor)

    # --- 4) PAREDES EXTERIORES (wall_ext_*) — 2 PISOS + GARAGEM + ALPENDRE + MURO BAIXO ---
    H_FULL = TOP_Z - BASE_Z  # 6.05 m
    H_GAR = F2_Z - 0.14      # 3.46 m

    # Parede frontal principal (+Y em y = MY1 - WT/2) com vão duplo largo em x=0.0 (door_w=1.80 m!)
    fy = MY1 - WT * 0.5
    door_w, door_h = 1.80, 2.40
    lw = (-door_w * 0.5) - MX0
    lx_c = 0.5 * (MX0 - door_w * 0.5)
    rw = MX1 - (door_w * 0.5)
    rx_c = 0.5 * (door_w * 0.5 + MX1)
    box("wall_ext_main_f_l", (lw, WT, H_FULL), (lx_c, fy, BASE_Z + H_FULL * 0.5), plaster)
    box("wall_ext_main_f_r", (rw, WT, H_FULL), (rx_c, fy, BASE_Z + H_FULL * 0.5), plaster)
    box("wall_ext_main_f_above", (door_w, WT, H_FULL - door_h),
        (0.0, fy, BASE_Z + door_h + (H_FULL - door_h) * 0.5), plaster)

    # Parede traseira (-Y) e laterais (-X, +X 2º piso) da ala principal
    box("wall_ext_main_b", (MW, WT, H_FULL), (MCX, MY0 + WT * 0.5, BASE_Z + H_FULL * 0.5), plaster)
    box("wall_ext_main_l", (WT, MD - WT * 2, H_FULL), (MX0 + WT * 0.5, MCY, BASE_Z + H_FULL * 0.5), plaster)
    # Parede +X da ala principal: 2º piso inteiro (acima do terraço da garagem)
    box("wall_ext_main_r_2f", (WT, MD - WT * 2, TOP_Z - F2_Z),
        (MX1 - WT * 0.5, MCY, F2_Z + (TOP_Z - F2_Z) * 0.5), plaster)

    # Pilastras angulares em pedra/betão escuro + cintas de piso vazadas (cutaway limpo!)
    for sx in (MX0 + 0.14, MX1 - 0.14):
        for sy in (MY0 + 0.14, MY1 - 0.14):
            box(f"wall_ext_pilaster_{sx:.1f}_{sy:.1f}", (0.38, 0.38, H_FULL + 0.04),
                (sx, sy, BASE_Z + H_FULL * 0.5), stone_d)
    perimeter_band("wall_ext_plinth_band", (MW + 0.16, MD + 0.16, 0.85), (MCX, MCY, BASE_Z + 0.425), stone_m)
    perimeter_band("wall_ext_floor_band", (MW + 0.28, MD + 0.28, 0.24), (MCX, MCY, F2_Z), stone_d)
    perimeter_band("wall_ext_eave_band", (MW + 0.24, MD + 0.24, 0.18), (MCX, MCY, TOP_Z - 0.09), trim_d)

    # Garagem acoplada em +X (1 piso, paredes exteriores + portão basculante em +Y)
    g_wt = 0.26
    box("wall_ext_gar_r", (g_wt, GD, H_GAR), (GX1 - g_wt * 0.5, GCY, 0.14 + H_GAR * 0.5), plaster_d)
    box("wall_ext_gar_b", (GW - g_wt, g_wt, H_GAR), (GCX - g_wt * 0.5, GY0 + g_wt * 0.5, 0.14 + H_GAR * 0.5), plaster_d)
    # Frente da garagem com abertura de portão basculante (3.10 x 2.45 m)
    gd_w, gd_h = 3.10, 2.45
    g_side_w = (GW - gd_w) * 0.5
    box("wall_ext_gar_f_l", (g_side_w, g_wt, H_GAR), (GX0 + g_side_w * 0.5, GY1 - g_wt * 0.5, 0.14 + H_GAR * 0.5), plaster_d)
    box("wall_ext_gar_f_r", (g_side_w, g_wt, H_GAR), (GX1 - g_side_w * 0.5, GY1 - g_wt * 0.5, 0.14 + H_GAR * 0.5), plaster_d)
    box("wall_ext_gar_f_top", (gd_w, g_wt, H_GAR - gd_h), (GCX, GY1 - g_wt * 0.5, 0.14 + gd_h + (H_GAR - gd_h) * 0.5), plaster_d)
    # Portão basculante seccionado com frisos horizontais e janela superior
    box("wall_ext_garage_door", (gd_w - 0.04, 0.09, gd_h - 0.02), (GCX, GY1 - 0.10, 0.14 + gd_h * 0.5), garage_door_m)
    for k in range(4):
        box(f"wall_ext_gar_rib_{k}", (gd_w - 0.10, 0.03, 0.045),
            (GCX, GY1 - 0.045, 0.58 + k * 0.46), trim_d)
    for gx_l in (GCX - 0.96, GCX - 0.32, GCX + 0.32, GCX + 0.96):
        wall_quad(f"wall_ext_gar_lite_{gx_l:.2f}", gx_l, GY1 - 0.042, 0.14 + gd_h - 0.32, 0.48, 0.28, "X", +1.0, glass)

    # Alpendre frontal elegante (4 colunas de pedra) + varanda do 2º piso acima da entrada
    for cx_p in (-1.92, -0.98, 0.98, 1.92):
        box(f"wall_ext_porch_col_{cx_p:.2f}", (0.26, 0.26, F2_Z - BASE_Z),
            (cx_p, MY1 + 1.24, BASE_Z + (F2_Z - BASE_Z) * 0.5), stone_d)
        box(f"wall_ext_porch_base_{cx_p:.2f}", (0.36, 0.36, 0.36), (cx_p, MY1 + 1.24, BASE_Z + 0.18), stone_m)
    # Laje da varanda frontal do 2º piso + guarda-corpos metálicos (wall_ext_ para desvanecer no cutaway!)
    box("wall_ext_balcony_f_slab", (4.40, 1.52, 0.22), (0.0, MY1 + 0.76, F2_Z), stone_d)
    for hz in (F2_Z + 0.50, F2_Z + 0.98):
        box(f"wall_ext_balc_f_bar_{hz:.2f}", (4.30, 0.06, 0.06), (0.0, MY1 + 1.46, hz), trim_d)
        for sx in (-2.12, 2.12):
            box(f"wall_ext_balc_s_bar_{sx:.1f}_{hz:.2f}", (0.06, 1.44, 0.06), (sx, MY1 + 0.74, hz), trim_d)
    for bx_p in (-2.12, -1.06, 0.0, 1.06, 2.12):
        box(f"wall_ext_balc_post_{bx_p:.1f}", (0.07, 0.07, 0.98), (bx_p, MY1 + 1.46, F2_Z + 0.52), trim_d)

    # Guarda-corpos do terraço do 2º piso por cima da garagem (+X)
    for hz in (F2_Z + 0.50, F2_Z + 0.98):
        box(f"wall_ext_terr_r_{hz:.2f}", (0.06, GD - 0.24, 0.06), (GX1 - 0.12, GCY, hz), trim_d)
        box(f"wall_ext_terr_f_{hz:.2f}", (GW - 0.20, 0.06, 0.06), (GCX, GY1 - 0.12, hz), trim_d)
        box(f"wall_ext_terr_b_{hz:.2f}", (GW - 0.20, 0.06, 0.06), (GCX, GY0 + 0.12, hz), trim_d)
    for ty_p in (GY0 + 0.12, -1.6, 1.0, GY1 - 0.12):
        box(f"wall_ext_terr_post_{ty_p:.1f}", (0.07, 0.07, 0.98), (GX1 - 0.12, ty_p, F2_Z + 0.52), trim_d)

    # Muro baixo fortificado + pilares flanqueando o jardim frontal (+Y)
    box("wall_ext_lowwall_l", (3.55, 0.24, 0.78), (-3.95, MY1 + 1.25, 0.39), stone_m)
    box("wall_ext_lowwall_cap_l", (3.65, 0.30, 0.08), (-3.95, MY1 + 1.25, 0.82), stone_d)
    box("wall_ext_lowwall_post_l", (0.38, 0.38, 1.05), (-5.70, MY1 + 1.25, 0.525), stone_d)
    box("wall_ext_lowwall_post_lamp", (0.16, 0.16, 0.18), (-5.70, MY1 + 1.25, 1.14), amber)

    # Porta principal dupla em +Y (x = 0.0) + candeeiros de fachada
    panel_door("wall_ext_main_door", 0.0, MY1, BASE_Z, 1.72, 2.34, +1.0,
               wood_walnut, stone_d, chrome, glass_m=glass, lintel_m=stone_m, double=True)
    for sx in (-1.22, 1.22):
        box(f"wall_ext_sconce_b_{sx:.1f}", (0.12, 0.10, 0.22), (sx, MY1 + 0.05, BASE_Z + 1.98), trim_d)
        box(f"wall_ext_sconce_g_{sx:.1f}", (0.10, 0.10, 0.16), (sx, MY1 + 0.09, BASE_Z + 1.96), amber)
    # Porta do 2º piso para a varanda frontal (+Y) e para a escada exterior (-X)
    panel_door("wall_ext_door_2f_front", 0.0, MY1, F2_Z, 1.44, 2.15, +1.0,
               trim_d, stone_d, chrome, glass_m=glass, lintel_m=stone_m, double=True)
    # Porta lateral do 2º piso ligada ao patamar da escada exterior (-X)
    box("wall_ext_door_2f_side", (0.12, 1.02, 2.08), (MX0 - 0.02, ly_c, F2_Z + 1.04), wood_walnut)
    box("wall_ext_door_2f_frame", (0.14, 1.18, 2.18), (MX0 - 0.04, ly_c, F2_Z + 1.09), stone_d)
    # Porta deslizante do 2º piso para o terraço da garagem (+X)
    detailed_window("wall_ext_door_terrace", MX1, 0.20, F2_Z + 1.15, 1.95, 2.05, "Y", +1.0,
                    glass, trim_d, sill_m=stone_d, lintel_m=stone_d, muntins="v")

    # Grandes janelas modernas com moldura de pedra escura nos 2 pisos
    for z_f in (BASE_Z + 1.72, F2_Z + 1.42):
        detailed_window(f"wall_ext_win_f_l_{z_f:.1f}", -3.75, MY1, z_f, 1.95, 1.38, "X", +1.0,
                        glass, trim_d, sill_m=stone_d, lintel_m=stone_d, muntins="multi")
        detailed_window(f"wall_ext_win_f_r_{z_f:.1f}", 2.22, MY1, z_f, 1.18, 1.38, "X", +1.0,
                        glass, trim_d, sill_m=stone_d, lintel_m=stone_d, muntins="v")
        for wx_b in (-3.65, -0.95, 1.65):
            detailed_window(f"wall_ext_win_b_{z_f:.1f}_{wx_b:.1f}", wx_b, MY0, z_f, 1.55, 1.32, "X", -1.0,
                            glass, trim_d, sill_m=stone_d, lintel_m=stone_d, muntins="v")
    # Janelas na lateral -X (longe da porta do patamar) e lateral da garagem +X
    detailed_window("wall_ext_win_l_1f", MX0, 1.20, BASE_Z + 1.72, 1.65, 1.32, "Y", -1.0,
                    glass, trim_d, sill_m=stone_d, lintel_m=stone_d, muntins="v")
    detailed_window("wall_ext_win_l_2f", MX0, 1.40, F2_Z + 1.42, 1.65, 1.28, "Y", -1.0,
                    glass, trim_d, sill_m=stone_d, lintel_m=stone_d, muntins="v")
    detailed_window("wall_ext_win_gar_r", GX1, -0.40, 1.95, 1.55, 0.85, "Y", +1.0,
                    glass, trim_d, sill_m=stone_d, lintel_m=stone_d, muntins="multi")
    detailed_window("wall_ext_win_gar_b", GCX, GY0, 2.05, 1.55, 0.80, "X", -1.0,
                    glass, trim_d, sill_m=stone_d, lintel_m=stone_d, muntins="v")
    box("wall_ext_gar_meter", (0.45, 0.14, 0.58), (GX1 - 0.85, GY0 - 0.07, 1.25), trim_d)

    # --- 5) COBERTURAS (roof_*) — TELHADO MODERNO + TERRAÇO GARAGEM + SOLARES + HVAC + ANTENA ---
    # Laje do terraço por cima da garagem como roof_* para o cutaway mostrar o interior da garagem!
    flat_roof("roof_garage_deck", GW + 0.16, GD + 0.16, 0.22, F2_Z - 0.11, stone_m, loc=(GCX, GCY))

    # Telhado moderno inclinado de 2 águas suaves sobre a ala principal (cumeeira em X)
    peak_h = 0.80
    gable_roof(
        "roof_main", MW, MD, TOP_Z, peak_h=peak_h, overhang_x=0.45, overhang_y=0.48,
        thick=0.16, roof_m=roof_slate, gable_m=plaster_d, trim_m=trim_d, gutter_m=metal_d,
        center=(MCX, MCY), along_x=True,
    )
    # Pala moderna acima da varanda frontal
    box("roof_porch_canopy", (4.60, 1.65, 0.16), (0.0, MY1 + 0.82, TOP_Z + 0.04), trim_d)

    # 2 bancos de painéis solares na água frontal (+Y) do telhado
    slope_ang = math.atan(peak_h / (MD * 0.5))
    for i, sx_p in enumerate((-3.15, 0.55)):
        py_s = MCY + 2.25
        pz_s = TOP_Z + peak_h - (2.25 * (peak_h / (MD * 0.5))) + 0.23
        rbox(f"roof_solar_frame_{i}", (3.10, 1.72, 0.06), (sx_p, py_s, pz_s),
             chrome, rot=(-slope_ang, 0.0, 0.0))
        rbox(f"roof_solar_cells_{i}", (2.96, 1.58, 0.04), (sx_p, py_s + 0.01, pz_s + 0.03),
             solar_m, rot=(-slope_ang, 0.0, 0.0))
        for gx_s in (-0.95, 0.0, 0.95):
            rbox(f"roof_solar_bar_{i}_{gx_s:.1f}", (0.035, 1.60, 0.05),
                 (sx_p + gx_s, py_s + 0.01, pz_s + 0.035), chrome, rot=(-slope_ang, 0.0, 0.0))

    # Unidade HVAC robusta na água traseira / plataforma de serviço
    hx, hy = -3.45, MCY - 2.15
    hz = TOP_Z + peak_h - (2.15 * (peak_h / (MD * 0.5))) + 0.18
    box("roof_hvac_pad", (1.85, 1.25, 0.36), (hx, hy, hz - 0.12), stone_d)
    box("roof_hvac_body", (1.68, 1.08, 0.64), (hx, hy, hz + 0.36), garage_door_m)
    for dx in (-0.42, 0.42):
        cyl(f"roof_hvac_fan_{dx:.2f}", 0.32, 0.08, (hx + dx, hy, hz + 0.70), trim_d, verts=10)
    box("roof_hvac_duct", (0.36, 0.42, 0.32), (hx + 0.98, hy, hz + 0.24), trim_d)

    # Antena de comunicações do Black Market (assente sobre o telhado, parabólica livre, topo z ≈ 7.75 m)
    ax, ay = 1.65, MCY - 1.95
    z_roof_at_a = TOP_Z + peak_h - (1.95 * (peak_h / (MD * 0.5))) + 0.16
    box("roof_comm_mount", (0.58, 0.58, 0.34), (ax, ay, z_roof_at_a - 0.08), stone_d)
    az_top = z_roof_at_a + 0.09
    cyl("roof_comm_mast", 0.045, 0.72, (ax, ay, az_top + 0.36), chrome, verts=8)
    for k in range(3):
        ka = k * (TWO_PI / 3.0) + 0.3
        strut(f"roof_comm_guy_{k}",
              (ax + math.cos(ka) * 0.38, ay + math.sin(ka) * 0.38, az_top - 0.06),
              (ax, ay, az_top + 0.42), 0.022, 0.022, metal_d)
    # Antena parabólica completamente acima do telhado!
    cone("roof_comm_dish", 0.36, 0.07, 0.14, (ax + 0.16, ay + 0.14, az_top + 0.46),
         plaster, verts=12, rot=(0.95, 0.0, -0.75))
    rod("roof_comm_lnb", (ax + 0.16, ay + 0.14, az_top + 0.46),
        (ax + 0.34, ay + 0.32, az_top + 0.58), 0.015, metal_d, verts=5)
    # Barra cruzada de dipolos + farol vermelho no topo (z ≈ 7.76 m)
    box("roof_comm_cross_1", (0.82, 0.028, 0.028), (ax, ay, az_top + 0.62), chrome)
    box("roof_comm_cross_2", (0.028, 0.82, 0.028), (ax, ay, az_top + 0.70), chrome)
    cyl("roof_comm_beacon", 0.042, 0.075, (ax, ay, az_top + 0.78), beacon_r, verts=8)

    snap_min_z_to_zero()
    export_glb("mansion_base")


# ===========================================================================
# Ponto de entrada com filtro CLI após "--"
# ===========================================================================
BUILDERS = [
    ("cargo_weed_plant",  cargo_weed_plant),
    ("cargo_safe",        cargo_safe),
    ("cargo_weapon_case", cargo_weapon_case),
    ("cargo_money_bag",   cargo_money_bag),
    ("cargo_art_statue",  cargo_art_statue),
    ("cargo_jewelry_box", cargo_jewelry_box),
    ("cargo_workbench",   cargo_workbench),
    ("grow_table",        grow_table),
    ("trailer_base",      trailer_base),
    ("mansion_base",      mansion_base),
]


def main():
    wanted = set()
    if "--" in sys.argv:
        idx = sys.argv.index("--")
        wanted = {a.strip() for a in sys.argv[idx + 1:] if a.strip()}
    known = {name for name, _ in BUILDERS}
    unknown = wanted - known
    if unknown:
        raise SystemExit(f"Modelos desconhecidos: {sorted(unknown)}. Disponíveis: {sorted(known)}")
    for name, fn in BUILDERS:
        if wanted and name not in wanted:
            continue
        fn()


if __name__ == "__main__":
    main()
