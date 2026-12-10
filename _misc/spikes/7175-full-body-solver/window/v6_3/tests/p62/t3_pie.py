"""V62 (item 3, review finding 11): inside a contact with Auto key off, the pressed "Pin location" pie entry used to do nothing visible. args: <out> <kind>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
OUT, KIND = A[0], A[1]
open_scene(KIND, OUT); rv.autokey(False); rv.enter(); tick(3); c0 = cons()[0]; jn = c0["jn"]; mid = (c0["a"] + c0["e"]) // 2
rv.at(mid); tick(2); A0 = rv.adump(); pins0 = {k: (None if v["loc"] is None else v["loc"].tolist()) for k, v in C().pins.items()}
for what in ("PIN_LOC",):
    txt = C().pie_do(jn, what); info("text shown for %s inside a contact, Auto key off" % what, txt)
    check("it says what is going on (a contact holds this joint, how to end it)", "a contact holds this joint" in txt and "End contact here" in txt and ("frame %d" % mid) in txt, txt)
    check("it changed nothing: no key, no pin", len(rv.adiff(A0, rv.adump())) == 0 and {k: (None if v["loc"] is None else v["loc"].tolist()) for k, v in C().pins.items()} == pins0)
rv.at(c0["e"] + 2); tick(2); txt = C().pie_do(jn, "PIN_LOC"); check("outside the contact it still pins as before (a plain pin, Auto key off)", "ON" in txt and C().pins.get(jn) is not None and C().pins[jn]["loc"] is not None, txt)
C().pie_do(jn, "CLEAR_JOINT"); rv.autokey(True); rv.at(mid); tick(2); txt = C().pie_do(jn, "PIN_LOC"); info("Auto key on, inside the contact (as before: the contact ends here)", txt)
check("Auto key on: pressing ends the contact at this frame (unchanged behaviour)", any(c["b"] == mid for c in cons() if c["jn"] == jn), [(c["a"], c["b"]) for c in cons() if c["jn"] == jn])
finish("pie_" + KIND)
