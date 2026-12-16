"""F5 twist sweep: IK hand turned about the posed forearm axis with a bent wrist and a bent elbow; a mesh vertex ring at mid-forearm is tracked.
  bforartists -b -Y --factory-startup <rig.blend> --python f5_twist_sweep.py -- <out.json>
Reports the angle step per 15 degrees of hand turn (an even half twist gives about 7.5 per step), the largest jump and the number of reversals."""
import bpy, sys, json, math
from mathutils import Matrix, Vector
OUT = sys.argv[sys.argv.index("--") + 1]
WRIST = float(sys.argv[sys.argv.index("--") + 2]) if len(sys.argv) > sys.argv.index("--") + 2 else 40.0     # wrist bend, degrees
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
mo = [o for o in bpy.data.objects if o.type == 'MESH'][0]
pb = rig.pose.bones
IKH = pb["ik_hand.L"]


MW = rig.matrix_world


def H(n):
    return MW @ pb[n].head


def upd():
    rig.update_tag(); bpy.context.view_layer.update()


def verts():
    me = mo.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    v = [mo.matrix_world @ x.co for x in me.vertices]
    mo.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    return v


def rot_about(p, point, axis, deg):
    R = Matrix.Translation(point) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-point)
    p.matrix = MW.inverted() @ R @ MW @ p.matrix
    upd()


for p in pb:
    p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0)
IKH["ik"] = 1.0; IKH["parent"] = 0
upd()
# bend the elbow: pull the hand toward the shoulder, then bend the wrist 40 deg about the elbow hinge axis
sh = H("DEF-upper_arm.L"); wr = (MW @ IKH.head)
IKH.matrix = MW.inverted() @ Matrix.Translation((sh - wr) * 0.45) @ MW @ IKH.matrix
upd()
el = H("DEF-forearm.L"); wr = H("DEF-hand.L")
axis_f = (wr - el).normalized()
hinge = (el - sh).cross(wr - el)
if len(sys.argv) > sys.argv.index("--") + 3 and sys.argv[-1] == "side":      # bend the wrist sideways (about the axis in the bend plane) instead of about the elbow hinge
    hinge = hinge.cross(wr - el)
rot_about(IKH, (MW @ IKH.head), hinge.normalized(), WRIST)
el = H("DEF-forearm.L"); wr = H("DEF-hand.L")
axis_f = (wr - el).normalized()
bend_deg = math.degrees((el - sh).angle(wr - el))
V0 = verts()
mid = (el + wr) / 2
ring = [i for i, v in enumerate(V0) if abs((v - mid).dot(axis_f)) < 0.01 and ((v - mid) - axis_f * (v - mid).dot(axis_f)).length > 0.01]
vi = sorted(ring, key=lambda i: ((V0[i] - mid) - axis_f * (V0[i] - mid).dot(axis_f)).length)[0] if ring else None
res = {"wrist_bend_axis": "side" if sys.argv[-1] == "side" else "hinge", "wrist_bend_deg": WRIST, "elbow_bend_deg": round(180 - bend_deg, 1), "ring_vertices": len(ring), "tracked_vertex": vi}
base = {n: pb[n].matrix.copy() for n in ("ik_hand.L",)}
ref = None
angles = []
for k in range(-10, 11):                      # -150 .. 150 deg in 15 deg steps
    for p in (IKH,):
        p.matrix = base["ik_hand.L"]
    upd()
    rot_about(IKH, (MW @ IKH.head), axis_f, 15.0 * k)
    el2 = H("DEF-forearm.L"); wr2 = H("DEF-hand.L")
    ax = (wr2 - el2).normalized()
    v = verts()[vi]
    d = (v - el2) - ax * (v - el2).dot(ax)
    if ref is None:
        ref = d.normalized(); ref_t = ax.cross(ref).normalized()
    ang = math.degrees(math.atan2(d.dot(ref_t), d.dot(ref)))
    angles.append((15 * k, ang))
steps = []
for (a0, v0), (a1, v1) in zip(angles, angles[1:]):
    s = v1 - v0
    s = (s + 180) % 360 - 180
    steps.append(round(s, 2))
res["steps_deg_per_15"] = steps
res["largest_step"] = max(steps, key=abs)
res["reversals"] = sum(1 for s in steps if s < 0)
res["steps_outside_5_to_10"] = sum(1 for s in steps if not 5.0 <= s <= 10.0)
json.dump(res, open(OUT, "w"), indent=1)
print("F5", json.dumps(res))
