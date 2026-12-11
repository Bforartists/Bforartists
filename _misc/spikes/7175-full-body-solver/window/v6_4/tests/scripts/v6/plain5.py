# W5: copy of v5/scripts/plain5.py (the auto map of the plain biped), unchanged, so that this folder is self-contained
"""V5: the map of the plain biped built from its bones alone (the auto map of the plain-chain test, copied from its plain.py auto_map; nothing about the character is typed in).
Difference to that map: the root bone is written with the V5 format field translate.rotates (the same bone is the rotating joint and the translate control), so the plain-chain
workaround class (PlainRig) is not needed; the size is given as size.scale_m (field added in stage 2)."""
import json, os
import numpy as np


def auto_map(arm, mesh_names, subject="A"):
    bones = [b for b in arm.data.bones if b.use_deform]
    names = [b.name for b in bones]; nset = set(names)
    def dpar(b):
        p = b.parent
        while p is not None and p.name not in nset: p = p.parent
        return p.name if p else None
    par = {b.name: dpar(b) for b in bones}
    kids = {n: [m for m in names if par[m] == n] for n in names}
    roots = [n for n in names if par[n] is None]
    leaves = [n for n in names if not kids[n]]
    J = {n: dict(parent=par[n], bone=n, end="head", kind="ball") for n in names}
    for n in leaves: J[n + ".tip"] = dict(parent=n, bone=n, end="tail", kind="tip")
    parts = {}
    for n in leaves:
        p = par[n]; parts["pin:" + n] = ([p] if p else []) + [n, n + ".tip"]
    pts = np.array([np.array(arm.data.bones[n].head_local) for n in names] + [np.array(arm.data.bones[n].tail_local) for n in leaves])
    diag = float(np.linalg.norm(pts.max(0) - pts.min(0)))
    m = dict(format=2, engine="plain", subject=subject, note="generated from the bones only (V5: translate.rotates, size.scale_m)", armature=arm.name, meshes=list(mesh_names), joints=J,
             frame=dict(up=[0, 0, 1.0], forward=[0, -1.0, 0]),
             size=dict(root=roots[0], ground=[leaves[-1] + ".tip"], ratio=0.925, normalise=dict(height_m=1.75, accept=[0.0, 1e9]), scale_m=0.54 * diag),
             mesh_follow={n: n for n in names}, fk={n: dict(control=n, gain=1.0) for n in names if n != roots[0]}, limbs={}, pins=dict(default=[], parts=parts, orient=[]), solver={}, scenarios={}, roles={},
             translate=dict(control=roots[0], anchor=roots[0], rotates=True))
    return m
