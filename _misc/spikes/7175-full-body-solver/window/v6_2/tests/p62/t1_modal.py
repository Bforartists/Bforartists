"""V62 (item 1): while the animator drags a bone in normal mode (a modal transform) the live solve must not fight the drag; after it, no spring-back with or without a key.
args: <out> <kind> <ctrl> <frame> <deg> <end: nokey|key>
The modal transform is emulated the way Blender runs it: many small rotations of the pose bone, the slow timer (tool_sync) firing in between, the action flagged as updated (an Auto key mid-drag would do that),
and LIVE.modal_running() answering True (it reads window.modal_operators in a window; there is none headless)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
OUT, KIND, CTRL, FRAME, DEG, END = A[0], A[1], A[2], float(A[3]), float(A[4]), A[5]
open_scene(KIND, OUT); rv.autokey(False); f = int(FRAME); rv.leave(); rv.at(f); tick(3); A_start = rv.adump()
P_before = rv.Pw().copy(); ch0 = R().channel_value(CTRL).copy()
LIVE.modal_running = (lambda: False) if os.environ.get("P62_NOGUARD") else (lambda: True)      # the transform is running (P62_NOGUARD=1: the v6.1 behaviour, to show the test sees the fight)
r0 = (LIVE.S["refreshes"], LIVE.S["calls"], LIVE.S["solved"]); worst_fight = 0.0; N = 24
for i in range(N):
    rv.rot_ctrl(CTRL, (1, 0, 0), DEG / N); want = R().channel_value(CTRL).copy(); LIVE.S["dirty"] = True; tick(1)
    worst_fight = max(worst_fight, float(np.abs(R().channel_value(CTRL) - want).max()))
check("during the drag the control is exactly what the mouse made at every step (no fight, 24 steps with the 0.2 s timer firing)", worst_fight < 1e-9, worst_fight)
check("during the drag the tool read nothing and solved nothing (refreshes / frame handler calls / solves unchanged)", (LIVE.S["refreshes"], LIVE.S["calls"], LIVE.S["solved"]) == r0, (r0, (LIVE.S["refreshes"], LIVE.S["calls"], LIVE.S["solved"])))
P_drag = rv.Pw().copy(); ch_drag = R().channel_value(CTRL).copy(); check("the pose shown is the dragged pose", dmax(P_drag, P_before) > 1.0, dmax(P_drag, P_before))
LIVE.modal_running = lambda: False     # the transform is over
if END == "nokey":
    LIVE.S["dirty"] = False            # no key was made: the action did not change
    tick(3); check("no key: after the drag the pose stays as dragged (no spring-back, 0.0 mm)", dmax(rv.Pw().copy(), P_drag) < 1e-9, dmax(rv.Pw().copy(), P_drag))
    check("no key: the action is untouched", len(rv.adiff(A_start, rv.adump())) == 0)
    rv.at(f + 1); tick(1); rv.at(f); tick(2)
    check("no key: on the next frame change the pose returns to the evaluated animation (as Blender does for an unkeyed pose)", dmax(rv.Pw().copy(), P_before) < 1e-6, dmax(rv.Pw().copy(), P_before))
else:
    rv.key_bone(CTRL, f); R().vl.update(); tick(3)
    check("key: the control stays exactly as dragged and keyed", float(np.abs(R().channel_value(CTRL) - ch_drag).max()) < 1e-6, float(np.abs(R().channel_value(CTRL) - ch_drag).max()))
    check("key: explicit edit recorded", (CTRL, FRAME) in EDIT.X["active"], EDIT.X["active"]); check("key: contact held or break said", contact_err(f) < 1.0 or bool(LIVE.S["breaks"]), (contact_err(f), LIVE.S["breaks"]))
    rep_w, _ = repeat_diff(); check("key: same pose on every visit", rep_w < 1e-6, rep_w)
finish("modal_%s_%s" % (KIND, END))
