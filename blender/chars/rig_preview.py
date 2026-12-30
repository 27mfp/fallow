"""Renderiza frames de animação (câmara isométrica) para revisão visual.

Uso:
    blender --background --python blender/chars/rig_preview.py -- survivor:Walk:1,6,11,16 survivor:Attack:4,8 ...
    (sem argumentos: conjunto por defeito -> /tmp/opencode/zm_anim_<char>_<clip>_<f>.png)

Importa os GLB finais de assets/models/, aplica a action e renderiza cada frame
com câmara ortográfica isométrica, chão e luz solar (Cycles CPU).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "assets", "models")
DST = "/tmp/opencode"

DEFAULT = [
    "survivor:Walk:1,6,11,16", "survivor:Attack:4,8",
    "zombie_a:Walk:1,11", "zombie_a:Attack:8",
    "zombie_b:Walk:6", "zombie_c:Walk:1,11",
    "raider:Walk:6,11", "raider:Attack:8",
    "trader:Walk:6", "scavenger:Walk:6",
    "boss:Walk:1,11", "boss:Attack:4,8",
]


def setup_scene():
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    floor = bpy.context.active_object
    m = bpy.data.materials.new("floor")
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.10, 0.11, 0.10, 1)
    bsdf.inputs["Roughness"].default_value = 0.95
    floor.data.materials.append(m)
    bpy.ops.object.light_add(type="SUN", location=(4, -6, 10))
    sun = bpy.context.active_object
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(50), math.radians(8), math.radians(35))
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.32, 0.35, 0.38, 1)
    bg.inputs[1].default_value = 0.9
    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.9
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    # isométrica: frente-direita, ~35° de elevação
    target = Vector((0, 0, 0.95))
    cam.location = target + Vector((4.2, -4.2, 3.4))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.cycles.device = "CPU"
    sc.render.resolution_x = 420
    sc.render.resolution_y = 480
    sc.view_settings.view_transform = "Standard"
    return sc


def render(job, sc):
    char, clip, frames = job.split(":")
    for f in frames.split(","):
        f = int(f)
        for o in list(bpy.data.objects):
            if o.type in ("ARMATURE", "MESH") and o.name != "Plane":
                bpy.data.objects.remove(o, do_unlink=True)
        for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions):
            for d in list(coll):
                if d.users == 0:
                    coll.remove(d)
        bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, char + ".glb"))
        arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        ad = arm.animation_data
        if ad:
            for tr in ad.nla_tracks:
                tr.mute = True
            ad.action = bpy.data.actions[clip]
        sc.frame_set(f)
        bpy.context.view_layer.update()
        sc.render.filepath = os.path.join(DST, f"zm_anim_{char}_{clip}_{f:02d}.png")
        bpy.ops.render.render(write_still=True)
        print("[zm-prev]", sc.render.filepath)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    jobs = argv or DEFAULT
    sc = setup_scene()
    for job in jobs:
        render(job, sc)


if __name__ == "__main__":
    main()
