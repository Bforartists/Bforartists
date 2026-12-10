"""review v5.7 B6: "Bake when leaving the tool" run for real (tool_sync with the tool switched off: puppet_tool_now monkeypatched True -> False), and "Remove baked keys" giving back the pose.
bforartists -b <copy> --python b_leave.py -- <code> <plain|rigify> <out> <tag>"""
import sys, os, json, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
res = dict(kind=KIND, code=CODE, cases={})
def case(n, d): res["cases"][n] = d; B.log(TAG, n, d); B.dump("b_leave_%s.json" % KIND, res)
fL, fR = J["foot_L"], J["foot_R"]; body = CT["body"]; FR = list(range(1, 25))
def scene():
    B.reset(); B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.30 - R.up * 0.15); B.keyctrl(body, 24); B.at(1)
    B.pin_range(fL, 1, 24); B.pin_range(fR, 1, 24); B.autokey(False); B.at(1)
P = bpy.context.window_manager.puppet_w5
def nkeys(): return sum(len(v) for v in B.curves().values())
def holders(): return sorted(o.name for o in bpy.data.objects if o.name.startswith("PuppetHold"))

# (1) pose given back by Remove baked keys (controls without keys before the bake)
try:
    rows = {}
    for fr in (1, 12, 25):
        scene(); P0 = B.series([1, 12]); V57.bake_pins(C, None, None, 1); B.at(fr); V57.remove_baked(C); B.at(fr); P1 = B.series([1, 12])
        rows["Remove pressed at frame %d" % fr] = dict(frame1_worst_joint_mm=round(float(np.linalg.norm(P1[1] - P0[1], axis=1).max()) * 1e3, 2), frame12_worst_joint_mm=round(float(np.linalg.norm(P1[12] - P0[12], axis=1).max()) * 1e3, 2),
                                                worst_joint=S.names[int(np.linalg.norm(P1[1] - P0[1], axis=1).argmax())])
    case("1 pose after Remove baked keys", rows)
except Exception: case("1", dict(error=traceback.format_exc()))

# (2) bake when leaving the tool, method set to Add holders
try:
    scene(); P.bake_on_leave = True; P.hold_method = 'HOLDERS'; P.bake_step = '1'; bpy.ops.ed.undo_push(message="before leave"); k0 = nkeys(); c0 = B.curves()
    B.TOOL[0] = True; PW.tool_sync(); B.TOOL[0] = False; t0 = time.perf_counter(); PW.tool_sync(); t1 = (time.perf_counter() - t0) * 1e3
    rec = R.ob.get("_puppet_bake_v57"); k1 = nkeys(); msg = C.msg
    r1 = dict(ms=round(t1), keys_added=k1 - k0, bake_record=bool(rec), holders=holders(), message=msg, last_bake_frames=len((C.last_bake or {}).get("frames", [])))
    # leave again without any change: does it bake again?
    B.TOOL[0] = True; PW.tool_sync(); B.TOOL[0] = False; t0 = time.perf_counter(); PW.tool_sync(); t2 = (time.perf_counter() - t0) * 1e3
    r2 = dict(ms=round(t2), keys=nkeys(), message=C.msg)
    # the same while the tool is never re-entered (timer ticks with the tool off): no repeat
    t0 = time.perf_counter(); PW.tool_sync(); PW.tool_sync(); t3 = (time.perf_counter() - t0) * 1e3
    # undo of the bake-on-leave step
    bpy.ops.ed.undo(); G["C"] = C = PW.CORE; R = C.R; c_u = B.curves()
    case("2 bake when leaving (method = Add holders)", dict(first_leave=r1, second_leave_no_change=r2, ticks_while_off_ms=round(t3, 1), undo_to_before=len(B.curves_diff(c0, c_u)), bake_record_after_undo=bool(R.ob.get("_puppet_bake_v57"))))
except Exception: case("2", dict(error=traceback.format_exc()))

# (3) holders already added, then leave with bake on
try:
    P.bake_on_leave = False; scene(); rep = V57.hold_pins(C, "HOLDERS", ramp=0); h0 = holders(); P.bake_on_leave = True
    B.TOOL[0] = True; PW.tool_sync(); B.TOOL[0] = False; t0 = time.perf_counter(); PW.tool_sync(); t1 = (time.perf_counter() - t0) * 1e3
    case("3 holders present, then leave", dict(holders_before=h0, holders_after=holders(), baked=bool(R.ob.get("_puppet_bake_v57")), ms=round(t1), message=C.msg))
    P.bake_on_leave = False
except Exception: case("3", dict(error=traceback.format_exc()))

# (4) a long action: open-ended pin, action of 200 frames -> how long does leaving block?
try:
    B.reset(); B.keyctrl(body, 1); B.at(200); r5.move(body, B.lat() * 0.30); B.keyctrl(body, 200); B.at(1); B.pin_range(fL, 1, None); B.autokey(False); P.bake_on_leave = True
    B.TOOL[0] = True; PW.tool_sync(); B.TOOL[0] = False; t0 = time.perf_counter(); PW.tool_sync(); t1 = (time.perf_counter() - t0) * 1e3
    case("4 open-ended pin, 200-frame action, leave", dict(ms_blocking=round(t1), frames=len((C.last_bake or {}).get("frames", [])), message=C.msg))
    P.bake_on_leave = False
except Exception: case("4", dict(error=traceback.format_exc()))
