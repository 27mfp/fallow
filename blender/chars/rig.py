"""Gera os oito personagens fixos articulados, com os dez clips a 24 fps.

Uso (a partir de zona-morta/):
    blender --background --python blender/chars/rig.py
    blender --background --python blender/chars/rig.py -- survivor boss
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import anatomy as A  # noqa: E402
import motion  # noqa: E402
from characters import BUILDERS  # noqa: E402


VIEWS = (("Idle", 0), ("Walk", 0), ("Walk", 5), ("Walk", 10), ("Walk", 15), ("Attack", 3), ("Attack", 7))


def build_character(name):
    A.clear_scene()
    bpy.context.scene.render.fps = motion.FPS
    b = A.Rigged(name)
    b.tolerance = .016 if name == "raider" else .014 if name == "boss" else .011
    body = BUILDERS[name](b)
    soles = {k: [v * body.scale for v, w in zip(b.verts, b.weights) if v.z < .03 and v.x * s > 0 and "Foot." + k in w]
             for k, s in A.SIDES}
    # A roupa destes modelos é fixa: o que fica sempre tapado não é exportado.
    hidden = b.cull([motion.skinning(body, name, soles, *shot) for shot in VIEWS])
    arm = A.build_armature(name, body)
    mesh = b.finish(arm, body.scale)
    motion.animate(arm, body, name, soles)
    path = os.path.join(A.G.OUT, name + ".glb")
    A.export_glb(arm, [mesh], path)
    dims = mesh.dimensions
    print(f"[zm-rig] {name:10s} tris={b.tris()} ocultas={hidden} dims=({dims.x:.2f},{dims.y:.2f},{dims.z:.2f}) {os.path.getsize(path)} B")


def main():
    wanted = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    unknown = set(wanted) - set(BUILDERS)
    if unknown:
        raise SystemExit(f"Personagens desconhecidos: {sorted(unknown)}")
    for name in BUILDERS:
        if not wanted or name in wanted:
            build_character(name)


if __name__ == "__main__":
    main()
