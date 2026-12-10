"""V62 (item 3, review finding 11): inside a contact with Auto key off, the pressed "Pin location" pie entry used to do nothing visible. args: <out> <kind>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
OUT, KIND = A[0], A[1]
open_scene(KIND, OUT); rv.autokey(False); rv.enter(); tick(3); c0 = cons()[0]; jn = c0["jn"]; mid = (c0["a"] + c0["e"]) // 2
import puppet_window as PW
A0 = None
def ends_at(jn_, last): return any(c["a"] <= last <= c["e"] and c["e"] == last and c["b"] == last + 1 for c in cons() if c["jn"] == jn_)
a0 = c0["a"]; rv.at(mid); tick(2); txt = C().pie_do(jn, "PIN_LOC"); info("Auto key OFF, P / Pin location inside a contact", txt)   # RV63 (finding 21): the new behaviour
check("Auto key off, inside a contact: it ends the contact on this frame (this frame is the last one held)", ends_at(jn, mid) and ("ends at frame %d" % mid) in txt and ("now %d-%d" % (a0, mid)) in txt, txt)
check("... and the label says the same (a-mid)", any(PW.contact_numbers(c) == "%d-%d" % (a0, mid) for c in cons() if c["jn"] == jn), [PW.contact_numbers(c) for c in cons() if c["jn"] == jn])
rv.at(mid); tick(2); txt = C().pie_do(jn, "PIN_LOC"); check("pressed again on its last frame: nothing to end, says so", "already ends on frame %d" % mid in txt, txt)
rv.at(a0); tick(2); txt = C().pie_do(jn, "PIN_LOC"); check("on the first frame: removed, and it says it started here", "removed" in txt and "it started on this frame" in txt and not any(c["a"] == a0 and c["jn"] == jn for c in cons()), txt)
rv.at(c0["e"] + 2); tick(2); txt = C().pie_do(jn, "PIN_LOC"); check("outside any contact it still pins as before (a plain pin, Auto key off)", "ON" in txt and C().pins.get(jn) is not None and C().pins[jn]["loc"] is not None, txt)
finish("pie34_" + KIND)
