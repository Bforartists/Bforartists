# SPDX-License-Identifier: GPL-2.0-or-later
"""Would collection visibility alone do? One FK and one IK collection for one limb, inside the limb's own collection, each with a driver on is_visible; and what the recorded shared layout needs."""
import sys, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import bpy
bpy.ops.wm.open_mainfile(filepath=os.path.join(R, "results", "rig_new.blend"))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); arm = rig.data
for f in [f for f in rig.animation_data.drivers if f.data_path.endswith(".hide")]: rig.animation_data.drivers.remove(f)
for p in rig.pose.bones: p.hide = False
def up(): rig.update_tag(); arm.update_tag(); bpy.context.view_layer.update()
limb = {"Arm.L": "ik_hand.L", "Leg.L": "ik_foot.L"}
for lc, sw in limb.items():
    L = arm.collections_all[lc]
    for kind, expr in (("FK", "v < 0.999"), ("IK", "v > 0.001")):
        c = arm.collections.new(lc + " " + kind, parent=L)
        for b in list(L.bones):
            names = [x.name for x in b.collections]
            if kind in names:
                c.assign(b); L.unassign(b); arm.collections_all[kind].unassign(b)
        fc = arm.driver_add('collections_all["%s"].is_visible' % c.name); d = fc.driver; d.type = 'SCRIPTED'; d.expression = expr
        v = d.variables.new(); v.name = "v"; v.targets[0].id = rig; v.targets[0].data_path = 'pose.bones["%s"]["ik"]' % sw
def vis(n, a): b = a.bones[n]; return any(c.is_visible_effectively for c in b.collections)
def show(t):
    e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    print("RES", t, {n: (vis(n, arm), vis(n, e)) for n in ("fk_hand.L", "ik_hand.L", "fk_foot.L", "ik_foot.L")}, "valid", [f.driver.is_valid for f in arm.animation_data.drivers])
up(); show("both ik 1 (original, evaluated)")
rig.pose.bones["ik_hand.L"]["ik"] = 0.0; up(); show("arm ik 0")
rig.pose.bones["ik_hand.L"]["ik"] = 1.0; up(); show("arm ik 1")
bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
for p in rig.pose.bones: p.select = p.name == "ik_hand.L"
bpy.ops.pose.hide(); up(); print("RES hide by hand stays", rig.pose.bones["ik_hand.L"].hide)
arm.collections_all["Arm.L"].is_visible = False; up(); show("Arm.L collection off")
