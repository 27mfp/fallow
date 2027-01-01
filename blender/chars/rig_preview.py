"""Renders the final character GLBs in Cycles for visual review.

Usage (from zona-morta/):
    blender --background --python blender/chars/rig_preview.py -- survivor:Walk:1,6,11,16 boss:Attack:4,7
    blender --background --python blender/chars/rig_preview.py -- survivor_male:Idle:0@policia:155
    blender --background --python blender/chars/rig_preview.py -- sheets

Format: `character:clip:frames[@outfit][:angle]`. Without `sheets`, joins the
panels into /tmp/opencode/zm_preview.png. `sheets` builds the contact sheets for batch 20.
Requires ImageMagick.
"""
import math
import os
import subprocess
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODELS = os.path.join(ROOT, "assets", "models")
SHEETS = os.path.join(ROOT, "gallery", "renders", "lote20_personagens_opus")
TMP = "/tmp/opencode"

BODY = {"body_head", "body_torso", "body_arms", "body_legs"}
# The same outfits as the `Provador` fitting room in gallery/gallery.js.
OUTFITS = {
    "base": BODY | {"underwear", "hair_default"},
    "civil": BODY | {"head_cap", "top_tshirt", "pants_jeans", "shoes_sneakers", "bag_small"},
    "policia": BODY | {"head_beanie", "face_sunglasses", "top_jacket", "vest_rig", "waist_belt", "waist_pouch",
                       "pants_police", "shoes_boots", "bag_medium"},
    "tatico": BODY | {"head_hat", "face_mask", "top_jacket", "vest_armor", "waist_belt", "waist_pouch",
                      "waist_holster", "pants_police", "shoes_boots", "bag_large"},
    "sobretudo": BODY | {"hair_default", "top_coat", "pants_jeans", "shoes_boots", "waist_belt", "waist_holster",
                         "bag_small"},
    "calcas": BODY | {"underwear", "hair_default", "pants_jeans"},
    "rig_tshirt": BODY | {"head_hat", "face_sunglasses", "top_tshirt", "vest_armor", "pants_jeans", "shoes_boots",
                          "waist_belt", "waist_holster"},
}


def material(name, rgb):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = .95
    return m


def setup(samples):
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.context.active_object.data.materials.append(material("chao", (.105, .112, .118)))
    bpy.context.active_object.name = "Plane"

    def light(kind, energy, loc, target=(0, 0, 1), size=0):
        data = bpy.data.lights.new("luz", kind)
        data.energy = energy
        if kind == "SUN":
            data.angle = math.radians(4)
        else:
            data.size = size
        o = bpy.data.objects.new("luz", data)
        o.location = loc
        o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(o)
        return o
    rig = bpy.data.objects.new("luzes", None)
    bpy.context.collection.objects.link(rig)
    # The studio rotates with the camera: the visible face is always well lit.
    for o in (light("SUN", 3.4, (-3.4, -5, 6.5)), light("AREA", 95, (4.2, -3.4, 2.2), size=3.5),
              light("AREA", 150, (1.4, 4.4, 3.4), size=2.5)):
        o.parent = rig
    world = bpy.data.worlds.new("w")
    sc.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (.30, .33, .37, 1)
    bg.inputs[1].default_value = .8
    data = bpy.data.cameras.new("cam")
    data.type = "ORTHO"
    cam = bpy.data.objects.new("cam", data)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"
    return sc, cam, rig


def load(name):
    for o in list(bpy.data.objects):
        if o.type in ("ARMATURE", "MESH") and o.name != "Plane":
            bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions):
        for d in list(coll):
            if not d.users:
                coll.remove(d)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, name + ".glb"))
    return next(o for o in bpy.data.objects if o.type == "ARMATURE")


def pose(arm, clip, frame, outfit=None):
    for tr in arm.animation_data.nla_tracks:
        tr.mute = True
    action = bpy.data.actions[clip]
    arm.animation_data.action = action
    if action.slots and arm.animation_data.action_slot is None:
        arm.animation_data.action_slot = action.slots[0]
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name != "Plane" and o.parent == arm:
            o.hide_render = outfit is not None and o.name not in OUTFITS[outfit]
        elif o.type == "MESH" and o.name != "Plane":
            o.hide_render = True
    bpy.context.scene.frame_set(frame)


def aim(cam, rig, angle, height=.95, scale=2.2, elev=.30):
    a = math.radians(angle)
    d = Vector((math.sin(a), -math.cos(a), elev)).normalized()
    cam.location = Vector((0, 0, height)) + d * 8
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale
    rig.rotation_euler = (0, 0, a)


def montage(tiles, columns, path):
    args = []
    for label, tile in tiles:
        args += ["-label", label, tile] if label else [tile]
    subprocess.run(["magick", "montage", "-font", "Adwaita-Sans", "-pointsize", "20", "-background", "#1d2126",
                    "-fill", "#ebe8dc", *args, "-tile", f"{columns}x", "-geometry", "+4+6", path], check=True)
    print("[sheet]", path)


class Studio:
    def __init__(self, width, height, samples):
        self.sc, self.cam, self.rig = setup(samples)
        self.sc.render.resolution_x, self.sc.render.resolution_y = width, height
        self.name, self.arm, self.count = None, None, 0

    def shot(self, name, clip, frame, angle, outfit=None, **view):
        if name != self.name:
            self.arm, self.name = load(name), name
        pose(self.arm, clip, frame, outfit)
        aim(self.cam, self.rig, angle, **view)
        self.count += 1
        path = os.path.join(TMP, f"zm_tile_{os.getpid()}_{self.count:03d}.png")
        self.sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        return path


HUMANS = ("survivor", "raider", "trader", "scavenger")
INFECTED = ("zombie_a", "zombie_b", "zombie_c", "boss")


def sheets(only):
    os.makedirs(SHEETS, exist_ok=True)

    def out(name):
        return os.path.join(SHEETS, name + ".png")
    st = Studio(500, 780, 16)
    everyone = HUMANS + INFECTED
    view = dict(height=1.08, scale=2.55, elev=.24)
    for sheet, angle in (("chars_8_front", 28), ("chars_8_back", 152)):
        if not only or sheet in only:
            montage([(c, st.shot(c, "Idle", 0, angle, **view)) for c in everyone], 8, out(sheet))
    st.sc.render.resolution_x, st.sc.render.resolution_y = 640, 720
    for sheet, chars in (("anims_humans", HUMANS), ("anims_infected", INFECTED)):
        if only and sheet not in only:
            continue
        tiles = []
        for clip, frame, angle in (("Idle", 12, 28), ("Walk", 0, 62), ("Attack", None, 58)):
            for c in chars:
                f = frame if frame is not None else 7 if c == "boss" else 6
                tiles.append((f"{c}  /  {clip}", st.shot(c, clip, f, angle, height=1.0, scale=2.7, elev=.24)))
        montage(tiles, 4, out(sheet))
    pair = (("survivor_male", "Masculino"), ("survivor_female", "Feminino"))
    st.sc.render.resolution_x, st.sc.render.resolution_y = 520, 760
    if not only or "survivors_modular_base" in only:
        montage([(f"{label} · {side}", st.shot(c, "Idle", 0, a, "base", height=.90, scale=2.02, elev=.2))
                 for c, label in pair for a, side in ((28, "frente"), (152, "trás"))], 4, out("survivors_modular_base"))
    if not only or "survivors_modular_outfits" in only:
        montage([(f"{label} · {title}", st.shot(c, clip, f, a, o, height=.94, scale=2.2, elev=.24))
                 for c, label in pair for title, o, clip, f, a in (
                     ("Base (Nu)", "base", "Idle", 0, 28), ("Civil", "civil", "Idle", 0, 28),
                     ("Polícia", "policia", "Idle", 0, 28), ("Tático Completo (Walk)", "tatico", "Walk", 0, 56))],
                4, out("survivors_modular_outfits"))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(TMP, exist_ok=True)
    if argv and argv[0] == "sheets":
        return sheets(argv[1:])
    opts = {a.split("=")[0]: a.split("=")[1] for a in argv if "=" in a}
    st = Studio(int(opts.get("w", 420)), int(opts.get("h", 600)), int(opts.get("spp", 10)))
    tiles = []
    for job in (a for a in argv if "=" not in a):
        name, clip, frames, *angle = job.split(":")
        frames, _, outfit = frames.partition("@")
        if name.startswith("survivor_"):
            outfit = outfit or "base"
        for f in map(int, frames.split(",")):
            for a in (angle[0].split(",") if angle else ["32"]):
                tiles.append((f"{name} {clip} {f} {outfit}", st.shot(
                    name, clip, f, float(a), outfit or None, height=float(opts.get("z", .95)),
                    scale=float(opts.get("scale", 2.3)), elev=float(opts.get("elev", .3)))))
    montage(tiles, int(opts.get("cols", 6)), opts.get("out", os.path.join(TMP, "zm_preview.png")))


if __name__ == "__main__":
    main()
