"""Gera os oito personagens articulados e os três clips a 24 fps."""
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate as G  # noqa: E402  (paleta, primitivas, Builder, build_*)

OUT = G.OUT
FPS = 24
CHARS = ("survivor", "zombie_a", "zombie_b", "zombie_c", "raider", "trader", "scavenger", "boss")


def build_armature(b):
    arm = bpy.data.armatures.new(b.name + "_rig")
    obj = bpy.data.objects.new(arm.name, arm)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    scale = 1.22 if b.name == "boss" else 1
    joints = {
        "Root": ((0, 0, 0), (0, 0, .1), None),
        "Hips": ((0, 0, .94), (0, 0, 1.03), "Root"),
        "Spine": ((0, 0, 1.03), (0, 0, 1.21), "Hips"),
        "Chest": ((0, 0, 1.21), (0, 0, 1.52), "Spine"),
        "Head": ((0, 0, 1.52), (0, 0, 1.77), "Chest"),
        **b.joints,
    }
    # entities.ts coloca o punho a 57 cm da origem no eixo local Y.
    elbow, wrist, _ = joints["Forearm.R"]
    axis = (wrist - elbow).normalized()
    palm = wrist + axis * .047
    joints["Arm.R"] = palm - axis * (.57 / scale), palm, "Forearm.R"
    for name, (head, tail, parent) in joints.items():
        bone = arm.edit_bones.new(name)
        bone.head = Vector(head) * scale
        bone.tail = Vector(tail) * scale
        if parent:
            bone.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def bind(b, mesh, arm):
    for (start, name), (end, _) in zip(b.parts, b.parts[1:] + [(len(b.verts), None)]):
        if start < end:
            group = mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
            group.add(list(range(start, end)), 1, "REPLACE")
    mesh.parent = arm
    mesh.modifiers.new("Armature", "ARMATURE").object = arm


def sample(name, clip, t):
    """Ângulos relativos ao pai, nos eixos da pose de repouso, em graus."""
    infected = name.startswith("zombie")
    fast = name == "zombie_c"
    heavy = name in ("boss", "zombie_b")
    walk = clip == "Walk"
    phase = math.tau * t
    sway = math.sin(phase)
    breath = sway if clip == "Idle" else 0
    wind = hit = 0
    if clip == "Attack":
        # Preparação lenta, impacto no fotograma 7, recuperação amortecida.
        wind = math.sin(math.pi * t * 1.75) ** 2 if t < 4/7 else 0
        if t >= .5:
            hit = math.cos(math.pi * (t - .5)) ** 2
        else:
            hit = max(0, (t - 2/7) / (1.5/7)) ** 2
    twist = (7 * math.cos(phase) if walk else 0)
    lean = {"zombie_a": 10, "zombie_b": 21, "zombie_c": 24, "boss": 8, "raider": 5}.get(name, 2)
    bend = lean + (3 if heavy else 1.4)*breath - 9*wind + (21 if heavy else 12)*hit
    turn = (9 if infected else 24) * (wind - hit)
    pose = {
        "Hips": (0, (2 if walk else 1)*sway, twist),
        "Spine": (bend*.45, 0, turn*.35),
        "Chest": (bend*.55, (4 if infected else 1)*breath, turn*.65 - 2*twist),
        "Head": (-bend*.65, -2*breath, twist - turn*.6),
    }
    for side, k in ((-1, "L"), (1, "R")):
        p = (t + (.5 if side < 0 else 0)) % 1
        stride = {"zombie_a": .74, "zombie_b": .62, "zombie_c": 1.34, "boss": .8}.get(name, 1)
        if infected and not fast and side < 0:
            stride *= .57
        swing = stride * math.cos(math.tau*p) if walk else 0
        knee = 5 + 6*hit
        if walk:
            knee += stride * (43 * max(0, -math.sin(math.tau*p))**2 +
                              9 * max(0, math.sin(math.tau*p))**2)
        pose["Thigh."+k] = (-19*swing - knee*.53, -side*2, 0)
        pose["Shin."+k] = (knee, 0, 0)
        upper, fore = {
            "zombie_a": ((-29, -23), (-75, -11)),
            "zombie_b": ((-13, -17), (-26, -28)),
            "zombie_c": ((-58, -37), (9, -49)),
            "survivor": ((-4, -19), (-17, -48)),
        }.get(name, ((0, -10), (0, -10)))[int(side > 0)]
        upper += 17*swing + 2*breath
        fore -= 3*breath + 9*max(0, -swing)
        if infected:
            upper += 31*wind + (-113-upper)*hit
            fore += -25*wind + (-6-fore)*hit
        elif name == "raider":
            upper, fore = 2*sway - 11*hit, -2*sway + 6*hit
        elif side > 0:
            if name == "boss":
                upper, fore = -6*swing - 78*wind + 32*hit, -16*wind + 19*hit
            elif name == "scavenger":
                upper, fore = -3*swing - 25*wind + 20*hit, 8*hit
            elif name == "trader":
                upper, fore = 4*swing + 18*wind - 41*hit, 59*hit
            else:
                upper += 36*wind - 86*hit
                fore += -27*wind + 45*hit
        elif name == "trader":
            upper, fore = 5*swing, 0
        pose["UpperArm."+k] = (upper, 0, 0)
        pose["Forearm."+k] = (fore, 0, 0)
    return pose


def animate(arm, b):
    ad = arm.animation_data_create()
    bones = arm.pose.bones
    rest = {pb.name: pb.bone.matrix_local.to_quaternion() for pb in bones}
    soles = [(("Shin.R" if x > 0 else "Shin.L"), Vector((x, y, z)))
             for x, y, z in b.verts if z < .001 and abs(x) < .32]
    for clip, length in (("Idle", 48), ("Walk", 20), ("Attack", 14)):
        action = bpy.data.actions.new(clip)
        ad.action = action
        for f in range(length + 1):
            pose = sample(b.name, clip, f / length)
            for name, angles in pose.items():
                pb = bones[name]
                q = Euler(tuple(map(math.radians, angles))).to_quaternion()
                pb.rotation_quaternion = rest[name].inverted() @ q @ rest[name]
                pb.keyframe_insert("rotation_quaternion", frame=f)
            # Compensa a altura da passada pela sola mais baixa.
            hips = bones["Hips"]
            hips.location = (0, 0, 0)
            bpy.context.view_layer.update()
            deform = {n: bones[n].matrix @ bones[n].bone.matrix_local.inverted()
                      for n in ("Shin.L", "Shin.R")}
            floor = min((deform[n] @ v).z for n, v in soles)
            hips.location = rest["Hips"].inverted() @ Vector((0, 0, -floor))
            hips.keyframe_insert("location", frame=f)
        stash(arm, action, 0, length)
    ad.action = None


def stash(arm_obj, action, start, end):
    ad = arm_obj.animation_data
    tr = ad.nla_tracks.new()
    tr.name = action.name
    tr.mute = True
    st = tr.strips.new(action.name, start, action)
    st.frame_end = end


def export_glb(arm_obj, mesh_obj, path):
    for pb in arm_obj.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    kw = dict(filepath=path, export_format="GLB", use_selection=True,
              export_apply=False, export_yup=True, export_materials="EXPORT",
              export_animations=True, export_animation_mode="ACTIONS",
              export_skins=True, export_optimize_animation_size=False,
              export_cameras=False, export_lights=False)
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError:
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True)


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for a in list(bpy.data.armatures):
        bpy.data.armatures.remove(a)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)


def build_character(name):
    clear_scene()
    sc = bpy.context.scene
    sc.render.fps = FPS

    b = G.Builder(name)
    getattr(G, "build_" + name)(b)
    mesh_obj = b.finish()
    arm_obj = build_armature(b)
    bind(b, mesh_obj, arm_obj)
    animate(arm_obj, b)

    path = os.path.join(OUT, name + ".glb")
    export_glb(arm_obj, mesh_obj, path)
    tris = sum(len(p.vertices) - 2 for p in mesh_obj.data.polygons)
    print(f"[zm-rig] {name:10s} tris={tris} "
          f"size={os.path.getsize(path)} -> {path}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    wanted = set(argv)
    os.makedirs(OUT, exist_ok=True)
    for name in CHARS:
        if wanted and name not in wanted:
            continue
        build_character(name)
    print("[zm-rig] concluído")


if __name__ == "__main__":
    main()
