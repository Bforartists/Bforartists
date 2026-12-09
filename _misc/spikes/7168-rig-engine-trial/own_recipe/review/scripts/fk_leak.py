"""FK keys must not move the IK pose. Every FK control of every limb, 30 deg on each local axis, IK on, foot/hand posed.
  bforartists -b --factory-startup <file> --python fk_leak.py -- <armature> <fk names comma> <ik controls comma>
"""
import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rr import R
a = sys.argv[sys.argv.index("--") + 1:]
r = R(a[0])
fks = a[1].split(",")
iks = a[2].split(",")
DEF = [b.name for b in r.bones if b.use_deform]


def base():
    r.reset()
    for n in iks:
        r.move(n, (0.03, -0.05, 0.06), [(1, 0, 0), 15])
    r.upd()
    return {n: r.M(n) for n in DEF}


worst = (0, None)
B0 = base()
for f in fks:
    for ax in range(3):
        base()
        r.local_rot(f, ax, 30)
        r.upd()
        for n in DEF:
            d = (r.M(n).translation - B0[n].translation).length * 1000
            if d > worst[0]:
                worst = (d, "%s axis %d -> %s" % (f, ax, n))
print("FKLEAK max deform move mm", round(worst[0], 4), worst[1])
