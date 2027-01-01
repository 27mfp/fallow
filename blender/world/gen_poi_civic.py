"""Generates 4 new civic and luxury landmark buildings for Fallow (Set 23).

Usage (from zona-morta/):
  blender --background --python blender/world/gen_poi_civic.py
  blender --background --python blender/world/gen_poi_civic.py -- bank hotel

Conventions:
- 1 Blender unit = 1 metre, origin at the centre of the base, z = 0 at ground level (minY = 0.0000 in glTF).
- Front faces +Y in Blender (-Z in glTF), main door centred at x = 0 (>= 1.6 m).
- Required cutaway prefixes on all objects:
  - roof*      : roofs, triangular roof ends, low roof walls, skylights, top signs, antennas, HVAC, canopies.
  - wall_ext_* : outer walls, columns, balconies, window frames, bands, banners.
  - interior_* : slab/floor, inner dividers and structural furniture.
  - stair_ext_*: outside stairs, steps, ramps, fire escape stairs and handrails.
- Low-poly flat-shaded dark/post-apocalyptic style (Principled BSDF, no textures).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from lib import (  # noqa: E402
    _rgb,
    box,
    cone,
    cyl,
    export_glb,
    flat_roof,
    make_mesh,
    mat,
    profile_x,
    profile_y,
    rbox,
    reset_scene,
    tbox,
    wall_front,
)


# ---------------------------------------------------------------------------
# Local materials and geometry helpers (without changing lib.py)
# ---------------------------------------------------------------------------
def local_mat(name, hex_rgb, rough=0.85, metal=0.0, alpha=1.0):
    """Creates a local Principled BSDF material consistent with lib._rgb()."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = _rgb(hex_rgb)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    return m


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
    if skip_face is None:
        skip = set()
    elif isinstance(skip_face, str):
        skip = {skip_face}
    else:
        skip = set(skip_face)
    for k, q in quads.items():
        if k not in skip:
            faces.append(q)


def _append_quad(verts, faces, x, y, z, w, h, along, side):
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


def _append_cyl_z(verts, faces, cx, cy, cz, r, h, seg=8):
    hh = h * 0.5
    b = len(verts)
    for z_off in (-hh, hh):
        for i in range(seg):
            a = 2.0 * math.pi * i / seg
            verts.append((cx + r * math.cos(a), cy + r * math.sin(a), cz + z_off))
    faces.append(tuple(b + i for i in range(seg - 1, -1, -1)))
    faces.append(tuple(b + seg + i for i in range(seg)))
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((b + i, b + j, b + seg + j, b + seg + i))


def _append_hollow_ring_y(verts, faces, cx, cy, cz, r_out, r_in, depth, seg=14):
    """Closed hollow ring with its axis along Y (for the vault's circular frame)."""
    hy = depth * 0.5
    b = len(verts)
    for y_off in (-hy, hy):
        for r in (r_out, r_in):
            for i in range(seg):
                a = 2.0 * math.pi * i / seg
                verts.append((cx + r * math.cos(a), cy + y_off, cz + r * math.sin(a)))
    # Indices: front_out=0, front_in=seg, back_out=2*seg, back_in=3*seg
    for i in range(seg):
        j = (i + 1) % seg
        fo0, fo1 = b + i, b + j
        fi0, fi1 = b + seg + i, b + seg + j
        bo0, bo1 = b + 2 * seg + i, b + 2 * seg + j
        bi0, bi1 = b + 3 * seg + i, b + 3 * seg + j
        faces.append((fo0, fo1, bo1, bo0))  # outside
        faces.append((fi1, fi0, bi0, bi1))  # inside of the opening
        faces.append((fo1, fo0, fi0, fi1))  # -Y face
        faces.append((bo0, bo1, bi1, bi0))  # +Y face


def _append_fluted_col(verts, faces, cx, cy, cz, r_outer, r_inner, h, flutes=8):
    """Classic fluted cylinder as one piece (far fewer triangles than boxes)."""
    seg = flutes * 2
    hh = h * 0.5
    b = len(verts)
    for z_off in (-hh, hh):
        for i in range(seg):
            a = 2.0 * math.pi * i / seg
            r = r_outer if (i % 2 == 0) else r_inner
            verts.append((cx + r * math.cos(a), cy + r * math.sin(a), cz + z_off))
    faces.append(tuple(b + i for i in range(seg - 1, -1, -1)))
    faces.append(tuple(b + seg + i for i in range(seg)))
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((b + i, b + j, b + seg + j, b + seg + i))


def _wall_quad(name, x, y, z, w, h, along, side, mat_ref):
    v, f = [], []
    _append_quad(v, f, x, y, z, w, h, along, side)
    return make_mesh(name, v, f, mat_ref=mat_ref)


def _parapet_roof(prefix, w, d, top_z, slab_t, par_h, par_t,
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

    cop_h = 0.10
    cop_t = par_t + 0.10
    cz = par_z + par_h + cop_h * 0.5
    cv, cf = [], []
    _append_box(cv, cf, cx, cy + hd - par_t * 0.5, cz, w + 0.12, cop_t, cop_h, skip_face="-Z")
    _append_box(cv, cf, cx, cy - hd + par_t * 0.5, cz, w + 0.12, cop_t, cop_h, skip_face="-Z")
    _append_box(cv, cf, cx - hw + par_t * 0.5, cy, cz, cop_t, side_d, cop_h, skip_face="-Z")
    _append_box(cv, cf, cx + hw - par_t * 0.5, cy, cz, cop_t, side_d, cop_h, skip_face="-Z")
    make_mesh(f"{prefix}_coping", cv, cf, mat_ref=cop_m)

    return par_z, par_z + par_h + cop_h


def _rooftop_hvac(prefix, x, y, z_base, w, d, h, body_m, trim_m, twin_fans=True):
    curb_h = 0.12
    bv, bf = [], []
    tv, tf = [], []
    _append_box(tv, tf, x, y, z_base + curb_h * 0.5, w * 0.94, d * 0.94, curb_h, skip_face="-Z")
    zb = z_base + curb_h
    _append_box(bv, bf, x, y, zb + h * 0.5, w, d, h, skip_face="-Z")
    # Grilles on the sides
    _append_box(tv, tf, x, y + d * 0.5 + 0.02, zb + h * 0.52, w * 0.72, 0.04, h * 0.54, skip_face="-Y")
    _append_box(tv, tf, x, y - d * 0.5 - 0.02, zb + h * 0.52, w * 0.72, 0.04, h * 0.54, skip_face="+Y")
    if twin_fans:
        r = min(w * 0.20, d * 0.34)
        for sx in (-0.25, 0.25):
            _append_cyl_z(tv, tf, x + sx * w, y, zb + h + 0.045, r, 0.09, seg=8)
            _append_box(tv, tf, x + sx * w, y, zb + h + 0.10, r * 1.7, 0.045, 0.025)
    else:
        r = min(w, d) * 0.34
        _append_cyl_z(tv, tf, x, y, zb + h + 0.045, r, 0.09, seg=8)
        _append_box(tv, tf, x, y, zb + h + 0.10, r * 1.7, 0.045, 0.025)
    make_mesh(f"{prefix}_body", bv, bf, mat_ref=body_m)
    make_mesh(f"{prefix}_trim", tv, tf, mat_ref=trim_m)


def _add_window_to_batches(x, y, z, w, h, along, side,
                           gv, gf, fv, ff, sv, sf,
                           bars_v=None, bars_f=None, n_bars=0, muntins=True):
    """Adds a framed window without flicker from overlapping faces to the shared mesh lists."""
    back_f = ("-Y" if side > 0 else "+Y") if along == "X" else ("-X" if side > 0 else "+X")
    jamb = 0.08

    if along == "X":
        _append_quad(gv, gf, x, y + side * 0.022, z, w, h, "X", side)
        for sgn in (-1.0, 1.0):
            _append_box(fv, ff, x + sgn * (w * 0.5 + jamb * 0.5), y + side * 0.036, z,
                        jamb, 0.072, h, skip_face=back_f)
        if muntins:
            _append_box(fv, ff, x, y + side * 0.038, z, 0.045, 0.032, h - 0.02, skip_face=back_f)
            _append_box(fv, ff, x, y + side * 0.038, z + h * 0.12, w - 0.02, 0.032, 0.045, skip_face=back_f)
        _append_box(sv, sf, x, y + side * 0.068, z - h * 0.5 - 0.055,
                    w + jamb * 2 + 0.14, 0.136, 0.11, skip_face=back_f)
        _append_box(sv, sf, x, y + side * 0.055, z + h * 0.5 + 0.06,
                    w + jamb * 2 + 0.12, 0.11, 0.12, skip_face=back_f)
        if bars_v is not None and n_bars > 0:
            for i in range(n_bars):
                bx = x - w * 0.38 + (w * 0.76) * i / max(1, n_bars - 1) if n_bars > 1 else x
                _append_box(bars_v, bars_f, bx, y + side * 0.058, z, 0.036, 0.036, h - 0.02, skip_face=back_f)
            _append_box(bars_v, bars_f, x, y + side * 0.058, z, w, 0.032, 0.032, skip_face=back_f)
    else:
        _append_quad(gv, gf, x + side * 0.022, y, z, w, h, "Y", side)
        for sgn in (-1.0, 1.0):
            _append_box(fv, ff, x + side * 0.036, y + sgn * (w * 0.5 + jamb * 0.5), z,
                        0.072, jamb, h, skip_face=back_f)
        if muntins:
            _append_box(fv, ff, x + side * 0.038, y, z, 0.032, 0.045, h - 0.02, skip_face=back_f)
            _append_box(fv, ff, x + side * 0.038, y, z + h * 0.12, 0.032, w - 0.02, 0.045, skip_face=back_f)
        _append_box(sv, sf, x + side * 0.068, y, z - h * 0.5 - 0.055,
                    0.136, w + jamb * 2 + 0.14, 0.11, skip_face=back_f)
        _append_box(sv, sf, x + side * 0.055, y, z + h * 0.5 + 0.06,
                    0.11, w + jamb * 2 + 0.12, 0.12, skip_face=back_f)
        if bars_v is not None and n_bars > 0:
            for i in range(n_bars):
                by = y - w * 0.38 + (w * 0.76) * i / max(1, n_bars - 1) if n_bars > 1 else y
                _append_box(bars_v, bars_f, x + side * 0.058, by, z, 0.036, 0.036, h - 0.02, skip_face=back_f)
            _append_box(bars_v, bars_f, x + side * 0.058, y, z, 0.032, w, 0.032, skip_face=back_f)


def _double_door(prefix, x, y_face, base_z, w, h, side,
                 leaf_m, frame_m, handle_m, glass_m=None, kick_h=0.34, transom_h=0.40):
    """Double door centred at x with a U-shaped frame, handles and optional glass."""
    bf = "-Y" if side > 0 else "+Y"
    jt = 0.10
    door_h = h - transom_h if transom_h > 0.05 else h

    fv, ff = [], []
    for sgn in (-1.0, 1.0):
        _append_box(fv, ff, x + sgn * (w * 0.5 + jt * 0.5), y_face + side * 0.04,
                    base_z + h * 0.5, jt, 0.12, h, skip_face=(bf, "-Z"))
    _append_box(fv, ff, x, y_face + side * 0.05, base_z + h + jt * 0.5,
                w + 2 * jt + 0.10, 0.14, jt, skip_face=bf)
    _append_box(fv, ff, x, y_face + side * 0.034, base_z + door_h * 0.5,
                0.08, 0.06, door_h, skip_face=(bf, "-Z"))
    if kick_h > 0.05:
        _append_box(fv, ff, x, y_face + side * 0.030, base_z + kick_h * 0.5,
                    w, 0.055, kick_h, skip_face=(bf, "-Z"))
    if transom_h > 0.05:
        _append_box(fv, ff, x, y_face + side * 0.038, base_z + door_h,
                    w, 0.08, 0.08, skip_face=bf)
    make_mesh(f"{prefix}_frame", fv, ff, mat_ref=frame_m)

    if glass_m is not None:
        _wall_quad(f"{prefix}_glass", x, y_face + side * 0.015, base_z + h * 0.5,
                   w - 0.04, h - 0.04, "X", side, glass_m)
    else:
        _wall_quad(f"{prefix}_leaf", x, y_face + side * 0.015, base_z + h * 0.5,
                   w - 0.04, h - 0.04, "X", side, leaf_m)
        # Raised decorative panels on both leaves
        pv, pf = [], []
        for sgn in (-1.0, 1.0):
            lx = x + sgn * (w * 0.25)
            _append_box(pv, pf, lx, y_face + side * 0.032, base_z + door_h * 0.34,
                        w * 0.34, 0.03, door_h * 0.28, skip_face=bf)
            _append_box(pv, pf, lx, y_face + side * 0.032, base_z + door_h * 0.72,
                        w * 0.34, 0.03, door_h * 0.30, skip_face=bf)
        make_mesh(f"{prefix}_panels", pv, pf, mat_ref=frame_m)

    hv, hf = [], []
    for sgn in (-1.0, 1.0):
        _append_box(hv, hf, x + sgn * (w * 0.25), y_face + side * 0.062,
                    base_z + 1.05, w * 0.30, 0.04, 0.045, skip_face=bf)
        _append_box(hv, hf, x + sgn * 0.14, y_face + side * 0.072,
                    base_z + 1.15, 0.04, 0.05, 0.38, skip_face=bf)
    make_mesh(f"{prefix}_handles", hv, hf, mat_ref=handle_m)


def _front_steps(prefix, cx, y_top, base_z, width, run_total, n_steps,
                 stone_m, rail_m=None, cheek_w=0.34):
    """Front steps going down toward +Y to z = 0 with low side walls and handrails."""
    step_d = run_total / n_steps
    step_h = base_z / n_steps
    sv, sf = [], []
    for i in range(n_steps):
        h = base_z - i * step_h
        cy = y_top + (i + 0.5) * step_d
        _append_box(sv, sf, cx, cy, h * 0.5, width, step_d, h, skip_face="-Z")
    make_mesh(f"{prefix}_steps", sv, sf, mat_ref=stone_m)

    if cheek_w > 0.0:
        cv, cf = [], []
        for sgn in (-1.0, 1.0):
            kx = cx + sgn * (width * 0.5 + cheek_w * 0.5)
            _append_box(cv, cf, kx, y_top + run_total * 0.5, base_z * 0.5 + 0.06,
                        cheek_w, run_total + 0.08, base_z + 0.12, skip_face="-Z")
        make_mesh(f"{prefix}_cheeks", cv, cf, mat_ref=stone_m)

    if rail_m is not None:
        rv, rf = [], []
        slope = math.atan2(base_z, run_total)
        rail_len = math.hypot(run_total, base_z) + 0.14
        for sgn in (-1.0, 1.0):
            rx = cx + sgn * (width * 0.5 - 0.10 if cheek_w <= 0.0 else width * 0.5 + cheek_w * 0.5)
            z0 = base_z + (0.12 if cheek_w > 0.0 else 0.0)
            z1 = (0.12 if cheek_w > 0.0 else 0.0)
            # Posts
            _append_box(rv, rf, rx, y_top + 0.08, z0 + 0.44, 0.055, 0.055, 0.88, skip_face="-Z")
            _append_box(rv, rf, rx, y_top + run_total - 0.06, z1 + 0.44, 0.055, 0.055, 0.88, skip_face="-Z")
            rbox(f"{prefix}_rail_{'l' if sgn < 0 else 'r'}",
                 (0.06, rail_len, 0.06),
                 (rx, y_top + run_total * 0.5, 0.5 * (z0 + z1) + 0.86),
                 rail_m, rot=(-slope, 0.0, 0.0))
        make_mesh(f"{prefix}_rail_posts", rv, rf, mat_ref=rail_m)


def _add_interior_floor_tile(v, f, x, y, z_top, sx, sy, thick=0.025):
    _append_box(v, f, x, y, z_top - thick * 0.5, sx, sy, thick, skip_face="-Z")


def _sofa(prefix, x, y, base_z, w, d, rot_z, fabric_m, wood_m):
    """Compact oriented low-poly sofa (rot_z in radians)."""
    ca, sa = math.cos(rot_z), math.sin(rot_z)

    def pt(lx, ly, lz):
        return (x + lx * ca - ly * sa, y + lx * sa + ly * ca, base_z + lz)

    rbox(f"{prefix}_base", (w, d, 0.34), pt(0.0, 0.0, 0.17), wood_m, rot=(0.0, 0.0, rot_z))
    rbox(f"{prefix}_seat", (w - 0.22, d - 0.14, 0.14), pt(0.0, 0.04, 0.40), fabric_m, rot=(0.0, 0.0, rot_z))
    rbox(f"{prefix}_back", (w, 0.18, 0.46), pt(0.0, -d * 0.5 + 0.09, 0.56), fabric_m, rot=(0.0, 0.0, rot_z))
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        rbox(f"{prefix}_arm_{tag}", (0.14, d, 0.30), pt(sx * (w * 0.5 - 0.07), 0.0, 0.48),
             fabric_m, rot=(0.0, 0.0, rot_z))


def _office_desk(prefix, x, y, base_z, w, d, wood_m, metal_m):
    v, f = [], []
    _append_box(v, f, x, y, base_z + 0.74, w, d, 0.06)
    _append_box(v, f, x - w * 0.36, y, base_z + 0.36, w * 0.22, d - 0.08, 0.72, skip_face="-Z")
    _append_box(v, f, x + w * 0.36, y, base_z + 0.36, w * 0.22, d - 0.08, 0.72, skip_face="-Z")
    _append_box(v, f, x, y - d * 0.42, base_z + 0.46, w * 0.52, 0.05, 0.48)
    make_mesh(f"{prefix}_wood", v, f, mat_ref=wood_m)
    # Small monitor + base
    mv, mf = [], []
    _append_box(mv, mf, x, y - 0.12, base_z + 0.79, 0.22, 0.18, 0.04, skip_face="-Z")
    _append_box(mv, mf, x, y - 0.14, base_z + 0.99, 0.50, 0.05, 0.32)
    make_mesh(f"{prefix}_pc", mv, mf, mat_ref=metal_m)


def _cabinet(prefix, x, y, base_z, w, d, h, body_m, handle_m):
    box(f"{prefix}_body", (w, d, h), (x, y, base_z + h * 0.5), body_m)
    hv, hf = [], []
    for i in range(3):
        dz = h * (0.24 + i * 0.28)
        _append_box(hv, hf, x, y + d * 0.5 + 0.02, base_z + dz, w * 0.46, 0.03, 0.04, skip_face="-Y")
    make_mesh(f"{prefix}_handles", hv, hf, mat_ref=handle_m)


# ---------------------------------------------------------------------------
# 1. BANK — Neoclassical institutional bank (Tier 3, ~15.0 x 13.0 x 7.2 m)
# ---------------------------------------------------------------------------
def bank():
    reset_scene()
    limestone = local_mat("bank_limestone", "#aba69c", rough=0.88)
    lime_d = local_mat("bank_limestone_dark", "#78746b", rough=0.90)
    marble_l = local_mat("bank_marble_light", "#b8b4aa", rough=0.38)
    marble_d = local_mat("bank_marble_dark", "#35383e", rough=0.36)
    bronze = local_mat("bank_bronze", "#8c6d3c", rough=0.42, metal=0.78)
    gold = local_mat("bank_gold_faded", "#b89644", rough=0.38, metal=0.76)
    vault_steel = local_mat("bank_vault_steel", "#555c64", rough=0.34, metal=0.86)
    roof_m = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.22)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.22)
    glass_arm = local_mat("bank_armored_glass", "#52707a", rough=0.14, alpha=0.42)
    metal_d = mat("metal_dark", "metal_dark", rough=0.45, metal=0.65)
    metal_l = mat("metal", "metal", rough=0.48, metal=0.58)
    wood_d = mat("wood_dark", "wood_dark")
    chrome = mat("chrome", "chrome_worn", rough=0.32, metal=0.84)

    W, D, H = 14.4, 10.6, 5.00
    base_z = 0.48
    top_z = base_z + H  # 5.48 m
    hw, hd = W * 0.5, D * 0.5

    # Base / structural platform (minZ = 0.0) and front porch (no flicker from overlapping faces!)
    box("interior_slab", (W + 0.56, D + 0.56, base_z), (0.0, 0.0, base_z * 0.5), lime_d)
    box("interior_portico_deck", (9.20, 1.28, base_z), (0.0, hd + 0.28 + 0.64, base_z * 0.5), lime_d)

    # Front steps with low side walls and handrails
    _front_steps("stair_ext_bank", 0.0, hd + 1.56, base_z,
                 width=5.80, run_total=1.28, n_steps=3,
                 stone_m=limestone, rail_m=bronze, cheek_w=0.40)

    # Checkerboard marble floor (no flicker from overlapping faces, no -Z bottom faces)
    ml_v, ml_f, md_v, md_f = [], [], [], []
    nx, ny = 6, 4
    tw = (W - 0.68) / nx
    td = (D - 0.68) / ny
    for ix in range(nx):
        for iy in range(ny):
            tx = -(W - 0.68) * 0.5 + (ix + 0.5) * tw
            ty = -(D - 0.68) * 0.5 + (iy + 0.5) * td
            if (ix + iy) % 2 == 0:
                _add_interior_floor_tile(ml_v, ml_f, tx, ty, base_z + 0.03, tw, td, 0.03)
            else:
                _add_interior_floor_tile(md_v, md_f, tx, ty, base_z + 0.03, tw, td, 0.03)
    make_mesh("interior_floor_marble_light", ml_v, ml_f, mat_ref=marble_l)
    make_mesh("interior_floor_marble_dark", md_v, md_f, mat_ref=marble_d)
    fz = base_z + 0.03

    # Outer walls (wide front opening centred at x = 0: 2.24 m x 2.90 m)
    wall_front("wall_ext_front", W, 0.36, H, base_z, limestone, hd - 0.18, 2.24, 2.90, 0.0)
    box("wall_ext_back", (W, 0.36, H), (0.0, -(hd - 0.18), base_z + H * 0.5), limestone)
    box("wall_ext_l", (0.36, D - 0.72, H), (-(hw - 0.18), 0.0, base_z + H * 0.5), limestone)
    box("wall_ext_r", (0.36, D - 0.72, H), (hw - 0.18, 0.0, base_z + H * 0.5), limestone)

    # Decorative outer base + flat corner columns + top band
    pv, pf = [], []
    _append_box(pv, pf, 0.0, -(hd + 0.03), base_z + 0.38, W + 0.18, 0.08, 0.76, skip_face=("+Y", "-Z"))
    for sx in (-1.0, 1.0):
        _append_box(pv, pf, sx * 4.20, hd + 0.03, base_z + 0.38, 6.00, 0.08, 0.76, skip_face=("-Y", "-Z"))
        _append_box(pv, pf, sx * (hw + 0.03), 0.0, base_z + 0.38, 0.08, D + 0.16, 0.76,
                    skip_face=("-X" if sx > 0 else "+X", "-Z"))
        for sy in (-1.0, 1.0):
            _append_box(pv, pf, sx * (hw - 0.04), sy * (hd - 0.04), base_z + H * 0.5,
                        0.58, 0.58, H, skip_face="-Z")
        for py in (-1.85, 1.85):
            _append_box(pv, pf, sx * (hw + 0.05), py, base_z + H * 0.5, 0.14, 0.42, H,
                        skip_face=("-X" if sx > 0 else "+X", "-Z"))
    # Top trim around the walls
    _append_box(pv, pf, 0.0, hd + 0.12, top_z - 0.18, W + 0.44, 0.28, 0.36, skip_face="-Y")
    _append_box(pv, pf, 0.0, -(hd + 0.12), top_z - 0.18, W + 0.44, 0.28, 0.36, skip_face="+Y")
    _append_box(pv, pf, -(hw + 0.12), 0.0, top_z - 0.18, 0.28, D + 0.44, 0.36, skip_face="+X")
    _append_box(pv, pf, hw + 0.12, 0.0, top_z - 0.18, 0.28, D + 0.44, 0.36, skip_face="-X")
    make_mesh("wall_ext_trim", pv, pf, mat_ref=lime_d)

    # 4 fluted classical columns as one mesh on the front porch (few tris!)
    cv_s, cf_s, cv_t, cf_t = [], [], [], []
    col_y = hd + 1.08
    for cx in (-3.75, -1.65, 1.65, 3.75):
        _append_box(cv_t, cf_t, cx, col_y, base_z + 0.16, 0.88, 0.88, 0.32, skip_face="-Z")
        _append_box(cv_t, cf_t, cx, col_y, base_z + 0.40, 0.72, 0.72, 0.16, skip_face="-Z")
        _append_fluted_col(cv_s, cf_s, cx, col_y, base_z + 2.52, 0.31, 0.255, 4.08, flutes=6)
        _append_box(cv_t, cf_t, cx, col_y, base_z + 4.66, 0.78, 0.78, 0.20)
        _append_box(cv_t, cf_t, cx, col_y, base_z + 4.88, 0.92, 0.92, 0.24)
    make_mesh("wall_ext_col_shafts", cv_s, cf_s, mat_ref=limestone)
    make_mesh("wall_ext_col_trim", cv_t, cf_t, mat_ref=lime_d)

    # Heavy bronze/steel double doors centred at x = 0 + back service door
    _double_door("wall_ext_bank_door", 0.0, hd, base_z, 2.20, 2.86, +1.0,
                 bronze, metal_d, gold, glass_m=None, kick_h=0.40, transom_h=0.48)
    _wall_quad("wall_ext_bank_transom", 0.0, hd + 0.025, base_z + 2.66, 2.12, 0.40, "X", +1.0, glass_lit)
    _double_door("wall_ext_back_door", 4.60, -hd, base_z, 1.40, 2.20, -1.0,
                 metal_d, metal_l, chrome, glass_m=None, kick_h=0.25, transom_h=0.0)

    # Tall institutional windows with vertical security bars
    gv, gf, fv, ff, sv, sf, bv, bf = [], [], [], [], [], [], [], []
    # Front (wings outside the porch)
    for wx in (-5.55, 5.55):
        _add_window_to_batches(wx, hd, base_z + 2.65, 1.50, 2.70, "X", +1.0,
                               gv, gf, fv, ff, sv, sf, bv, bf, n_bars=4)
    # Sides (-X and +X)
    for sx in (-1.0, 1.0):
        for wy in (-3.35, 0.0, 3.35):
            _add_window_to_batches(sx * hw, wy, base_z + 2.65, 1.65, 2.70, "Y", sx,
                                   gv, gf, fv, ff, sv, sf, bv, bf, n_bars=4)
    # Back (flanking the vault)
    for wx in (-5.10, -2.90, 2.90):
        _add_window_to_batches(wx, -hd, base_z + 2.85, 1.30, 2.10, "X", -1.0,
                               gv, gf, fv, ff, sv, sf, bv, bf, n_bars=3)
    make_mesh("wall_ext_win_glass", gv, gf, mat_ref=glass)
    make_mesh("wall_ext_win_frames", fv, ff, mat_ref=metal_d)
    make_mesh("wall_ext_win_sills", sv, sf, mat_ref=lime_d)
    make_mesh("wall_ext_win_bars", bv, bf, mat_ref=bronze)

    # --- ROOF + TRIANGULAR ROOF END + '$' EMBLEM + HVAC (all roof*) ---
    par_z, cop_top = _parapet_roof(
        "roof_bank", W + 0.56, D + 0.56, top_z, slab_t=0.34, par_h=0.52, par_t=0.30,
        roof_m=roof_m, par_m=limestone, cop_m=lime_d,
    )
    # Beam over the porch columns + classic triangular front
    box("roof_bank_entablature", (9.24, 1.72, 0.56), (0.0, hd + 0.80, top_z + 0.28), limestone)
    box("roof_bank_frieze_band", (9.38, 1.80, 0.14), (0.0, hd + 0.80, top_z + 0.56), lime_d)
    ped_base = top_z + 0.62
    ped_h = 1.48  # top ≈ 7.58 m
    profile_y("roof_bank_pediment", [(-4.78, ped_base), (4.78, ped_base), (0.0, ped_base + ped_h)],
              1.62, y_center=hd + 0.78, mat_ref=limestone)
    profile_y("roof_bank_pediment_recess", [(-3.75, ped_base + 0.14), (3.75, ped_base + 0.14), (0.0, ped_base + ped_h - 0.28)],
              0.12, y_center=hd + 1.56, mat_ref=lime_d)
    # Clear, readable gold 3D '$' emblem on the triangular front
    em_y = hd + 1.66
    em_z = ped_base + 0.56
    ev, ef = [], []
    # Central vertical stroke longer than the S (reads as '$' at once)
    _append_box(ev, ef, 0.0, em_y, em_z, 0.095, 0.07, 1.06, skip_face="-Y")
    # Clean geometric S body
    _append_box(ev, ef, 0.0, em_y + 0.012, em_z + 0.30, 0.58, 0.07, 0.13, skip_face="-Y")
    _append_box(ev, ef, 0.0, em_y + 0.012, em_z, 0.58, 0.07, 0.13, skip_face="-Y")
    _append_box(ev, ef, 0.0, em_y + 0.012, em_z - 0.30, 0.58, 0.07, 0.13, skip_face="-Y")
    _append_box(ev, ef, -0.225, em_y + 0.012, em_z + 0.15, 0.13, 0.07, 0.17, skip_face="-Y")
    _append_box(ev, ef, 0.225, em_y + 0.012, em_z - 0.15, 0.13, 0.07, 0.17, skip_face="-Y")
    make_mesh("roof_bank_emblem", ev, ef, mat_ref=gold)
    # HVAC at the back of the roof
    _rooftop_hvac("roof_bank_hvac_l", -3.90, -2.50, par_z, 2.20, 1.50, 0.90, metal_l, metal_d, twin_fans=True)
    _rooftop_hvac("roof_bank_hvac_r", 4.10, -2.60, par_z, 1.70, 1.25, 0.78, metal_l, metal_d, twin_fans=False)

    # --- INTERIOR (clear cutaway with aisles >= 1.8 m) ---
    # 1. Central VAULT at the back (-Y) with a thick circular door slightly open
    vx0, vx1 = -2.25, 2.25
    vy0, vy1 = -4.92, -1.68
    vh = 2.95
    vv, vf = [], []
    # Left, right and back walls of the vault + front wall with a 1.76 m opening
    _append_box(vv, vf, vx0, 0.5 * (vy0 + vy1), fz + vh * 0.5, 0.36, vy1 - vy0, vh, skip_face="-Z")
    _append_box(vv, vf, vx1, 0.5 * (vy0 + vy1), fz + vh * 0.5, 0.36, vy1 - vy0, vh, skip_face="-Z")
    _append_box(vv, vf, 0.0, vy0 + 0.18, fz + vh * 0.5, vx1 - vx0, 0.36, vh, skip_face="-Z")
    # Front with a wide central opening of 1.80 m
    _append_box(vv, vf, -1.58, vy1 - 0.18, fz + vh * 0.5, 1.38, 0.36, vh, skip_face="-Z")
    _append_box(vv, vf, 1.58, vy1 - 0.18, fz + vh * 0.5, 1.38, 0.36, vh, skip_face="-Z")
    _append_box(vv, vf, 0.0, vy1 - 0.18, fz + 2.52, 1.80, 0.36, 0.86)
    make_mesh("interior_vault_walls", vv, vf, mat_ref=marble_d)

    # Dark vault floor + safe cabinets + gold piles
    box("interior_vault_floor", (4.14, 2.90, 0.03), (0.0, -3.30, fz + 0.015), vault_steel)
    sb_v, sb_f = [], []
    for sx in (-1.78, 1.78):
        _append_box(sb_v, sb_f, sx, -3.45, fz + 1.12, 0.42, 2.20, 2.18, skip_face="-Z")
    make_mesh("interior_vault_deposit_boxes", sb_v, sb_f, mat_ref=metal_l)
    gv_b, gf_b = [], []
    for row in range(3):
        for col in range(3):
            _append_box(gv_b, gf_b, -0.36 + col * 0.36, -3.75, fz + 0.62 + row * 0.13,
                        0.28, 0.15, 0.12, skip_face="-Z")
    make_mesh("interior_vault_gold_bars", gv_b, gf_b, mat_ref=gold)
    box("interior_vault_table", (1.45, 0.72, 0.56), (0.0, -3.75, fz + 0.28), wood_d)

    # Thick HOLLOW circular safe door frame (lets you see inside and the gold!)
    door_cz = fz + 1.08
    rf_v, rf_f = [], []
    _append_hollow_ring_y(rf_v, rf_f, 0.0, vy1 - 0.08, door_cz, 0.98, 0.78, 0.44, seg=12)
    make_mesh("interior_vault_frame", rf_v, rf_f, mat_ref=vault_steel)

    # Thick circular door open to the right (+X), showing the inside AND the gold wheel!
    hinge_x, hinge_y = 0.88, vy1 + 0.20
    ang = math.radians(-96.0)  # front face (+X,-Y) directly visible in the 3/4 view!
    ca, sa = math.cos(ang), math.sin(ang)
    # Pivot on the right edge of the door (dx = -0.88, dy = 0.10 in local door coordinates)
    dcx = hinge_x + (-0.88) * ca - 0.10 * sa
    dcy = hinge_y + (-0.88) * sa + 0.10 * ca
    # Heavy hinges
    cyl("interior_vault_hinge", 0.095, 0.98, (hinge_x, hinge_y, door_cz), bronze, verts=8)
    # Main door disc
    cyl("interior_vault_door", 0.84, 0.24, (dcx, dcy, door_cz), vault_steel,
        verts=12, rot=(math.pi * 0.5, 0.0, ang))
    # Bronze front face + gold locking wheel on the outer door face (local +Y)
    nx_d, ny_d = -sa, ca
    cyl("interior_vault_door_face", 0.68, 0.07, (dcx + nx_d * 0.14, dcy + ny_d * 0.14, door_cz),
        bronze, verts=12, rot=(math.pi * 0.5, 0.0, ang))
    wx_c = dcx + nx_d * 0.26
    wy_c = dcy + ny_d * 0.26
    cyl("interior_vault_wheel_hub", 0.13, 0.16, (dcx + nx_d * 0.20, dcy + ny_d * 0.20, door_cz),
        gold, verts=8, rot=(math.pi * 0.5, 0.0, ang))
    for k in range(3):
        sa_k = k * (math.pi / 3.0)
        rbox(f"interior_vault_spoke_{k}", (0.74, 0.05, 0.05),
             (wx_c, wy_c, door_cz), gold, rot=(0.0, sa_k, ang))
    # Edge bolts on the circular door (6 clean cylinders)
    for k in range(6):
        bk = 2.0 * math.pi * k / 6.0
        bx = dcx + math.cos(bk) * 0.85 * ca
        by = dcy + math.cos(bk) * 0.85 * sa
        bz = door_cz + math.sin(bk) * 0.85
        cyl(f"interior_vault_bolt_{k}", 0.032, 0.14, (bx, by, bz), chrome,
            verts=6, rot=(0.0, math.pi * 0.5 - bk, ang))

    # 2. TELLER COUNTER on the right (+X) with security glass and dividers
    tx = 3.85
    box("interior_teller_base", (0.86, 5.40, 1.02), (tx, 0.70, fz + 0.51), wood_d)
    box("interior_teller_top", (1.02, 5.56, 0.09), (tx, 0.70, fz + 1.06), marble_l)
    box("interior_teller_trim", (0.06, 5.20, 0.16), (tx - 0.45, 0.70, fz + 0.62), bronze)
    # Security glass with 3 service positions and protection bars
    box("interior_teller_glass", (0.06, 5.24, 0.92), (tx - 0.24, 0.70, fz + 1.56), glass_arm)
    tv_f, tf_f = [], []
    for ty in (-1.92, -0.18, 1.58, 3.32):
        _append_box(tv_f, tf_f, tx - 0.24, ty, fz + 1.56, 0.10, 0.10, 0.98)
    _append_box(tv_f, tf_f, tx - 0.24, 0.70, fz + 2.04, 0.12, 5.34, 0.09)
    make_mesh("interior_teller_posts", tv_f, tf_f, mat_ref=bronze)
    # Small work counter behind the teller windows
    box("interior_teller_rear_desk", (0.68, 4.60, 0.76), (5.95, 0.70, fz + 0.38), wood_d)

    # 3. OFFICE on the left (-X) with a low/medium divider + desk + filing cabinet
    op_v, op_f = [], []
    _append_box(op_v, op_f, -4.40, 1.85, fz + 0.62, 4.40, 0.14, 1.24, skip_face="-Z")
    _append_box(op_v, op_f, -2.28, -0.95, fz + 0.62, 0.14, 2.30, 1.24, skip_face="-Z")
    make_mesh("interior_office_partition", op_v, op_f, mat_ref=wood_d)
    _wall_quad("interior_office_glass", -4.40, 1.85, fz + 1.62, 4.30, 0.72, "X", +1.0, glass_arm)
    _office_desk("interior_office_desk", -4.85, -0.40, fz, 1.75, 0.85, wood_d, metal_d)
    _cabinet("interior_office_cabinet", -6.20, -2.10, fz, 0.65, 0.52, 1.38, metal_l, chrome)
    # Waiting benches in the front hall
    _sofa("interior_lobby_bench", 0.0, 2.40, fz, 2.20, 0.76, math.pi, marble_d, bronze)

    export_glb("bank")


# ---------------------------------------------------------------------------
# 2. POLICE_STATION — Police station (Tier 2/3, ~15.0 x 12.0 x 6.8 m)
# ---------------------------------------------------------------------------
def police_station():
    reset_scene()
    wall_m = local_mat("pol_wall", "#7a818a", rough=0.88)
    base_m = local_mat("pol_base", "#4f555e", rough=0.90)
    pol_blue = local_mat("pol_blue", "#224d7d", rough=0.52, metal=0.14)
    badge_gold = local_mat("pol_badge_gold", "#c49f42", rough=0.38, metal=0.80)
    cell_steel = local_mat("pol_cell_steel", "#4b5158", rough=0.40, metal=0.82)
    tile_m = local_mat("pol_tile", "#9fa3a6", rough=0.72)
    roof_m = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.22)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.22)
    metal_d = mat("metal_dark", "metal_dark", rough=0.45, metal=0.65)
    metal_l = mat("metal", "metal", rough=0.48, metal=0.58)
    white = mat("white", "white_off")
    wood_d = mat("wood_dark", "wood_dark")
    chrome = mat("chrome", "chrome_worn", rough=0.34, metal=0.82)
    red_beacon = local_mat("pol_beacon_red", "#a8322e", rough=0.35)
    mattress = local_mat("pol_mattress", "#5a6368", rough=0.92)

    W, D, H = 14.4, 10.6, 4.55
    base_z = 0.36
    top_z = base_z + H  # 4.91 m
    hw, hd = W * 0.5, D * 0.5

    # Base slab + interior floor
    box("interior_slab", (W + 0.52, D + 0.52, base_z), (0.0, 0.0, base_z * 0.5), base_m)
    box("interior_floor", (W - 0.56, D - 0.56, 0.03), (0.0, 0.0, base_z + 0.015), tile_m)
    box("interior_corridor_stripe", (1.90, D - 0.80, 0.018), (0.0, 0.0, base_z + 0.038), pol_blue)
    fz = base_z + 0.03

    # Front steps centred at x = 0 + side ramp on the right (+X)
    _front_steps("stair_ext_police", 0.0, hd + 0.26, base_z,
                 width=3.80, run_total=1.08, n_steps=3,
                 stone_m=wall_m, rail_m=metal_d, cheek_w=0.0)
    # Accessible side ramp (from x=+2.20 to x=+6.00, without overlapping interior_slab at y=hd+0.26!)
    box("stair_ext_ramp_deck", (1.20, 1.06, base_z), (2.50, hd + 0.26 + 0.53, base_z * 0.5), base_m)
    profile_y("stair_ext_ramp_slope", [(3.10, 0.0), (3.10, base_z), (6.10, 0.0)],
              1.06, y_center=hd + 0.26 + 0.53, mat_ref=wall_m)
    # Ramp handrail
    ramp_ang = math.atan2(base_z, 3.00)
    box("stair_ext_ramp_post_a", (0.055, 0.055, 0.88), (3.14, hd + 1.18, base_z + 0.44), metal_d)
    box("stair_ext_ramp_post_b", (0.055, 0.055, 0.88), (6.02, hd + 1.18, 0.44), metal_d)
    rbox("stair_ext_ramp_rail", (3.08, 0.055, 0.055), (4.58, hd + 1.18, base_z * 0.5 + 0.86),
         metal_d, rot=(0.0, ramp_ang, 0.0))

    # Outer walls (main door opening 2.24 m x 2.50 m at x = 0)
    wall_front("wall_ext_front", W, 0.34, H, base_z, wall_m, hd - 0.17, 2.24, 2.50, 0.0)
    box("wall_ext_back", (W, 0.34, H), (0.0, -(hd - 0.17), base_z + H * 0.5), wall_m)
    box("wall_ext_l", (0.34, D - 0.68, H), (-(hw - 0.17), 0.0, base_z + H * 0.5), wall_m)
    box("wall_ext_r", (0.34, D - 0.68, H), (hw - 0.17, 0.0, base_z + H * 0.5), wall_m)

    # Blue police stripe + white band + dark base on all fronts
    bv, bf, sv, sf, wv, wf = [], [], [], [], [], []
    stripe_z = base_z + 3.40
    # Base
    _append_box(sv, sf, 0.0, -(hd + 0.03), base_z + 0.42, W + 0.12, 0.07, 0.84, skip_face=("+Y", "-Z"))
    for sx in (-1.0, 1.0):
        _append_box(sv, sf, sx * 4.18, hd + 0.03, base_z + 0.42, 6.08, 0.07, 0.84, skip_face=("-Y", "-Z"))
        _append_box(sv, sf, sx * (hw + 0.03), 0.0, base_z + 0.42, 0.07, D + 0.12, 0.84,
                    skip_face=("-X" if sx > 0 else "+X", "-Z"))
    # Continuous blue police stripe
    for y_s, sk in ((hd + 0.035, "-Y"), (-(hd + 0.035), "+Y")):
        _append_box(bv, bf, 0.0, y_s, stripe_z, W + 0.14, 0.08, 0.56, skip_face=sk)
        _append_box(wv, wf, 0.0, y_s + (0.01 if y_s > 0 else -0.01), stripe_z - 0.31,
                    W + 0.14, 0.04, 0.08, skip_face=sk)
    for x_s, sk in ((hw + 0.035, "-X"), (-(hw + 0.035), "+X")):
        _append_box(bv, bf, x_s, 0.0, stripe_z, 0.08, D + 0.14, 0.56, skip_face=sk)
        _append_box(wv, wf, x_s + (0.01 if x_s > 0 else -0.01), 0.0, stripe_z - 0.31,
                    0.04, D + 0.14, 0.08, skip_face=sk)
    # Flat corner columns
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _append_box(sv, sf, sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5,
                        0.40, 0.40, H, skip_face="-Z")
    make_mesh("wall_ext_police_band", bv, bf, mat_ref=pol_blue)
    make_mesh("wall_ext_police_trim", sv, sf, mat_ref=base_m)
    make_mesh("wall_ext_police_pinstripe", wv, wf, mat_ref=white)

    # Glass double door with metal bar centred at x = 0 + back service door
    _double_door("wall_ext_main_door", 0.0, hd, base_z, 2.20, 2.48, +1.0,
                 glass_lit, metal_d, chrome, glass_m=glass_lit, kick_h=0.36, transom_h=0.34)
    _double_door("wall_ext_rear_door", 0.0, -hd, base_z, 1.50, 2.22, -1.0,
                 metal_d, metal_l, chrome, glass_m=None, kick_h=0.20, transom_h=0.0)

    # Canopy over the entrance (roof prefix for a clear cutaway)
    box("roof_police_canopy", (4.50, 1.48, 0.24), (0.0, hd + 0.74, base_z + 2.74), pol_blue)
    box("roof_police_canopy_trim", (4.62, 1.56, 0.07), (0.0, hd + 0.76, base_z + 2.60), white)
    for sx in (-1.92, 1.92):
        box(f"wall_ext_canopy_col_{'l' if sx < 0 else 'r'}", (0.18, 0.18, 2.62),
            (sx, hd + 1.32, base_z + 1.31), metal_d)

    # 3D police shield/star over the entrance (clearly visible above the canopy)
    sh_y = hd + 0.09
    sh_z = base_z + 3.92
    shield_pts = [(-0.62, sh_z + 0.54), (0.62, sh_z + 0.54), (0.56, sh_z - 0.14),
                  (0.0, sh_z - 0.62), (-0.56, sh_z - 0.14)]
    profile_y("wall_ext_badge_shield", shield_pts, 0.12, y_center=sh_y, mat_ref=pol_blue)
    profile_y("wall_ext_badge_rim", [(p[0] * 0.84, sh_z + (p[1] - sh_z) * 0.82) for p in shield_pts],
              0.10, y_center=sh_y + 0.06, mat_ref=badge_gold)
    # Simple central 3D 5-point star (2 crossed triangles + core)
    cyl("wall_ext_badge_star_core", 0.16, 0.10, (0.0, sh_y + 0.12, sh_z + 0.02),
        pol_blue, verts=6, rot=(math.pi * 0.5, 0.0, 0.0))
    for i in range(6):
        sa = math.radians(i * 60.0)
        rbox(f"wall_ext_badge_pt_{i}", (0.10, 0.07, 0.42),
             (math.sin(sa) * 0.18, sh_y + 0.11, sh_z + 0.02 + math.cos(sa) * 0.18),
             badge_gold, rot=(0.0, sa, 0.0))

    # Windows: left wing (-X) with cell bars; right wing (+X) office
    gv, gf, fv, ff, sv_w, sf_w, bar_v, bar_f = [], [], [], [], [], [], [], []
    # Left front (cells, taller and barred)
    for wx in (-5.20, -2.95):
        _add_window_to_batches(wx, hd, base_z + 2.25, 1.35, 1.05, "X", +1.0,
                               gv, gf, fv, ff, sv_w, sf_w, bar_v, bar_f, n_bars=4, muntins=False)
    # Right front (office)
    for wx in (2.95, 5.20):
        _add_window_to_batches(wx, hd, base_z + 1.85, 1.55, 1.45, "X", +1.0,
                               gv, gf, fv, ff, sv_w, sf_w, muntins=True)
    # Left side (-X: cell wing, barred!)
    for wy in (-2.90, 0.0, 2.90):
        _add_window_to_batches(-hw, wy, base_z + 2.25, 1.35, 1.00, "Y", -1.0,
                               gv, gf, fv, ff, sv_w, sf_w, bar_v, bar_f, n_bars=4, muntins=False)
    # Right side (+X: armoury/office)
    for wy in (-2.90, 0.0, 2.90):
        _add_window_to_batches(hw, wy, base_z + 1.90, 1.45, 1.35, "Y", +1.0,
                               gv, gf, fv, ff, sv_w, sf_w, bar_v, bar_f, n_bars=3, muntins=True)
    # Back (-Y)
    for wx in (-4.80, -2.40, 2.40, 4.80):
        _add_window_to_batches(wx, -hd, base_z + 2.10, 1.35, 1.05, "X", -1.0,
                               gv, gf, fv, ff, sv_w, sf_w, bar_v, bar_f, n_bars=3, muntins=False)
    make_mesh("wall_ext_win_glass", gv, gf, mat_ref=glass)
    make_mesh("wall_ext_win_frames", fv, ff, mat_ref=metal_d)
    make_mesh("wall_ext_win_sills", sv_w, sf_w, mat_ref=base_m)
    make_mesh("wall_ext_win_bars", bar_v, bar_f, mat_ref=cell_steel)

    # --- ROOF + POLICE SIGN + 2 ANTENNAS + AC (all roof*) ---
    par_z, cop_top = _parapet_roof(
        "roof_police", W + 0.52, D + 0.52, top_z, slab_t=0.30, par_h=0.50, par_t=0.28,
        roof_m=roof_m, par_m=wall_m, cop_m=base_m,
    )
    # Central top sign above the low roof wall
    box("roof_police_sign_frame", (6.20, 0.28, 1.04), (0.0, hd + 0.02, cop_top + 0.52), metal_d)
    box("roof_police_sign_face", (5.92, 0.34, 0.84), (0.0, hd + 0.04, cop_top + 0.52), pol_blue)
    _wall_quad("roof_police_sign_bar", 0.0, hd + 0.22, cop_top + 0.52, 4.60, 0.22, "X", +1.0, white)
    _wall_quad("roof_police_sign_accent", 0.0, hd + 0.228, cop_top + 0.28, 5.40, 0.12, "X", +1.0, badge_gold)
    # Roof access hatch + 2 AC units
    box("roof_police_hatch", (1.60, 1.40, 0.38), (0.0, -3.20, par_z + 0.19), metal_d)
    _rooftop_hvac("roof_police_ac_l", -3.90, -2.10, par_z, 1.65, 1.20, 0.78, metal_l, metal_d, twin_fans=False)
    _rooftop_hvac("roof_police_ac_r", 4.10, -2.20, par_z, 1.65, 1.20, 0.78, metal_l, metal_d, twin_fans=False)
    # 2 radio/communications antennas on the roof
    ax1, ay1 = -4.80, 2.20
    box("roof_police_ant1_base", (0.72, 0.72, 0.24), (ax1, ay1, par_z + 0.12), base_m)
    cyl("roof_police_ant1_mast", 0.065, 2.75, (ax1, ay1, par_z + 1.56), metal_l, verts=6)
    for cz in (1.30, 2.00, 2.55):
        box(f"roof_police_ant1_bar_{cz:.1f}", (0.95 - cz * 0.18, 0.04, 0.04),
            (ax1, ay1, par_z + cz), metal_d)
    cyl("roof_police_ant1_beacon", 0.075, 0.14, (ax1, ay1, par_z + 2.98), red_beacon, verts=6)

    ax2, ay2 = 4.90, 2.10
    box("roof_police_ant2_base", (0.58, 0.58, 0.22), (ax2, ay2, par_z + 0.11), base_m)
    cyl("roof_police_ant2_mast", 0.05, 1.95, (ax2, ay2, par_z + 1.15), metal_l, verts=6)
    cyl("roof_police_ant2_dish", 0.42, 0.10, (ax2, ay2 + 0.18, par_z + 1.55), white,
        verts=10, rot=(math.radians(72.0), 0.0, math.radians(-20.0)))

    # --- INTERIOR (clear cutaway: aisle >= 2.0 m, reception, 2 cells, armoury) ---
    # 1. Front reception counter (slightly right/left, leaving a clear central opening!)
    box("interior_reception_base", (2.80, 0.76, 1.00), (2.75, 2.35, fz + 0.50), wood_d)
    box("interior_reception_top", (2.94, 0.88, 0.08), (2.75, 2.35, fz + 1.04), white)
    box("interior_reception_stripe", (2.82, 0.04, 0.26), (2.75, 2.74, fz + 0.58), pol_blue)
    box("interior_reception_pc", (0.48, 0.06, 0.34), (2.55, 2.25, fz + 1.26), metal_d)
    # Waiting bench by the front right wall
    box("interior_wait_bench", (0.62, 2.15, 0.46), (6.30, 3.30, fz + 0.23), wood_d)

    # 2. TWO CELLS on the left (-X) with metal bars and bunk beds
    cw_v, cw_f = [], []
    # Central divider between the 2 cells (y = 0) and front left side wall (y = 3.2)
    _append_box(cw_v, cw_f, -4.45, 0.0, fz + 1.22, 4.70, 0.20, 2.44, skip_face="-Z")
    _append_box(cw_v, cw_f, -4.45, 3.20, fz + 1.22, 4.70, 0.20, 2.44, skip_face="-Z")
    make_mesh("interior_cell_walls", cw_v, cw_f, mat_ref=base_m)

    # Cell fronts with vertical metal bars (at x = -2.10) with 2 slightly open doors
    cb_v, cb_f = [], []
    # Horizontal frames
    for cy_min, cy_max in ((-4.90, -0.10), (0.10, 3.10)):
        c_mid = 0.5 * (cy_min + cy_max)
        c_len = cy_max - cy_min
        _append_box(cb_v, cb_f, -2.10, c_mid, fz + 2.38, 0.08, c_len, 0.08)
        _append_box(cb_v, cb_f, -2.10, c_mid, fz + 1.15, 0.06, c_len, 0.06)
        _append_box(cb_v, cb_f, -2.10, c_mid, fz + 0.08, 0.08, c_len, 0.16, skip_face="-Z")
        # Spaced vertical bars (leaves a clear 1.0 m door opening in each cell)
        y = cy_min + 0.22
        while y < cy_max - 0.14:
            if not (cy_max - 1.30 < y < cy_max - 0.35):
                _append_box(cb_v, cb_f, -2.10, y, fz + 1.22, 0.045, 0.045, 2.36, skip_face="-Z")
            y += 0.28
    make_mesh("interior_cell_bars", cb_v, cb_f, mat_ref=cell_steel)

    # Metal bunk beds in each of the 2 cells
    bf_v, bf_f, bm_v, bm_f = [], [], [], []
    for by in (-3.65, 1.55):
        bx = -5.65
        for dx in (-0.98, 0.98):
            for dy in (-0.42, 0.42):
                _append_box(bf_v, bf_f, bx + dx, by + dy, fz + 0.88, 0.06, 0.06, 1.76, skip_face="-Z")
        for bz in (0.44, 1.38):
            _append_box(bf_v, bf_f, bx, by, fz + bz, 2.02, 0.90, 0.07)
            _append_box(bm_v, bm_f, bx, by, fz + bz + 0.09, 1.90, 0.80, 0.12)
        # Bunk ladder
        _append_box(bf_v, bf_f, bx + 0.96, by + 0.44, fz + 0.92, 0.05, 0.05, 0.96)
        _append_box(bf_v, bf_f, bx + 0.62, by + 0.44, fz + 0.92, 0.05, 0.05, 0.96)
        # Small steel bench / toilet in the cell corner
        _append_cyl_z(bf_v, bf_f, -6.30, by + (1.20 if by < 0 else 1.05), fz + 0.22, 0.20, 0.44, seg=8)
    make_mesh("interior_cell_bunks_frame", bf_v, bf_f, mat_ref=cell_steel)
    make_mesh("interior_cell_bunks_mattress", bm_v, bm_f, mat_ref=mattress)

    # 3. ARMOURY / EVIDENCE ROOM on the right (+X, back) with a barred divider
    aw_v, aw_f, ac_v, ac_f = [], [], [], []
    # Low wall + upper bars at y = -0.35 (from x = 2.00 to 6.90) and left side at x = 2.00
    _append_box(aw_v, aw_f, 4.45, -0.35, fz + 0.52, 4.90, 0.18, 1.04, skip_face="-Z")
    _append_box(aw_v, aw_f, 2.00, -3.55, fz + 0.52, 0.18, 2.70, 1.04, skip_face="-Z")
    # Armoury divider bars
    _append_box(ac_v, ac_f, 4.45, -0.35, fz + 2.38, 4.90, 0.07, 0.08)
    x = 2.24
    while x <= 6.72:
        _append_box(ac_v, ac_f, x, -0.35, fz + 1.71, 0.04, 0.04, 1.34)
        x += 0.34
    _append_box(ac_v, ac_f, 2.00, -3.55, fz + 2.38, 0.07, 2.70, 0.08)
    y = -4.70
    while y <= -2.40:
        _append_box(ac_v, ac_f, 2.00, y, fz + 1.71, 0.04, 0.04, 1.34)
        y += 0.34
    make_mesh("interior_armory_wall", aw_v, aw_f, mat_ref=base_m)
    make_mesh("interior_armory_cage", ac_v, ac_f, mat_ref=cell_steel)

    # Weapons on a rack + evidence lockers + inspection table
    box("interior_armory_rack_base", (2.60, 0.52, 0.18), (4.60, -4.55, fz + 0.09), metal_d)
    box("interior_armory_rack_bar", (2.60, 0.12, 0.10), (4.60, -4.55, fz + 1.05), metal_d)
    rv_g, rf_g = [], []
    for i in range(5):
        _append_box(rv_g, rf_g, 3.65 + i * 0.46, -4.55, fz + 0.72, 0.08, 0.12, 1.12, skip_face="-Z")
    make_mesh("interior_armory_rifles", rv_g, rf_g, mat_ref=cell_steel)
    _cabinet("interior_evidence_locker_a", 6.38, -3.70, fz, 0.72, 0.90, 1.85, metal_l, chrome)
    _cabinet("interior_evidence_locker_b", 6.38, -2.55, fz, 0.72, 0.90, 1.85, metal_l, chrome)
    box("interior_evidence_table", (1.65, 0.78, 0.08), (4.30, -2.20, fz + 0.78), wood_d)
    for lx in (3.62, 4.98):
        for ly in (-2.50, -1.90):
            box(f"interior_ev_leg_{lx:.1f}_{ly:.1f}", (0.06, 0.06, 0.74), (lx, ly, fz + 0.37), metal_d)

    export_glb("police_station")


# ---------------------------------------------------------------------------
# 3. HOTEL — 2-storey city hotel (Tier 2, ~16.0 x 13.0 x 9.6 m)
# ---------------------------------------------------------------------------
def hotel():
    reset_scene()
    stucco = local_mat("hotel_stucco", "#9c8d7a", rough=0.88)
    stone_d = local_mat("hotel_stone_base", "#644e41", rough=0.88)
    burgundy = local_mat("hotel_burgundy", "#6e2e32", rough=0.72)
    carpet = local_mat("hotel_carpet", "#5c3035", rough=0.92)
    walnut = local_mat("hotel_walnut", "#4a3324", rough=0.68)
    brass = local_mat("hotel_brass", "#a48448", rough=0.38, metal=0.78)
    tile_l = local_mat("hotel_lobby_tile", "#b4ada0", rough=0.45)
    bed_sheet = local_mat("hotel_sheet", "#c2beb5", rough=0.88)
    roof_m = mat("roof_gray", "roof_gray")
    glass = mat("glass", "glass", rough=0.22)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.22)
    metal_d = mat("metal_dark", "metal_dark", rough=0.45, metal=0.65)
    metal_l = mat("metal", "metal", rough=0.48, metal=0.58)
    plant_m = mat("plant", "plant")
    conc_d = mat("concrete_dark", "concrete_dark")

    W, D = 14.0, 10.6
    H1, H2 = 3.90, 3.55
    H = H1 + H2  # 7.45 m
    base_z = 0.28
    top_z = base_z + H  # 7.73 m
    hw, hd = W * 0.5, D * 0.5

    # Slab + lobby floor + burgundy runner
    box("interior_slab", (W + 0.52, D + 0.52, base_z), (0.0, 0.0, base_z * 0.5), conc_d)
    box("interior_floor_tile", (W - 0.56, D - 0.56, 0.03), (0.0, 0.0, base_z + 0.015), tile_l)
    box("interior_floor_carpet", (2.60, 6.20, 0.018), (0.0, 1.90, base_z + 0.038), carpet)
    fz = base_z + 0.03

    # Elegant front steps under the entrance canopy
    _front_steps("stair_ext_hotel", 0.0, hd + 0.26, base_z,
                 width=4.60, run_total=0.92, n_steps=2,
                 stone_m=stone_d, rail_m=brass, cheek_w=0.0)

    # 2-storey outer walls (double entrance opening 2.40 m x 2.72 m at x = 0)
    wall_front("wall_ext_front", W, 0.34, H, base_z, stucco, hd - 0.17, 2.40, 2.72, 0.0)
    box("wall_ext_back", (W, 0.34, H), (0.0, -(hd - 0.17), base_z + H * 0.5), stucco)
    box("wall_ext_l", (0.34, D - 0.68, H), (-(hw - 0.17), 0.0, base_z + H * 0.5), stucco)
    box("wall_ext_r", (0.34, D - 0.68, H), (hw - 0.17, 0.0, base_z + H * 0.5), stucco)

    # Dark stone base (ground floor) + middle trim + flat corner columns
    tv, tf = [], []
    _append_box(tv, tf, 0.0, -(hd + 0.03), base_z + 0.52, W + 0.14, 0.08, 1.04, skip_face=("+Y", "-Z"))
    for sx in (-1.0, 1.0):
        _append_box(tv, tf, sx * 4.10, hd + 0.03, base_z + 0.52, 5.84, 0.08, 1.04, skip_face=("-Y", "-Z"))
        _append_box(tv, tf, sx * (hw + 0.03), 0.0, base_z + 0.52, 0.08, D + 0.14, 1.04,
                    skip_face=("-X" if sx > 0 else "+X", "-Z"))
        for sy in (-1.0, 1.0):
            _append_box(tv, tf, sx * (hw - 0.02), sy * (hd - 0.02), base_z + H * 0.5,
                        0.42, 0.42, H, skip_face="-Z")
    # Floor divider band (H1) and top trim (sides without overlapping corners!)
    for fz_b, bh in ((base_z + H1, 0.24), (top_z - 0.14, 0.28)):
        _append_box(tv, tf, 0.0, hd + 0.09, fz_b, W + 0.44, 0.22, bh, skip_face="-Y")
        _append_box(tv, tf, 0.0, -(hd + 0.09), fz_b, W + 0.44, 0.22, bh, skip_face="+Y")
        _append_box(tv, tf, -(hw + 0.09), 0.0, fz_b, 0.22, D - 0.04, bh, skip_face="+X")
        _append_box(tv, tf, hw + 0.09, 0.0, fz_b, 0.22, D - 0.04, bh, skip_face="-X")
    make_mesh("wall_ext_facade_trim", tv, tf, mat_ref=stone_d)

    # Glazed double entrance + back service door + side fire door (+X, floor 2)
    _double_door("wall_ext_main_door", 0.0, hd, base_z, 2.36, 2.68, +1.0,
                 glass_lit, walnut, brass, glass_m=glass_lit, kick_h=0.34, transom_h=0.40)
    _double_door("wall_ext_rear_door", 0.0, -hd, base_z, 1.40, 2.20, -1.0,
                 metal_d, metal_l, brass, glass_m=None, kick_h=0.20, transom_h=0.0)
    # Emergency door on the upper side (+X) leading to the fire escape stairs
    box("wall_ext_fire_door_frame", (0.14, 1.18, 2.18), (hw + 0.05, 1.60, base_z + H1 + 1.09), metal_d)
    box("wall_ext_fire_door_leaf", (0.08, 0.98, 2.02), (hw + 0.09, 1.60, base_z + H1 + 1.01), burgundy)

    # Elegant entrance canopy (dark roof + burgundy band + brass border)
    mq_z = base_z + 3.24
    box("roof_hotel_marquee_deck", (5.40, 2.15, 0.30), (0.0, hd + 1.075, mq_z), walnut)
    box("roof_hotel_marquee_valance", (5.54, 2.24, 0.24), (0.0, hd + 1.10, mq_z + 0.06), burgundy)
    mt_v, mt_f = [], []
    _append_box(mt_v, mt_f, 0.0, hd + 2.23, mq_z + 0.18, 5.62, 0.07, 0.08, skip_face="-Y")
    for sx in (-2.78, 2.78):
        _append_box(mt_v, mt_f, sx, hd + 1.10, mq_z + 0.18, 0.07, 2.28, 0.08)
    make_mesh("roof_hotel_marquee_trim", mt_v, mt_f, mat_ref=brass)
    for lx in (-1.50, 0.0, 1.50):
        box(f"roof_hotel_marquee_light_{lx:.1f}", (0.85, 0.42, 0.04), (lx, hd + 1.10, mq_z - 0.17), tile_l)
    # 2 elegant entrance pillars resting on the ground (z = 0..mq_z)
    for tag, sx in (("l", -2.25), ("r", 2.25)):
        box(f"wall_ext_marquee_base_{tag}", (0.44, 0.44, 0.46), (sx, hd + 1.88, 0.23), stone_d)
        cyl(f"wall_ext_marquee_col_{tag}", 0.12, mq_z - 0.56, (sx, hd + 1.88, 0.46 + (mq_z - 0.56) * 0.5),
            metal_d, verts=8)
        box(f"wall_ext_marquee_cap_{tag}", (0.36, 0.36, 0.14), (sx, hd + 1.88, mq_z - 0.18), brass)

    # Windows on both floors (front with 3 projecting balconies on the upper floor!)
    gv, gf, glv, glf, fv, ff, sv, sf = [], [], [], [], [], [], [], []
    lit_idx = {(0, 0), (1, 1), (1, 3), (1, 4)}
    # Front floor 1 (sides of the canopy)
    for i, wx in enumerate((-4.80, -2.95, 2.95, 4.80)):
        tgv, tgf = (glv, glf) if (0, i) in lit_idx else (gv, gf)
        _add_window_to_batches(wx, hd, base_z + 1.95, 1.25, 1.75, "X", +1.0,
                               tgv, tgf, fv, ff, sv, sf, muntins=False)
    # Front floor 2 (5 guest room windows; x=-4.4, 0.0, +4.4 with projecting balconies!)
    for i, wx in enumerate((-4.40, -2.20, 0.0, 2.20, 4.40)):
        tgv, tgf = (glv, glf) if (1, i) in lit_idx else (gv, gf)
        is_balc = wx in (-4.40, 0.0, 4.40)
        wh = 2.05 if is_balc else 1.55
        wz = base_z + H1 + (1.28 if is_balc else 1.72)
        _add_window_to_batches(wx, hd, wz, 1.25, wh, "X", +1.0,
                               tgv, tgf, fv, ff, sv, sf, muntins=True)
    # Side -X (both floors)
    for fl, fz_w in ((0, base_z + 1.95), (1, base_z + H1 + 1.70)):
        for wy in (-2.90, 0.0, 2.90):
            _add_window_to_batches(-hw, wy, fz_w, 1.25, 1.55, "Y", -1.0,
                                   gv, gf, fv, ff, sv, sf, muntins=False)
    # Side +X (leaves space at y=+1.60 floor 2 for the fire door)
    for wy in (-2.90, 0.0, 2.90):
        _add_window_to_batches(hw, wy, base_z + 1.95, 1.25, 1.55, "Y", +1.0,
                               gv, gf, fv, ff, sv, sf, muntins=False)
    for wy in (-3.10, -0.80):
        _add_window_to_batches(hw, wy, base_z + H1 + 1.70, 1.25, 1.55, "Y", +1.0,
                               gv, gf, fv, ff, sv, sf, muntins=False)
    # Back -Y (both floors)
    for fl, fz_w in ((0, base_z + 1.95), (1, base_z + H1 + 1.70)):
        for wx in (-4.40, -1.80, 1.80, 4.40):
            _add_window_to_batches(wx, -hd, fz_w, 1.25, 1.55, "X", -1.0,
                                   gv, gf, fv, ff, sv, sf, muntins=False)

    make_mesh("wall_ext_win_glass", gv, gf, mat_ref=glass)
    make_mesh("wall_ext_win_glass_lit", glv, glf, mat_ref=glass_lit)
    make_mesh("wall_ext_win_frames", fv, ff, mat_ref=walnut)
    make_mesh("wall_ext_win_sills", sv, sf, mat_ref=stone_d)

    # 3 PROJECTING BALCONIES on the upper front floor with railings
    bs_v, bs_f, br_v, br_f = [], [], [], []
    balc_z = base_z + H1 + 0.14
    for bx in (-4.40, 0.0, 4.40):
        bw, bd = 2.05, 0.88
        _append_box(bs_v, bs_f, bx, hd + bd * 0.5, balc_z, bw, bd, 0.16)
        # Support brackets under the balcony slab
        for sx in (-0.76, 0.76):
            _append_box(bs_v, bs_f, bx + sx, hd + bd * 0.34, balc_z - 0.19, 0.18, bd * 0.64, 0.22)
        # Dark iron railings (top rail + vertical posts)
        _append_box(br_v, br_f, bx, hd + bd - 0.05, balc_z + 0.96, bw, 0.06, 0.06)
        _append_box(br_v, br_f, bx - bw * 0.5 + 0.04, hd + bd * 0.5, balc_z + 0.96, 0.06, bd, 0.06)
        _append_box(br_v, br_f, bx + bw * 0.5 - 0.04, hd + bd * 0.5, balc_z + 0.96, 0.06, bd, 0.06)
        for i in range(5):
            rx = bx - bw * 0.44 + (bw * 0.88) * i / 4.0
            _append_box(br_v, br_f, rx, hd + bd - 0.05, balc_z + 0.52, 0.045, 0.045, 0.84, skip_face=("-Z", "+Z"))
        for sy in (0.0,):
            _append_box(br_v, br_f, bx - bw * 0.5 + 0.04, hd + bd * 0.5 + sy, balc_z + 0.52, 0.045, 0.045, 0.84, skip_face=("-Z", "+Z"))
            _append_box(br_v, br_f, bx + bw * 0.5 - 0.04, hd + bd * 0.5 + sy, balc_z + 0.52, 0.045, 0.045, 0.84, skip_face=("-Z", "+Z"))
    make_mesh("wall_ext_balconies_slab", bs_v, bs_f, mat_ref=stone_d)
    make_mesh("wall_ext_balconies_rails", br_v, br_f, mat_ref=metal_d)

    # --- OUTSIDE METAL FIRE ESCAPE STAIRS on the +X side (stair_ext_fire_*) ---
    fe_x = hw + 0.62
    fe_w = 1.12
    fe_top_z = base_z + H1
    fv_s, ff_s, fr_v, fr_f = [], [], [], []
    # Upper landing by the fire door (y = 0.7..2.5)
    _append_box(fv_s, ff_s, fe_x, 1.60, fe_top_z - 0.06, fe_w, 1.80, 0.12)
    # Ground landing (y = -4.2..-3.0)
    _append_box(fv_s, ff_s, fe_x, -3.55, 0.08, fe_w, 1.15, 0.16, skip_face="-Z")
    # Support posts down to z = 0 (no floating parts!)
    for py in (0.76, 2.44):
        _append_box(fr_v, fr_f, hw + 1.10, py, (fe_top_z + 0.92) * 0.5, 0.08, 0.08, fe_top_z + 0.92, skip_face="-Z")
        _append_box(fr_v, fr_f, hw + 0.12, py, fe_top_z * 0.5, 0.07, 0.07, fe_top_z, skip_face="-Z")
    # Upper landing railing
    _append_box(fr_v, fr_f, hw + 1.10, 1.60, fe_top_z + 0.92, 0.06, 1.78, 0.06)
    _append_box(fr_v, fr_f, hw + 1.10, 1.60, fe_top_z + 0.48, 0.05, 1.78, 0.05)
    _append_box(fr_v, fr_f, fe_x, 2.44, fe_top_z + 0.92, fe_w, 0.06, 0.06)
    # Steps of the downward flight in -Y (y = +0.70 -> -3.00)
    n_st = 14
    run_y = -3.70
    dy = run_y / n_st
    dz = (fe_top_z - 0.16) / n_st
    for i in range(n_st):
        sy = 0.70 + dy * (i + 0.5)
        sz = fe_top_z - dz * (i + 0.5) - 0.04
        _append_box(fv_s, ff_s, fe_x, sy, sz, fe_w - 0.08, abs(dy) * 0.92, 0.06)
    # Sloped side beams and outer handrail
    st_len = math.hypot(abs(run_y), fe_top_z - 0.16)
    st_ang = math.atan2(fe_top_z - 0.16, abs(run_y))
    for tag, sx in (("in", hw + 0.12), ("out", hw + 1.12)):
        rbox(f"stair_ext_fire_stringer_{tag}", (0.06, st_len, 0.16),
             (sx, 0.70 + run_y * 0.5, 0.16 + (fe_top_z - 0.16) * 0.5 - 0.06),
             metal_d, rot=(st_ang, 0.0, 0.0))
    rbox("stair_ext_fire_rail_out", (0.055, st_len, 0.055),
         (hw + 1.12, 0.70 + run_y * 0.5, 0.16 + (fe_top_z - 0.16) * 0.5 + 0.88),
         metal_d, rot=(st_ang, 0.0, 0.0))
    # Handrail posts along the flight
    for i in (0, 4, 8, 12, 14):
        py = 0.70 + dy * i
        pz = fe_top_z - dz * i
        _append_box(fr_v, fr_f, hw + 1.12, py, pz + 0.44, 0.05, 0.05, 0.88)
    make_mesh("stair_ext_fire_treads", fv_s, ff_s, mat_ref=metal_l)
    make_mesh("stair_ext_fire_frame", fr_v, fr_f, mat_ref=metal_d)

    # --- ROOF + LIFT ROOM + HOTEL SIGN + HVAC (all roof*) ---
    par_z, cop_top = _parapet_roof(
        "roof_hotel", W + 0.52, D + 0.52, top_z, slab_t=0.32, par_h=0.56, par_t=0.28,
        roof_m=roof_m, par_m=stucco, cop_m=stone_d,
    )
    # Lift room on top
    box("roof_hotel_elevator", (3.10, 2.75, 1.85), (-3.80, -2.10, par_z + 0.925), stucco)
    box("roof_hotel_elevator_cap", (3.34, 2.98, 0.16), (-3.80, -2.10, par_z + 1.93), stone_d)
    box("roof_hotel_elevator_door", (0.98, 0.08, 1.56), (-3.80, -0.71, par_z + 0.78), metal_d)
    # HVAC on the roof
    _rooftop_hvac("roof_hotel_hvac_a", 3.40, -1.90, par_z, 2.20, 1.45, 0.86, metal_l, metal_d, twin_fans=True)
    # HOTEL top sign
    box("roof_hotel_sign_frame", (5.80, 0.28, 1.18), (0.0, hd + 0.05, cop_top + 0.59), metal_d)
    box("roof_hotel_sign_face", (5.52, 0.34, 0.98), (0.0, hd + 0.07, cop_top + 0.59), burgundy)
    _wall_quad("roof_hotel_sign_bar", 0.0, hd + 0.25, cop_top + 0.62, 4.30, 0.28, "X", +1.0, brass)
    _wall_quad("roof_hotel_sign_sub", 0.0, hd + 0.25, cop_top + 0.32, 3.10, 0.12, "X", +1.0, tile_l)
    # Vertical side sign on the front left corner (roof* prefix)
    box("roof_hotel_blade_body", (0.44, 0.96, 3.20), (-(hw + 0.56), hd - 0.10, top_z - 1.50), burgundy)
    box("roof_hotel_blade_trim", (0.48, 1.02, 0.18), (-(hw + 0.56), hd - 0.10, top_z + 0.10), brass)
    box("roof_hotel_blade_bot", (0.48, 1.02, 0.18), (-(hw + 0.56), hd - 0.10, top_z - 3.10), brass)
    for sz in (-0.90, 0.30):
        box(f"roof_hotel_blade_mount_{sz:.1f}", (0.42, 0.18, 0.14),
            (-(hw + 0.21), hd - 0.10, top_z - 1.50 + sz), metal_d)

    # --- GROUND FLOOR INTERIOR (clear cutaway: lobby + reception + 2 suites!) ---
    # Dark walnut reception desk to the left of the entrance
    box("interior_reception_base", (3.60, 0.88, 1.02), (-3.75, 1.85, fz + 0.51), walnut)
    box("interior_reception_top", (3.78, 1.04, 0.10), (-3.75, 1.85, fz + 1.07), tile_l)
    box("interior_reception_brass", (3.46, 0.04, 0.12), (-3.75, 2.31, fz + 0.52), brass)
    box("interior_reception_keys", (2.10, 0.10, 0.92), (-4.00, 0.65, fz + 1.48), walnut)

    # Waiting room on the right (+X, +Y) with 2 sofas, coffee table and plant pot
    _sofa("interior_lounge_sofa_a", 4.35, 3.65, fz, 2.15, 0.78, math.pi, burgundy, walnut)
    _sofa("interior_lounge_sofa_b", 5.40, 2.10, fz, 1.80, 0.76, -math.pi * 0.5, burgundy, walnut)
    box("interior_coffee_table", (1.25, 0.72, 0.08), (4.10, 2.20, fz + 0.42), walnut)
    for lx in (3.60, 4.60):
        for ly in (1.92, 2.48):
            box(f"interior_ct_leg_{lx:.1f}_{ly:.1f}", (0.06, 0.06, 0.38), (lx, ly, fz + 0.19), brass)
    cyl("interior_lobby_pot", 0.34, 0.56, (2.35, 3.90, fz + 0.28), stone_d, verts=8)
    cone("interior_lobby_plant", 0.46, 0.16, 0.88, (2.35, 3.90, fz + 0.94), plant_m, verts=7)

    # 2 SUITE ROOMS on the ground floor (-Y) with a clear central aisle >= 2.0 m!
    sw_v, sw_f = [], []
    # Front wall of the suites (leaves a central aisle opening x ∈ [-1.10, +1.10] and 1.5 m doors!)
    _append_box(sw_v, sw_f, -4.85, -0.45, fz + 1.18, 3.70, 0.18, 2.36, skip_face="-Z")
    _append_box(sw_v, sw_f, 4.85, -0.45, fz + 1.18, 3.70, 0.18, 2.36, skip_face="-Z")
    _append_box(sw_v, sw_f, -1.18, -2.72, fz + 1.18, 0.18, 4.56, 2.36, skip_face="-Z")
    _append_box(sw_v, sw_f, 1.18, -2.72, fz + 1.18, 0.18, 4.56, 2.36, skip_face="-Z")
    make_mesh("interior_suite_partitions", sw_v, sw_f, mat_ref=stucco)

    # Hotel double beds + rugs + bedside tables in each suite
    for tag, sx in (("l", -4.40), ("r", 4.40)):
        box(f"interior_suite_rug_{tag}", (3.40, 2.90, 0.02), (sx, -2.85, fz + 0.01), carpet)
        box(f"interior_suite_bed_base_{tag}", (1.90, 2.15, 0.36), (sx, -3.55, fz + 0.18), walnut)
        box(f"interior_suite_bed_head_{tag}", (2.05, 0.12, 0.96), (sx, -4.64, fz + 0.48), walnut)
        box(f"interior_suite_bed_matt_{tag}", (1.82, 2.04, 0.22), (sx, -3.54, fz + 0.47), bed_sheet)
        box(f"interior_suite_bed_throw_{tag}", (1.86, 0.72, 0.25), (sx, -2.92, fz + 0.48), burgundy)
        for dx in (-0.48, 0.48):
            box(f"interior_suite_pillow_{tag}_{dx:.1f}", (0.68, 0.42, 0.14),
                (sx + dx, -4.28, fz + 0.64), bed_sheet)
        box(f"interior_suite_night_{tag}", (0.58, 0.48, 0.54),
            (sx + (-1.36 if sx < 0 else 1.36), -4.34, fz + 0.27), walnut)

    export_glb("hotel")


# ---------------------------------------------------------------------------
# 4. MUSEUM_GALLERY — Museum / art gallery (Tier 3, ~16.0 x 14.0 x 7.8 m)
# ---------------------------------------------------------------------------
def museum_gallery():
    reset_scene()
    travertine = local_mat("mus_travertine", "#c0bbb0", rough=0.84)
    granite_d = local_mat("mus_granite_dark", "#484c52", rough=0.78)
    gal_floor = local_mat("mus_gallery_floor", "#5d5b56", rough=0.35)
    gal_white = local_mat("mus_gallery_white", "#d1cec6", rough=0.88)
    banner_red = local_mat("mus_banner_burgundy", "#7a2a30", rough=0.82)
    banner_blue = local_mat("mus_banner_navy", "#264266", rough=0.82)
    gold = local_mat("mus_gold_trim", "#b69546", rough=0.38, metal=0.78)
    skylight_g = local_mat("mus_skylight_glass", "#5f8596", rough=0.14, alpha=0.52)
    frame_wood = local_mat("mus_frame_wood", "#6b4d2e", rough=0.56)
    art_red = local_mat("mus_art_red", "#8c3b31", rough=0.82)
    art_blue = local_mat("mus_art_blue", "#31546b", rough=0.82)
    art_ochre = local_mat("mus_art_ochre", "#b08e44", rough=0.82)
    art_sage = local_mat("mus_art_sage", "#4e6b4f", rough=0.82)
    glass = mat("glass", "glass", rough=0.20)
    glass_lit = mat("glass_lit", "glass_lit", rough=0.20)
    metal_d = mat("metal_dark", "metal_dark", rough=0.42, metal=0.65)
    metal_l = mat("metal", "metal", rough=0.48, metal=0.58)
    roof_m = mat("roof_gray", "roof_gray")
    velvet = local_mat("mus_velvet", "#60242a", rough=0.92)

    W, D, H = 15.2, 12.0, 5.30
    base_z = 0.56
    top_z = base_z + H  # 5.86 m
    hw, hd = W * 0.5, D * 0.5

    # Wide base + broad front steps (no flicker from overlapping faces!)
    box("interior_slab", (W + 0.56, D + 0.56, base_z), (0.0, 0.0, base_z * 0.5), granite_d)
    box("interior_portico_deck", (11.60, 0.44, base_z), (0.0, hd + 0.28 + 0.22, base_z * 0.5), granite_d)
    _front_steps("stair_ext_museum", 0.0, hd + 0.72, base_z,
                 width=8.60, run_total=1.52, n_steps=4,
                 stone_m=travertine, rail_m=metal_d, cheek_w=0.48)

    # Polished gallery floor with a light central strip
    box("interior_floor", (W - 0.64, D - 0.64, 0.03), (0.0, 0.0, base_z + 0.015), gal_floor)
    box("interior_floor_inlay", (3.60, D - 1.20, 0.016), (0.0, 0.0, base_z + 0.038), gal_white)
    fz = base_z + 0.03

    # Modern/neoclassical outer walls (front opening 2.64 m x 3.12 m at x = 0)
    wall_front("wall_ext_front", W, 0.36, H, base_z, travertine, hd - 0.18, 2.64, 3.12, 0.0)
    box("wall_ext_back", (W, 0.36, H), (0.0, -(hd - 0.18), base_z + H * 0.5), travertine)
    box("wall_ext_l", (0.36, D - 0.72, H), (-(hw - 0.18), 0.0, base_z + H * 0.5), travertine)
    box("wall_ext_r", (0.36, D - 0.72, H), (hw - 0.18, 0.0, base_z + H * 0.5), travertine)

    # Clean modern flat columns + granite base + top trim
    tv, tf = [], []
    _append_box(tv, tf, 0.0, -(hd + 0.03), base_z + 0.36, W + 0.18, 0.08, 0.72, skip_face=("+Y", "-Z"))
    for sx in (-1.0, 1.0):
        _append_box(tv, tf, sx * 4.46, hd + 0.03, base_z + 0.36, 6.28, 0.08, 0.72, skip_face=("-Y", "-Z"))
        _append_box(tv, tf, sx * (hw + 0.03), 0.0, base_z + 0.36, 0.08, D + 0.16, 0.72,
                    skip_face=("-X" if sx > 0 else "+X", "-Z"))
        for sy in (-1.0, 1.0):
            _append_box(tv, tf, sx * (hw - 0.02), sy * (hd - 0.02), base_z + (H - 0.32) * 0.5,
                        0.48, 0.48, H - 0.32, skip_face="-Z")
        for py in (-2.90, 0.0, 2.90):
            _append_box(tv, tf, sx * (hw + 0.05), py, base_z + (H - 0.32) * 0.5, 0.14, 0.46, H - 0.32,
                        skip_face=("-X" if sx > 0 else "+X", "-Z"))
    # Dark top trim (sides without overlapping corners!)
    for y_c, sk in ((hd + 0.10, "-Y"), (-(hd + 0.10), "+Y")):
        _append_box(tv, tf, 0.0, y_c, top_z - 0.16, W + 0.44, 0.24, 0.32, skip_face=sk)
    for x_c, sk in ((hw + 0.10, "-X"), (-(hw + 0.10), "+X")):
        _append_box(tv, tf, x_c, 0.0, top_z - 0.16, 0.24, D - 0.04, 0.32, skip_face=sk)
    make_mesh("wall_ext_stone_trim", tv, tf, mat_ref=granite_d)

    # 4 square front porch pillars
    pv, pf = [], []
    for px in (-4.80, -2.05, 2.05, 4.80):
        _append_box(pv, pf, px, hd + 0.46, base_z + H * 0.5, 0.60, 0.62, H, skip_face="-Z")
    make_mesh("wall_ext_portico_piers", pv, pf, mat_ref=travertine)

    # 2 VERTICAL BANNERS (burgundy on the left, navy blue on the right) hanging at the entrance
    for tag, bx, bm in (("l", -3.42, banner_red), ("r", 3.42, banner_blue)):
        by = hd + 0.44
        # Horizontal metal support bar + wall rods
        box(f"wall_ext_banner_rod_{tag}", (1.36, 0.07, 0.07), (bx, by, base_z + 4.46), gold)
        box(f"wall_ext_banner_br_{tag}", (0.10, 0.44, 0.08), (bx, hd + 0.22, base_z + 4.46), metal_d)
        # Cloth with a V-shaped cut at the bottom
        pts_b = [
            (bx - 0.56, base_z + 4.42),
            (bx + 0.56, base_z + 4.42),
            (bx + 0.56, base_z + 1.48),
            (bx, base_z + 1.88),
            (bx - 0.56, base_z + 1.48),
        ]
        profile_y(f"wall_ext_banner_{tag}", pts_b, 0.05, y_center=by, mat_ref=bm)
        # Gold diamond emblem on the front of the banner
        profile_y(f"wall_ext_banner_emblem_{tag}",
                  [(bx, base_z + 3.45), (bx + 0.28, base_z + 3.05),
                   (bx, base_z + 2.65), (bx - 0.28, base_z + 3.05)],
                  0.04, y_center=by + 0.035, mat_ref=gold)

    # Glazed double museum entrance + back exit
    _double_door("wall_ext_main_door", 0.0, hd, base_z, 2.60, 3.08, +1.0,
                 glass_lit, metal_d, gold, glass_m=glass_lit, kick_h=0.28, transom_h=0.50)
    _double_door("wall_ext_rear_door", 0.0, -hd, base_z, 1.80, 2.40, -1.0,
                 metal_d, metal_l, gold, glass_m=None, kick_h=0.22, transom_h=0.0)

    # Tall modern vertical windows
    gv, gf, fv, ff, sv, sf = [], [], [], [], [], []
    for wx in (-6.15, 6.15):
        _add_window_to_batches(wx, hd, base_z + 2.75, 1.05, 3.10, "X", +1.0,
                               gv, gf, fv, ff, sv, sf, muntins=False)
    for sx in (-1.0, 1.0):
        for wy in (-4.40, -1.45, 1.45, 4.40):
            _add_window_to_batches(sx * hw, wy, base_z + 2.95, 0.92, 3.20, "Y", sx,
                                   gv, gf, fv, ff, sv, sf, muntins=False)
    for wx in (-4.80, 4.80):
        _add_window_to_batches(wx, -hd, base_z + 2.95, 1.25, 3.00, "X", -1.0,
                               gv, gf, fv, ff, sv, sf, muntins=False)
    make_mesh("wall_ext_win_glass", gv, gf, mat_ref=glass)
    make_mesh("wall_ext_win_frames", fv, ff, mat_ref=metal_d)
    make_mesh("wall_ext_win_sills", sv, sf, mat_ref=granite_d)

    # --- FLAT ROOF + LARGE CENTRAL FACETED GLASS SKYLIGHT (roof*) ---
    par_z, _ = _parapet_roof(
        "roof_museum", W + 0.56, D + 0.56, top_z, slab_t=0.34, par_h=0.58, par_t=0.32,
        roof_m=roof_m, par_m=travertine, cop_m=granite_d,
    )
    # Central faceted skylight in a long pyramid with steel ribs
    sk_w, sk_d, sk_h = 9.40, 6.20, 1.38  # top ≈ 7.92 m
    sk_z0 = par_z + 0.36
    box("roof_museum_skylight_curb", (sk_w + 0.32, sk_d + 0.32, 0.36), (0.0, 0.0, par_z + 0.18), granite_d)
    tbox("roof_museum_skylight_glass", (sk_w, sk_d), (3.20, 0.24), sk_h, (0.0, 0.0, sk_z0), skylight_g)
    # Skylight ridge and metal ribs
    box("roof_museum_skylight_ridge", (3.32, 0.22, 0.12), (0.0, 0.0, sk_z0 + sk_h + 0.02), metal_d)
    for tag, sx in (("l", -1.0), ("r", 1.0)):
        # Sloped end edges
        p_len = math.hypot(sk_w * 0.5 - 1.60, sk_h) + 0.08
        p_ang = math.atan2(sk_h, sk_w * 0.5 - 1.60)
        rbox(f"roof_museum_skylight_hip_{tag}", (p_len, 0.12, 0.12),
             (sx * (1.60 + (sk_w * 0.5 - 1.60) * 0.5), 0.0, sk_z0 + sk_h * 0.5 + 0.03),
             metal_d, rot=(0.0, sx * p_ang, 0.0))
    # Side cross ribs (correct sign -sy * rib_ang to sit on the glass!)
    rib_len = math.hypot(sk_d * 0.5, sk_h) + 0.06
    rib_ang = math.atan2(sk_h, sk_d * 0.5)
    for rx in (-2.90, -1.45, 0.0, 1.45, 2.90):
        for sy in (-1.0, 1.0):
            rbox(f"roof_museum_skylight_rib_{rx:.1f}_{sy:.0f}", (0.10, rib_len, 0.10),
                 (rx, sy * sk_d * 0.25, sk_z0 + sk_h * 0.5 + 0.03),
                 metal_d, rot=(-sy * rib_ang, 0.0, 0.0))
    # Discreet HVAC in the back corners
    _rooftop_hvac("roof_museum_hvac_l", -5.80, -4.30, par_z, 1.50, 1.15, 0.72, metal_l, metal_d, twin_fans=False)
    _rooftop_hvac("roof_museum_hvac_r", 5.80, -4.30, par_z, 1.50, 1.15, 0.72, metal_l, metal_d, twin_fans=False)

    # --- INTERIOR (large, open hall, 2 dividers, 4 display stands, paintings!) ---
    # 2 freestanding display dividers with plenty of room to walk around
    dv, df = [], []
    _append_box(dv, df, -3.55, 0.15, fz + 1.28, 0.22, 4.20, 2.56, skip_face="-Z")
    _append_box(dv, df, 3.55, 0.15, fz + 1.28, 0.22, 4.20, 2.56, skip_face="-Z")
    make_mesh("interior_dividers", dv, df, mat_ref=gal_white)

    # 4 display stands with velvet tops and low-poly sculptures
    ped_coords = [(-1.85, 2.55), (1.85, 2.55), (-1.85, -2.65), (1.85, -2.65)]
    pd_v, pd_f, pv_v, pv_f = [], [], [], []
    for px, py in ped_coords:
        _append_box(pd_v, pd_f, px, py, fz + 0.50, 0.92, 0.92, 1.00, skip_face="-Z")
        _append_box(pd_v, pd_f, px, py, fz + 1.03, 1.02, 1.02, 0.08)
        _append_box(pv_v, pv_f, px, py, fz + 1.09, 0.84, 0.84, 0.05)
    make_mesh("interior_pedestals", pd_v, pd_f, mat_ref=gal_white)
    make_mesh("interior_pedestal_pads", pv_v, pv_f, mat_ref=velvet)

    # 4 different sculptures/relics on the display stands
    cyl("interior_exhibit_bust_base", 0.18, 0.26, (-1.85, 2.55, fz + 1.24), granite_d, verts=8)
    cone("interior_exhibit_bust_body", 0.24, 0.14, 0.50, (-1.85, 2.55, fz + 1.60), travertine, verts=8)
    cyl("interior_exhibit_bust_head", 0.13, 0.26, (-1.85, 2.55, fz + 1.94), travertine, verts=8)

    box("interior_exhibit_gold_stand", (0.28, 0.28, 0.16), (1.85, 2.55, fz + 1.19), granite_d)
    rbox("interior_exhibit_gold_relic", (0.42, 0.42, 0.42), (1.85, 2.55, fz + 1.60), gold,
         rot=(math.radians(35.0), math.radians(45.0), 0.0))

    cyl("interior_exhibit_vase_a", 0.24, 0.36, (-1.85, -2.65, fz + 1.29), banner_red, verts=10)
    cone("interior_exhibit_vase_b", 0.24, 0.12, 0.34, (-1.85, -2.65, fz + 1.64), banner_red, verts=10)
    cyl("interior_exhibit_vase_rim", 0.15, 0.10, (-1.85, -2.65, fz + 1.84), gold, verts=10)

    cyl("interior_exhibit_monolith", 0.20, 0.82, (1.85, -2.65, fz + 1.52), granite_d, verts=6)
    box("interior_exhibit_vitrine", (0.64, 0.64, 0.94), (1.85, -2.65, fz + 1.58), skylight_g)

    # Minimal gallery benches on the central axis
    box("interior_bench_center", (0.68, 2.30, 0.46), (0.0, 0.0, fz + 0.23), frame_wood)
    box("interior_bench_pad", (0.62, 2.24, 0.08), (0.0, 0.0, fz + 0.49), velvet)
    # Small ticket desk by the right entrance
    box("interior_ticket_desk", (2.10, 0.72, 0.96), (5.20, 3.85, fz + 0.48), granite_d)
    box("interior_ticket_top", (2.22, 0.82, 0.08), (5.20, 3.85, fz + 1.00), gal_white)

    # Large picture frames hung on the inner walls and dividers!
    def painting(tag, x, y, z, w, h, along, side, canvas_m):
        fw, fd = 0.08, 0.07
        if along == "X":
            box(f"interior_painting_frame_{tag}", (w + fw * 2, fd, h + fw * 2), (x, y, z), frame_wood)
            _wall_quad(f"interior_painting_art_{tag}", x, y + side * (fd * 0.5 + 0.008), z, w, h, "X", side, canvas_m)
        else:
            box(f"interior_painting_frame_{tag}", (fd, w + fw * 2, h + fw * 2), (x, y, z), frame_wood)
            _wall_quad(f"interior_painting_art_{tag}", x + side * (fd * 0.5 + 0.008), y, z, w, h, "Y", side, canvas_m)

    # Central dividers (visible from both sides!)
    painting("div_la", -3.40, 0.15, fz + 1.48, 2.20, 1.38, "Y", +1.0, art_red)
    painting("div_lb", -3.70, 0.15, fz + 1.48, 2.20, 1.38, "Y", -1.0, art_blue)
    painting("div_ra", 3.40, 0.15, fz + 1.48, 2.20, 1.38, "Y", -1.0, art_ochre)
    painting("div_rb", 3.70, 0.15, fz + 1.48, 2.20, 1.38, "Y", +1.0, art_sage)
    # Back and side inner walls
    painting("back_l", -3.80, -(hd - 0.42), fz + 2.20, 2.60, 1.55, "X", +1.0, art_blue)
    painting("back_r", 3.80, -(hd - 0.42), fz + 2.20, 2.60, 1.55, "X", +1.0, art_red)
    painting("side_l", -(hw - 0.42), 0.15, fz + 2.20, 2.30, 1.48, "Y", +1.0, art_ochre)
    painting("side_r", hw - 0.42, 0.15, fz + 2.20, 2.30, 1.48, "Y", -1.0, art_sage)

    export_glb("museum_gallery")


# ---------------------------------------------------------------------------
BUILDERS = {
    "bank": bank,
    "police_station": police_station,
    "hotel": hotel,
    "museum_gallery": museum_gallery,
}

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv if argv else list(BUILDERS.keys())
    for n in names:
        if n not in BUILDERS:
            raise SystemExit(f"Unknown building: {n}")
        BUILDERS[n]()
    print("[zm] civic and luxury buildings finished")
