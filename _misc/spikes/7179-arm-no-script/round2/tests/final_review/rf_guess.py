# #7179 final check: the most serious findings of the guess review, tried again on the joined code.
import os, sys
sys.path.insert(0, os.environ["RF_HERE"])
from rf_lib import *
import rig_guess_panel as PN
FILE = bpy.data.filepath; N = os.path.basename(FILE); O.register(); PN.register()
def everything(r):
    ch = [(p.name, *(tuple(round(v, 5) for v in getattr(p, c)) for c in ("location", "scale", "rotation_quaternion", "rotation_euler", "rotation_axis_angle"))) for p in r.pose.bones]
    return {"curves": curves(r), "channels": ch, "desc": [k for o in [r.data, *r.data.bones] for k in o.keys() if k.startswith("bfa_rig")], "collections": len(r.data.collections_all), "actions": len(bpy.data.actions), "props": [(p.name, k, str(p[k])) for p in r.pose.bones for k in p.keys()]}
# 1 Guess button, Auto Key on, animated rig AND an unkeyed pose change on screen
r = start(FILE); ts = bpy.context.scene.tool_settings
g = rig_guess.guess(r); l = next(x for x in g["limbs"] if x["status"] == "guessed" and x["kind"] == "arm" and x["side"] == "right")
animate(r, l); fr(12); ts.use_keyframe_insert_auto = True
p = r.pose.bones[l["ik_control"]]; p.location.x += .07; q = r.pose.bones[l["fk_controls"][0]]; q.location.y += 0; up(r)
a, s = everything(r), snap(r); bpy.ops.bfa_rig.guess(); b = everything(r)
print("RFG", N, "guess button on animated rig: differs in", [k for k in a if a[k] != b[k]], "shown moved %.4f" % gap(s, snap(r))[0], "offered", sum(x.usable for x in bpy.context.window_manager.bfa_rig_limbs))
# an UNKEYED change of a KEYED channel
q = r.pose.bones[l["fk_controls"][0]]; q.matrix_basis = Quaternion((0, 0, 1), .5).to_matrix().to_4x4(); up(r); a, s = everything(r), snap(r); bpy.ops.bfa_rig.guess()
print("RFG", N, "unkeyed change of a keyed control before Guess: kept", a == everything(r), "moved %.3f" % gap(s, snap(r))[0])
# 6 posed torso and shoulder: same limbs offered
base = sorted((x["side"], x["kind"]) for x in g["limbs"] if x["status"] == "guessed")
r = start(FILE)
for n in r.pose.bones[l["fk_controls"][0]].parent_recursive:
    n.rotation_mode = n.rotation_mode; n.matrix_basis = Quaternion((.4, 1, .2), .35).to_matrix().to_4x4() @ n.matrix_basis
up(r); g2 = rig_guess.guess(r); print("RFG", N, "posed parents: same offer", base == sorted((x["side"], x["kind"]) for x in g2["limbs"] if x["status"] == "guessed"))
# 3 + 2 keyed snaps play back, the number told is the miss
r = start(FILE); g = rig_guess.guess(r); rig_guess.write_description(r, g); animate(r, l); r.animation_data.action = None; ts = bpy.context.scene.tool_settings; ts.use_keyframe_insert_auto = True
sw, sp = r.pose.bones[l["switch_bone"]], l["switch_prop"]; r.data.bones.active = r.data.bones[l["ik_control"]]; IK = r.pose.bones[l["ik_control"]]
kept = {}
for f, mv in ((5, (.05, -.05, .08)), (15, (-.06, .04, .12))):
    fr(f); sw[sp] = type(sw[sp])(l["ik_value"]); IK.location = mv; up(r); want = snap(r); bpy.ops.bfa_rig.snap_ik_to_fk('EXEC_DEFAULT', True); told = O.LAST["residual_mm"]
    sw[sp] = type(sw[sp])(l["fk_value"]); up(r); kept[f] = snap(r); print("RFG", N, "snap FK to IK at", f, "told %.4f measured %.4f" % (told, gap(want, kept[f])[0]))
for f in kept: fr(f); print("RFG", N, "playback at", f, "%.4f mm" % gap(kept[f], snap(r))[0])
want = snap(r); bpy.ops.bfa_rig.snap_fk_to_ik('EXEC_DEFAULT', True); told = O.LAST["residual_mm"]; sw[sp] = type(sw[sp])(l["ik_value"]); up(r); print("RFG", N, "snap IK to FK told %.4f measured %.4f" % (told, gap(want, snap(r))[0]))
c = curves(r); s = snap(r); res = bpy.ops.bfa_rig.snap_fk_to_ik('EXEC_DEFAULT', True); print("RFG", N, "snap IK to FK while in IK:", res, O.LAST["op"], "nothing changed", c == curves(r), "%.4f" % gap(s, snap(r))[0])
# 4 broken guesses
import copy
r = start(FILE); P = rig_guess.Probe(r); P.snapshot(); o = next(x for x in g["limbs"] if x["status"] == "guessed" and x["kind"] == "arm" and x["side"] == "left"); out = []
for what, k in (("FK other side", {"fk_controls": o["fk_controls"]}), ("IK other side", {"ik_control": o["ik_control"]}), ("switch other side", {"switch_bone": o["switch_bone"], "switch_prop": o["switch_prop"]}), ("swapped", {"ik_value": l["fk_value"], "fk_value": l["ik_value"]}), ("no pole", {"pole_control": None, "pole_role": None})):
    m = copy.deepcopy(l); m.update(k)
    try: v = rig_guess.self_check(P, {"limbs": [m]}, 0)
    except Exception as e: v = type(e).__name__
    out.append((what, v))
print("RFG", N, "broken guesses, test snap %:", out)
# 7 rows of another rig are not confirmed; renamed bone refused
r = start(FILE); bpy.ops.bfa_rig.guess(); wm = bpy.context.window_manager
bpy.ops.object.mode_set(mode='OBJECT'); d = r.copy(); d.data = r.data.copy(); bpy.context.collection.objects.link(d); bpy.context.view_layer.objects.active = d; bpy.ops.bfa_rig.guess()
for x in wm.bfa_rig_limbs: x.use = False
bpy.context.view_layer.objects.active = r; print("RFG", N, "Confirm offered on the first rig after guessing a second:", bpy.ops.bfa_rig.guess_confirm.poll())
bpy.ops.bfa_rig.guess(); n0 = len([x for x in wm.bfa_rig_limbs if x.usable]); r.data.bones[l["ik_control"]].name = "renamed"
try: print("RFG renamed", bpy.ops.bfa_rig.guess_confirm())
except RuntimeError as e: print("RFG", N, "renamed bone:", str(e).strip(), "left behind", len(everything(r)["desc"]))
