"""REVIEW v6.3 item 3: the pie through a stand-in layout at frames before / start / inside / end / off frame / after, with Auto key on and off.  -- <out> <kind>"""
import sys, os, json, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, PW, V60 = G["C"], G["R"], G["S"], G["PW"], G["V60"]
class FL:
    def __init__(self, log, enabled=True): self.log = log; self.enabled = enabled; self.scale_y = 1.0
    def menu_pie(self): return FL(self.log)
    def box(self): return FL(self.log)
    def column(self, align=False): return FL(self.log)
    def row(self, align=False): return FL(self.log)
    def separator(self): pass
    def label(self, text="", icon='NONE'): self.log.append(("LABEL " + text, self.enabled, None))
    def operator(self, idname, text="", icon='NONE', depress=False, emboss=True): o = types.SimpleNamespace(what=None, joint=None); self.log.append((text, self.enabled, o, depress)); return o
loc = [c for c in C.contacts.read() if c["kind"] == "loc"]; c0 = loc[0]; jn = c0["jn"]; a, e, b = c0["a"], c0["e"], c0["b"]; C.pie_joint = jn
res = dict(kind=KIND, contact=(jn, a, b, e), frames=[])
def draw(f, ak):
    rv.autokey(ak); rv.at(f); lg = []; PW.PUPPET_MT_pie.draw(types.SimpleNamespace(layout=FL(lg)), bpy.context)
    ent = [(x[0], "on" if x[1] else "GREY", ("pressed" if len(x) > 3 and x[3] else "")) for x in lg if x[2] is not None and any(k in x[0] for k in ("contact", "Pin"))]
    res["frames"].append(dict(frame=f, autokey=ak, entries=ent))
for ak in (False, True):
    for f in (a - 1, a, a + 3, e, b, b + 3): draw(f, ak)
# after End contact (new: its last frame is the pressed frame) and the pie there
rv.autokey(False); rv.at(a + 4); res["end_msg"] = C.pie_do(jn, "END_CONTACT"); draw(a + 4, False); draw(a + 5, False)
json.dump(res, open(os.path.join(OUT, "pie34_%s.json" % KIND), "w"), indent=1)
for r in res["frames"]:
    print("PIE34 frame", r["frame"], "AK", r["autokey"], [(t, s) for t, s, p in r["entries"] if "contact" in t.lower()], flush=True)
