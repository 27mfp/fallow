"""Shared library for generating low-poly assets for Fallow.

Conventions:
- 1 Blender unit = 1 metre, origin at the centre of the base, z=0 at ground level.
- Model front faces +Y (doors/windows on the +Y side).
- Flat shading, Principled BSDF with base colour and high roughness, no textures.
- Building roofs are separate objects whose names start with "roof".
"""
import bpy
import bmesh
import math
import os
import sys

OUT_DIR = os.path.join(os.getcwd(), "assets", "models")
if os.path.dirname(os.path.dirname(os.path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import glb_optimize

# ---------------------------------------------------------------------------
# Dark palette (RGB hex)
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
    "wood_weathered": "695846",
    "brick":          "8a5a44",
    "brick_dark":     "6e4634",
    "brick_light":    "9e6d56",
    "metal":          "6d7278",
    "metal_dark":     "3a3d40",
    "gutter":         "45494e",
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
    "amber":          "c47a28",
    "chrome_worn":    "9fa4a8",
    "interior_dark":  "17191b",
    "ember":          "b83a1a",
    "chem_glass":     "6a9aa0",
}

# ---------------------------------------------------------------------------
# Scene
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
    glb_optimize.optimize_file(path)
    tris = count_tris()
    print(f"[zm] {name}.glb  tris={tris}")
    return path

# ---------------------------------------------------------------------------
# Primitives (apply transforms; scene origin = centre of the base)
# ---------------------------------------------------------------------------
def _finish(obj, mat_ref, rot_z=0.0):
    obj.rotation_euler[2] = rot_z
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat_ref:
        obj.data.materials.append(mat_ref)
    return obj

def box(name, size, loc, mat_ref=None, rot_z=0.0):
    """Box: size=(x,y,z) in metres, loc = centre of the box."""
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
    """Triangular prism (two-sided roof). size=(X width, Y depth, height).
    Ridge along the Y axis, centred at the top. loc = centre of the base."""
    a, b, h = size[0] / 2.0, size[1] / 2.0, size[2]
    cx, cy, cz = loc
    verts = [
        (-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0),   # base
        (0, -b, h), (0, b, h),                            # ridge
    ]
    faces = [
        (0, 3, 2, 1),      # bottom
        (1, 2, 5, 4),      # +X roof slope
        (3, 0, 4, 5),      # -X roof slope
        (0, 1, 4),         # front roof end
        (2, 3, 5),         # back roof end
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


def make_mesh(name, verts, faces, mat_ref=None, loc=(0.0, 0.0, 0.0),
              rot=(0.0, 0.0, 0.0), triangulate_ngons=False):
    """Creates a mesh object from vertices/faces with consistent normals and flat shading."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if triangulate_ngons:
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat_ref:
        o.data.materials.append(mat_ref)
    return o


def rbox(name, size, loc, mat_ref=None, rot=(0.0, 0.0, 0.0)):
    """Box with any XYZ rotation (size=(x,y,z), loc=centre)."""
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    verts = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    return make_mesh(name, verts, faces, mat_ref=mat_ref, loc=loc, rot=rot)


def tbox(name, bottom_size, top_size, height, loc, mat_ref=None,
         top_offset=(0.0, 0.0), rot=(0.0, 0.0, 0.0)):
    """Rectangular pyramid with a flat top. loc = centre of the base; top_offset = (dx, dy) of the top."""
    bx, by = bottom_size[0] / 2.0, bottom_size[1] / 2.0
    tx, ty = top_size[0] / 2.0, top_size[1] / 2.0
    ox, oy = top_offset
    verts = [
        (-bx, -by, 0.0), (bx, -by, 0.0), (bx, by, 0.0), (-bx, by, 0.0),
        (-tx + ox, -ty + oy, height), (tx + ox, -ty + oy, height),
        (tx + ox, ty + oy, height), (-tx + ox, ty + oy, height),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    return make_mesh(name, verts, faces, mat_ref=mat_ref, loc=loc, rot=rot)


def profile_x(name, points_yz, width_x, x_center=0.0, mat_ref=None,
              rot=(0.0, 0.0, 0.0)):
    """Extrudes a 2D polygon (Y, Z) along X around x_center."""
    n = len(points_yz)
    hx = width_x / 2.0
    if any(rot):
        cy = sum(p[0] for p in points_yz) / n
        cz = sum(p[1] for p in points_yz) / n
        loc = (x_center, cy, cz)
        pts = [(y - cy, z - cz) for y, z in points_yz]
    else:
        loc = (x_center, 0.0, 0.0)
        pts = points_yz
    verts = [(-hx, y, z) for y, z in pts] + [(hx, y, z) for y, z in pts]
    faces = [
        tuple(range(n - 1, -1, -1)),
        tuple(range(n, 2 * n)),
    ]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return make_mesh(name, verts, faces, mat_ref=mat_ref, loc=loc, rot=rot,
                     triangulate_ngons=True)


def profile_y(name, points_xz, length_y, y_center=0.0, mat_ref=None,
              rot=(0.0, 0.0, 0.0)):
    """Extrudes a 2D polygon (X, Z) along Y around y_center."""
    n = len(points_xz)
    hy = length_y / 2.0
    if any(rot):
        cx = sum(p[0] for p in points_xz) / n
        cz = sum(p[1] for p in points_xz) / n
        loc = (cx, y_center, cz)
        pts = [(x - cx, z - cz) for x, z in points_xz]
    else:
        loc = (0.0, y_center, 0.0)
        pts = points_xz
    verts = [(x, -hy, z) for x, z in pts] + [(x, hy, z) for x, z in pts]
    faces = [
        tuple(range(n - 1, -1, -1)),
        tuple(range(n, 2 * n)),
    ]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return make_mesh(name, verts, faces, mat_ref=mat_ref, loc=loc, rot=rot,
                     triangulate_ngons=True)

# ---------------------------------------------------------------------------
# Building parts
# ---------------------------------------------------------------------------
def wall_front(name, width, thick, height, base_z, mat_ref, y,
               door_w=1.0, door_h=2.1, door_x=0.0):
    """Front wall (+Y) in the X plane, with a door opening. y = Y coordinate of the centre."""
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
    """Window: thin glass box set into a wall. along='X' means the wall runs parallel to X."""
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

def flat_roof(name, w, d, thick, top_z, mat_ref, inset=0.0, loc=(0.0, 0.0)):
    """Flat roof slab (separate 'roof_*' object). loc=(x, y) optional."""
    return box(name, (w - inset, d - inset, thick),
               (loc[0], loc[1], top_z + thick / 2.0), mat_ref)
