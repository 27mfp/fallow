"""Shrinks exported GLB files without changing how they look or animate.

Usage (from zona-morta/):
    python3 blender/glb_optimize.py survivor_male trader
    python3 blender/glb_optimize.py --all
    python3 blender/glb_optimize.py --characters

What it does, per file:
- Stores NORMAL as normalized signed bytes (KHR_mesh_quantization) instead of floats.
- Stores WEIGHTS_0 as normalized unsigned shorts (core glTF) instead of floats.
- Drops animation channels that are constant at the rest pose and reduces other
  constant channels to two keys.
- Drops TEXCOORD_0, since the models use flat colours. Textured files are skipped.
- Packs accessors into a few shared bufferViews to cut JSON size.

Node names, meshes, skins, clip names, key times of moving tracks and every
other accessor are kept, so the rig validator and Blender re-import keep working.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets", "models")

COMP = {
    5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4),
}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
CHARACTERS = ("survivor", "survivor_male", "survivor_female", "zombie_a", "zombie_b", "zombie_c",
              "raider", "trader", "scavenger", "boss")


def parse_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"{path}: not a glTF 2.0 binary")
    chunks = []
    pos = 12
    while pos < length:
        clen, ctype = struct.unpack_from("<II", data, pos)
        pos += 8
        chunks.append((ctype, data[pos:pos + clen]))
        pos += clen
    js = json.loads(chunks[0][1].decode("utf-8"))
    bin_data = chunks[1][1] if len(chunks) > 1 and chunks[1][0] == 0x004E4942 else b""
    return js, bin_data


def write_glb(path, js, bin_data):
    jb = json.dumps(js, separators=(",", ":")).encode("utf-8")
    jb += b" " * ((4 - len(jb) % 4) % 4)
    bin_data += b"\x00" * ((4 - len(bin_data) % 4) % 4)
    total = 12 + 8 + len(jb) + 8 + len(bin_data)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<II", len(jb), 0x4E4F534A))
        f.write(jb)
        f.write(struct.pack("<II", len(bin_data), 0x004E4942))
        f.write(bin_data)


def accessor_rows(js, bin_data, idx):
    acc = js["accessors"][idx]
    bv = js["bufferViews"][acc["bufferView"]]
    fmt, size = COMP[acc["componentType"]]
    n = NCOMP[acc["type"]]
    stride = bv.get("byteStride", size * n)
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    elem = struct.Struct("<" + fmt * n)
    return [elem.unpack_from(bin_data, base + i * stride) for i in range(acc["count"])]


def raw_accessor_bytes(js, bin_data, idx, out_stride):
    """Packs an accessor with rows of out_stride bytes (zero padded)."""
    acc = js["accessors"][idx]
    bv = js["bufferViews"][acc["bufferView"]]
    _, size = COMP[acc["componentType"]]
    elem_bytes = size * NCOMP[acc["type"]]
    src_stride = bv.get("byteStride", elem_bytes)
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    if src_stride == elem_bytes and out_stride == elem_bytes:
        return bin_data[base:base + acc["count"] * elem_bytes]
    rows = []
    for i in range(acc["count"]):
        start = base + i * src_stride
        row = bin_data[start:start + min(elem_bytes, src_stride)]
        rows.append(row + b"\x00" * (out_stride - len(row)))
    return b"".join(rows)


def quantize_normal(rows):
    out = bytearray()
    for x, y, z in rows:
        length = (x * x + y * y + z * z) ** 0.5
        if length < 1e-8:
            out += struct.pack("<bbbb", 0, 0, 127, 0)
            continue
        q = [max(-127, min(127, round(c / length * 127))) for c in (x, y, z)]
        out += struct.pack("<bbbb", q[0], q[1], q[2], 0)
    return bytes(out)


def quantize_weights(rows):
    # 16-bit normalized weights keep the clothing clearance checks within tolerance.
    out = bytearray()
    for row in rows:
        total = sum(max(0.0, w) for w in row)
        if total <= 0:
            out += struct.pack("<HHHH", 65535, 0, 0, 0)
            continue
        scaled = [max(0.0, w) / total * 65535.0 for w in row]
        q = [int(v) for v in scaled]
        remainder = 65535 - sum(q)
        order = sorted(range(len(q)), key=lambda i: scaled[i] - q[i], reverse=True)
        for i in order[:remainder]:
            q[i] += 1
        out += struct.pack("<HHHH", *q)
    return bytes(out)


def close(a, b, tol=1e-5):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def optimize_file(path):
    js, bin_data = parse_glb(path)
    old_size = os.path.getsize(path)
    old_accessors = js.get("accessors", [])
    old_views = js.get("bufferViews", [])
    if any("bufferView" not in acc or acc.get("sparse") for acc in old_accessors):
        return old_size, old_size
    if js.get("textures") or js.get("images") or "Texture" in json.dumps(js.get("materials", [])):
        return old_size, old_size  # Textured files keep their UVs and image bufferViews untouched.
    overrides = {}  # old accessor index -> (new accessor dict, bytes, byteStride or None)
    quantized = False

    # Mesh attributes: normals, skin weights and unused UVs (textured files are skipped above).
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            attrs.pop("TEXCOORD_0", None)
            if "NORMAL" in attrs:
                idx = attrs["NORMAL"]
                acc = old_accessors[idx]
                if acc.get("componentType") == 5126 and acc.get("type") == "VEC3" and idx not in overrides:
                    rows = accessor_rows(js, bin_data, idx)
                    new_acc = {"componentType": 5120, "normalized": True, "count": acc["count"], "type": "VEC3"}
                    overrides[idx] = (new_acc, quantize_normal(rows), 4)
                    quantized = True
            if "WEIGHTS_0" in attrs:
                idx = attrs["WEIGHTS_0"]
                acc = old_accessors[idx]
                if acc.get("componentType") == 5126 and acc.get("type") == "VEC4" and idx not in overrides:
                    rows = accessor_rows(js, bin_data, idx)
                    new_acc = {"componentType": 5123, "normalized": True, "count": acc["count"], "type": "VEC4"}
                    overrides[idx] = (new_acc, quantize_weights(rows), 8)

    # Animations: drop constant rest tracks and shorten other constant tracks.
    nodes = js.get("nodes", [])
    new_anim_accessors = []  # (new accessor dict, bytes)
    animations = []
    for clip in js.get("animations", []):
        old_samplers = clip.get("samplers", [])
        new_samplers = []
        new_channels = []
        const_input = {}  # (t0, t1) -> accessor reference tuple
        for channel in clip.get("channels", []):
            target = channel["target"]
            path_name = target.get("path")
            if path_name not in ("translation", "rotation", "scale") or "node" not in target:
                new_channels.append((channel, old_samplers[channel["sampler"]]))
                continue
            sampler = old_samplers[channel["sampler"]]
            if sampler.get("interpolation", "LINEAR") == "CUBICSPLINE":
                new_channels.append((channel, sampler))
                continue
            values = accessor_rows(js, bin_data, sampler["output"])
            first = values[0]
            if not all(close(row, first) for row in values[1:]):
                new_channels.append((channel, sampler))
                continue
            node = nodes[target["node"]]
            if "matrix" in node:
                new_channels.append((channel, sampler))
                continue
            default = [0.0, 0.0, 0.0] if path_name == "translation" else [0.0, 0.0, 0.0, 1.0] if path_name == "rotation" else [1.0, 1.0, 1.0]
            rest = node.get(path_name, default)
            if close(first, rest):
                continue  # Rest pose is the node default, so the channel is redundant.
            times = accessor_rows(js, bin_data, sampler["input"])
            if len(times) < 2:
                new_channels.append((channel, sampler))
                continue
            key = (times[0][0], times[-1][0])
            if key not in const_input:
                new_anim_accessors.append((
                    {"componentType": 5126, "count": 2, "type": "SCALAR", "min": [key[0]], "max": [key[1]]},
                    struct.pack("<ff", key[0], key[1]),
                ))
                const_input[key] = len(new_anim_accessors) - 1
            out_bytes = b"".join(struct.pack("<" + "f" * len(first), *first) for _ in range(2))
            new_anim_accessors.append((
                {"componentType": 5126, "count": 2, "type": "VEC4" if path_name == "rotation" else "VEC3"},
                out_bytes,
            ))
            new_channels.append((channel, {
                "input": ("new", const_input[key]),
                "output": ("new", len(new_anim_accessors) - 1),
                "interpolation": sampler.get("interpolation", "LINEAR"),
            }))
        if not new_channels:
            continue
        rebuilt_channels = []
        for channel, sampler in new_channels:
            entry = {
                "input": sampler["input"] if isinstance(sampler["input"], tuple) else ("old", sampler["input"]),
                "output": sampler["output"] if isinstance(sampler["output"], tuple) else ("old", sampler["output"]),
            }
            if sampler.get("interpolation"):
                entry["interpolation"] = sampler["interpolation"]
            new_samplers.append(entry)
            rebuilt_channels.append({"sampler": len(new_samplers) - 1, "target": channel["target"]})
        animations.append({"channels": rebuilt_channels, "name": clip.get("name", ""), "samplers": new_samplers})

    # Which old accessors are still referenced?
    referenced = set()

    def mark(value):
        if isinstance(value, bool):
            return
        if isinstance(value, int):
            referenced.add(value)
        elif isinstance(value, dict):
            for v in value.values():
                mark(v)
        elif isinstance(value, list):
            for v in value:
                mark(v)

    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mark(prim.get("attributes", {}))
            if "indices" in prim:
                mark(prim["indices"])
            for target in prim.get("targets", []):
                mark(target)
    for skin in js.get("skins", []):
        if "inverseBindMatrices" in skin:
            mark(skin["inverseBindMatrices"])
    for clip in animations:
        for sampler in clip["samplers"]:
            for key in ("input", "output"):
                ref = sampler[key]
                if ref[0] == "old":
                    referenced.add(ref[1])

    # Which accessors are vertex attributes, indices, or other data (animations, skin matrices).
    vertex_refs = set()
    index_refs = set()
    ibm_refs = set()
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            vertex_refs.update(prim.get("attributes", {}).values())
            if "indices" in prim:
                index_refs.add(prim["indices"])
    for skin in js.get("skins", []):
        if "inverseBindMatrices" in skin:
            ibm_refs.add(skin["inverseBindMatrices"])

    new_accessors = []
    groups = {}  # (kind, byteStride or None) -> list of (accessor entry, bytes)
    old_to_new = {}

    def add_accessor(acc, data, kind, stride=None):
        if kind == "vertex" and stride is None:
            stride = COMP[acc["componentType"]][1] * NCOMP[acc["type"]]
            stride += (4 - stride % 4) % 4
        entry = dict(acc)
        entry.pop("byteOffset", None)
        new_accessors.append(entry)
        groups.setdefault((kind, stride), []).append((entry, data))
        return len(new_accessors) - 1

    for idx in sorted(referenced):
        acc = old_accessors[idx]
        bv = old_views[acc["bufferView"]]
        kind = "vertex" if idx in vertex_refs else "index" if idx in index_refs else "ibm" if idx in ibm_refs else "other"
        if idx in overrides:
            new_acc, data, stride = overrides[idx]
            old_to_new[idx] = add_accessor(new_acc, data, kind, stride)
        elif kind == "vertex":
            elem = COMP[acc["componentType"]][1] * NCOMP[acc["type"]]
            stride = bv.get("byteStride") if bv.get("byteStride", elem) != elem else elem
            if stride % 4:
                stride += 4 - stride % 4
            data = raw_accessor_bytes(js, bin_data, idx, stride)
            old_to_new[idx] = add_accessor(acc, data, kind, stride)
        else:
            data = raw_accessor_bytes(js, bin_data, idx, COMP[acc["componentType"]][1] * NCOMP[acc["type"]])
            old_to_new[idx] = add_accessor(acc, data, kind)

    new_to_final = {}
    for i, (acc, data) in enumerate(new_anim_accessors):
        new_to_final[i] = add_accessor(acc, data, "other")

    # Vertex attributes share a strided view per stride; indices share one view; other data shares one view.
    new_bin = bytearray()
    new_views = []
    for kind, stride in sorted(groups, key=lambda k: (k[0], k[1] or 0)):
        view_index = len(new_views)
        while len(new_bin) % 4:
            new_bin.append(0)
        view_offset = len(new_bin)
        view = {"buffer": 0, "byteOffset": view_offset, "byteLength": 0}
        if kind == "vertex":
            view["byteStride"] = stride
            view["target"] = 34962
        elif kind == "index":
            view["target"] = 34963
        for entry, data in groups[(kind, stride)]:
            while len(new_bin) % 4:
                new_bin.append(0)
            entry["bufferView"] = view_index
            relative = len(new_bin) - view_offset
            if relative:
                entry["byteOffset"] = relative
            new_bin.extend(data)
        view["byteLength"] = len(new_bin) - view_offset
        new_views.append(view)
    while len(new_bin) % 4:
        new_bin.append(0)

    def resolve(ref):
        if isinstance(ref, tuple):
            return new_to_final[ref[1]] if ref[0] == "new" else old_to_new[ref[1]]
        return old_to_new[ref]

    # Rewrite references.
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            for key in list(attrs):
                attrs[key] = old_to_new[attrs[key]]
            if "indices" in prim:
                prim["indices"] = old_to_new[prim["indices"]]
            for target in prim.get("targets", []):
                for key in list(target):
                    target[key] = old_to_new[target[key]]
    for skin in js.get("skins", []):
        if "inverseBindMatrices" in skin:
            skin["inverseBindMatrices"] = old_to_new[skin["inverseBindMatrices"]]
    for clip in animations:
        for sampler in clip["samplers"]:
            sampler["input"] = resolve(sampler["input"])
            sampler["output"] = resolve(sampler["output"])
    if animations:
        js["animations"] = animations
    else:
        js.pop("animations", None)
    js["accessors"] = new_accessors
    js["bufferViews"] = new_views
    js["buffers"] = [{"byteLength": len(new_bin)}]

    if quantized:
        for key in ("extensionsUsed", "extensionsRequired"):
            ext = js.setdefault(key, [])
            if "KHR_mesh_quantization" not in ext:
                ext.append("KHR_mesh_quantization")

    write_glb(path, js, bytes(new_bin))
    new_size = os.path.getsize(path)
    return old_size, new_size


def main(argv):
    if "--all" in argv:
        names = sorted(f[:-4] for f in os.listdir(OUT) if f.endswith(".glb"))
    elif "--characters" in argv:
        names = list(CHARACTERS)
    else:
        names = [a for a in argv if not a.startswith("--")]
    if not names:
        print(__doc__)
        return 1
    total_old = total_new = 0
    for name in names:
        path = os.path.join(OUT, name + ".glb")
        if not os.path.exists(path):
            print(f"[skip] {name}: missing")
            continue
        old, new = optimize_file(path)
        total_old += old
        total_new += new
        print(f"[opt ] {name:22s} {old:8d} -> {new:8d} B ({new / old * 100:5.1f}%)")
    print(f"[opt ] {len(names)} files: {total_old / 1048576:.2f} MB -> {total_new / 1048576:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
