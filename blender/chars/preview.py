"""Contact sheet de pre-visualizacao (opcional, nao faz parte do pipeline).

Uso: blender --background --python blender/chars/preview.py -- /tmp/opencode/zm_preview.png
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "assets", "models")

ROWS = [
    ("zm_chars", ["survivor", "zombie_a", "zombie_b", "zombie_c", "raider", "trader", "scavenger", "boss"], 1.45, 0.0),
    ("zm_weapons", ["pistol", "rifle", "shotgun", "melee_axe", "knife"], 0.9, 90.0),
    ("zm_items1", ["medkit", "bandage", "ammo_box", "backpack", "food_can", "water_bottle"], 0.55, 0.0),
    ("zm_items2", ["book", "key", "gpu", "laptop", "crypto_coin", "drug_plant", "drug_pack",
                   "flashlight", "battery", "tire", "fuel_can", "scrap_parts"], 0.6, 0.0),
]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    tag = argv[0] if argv else "zm_chars"
    out = argv[1] if len(argv) > 1 else f"/tmp/opencode/{tag}.png"
    names, step, yaw = next((n, s, r) for t, n, s, r in ROWS if t == tag)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    span = step * (len(names) - 1)
    x0 = -span / 2.0
    for i, n in enumerate(names):
        p = os.path.join(OUT, n + ".glb")
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=p)
        for o in bpy.data.objects:
            if o not in before and o.parent is None:
                o.location = Vector((x0 + i * step, 0.0, 0.0))
                o.rotation_mode = "XYZ"
                o.rotation_euler = (0, 0, math.radians(yaw))

    # chao
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    floor = bpy.context.active_object
    m = bpy.data.materials.new("floor")
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.09, 0.10, 0.09, 1)
    bsdf.inputs["Roughness"].default_value = 0.95
    floor.data.materials.append(m)

    # luz
    bpy.ops.object.light_add(type="SUN", location=(4, -6, 10))
    sun = bpy.context.active_object
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(45), math.radians(10), math.radians(25))
    world = bpy.context.scene.world or bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.35, 0.38, 0.42, 1)
    bg.inputs[1].default_value = 0.9

    # camera
    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    import mathutils
    dist = (span + max(1.2, span * 0.12)) / 0.70
    cam.location = (0, -dist * 1.0, dist * 0.50)
    target = Vector((0, 0, 0.75 if tag == "zm_chars" else 0.15))
    d = target - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 45
    bpy.context.scene.camera = cam

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.cycles.device = "CPU"
    sc.render.resolution_x = 1800
    sc.render.resolution_y = 900
    sc.render.filepath = out
    sc.view_settings.view_transform = "Standard"
    bpy.ops.render.render(write_still=True)
    print("[zm] preview em", out)


if __name__ == "__main__":
    main()
