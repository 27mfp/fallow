"""Renderiza frames de animação (câmara isométrica) para revisão visual.

Uso:
    blender --background --python blender/chars/rig_preview.py -- survivor:Walk:1,6,11,16 survivor:Attack:4,8 ...
    blender --background --python blender/chars/rig_preview.py -- sheets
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
    sc.cycles.samples = 6
    sc.cycles.use_denoising = True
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


def sheets(sc):
    """Pranchas de revisão a partir dos GLB reimportados. Requer ImageMagick."""
    import subprocess
    directory = os.path.join(ROOT, "gallery", "renders", "lote12_personagens_articulados")
    os.makedirs(directory, exist_ok=True)
    humans = ["survivor", "raider", "trader", "scavenger"]
    infected = ["zombie_a", "zombie_b", "zombie_c", "boss"]
    for title, chars, poses in (
        ("chars_anatomy_front", humans + infected, [("Idle", 1, 24)]),
        ("chars_anatomy_back", humans + infected, [("Idle", 1, 155)]),
        ("anims_articulated_humans", humans, [("Idle", 12, 30), ("Walk", 18, 66), ("Attack", 7, 53)]),
        ("anims_articulated_infected", infected, [("Idle", 12, 30), ("Walk", 18, 66), ("Attack", 7, 53)]),
    ):
        files = []
        sc.render.resolution_x = 450 if len(chars) == 8 else 640
        sc.render.resolution_y = 600
        sc.camera.data.ortho_scale = 2.56 * max(1, sc.render.resolution_x / sc.render.resolution_y)
        for clip, f, angle in poses:
            a = math.radians(angle)
            direction = Vector((math.sin(a), -math.cos(a), .23))
            sc.camera.location = Vector((0, 0, 1.06)) + direction * 6
            sc.camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
            for char in chars:
                render(f"{char}:{clip}:{f}", sc)
                files.extend(["-label", char + "   /   " + clip, sc.render.filepath])
        subprocess.run(["magick", "montage", "-font", "Adwaita-Sans", "-pointsize", "19",
                        "-background", "#202428", "-fill", "#e7e5d9", *files,
                        "-tile", f"{len(chars)}x", "-geometry", "+2+5",
                        os.path.join(directory, title + ".png")], check=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    jobs = argv or DEFAULT
    os.makedirs(DST, exist_ok=True)
    sc = setup_scene()
    if argv == ["sheets"]:
        return sheets(sc)
    for job in jobs:
        render(job, sc)


if __name__ == "__main__":
    main()
