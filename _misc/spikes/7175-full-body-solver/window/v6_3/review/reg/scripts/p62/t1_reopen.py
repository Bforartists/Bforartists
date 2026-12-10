"""V62 (item 1): a file saved with an explicit edit, opened in a new process with the add-on (the window's launcher does the same). args: <out> <kind> <saved_json>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
OUT, KIND, JS = A[0], A[1], A[2]
d = json.load(open(JS)); CTRL = d["ctrl"]; FRAME = d["frame"]; f = int(FRAME)
open_scene(KIND, OUT); rv.autokey(False); rv.enter(); tick(3)
check("edit record loaded from the file", (CTRL, FRAME) in EDIT.X["active"], EDIT.X["active"])
rv.at(f); tick(2); ch = R().channel_value(CTRL); check("the control is exactly as keyed at the edited frame", float(np.abs(ch - np.array(d["ch"])).max()) < 1e-6, float(np.abs(ch - np.array(d["ch"])).max()))
worst = 0.0
for k, v in d["poses"].items():
    P = pose_at(float(k)); worst = max(worst, dmax(P, np.array(v)))
check("every saved frame shows the same pose after the reload (<= 0.01 mm)", worst <= 0.01, worst)
check("contact held or the break is said", contact_err(f) < 1.0 or bool(LIVE.S["breaks"]), (contact_err(f), LIVE.S["breaks"]))
rep_w, _ = repeat_diff(); check("same pose on every visit after the reload", rep_w < 1e-6, rep_w)
finish("reopen_" + KIND)
