"""Biblioteca partilhada para gerar assets low-poly da Zona Morta.

Convenções:
- 1 unidade Blender = 1 metro, origem no centro da base, z=0 no chão.
- Frente do modelo virada para +Y (portas/montra no lado +Y).
- Flat shading, Principled BSDF com cor base e roughness alto, sem texturas.
- Telhados dos edifícios são objetos separados com nome a começar por "roof".
"""
import bpy
import bmesh
import math
import os

OUT_DIR = os.path.join(os.getcwd(), "assets", "models")

# ---------------------------------------------------------------------------
# Paleta sombria (hex RGB)
# ---------------------------------------------------------------------------
def _rgb(hexcolor):
    h = hexcolor.lstrip("#")
    return (int(h[0:2], 16) / 255.0,
            int(h[2:4], 16) / 255.0,
            int(h[4:6], 16) / 255.0, 1.0)

C = {
    "concrete":       "8a8d8f",
    "concrete_dark":  "5f6265",
    "asphalt":        "3d4043",
    "wood":           "7a5a3a",
    "wood_dark":      "5b4229",
    "wood_light":     "9a7a4f",
    "brick":          "8a5a44",
    "brick_dark":     "6e4634",
    "metal":          "6d7278",
    "metal_dark":     "3a3d40",
    "metal_rust":     "8a4f2d",
    "rust_dark":      "6b3a20",
    "glass":          "2b3d4a",
    "glass_lit":      "4a5d55",
    "moss":           "5a6b3f",
    "green_cross":    "4a7a52",
    "red_cross":      "9b3a34",
    "sign_blue":      "3a4a5f",
    "roof_gray":      "55585c",
    "roof_rust":      "74452a",
    "barn_red":       "7a4438",
    "soil":           "4a3826",
    "plant":          "5d7042",
    "tire":           "232527",
    "white_off":      "b8bab6",
    "black_matte":    "222426",
    "yellow_faded":   "a08a3f",
    "tarp":           "4f5850",
}

# ---------------------------------------------------------------------------
# Cena
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(name, key, rough=0.85, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = _rgb(C[key])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return m

def count_tris():
    total = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            total += len(o.data.loop_triangles)
    return total

def export_glb(name):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")
    tris = count_tris()
    print(f"[zm] {name}.glb  tris={tris}")
    return path

# ---------------------------------------------------------------------------
# Primitivas (aplicam transformações; origem da cena = centro da base)
# ---------------------------------------------------------------------------
def _finish(obj, mat_ref, rot_z=0.0):
    obj.rotation_euler[2] = rot_z
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat_ref:
        obj.data.materials.append(mat_ref)
    return obj

def box(name, size, loc, mat_ref=None, rot_z=0.0):
    """Caixa: size=(x,y,z) em metros, loc = centro da caixa."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    return _finish(o, mat_ref, rot_z)

def cyl(name, r, depth, loc, mat_ref=None, verts=10, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat_ref:
        o.data.materials.append(mat_ref)
    return o

def cone(name, r1, r2, depth, loc, mat_ref=None, verts=10, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2,
                                    depth=depth, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat_ref:
        o.data.materials.append(mat_ref)
    return o

def wedge(name, size, loc, mat_ref=None, rot_z=0.0):
    """Prisma triangular (telhado de duas águas). size=(largura X, profundidade Y, altura).
    Crista ao longo do eixo Y, no topo centro. loc = centro da base."""
    a, b, h = size[0] / 2.0, size[1] / 2.0, size[2]
    cx, cy, cz = loc
    verts = [
        (-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0),   # base
        (0, -b, h), (0, b, h),                            # crista
    ]
    faces = [
        (0, 3, 2, 1),      # fundo
        (1, 2, 5, 4),      # água +X
        (3, 0, 4, 5),      # água -X
        (0, 1, 4),         # empena frente
        (2, 3, 5),         # empena trás
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(vx + cx, vy + cy, vz + cz) for vx, vy, vz in verts], [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    if mat_ref:
        o.data.materials.append(mat_ref)
    if rot_z:
        o.rotation_euler[2] = rot_z
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return o

# ---------------------------------------------------------------------------
# Peças de edifício
# ---------------------------------------------------------------------------
def wall_front(name, width, thick, height, base_z, mat_ref, y,
               door_w=1.0, door_h=2.1, door_x=0.0):
    """Parede frontal (+Y) no plano X, com vão de porta. y = coordenada Y do centro."""
    left_w = (door_x - door_w / 2.0) - (-width / 2.0)
    right_w = (width / 2.0) - (door_x + door_w / 2.0)
    if left_w > 0.01:
        box(name + "_seg_l", (left_w, thick, height),
            ((-width / 2.0 + door_x - door_w / 2.0) / 2.0, y, base_z + height / 2.0), mat_ref)
    if right_w > 0.01:
        box(name + "_seg_r", (right_w, thick, height),
            ((door_x + door_w / 2.0 + width / 2.0) / 2.0, y, base_z + height / 2.0), mat_ref)
    if height - door_h > 0.01:
        box(name + "_lintel", (door_w, thick, height - door_h),
            (door_x, y, base_z + door_h + (height - door_h) / 2.0), mat_ref)

def window(name, x, y, z_center, w=1.0, h=0.9, along="X", glass=None, frame=None):
    """Janela: caixa de vidro fina embutida numa parede. along='X' parede paralela a X."""
    if along == "X":
        if frame:
            box(name + "_frame", (w + 0.12, 0.14, h + 0.12), (x, y, z_center), frame)
        box(name + "_glass", (w, 0.08, h), (x, y, z_center), glass)
    else:
        if frame:
            box(name + "_frame", (0.14, w + 0.12, h + 0.12), (x, y, z_center), frame)
        box(name + "_glass", (0.08, w, h), (x, y, z_center), glass)

def door(name, x, y, w=1.0, h=2.1, mat_ref=None, thick=0.1):
    box(name, (w, thick, h), (x, y, h / 2.0), mat_ref)

def flat_roof(name, w, d, thick, top_z, mat_ref, inset=0.0):
    """Laje de telhado plano (objeto separado 'roof_*')."""
    return box(name, (w - inset, d - inset, thick),
               (0, 0, top_z + thick / 2.0), mat_ref)
