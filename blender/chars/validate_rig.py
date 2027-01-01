"""Validates the ten Fallow character GLBs.

Usage (from zona-morta/):
    python3 blender/chars/validate_rig.py
    blender --background --python blender/chars/validate_rig.py                 # includes reimport
    blender --background --python blender/chars/validate_rig.py -- boss trader  # only some

1. JSON + BIN, with pure python3: 18 bones and hierarchy (including Foot.L/Foot.R and Hand.L/Hand.R), clips `Idle`, `Walk`,
   `Run`, `Attack`, `AttackStab`, `AttackShoot`, `AttackShotgun`, `CrouchIdle`, `CrouchWalk`,
   `Jump` and `JumpLand` (plus `Jog` on characters with UAL retarget) with valid durations and closed
   cycles in loops, normalized weights, ground at y = 0,
   height, triangles and size. On both playable characters, the exact 26 meshes, all bound
   to the same skin.
2. Reimport in Blender: ground on every frame, knee movement, hands on props,
   `Arm.R` orientation and clothing without the body poking through the fabric.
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

# Rest height (minimum, maximum), not counting props such as the antenna or the staff.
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
    print(f"[FAIL] {msg}")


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
    if acc.get("normalized"):
        scale = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}.get(acc["componentType"])
        if scale:
            out = [tuple(v / scale for v in row) if isinstance(row, tuple) else row / scale for row in out]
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
    """Calculates min/max of POSITION (in glTF: Y is height = Blender Z) and counts vertices without normalized weights."""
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
    """Valid durations, closed cycles in looping clips and active joints in Walk."""
    moving = set()
    for clip in js.get("animations", []):
        name = clip["name"]
        for channel in clip["channels"]:
            target = channel["target"]
            sampler = clip["samplers"][channel["sampler"]]
            times = read_accessor(js, bin_data, sampler["input"])
            values = read_accessor(js, bin_data, sampler["output"])
            if abs(times[0]) > .0001 or times[-1] < .25:
                return f"{name}: invalid duration {times[-1]:.3f} s"
            if name in LOOP_CLIPS and any(abs(x - y) > .0005 for x, y in zip(values[0], values[-1])):
                return f"{name}: open cycle at {js['nodes'][target['node']]['name']}"
            if name == "Walk" and target["path"] == "rotation":
                if any(abs(sum(x * y for x, y in zip(values[0], q))) < .999 for q in values):
                    moving.add(js["nodes"][target["node"]]["name"])
    still = {"Thigh.L", "Thigh.R", "Shin.L", "Shin.R", "Foot.L", "Foot.R", "Chest"} - moving
    return f"Walk: {sorted(still)} without movement" if still else None


def check_file(name):
    path = os.path.join(OUT, name + ".glb")
    if not os.path.exists(path):
        return fail(f"{name}: missing file ({path})")
    size = os.path.getsize(path)
    magic, _, js, bin_data = parse_glb(path)
    errors = []

    def need(condition, message):
        if not condition:
            errors.append(message)
    need(magic == b"glTF", "invalid magic bytes")
    skins, nodes = js.get("skins", []), js["nodes"]
    need(len(skins) == 1, f"skins={len(skins)}")
    joints = [nodes[j]["name"] for j in skins[0]["joints"]] if skins else []
    need(len(joints) == 18 and set(joints) == BONES, f"bones {sorted(joints)}")
    parents = {nodes[c]["name"]: n["name"] for n in nodes for c in n.get("children", [])}
    wrong = {b for b, p in PARENTS.items() if p and parents.get(b) != p}
    need(not wrong, f"wrong hierarchy at {sorted(wrong)}")
    # Weapon fit: at rest, local -Z of Arm.R is forward (+Z glTF) and local +Y points down.
    inverse = read_accessor(js, bin_data, skins[0]["inverseBindMatrices"])[joints.index("Arm.R")]
    need(inverse[10] < -.999 and inverse[5] < -.999, "Arm.R not aligned with forward")
    clips = [a["name"] for a in js.get("animations", [])]
    expected = CLIPS | UAL_EXTRA_CLIPS if name in UAL_KINDS else CLIPS
    need(sorted(clips) == sorted(expected), f"clips {clips}")
    problem = check_clips(js, bin_data)
    need(not problem, problem)
    meshes = {n["name"]: n for n in nodes if "mesh" in n}
    need(all(n.get("skin") == 0 for n in meshes.values()), "meshes outside skin 0")
    mn, mx, unbound, _ = check_mesh_bounds_and_weights(js, bin_data)
    need(not unbound, f"{unbound} vertices without weight")
    need(abs(mn[1]) < .0005, f"base at y={mn[1]:+.4f}")
    need(size <= MAX_BYTES[name], f"{size} B above {MAX_BYTES[name]}")
    tris, height = tris_of(js), mx[1] - mn[1]
    if name in MODULAR:
        need(set(meshes) == SLOTS, f"missing slots {sorted(SLOTS - set(meshes))}, extra {sorted(set(meshes) - SLOTS)}")
        base = tris_of(js, BASE)
        need(0 < base <= MAX_BASE_TRIS, f"base body has {base} triangles")
        tops = [js["accessors"][p["attributes"]["POSITION"]]["max"][1]
                for n in BASE & set(meshes) for p in js["meshes"][meshes[n]["mesh"]]["primitives"]]
        height = max(tops)
        detail = f"base={base} total={tris}"
    else:
        need(len(meshes) == 1, f"{len(meshes)} meshes")
        need(0 < tris < MAX_TRIS, f"{tris} triangles outside (0, {MAX_TRIS})")
        detail = f"tris={tris}"
    lo, hi = {**FIXED, **MODULAR}[name]
    if name in ("raider", "scavenger"):
        height = min(height, hi)  # the antenna and staff may extend above the head
    need(lo <= height <= hi, f"height {height:.3f} outside [{lo}, {hi}]")
    for e in errors:
        fail(f"{name}: {e}")
    print(f"[{'BAD' if errors else 'OK '}] {name:15s} {size:7d} B {detail:22s} meshes={len(meshes):2d} bones={len(joints)} "
          f"clips={'/'.join(sorted(clips))} minY={mn[1]:+.4f} "
          f"dims=({mx[0] - mn[0]:.2f},{mx[2] - mn[2]:.2f},{height:.2f})")


# ---------------------------------------------------------------------------
# Reimport in Blender
# ---------------------------------------------------------------------------
# Layers worn together: (covered, over all of these).
LAYERS = (
    ("body_torso", ("top_tshirt", "pants_jeans")), ("body_torso", ("top_jacket", "pants_police")),
    ("body_torso", ("top_coat", "pants_jeans")), ("body_arms", ("top_jacket",)), ("body_arms", ("top_coat",)),
    ("body_arms", ("top_tshirt",)), ("body_legs", ("pants_jeans", "shoes_sneakers")), ("body_legs", ("pants_police", "shoes_boots")),
    ("underwear", ("pants_jeans", "top_tshirt")), ("body_torso", ("underwear",)), ("body_head", ("face_mask",)),
    ("pants_jeans", ("top_tshirt",)), ("pants_police", ("top_jacket",)),
)
# Accepted clearance for modular clothing in extreme poses (deep crouch).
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
        return fail(f"{name}: reimport has {len(meshes)} meshes")
    parents = {pb.name: pb.parent.name if pb.parent else None for pb in arm.pose.bones}
    if parents != PARENTS:
        fail(f"{name}: different hierarchy on reimport")
    loose = sum(1 for o in meshes.values() for v in o.data.vertices if not any(g.weight > 0 for g in v.groups))
    if loose:
        fail(f"{name}: {loose} vertices without weight on reimport")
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
                    # Airborne phase allowed in Jog/Sprint/Jump: only forbids going below the ground.
                    if low < -.005:
                        fail(f"{name}: {group[0]} sinks {low:+.4f} m in {clip} {frame}")
                    worst = max(worst, max(0.0, -low))
                else:
                    worst = max(worst, abs(low))
                    if abs(low) > .005:
                        fail(f"{name}: {group[0]} is at {low:+.4f} m from the ground in {clip} {frame}")
            if clip == "Walk":
                for k in "LR":
                    bend.setdefault(k, []).append(arm.pose.bones["Shin." + k].matrix_basis.to_quaternion().angle)
            sample = frame in {0, last // 4, last // 2, (3 * last) // 4}
            if name in MODULAR and sample:
                found, where = clipping(meshes, dg, BVHTree)
                if found > poke:
                    poke, poke_at = found, f"{where} in {clip} {frame}"
        if clip in AIR_CLIPS and abs(min_ground) > .008:
            fail(f"{name}: {clip} never touches the ground (min={min_ground:+.4f} m)")
    flex = {k: math.degrees(max(v) - min(v)) for k, v in bend.items()}
    if min(flex.values()) < 9:
        fail(f"{name}: knee almost rigid in Walk {flex}")
    if poke > MAX_POKE:
        fail(f"{name}: body {poke * 1000:.1f} mm outside clothing, {poke_at}")
    extra = f" body outside clothing <= {poke * 1000:.1f} mm ({poke_at})" if name in MODULAR else ""
    print(f"[reimport] {name:15s} ground |z| <= {worst * 1000:.2f} mm, knees L={flex['L']:.0f}° R={flex['R']:.0f}°{extra}")


def rest_heights(obj, arms):
    """Rest heights of the piece. With `arms`, only the sleeves."""
    names = {g.index: g.name for g in obj.vertex_groups}
    return [v.co.z for v in obj.data.vertices
            if not arms or any("rm." in names[g.group] and g.weight > .5 for g in v.groups)]


def clipping(meshes, dg, tree_type):
    """Greatest distance a point of an inner layer moves outside the clothing that covers it."""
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
        # Hands and feet below the hem or cuff are visible on purpose.
        hem = min(z for c in covers for z in rest_heights(meshes[c], inner == "body_arms")) + .035
        pts = shape(inner)[0]
        centre0 = (sum(p.x for p in pts) / max(1, len(pts)), sum(p.y for p in pts) / max(1, len(pts)),
                   sum(p.z for p in pts) / max(1, len(pts)))
        for (centre, normal), rest in zip(shape(inner)[2], meshes[inner].data.polygons):
            if rest.center.z < hem:
                continue
            # Only outward-facing faces can poke through clothing; ignores inner faces of thin straps/bands.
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
    print(f"\n{len(names)} characters: {'ALL OK' if ok else 'FAILURES FOUND'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
