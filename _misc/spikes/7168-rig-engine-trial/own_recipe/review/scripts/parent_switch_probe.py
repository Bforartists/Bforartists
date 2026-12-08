"""Keep-transform parent switch on leg_parent_switch.blend (ik_foot has an Armature constraint root/body, driven by
ik_foot["parent"]).

  bforartists -b --factory-startup <file> --python parent_switch_probe.py -- <out.json>

Methods:
  none      : switch, nothing else (the pop)
  setmatrix : pb.matrix = wanted after the switch (what 'visual keep' by a plain matrix copy does)
  targets   : basis = rest^-1 T^-1 wanted, T = sum w_i P_i P_i,rest^-1 read from the constraint (tester's method)
  measured  : A = M_final M_basis^-1 measured after the switch (no knowledge of the constraint), basis = A^-1 wanted
"""
import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rr import R
from mathutils import Matrix, Vector, Quaternion

OUT = sys.argv[sys.argv.index("--") + 1]
r = R([o.name for o in bpy.data.objects if o.type == 'ARMATURE'][0])
F, BODY = "ik_foot", "body"
con = r.pb[F].constraints["parent_switch"]
res = {}


def W(n):
    r.upd()
    return r.M(n)


def err(a, b):
    d = (a.translation - b.translation).length * 1000
    q = math.degrees(a.to_quaternion().rotation_difference(b.to_quaternion()).angle)
    s = max(abs(x - y) for x, y in zip(a.to_scale(), b.to_scale()))
    return [round(d, 4), round(min(q, 360 - q), 4), round(s, 5)]


def setup(body_rot_deg, start, end):
    r.reset()
    r.pb[F]["parent"] = start
    r.upd()
    r.move(BODY, (0.10, -0.05, 0.05), [(0, 0, 1), body_rot_deg])
    r.move(BODY, (0, 0, 0), [(1, 0, 0), body_rot_deg * 0.5])
    r.move(F, (0.05, -0.10, 0.12), [(1, 0, 0), 20])
    return W(F)


def method(name, wanted, end):
    r.pb[F]["parent"] = end
    r.upd()
    p = r.pb[F]
    if name == "setmatrix":
        r.set_world(F, wanted)
    elif name == "targets":
        T = Matrix(((0,) * 4,) * 4)
        for t in con.targets:
            Pi = r.M(t.subtarget) @ r.rest(t.subtarget).inverted()
            T = T + Pi * t.weight
        basis = r.rest(F).inverted() @ T.inverted() @ wanted
        p.matrix_basis = basis
    elif name == "measured":
        A = r.M(F) @ p.matrix_basis.inverted()
        p.matrix_basis = A.inverted() @ wanted
    r.upd()
    return err(wanted, r.M(F))


for body_rot in (0, 30):
    for start, end in ((0, 1), (1, 0), (0, 0.5)):
        key = "body_rot%d_%s_to_%s" % (body_rot, start, end)
        res[key] = {}
        for m in ("none", "setmatrix", "targets", "measured"):
            wanted = setup(body_rot, start, end)
            res[key][m] = method(m, wanted, end)
        print("SWITCH", key, res[key])
res["note"] = "values: [position mm, rotation deg, largest scale-component error] of ik_foot against its world matrix before the switch"
json.dump(res, open(OUT, "w"), indent=1)
