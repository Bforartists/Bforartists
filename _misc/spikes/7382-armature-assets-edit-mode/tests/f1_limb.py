# SPDX-License-Identifier: GPL-2.0-or-later
"""F1 (headless, #7382 fix round): how many bones are outside the limb, on every test rig with its true joints (expected 0) and on rigs with a second arm; then the save through
the wizard and through Asset Edit Mode on the two-arm chest, with the messages they return. -- [rig folder of the two-arm rig]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from mathutils import Vector
import bfa_rigging
from bfa_rigging import wizard as Z, contract as C, partedit as P
bfa_rigging.register()
X = bpy.context


def load(folder, name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(folder, name + ".blend"))
    info = json.load(open(os.path.join(folder, name + ".json")))
    r = bpy.data.objects[info["rig"]]
    X.view_layer.objects.active = r
    r.select_set(True)
    return r, info


def answer(info, rig):
    Z.begin(X, rig)
    Z.WZ["step"] = 0
    what = Z.limb_warning()
    tpl = info.get("template", "arm")
    truth = [Vector(t) for t in info["truth"]]
    Z.set_template(tpl, len(truth) if len(truth) != len(Z.TEMPLATES[tpl]["joints"]) else None)
    for i, t in enumerate(truth):
        o = Z.places()
        Z.set_joint(i, *o[min(range(len(o)), key=lambda q: (o[q][2] - t).length)][:2])
    Z.WZ["step"] = Z.steps().index("name")
    return what, Z.limb_warning()


mine = os.path.join(W, "review_r1", "my", "rigs")
cases = [(os.path.join(W, "blend"), "wz_" + n) for n in ("arm", "tail", "leg", "hindleg", "wing", "neck", "insect")]
cases += [(mine, n) for n in ("hero_arm", "gap_leg", "flat_arm", "two_arms", "rigify_leg", "cloudrig_leg", "arp_leg")]
for folder, name in cases:
    rig, info = load(folder, name)
    what, at_name = answer(info, rig)
    extra = C.outside_limb(rig, [j for _i, j in Z.filled()])
    print("F1", name, "bones", len(rig.data.bones), "outside", len(extra), extra[:6], "| what:", what.split(" bone")[0] if what else "-", "| name step:", at_name.split(" bone")[0] if at_name else "-")
    Z.end(X)
rig, info = load(mine, "two_arms")
answer(info, rig)
Z.WZ["name"] = "Left arm"
ok, msgs = Z.save(X)
print("F1 wizard save", ok, msgs, "| Asset Edit Mode line:", P.limb_warning())
ok2, msgs2 = P.mark_as_part(X)
print("F1 asset edit save", ok2, msgs2)
