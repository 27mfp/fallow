"""Gera os props de mundo da Zona Morta: blender --background --python blender/world/gen_props.py

Origem no centro da base (z=0). Frente dos objetos orientáveis (bancos, sinais,
bombas) virada para +Y.
"""
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402
from lib import reset_scene, mat, export_glb, box, cyl, cone  # noqa: E402

HALF_PI = math.pi / 2


def tbox(name, size, loc, mat_ref, rot=(0.0, 0.0, 0.0)):
    """Caixa com rotação arbitrária (aplica transformações)."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat_ref:
        o.data.materials.append(mat_ref)
    return o


def branch(name, base, rot, length, r, mat_ref, verts=6):
    """Cilindro fino (ramo) que parte de 'base' na direção de 'rot'."""
    e = Euler(rot, "XYZ")
    off = e.to_matrix() @ Vector((0, 0, length / 2.0))
    c = Vector(base) + off
    return cyl(name, r, length, tuple(c), mat_ref, verts=verts, rot=rot)


# ---------------------------------------------------------------------------
def dead_tree_a():
    reset_scene()
    bark = mat("bark", "wood_dark", rough=0.95)
    bark_l = mat("bark_light", "wood", rough=0.95)
    cone("trunk", 0.30, 0.12, 4.2, (0, 0, 2.1), bark, verts=7)
    branch("branch_a", (0.04, 0, 2.3), (0, 0.95, 0), 1.6, 0.075, bark)
    branch("branch_b", (-0.04, 0.02, 2.8), (0, -0.9, 0.5), 1.4, 0.07, bark_l)
    branch("branch_c", (0, 0.03, 3.2), (0.85, 0, 0.4), 1.3, 0.06, bark)
    branch("branch_d", (0, -0.03, 3.5), (-0.8, 0.2, 0), 1.1, 0.055, bark_l)
    branch("twig_a", (0.72, 0, 3.35), (0.3, 0.6, 0.5), 0.8, 0.04, bark)
    branch("twig_b", (-0.75, 0.1, 3.35), (0.6, -0.4, 0.2), 0.7, 0.035, bark_l)
    export_glb("dead_tree_a")


def dead_tree_b():
    reset_scene()
    bark = mat("bark", "wood_dark", rough=0.95)
    bark_l = mat("bark_light", "wood", rough=0.95)
    cone("trunk", 0.38, 0.2, 2.6, (0, 0, 1.3), bark, verts=7)
    branch("fork_a", (0.0, 0.0, 2.1), (0.45, 0.5, 0), 2.5, 0.13, bark)
    branch("fork_b", (-0.05, 0.0, 2.1), (-0.4, -0.55, 0), 2.1, 0.12, bark_l)
    branch("twig_a", (0.95, -0.95, 3.9), (0.2, -0.7, 0.3), 1.0, 0.05, bark)
    branch("twig_b", (-0.9, 0.7, 3.65), (0.7, 0.5, 0), 0.9, 0.05, bark_l)
    branch("twig_c", (0.05, 0.05, 2.4), (1.0, 0, 0.2), 0.9, 0.05, bark)
    export_glb("dead_tree_b")


def lamp_post():
    reset_scene()
    metal = mat("metal_dark", "metal_dark", rough=0.7, metal=0.3)
    lamp = mat("lamp", "white_off", rough=0.25)
    cyl("base", 0.2, 0.3, (0, 0, 0.15), metal, verts=8)
    cyl("pole", 0.085, 5.2, (0, 0, 2.6), metal, verts=8)
    box("arm", (0.1, 1.25, 0.1), (0, 0.55, 5.12), metal)
    box("head", (0.36, 0.62, 0.16), (0, 1.12, 5.02), metal)
    box("bulb", (0.28, 0.5, 0.07), (0, 1.12, 4.92), lamp)
    export_glb("lamp_post")


def fence_segment():
    reset_scene()
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    for x in (-0.95, 0.95):
        box(f"post_{x}", (0.09, 0.09, 1.3), (x, 0, 0.65), wood_d)
    box("rail_top", (1.95, 0.05, 0.12), (0, 0, 0.98), wood)
    box("rail_mid", (1.95, 0.05, 0.12), (0, 0, 0.55), wood)
    box("rail_low", (1.95, 0.05, 0.1), (0, 0, 0.2), wood)
    export_glb("fence_segment")


def barrel():
    reset_scene()
    body = mat("body", "metal_rust", rough=0.9, metal=0.2)
    dark = mat("dark", "rust_dark", rough=0.9, metal=0.2)
    cap = mat("cap", "metal_dark", rough=0.7, metal=0.3)
    cyl("drum", 0.3, 0.92, (0, 0, 0.46), body, verts=12)
    cyl("rib_a", 0.315, 0.06, (0, 0, 0.3), dark, verts=12)
    cyl("rib_b", 0.315, 0.06, (0, 0, 0.62), dark, verts=12)
    cyl("cap", 0.07, 0.04, (0.14, 0.08, 0.93), cap, verts=8)
    export_glb("barrel")


def crate():
    reset_scene()
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    box("body", (1.0, 1.0, 0.9), (0, 0, 0.45), wood)
    for x in (-0.46, 0.46):
        for y in (-0.46, 0.46):
            box(f"post_{x}_{y}", (0.1, 0.1, 0.94), (x, y, 0.47), wood_d)
    box("rim_bottom", (1.04, 1.04, 0.08), (0, 0, 0.06), wood_d)
    box("rim_top", (1.04, 1.04, 0.08), (0, 0, 0.86), wood_d)
    box("plank_front", (0.94, 0.04, 0.14), (0, 0.51, 0.45), wood_d, rot_z=0.0)
    export_glb("crate")


def dumpster():
    reset_scene()
    body = mat("body", "moss", rough=0.9, metal=0.15)
    dark = mat("dark", "metal_dark", rough=0.8, metal=0.3)
    lid = mat("lid", "concrete_dark", rough=0.85, metal=0.2)
    tire = mat("tire", "tire", rough=0.95)
    box("body", (1.8, 1.1, 1.0), (0, 0, 0.62), body)
    box("lid_a", (0.9, 1.16, 0.08), (-0.46, 0, 1.17), lid)
    tbox("lid_b", (0.9, 1.16, 0.08), (0.5, 0, 1.24), lid, rot=(0, -0.28, 0))
    for x in (-0.6, 0.6):
        box(f"rib_{x}", (0.12, 0.06, 0.86), (x, 0.57, 0.62), dark)
    for x in (-0.68, 0.68):
        for y in (-0.42, 0.42):
            cyl(f"wheel_{x}_{y}", 0.12, 0.09, (x, y, 0.12), tire,
                verts=8, rot=(HALF_PI, 0, 0))
    export_glb("dumpster")


def bench():
    reset_scene()
    wood = mat("wood", "wood")
    wood_l = mat("wood_light", "wood_light")
    metal = mat("metal_dark", "metal_dark", rough=0.7, metal=0.3)
    box("seat", (1.8, 0.5, 0.08), (0, 0, 0.45), wood)
    box("seat_slat", (1.8, 0.16, 0.03), (0, 0.1, 0.5), wood_l)
    tbox("back", (1.8, 0.08, 0.46), (0, -0.26, 0.79), wood, rot=(-0.15, 0, 0))
    for x in (-0.75, 0.75):
        box(f"leg_{x}", (0.08, 0.48, 0.44), (x, 0, 0.22), metal)
        box(f"back_post_{x}", (0.07, 0.07, 0.5), (x, -0.25, 0.68), metal)
    export_glb("bench")


def generator():
    reset_scene()
    metal = mat("metal_dark", "metal_dark", rough=0.7, metal=0.3)
    paint = mat("paint", "yellow_faded", rough=0.75, metal=0.1)
    rust = mat("rust", "metal_rust", rough=0.9, metal=0.2)
    dark = mat("dark", "black_matte", rough=0.85)
    box("frame", (1.3, 0.75, 0.12), (0, 0, 0.06), metal)
    box("body", (1.2, 0.65, 0.75), (0, 0, 0.5), paint)
    box("grille", (0.55, 0.04, 0.42), (-0.28, 0.33, 0.52), dark)
    box("panel", (0.34, 0.06, 0.3), (0.34, 0.34, 0.55), dark)
    cyl("tank", 0.18, 0.9, (-0.05, 0, 0.97), rust, verts=10, rot=(0, HALF_PI, 0))
    cyl("exhaust", 0.05, 0.55, (0.48, -0.22, 1.05), metal, verts=8)
    for x in (-0.5, 0.5):
        cyl(f"wheel_{x}", 0.15, 0.08, (x, -0.4, 0.15), dark,
            verts=8, rot=(0, HALF_PI, 0))
    export_glb("generator")


def water_collector():
    reset_scene()
    body = mat("body", "sign_blue", rough=0.85, metal=0.15)
    metal = mat("metal", "metal", rough=0.7, metal=0.3)
    dark = mat("dark", "metal_dark", rough=0.7, metal=0.3)
    wood = mat("wood", "wood")
    box("pallet", (0.85, 0.85, 0.08), (0, 0, 0.04), wood)
    cyl("drum", 0.32, 0.95, (0, 0, 0.555), body, verts=12)
    cyl("rib_a", 0.335, 0.05, (0, 0, 0.85), dark, verts=12)
    cyl("rib_b", 0.335, 0.05, (0, 0, 0.4), dark, verts=12)
    cone("funnel", 0.5, 0.14, 0.32, (0, 0, 1.19), metal, verts=12)
    cyl("tap", 0.035, 0.2, (0, 0.4, 0.28), dark, verts=6, rot=(HALF_PI, 0, 0))
    export_glb("water_collector")


def gpu_rig():
    reset_scene()
    frame = mat("frame", "metal_dark", rough=0.6, metal=0.4)
    shelf = mat("shelf", "metal", rough=0.7, metal=0.3)
    gpu = mat("gpu", "black_matte", rough=0.6)
    fan = mat("fan", "concrete_dark", rough=0.6)
    led = mat("led", "plant", rough=0.4)
    for x in (-0.36, 0.36):
        for y in (-0.28, 0.28):
            box(f"post_{x}_{y}", (0.06, 0.06, 1.38), (x, y, 0.69), frame)
    for z in (0.3, 0.75, 1.2):
        box(f"shelf_{z}", (0.78, 0.62, 0.05), (0, 0, z), shelf)
        gz = z + 0.025 + 0.09
        box(f"gpu_{z}", (0.56, 0.28, 0.14), (0, 0.05, gz), gpu)
        for x in (-0.14, 0.14):
            cyl(f"fan_{z}_{x}", 0.095, 0.03, (x, 0.2, gz), fan,
                verts=8, rot=(HALF_PI, 0, 0))
        box(f"led_{z}", (0.4, 0.02, 0.03), (0, 0.2, gz + 0.085), led)
    export_glb("gpu_rig")


def workbench():
    reset_scene()
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    wood_l = mat("wood_light", "wood_light")
    metal = mat("metal", "metal", rough=0.6, metal=0.4)
    dark = mat("dark", "metal_dark", rough=0.7, metal=0.3)
    box("top", (2.0, 0.8, 0.09), (0, 0, 0.92), wood_l)
    for x in (-0.92, 0.92):
        for y in (-0.33, 0.33):
            box(f"leg_{x}_{y}", (0.1, 0.1, 0.88), (x, y, 0.44), wood_d)
    box("shelf", (1.78, 0.62, 0.05), (0, 0, 0.3), wood)
    box("backboard", (1.9, 0.05, 0.6), (0, -0.38, 1.28), wood_d)
    box("vise_body", (0.22, 0.3, 0.18), (-0.68, 0.12, 1.05), metal)
    box("vise_jaw", (0.24, 0.1, 0.22), (-0.68, 0.3, 1.07), dark)
    box("toolbox", (0.45, 0.25, 0.22), (0.55, -0.15, 1.08), dark)
    export_glb("workbench")


def garden_plot():
    reset_scene()
    wood = mat("wood", "wood")
    soil = mat("soil", "soil", rough=0.98)
    plant = mat("plant", "plant", rough=0.9)
    stem = mat("stem", "moss", rough=0.9)
    for y in (-0.54, 0.54):
        box(f"frame_y_{y}", (2.0, 0.12, 0.3), (0, y, 0.15), wood)
    for x in (-0.94, 0.94):
        box(f"frame_x_{x}", (0.12, 0.96, 0.3), (x, 0, 0.15), wood)
    box("soil", (1.76, 0.96, 0.24), (0, 0, 0.12), soil)
    for ix, x in enumerate((-0.55, 0.0, 0.55)):
        for iy, y in enumerate((-0.3, 0.0, 0.3)):
            box(f"stem_{ix}_{iy}", (0.06, 0.06, 0.14), (x, y, 0.31), stem)
            box(f"plant_{ix}_{iy}", (0.2, 0.2, 0.2), (x, y, 0.46), plant, rot_z=0.4 * (ix + iy))
    export_glb("garden_plot")


def radio():
    reset_scene()
    dark = mat("dark", "black_matte", rough=0.7)
    metal = mat("metal", "metal", rough=0.6, metal=0.4)
    panel = mat("panel", "metal_dark", rough=0.6, metal=0.3)
    white = mat("white", "white_off", rough=0.5)
    box("body", (0.5, 0.28, 0.22), (0, 0, 0.11), dark)
    box("front", (0.44, 0.04, 0.17), (0, 0.145, 0.115), panel)
    cyl("dial", 0.05, 0.03, (-0.13, 0.17, 0.115), white, verts=8, rot=(HALF_PI, 0, 0))
    box("speaker", (0.2, 0.02, 0.12), (0.08, 0.165, 0.115), metal)
    box("handle", (0.3, 0.05, 0.04), (0, 0, 0.25), metal)
    cyl("antenna", 0.014, 0.95, (0.2, -0.06, 0.68), metal, verts=6, rot=(0, 0.16, 0))
    export_glb("radio")


def safe():
    reset_scene()
    dark = mat("dark", "metal_dark", rough=0.65, metal=0.4)
    door_m = mat("door", "metal", rough=0.6, metal=0.4)
    white = mat("white", "white_off", rough=0.5)
    box("body", (0.7, 0.65, 0.75), (0, 0, 0.375), dark)
    box("door", (0.62, 0.06, 0.67), (0, 0.335, 0.375), door_m)
    cyl("dial", 0.09, 0.05, (0.12, 0.39, 0.45), white, verts=10, rot=(HALF_PI, 0, 0))
    box("handle", (0.05, 0.07, 0.26), (-0.14, 0.39, 0.38), dark)
    box("hinge_a", (0.05, 0.08, 0.12), (-0.31, 0.36, 0.6), dark)
    box("hinge_b", (0.05, 0.08, 0.12), (-0.31, 0.36, 0.16), dark)
    export_glb("safe")


def chest():
    reset_scene()
    wood = mat("wood", "wood")
    wood_d = mat("wood_dark", "wood_dark")
    metal = mat("metal", "metal", rough=0.6, metal=0.4)
    box("base", (0.95, 0.55, 0.42), (0, 0, 0.21), wood)
    tbox("lid", (0.99, 0.59, 0.14), (0, 0.01, 0.5), wood_d, rot=(0.16, 0, 0))
    for x in (-0.36, 0.36):
        box(f"band_{x}", (0.07, 0.57, 0.44), (x, 0, 0.21), metal)
    box("latch", (0.12, 0.05, 0.15), (0, 0.29, 0.43), metal)
    export_glb("chest")


def loot_bag():
    reset_scene()
    bag = mat("bag", "tarp", rough=0.9)
    strap = mat("strap", "black_matte", rough=0.9)
    metal = mat("metal", "metal", rough=0.6, metal=0.4)
    box("body", (0.85, 0.42, 0.36), (0, 0, 0.2), bag)
    for x in (-0.44, 0.44):
        cyl(f"end_{x}", 0.19, 0.14, (x, 0, 0.2), bag, verts=10, rot=(0, HALF_PI, 0))
    for x in (-0.2, 0.2):
        box(f"strap_{x}", (0.07, 0.44, 0.38), (x, 0, 0.2), strap)
    box("handle", (0.32, 0.06, 0.05), (0, 0, 0.41), strap)
    box("zip", (0.68, 0.05, 0.025), (0, 0, 0.385), metal)
    export_glb("loot_bag")


def street_sign():
    reset_scene()
    metal = mat("metal", "metal", rough=0.7, metal=0.3)
    blue = mat("blue", "sign_blue", rough=0.7)
    white = mat("white", "white_off", rough=0.7)
    cyl("base", 0.12, 0.1, (0, 0, 0.05), metal, verts=8)
    cyl("pole", 0.05, 2.8, (0, 0, 1.4), metal, verts=8)
    box("plate_main", (0.68, 0.05, 0.46), (0, 0.06, 2.45), blue)
    box("plate_arrow", (0.5, 0.02, 0.09), (0, 0.09, 2.45), white)
    box("plate_arrow2", (0.34, 0.02, 0.06), (-0.05, 0.09, 2.32), white)
    box("plate_low", (0.46, 0.05, 0.3), (0, 0.06, 1.95), white)
    export_glb("street_sign")


if __name__ == "__main__":
    for fn in (dead_tree_a, dead_tree_b, lamp_post, fence_segment, barrel, crate,
               dumpster, bench, generator, water_collector, gpu_rig, workbench,
               garden_plot, radio, safe, chest, loot_bag, street_sign):
        fn()
    print("[zm] props concluídos")
