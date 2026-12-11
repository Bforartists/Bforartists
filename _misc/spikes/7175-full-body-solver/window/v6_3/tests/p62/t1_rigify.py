"""V62 (item 1): the same rule on the plain biped made by hand (blind_plain) and on Rigify (blind_rigify, FK controls): rotate a control of the held leg 20 degrees, key it. args: <out> <kind: blind_plain|blind_rigify> <deg>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
import puppet_v60 as V60
OUT, KIND, DEG = A[0], A[1], float(A[2])
open_scene(KIND, OUT); rv.autokey(False); rv.enter(); tick(3); c0 = cons()[0]; mid = (c0["a"] + c0["e"]) // 2
chain = V60.chain_controls(C(), c0["jn"], R().plan(C().mode)); info("contact / chain controls", (c0["jn"], c0["a"], c0["e"], chain))
for ctrl in chain[:3]:
    if not (ctrl in R().pb): continue
    A_start = rv.adump(); ed = edit_key(ctrl, mid, DEG); a1 = after_key(ctrl, mid, ed); info("edit %s" % ctrl, {k: v for k, v in a1.items() if k != "P"})
    check("%s: control exactly as keyed" % ctrl, a1["ctrl_value_diff"] < 1e-6, a1["ctrl_value_diff"]); check("%s: recorded as the animator's edit" % ctrl, a1["explicit_active"], EDIT.X["active"])
    check("%s: hold met, or the break is said" % ctrl, a1["contact_err_mm"] < 1.0 or bool(a1["breaks"]), (a1["contact_err_mm"], a1["breaks"]))
    rep_w, _ = repeat_diff(); check("%s: same pose on every visit" % ctrl, rep_w < 1e-6, rep_w)
    ch, added = action_rows_changed(rv.adump()); check("%s: 0 animator values changed by the tool (no rows removed or changed)" % ctrl, len(ch) == 0, ch[:2])
    # take the edit back: delete the keys of that control at this frame so the next control starts clean
    for fc, _ in __import__("puppet_v57").all_fcurves(rv.arm()):
        m = V60.RE_CH.match(fc.data_path)
        if m and m.group(1) == ctrl:
            for k in list(fc.keyframe_points):
                if abs(k.co.x - mid) < 1e-3: fc.keyframe_points.remove(k)
            fc.update()
    R().vl.update(); tick(3)
finish("rigify_edit_%s" % KIND)
