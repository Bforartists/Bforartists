"""review test H: Auto key on, pins, undo / redo, and a frame change between pinning and dragging.
bforartists -b --factory-startup <copy.blend> --python rv_autokey.py -- <code dir> <plain|rigify> <out dir> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import rv_common as RC

A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = RC.init(CODE, KIND, OUT); C, R, S, J = G["C"], G["R"], G["S"], G["J"]; PW = G["PW"]
PW.register(G["MAP"], os.environ.get("TEMP", OUT)); R = C.R; S = R.S; G["R"] = R; G["S"] = S
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all(); C.save_pins()
push = lambda m: bpy.ops.ed.undo_push(message=m)


def nkeys():
    ad = R.ob.animation_data
    if not ad or not ad.action: return 0
    n = 0
    try:
        for fc in ad.action.fcurves: n += len(fc.keyframe_points)
    except Exception:
        for lay in ad.action.layers:
            for st in lay.strips:
                for cb in st.channelbags:
                    for fc in cb.fcurves: n += len(fc.keyframe_points)
    return n


def frame(f): bpy.context.scene.frame_set(f); R.rebind(); C.dirty = True


def state(): return dict(ch=RC.channels(), pins=RC.pins_snapshot(), keys=nkeys(), frame=bpy.context.scene.frame_current)


out = dict(kind=KIND)
# 1. auto key on: pins, drags on two frames, undo / redo
frame(1); push("start"); s0 = state()
C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC"); push("pins"); s1 = state()
RC.drag(J["hips"], RC.vec("down", 0.08), n=10, autokey=True); push("drag f1"); s2 = state()
frame(20); RC.drag(J["hips"], RC.vec("fwd", 0.12), n=10, autokey=True); push("drag f20"); s3 = state()
chk = []
for exp, op in ((s2, "undo"), (s1, "undo"), (s2, "redo"), (s3, "redo")):
    (bpy.ops.ed.undo if op == "undo" else bpy.ops.ed.redo)(); R.rebind(); s = state()
    chk.append(dict(op=op, frame_now=s["frame"], frame_expected=exp["frame"], keys=(s["keys"], exp["keys"]), pins=RC.pins_diff(s["pins"], exp["pins"]), pose_abs=float(np.abs(s["ch"] - exp["ch"]).max())))
out["undo_with_autokey"] = dict(keys_per_state=[s0["keys"], s1["keys"], s2["keys"], s3["keys"]], checks=chk)
# 2. pins are world places, not per frame: pin the foot on frame 20, go to frame 1 where the animation has the foot elsewhere, drag a hand
C.pins = {}; R.clear_animation(); C.restore_all(C.init_snap)
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
frame(1); RC.drag(J["foot_L"], RC.vec("fwd", 0.20), n=10, autokey=True)
frame(20); RC.drag(J["foot_L"], RC.vec("back", 0.15) + RC.vec("up", 0.05), n=10, autokey=True)
C.toggle(J["foot_L"], "PIN_LOC"); push("pin at f20")
frame(1); P0 = RC.rigP_world(); pin_vs_rig = float(np.linalg.norm(R.to_world(C.pins[J["foot_L"]]["loc"]) - P0[S.idx[J["foot_L"]]]) * 1e3)
o = RC.drag(J["hand_R"], RC.vec("up", 0.10), n=10, autokey=True)
out["frame_change"] = dict(pin_vs_rig_on_frame1_mm=pin_vs_rig, foot_moved_by_hand_drag_on_frame1_mm=float(np.linalg.norm(o["P_after"][S.idx[J["foot_L"]]] - o["P_before"][S.idx[J["foot_L"]]]) * 1e3),
                           biggest_frame_mm=float(o["steps"].max()), keys_after=nkeys())
print(json.dumps(out, indent=1, default=lambda x: round(float(x), 3) if not isinstance(x, (list, dict, str)) else str(x)))
RC.dumpj("autokey_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
