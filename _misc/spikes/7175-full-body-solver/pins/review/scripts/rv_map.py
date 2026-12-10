"""Map of the plain biped for the review (bpy side). Written for the review; generic rule from the plain-chain test."""
import numpy as np
import puppet as pp

MX = "mixamorig:"
# Joint limits for the 'lim' form: the tester's guessed values, kept as data so the claims can be checked (box on the rotation vector, rad).
def _box(x, y, z): return [[-x, -y, -z], [x, y, z]]
LIMITS = {
    "Spine": _box(0.5, 0.35, 0.35), "Spine1": _box(0.5, 0.35, 0.35), "Spine2": _box(0.5, 0.35, 0.35),
    "Neck": _box(0.6, 0.8, 0.5), "Head": _box(0.5, 0.8, 0.4), "HeadTop_End": _box(0.01, 0.01, 0.01),
    "LeftShoulder": _box(0.4, 0.4, 0.4), "RightShoulder": _box(0.4, 0.4, 0.4),
    "LeftArm": _box(2.0, 2.0, 2.0), "RightArm": _box(2.0, 2.0, 2.0),
    "LeftHand": _box(0.9, 0.5, 0.9), "RightHand": _box(0.9, 0.5, 0.9),
    "LeftUpLeg": _box(1.4, 0.7, 0.8), "RightUpLeg": _box(1.4, 0.7, 0.8),
    "LeftFoot": _box(0.7, 0.4, 0.5), "RightFoot": _box(0.7, 0.4, 0.5),
    "LeftToeBase": _box(0.7, 0.1, 0.1), "RightToeBase": _box(0.7, 0.1, 0.1),
    "LeftToe_End": _box(0.01, 0.01, 0.01), "RightToe_End": _box(0.01, 0.01, 0.01),
}
HINGES = {"LeftForeArm": "LeftHand", "RightForeArm": "RightHand", "LeftLeg": "LeftFoot", "RightLeg": "RightFoot"}


def build_map(arm, mesh_names, limits=True):
    bones = [b for b in arm.data.bones if b.use_deform]
    names = [b.name for b in bones]; ns = set(names)
    def dpar(b):
        p = b.parent
        while p is not None and p.name not in ns: p = p.parent
        return p.name if p else None
    par = {n: dpar(arm.data.bones[n]) for n in names}
    kids = {n: [k for k in names if par[k] == n] for n in names}
    roots = [n for n in names if par[n] is None]; leaves = [n for n in names if not kids[n]]
    J = {n: dict(parent=par[n], bone=n, end="head", kind="ball") for n in names}
    for n in leaves: J[n + ".tip"] = dict(parent=n, bone=n, end="tail", kind="tip")
    m = dict(format=2, engine="plain", subject="A", armature=arm.name, meshes=list(mesh_names), joints=J,
             frame=dict(up=[0, 0, 1.0], forward=[0, -1.0, 0]),
             size=dict(root=roots[0], ground=[MX + "RightToe_End.tip"], ratio=0.925, normalise=dict(height_m=1.75, accept=[0.0, 1e9])),
             mesh_follow={n: n for n in names}, fk={n: dict(control=n, gain=1.0) for n in names if n != roots[0]},
             limbs={}, pins=dict(default=[], parts={}, orient=[]), solver={}, scenarios={}, roles={}, root_ctrl=roots[0])
    if limits:
        for n, b in LIMITS.items(): m["joints"][MX + n]["box_rad"] = b
        for n, ch in HINGES.items():
            e = m["joints"][MX + n]; e["kind"] = "hinge"; e["hinge"] = dict(axis="chain_normal", child=MX + ch, bend_deg=[0, 150])
    return m


class MyRig(pp.Rig):
    """the kit's Rig; the root bone gets one write item that sets both its rotation and its location (kit item kind 'ik_target')."""
    def plan(self, mode):
        items = super().plan(mode)
        r = self.map["root_ctrl"]; items.append((r, "ik_target", r, 1.0)); items.sort(key=lambda it: self.depth[it[0]])
        return items
