"""Reviewer inspection of the Rig Creator light biped (read only, in memory): arm/leg/spine chains, twist split, spine1 twist vs hips, IK constraints + drivers.
bforartists -b ... --python insp.py -- <out.txt>"""
import sys, math, bpy
import numpy as np
from mathutils import Quaternion, Vector, Matrix
OUT = sys.argv[sys.argv.index("--") + 1]
ob = bpy.data.objects["RC RIG BIPED Light"]; pb = ob.pose.bones; L = []
def p(*a): L.append(" ".join(str(x) for x in a))
def upd(): bpy.context.view_layer.update()
def chain_up(n):
    out = []; b = ob.data.bones[n]
    while b: out.append(b.name); b = b.parent
    return out
def cons(n): return [(c.type, getattr(c, "subtarget", ""), round(c.influence, 3), getattr(c, "mix_mode", ""), getattr(c, "owner_space", ""), getattr(c, "target_space", ""), [t.subtarget + ":%.2f" % t.weight for t in getattr(c, "targets", [])]) for c in pb[n].constraints if not c.mute]
def rest_q(n): return ob.data.bones[n].matrix_local.to_quaternion()
def world_q(n): return pb[n].matrix.to_quaternion()
def rel_rot(n):  # rotation of bone n now vs rest, in the bone's rest frame: (angle deg, axis in bone frame)
    q = rest_q(n).inverted() @ world_q(n) @ rest_q(n).inverted().inverted()
    q = rest_q(n).inverted() @ (world_q(n) @ rest_q(n).inverted()) @ rest_q(n)
    a = q.angle if q.angle <= math.pi else 2 * math.pi - q.angle
    return round(math.degrees(a), 2), [round(v, 3) for v in q.axis]
def twist_deg(qrel):  # twist part about Y of a quaternion in the bone frame
    w, x, y, z = qrel; t = 2 * math.atan2(y, w); t = (t + math.pi) % (2 * math.pi) - math.pi; return math.degrees(t)
def local_rel(child, parent):  # child's world rotation relative to parent's world rotation, in child's rest frame, minus rest relation
    Rc = world_q(child); Rp = world_q(parent); Rc0 = rest_q(child); Rp0 = rest_q(parent)
    q = (Rp0 @ Rc0.inverted().inverted()).inverted()  # placeholder
    rel_now = Rp.inverted() @ Rc; rel0 = Rp0.inverted() @ Rc0
    return rel0.inverted() @ rel_now   # in child rest frame
def reset():
    for b in pb:
        b.location = (0, 0, 0); b.rotation_quaternion = (1, 0, 0, 0); b.rotation_euler = (0, 0, 0); b.scale = (1, 1, 1)
    upd()

reset()
p("== chains (bone <- parents) and constraints")
for n in ["def_arm_UP_R.001", "def_arm_UP_R.002", "def_arm_DOWN_R.001", "def_arm_DOWN_R.002", "def_hand_R", "rot_arm_R.001", "rot_arm_R.002", "rot_arm_R.003", "fk_arm_R.001", "fk_arm_R.002", "fk_arm_R.003", "ik_arm_R.001", "ik_arm_R.002",
          "def_leg_UP_R.001", "def_leg_UP_R.002", "def_leg_DOWN_R.001", "rot_leg_R.001", "rot_leg_R.002", "rot_leg_R.003", "fk_leg_R.001",
          "def_spine.001", "def_spine.002", "def_spine.003", "def_spine.004", "hips", "shoulders", "rot_spine_DOWN.001", "rot_spine_DOWN.002", "rot_spine_UP.001", "rot_spine_UP.002"]:
    if n not in pb: p(n, "MISSING"); continue
    p(n, "deform", ob.data.bones[n].use_deform, "chain", chain_up(n)[:7]); p("    cons", cons(n))
# who copies the cont_* / sub bones of the arm
p("== bones whose name has 'arm_R' or 'subarm_R' and their constraints")
for b in ob.data.bones:
    if ("arm_R" in b.name or "subarm_R" in b.name) and "finger" not in b.name and "thumb" not in b.name and "pinky" not in b.name:
        p(" ", b.name, "par", b.parent.name if b.parent else None, "def", b.use_deform, cons(b.name))

p("== twist split: fk_arm_R.001 turned 40 deg about its own Y (roll) alone")
for ctl, reads in [("fk_arm_R.001", ["rot_arm_R.001", "def_arm_UP_R.001", "def_arm_UP_R.002", "def_arm_DOWN_R.001"]), ("fk_arm_R.002", ["rot_arm_R.002", "def_arm_DOWN_R.001", "def_arm_DOWN_R.002", "def_hand_R"]),
                   ("fk_arm_R.003", ["rot_arm_R.003", "def_hand_R", "def_arm_DOWN_R.002"]), ("fk_leg_R.001", ["rot_leg_R.001", "def_leg_UP_R.001", "def_leg_UP_R.002"]), ("fk_leg_R.002", ["rot_leg_R.002", "def_leg_DOWN_R.001", "def_leg_DOWN_R.002"]),
                   ("fk_leg_R.003", ["rot_leg_R.003", "def_feet_R.001"])]:
    for ax, nm in [((0, 1, 0), "Y roll"), ((1, 0, 0), "X"), ((0, 0, 1), "Z")]:
        reset(); pb[ctl].rotation_quaternion = Quaternion(ax, math.radians(40)); upd()
        p("  %s %s 40 deg:" % (ctl, nm), "; ".join("%s %s" % (r, rel_rot(r)) for r in reads if r in pb))
reset()
p("== spine1 twist vs hips: random poses of hips / shoulders / rot_spine_* (in the rig's own controls)")
rng = np.random.default_rng(3); rows = []
for k in range(40):
    reset()
    for c in ["hips", "shoulders", "rot_spine_DOWN.001", "rot_spine_DOWN.002", "rot_spine_UP.001", "rot_spine_UP.002", "Root_hip"]:
        e = rng.uniform(-0.4, 0.4, 3); pb[c].rotation_quaternion = Matrix.Rotation(e[0], 3, 'X').to_quaternion() @ Matrix.Rotation(e[1], 3, 'Y').to_quaternion() @ Matrix.Rotation(e[2], 3, 'Z').to_quaternion()
    upd()
    q1 = local_rel("def_spine.002", "def_spine.001"); q2 = local_rel("def_spine.003", "def_spine.002"); q3 = local_rel("def_spine.004", "def_spine.003")
    rows.append((twist_deg(q1), math.degrees(q1.angle), twist_deg(q2), math.degrees(q2.angle), twist_deg(q3), math.degrees(q3.angle)))
A = np.array(rows)
p("  spine1 local (rel hips): twist |max| %.3f deg, total angle max %.1f deg" % (np.abs(A[:, 0]).max(), A[:, 1].max()))
p("  spine2 local (rel spine1): twist |max| %.3f deg, total angle max %.1f deg" % (np.abs(A[:, 2]).max(), A[:, 3].max()))
p("  spine3 local (rel spine2): twist |max| %.3f deg, total angle max %.1f deg" % (np.abs(A[:, 4]).max(), A[:, 5].max()))
# twist turned by each control alone (about the bone's own Y)
for c in ["hips", "shoulders", "rot_spine_DOWN.001", "rot_spine_DOWN.002", "rot_spine_UP.001", "rot_spine_UP.002"]:
    reset(); pb[c].rotation_quaternion = Quaternion((0, 1, 0), math.radians(30)); upd()
    out = []
    for ch, pa in [("def_spine.001", None), ("def_spine.002", "def_spine.001"), ("def_spine.003", "def_spine.002"), ("def_spine.004", "def_spine.003"), ("def_spine.005", "def_spine.004")]:
        if pa is None: q = rest_q(ch).inverted() @ world_q(ch); out.append("%s world twist %.1f" % (ch, twist_deg(q)))
        else: q = local_rel(ch, pa); out.append("%s local twist %.1f swing+twist %.1f" % (ch, twist_deg(q), math.degrees(q.angle)))
    hd = ob.matrix_world @ pb["def_spine.001"].head; p("  %s Y 30 deg alone: %s ; hips joint head moves %.1f mm" % (c, "; ".join(out), (hd - ob.matrix_world @ ob.data.bones["def_spine.001"].head_local).length * 1e3))
reset()
p("== IK constraints on the limb chains, their influence, and drivers")
for b in pb:
    for c in b.constraints:
        if c.type == "IK": p("  IK on", b.name, "target", c.subtarget, "pole", getattr(c, "pole_subtarget", ""), "chain", c.chain_count, "infl", round(c.influence, 3), "mute", c.mute, "stretch", round(b.ik_stretch, 3))
ad = ob.animation_data
if ad:
    for d in ad.drivers:
        dp = d.data_path
        if ("constraints" in dp and ("arm" in dp or "leg" in dp)) and "finger" not in dp and "thumb" not in dp and "pinky" not in dp:
            v = d.driver; p("  DRV", dp, d.array_index, "type", v.type, "expr", v.expression, "valid", v.is_valid, "vars", [(x.name, x.type, [(t.id.name if t.id else None, t.data_path, t.bone_target) for t in x.targets]) for x in v.variables])
p("== custom properties / property groups on object, armature, pose bones (names only)")
p("  object keys", list(ob.keys())); p("  armature keys", list(ob.data.keys()))
for b in pb:
    if b.keys(): p("  bone", b.name, list(b.keys()))
p("  object rna props not default:", [k for k in dir(ob) if k.lower().startswith(("rc", "rig_c", "rigc"))])
open(OUT, "w").write("\n".join(L)); print("DONE")
