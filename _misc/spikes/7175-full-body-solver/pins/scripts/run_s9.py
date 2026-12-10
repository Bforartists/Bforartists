"""S9: can a pin sit mid-bone? A helper bone (in memory only, never saved) is added at 50 % of the right forearm; the map lists it as a tip joint under the forearm joint.
Compare: pin at mid-forearm + hips, against pin at the elbow + hips. Hand tip moved on a small circle."""
import sys
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/scripts"))
import numpy as np, bpy, pinslib as pl, scen as sc
mx = pl.mx
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
fa = arm.data.edit_bones[mx("RightForeArm")]
eb = arm.data.edit_bones.new("PINPOINT_mid_forearm_R"); eb.head = (fa.head + fa.tail) * 0.5; eb.tail = eb.head + (fa.tail - fa.head).normalized() * 0.02; eb.parent = fa; eb.use_connect = False; eb.use_deform = False
bpy.ops.object.mode_set(mode='OBJECT')
def extra(m):
    m["joints"]["pinmid"] = dict(parent=mx("RightForeArm"), bone="PINPOINT_mid_forearm_R", end="head", kind="tip")
LIM = "--nolim" not in sys.argv; R, m = pl.make_rig(limits=LIM, tag="_mid", extra=extra); S = R.S; ix = S.idx
R.map["pins"]["parts"].update(sc.PARTS); R.map["pins"]["parts"]["mid"] = ["pinmid"]
sc.PART_LABEL["mid"] = ("mid-bone pin", "pinmid")
P0 = S.P0; mid = P0[ix["pinmid"]]; el = P0[ix[mx("RightForeArm")]]; tip = P0[ix[mx("RightHand.tip")]]
print("mid point at %.1f mm from the elbow joint; forearm length to tip %.1f mm" % (np.linalg.norm(mid - el) * 1e3, np.linalg.norm(tip - el) * 1e3))
r_ = 0.5 * float(np.linalg.norm(tip - el))
targets = [("tip fwd", sc.FWD), ("tip up", sc.UP), ("tip back", -sc.FWD)]
faces = pl.mesh_faces()
for vn, part in (("mid", "mid"), ("elbow", "elbR")):
    solver = pl.make_solver(R, orient=[mx("Hips")]); recs = []; arrs = {k: [] for k in ("P0", "P1", "M0", "M1", "target", "start", "pin_j")}
    for lab, d in targets:
        pl.reset(R); pose = R.rest_pose(); piv = mid if vn == 'mid' else el; tgt = piv + 0.97 * float(np.linalg.norm(tip - piv)) * d   # on the sphere the tip can reach around the pivot
        rec, _, ar = pl.run_drag(R, solver, pose, ix[mx("RightHand.tip")], tgt, ["hips", part])
        rec["label"] = lab
        rec["pin_part_point_move_mm"] = [p for p in rec["pins"]]
        rec["elbow_move_mm"] = rec["named_move_mm"]["elbowR"]; recs.append(rec)
        for k in arrs: arrs[k].append(ar[k] if k != "pin_j" else np.pad(ar[k], (0, 12 - len(ar[k])), constant_values=-1))
        print("S9", vn, lab, "miss %.1f | pin max %.3f | elbow moved %.1f | shoulder %.1f | head %.0f hips %.0f | undo %.1e" % (rec["target_miss_mm"], rec["pin_move_max_mm"], rec["elbow_move_mm"], rec["named_move_mm"]["shoulderR"], rec["named_move_mm"]["head"], rec["named_move_mm"]["hips"], rec["undo_joint_diff_mm"]), flush=True)
    meta = dict(scenario="S9", variant=vn, note="pin mid-forearm (helper bone) + hips against pin elbow + hips", pinned=["hips", part], pin_labels={p: [sc.PART_LABEL[p][0], sc.PART_LABEL[p][1]] for p in ("hips", part)},
                targets=[t[0] for t in targets], joint_names=S.names, records=recs)
    pl.dump(pl.W + "results/S9_%s%s.json" % (vn, "" if LIM else "_nolim"), meta)
    np.savez_compressed(pl.W + "results/npz/S9_%s%s.npz" % (vn, "" if LIM else "_nolim"), **{k: np.array(v) for k, v in arrs.items()})
