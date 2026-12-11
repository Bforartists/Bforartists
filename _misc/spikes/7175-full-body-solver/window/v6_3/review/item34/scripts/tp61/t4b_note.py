"""V61w (item 4b): a pin switched on with later key poses says so in the status line. -- <out>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]
G = scn61.open_scene("steps", OUT); C, R, S, E = G["C"], G["R"], G["S"], G["E"]; RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:300])); rv.log("NT", "OK  " if ok else "FAIL", name, str(info)[:300])
    if not ok: FAIL.append(name)
rv.autokey(True); lh = scn61.jname(S, "lhand"); rv.at(3)
t = C.toggle(lh, "PIN_LOC"); rv.log("NT", "text:", t)
check("pin ON at frame 3 with later key poses: the status text says it holds the later key poses", "Note: no end yet" in t and "later key pose" in t, t)
rv.at(8); t2 = C.toggle(lh, "PIN_LOC"); rv.log("NT", "text off:", t2)
check("pin OFF (end of the contact): no such note", "Note" not in t2, t2)
rv.at(32); t3 = C.toggle(lh, "PIN_LOC"); rv.log("NT", "text late:", t3)
check("pin ON on the last key frame (no later key): no note", "later key pose" not in t3, t3)
rv.dumpj("note.json", dict(results=RES, failed=FAIL)); rv.log("NT_RESULT", "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
