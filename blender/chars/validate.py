"""Valida os .glb exportados: bytes magicos 'glTF', tamanho > 1 KB e tris por accessor JSON.

Os dez personagens têm orçamento e contratos próprios em validate_rig.py.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "assets", "models")

CHARACTERS = {"survivor", "survivor_male", "survivor_female", "zombie_a", "zombie_b", "zombie_c",
              "raider", "trader", "scavenger", "boss"}

ok = True
rows = []
for name in sorted(os.listdir(OUT)):
    if not name.endswith(".glb") or name[:-4] in CHARACTERS:
        continue
    p = os.path.join(OUT, name)
    size = os.path.getsize(p)
    with open(p, "rb") as f:
        magic = f.read(4)
        version, length = struct.unpack("<II", f.read(8))
        clen, ctype = struct.unpack("<II", f.read(8))
        js = json.loads(f.read(clen))
    tris = 0
    mats = len(js.get("materials", []))
    for m in js.get("meshes", []):
        for prim in m.get("primitives", []):
            idx = prim.get("indices")
            if idx is not None:
                tris += js["accessors"][idx]["count"] // 3
            else:
                tris += js["accessors"][prim["attributes"]["POSITION"]]["count"] // 3
    good = magic == b"glTF" and size > 1024 and tris > 0 and tris < 1200
    ok &= good
    rows.append((name, size, tris, mats, version, good))
    print(f"[{'OK ' if good else 'BAD'}] {name:16s} {size:6d} B  tris={tris:4d}  mats={mats}  glTF v{version}")

print(f"\n{len(rows)} ficheiros — {'TUDO OK' if ok else 'FALHAS DETETADAS'}")
sys.exit(0 if ok else 1)
