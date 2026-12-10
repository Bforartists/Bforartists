"""REVIEW v6.2 (D): a long random session, normal and puppet mode mixed: normal-mode edits (Auto key one bone, I key whole pose), puppet drags with Auto key, scrubs, undo / redo, Graph Editor value edits.
After every step: rows of the animator's action changed BY THE TOOL (dump before the tool's ticks/scrubs vs after) must be 0; at the end every active explicit edit shows its control exactly as keyed, and every frame the same pose on every visit.
args: out kind seed steps"""
import sys, os, json, random
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/scripts/tp62"))
import h62
from h62 import *
import puppet_v62_edit as EDIT, puppet_v57 as V57, puppet_v60 as V60
OUT, KIND, SEED, N = A[0], A[1], int(A[2]), int(A[3])
open_scene(KIND, OUT); rs = random.Random(SEED); sc = bpy.context.scene
ctrls = [it[0] for it in R().plan(C().mode) if it[1] == "rot"]
fr0, fr1 = sc.frame_start, sc.frame_end
log = []; tool_rows = 0; worst_exact = 0.0
rv.enter(); tick(2); bpy.ops.ed.undo_push(message="start")
for k in range(N):
    op = rs.choice(["ak", "ak", "ak", "whole", "drag", "scrub", "undo", "graph", "pie", "pie", "pkey"])
    f = rs.randint(fr0, fr1)
    try:
        if op in ("ak", "whole"):
            rv.leave(); rv.at(f); tick(1); c = rs.choice(ctrls); rv.rot_ctrl(c, rs.choice([(1, 0, 0), (0, 1, 0), (0, 0, 1)]), rs.choice([-15, -8, -4, 4, 8, 15]))
            rv.key_bone(c, f) if op == "ak" else rv.key_all(f); R().vl.update(); bpy.ops.ed.undo_push(message=op)
        elif op == "drag":
            rv.enter(); rv.autokey(True); rv.at(f); tick(1); jn = rs.choice([j for j in R().S.names if not j.endswith(".tip")])
            rv.drag(jn, np.array([rs.uniform(-1, 1), rs.uniform(-1, 1), rs.uniform(-1, 1)]) * 0.03 * R().height_world, ak=True); rv.autokey(False); bpy.ops.ed.undo_push(message="drag")
        elif op == "pie":   # RV63: the new pie entries (End / Key contact here / Remove) on a joint with a contact
            rv.enter(); rv.autokey(rs.random() < 0.5); rv.at(f); tick(1); cj = [c["jn"] for c in C().contacts.holding()] or [R().S.names[1]]; jn_ = rs.choice(cj)
            w_ = rs.choice(["END_CONTACT", "END_CONTACT", "KEY_CONTACT_LOC", "REMOVE_CONTACT", "REMOVE_JOINT_CONTACTS"]); m_ = C().pie_do(jn_, w_); rv.autokey(False); bpy.ops.ed.undo_push(message="pie " + w_)
        elif op == "pkey":   # RV63: P / O inside or outside contacts, Auto key on or off
            rv.enter(); rv.autokey(rs.random() < 0.5); rv.at(f); tick(1); cj = [c["jn"] for c in C().contacts.holding()] or [R().S.names[1]]; jn_ = rs.choice(cj)
            m_ = C().toggle(jn_, rs.choice(["PIN_LOC", "PIN_LOC", "PIN_ROT"])); rv.autokey(False); bpy.ops.ed.undo_push(message="P")
        elif op == "undo":
            bpy.ops.ed.undo(); R().rebind()
        elif op == "graph":
            fcs = [fc for fc, _ in V57.all_fcurves(rv.arm()) if V60.RE_CH.match(fc.data_path) and len(fc.keyframe_points)]
            fc = rs.choice(fcs); kp = rs.choice(list(fc.keyframe_points)); d = rs.uniform(-0.03, 0.03); kp.co.y += d; kp.handle_left.y += d; kp.handle_right.y += d; fc.update(); R().vl.update(); bpy.ops.ed.undo_push(message="graph")
        # the tool's turn: ticks and a scrub; nothing it does may change the animator's action
        D0 = rv.adump(); tick(2)
        for t in rs.sample(range(fr0, fr1 + 1), 6): rv.at(t + rs.choice([0, 0.25, 0.5])); tick(0)
        tick(1); ch, added = action_rows_changed(D0); tool_rows += len(ch) + len(added)
        log.append((k, op, f, len(ch) + len(added)))
    except Exception as e:
        import traceback; log.append((k, op, f, "ERR " + repr(e))); traceback.print_exc()
# every active edit: its control exactly as keyed on its frame
rv.leave(); tick(2); ex = []
for c, f in list(EDIT.X["active"]):
    rv.at(f); tick(0); q = R().channel_value(c); fcv = []
    for fc, _ in V57.all_fcurves(rv.arm()):
        m = V60.RE_CH.match(fc.data_path)
        if m and m.group(1) == c and m.group(2) == "rotation_quaternion": fcv.append((fc.array_index, fc.evaluate(f)))
    if len(fcv) == 4:
        kv = np.array([v for _, v in sorted(fcv)]); d = float(min(np.abs(q[3:7] - kv).max(), np.abs(q[3:7] + kv).max())); ex.append((c, f, d)); worst_exact = max(worst_exact, d)
rep_w, _ = repeat_diff()
res = dict(kind=KIND, seed=SEED, steps=N, tool_changed_rows=tool_rows, active_edits=len(EDIT.X["active"]), worst_edit_ctrl_vs_key=worst_exact, repeat_mm=rep_w, errors=[l for l in log if isinstance(l[3], str)], ops={o: sum(1 for l in log if l[1] == o) for o in set(l[1] for l in log)})
json.dump(dict(res=res, log=log), open(os.path.join(OUT, "rnd.json"), "w"), indent=1, default=str); rv.log("RND", json.dumps(res, default=str))
