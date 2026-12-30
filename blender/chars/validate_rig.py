"""Valida os 8 GLB rigged de personagens — Zona Morta.

Uso:
    python3 blender/chars/validate_rig.py
    blender --background --python blender/chars/validate_rig.py   # inclui reimport Blender

Verifica:
  1. JSON + BIN chunks (funciona com python3 puro):
     - magic bytes 'glTF'
     - exatamente 1 skin com os 8 ossos (Root, Hips, Spine, Head, Arm.L/R, Leg.L/R)
     - animations com EXATAMENTE Idle, Walk, Attack (e keyframes de Walk com movimento real)
     - todos os vértices com peso de skinning > 0 (sem partes soltas)
     - pés assentes perto de y=0 em glTF (= z=0 em Blender) e dimensões dentro do esperado
     - tamanho <= 300 KB e 0 < tris < 1200
  2. Reimport em Blender (quando executado dentro de Blender):
     - armature com os 8 ossos, 1 mesh rigged, Leg.L move-se no Walk e baseZ ~ 0.
"""
import json
import os
import struct
import sys

try:
    import bpy
except ImportError:
    bpy = None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "assets", "models")

CHARS = ["survivor", "zombie_a", "zombie_b", "zombie_c",
         "raider", "trader", "scavenger", "boss"]
CLIPS = {"Idle", "Walk", "Attack"}
BONES = {"Root", "Hips", "Spine", "Head", "Arm.L", "Arm.R", "Leg.L", "Leg.R"}

COMPONENT_FMT = {
    5120: ("b", 1),
    5121: ("B", 1),
    5122: ("h", 2),
    5123: ("H", 2),
    5125: ("I", 4),
    5126: ("f", 4),
}
TYPE_COUNT = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}

ok = True


def fail(msg):
    global ok
    ok = False
    print(f"[FALHA] {msg}")


def parse_glb(path):
    with open(path, "rb") as f:
        magic = f.read(4)
        version, length = struct.unpack("<II", f.read(8))
        clen, ctype = struct.unpack("<II", f.read(8))
        js = json.loads(f.read(clen))
        bin_data = b""
        if f.tell() < length:
            blen, btype = struct.unpack("<II", f.read(8))
            if btype == 0x004E4942:  # BIN
                bin_data = f.read(blen)
    return magic, version, js, bin_data


def read_accessor(js, bin_data, acc_idx):
    acc = js["accessors"][acc_idx]
    bv = js["bufferViews"][acc["bufferView"]]
    fmt_char, comp_size = COMPONENT_FMT[acc["componentType"]]
    num_comp = TYPE_COUNT[acc["type"]]
    count = acc["count"]
    stride = bv.get("byteStride", comp_size * num_comp)
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    elem_fmt = "<" + fmt_char * num_comp
    out = []
    for i in range(count):
        base = offset + i * stride
        vals = struct.unpack_from(elem_fmt, bin_data, base)
        out.append(vals[0] if num_comp == 1 else vals)
    return out


def tris_of(js):
    tris = 0
    for m in js.get("meshes", []):
        for prim in m.get("primitives", []):
            idx = prim.get("indices")
            if idx is not None:
                tris += js["accessors"][idx]["count"] // 3
            else:
                tris += js["accessors"][prim["attributes"]["POSITION"]]["count"] // 3
    return tris


def check_mesh_bounds_and_weights(js, bin_data):
    """Calcula min/max de POSITION (em glTF: Y é altura = Z Blender) e conta vértices sem peso."""
    mn = [1e9, 1e9, 1e9]
    mx = [-1e9, -1e9, -1e9]
    unbound = 0
    has_weights = False
    for m in js.get("meshes", []):
        for prim in m.get("primitives", []):
            attrs = prim.get("attributes", {})
            pos_acc = js["accessors"][attrs["POSITION"]]
            if "min" in pos_acc and "max" in pos_acc:
                for i in range(3):
                    mn[i] = min(mn[i], pos_acc["min"][i])
                    mx[i] = max(mx[i], pos_acc["max"][i])
            else:
                for p in read_accessor(js, bin_data, attrs["POSITION"]):
                    for i in range(3):
                        mn[i] = min(mn[i], p[i])
                        mx[i] = max(mx[i], p[i])
            if "WEIGHTS_0" in attrs:
                has_weights = True
                for w in read_accessor(js, bin_data, attrs["WEIGHTS_0"]):
                    if sum(w) <= 1e-6:
                        unbound += 1
            else:
                unbound += pos_acc["count"]
    return mn, mx, unbound, has_weights


def walk_has_motion(js, bin_data):
    walk = next((a for a in js.get("animations", []) if a.get("name") == "Walk"), None)
    if not walk:
        return False
    for ch in walk.get("channels", []):
        node_idx = ch.get("target", {}).get("node")
        if node_idx is None:
            continue
        if js["nodes"][node_idx].get("name") == "Leg.L":
            samp = walk["samplers"][ch["sampler"]]
            vals = read_accessor(js, bin_data, samp["output"])
            if len(vals) >= 2:
                v0 = vals[0]
                for v in vals[1:]:
                    if isinstance(v, tuple):
                        if any(abs(a - b) > 1e-3 for a, b in zip(v0, v)):
                            return True
                    elif abs(v - v0) > 1e-3:
                        return True
    return False


print("=== 1. GLB JSON + BIN ===")
for name in CHARS:
    path = os.path.join(OUT, name + ".glb")
    if not os.path.exists(path):
        fail(f"{name}: ficheiro em falta ({path})")
        continue
    size = os.path.getsize(path)
    magic, version, js, bin_data = parse_glb(path)
    anims = {a.get("name") for a in js.get("animations", [])}
    skins = js.get("skins", [])
    joints = [js["nodes"][j].get("name") for j in skins[0]["joints"]] if skins else []
    tris = tris_of(js)
    mn, mx, unbound, has_weights = check_mesh_bounds_and_weights(js, bin_data)
    moved = walk_has_motion(js, bin_data)

    char_ok = True
    if magic != b"glTF":
        fail(f"{name}: magic bytes inválidos")
        char_ok = False
    if len(skins) != 1:
        fail(f"{name}: skins={len(skins)} (esperado 1)")
        char_ok = False
    if set(joints) != BONES:
        fail(f"{name}: ossos {joints}")
        char_ok = False
    if anims != CLIPS:
        fail(f"{name}: animations {sorted(anims)} != {sorted(CLIPS)}")
        char_ok = False
    if not moved:
        fail(f"{name}: Leg.L sem movimento no clip Walk")
        char_ok = False
    if not has_weights or unbound > 0:
        fail(f"{name}: {unbound} vértices sem peso (partes soltas)")
        char_ok = False
    if size > 300 * 1024:
        fail(f"{name}: {size} B > 300 KB")
        char_ok = False
    if not (0 < tris < 1200):
        fail(f"{name}: tris {tris} fora de (0, 1200)")
        char_ok = False
    base_y = mn[1]  # glTF Y = altura (Blender Z)
    if abs(base_y) > 0.02:
        fail(f"{name}: pés a y={base_y:+.3f} (esperado ~0)")
        char_ok = False
    dims = (mx[0] - mn[0], mx[2] - mn[2], mx[1] - mn[1])  # (largura X, prof Z, altura Y)
    print(f"[{'OK ' if char_ok else 'BAD'}] {name:10s} {size:6d} B tris={tris:4d} "
          f"skins={len(skins)} joints={len(joints)} anims={sorted(anims)} "
          f"baseZ={base_y:+.3f} dims=({dims[0]:.2f},{dims[1]:.2f},{dims[2]:.2f})")

if bpy is not None:
    def clear():
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions):
            for d in list(coll):
                coll.remove(d)

    print("=== 2. Reimport Blender ===")
    for name in CHARS:
        clear()
        path = os.path.join(OUT, name + ".glb")
        bpy.ops.import_scene.gltf(filepath=path)
        arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
        meshes = [o for o in bpy.data.objects if o.type == "MESH"
                  and (o.parent == arm or o.modifiers or o.vertex_groups)]
        extras = [o.name for o in bpy.data.objects
                  if o.type == "MESH" and o not in meshes]
        if arm is None or len(meshes) != 1:
            fail(f"{name}: objetos importados inesperados "
                 f"(arm={arm is not None}, meshes={len(meshes)}, extras={extras})")
            continue
        mesh = meshes[0]
        if set(pb.name for pb in arm.pose.bones) != BONES:
            fail(f"{name}: ossos {sorted(pb.name for pb in arm.pose.bones)}")
        unbound = sum(1 for v in mesh.data.vertices
                      if not any(g.weight > 0.0 for g in v.groups))
        if unbound:
            fail(f"{name}: {unbound} vértices sem peso no reimport")
        anims = {a.name: a for a in bpy.data.actions}
        if not CLIPS.issubset(anims):
            fail(f"{name}: clips importados {sorted(anims)}")
            continue
        sc = bpy.context.scene
        a = anims["Walk"]
        f0, f1 = int(a.frame_range[0]), int(a.frame_range[1])
        sc.frame_set(f0)
        bpy.context.view_layer.update()
        m0 = arm.pose.bones["Leg.L"].matrix.copy()
        sc.frame_set((f0 + f1) // 2)
        bpy.context.view_layer.update()
        m1 = arm.pose.bones["Leg.L"].matrix.copy()
        delta = (m1.translation - m0.translation).length
        moved = delta > 1e-4 or (m0.to_quaternion().rotation_difference(
            m1.to_quaternion()).angle > 1e-3)
        if not moved:
            fail(f"{name}: Leg.L não se move no Walk")
        mnz = min(v.co.z for v in mesh.data.vertices) + mesh.matrix_world.translation.z \
            + arm.matrix_world.translation.z
        if abs(mnz) > 0.02:
            fail(f"{name}: base da mesh a z={mnz:.3f} (esperado ~0)")
        dims = mesh.dimensions
        print(f"[{'OK ' if moved and unbound == 0 else 'BAD'}] {name:10s} "
              f"ossos={len(arm.pose.bones)} clips={sorted(anims)} "
              f"ΔLeg.L={delta:.3f} dims=({dims.x:.2f},{dims.y:.2f},{dims.z:.2f}) "
              f"baseZ={mnz:+.3f}")

print(f"\n{'TUDO OK' if ok else 'FALHAS DETETADAS'}")
sys.exit(0 if ok else 1)
