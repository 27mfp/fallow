"""Gera 4 edifícios POI de Comércio & Lazer (Lote 22) da Zona Morta.

Uso (executar a partir de zona-morta/):
    blender --background --python blender/world/gen_poi_commercial.py
    blender --background --python blender/world/gen_poi_commercial.py -- convenience_store nightclub_bar

Convenções:
- 1 unidade Blender = 1 metro, origem centrada na base, minY = 0.0000 em glTF.
- Frente voltada para +Y em Blender (-Z em glTF), porta principal centrada em x = 0 (>= 1.4 m).
- Flat shading, Principled BSDF sem texturas, importa lib.py sem a modificar.
- Prefixos de cutaway obrigatórios em todos os objetos:
  roof* (cobertura, platibandas, letreiros superiores, HVAC),
  wall_ext_* (paredes exteriores, montras, toldos, colunas, apliques),
  interior_* (chão, divisórias e mobiliário interior),
  stair_ext_* (escadas, rampas e degraus exteriores).
"""
import os
import sys
import math

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from lib import (  # noqa: E402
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
    wall_front,
    flat_roof,
)


# ---------------------------------------------------------------------------
# Materiais locais (sem alterar lib.py)
# ---------------------------------------------------------------------------
def _hex_rgba(hex_rgb):
    h = hex_rgb.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
        1.0,
    )


def local_mat(name, hex_rgb, rough=0.85, metal=0.0, emission=0.0):
    """Cria (ou reutiliza) material Principled BSDF local com cor hex RGB."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    col = _hex_rgba(hex_rgb)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emission > 0.0:
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = emission
    return m


# ---------------------------------------------------------------------------
# Auxiliares de malha (auto-contidos, coerentes com gen_buildings.py)
# ---------------------------------------------------------------------------
def _append_box(verts, faces, cx, cy, cz, sx, sy, sz, skip_face=None):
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


def parapet_roof(prefix, w, d, top_z, slab_t, par_h, par_t,
                 roof_m, par_m, cop_m, center=(0.0, 0.0)):
    cx, cy = center
    flat_roof(prefix, w, d, slab_t, top_z, roof_m, loc=(cx, cy))
    par_z = top_z + slab_t
    hw, hd = w * 0.5, d * 0.5

    pv, pf = [], []
    _append_box(pv, pf, cx, cy + hd - par_t * 0.5, par_z + par_h * 0.5, w, par_t, par_h, skip_face="-Z")
    _append_box(pv, pf, cx, cy - hd + par_t * 0.5, par_z + par_h * 0.5, w, par_t, par_h, skip_face="-Z")
    side_d = max(0.05, d - 2.0 * par_t)
    _append_box(pv, pf, cx - hw + par_t * 0.5, cy, par_z + par_h * 0.5, par_t, side_d, par_h, skip_face="-Z")
    _append_box(pv, pf, cx + hw - par_t * 0.5, cy, par_z + par_h * 0.5, par_t, side_d, par_h, skip_face="-Z")
    make_mesh(f"{prefix}_parapet", pv, pf, mat_ref=par_m)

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
                 duct_dir=None, duct_len=0.0, twin_fans=False, fan_verts=6):
    curb_h = 0.10
    box(f"{prefix}_curb", (w * 0.92, d * 0.92, curb_h),
        (x, y, z_base + curb_h * 0.5), trim_m)
    zb = z_base + curb_h
    box(f"{prefix}_body", (w, d, h), (x, y, zb + h * 0.5), body_m)
    box(f"{prefix}_grill", (w * 0.72, 0.05, h * 0.52),
        (x, y + d * 0.5 + 0.015, zb + h * 0.52), trim_m)
    if twin_fans:
        r = min(w * 0.20, d * 0.36)
        for tag, sx in (("l", -0.25), ("r", 0.25)):
            cyl(f"{prefix}_fan_{tag}", r, 0.08,
                (x + sx * w, y, zb + h + 0.04), trim_m, verts=fan_verts)
            box(f"{prefix}_fan_bar_{tag}", (r * 1.9, 0.045, 0.03),
                (x + sx * w, y, zb + h + 0.095), trim_m)
    else:
        r = min(w, d) * 0.34
        cyl(f"{prefix}_fan", r, 0.08, (x, y, zb + h + 0.04), trim_m, verts=fan_verts)
        box(f"{prefix}_fan_bar", (r * 1.9, 0.05, 0.03),
            (x, y, zb + h + 0.095), trim_m)
    # Grelha lateral no lado -X e +X para volume em vista 3/4
    gv, gf = [], []
    for i in range(3):
        gz = zb + h * (0.28 + i * 0.22)
        _append_box(gv, gf, x, y - d * 0.5 - 0.018, gz, w * 0.68, 0.04, 0.055, skip_face="+Y")
    make_mesh(f"{prefix}_louvers", gv, gf, mat_ref=trim_m)
    if duct_dir and duct_len > 0.1:
        dx, dy = duct_dir
        dw = 0.32 if dy != 0 else duct_len
        dd = duct_len if dy != 0 else 0.32
        cx = x + dx * (w * 0.5 + duct_len * 0.5)
        cy = y + dy * (d * 0.5 + duct_len * 0.5)
        box(f"{prefix}_duct", (dw, dd, 0.30), (cx, cy, zb + h * 0.45), body_m)
        ex = x + dx * (w * 0.5 + duct_len - 0.16)
        ey = y + dy * (d * 0.5 + duct_len - 0.16)
        dh = zb + h * 0.45 - z_base
        box(f"{prefix}_duct_drop", (0.34, 0.34, dh), (ex, ey, z_base + dh * 0.5), trim_m)


def roof_exhaust_vent(prefix, x, y, z_base, r, h, body_m, cap_m, verts=8):
    cyl(f"{prefix}_base", r * 1.18, 0.10, (x, y, z_base + 0.05), cap_m, verts=verts)
    cyl(f"{prefix}_stack", r, h, (x, y, z_base + 0.10 + h * 0.5), body_m, verts=verts)
    cone(f"{prefix}_cap", r * 1.48, r * 0.18, 0.20,
         (x, y, z_base + 0.10 + h + 0.12), cap_m, verts=verts)


def storefront_bay(prefix, x, y_face, z_center, w, h, side,
                   glass_m, frame_m, mullions=2, transom_h=0.0):
    wall_quad(f"{prefix}_glass", x, y_face + side * 0.022, z_center, w, h, "X", side, glass_m)
    fv, ff = [], []
    back_f = "-Y" if side > 0 else "+Y"
    t = 0.08
    _append_box(fv, ff, x, y_face + side * 0.045, z_center + h * 0.5 + t * 0.5,
                w + 2 * t, 0.09, t, skip_face=back_f)
    _append_box(fv, ff, x, y_face + side * 0.055, z_center - h * 0.5 - t * 0.5,
                w + 2 * t + 0.06, 0.11, t + 0.02, skip_face=back_f)
    for sgn in (-1.0, 1.0):
        _append_box(fv, ff, x + sgn * (w * 0.5 + t * 0.5), y_face + side * 0.045, z_center,
                    t, 0.09, h, skip_face=back_f)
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
    door_h = h - transom_h if transom_h > 0.05 else h
    wall_quad(f"{prefix}_glass", x, y_face + side * 0.012, base_z + h * 0.5,
              w - 0.06, h - 0.06, "X", side, glass_m)
    fv, ff = [], []
    back_f = "-Y" if side > 0 else "+Y"
    jt = 0.09
    for sgn in (-1.0, 1.0):
        _append_box(fv, ff, x + sgn * (w * 0.5 + jt * 0.5), y_face + side * 0.035,
                    base_z + h * 0.5, jt, 0.11, h, skip_face=back_f)
    _append_box(fv, ff, x, y_face + side * 0.04, base_z + h + 0.05,
                w + 2 * jt + 0.08, 0.12, 0.10, skip_face=back_f)
    _append_box(fv, ff, x, y_face + side * 0.028, base_z + door_h * 0.5,
                0.08, 0.06, door_h, skip_face=back_f)
    _append_box(fv, ff, x, y_face + side * 0.026, base_z + kick_h * 0.5,
                w, 0.06, kick_h, skip_face=back_f)
    if transom_h > 0.05:
        _append_box(fv, ff, x, y_face + side * 0.032, base_z + door_h,
                    w, 0.08, 0.075, skip_face=back_f)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)

    hv, hf = [], []
    leaf_w = w * 0.5
    for sgn in (-1.0, 1.0):
        _append_box(hv, hf, x + sgn * (leaf_w * 0.5), y_face + side * 0.052,
                    base_z + 1.02, leaf_w * 0.62, 0.045, 0.05, skip_face=back_f)
        _append_box(hv, hf, x + sgn * 0.14, y_face + side * 0.062,
                    base_z + 1.12, 0.04, 0.05, 0.42, skip_face=back_f)
    make_mesh(f"{prefix}_handles", hv, hf, mat_ref=handle_m)


def framed_door(prefix, x, y_face, base_z, w, h, side, leaf_m, frame_m,
                handle_m=None, bars=0, double_split=False, along="X"):
    jt = 0.09
    fv, ff = [], []
    lv, lf = [], []
    if along == "X":
        bf = "-Y" if side > 0 else "+Y"
        for sgn in (-1.0, 1.0):
            _append_box(fv, ff, x + sgn * (w * 0.5 + jt * 0.5), y_face + side * 0.045,
                        base_z + h * 0.5, jt, 0.11, h, skip_face=(bf, "-Z"))
        _append_box(fv, ff, x, y_face + side * 0.05, base_z + h + jt * 0.5,
                    w + 2 * jt + 0.04, 0.12, jt, skip_face=bf)
        if double_split:
            _append_box(fv, ff, x, y_face + side * 0.05, base_z + h * 0.5,
                        0.05, 0.06, h, skip_face=(bf, "-Z"))
        for i in range(bars):
            bz = base_z + h * (0.30 + 0.42 * i / max(1, bars - 1)) if bars > 1 else base_z + h * 0.52
            _append_box(fv, ff, x, y_face + side * 0.065, bz, w - 0.04, 0.06, 0.14, skip_face=bf)
        _append_box(lv, lf, x, y_face + side * 0.01, base_z + h * 0.5, w, 0.08, h, skip_face=(bf, "-Z"))
        if handle_m:
            box(f"{prefix}_handle", (0.05, 0.08, 0.18),
                (x + w * 0.36, y_face + side * 0.075, base_z + 1.04), handle_m)
    else:
        bf = "-X" if side > 0 else "+X"
        for sgn in (-1.0, 1.0):
            _append_box(fv, ff, x + side * 0.045, y_face + sgn * (w * 0.5 + jt * 0.5),
                        base_z + h * 0.5, 0.11, jt, h, skip_face=(bf, "-Z"))
        _append_box(fv, ff, x + side * 0.05, y_face, base_z + h + jt * 0.5,
                    0.12, w + 2 * jt + 0.04, jt, skip_face=bf)
        if double_split:
            _append_box(fv, ff, x + side * 0.05, y_face, base_z + h * 0.5,
                        0.06, 0.05, h, skip_face=(bf, "-Z"))
        for i in range(bars):
            bz = base_z + h * (0.30 + 0.42 * i / max(1, bars - 1)) if bars > 1 else base_z + h * 0.52
            _append_box(fv, ff, x + side * 0.065, y_face, bz, 0.06, w - 0.04, 0.14, skip_face=bf)
        _append_box(lv, lf, x + side * 0.01, y_face, base_z + h * 0.5, 0.08, w, h, skip_face=(bf, "-Z"))
        if handle_m:
            box(f"{prefix}_handle", (0.08, 0.05, 0.18),
                (x + side * 0.075, y_face + w * 0.36, base_z + 1.04), handle_m)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)
    make_mesh(f"{prefix}_leaf", lv, lf, mat_ref=leaf_m)


def detailed_window(prefix, x, y, z, w, h, along, side, glass_m, frame_m,
                    sill_m=None, lintel_m=None, muntins="cross"):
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

    if along == "X":
        wall_quad(f"{prefix}_glass", x, y + side * 0.020, z, w, h, "X", side, glass_m)
    else:
        wall_quad(f"{prefix}_glass", x + side * 0.020, y, z, w, h, "Y", side, glass_m)

    fv, ff = [], []
    for sgn in (-1.0, 1.0):
        add_bar(fv, ff, sgn * (w * 0.5 + jamb * 0.5), 0.030, 0.0, jamb, 0.06, h)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)

    def add_muntin(tag, along_off, z_off, mw, mh):
        if along == "X":
            wall_quad(f"{prefix}_{tag}", x + along_off, y + side * 0.027, z + z_off, mw, mh, "X", side, frame_m)
        else:
            wall_quad(f"{prefix}_{tag}", x + side * 0.027, y + along_off, z + z_off, mw, mh, "Y", side, frame_m)

    if muntins == "cross":
        add_muntin("mv", 0.0, 0.0, 0.042, h - 0.01)
        add_muntin("mh", 0.0, 0.0, w - 0.01, 0.042)
    elif muntins == "v":
        add_muntin("mv", 0.0, 0.0, 0.042, h - 0.01)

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


def sloped_awning(prefix, x, y_wall, z_top, w, proj, drop,
                  fabric_m, stripe_m, frame_m, brackets=4):
    y0, y1 = y_wall, y_wall + proj
    z0, z1 = z_top, z_top - drop
    t = 0.08
    pts = [
        (y0, z0),
        (y1, z1),
        (y1, z1 - 0.24),
        (y1 - 0.07, z1 - 0.24),
        (y1 - 0.07, z1 - t),
        (y0, z0 - t),
    ]
    profile_x(f"{prefix}_body", pts, w, x_center=x, mat_ref=fabric_m)
    box(f"{prefix}_valance", (w + 0.02, 0.03, 0.10),
        (x, y1 + 0.015, z1 - 0.13), stripe_m)
    box(f"{prefix}_bar", (w + 0.06, 0.07, 0.08), (x, y0 + 0.035, z0 - 0.02), frame_m)
    if brackets > 0:
        for i in range(brackets):
            bx = x - w * 0.44 + (w * 0.88) * i / max(1, brackets - 1)
            rbox(f"{prefix}_brace_{i}", (0.055, proj * 0.82, 0.055),
                 (bx, y0 + proj * 0.38, z1 - 0.22),
                 frame_m, rot=(math.radians(24.0), 0.0, 0.0))


def striped_awning(prefix, x, y_wall, z_top, w, proj, drop,
                   mats_seq, frame_m, num_stripes=9, brackets=4):
    """Toldo inclinado com faixas alternadas de cor (sem z-fighting)."""
    y0, y1 = y_wall, y_wall + proj
    z0, z1 = z_top, z_top - drop
    t = 0.08
    pts = [
        (y0, z0),
        (y1, z1),
        (y1, z1 - 0.25),
        (y1 - 0.07, z1 - 0.25),
        (y1 - 0.07, z1 - t),
        (y0, z0 - t),
    ]
    sw = w / float(num_stripes)
    for i in range(num_stripes):
        sx = x - w * 0.5 + sw * (i + 0.5)
        profile_x(f"{prefix}_s{i}", pts, sw, x_center=sx, mat_ref=mats_seq[i % len(mats_seq)])
    box(f"{prefix}_bar", (w + 0.06, 0.07, 0.08), (x, y0 + 0.035, z0 - 0.02), frame_m)
    # Trim inferior discreto na aba
    box(f"{prefix}_hem", (w + 0.04, 0.04, 0.04), (x, y1 - 0.035, z1 - 0.25), frame_m)
    for i in range(brackets):
        bx = x - w * 0.44 + (w * 0.88) * i / max(1, brackets - 1)
        rbox(f"{prefix}_brace_{i}", (0.055, proj * 0.82, 0.055),
             (bx, y0 + proj * 0.38, z1 - 0.22),
             frame_m, rot=(math.radians(24.0), 0.0, 0.0))


def cctv_camera(prefix, x, y, z, mount_m, body_m, lens_m, rot_z=0.0):
    box(f"{prefix}_plate", (0.14, 0.05, 0.18), (x, y, z), mount_m)
    rbox(f"{prefix}_arm", (0.05, 0.24, 0.05), (x, y + 0.12, z - 0.02),
         mount_m, rot=(-math.radians(12.0), 0.0, rot_z))
    rbox(f"{prefix}_body", (0.15, 0.30, 0.14), (x, y + 0.26, z - 0.08),
         body_m, rot=(-math.radians(22.0), 0.0, rot_z))
    rbox(f"{prefix}_lens", (0.11, 0.06, 0.10), (x, y + 0.40, z - 0.14),
         lens_m, rot=(-math.radians(22.0), 0.0, rot_z))


def wall_sconce(prefix, x, y, z, side, mount_m, glow_m, along="X"):
    if along == "X":
        box(f"{prefix}_plate", (0.12, 0.06, 0.22), (x, y + side * 0.03, z), mount_m)
        box(f"{prefix}_cap", (0.16, 0.14, 0.06), (x, y + side * 0.08, z + 0.10), mount_m)
        box(f"{prefix}_glow", (0.10, 0.10, 0.16), (x, y + side * 0.08, z - 0.01), glow_m)
    else:
        box(f"{prefix}_plate", (0.06, 0.12, 0.22), (x + side * 0.03, y, z), mount_m)
        box(f"{prefix}_cap", (0.14, 0.16, 0.06), (x + side * 0.08, y, z + 0.10), mount_m)
        box(f"{prefix}_glow", (0.10, 0.10, 0.16), (x + side * 0.08, y, z - 0.01), glow_m)


def interior_shelf(prefix, x, y, z_base, w, d, h, frame_m, shelf_m,
                   stock_m1=None, stock_m2=None, stock_m3=None, levels=3, along="X"):
    """Estante interior/gôndola parametrizada com orientação X ou Y."""
    def pt(u, v, z):
        return (x + u, y + v, z) if along == "X" else (x + v, y + u, z)

    def sz(su, sv, sh):
        return (su, sv, sh) if along == "X" else (sv, su, sh)

    fv, ff = [], []
    for su in (-1.0, 1.0):
        for sv in (-1.0, 1.0):
            p = pt(su * (w * 0.5 - 0.03), sv * (d * 0.5 - 0.03), z_base + h * 0.5)
            _append_box(fv, ff, p[0], p[1], p[2], *sz(0.055, 0.055, h), skip_face="-Z")
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)

    sv, sf = [], []
    if levels == 2:
        zs = (0.12, h - 0.03)
    elif levels == 3:
        zs = (0.12, h * 0.52, h - 0.03)
    else:
        zs = (0.12, h * 0.36, h * 0.66, h - 0.03)
    for lz in zs:
        p = pt(0.0, 0.0, z_base + lz)
        _append_box(sv, sf, p[0], p[1], p[2], *sz(w - 0.04, d - 0.04, 0.05), skip_face="-Z")
    make_mesh(f"{prefix}_boards", sv, sf, mat_ref=shelf_m)

    stock_mats = [m for m in (stock_m1, stock_m2, stock_m3) if m is not None]
    if stock_mats:
        buckets = [([], []) for _ in stock_mats]
        for li, lz in enumerate(zs[1:] if len(zs) > 1 else zs):
            slots = max(2, int(round(w / 0.68)))
            step_u = (w - 0.24) / float(slots)
            for si in range(slots):
                if (li + si) % 5 == 4:
                    continue  # pequeno espaço gasto/saqueado
                mi = (li * 2 + si) % len(stock_mats)
                u = -w * 0.5 + 0.12 + step_u * (si + 0.5)
                bh = 0.20 + 0.06 * ((li + si) % 2)
                bw = step_u * 0.72
                bd = d * (0.64 if si % 2 == 0 else 0.72)
                p = pt(u, 0.0, z_base + lz + 0.025 + bh * 0.5)
                _append_box(buckets[mi][0], buckets[mi][1], p[0], p[1], p[2],
                            *sz(bw, bd, bh), skip_face="-Z")
        for mi, (bv, bf) in enumerate(buckets):
            if bv:
                make_mesh(f"{prefix}_stock_{mi}", bv, bf, mat_ref=stock_mats[mi])


def tile_floor(prefix, w, d, z_top, thick, mat_a, mat_b, nx, ny):
    """Pavimento em grelha/xadrez com 2 materiais (apenas face superior, zero z-fighting)."""
    va, fa = [], []
    vb, fb = [], []
    tw = w / float(nx)
    td = d / float(ny)
    for ix in range(nx):
        x0 = -w * 0.5 + tw * ix
        x1 = x0 + tw
        for iy in range(ny):
            y0 = -d * 0.5 + td * iy
            y1 = y0 + td
            target_v, target_f = (va, fa) if (ix + iy) % 2 == 0 else (vb, fb)
            b = len(target_v)
            target_v.extend([(x0, y0, z_top), (x1, y0, z_top), (x1, y1, z_top), (x0, y1, z_top)])
            target_f.append((b, b + 1, b + 2, b + 3))
    make_mesh(f"{prefix}_a", va, fa, mat_ref=mat_a)
    make_mesh(f"{prefix}_b", vb, fb, mat_ref=mat_b)


def stair_flight(prefix, x, y, z, run, rise, width, steps, tread_m, rail_m, along_y=False):
    """Lanço exterior de escadas com degraus, longarinas laterais e corrimão."""
    def pt(u, v, h):
        return (x - v, y + u, z + h) if along_y else (x + u, y + v, z + h)

    v, f = [], []
    dx, dz = run / float(steps), rise / float(steps)
    for i in range(steps):
        p = pt(dx * (i + 0.5), 0.0, dz * (i + 1) - 0.04)
        sx = width if along_y else abs(dx) + 0.02
        sy = abs(dx) + 0.02 if along_y else width
        _append_box(v, f, p[0], p[1], p[2], sx, sy, 0.08)
    make_mesh(f"{prefix}_steps", v, f, mat_ref=tread_m)

    # Corta qualquer canto inferior de longarina que passe abaixo de z=0 (garante minY = 0.0000)
    pv, pf = [], []
    length = math.hypot(run, rise)
    pitch = -math.atan2(rise, run)
    rz = math.pi * 0.5 if along_y else 0.0
    step_p = max(2, steps // 2)
    post_idx = sorted(set([0, step_p, steps]))
    for sgn in (-1.0, 1.0):
        ry = sgn * (width * 0.5 - 0.04)
        for i in post_idx:
            p = pt(dx * i, ry, dz * i + 0.48)
            _append_box(pv, pf, p[0], p[1], p[2], 0.05, 0.05, 0.96, skip_face="-Z")
        st_obj = rbox(f"{prefix}_stringer_{sgn:+.0f}", (length * 0.94, 0.06, 0.14),
                      pt(run * 0.5, ry, rise * 0.5 + 0.08), rail_m, rot=(0.0, pitch, rz))
        for vtx in st_obj.data.vertices:
            wco = st_obj.matrix_world @ vtx.co
            if wco.z < z:
                vtx.co = st_obj.matrix_world.inverted() @ Vector((wco.x, wco.y, z))
        rbox(f"{prefix}_rail_{sgn:+.0f}", (length, 0.055, 0.055),
             pt(run * 0.5, ry, rise * 0.5 + 0.96), rail_m, rot=(0.0, pitch, rz))
    make_mesh(f"{prefix}_posts", pv, pf, mat_ref=rail_m)


def exterior_landing(prefix, x, y, z, w, d, deck_m, rail_m, open_sides=()):
    """Patamar metálico com colunas até ao chão e guarda-corpos."""
    box(f"{prefix}_deck", (w, d, 0.12), (x, y, z - 0.06), deck_m)
    pv, pf = [], []
    hx, hy = w * 0.5 - 0.04, d * 0.5 - 0.04
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _append_box(pv, pf, x + sx * hx, y + sy * hy, (z - 0.12) * 0.5,
                        0.08, 0.08, z - 0.12, skip_face="-Z")
            _append_box(pv, pf, x + sx * hx, y + sy * hy, z + 0.48,
                        0.065, 0.065, 0.96, skip_face="-Z")
    if "+Y" not in open_sides:
        for hz in (0.48, 0.96):
            _append_box(pv, pf, x, y + hy, z + hz, w, 0.055, 0.055)
    if "-Y" not in open_sides:
        for hz in (0.48, 0.96):
            _append_box(pv, pf, x, y - hy, z + hz, w, 0.055, 0.055)
    if "+X" not in open_sides:
        for hz in (0.48, 0.96):
            _append_box(pv, pf, x + hx, y, z + hz, 0.055, d, 0.055)
    if "-X" not in open_sides:
        for hz in (0.48, 0.96):
            _append_box(pv, pf, x - hx, y, z + hz, 0.055, d, 0.055)
    make_mesh(f"{prefix}_guard", pv, pf, mat_ref=rail_m)


def _wall_side_with_opening(name, x_center, width_y, thick_x, height, base_z,
                            mat_ref, door_y=0.0, door_w=2.4, door_h=2.7):
    """Parede lateral (paralela ao eixo Y) com vão de portão/porta."""
    y_min, y_max = -width_y * 0.5, width_y * 0.5
    o_min, o_max = door_y - door_w * 0.5, door_y + door_w * 0.5
    l1 = o_min - y_min
    l2 = y_max - o_max
    if l1 > 0.02:
        box(f"{name}_seg_b", (thick_x, l1, height),
            (x_center, y_min + l1 * 0.5, base_z + height * 0.5), mat_ref)
    if l2 > 0.02:
        box(f"{name}_seg_f", (thick_x, l2, height),
            (x_center, o_max + l2 * 0.5, base_z + height * 0.5), mat_ref)
    if height - door_h > 0.02:
        box(f"{name}_lintel", (thick_x, door_w, height - door_h),
            (x_center, door_y, base_z + door_h + (height - door_h) * 0.5), mat_ref)


# ---------------------------------------------------------------------------
# 1. CONVENIENCE STORE (~10.4 x 9.2 x 4.8 m) — Loja de Conveniência 24h (T1)
# ---------------------------------------------------------------------------
def convenience_store():
    reset_scene()
    wall = local_mat("conv_wall", "a8a49a", rough=0.90)
    conc_d = mat("concrete_dark", "concrete_dark")
    conc = mat("concrete", "concrete")
    roof_m = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.22)
    glass_lit = local_mat("conv_glass_lit", "4e6362", rough=0.22)
    metal = mat("metal_dark", "metal_dark", rough=0.48, metal=0.58)
    metal_l = mat("metal", "metal", rough=0.50, metal=0.55)
    chrome = mat("chrome", "chrome_worn", rough=0.35, metal=0.82)
    green_f = local_mat("conv_green", "2f5a44", rough=0.86)
    beige_f = local_mat("conv_beige", "c4bba3", rough=0.86)
    rust_f = local_mat("conv_red", "8f3f33", rough=0.86)
    ice_blue = local_mat("conv_ice", "5c7d92", rough=0.42)
    tile_a = local_mat("conv_tile_a", "a9a79d", rough=0.78)
    tile_b = local_mat("conv_tile_b", "8f8e86", rough=0.80)
    amber = mat("amber", "amber", rough=0.35)
    wood_d = mat("wood_dark", "wood_dark")
    crate_m = local_mat("conv_crate", "4a5b69", rough=0.78)
    sign_glow = local_mat("conv_sign_bg", "cdc7b2", rough=0.65, emission=0.14)

    W, D, H = 9.8, 7.8, 3.30
    base_z = 0.22
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Soco/passeio e pavimento claro em grelha (opaco no cutaway)
    box("interior_slab", (10.28, 8.28, base_z), (0.0, 0.0, base_z * 0.5), conc_d)
    box("interior_floor_base", (W - 0.34, D - 0.34, 0.036), (0.0, 0.0, base_z + 0.018), tile_b)
    tile_floor("interior_floor", W - 0.34, D - 0.34, base_z + 0.04, 0.04, tile_a, tile_b, 8, 6)
    # Tapete escuro à entrada
    box("interior_entry_mat", (2.10, 0.90, 0.014), (0.0, hd - 0.85, base_z + 0.047), metal)
    # Degrau frontal largo para acesso ao soco
    box("stair_ext_entry_step", (2.80, 0.34, 0.11), (0.0, hd + 0.28, 0.055), conc)

    # Paredes exteriores (vão de porta dupla central x=0 com 2.24 m de largura)
    wall_front("wall_ext_front", W, 0.30, H, base_z, wall, hd - 0.15, 2.24, 2.52, 0.0)
    box("wall_ext_back", (W, 0.30, H), (0.0, -(hd - 0.15), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.30, D - 0.60, H), (-(hw - 0.15), 0.0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.30, D - 0.60, H), (hw - 0.15, 0.0, base_z + H * 0.5), wall)

    # Pilastras de canto + embasamento escuro sob montras + 3 faixas desbotadas horizontais
    pv, pf = [], []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _append_box(pv, pf, sx * (hw - 0.03), sy * (hd - 0.03), base_z + H * 0.5,
                        0.28, 0.28, H, skip_face="-Z")
        _append_box(pv, pf, sx * 3.05, hd + 0.025, base_z + 0.31, 3.60, 0.07, 0.62, skip_face="-Y")
    _append_box(pv, pf, 0.0, -(hd + 0.02), base_z + 0.24, W + 0.06, 0.06, 0.48, skip_face="+Y")
    for sx in (-1.0, 1.0):
        _append_box(pv, pf, sx * (hw + 0.02), 0.0, base_z + 0.24, 0.06, D + 0.06, 0.48,
                    skip_face="-X" if sx > 0 else "+X")
    make_mesh("wall_ext_dado_pilasters", pv, pf, mat_ref=conc_d)

    # Friso tri-cor desbotado ao longo da fachada superior e laterais (verde / bege / vermelho-ferrugem)
    for tag, bm, zb in (("g", green_f, 3.16), ("b", beige_f, 3.02), ("r", rust_f, 2.88)):
        fv, ff = [], []
        _append_box(fv, ff, 0.0, hd + 0.032, base_z + zb, W + 0.12, 0.06, 0.13, skip_face="-Y")
        _append_box(fv, ff, 0.0, -(hd + 0.032), base_z + zb, W + 0.12, 0.06, 0.13, skip_face="+Y")
        _append_box(fv, ff, -(hw + 0.032), 0.0, base_z + zb, 0.06, D + 0.12, 0.13, skip_face="+X")
        _append_box(fv, ff, hw + 0.032, 0.0, base_z + zb, 0.06, D + 0.12, 0.13, skip_face="-X")
        make_mesh(f"wall_ext_stripe_{tag}", fv, ff, mat_ref=bm)

    # Porta dupla envidraçada central (x=0) e montras largas com mullions
    double_glass_door("wall_ext_door", 0.0, hd, base_z, 2.20, 2.50, +1.0,
                      glass_lit, metal, chrome, kick_h=0.34, transom_h=0.36)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        storefront_bay(f"wall_ext_storefront_{tag}", sx * 3.10, hd, base_z + 1.62,
                       2.92, 1.88, +1.0, glass, metal, mullions=2, transom_h=0.36)
    # Cartazes de promoção gastos no interior dos vidros das montras
    wall_quad("wall_ext_poster_l1", -3.55, hd + 0.028, base_z + 1.82, 0.56, 0.72, "X", +1.0, rust_f)
    wall_quad("wall_ext_poster_l2", -2.55, hd + 0.028, base_z + 1.56, 0.48, 0.62, "X", +1.0, beige_f)
    wall_quad("wall_ext_poster_r1", 2.58, hd + 0.028, base_z + 1.82, 0.56, 0.72, "X", +1.0, green_f)
    wall_quad("wall_ext_poster_r2", 3.60, hd + 0.028, base_z + 1.48, 0.52, 0.54, "X", +1.0, amber)

    # Toldo inclinado com 3 faixas alternadas desbotadas (verde / bege / vermelho-ferrugem)
    striped_awning("wall_ext_awning", 0.0, hd, base_z + 2.82, 9.20, 0.96, 0.32,
                   (green_f, beige_f, rust_f), metal, num_stripes=9, brackets=4)

    # Apliques de parede fora do toldo nos pilares frontais + câmara CCTV abaixo do toldo
    wall_sconce("wall_ext_sconce_l", -4.74, hd, base_z + 2.08, +1.0, metal, amber)
    wall_sconce("wall_ext_sconce_r", 4.74, hd, base_z + 2.08, +1.0, metal, amber)
    cctv_camera("wall_ext_cctv", 4.65, hd + 0.04, base_z + 2.38, metal, conc, metal_l, rot_z=math.radians(24.0))

    # Máquina de gelo encostada à parede lateral direita (+X) + caixotes de garrafas
    ix, iy = hw + 0.28, 1.35
    box("wall_ext_ice_body", (0.56, 1.28, 1.48), (ix, iy, base_z + 0.74), beige_f)
    box("wall_ext_ice_trim", (0.58, 1.30, 0.14), (ix, iy, base_z + 1.44), ice_blue)
    rbox("wall_ext_ice_lid", (0.48, 1.20, 0.08), (ix + 0.05, iy, base_z + 1.22),
         ice_blue, rot=(0.0, math.radians(16.0), 0.0))
    box("wall_ext_ice_vent", (0.05, 0.72, 0.42), (ix + 0.28, iy, base_z + 0.40), metal)
    # 2 caixotes empilhados junto à máquina de gelo
    box("wall_ext_crate_a", (0.48, 0.62, 0.34), (hw + 0.28, 0.18, base_z + 0.17), crate_m)
    box("wall_ext_crate_b", (0.46, 0.58, 0.32), (hw + 0.28, 0.16, base_z + 0.50), rust_f)

    # Janelas altas laterais + porta de serviço traseira com pala + quadro elétrico
    detailed_window("wall_ext_win_l", -hw, -1.55, base_z + 2.25, 1.65, 0.68, "Y", -1.0,
                    glass, metal, sill_m=conc_d, lintel_m=conc_d, muntins="v")
    detailed_window("wall_ext_win_r", hw, -1.85, base_z + 2.25, 1.65, 0.68, "Y", +1.0,
                    glass, metal, sill_m=conc_d, lintel_m=conc_d, muntins="v")
    framed_door("wall_ext_back_door", -2.40, -hd, base_z, 1.12, 2.12, -1.0, metal_l, metal, chrome)
    rbox("wall_ext_back_canopy", (1.60, 0.50, 0.07), (-2.40, -(hd + 0.25), base_z + 2.34),
         metal, rot=(math.radians(14.0), 0.0, 0.0))
    box("wall_ext_elec_box", (0.50, 0.16, 0.68), (2.75, -(hd + 0.08), base_z + 1.48), metal_l)

    # Cobertura plana com platibanda (tudo roof_*)
    par_z, cop_top = parapet_roof(
        "roof_conv", 10.14, 8.14, top_z, slab_t=0.22, par_h=0.40, par_t=0.22,
        roof_m=roof_m, par_m=wall, cop_m=metal,
    )

    # Letreiro retangular luminoso no topo frontal (roof_conv_sign*) com 3 faixas e "24H"
    sy = hd + 0.14
    sz = par_z + 0.54
    box("roof_conv_sign_frame", (5.80, 0.26, 0.98), (0.0, sy, sz), metal)
    box("roof_conv_sign_board", (5.56, 0.30, 0.80), (0.0, sy + 0.01, sz), sign_glow)
    wall_quad("roof_conv_sign_st_g", -0.68, sy + 0.168, sz + 0.20, 3.85, 0.15, "X", +1.0, green_f)
    wall_quad("roof_conv_sign_st_b", -0.68, sy + 0.168, sz + 0.02, 3.85, 0.13, "X", +1.0, beige_f)
    wall_quad("roof_conv_sign_st_r", -0.68, sy + 0.168, sz - 0.16, 3.85, 0.15, "X", +1.0, rust_f)
    # Emblema "24" em bloco à direita do letreiro
    box("roof_conv_sign_badge", (1.12, 0.06, 0.62), (1.96, sy + 0.17, sz), green_f)
    wall_quad("roof_conv_sign_badge_in", 1.96, sy + 0.205, sz, 0.96, 0.46, "X", +1.0, rust_f)
    wall_quad("roof_conv_sign_bar1", 1.72, sy + 0.212, sz, 0.18, 0.30, "X", +1.0, beige_f)
    wall_quad("roof_conv_sign_bar2", 2.02, sy + 0.212, sz + 0.08, 0.20, 0.14, "X", +1.0, beige_f)
    wall_quad("roof_conv_sign_bar3", 2.22, sy + 0.212, sz - 0.04, 0.12, 0.28, "X", +1.0, beige_f)
    for lx in (-2.1, 0.0, 2.1):
        box(f"roof_conv_lamp_arm_{lx:.1f}", (0.06, 0.34, 0.06), (lx, sy + 0.18, sz + 0.54), metal)
        box(f"roof_conv_lamp_head_{lx:.1f}", (0.20, 0.16, 0.09), (lx, sy + 0.32, sz + 0.49), metal)
        box(f"roof_conv_lamp_glow_{lx:.1f}", (0.16, 0.12, 0.04), (lx, sy + 0.32, sz + 0.44), amber)

    # Unidades de telhado (AC, exaustor, alçapão)
    rooftop_hvac("roof_conv_ac", 2.45, -1.65, par_z, 1.56, 1.12, 0.68,
                 metal_l, metal, duct_dir=(-1.0, 0.0), duct_len=1.25)
    roof_exhaust_vent("roof_conv_vent", -2.95, -1.95, par_z, 0.26, 0.48, metal_l, metal)
    box("roof_conv_hatch", (0.96, 0.96, 0.22), (-0.85, -2.55, par_z + 0.11), metal)

    # Interior (interior_*): balcão de caixa frontal-esquerdo, 2 gôndolas paralelas e arca frigorífica traseira
    fz = base_z + 0.04
    # Balcão em L no canto frontal esquerdo (deixa corredor central x=0 com > 2.6 m!)
    box("interior_counter_main", (2.35, 0.70, 0.94), (-3.15, 1.75, fz + 0.47), wood_d)
    box("interior_counter_top", (2.45, 0.80, 0.07), (-3.15, 1.75, fz + 0.975), beige_f)
    box("interior_counter_ret", (0.68, 1.15, 0.94), (-3.98, 2.55, fz + 0.47), wood_d)
    box("interior_counter_reg", (0.44, 0.38, 0.28), (-2.65, 1.75, fz + 1.15), metal)
    box("interior_counter_screen", (0.28, 0.06, 0.22), (-2.65, 1.62, fz + 1.32), glass_lit)
    # Pequeno expositor de snacks encostado à frente do balcão
    box("interior_counter_rack", (1.20, 0.24, 0.62), (-3.35, 2.22, fz + 0.31), rust_f)
    # Prateleira traseira de tabaco atrás do balcão
    interior_shelf("interior_behind_counter", -4.22, -0.35, fz, 1.95, 0.46, 1.75,
                   metal, metal_l, stock_m1=rust_f, stock_m2=beige_f, stock_m3=green_f,
                   levels=3, along="Y")

    # 2 gôndolas baixas paralelas orientadas em Y (corredor entre elas = 1.46 m!)
    interior_shelf("interior_gondola_a", 1.10, 0.20, fz, 2.65, 0.54, 1.38,
                   metal, beige_f, stock_m1=green_f, stock_m2=rust_f, stock_m3=amber,
                   levels=3, along="Y")
    interior_shelf("interior_gondola_b", 3.10, 0.20, fz, 2.65, 0.54, 1.38,
                   metal, beige_f, stock_m1=crate_m, stock_m2=beige_f, stock_m3=rust_f,
                   levels=3, along="Y")

    # Arca frigorífica de bebidas encostada à parede traseira
    cx, cy = 0.0, -(hd - 0.56)
    box("interior_cooler_body", (6.20, 0.78, 2.02), (cx, cy, fz + 1.01), beige_f)
    box("interior_cooler_trim", (6.24, 0.80, 0.18), (cx, cy, fz + 2.00), ice_blue)
    fv, ff = [], []
    gv, gf = [], []
    for i in range(4):
        dx = -2.25 + i * 1.50
        _append_box(fv, ff, dx, cy + 0.405, fz + 1.00, 1.36, 0.05, 1.66, skip_face="-Y")
        _append_box(gv, gf, dx, cy + 0.425, fz + 1.00, 1.18, 0.03, 1.48, skip_face="-Y")
    make_mesh("interior_cooler_frames", fv, ff, mat_ref=metal)
    make_mesh("interior_cooler_doors", gv, gf, mat_ref=glass_lit)

    export_glb("convenience_store")


# ---------------------------------------------------------------------------
# 2. HARDWARE STORE (~12.4 x 10.2 x 5.4 m) — Ferragens & Equipamentos (T1/T2)
# ---------------------------------------------------------------------------
def hardware_store():
    reset_scene()
    wall = local_mat("hw_wall", "6e7276", rough=0.84, metal=0.22)
    rib_m = local_mat("hw_rib", "595d62", rough=0.80, metal=0.32)
    conc_d = mat("concrete_dark", "concrete_dark")
    conc = mat("concrete", "concrete")
    roof_m = local_mat("hw_roof", "4d5156", rough=0.78, metal=0.35)
    orange = local_mat("hw_orange", "a85226", rough=0.76)
    orange_d = local_mat("hw_orange_dark", "7d3b1b", rough=0.82)
    glass = mat("glass", "glass", rough=0.24)
    metal = mat("metal_dark", "metal_dark", rough=0.45, metal=0.65)
    metal_l = mat("metal", "metal", rough=0.48, metal=0.60)
    chrome = mat("chrome", "chrome_worn", rough=0.34, metal=0.85)
    wood = mat("wood", "wood")
    wood_l = mat("wood_light", "wood_light")
    wood_d = mat("wood_dark", "wood_dark")
    amber = mat("amber", "amber", rough=0.35)
    yellow = mat("yellow_faded", "yellow_faded")

    W, D, H = 11.2, 9.2, 3.55
    base_z = 0.24
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Soco + piso betão industrial + faixas amarelas de zona de carga
    box("interior_slab", (11.66, 9.66, base_z), (0.0, 0.0, base_z * 0.5), conc_d)
    box("interior_floor", (W - 0.36, D - 0.36, 0.04), (0.0, 0.0, base_z + 0.02), conc)
    # Faixas de segurança junto ao portão lateral de carga (-X)
    box("interior_hazard_a", (0.14, 3.40, 0.012), (-hw + 1.10, -0.70, base_z + 0.046), yellow)
    box("interior_hazard_b", (0.90, 0.14, 0.012), (-hw + 0.65, 1.00, base_z + 0.046), yellow)
    box("interior_hazard_c", (0.90, 0.14, 0.012), (-hw + 0.65, -2.40, base_z + 0.046), yellow)

    # Paredes exteriores (vão frontal x=0 com 2.26 m; vão lateral -X de carga com 2.60 m)
    wall_front("wall_ext_front", W, 0.32, H, base_z, wall, hd - 0.16, 2.26, 2.58, 0.0)
    box("wall_ext_back", (W, 0.32, H), (0.0, -(hd - 0.16), base_z + H * 0.5), wall)
    _wall_side_with_opening("wall_ext_l", -(hw - 0.16), D - 0.64, 0.32, H, base_z,
                            wall, door_y=-0.70, door_w=2.60, door_h=2.76)
    box("wall_ext_r", (0.32, D - 0.64, H), (hw - 0.16, 0.0, base_z + H * 0.5), wall)

    # Embasamento de betão + pilastras de canto
    dv, df = [], []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _append_box(dv, df, sx * (hw - 0.03), sy * (hd - 0.03), base_z + H * 0.5,
                        0.34, 0.34, H, skip_face="-Z")
        _append_box(dv, df, sx * (hw + 0.025), 0.0, base_z + 0.36, 0.07, D + 0.04, 0.72,
                    skip_face="-X" if sx > 0 else "+X")
    _append_box(dv, df, 0.0, -(hd + 0.025), base_z + 0.36, W + 0.04, 0.07, 0.72, skip_face="+Y")
    for sx in (-1.0, 1.0):
        _append_box(dv, df, sx * 3.35, hd + 0.025, base_z + 0.36, 4.30, 0.07, 0.72, skip_face="-Y")
    make_mesh("wall_ext_dado_pilasters", dv, df, mat_ref=conc_d)

    # Nervuras verticais de chapa canelada nas fachadas (+X, -Y e topo frontal)
    rv, rf = [], []
    for y in (-3.6, -2.7, -1.8, -0.9, 0.0, 0.9, 1.8, 2.7, 3.6):
        _append_box(rv, rf, hw + 0.035, y, base_z + 2.08, 0.06, 0.12, 2.52, skip_face="-X")
    for x in (-4.4, -3.3, -2.2, -1.1, 0.0, 1.1, 2.2, 3.3, 4.4):
        _append_box(rv, rf, x, -(hd + 0.035), base_z + 2.08, 0.12, 0.06, 2.52, skip_face="+Y")
    for x in (-4.5, -3.6, -2.7, -1.8, 1.8, 2.7, 3.6, 4.5):
        _append_box(rv, rf, x, hd + 0.028, base_z + 3.24, 0.10, 0.05, 0.56, skip_face="-Y")
    make_mesh("wall_ext_corrugation", rv, rf, mat_ref=rib_m)

    # Faixa horizontal laranja-ferrugem desbotada em toda a volta
    ov, of = [], []
    _append_box(ov, of, 0.0, hd + 0.042, base_z + 2.86, W + 0.14, 0.08, 0.40, skip_face="-Y")
    _append_box(ov, of, 0.0, -(hd + 0.042), base_z + 2.86, W + 0.14, 0.08, 0.40, skip_face="+Y")
    _append_box(ov, of, -(hw + 0.042), 0.0, base_z + 2.86, 0.08, D + 0.14, 0.40, skip_face="+X")
    _append_box(ov, of, hw + 0.042, 0.0, base_z + 2.86, 0.08, D + 0.14, 0.40, skip_face="-X")
    make_mesh("wall_ext_orange_band", ov, of, mat_ref=orange)

    # Porta principal dupla metálica em +Y (x=0)
    framed_door("wall_ext_door", 0.0, hd, base_z, 2.20, 2.52, +1.0,
                orange_d, metal, chrome, bars=0, double_split=True)
    # Visores estreitos nas 2 folhas
    for sgn in (-1.0, 1.0):
        wall_quad(f"wall_ext_door_lite_{sgn:+.0f}", sgn * 0.52, hd + 0.06, base_z + 1.66,
                  0.42, 0.64, "X", +1.0, glass)
    # Pala metálica industrial sobre entrada + foco
    rbox("wall_ext_front_canopy", (3.60, 0.64, 0.09), (0.0, hd + 0.30, base_z + 2.74),
         metal, rot=(math.radians(10.0), 0.0, 0.0))
    wall_sconce("wall_ext_sconce_l", -1.42, hd, base_z + 2.25, +1.0, metal, amber)
    wall_sconce("wall_ext_sconce_r", 1.42, hd, base_z + 2.25, +1.0, metal, amber)
    box("stair_ext_entry_step", (2.80, 0.34, 0.12), (0.0, hd + 0.28, 0.06), conc)

    # Montra gradeada à esquerda (x = -3.35)
    storefront_bay("wall_ext_storefront_l", -3.35, hd, base_z + 1.72, 2.96, 1.82, +1.0,
                   glass, metal, mullions=2, transom_h=0.34)
    gv, gf = [], []
    for i in range(6):
        bx = -3.35 - 1.25 + i * 0.50
        _append_box(gv, gf, bx, hd + 0.11, base_z + 1.72, 0.05, 0.05, 1.92, skip_face="-Y")
    for bz in (base_z + 1.24, base_z + 1.72, base_z + 2.20):
        _append_box(gv, gf, -3.35, hd + 0.115, bz, 3.06, 0.055, 0.055, skip_face="-Y")
    make_mesh("wall_ext_storefront_grille", gv, gf, mat_ref=metal)

    # Direita da fachada: janela alta horizontal gradeada + expositor de tubos
    detailed_window("wall_ext_win_r", 3.35, hd, base_z + 2.02, 2.40, 0.96, "X", +1.0,
                    glass, metal, sill_m=conc_d, lintel_m=conc_d, muntins="v")
    # Rack exterior baixo com tubos metálicos
    box("wall_ext_pipe_rack_l", (0.14, 0.42, 0.68), (2.45, hd + 0.22, base_z + 0.34), orange_d)
    box("wall_ext_pipe_rack_r", (0.14, 0.42, 0.68), (4.25, hd + 0.22, base_z + 0.34), orange_d)
    for k, (dy, dz) in enumerate(((0.14, 0.52), (0.30, 0.52), (0.22, 0.64))):
        cyl(f"wall_ext_pipe_{k}", 0.055, 2.15, (3.35, hd + dy, base_z + dz),
            metal_l if k != 1 else orange, verts=6, rot=(0.0, math.pi * 0.5, 0.0))

    # Portão de carga metálico lateral (-X) + rampa/degraus exteriores (stair_ext_*)
    framed_door("wall_ext_cargo_gate", -hw, -0.70, base_z, 2.54, 2.70, -1.0,
                rib_m, metal, bars=3, along="Y")
    # Rampa/plataforma lateral de carga em -X (encostada ao soco em -5.83 sem z-fighting!)
    box("stair_ext_dock_plat", (0.72, 3.00, base_z), (-5.83 - 0.36, -0.70, base_z * 0.5), conc)
    # Rampa inclinada para carrinhos em -Y da plataforma
    ramp_pts = [(-3.70, 0.0), (-2.20, 0.0), (-2.20, base_z), (-3.70, 0.02)]
    profile_x("stair_ext_dock_ramp", ramp_pts, 0.70, x_center=-5.83 - 0.36, mat_ref=conc_d)
    # 2 degraus de acesso à plataforma pelo lado +Y
    box("stair_ext_dock_step1", (0.70, 0.32, 0.16), (-5.83 - 0.36, 0.96, 0.08), conc)
    box("stair_ext_dock_step2", (0.70, 0.32, 0.09), (-5.83 - 0.36, 1.28, 0.045), conc_d)
    # Guarda-corpos/pilaretes de proteção fora da rampa e degraus
    for by in (-3.92, 1.62):
        cyl(f"wall_ext_bollard_{by:.2f}", 0.13, 0.88, (-5.83 - 0.62, by, 0.44), orange, verts=8)
    # Pala do portão de carga
    rbox("wall_ext_cargo_canopy", (0.76, 3.10, 0.08), (-hw - 0.36, -0.70, base_z + 2.94),
         metal, rot=(0.0, math.radians(-14.0), 0.0))

    # Porta de serviço traseira + janela alta lateral direita
    framed_door("wall_ext_back_door", 2.95, -hd, base_z, 1.18, 2.18, -1.0, metal_l, metal, chrome)
    detailed_window("wall_ext_win_side_r", hw, -1.40, base_z + 2.38, 2.40, 0.82, "Y", +1.0,
                    glass, metal, sill_m=conc_d, lintel_m=conc_d, muntins="v")

    # Telhado ligeiramente inclinado (mais alto à frente +Y) — tudo roof_hw_*
    rx = hw + 0.24
    rz_f = top_z + 0.48
    rz_b = top_z + 0.08
    # Fecho / empenas entre top_z das paredes e o telhado inclinado (sem vão preto!)
    box("roof_hw_apron_f", (W + 0.36, 0.24, rz_f - top_z + 0.06),
        (0.0, hd - 0.06, top_z + (rz_f - top_z) * 0.5 + 0.01), wall)
    box("roof_hw_apron_b", (W + 0.36, 0.24, rz_b - top_z + 0.06),
        (0.0, -(hd - 0.06), top_z + (rz_b - top_z) * 0.5 + 0.01), wall)
    apron_pts = [(-hd, top_z), (hd, top_z), (hd, rz_f + 0.04), (-hd, rz_b + 0.04)]
    for tag, sgn in (("l", -1.0), ("r", 1.0)):
        profile_x(f"roof_hw_apron_{tag}", apron_pts, 0.26, x_center=sgn * (hw - 0.06), mat_ref=wall)
    slope_pts = [(-hd - 0.24, rz_b), (hd + 0.24, rz_f), (hd + 0.24, rz_f + 0.22), (-hd - 0.24, rz_b + 0.22)]
    profile_x("roof_hw_slab", slope_pts, W + 0.48, x_center=0.0, mat_ref=roof_m)
    # Nervuras longitudinais metálicas na água inclinada
    pitch_r = math.atan2(rz_f - rz_b, D + 0.48)
    nv, nf = [], []
    for nx in (-4.8, -3.6, -2.4, -1.2, 0.0, 1.2, 2.4, 3.6, 4.8):
        rbox(f"roof_hw_rib_{nx:.1f}", (0.10, D + 0.44, 0.08),
             (nx, 0.0, (rz_f + rz_b) * 0.5 + 0.25), metal, rot=(pitch_r, 0.0, 0.0))
    # Platibanda frontal e laterais baixas
    box("roof_hw_parapet_f", (W + 0.48, 0.26, 0.52), (0.0, hd + 0.11, rz_f + 0.34), wall)
    box("roof_hw_coping_f", (W + 0.56, 0.34, 0.08), (0.0, hd + 0.11, rz_f + 0.64), orange)
    for tag, sgn in (("l", -1.0), ("r", 1.0)):
        par_pts = [(-hd - 0.24, rz_b + 0.20), (hd + 0.24, rz_f + 0.20),
                   (hd + 0.24, rz_f + 0.52), (-hd - 0.24, rz_b + 0.38)]
        profile_x(f"roof_hw_parapet_{tag}", par_pts, 0.24, x_center=sgn * (rx - 0.12), mat_ref=metal)

    # 2 extratores industriais e tubos no telhado
    roof_z_mid = (rz_f + rz_b) * 0.5 + 0.22
    roof_exhaust_vent("roof_hw_extr_l", -3.20, -1.40, roof_z_mid - 0.06, 0.42, 0.52, metal_l, metal)
    roof_exhaust_vent("roof_hw_extr_r", 3.10, -1.40, roof_z_mid - 0.06, 0.42, 0.52, metal_l, metal)
    box("roof_hw_pipe_run", (6.20, 0.24, 0.22), (0.0, -2.55, roof_z_mid - 0.04), metal_l)
    for px in (-2.6, 0.0, 2.6):
        box(f"roof_hw_pipe_sup_{px:.1f}", (0.14, 0.32, 0.16), (px, -2.55, roof_z_mid - 0.16), orange_d)
    rooftop_hvac("roof_hw_ac", 0.0, -0.35, roof_z_mid - 0.02, 1.60, 1.12, 0.66, conc, metal)

    # Letreiro superior grande com SILHUETA 3D DE CHAVE INGLESA (roof_hw_sign*)
    sy = hd + 0.18
    sz = rz_f + 0.62
    box("roof_hw_sign_frame", (6.20, 0.26, 1.08), (0.0, sy, sz), metal)
    box("roof_hw_sign_board", (5.92, 0.30, 0.90), (0.0, sy + 0.01, sz), conc_d)
    wall_quad("roof_hw_sign_band", 0.55, sy + 0.17, sz - 0.16, 4.10, 0.22, "X", +1.0, orange)
    wall_quad("roof_hw_sign_txt", 0.55, sy + 0.17, sz + 0.16, 3.60, 0.18, "X", +1.0, chrome)
    # Silhueta 3D de chave inglesa à esquerda do letreiro (inclinada a 25°, limpa)
    wx, wy, wz = -1.96, sy + 0.19, sz - 0.03
    ang_w = math.radians(24.0)
    ca, sa = math.cos(ang_w), math.sin(ang_w)
    rbox("roof_hw_wrench_shaft", (0.86, 0.09, 0.15), (wx, wy, wz), chrome, rot=(0.0, ang_w, 0.0))
    for tag, sgn, hr, hw_s in (("a", 1.0, 0.34, 0.28), ("b", -1.0, 0.30, 0.25)):
        hx, hz = wx + sgn * ca * 0.43, wz - sgn * sa * 0.43
        rbox(f"roof_hw_wrench_head_{tag}", (hw_s, 0.10, hr), (hx, wy, hz), chrome, rot=(0.0, ang_w, 0.0))
        rbox(f"roof_hw_wrench_gap_{tag}", (0.17, 0.125, 0.13),
             (hx + sgn * ca * 0.095, wy, hz - sgn * sa * 0.095), conc_d, rot=(0.0, ang_w, 0.0))
    for lx in (-2.2, 0.0, 2.2):
        box(f"roof_hw_lamp_arm_{lx:.1f}", (0.06, 0.36, 0.06), (lx, sy + 0.20, sz + 0.58), metal)
        box(f"roof_hw_lamp_glow_{lx:.1f}", (0.22, 0.14, 0.06), (lx, sy + 0.34, sz + 0.52), amber)

    # Interior (interior_*): balcão, 2 estantes altas de materiais e zona de pranchas de madeira
    fz = base_z + 0.04
    box("interior_counter_base", (3.20, 0.78, 0.96), (3.10, 2.05, fz + 0.48), wood_d)
    box("interior_counter_top", (3.30, 0.88, 0.08), (3.10, 2.05, fz + 1.00), orange)
    box("interior_counter_reg", (0.44, 0.36, 0.26), (2.25, 2.05, fz + 1.17), metal)

    # 2 estantes altas de ferramentas/materiais (pallet racks laranja/metal)
    interior_shelf("interior_rack_r", 4.60, -1.05, fz, 3.85, 0.82, 2.30,
                   orange, wood, stock_m1=metal_l, stock_m2=orange_d, stock_m3=wood_l,
                   levels=4, along="Y")
    interior_shelf("interior_rack_mid", -1.65, -0.95, fz, 3.10, 0.78, 2.15,
                   orange, wood, stock_m1=yellow, stock_m2=metal, stock_m3=wood_l,
                   levels=4, along="Y")

    # Zona de pranchas de madeira sobre cavaletes ao fundo
    lx, ly = 1.45, -3.55
    for dx in (-1.35, 0.0, 1.35):
        box(f"interior_horse_{dx:.2f}", (0.14, 0.88, 0.42), (lx + dx, ly, fz + 0.21), metal)
    box("interior_lumber_a", (3.90, 0.86, 0.24), (lx, ly, fz + 0.54), wood_l)
    box("interior_lumber_b", (3.60, 0.66, 0.20), (lx - 0.10, ly - 0.04, fz + 0.76), wood)
    box("interior_lumber_c", (3.20, 0.48, 0.16), (lx + 0.12, ly + 0.04, fz + 0.94), wood_l)
    # Caixa de ferramentas/palete junto ao portão de carga
    box("interior_pallet", (1.20, 1.00, 0.16), (-3.85, -3.45, fz + 0.08), wood_d)
    box("interior_pallet_box_a", (0.58, 0.62, 0.52), (-4.05, -3.45, fz + 0.42), orange_d)
    box("interior_pallet_box_b", (0.48, 0.54, 0.40), (-3.50, -3.40, fz + 0.36), metal_l)

    export_glb("hardware_store")


# ---------------------------------------------------------------------------
# 3. JEWELRY STORE (~10.6 x 9.4 x 5.2 m) — Joalharia (Tier 2)
# ---------------------------------------------------------------------------
def jewelry_store():
    reset_scene()
    marble = local_mat("jw_marble", "292c32", rough=0.46, metal=0.12)
    stone_l = local_mat("jw_stone_light", "7a756c", rough=0.72)
    gold = local_mat("jw_gold", "9e8344", rough=0.38, metal=0.72)
    burgundy = local_mat("jw_burgundy", "521e2b", rough=0.82)
    velvet = local_mat("jw_velvet", "242b3d", rough=0.90)
    diamond = local_mat("jw_diamond", "96c8dc", rough=0.14, metal=0.25, emission=0.20)
    glass = mat("glass", "glass", rough=0.16)
    glass_lit = local_mat("jw_glass_lit", "475d68", rough=0.16)
    roof_m = mat("roof_gray", "roof_gray")
    metal = mat("metal_dark", "metal_dark", rough=0.45, metal=0.65)
    metal_l = mat("metal", "metal", rough=0.48, metal=0.60)
    steel_vault = local_mat("jw_vault", "555b62", rough=0.38, metal=0.78)
    floor_a = local_mat("jw_floor_a", "a9a295", rough=0.52)
    floor_b = local_mat("jw_floor_b", "34363c", rough=0.48)
    amber = mat("amber", "amber", rough=0.32)

    W, D, H = 10.0, 8.2, 3.70
    base_z = 0.24
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Soco elegante em pedra escura + pavimento mármore xadrez (opaco no cutaway)
    box("interior_slab", (10.48, 8.60, base_z), (0.0, 0.0, base_z * 0.5), stone_l)
    box("interior_floor_base", (W - 0.36, D - 0.36, 0.036), (0.0, 0.0, base_z + 0.018), floor_b)
    tile_floor("interior_floor", W - 0.36, D - 0.36, base_z + 0.04, 0.04, floor_a, floor_b, 8, 6)
    box("stair_ext_entry_step", (2.60, 0.34, 0.12), (0.0, hd + 0.28, 0.06), stone_l)

    # Paredes em mármore escuro (vão central x=0 com 2.04 m)
    wall_front("wall_ext_front", W, 0.32, H, base_z, marble, hd - 0.16, 2.04, 2.58, 0.0)
    box("wall_ext_back", (W, 0.32, H), (0.0, -(hd - 0.16), base_z + H * 0.5), marble)
    box("wall_ext_l", (0.32, D - 0.64, H), (-(hw - 0.16), 0.0, base_z + H * 0.5), marble)
    box("wall_ext_r", (0.32, D - 0.64, H), (hw - 0.16, 0.0, base_z + H * 0.5), marble)

    # Pilastras verticais caneladas em pedra clara + bases/capitéis dourados
    pv, pf = [], []
    gv, gf = [], []
    for px in (-4.82, -1.48, 1.48, 4.82):
        _append_box(pv, pf, px, hd + 0.06, base_z + H * 0.5, 0.38, 0.16, H, skip_face="-Y")
        _append_box(gv, gf, px, hd + 0.08, base_z + 0.14, 0.44, 0.20, 0.28, skip_face="-Y")
        _append_box(gv, gf, px, hd + 0.08, base_z + H - 0.16, 0.46, 0.22, 0.18, skip_face="-Y")
    # Pilastras de canto traseiras + friso de pedra a toda a volta
    for sx in (-1.0, 1.0):
        _append_box(pv, pf, sx * (hw - 0.04), -(hd - 0.04), base_z + H * 0.5, 0.34, 0.34, H, skip_face="-Z")
        _append_box(pv, pf, sx * (hw + 0.03), 0.0, base_z + 0.32, 0.08, D + 0.08, 0.64,
                    skip_face="-X" if sx > 0 else "+X")
    _append_box(pv, pf, 0.0, -(hd + 0.03), base_z + 0.32, W + 0.08, 0.08, 0.64, skip_face="+Y")
    # Cornija/faixa dourada sob a platibanda (cantos fechados sem buraco!)
    _append_box(gv, gf, 0.0, hd + 0.06, base_z + 3.24, W + 0.24, 0.11, 0.12, skip_face="-Y")
    _append_box(gv, gf, 0.0, -(hd + 0.06), base_z + 3.24, W + 0.24, 0.11, 0.12, skip_face="+Y")
    _append_box(gv, gf, -(hw + 0.06), 0.0, base_z + 3.24, 0.11, D + 0.24, 0.12, skip_face="+X")
    _append_box(gv, gf, hw + 0.06, 0.0, base_z + 3.24, 0.11, D + 0.24, 0.12, skip_face="-X")
    make_mesh("wall_ext_pilasters", pv, pf, mat_ref=stone_l)
    make_mesh("wall_ext_gold_trim", gv, gf, mat_ref=gold)

    # Porta dupla envidraçada central (x=0) com moldura dourada
    double_glass_door("wall_ext_door", 0.0, hd, base_z, 1.98, 2.54, +1.0,
                      glass_lit, gold, gold, kick_h=0.38, transom_h=0.36)

    # Montras estreitas de joalharia com molduras douradas e grades ornamentais finas
    orn_v, orn_f = [], []
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        mx = sx * 3.15
        storefront_bay(f"wall_ext_storefront_{tag}", mx, hd, base_z + 1.66,
                       2.18, 1.94, +1.0, glass, gold, mullions=1, transom_h=0.0)
        # Base de pedra sob cada montra
        box(f"wall_ext_win_plinth_{tag}", (2.42, 0.14, 0.62), (mx, hd + 0.05, base_z + 0.31), stone_l)
        # Grades ornamentais finas (barras verticais + 2 barras horizontais + losangos centrais)
        for i in range(5):
            bx = mx - 0.88 + i * 0.44
            _append_box(orn_v, orn_f, bx, hd + 0.10, base_z + 1.66, 0.032, 0.032, 1.96, skip_face="-Y")
        for bz in (base_z + 1.04, base_z + 2.28):
            _append_box(orn_v, orn_f, mx, hd + 0.105, bz, 2.22, 0.035, 0.035, skip_face="-Y")
        for dx in (-0.44, 0.44):
            rbox(f"wall_ext_grille_dia_{tag}_{dx:+.2f}", (0.28, 0.04, 0.28),
                 (mx + dx, hd + 0.11, base_z + 1.66), gold, rot=(0.0, math.pi * 0.25, 0.0))
    make_mesh("wall_ext_orn_grille", orn_v, orn_f, mat_ref=metal)

    # Toldo bordô-escuro elegante sobre a porta dupla central
    sloped_awning("wall_ext_awning", 0.0, hd, base_z + 2.94, 3.24, 0.86, 0.32,
                  burgundy, gold, gold, brackets=2)
    # Lanternas clássicas douradas a flanquear a entrada + câmara CCTV discreta
    wall_sconce("wall_ext_sconce_l", -1.48, hd + 0.10, base_z + 2.22, +1.0, gold, amber)
    wall_sconce("wall_ext_sconce_r", 1.48, hd + 0.10, base_z + 2.22, +1.0, gold, amber)
    cctv_camera("wall_ext_cctv_r", 4.28, hd + 0.02, base_z + 3.00, metal, marble, glass_lit, rot_z=math.radians(24.0))

    # Janelas estreitas altas laterais (segurança) + porta blindada traseira
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        detailed_window(f"wall_ext_win_side_{tag}", sx * hw, -0.80, base_z + 2.35, 1.15, 0.90,
                        "Y", sx, glass, gold, sill_m=stone_l, lintel_m=stone_l, muntins="v")
    framed_door("wall_ext_back_door", 2.85, -hd, base_z, 1.10, 2.16, -1.0, metal, gold, gold, bars=1)
    box("wall_ext_back_light", (0.28, 0.12, 0.10), (2.85, -(hd + 0.06), base_z + 2.36), amber)

    # Cobertura com platibanda trabalhada (tudo roof_jewel_*)
    par_z, cop_top = parapet_roof(
        "roof_jewel", 10.36, 8.56, top_z, slab_t=0.24, par_h=0.46, par_t=0.24,
        roof_m=roof_m, par_m=marble, cop_m=stone_l,
    )
    # Cornija escalonada dourada sob o topo da platibanda (cantos fechados!)
    cv, cf = [], []
    cz = par_z + 0.34
    _append_box(cv, cf, 0.0, hd + 0.21, cz, 10.54, 0.10, 0.10, skip_face="-Y")
    _append_box(cv, cf, 0.0, -(hd + 0.21), cz, 10.54, 0.10, 0.10, skip_face="+Y")
    _append_box(cv, cf, -(hw + 0.21), 0.0, cz, 0.10, 8.74, 0.10, skip_face="+X")
    _append_box(cv, cf, hw + 0.21, 0.0, cz, 0.10, 8.74, 0.10, skip_face="-X")
    make_mesh("roof_jewel_cornice_gold", cv, cf, mat_ref=gold)

    # Letreiro superior emoldurado + EMBLEMA 3D DE DIAMANTE FACETADO (roof_jewel_sign*)
    sy = hd + 0.14
    sz = par_z + 0.56
    box("roof_jewel_sign_frame", (5.20, 0.24, 0.90), (0.0, sy, sz), gold)
    box("roof_jewel_sign_board", (4.94, 0.28, 0.72), (0.0, sy + 0.01, sz), marble)
    wall_quad("roof_jewel_sign_in_l", -1.42, sy + 0.16, sz, 1.56, 0.12, "X", +1.0, gold)
    wall_quad("roof_jewel_sign_in_r", 1.42, sy + 0.16, sz, 1.56, 0.12, "X", +1.0, gold)
    # Suporte e diamante 3D facetado TOTALMENTE ACIMA/À FRENTE do letreiro (zero intersecção!)
    dx, dy, dz = 0.0, sy + 0.22, sz + 0.02
    box("roof_jewel_sign_ped", (0.76, 0.22, 0.12), (dx, sy + 0.04, sz + 0.44), gold)
    cone("roof_jewel_diamond_bot", 0.04, 0.36, 0.32, (dx, dy, dz), diamond, verts=8)
    cone("roof_jewel_diamond_top", 0.36, 0.18, 0.15, (dx, dy, dz + 0.235), diamond, verts=8)
    # Garra dourada simples a segurar apenas o pavilhão inferior do diamante
    for sx in (-1.0, 1.0):
        rbox(f"roof_jewel_prong_{sx:+.0f}", (0.04, 0.04, 0.24),
             (dx + sx * 0.27, dy, dz - 0.04), gold, rot=(0.0, sx * math.radians(-28.0), 0.0))

    # Unidade AC compacta e alçapão técnico
    rooftop_hvac("roof_jewel_ac", 2.65, -1.75, par_z, 1.42, 1.06, 0.64, metal_l, metal)
    box("roof_jewel_hatch", (0.96, 0.96, 0.22), (-2.65, -2.05, par_z + 0.11), metal)

    # Interior (interior_*): 3 vitrines em U + divisória traseira com porta reforçada de cofre
    fz = base_z + 0.04
    def display_case(tag, x, y, w, d):
        box(f"interior_case_base_{tag}", (w, d, 0.78), (x, y, fz + 0.39), marble)
        box(f"interior_case_trim_{tag}", (w + 0.04, d + 0.04, 0.06), (x, y, fz + 0.80), gold)
        box(f"interior_case_velvet_{tag}", (w - 0.08, d - 0.08, 0.08), (x, y, fz + 0.87), velvet)
        # Almofadas/peças de exposição bem visíveis por cima do veludo no cutaway
        count = 3 if max(w, d) > 2.2 else 2
        for i in range(count):
            t = -0.32 + 0.64 * i / max(1, count - 1)
            px = x + (t * w if w >= d else 0.0)
            py = y + (t * d if d > w else 0.0)
            box(f"interior_case_pad_{tag}_{i}", (0.20, 0.20, 0.10),
                (px, py, fz + 0.96), burgundy if i % 2 == 0 else gold)

    # 3 vitrines em U deixando corredor frontal amplo (> 3.8 m em x) e circulação até ao cofre
    display_case("l", -2.25, 1.05, 0.62, 2.25)
    display_case("r", 2.25, 1.05, 0.62, 2.25)
    display_case("c", 0.0, -0.35, 3.05, 0.62)

    # Parede divisória traseira (altura 2.15 m para ótima leitura no cutaway!) com vão para porta de cofre
    py_div = -1.95
    box("interior_div_l", (4.15, 0.22, 2.15), (-2.72, py_div, fz + 1.075), marble)
    box("interior_div_r", (4.15, 0.22, 2.15), (2.72, py_div, fz + 1.075), marble)
    box("interior_div_cap", (9.60, 0.26, 0.08), (0.0, py_div, fz + 2.19), gold)
    # Porta reforçada de cofre/escritório ao centro (vão ~1.30 m -> folha pesada de aço)
    box("interior_vault_frame", (1.50, 0.30, 2.12), (0.0, py_div, fz + 1.06), steel_vault)
    box("interior_vault_door", (1.22, 0.34, 1.98), (0.0, py_div + 0.04, fz + 1.00), metal_l)
    # Volante de cofre 3D em dourado
    cyl("interior_vault_wheel", 0.22, 0.06, (0.28, py_div + 0.24, fz + 1.10),
        gold, verts=8, rot=(math.pi * 0.5, 0.0, 0.0))
    box("interior_vault_spoke_h", (0.48, 0.05, 0.045), (0.28, py_div + 0.26, fz + 1.10), gold)
    box("interior_vault_spoke_v", (0.045, 0.05, 0.48), (0.28, py_div + 0.26, fz + 1.10), gold)
    # Sala traseira: cofre forte à direita e secretária à esquerda
    box("interior_back_safe", (1.10, 0.88, 1.65), (3.45, -(hd - 0.82), fz + 0.825), steel_vault)
    box("interior_back_safe_dial", (0.18, 0.06, 0.18), (3.45, -(hd - 1.28), fz + 1.05), gold)
    box("interior_back_desk", (1.75, 0.72, 0.78), (-3.15, -(hd - 0.88), fz + 0.39), burgundy)
    box("interior_back_desk_top", (1.82, 0.78, 0.06), (-3.15, -(hd - 0.88), fz + 0.80), gold)

    export_glb("jewelry_store")


# ---------------------------------------------------------------------------
# 4. NIGHTCLUB BAR (~13.2 x 11.2 x 5.8 m) — Bar de Strip / Clube (Tier 2)
# ---------------------------------------------------------------------------
def nightclub_bar():
    reset_scene()
    wall = local_mat("club_wall", "202227", rough=0.92)
    brick_d = local_mat("club_brick", "2d3038", rough=0.90)
    metal = mat("metal_dark", "metal_dark", rough=0.45, metal=0.65)
    metal_l = mat("metal", "metal", rough=0.48, metal=0.60)
    chrome = mat("chrome", "chrome_worn", rough=0.22, metal=0.90)
    gold = local_mat("club_brass", "9a7d44", rough=0.38, metal=0.72)
    velvet = local_mat("club_velvet", "631c2e", rough=0.88)
    magenta = local_mat("club_magenta", "b23f82", rough=0.35, emission=0.42)
    amber_n = local_mat("club_amber", "d0842c", rough=0.35, emission=0.38)
    glass_dk = local_mat("club_glass_dark", "261c2e", rough=0.20)
    roof_m = local_mat("club_roof", "36383e", rough=0.88)
    conc_d = mat("concrete_dark", "concrete_dark")
    floor_m = local_mat("club_floor", "2b2930", rough=0.68)
    wood_d = mat("wood_dark", "wood_dark")
    poster_a = local_mat("club_poster_a", "54314a", rough=0.82)
    poster_b = local_mat("club_poster_b", "4e3d2b", rough=0.82)

    W, D, H = 12.6, 9.0, 3.85
    base_z = 0.24
    top_z = base_z + H
    hw, hd = W * 0.5, D * 0.5

    # Soco + pavimento interior escuro + passadeira bordô de entrada
    box("interior_slab", (13.02, 9.42, base_z), (0.0, 0.0, base_z * 0.5), conc_d)
    box("interior_floor", (W - 0.36, D - 0.36, 0.04), (0.0, 0.0, base_z + 0.02), floor_m)
    box("interior_carpet", (1.95, 2.55, 0.014), (0.0, hd - 1.55, base_z + 0.047), velvet)
    box("stair_ext_entry_step", (2.90, 0.36, 0.12), (0.0, hd + 0.28, 0.06), conc_d)

    # Paredes negro-antracite (vão de porta central x=0 com 2.24 m)
    wall_front("wall_ext_front", W, 0.34, H, base_z, wall, hd - 0.17, 2.24, 2.54, 0.0)
    box("wall_ext_back", (W, 0.34, H), (0.0, -(hd - 0.17), base_z + H * 0.5), wall)
    box("wall_ext_l", (0.34, D - 0.68, H), (-(hw - 0.17), 0.0, base_z + H * 0.5), wall)
    box("wall_ext_r", (0.34, D - 0.68, H), (hw - 0.17, 0.0, base_z + H * 0.5), wall)

    # Pilastras pesadas em tijolo cinza-chumbo + embasamento preto
    pv, pf = [], []
    for px in (-6.08, -2.55, 2.55, 6.08):
        _append_box(pv, pf, px, hd + 0.05, base_z + H * 0.5, 0.42, 0.14, H, skip_face="-Y")
    for sx in (-1.0, 1.0):
        _append_box(pv, pf, sx * (hw - 0.05), -(hd - 0.05), base_z + H * 0.5, 0.38, 0.38, H, skip_face="-Z")
        _append_box(pv, pf, sx * (hw + 0.03), 0.0, base_z + 0.36, 0.08, D + 0.08, 0.72,
                    skip_face="-X" if sx > 0 else "+X")
    _append_box(pv, pf, 0.0, -(hd + 0.03), base_z + 0.36, W + 0.08, 0.08, 0.72, skip_face="+Y")
    make_mesh("wall_ext_pilasters", pv, pf, mat_ref=brick_d)

    # Frestas/vitrais opacos escurecidos (quase sem janelas) na fachada e laterais
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        detailed_window(f"wall_ext_slit_{tag}", sx * hw, 0.85, base_z + 2.65, 1.45, 0.48,
                        "Y", sx, glass_dk, metal, sill_m=brick_d, lintel_m=brick_d, muntins="v")
        # Fino friso magenta no lado da parede
        wall_quad(f"wall_ext_side_neon_{tag}", sx * (hw + 0.045), 0.85, base_z + 2.34, 1.60, 0.06, "Y", sx, magenta)

    # Porta dupla reforçada central (x=0)
    framed_door("wall_ext_door", 0.0, hd, base_z, 2.20, 2.50, +1.0,
                velvet, metal, gold, bars=0, double_split=True)
    # Pequenos puxadores verticais em latão nas 2 folhas
    for sgn in (-1.0, 1.0):
        box(f"wall_ext_door_bar_{sgn:+.0f}", (0.045, 0.08, 0.56), (sgn * 0.22, hd + 0.08, base_z + 1.18), gold)

    # Marquise iluminada sobre a porta dupla (w=4.60, proj=1.18)
    my = hd + 0.58
    mz = base_z + 2.94
    box("wall_ext_marquee_body", (4.60, 1.22, 0.44), (0.0, my, mz), brick_d)
    box("wall_ext_marquee_lip", (4.72, 1.30, 0.09), (0.0, my, mz + 0.24), metal)
    # Tubos luminosos magenta e âmbar na testa da marquise
    box("wall_ext_marquee_neon_top", (4.54, 0.06, 0.07), (0.0, my + 0.64, mz + 0.12), magenta)
    box("wall_ext_marquee_neon_bot", (4.54, 0.06, 0.07), (0.0, my + 0.64, mz - 0.12), amber_n)
    # 5 lâmpadas sob a marquise (batch numa só malha sem face superior)
    bv, bf = [], []
    for i in range(5):
        lx = -1.70 + i * 0.85
        _append_box(bv, bf, lx, my + 0.12, mz - 0.24, 0.14, 0.14, 0.05, skip_face="+Z")
    make_mesh("wall_ext_marquee_bulbs", bv, bf, mat_ref=amber_n)
    # Tirantes inclinados ancorados na fachada
    for sx in (-1.0, 1.0):
        rbox(f"wall_ext_marquee_rod_{sx:+.0f}", (0.055, 1.32, 0.055),
             (sx * 1.95, hd + 0.56, mz + 0.58), metal, rot=(math.radians(-38.0), 0.0, 0.0))

    # 2 pares de postes com corda de veludo bordô (batch para poupar tris!)
    sbv, sbf = [], []
    for side_tag, sx in (("l", -1.0), ("r", 1.0)):
        px_in, px_out = sx * 1.48, sx * 2.52
        py_st = hd + 0.62
        for j, px in enumerate((px_in, px_out)):
            _append_box(sbv, sbf, px, py_st, 0.025, 0.22, 0.22, 0.05, skip_face="-Z")
            _append_box(sbv, sbf, px, py_st, 0.45, 0.055, 0.055, 0.82, skip_face="-Z")
            _append_box(sbv, sbf, px, py_st, 0.89, 0.10, 0.10, 0.09)
        xm = 0.5 * (px_in + px_out)
        rbox(f"wall_ext_rope_{side_tag}_a", (0.38, 0.048, 0.048),
             (px_in + sx * 0.18, py_st, 0.72), velvet, rot=(0.0, sx * math.radians(24.0), 0.0))
        box(f"wall_ext_rope_{side_tag}_b", (0.36, 0.048, 0.048), (xm, py_st, 0.64), velvet)
        rbox(f"wall_ext_rope_{side_tag}_c", (0.38, 0.048, 0.048),
             (px_out - sx * 0.18, py_st, 0.72), velvet, rot=(0.0, -sx * math.radians(24.0), 0.0))
    make_mesh("wall_ext_stanchions", sbv, sbf, mat_ref=gold)

    # Cartazes emoldurados vazios/gastos na fachada (batch de molduras sem face traseira)
    pfv, pff = [], []
    for tag, px, pm in (("l1", -3.65, poster_a), ("l2", -4.95, poster_b),
                        ("r1", 3.65, poster_b), ("r2", 4.95, poster_a)):
        _append_box(pfv, pff, px, hd + 0.04, base_z + 1.82, 0.94, 0.08, 1.38, skip_face="-Y")
        wall_quad(f"wall_ext_poster_bg_{tag}", px, hd + 0.086, base_z + 1.82, 0.78, 1.22, "X", +1.0, pm)
        wall_quad(f"wall_ext_poster_ac_{tag}", px, hd + 0.092, base_z + 2.18, 0.58, 0.12, "X", +1.0,
                  magenta if "1" in tag else amber_n)
    make_mesh("wall_ext_poster_frames", pfv, pff, mat_ref=metal)

    # Traseira: porta de emergência superior + porta de serviço térrea + escada exterior metálica (stair_ext_*)
    framed_door("wall_ext_back_door", -3.85, -hd, base_z, 1.18, 2.18, -1.0, metal_l, metal, gold)
    wall_sconce("wall_ext_back_lamp", -2.95, -hd, base_z + 2.24, -1.0, metal, amber_n)
    # Porta de emergência do piso superior/mezanino à direita traseira
    framed_door("wall_ext_emer_door", 4.35, -hd, 2.05, 1.12, 1.98, -1.0, metal_l, metal, gold)
    # Patamar e escada metálica exterior de emergência (y ∈ [-5.62, -4.50])
    exterior_landing("stair_ext_emer_plat", 4.35, -(hd + 0.56), 2.05, 1.56, 1.12,
                     metal_l, metal, open_sides=("-X", "+Y"))
    stair_flight("stair_ext_emer", 3.57, -(hd + 0.56), 0.0, run=-2.95, rise=2.05,
                 width=1.04, steps=6, tread_m=metal_l, rail_m=metal, along_y=False)

    # Cobertura plana com platibanda + letreiro grande com néon magenta/âmbar (roof_club_*)
    par_z, cop_top = parapet_roof(
        "roof_club", 12.96, 9.36, top_z, slab_t=0.24, par_h=0.46, par_t=0.24,
        roof_m=roof_m, par_m=wall, cop_m=metal,
    )

    # Letreiro grande de clube (moldura geométrica art-déco + tubos acento magenta + âmbar)
    sy = hd + 0.14
    sz = par_z + 0.66
    for sx in (-2.55, 0.0, 2.55):
        box(f"roof_club_sign_sup_{sx:.2f}", (0.18, 0.24, 0.44), (sx, sy - 0.06, par_z + 0.22), metal)
    # Painel escalonado geométrico (base larga + coroa central)
    box("roof_club_sign_frame", (6.80, 0.28, 1.06), (0.0, sy, sz), metal)
    box("roof_club_sign_crown", (3.60, 0.28, 0.46), (0.0, sy, sz + 0.68), metal)
    box("roof_club_sign_board", (6.48, 0.32, 0.86), (0.0, sy + 0.01, sz), wall)
    box("roof_club_sign_crown_in", (3.26, 0.32, 0.34), (0.0, sy + 0.01, sz + 0.66), wall)
    # Tubos acento magenta-desbotado e âmbar (batch sem faces traseiras -> poupa tris!)
    nmv, nmf = [], []
    _append_box(nmv, nmf, 0.0, sy + 0.20, sz + 0.28, 6.30, 0.08, 0.10, skip_face="-Y")
    _append_box(nmv, nmf, 0.0, sy + 0.20, sz - 0.28, 6.30, 0.08, 0.10, skip_face="-Y")
    _append_box(nmv, nmf, 0.0, sy + 0.20, sz + 0.68, 2.85, 0.08, 0.09, skip_face="-Y")
    make_mesh("roof_club_neon_mag", nmv, nmf, mat_ref=magenta)
    nav, naf = [], []
    _append_box(nav, naf, 0.0, sy + 0.20, sz, 5.20, 0.08, 0.16, skip_face="-Y")
    for sx in (-3.06, 3.06):
        _append_box(nav, naf, sx, sy + 0.20, sz, 0.09, 0.08, 0.56, skip_face="-Y")
    make_mesh("roof_club_neon_amb", nav, naf, mat_ref=amber_n)

    # 2 unidades HVAC grandes + condutas + extratores no telhado
    rooftop_hvac("roof_club_hvac_l", -3.85, -1.65, par_z, 1.85, 1.24, 0.80,
                 metal_l, metal, duct_dir=(1.0, 0.0), duct_len=1.50, twin_fans=True)
    rooftop_hvac("roof_club_hvac_r", 3.65, -1.55, par_z, 1.65, 1.18, 0.76,
                 metal_l, metal, duct_dir=(-1.0, 0.0), duct_len=1.35)
    roof_exhaust_vent("roof_club_vent_a", -0.60, -2.65, par_z, 0.30, 0.48, metal_l, metal, verts=6)
    roof_exhaust_vent("roof_club_vent_b", 0.55, -2.65, par_z, 0.24, 0.42, metal_l, metal, verts=6)

    # Interior (interior_*): hall, bar comprido direita, palco octogonal com varão, 2 cabinas VIP
    fz = base_z + 0.04
    # Hall de entrada: divisórias laterais + bilheteira com tampo escuro/friso latão
    box("interior_entry_div_l", (1.60, 0.18, 1.35), (-2.35, 2.55, fz + 0.675), brick_d)
    box("interior_entry_div_r", (1.60, 0.18, 1.35), (2.35, 2.55, fz + 0.675), brick_d)
    box("interior_ticket_desk", (1.35, 0.68, 1.02), (-4.45, 2.75, fz + 0.51), wood_d)
    box("interior_ticket_top", (1.42, 0.76, 0.07), (-4.45, 2.75, fz + 1.055), brick_d)

    # Balcão de bar comprido na lateral direita com bancos e prateleira de garrafas
    bx, by = 3.85, -0.35
    box("interior_bar_base", (0.86, 5.10, 1.02), (bx, by, fz + 0.51), wood_d)
    box("interior_bar_top", (0.98, 5.22, 0.09), (bx, by, fz + 1.065), brick_d)
    box("interior_bar_rail", (0.06, 5.05, 0.06), (bx - 0.52, by, fz + 0.22), gold)
    # 4 bancos altos de bar (geometria leve de 6 lados)
    for i in range(4):
        sy_s = by - 1.80 + i * 1.20
        cyl(f"interior_stool_leg_{i}", 0.05, 0.72, (bx - 0.86, sy_s, fz + 0.36), metal_l, verts=5)
        cyl(f"interior_stool_base_{i}", 0.18, 0.04, (bx - 0.86, sy_s, fz + 0.02), metal, verts=6)
        cyl(f"interior_stool_seat_{i}", 0.22, 0.10, (bx - 0.86, sy_s, fz + 0.76), velvet, verts=6)
    # Prateleira traseira de bebidas encostada à parede direita
    interior_shelf("interior_bar_back", hw - 0.52, -0.35, fz, 4.40, 0.52, 2.05,
                   metal, wood_d, stock_m1=amber_n, stock_m2=magenta, stock_m3=chrome,
                   levels=3, along="Y")

    # Palco elevado octogonal ao centro-esquerda com varão metálico cromado e rebordo luminoso
    stx, sty = -1.15, 0.05
    cyl("interior_stage_base", 1.62, 0.34, (stx, sty, fz + 0.17), brick_d, verts=8)
    cyl("interior_stage_rim", 1.65, 0.06, (stx, sty, fz + 0.35), magenta, verts=8)
    cyl("interior_stage_deck", 1.56, 0.04, (stx, sty, fz + 0.37), floor_m, verts=8)
    # Pequenos degraus de acesso ao palco (lado +Y)
    box("interior_stage_step", (1.10, 0.38, 0.19), (stx, sty + 1.66, fz + 0.095), brick_d)
    # Varão cromado vertical ao centro do palco
    cyl("interior_stage_pole", 0.036, 2.75, (stx, sty, fz + 0.39 + 1.375), chrome, verts=6)
    cyl("interior_stage_pole_base", 0.16, 0.04, (stx, sty, fz + 0.41), chrome, verts=6)

    # 2 cabinas VIP com sofás encostados à parede esquerda e fundo
    def vip_booth(tag, x, y, along_x=True):
        if along_x:
            box(f"interior_vip_seat_{tag}", (2.30, 0.72, 0.44), (x, y, fz + 0.22), velvet)
            box(f"interior_vip_back_{tag}", (2.30, 0.18, 0.88), (x, y - 0.28, fz + 0.44), velvet)
            box(f"interior_vip_table_{tag}", (1.28, 0.62, 0.48), (x, y + 0.82, fz + 0.24), brick_d)
            box(f"interior_vip_ttop_{tag}", (1.34, 0.68, 0.05), (x, y + 0.82, fz + 0.50), wood_d)
            box(f"interior_vip_div_{tag}", (0.14, 1.48, 1.15), (x + 1.24, y + 0.36, fz + 0.575), brick_d)
        else:
            box(f"interior_vip_seat_{tag}", (0.72, 2.30, 0.44), (x, y, fz + 0.22), velvet)
            box(f"interior_vip_back_{tag}", (0.18, 2.30, 0.88), (x - 0.28, y, fz + 0.44), velvet)
            box(f"interior_vip_table_{tag}", (0.62, 1.28, 0.48), (x + 0.82, y, fz + 0.24), brick_d)
            box(f"interior_vip_ttop_{tag}", (0.68, 1.34, 0.05), (x + 0.82, y, fz + 0.50), wood_d)
            box(f"interior_vip_div_{tag}", (1.48, 0.14, 1.15), (x + 0.36, y + 1.24, fz + 0.575), brick_d)

    vip_booth("l", -(hw - 0.72), -0.60, along_x=False)
    vip_booth("b", -1.95, -(hd - 0.72), along_x=True)

    export_glb("nightclub_bar")


# ---------------------------------------------------------------------------
BUILDERS = {
    "convenience_store": convenience_store,
    "hardware_store": hardware_store,
    "jewelry_store": jewelry_store,
    "nightclub_bar": nightclub_bar,
}


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv if argv else list(BUILDERS.keys())
    for n in names:
        if n not in BUILDERS:
            raise SystemExit(f"Edifício desconhecido: {n}")
        BUILDERS[n]()
    print("[zm] POIs comércio & lazer concluídos")
