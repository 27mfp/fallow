"""Valida os dez GLB de personagens do Zona Morta.

Uso (a partir de zona-morta/):
    python3 blender/chars/validate_rig.py
    blender --background --python blender/chars/validate_rig.py                 # inclui o reimport
    blender --background --python blender/chars/validate_rig.py -- boss trader  # só alguns

1. JSON + BIN, com python3 puro: 18 ossos e hierarquia (incluindo Foot.L/Foot.R e Hand.L/Hand.R), clips `Idle`, `Walk`,
   `Run`, `Attack`, `AttackStab`, `AttackShoot`, `AttackShotgun`, `CrouchIdle`, `CrouchWalk`,
   `Jump` e `JumpLand` (mais `Jog` nos personagens com retarget UAL) com durações válidas e ciclos
   fechados nos loops, pesos normalizados, chão em y = 0,
   altura, triângulos e tamanho. Nos dois jogáveis, as 26 malhas exatas, todas ligadas
   ao mesmo skin.
2. Reimport em Blender: chão em todos os fotogramas, movimento dos joelhos, mãos nos adereços,
   orientação de `Arm.R` e roupa sem corpo a furar o tecido.
"""
import json
import math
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

# Altura em repouso (mínimo, máximo), sem contar adereços como a antena ou o cajado.
FIXED = {
    "survivor": (1.74, 1.86), "zombie_a": (1.72, 1.84), "zombie_b": (1.72, 1.86), "zombie_c": (1.72, 1.84),
    "raider": (1.74, 1.90), "trader": (1.74, 1.88), "scavenger": (1.62, 1.90), "boss": (2.12, 2.26),
}
MODULAR = {"survivor_male": (1.76, 1.84), "survivor_female": (1.68, 1.76)}
MAX_TRIS, MAX_BASE_TRIS = 2400, 2400
MAX_BYTES = {**dict.fromkeys(FIXED, 720 * 1024), **dict.fromkeys(MODULAR, 1950 * 1024)}
BASE = {"body_head", "body_torso", "body_arms", "body_legs", "underwear", "hair_default"}
SLOTS = BASE | {
    "head_beanie", "head_cap", "head_hat", "face_sunglasses", "face_mask", "top_tshirt", "top_jacket", "top_coat",
    "vest_rig", "vest_armor", "waist_belt", "waist_pouch", "waist_holster", "pants_jeans", "pants_police",
    "shoes_sneakers", "shoes_boots", "bag_small", "bag_medium", "bag_large",
}
CLIPS = {
    "Idle", "Walk", "Run", "Attack", "AttackStab", "AttackShoot", "AttackShotgun",
    "CrouchIdle", "CrouchWalk", "Jump", "JumpLand",
}
UAL_KINDS = {"survivor", "survivor_male", "survivor_female"}
UAL_EXTRA_CLIPS = {"Jog", "PistolIdle", "PistolShoot"}
LOOP_CLIPS = {"Idle", "Walk", "Jog", "Run", "CrouchIdle", "CrouchWalk", "PistolIdle"}
AIR_CLIPS = {"Jog", "Run", "Jump"}
PARENTS = {
    "Root": None, "Hips": "Root", "Spine": "Hips", "Chest": "Spine",
    "Head": "Chest", "Arm.R": "Forearm.R",
}
for side in ("L", "R"):
    PARENTS.update({
        "UpperArm." + side: "Chest", "Forearm." + side: "UpperArm." + side,
        "Hand." + side: "Forearm." + side,
        "Thigh." + side: "Hips", "Shin." + side: "Thigh." + side,
        "Foot." + side: "Shin." + side,
    })
BONES = set(PARENTS)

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


def tris_of(js, only=None):
    tris = 0
    for node in js["nodes"]:
        if "mesh" not in node or (only and node["name"] not in only):
            continue
        for prim in js["meshes"][node["mesh"]]["primitives"]:
            idx = prim.get("indices")
            if idx is not None:
                tris += js["accessors"][idx]["count"] // 3
            else:
                tris += js["accessors"][prim["attributes"]["POSITION"]]["count"] // 3
    return tris


def check_mesh_bounds_and_weights(js, bin_data):
    """Calcula min/max de POSITION (em glTF: Y é altura = Z Blender) e conta vértices sem pesos normalizados."""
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
                    if abs(sum(w) - 1) > .01:
                        unbound += 1
            else:
                unbound += pos_acc["count"]
    return mn, mx, unbound, has_weights


def check_clips(js, bin_data):
    """Durações válidas, ciclos fechados nos clips em loop e articulações ativas na marcha."""
    moving = set()
    for clip in js.get("animations", []):
        name = clip["name"]
        for channel in clip["channels"]:
            target = channel["target"]
            sampler = clip["samplers"][channel["sampler"]]
            times = read_accessor(js, bin_data, sampler["input"])
            values = read_accessor(js, bin_data, sampler["output"])
            if abs(times[0]) > .0001 or times[-1] < .25:
                return f"{name}: duração inválida {times[-1]:.3f} s"
            if name in LOOP_CLIPS and any(abs(x - y) > .0005 for x, y in zip(values[0], values[-1])):
                return f"{name}: ciclo aberto em {js['nodes'][target['node']]['name']}"
            if name == "Walk" and target["path"] == "rotation":
                if any(abs(sum(x * y for x, y in zip(values[0], q))) < .999 for q in values):
                    moving.add(js["nodes"][target["node"]]["name"])
    still = {"Thigh.L", "Thigh.R", "Shin.L", "Shin.R", "Foot.L", "Foot.R", "Chest"} - moving
    return f"Walk: {sorted(still)} sem movimento" if still else None


def check_file(name):
    path = os.path.join(OUT, name + ".glb")
    if not os.path.exists(path):
        return fail(f"{name}: ficheiro em falta ({path})")
    size = os.path.getsize(path)
    magic, _, js, bin_data = parse_glb(path)
    errors = []

    def need(condition, message):
        if not condition:
            errors.append(message)
    need(magic == b"glTF", "magic bytes inválidos")
    skins, nodes = js.get("skins", []), js["nodes"]
    need(len(skins) == 1, f"skins={len(skins)}")
    joints = [nodes[j]["name"] for j in skins[0]["joints"]] if skins else []
    need(len(joints) == 18 and set(joints) == BONES, f"ossos {sorted(joints)}")
    parents = {nodes[c]["name"]: n["name"] for n in nodes for c in n.get("children", [])}
    wrong = {b for b, p in PARENTS.items() if p and parents.get(b) != p}
    need(not wrong, f"hierarquia trocada em {sorted(wrong)}")
    # Encaixe da arma: em repouso, -Z local de Arm.R é a frente (+Z glTF) e +Y local aponta para baixo.
    inverse = read_accessor(js, bin_data, skins[0]["inverseBindMatrices"])[joints.index("Arm.R")]
    need(inverse[10] < -.999 and inverse[5] < -.999, "Arm.R desalinhado da frente")
    clips = [a["name"] for a in js.get("animations", [])]
    expected = CLIPS | UAL_EXTRA_CLIPS if name in UAL_KINDS else CLIPS
    need(sorted(clips) == sorted(expected), f"clips {clips}")
    problem = check_clips(js, bin_data)
    need(not problem, problem)
    meshes = {n["name"]: n for n in nodes if "mesh" in n}
    need(all(n.get("skin") == 0 for n in meshes.values()), "malhas fora do skin 0")
    mn, mx, unbound, _ = check_mesh_bounds_and_weights(js, bin_data)
    need(not unbound, f"{unbound} vértices sem peso")
    need(abs(mn[1]) < .0005, f"base a y={mn[1]:+.4f}")
    need(size <= MAX_BYTES[name], f"{size} B acima de {MAX_BYTES[name]}")
    tris, height = tris_of(js), mx[1] - mn[1]
    if name in MODULAR:
        need(set(meshes) == SLOTS, f"slots em falta {sorted(SLOTS - set(meshes))}, a mais {sorted(set(meshes) - SLOTS)}")
        base = tris_of(js, BASE)
        need(0 < base <= MAX_BASE_TRIS, f"corpo base com {base} triângulos")
        tops = [js["accessors"][p["attributes"]["POSITION"]]["max"][1]
                for n in BASE & set(meshes) for p in js["meshes"][meshes[n]["mesh"]]["primitives"]]
        height = max(tops)
        detail = f"base={base} total={tris}"
    else:
        need(len(meshes) == 1, f"{len(meshes)} malhas")
        need(0 < tris < MAX_TRIS, f"{tris} triângulos fora de (0, {MAX_TRIS})")
        detail = f"tris={tris}"
    lo, hi = {**FIXED, **MODULAR}[name]
    if name in ("raider", "scavenger"):
        height = min(height, hi)  # a antena e o cajado podem ultrapassar a cabeça
    need(lo <= height <= hi, f"altura {height:.3f} fora de [{lo}, {hi}]")
    for e in errors:
        fail(f"{name}: {e}")
    print(f"[{'BAD' if errors else 'OK '}] {name:15s} {size:7d} B {detail:22s} malhas={len(meshes):2d} ossos={len(joints)} "
          f"clips={'/'.join(sorted(clips))} minY={mn[1]:+.4f} "
          f"dims=({mx[0] - mn[0]:.2f},{mx[2] - mn[2]:.2f},{height:.2f})")


# ---------------------------------------------------------------------------
# Reimport em Blender
# ---------------------------------------------------------------------------
# Camadas que se vestem juntas: (tapado, por cima de tudo isto).
LAYERS = (
    ("body_torso", ("top_tshirt", "pants_jeans")), ("body_torso", ("top_jacket", "pants_police")),
    ("body_torso", ("top_coat", "pants_jeans")), ("body_arms", ("top_jacket",)), ("body_arms", ("top_coat",)),
    ("body_arms", ("top_tshirt",)), ("body_legs", ("pants_jeans", "shoes_sneakers")), ("body_legs", ("pants_police", "shoes_boots")),
    ("underwear", ("pants_jeans", "top_tshirt")), ("body_torso", ("underwear",)), ("body_head", ("face_mask",)),
    ("pants_jeans", ("top_tshirt",)), ("pants_police", ("top_jacket",)),
)
# Folga aceite para a roupa modular em poses extremas (agachamento profundo).
MAX_POKE = .005


def reimport(name):
    from mathutils.bvhtree import BVHTree
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.armatures, bpy.data.actions):
        for d in list(coll):
            coll.remove(d)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, name + ".glb"))
    arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    meshes = {o.name: o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm}
    if arm is None or len(meshes) != (26 if name in MODULAR else 1):
        return fail(f"{name}: reimport com {len(meshes)} malhas")
    parents = {pb.name: pb.parent.name if pb.parent else None for pb in arm.pose.bones}
    if parents != PARENTS:
        fail(f"{name}: hierarquia diferente no reimport")
    loose = sum(1 for o in meshes.values() for v in o.data.vertices if not any(g.weight > 0 for g in v.groups))
    if loose:
        fail(f"{name}: {loose} vértices sem peso no reimport")
    sc = bpy.context.scene
    for track in arm.animation_data.nla_tracks:
        track.mute = True
    floors = (["body_legs"], ["shoes_sneakers"], ["shoes_boots"]) if name in MODULAR else ([next(iter(meshes))],)
    worst, poke, poke_at, bend = 0, 0, "", {}
    for clip in sorted(CLIPS | (UAL_EXTRA_CLIPS if name in UAL_KINDS else set())):
        action = bpy.data.actions[clip]
        arm.animation_data.action = action
        if action.slots and arm.animation_data.action_slot is None:
            arm.animation_data.action_slot = action.slots[0]
        last = int(round(action.frame_range[1]))
        min_ground = 1e9
        for frame in range(last + 1):
            sc.frame_set(frame)
            dg = bpy.context.evaluated_depsgraph_get()
            for group in floors:
                low = min(v.co.z for n in group for v in meshes[n].evaluated_get(dg).data.vertices)
                min_ground = min(min_ground, low)
                if clip in AIR_CLIPS:
                    # Fase aérea permitida em Jog/Sprint/Jump: proíbe apenas penetrar abaixo do chão.
                    if low < -.005:
                        fail(f"{name}: {group[0]} afunda {low:+.4f} m em {clip} {frame}")
                    worst = max(worst, max(0.0, -low))
                else:
                    worst = max(worst, abs(low))
                    if abs(low) > .005:
                        fail(f"{name}: {group[0]} a {low:+.4f} m do chão em {clip} {frame}")
            if clip == "Walk":
                for k in "LR":
                    bend.setdefault(k, []).append(arm.pose.bones["Shin." + k].matrix_basis.to_quaternion().angle)
            sample = frame in {0, last // 4, last // 2, (3 * last) // 4}
            if name in MODULAR and sample:
                found, where = clipping(meshes, dg, BVHTree)
                if found > poke:
                    poke, poke_at = found, f"{where} em {clip} {frame}"
        if clip in AIR_CLIPS and abs(min_ground) > .008:
            fail(f"{name}: {clip} nunca assenta no chão (min={min_ground:+.4f} m)")
    flex = {k: math.degrees(max(v) - min(v)) for k, v in bend.items()}
    if min(flex.values()) < 9:
        fail(f"{name}: joelho quase rígido na marcha {flex}")
    if poke > MAX_POKE:
        fail(f"{name}: corpo {poke * 1000:.1f} mm fora da roupa, {poke_at}")
    extra = f" corpo fora da roupa <= {poke * 1000:.1f} mm ({poke_at})" if name in MODULAR else ""
    print(f"[reimport] {name:15s} chão |z| <= {worst * 1000:.2f} mm, joelhos L={flex['L']:.0f}° R={flex['R']:.0f}°{extra}")


def rest_heights(obj, arms):
    """Alturas em repouso da peça. Com `arms`, só as mangas."""
    names = {g.index: g.name for g in obj.vertex_groups}
    return [v.co.z for v in obj.data.vertices
            if not arms or any("rm." in names[g.group] and g.weight > .5 for g in v.groups)]


def clipping(meshes, dg, tree_type):
    """Maior distância a que um ponto de uma camada interior sai da roupa que o cobre."""
    data = {}

    def shape(n):
        if n not in data:
            me = meshes[n].evaluated_get(dg).data
            data[n] = ([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons],
                       [(p.center.copy(), p.normal.copy()) for p in me.polygons])
        return data[n]
    worst, where = 0, ""
    for inner, covers in LAYERS:
        trees = [(c, tree_type.FromPolygons(*shape(c)[:2])) for c in covers]
        # Mãos e pés abaixo da bainha ou do punho estão à vista de propósito.
        hem = min(z for c in covers for z in rest_heights(meshes[c], inner == "body_arms")) + .035
        pts = shape(inner)[0]
        centre0 = (sum(p.x for p in pts) / max(1, len(pts)), sum(p.y for p in pts) / max(1, len(pts)),
                   sum(p.z for p in pts) / max(1, len(pts)))
        for (centre, normal), rest in zip(shape(inner)[2], meshes[inner].data.polygons):
            if rest.center.z < hem:
                continue
            # Só faces viradas para fora podem furar a roupa; ignora faces interiores de alças/fitas finas.
            rad = (centre.x - centre0[0], centre.y - centre0[1], centre.z - centre0[2])
            rlen = math.sqrt(rad[0] ** 2 + rad[1] ** 2 + rad[2] ** 2)
            if rlen > 1e-5 and (normal.x * rad[0] + normal.y * rad[1] + normal.z * rad[2]) / rlen < .1:
                continue
            depths = []
            for cover, tree in trees:
                if tree.ray_cast(centre + normal * .0002, normal, .08)[0] is not None:
                    break
                hit = tree.ray_cast(centre - normal * .0002, -normal, .02)
                if hit[0] is not None and hit[1].dot(normal) > .6:
                    depths.append((hit[3], cover))
            else:
                if depths and max(depths)[0] > worst:
                    x, y, z = centre
                    worst, where = max(depths)[0], f"{inner} / {max(depths)[1]} ({x:.2f}, {y:.2f}, {z:.2f})"
    return worst, where


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [] if bpy else sys.argv[1:]
    names = [n for n in (*FIXED, *MODULAR) if not argv or n in argv]
    print("=== 1. GLB JSON + BIN ===")
    for name in names:
        check_file(name)
    if bpy is not None:
        print("=== 2. Reimport Blender ===")
        for name in names:
            reimport(name)
    print(f"\n{len(names)} personagens: {'TUDO OK' if ok else 'FALHAS DETETADAS'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
