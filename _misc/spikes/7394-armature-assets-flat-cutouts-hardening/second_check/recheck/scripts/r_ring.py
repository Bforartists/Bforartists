"""A click on the ring of an asked joint is an answer that keeps the place (final add-on); Ctrl+Z of a pair of legs and a new drop (patched add-on)."""
import sys, os, json
sys.dont_write_bytecode = True
_H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(_H))
sys.path.insert(0, os.path.join(W, "tests"))
from flib import *
register(); N = Vector((0, -1, 0))
def go(kind, J, f=.5):
    d = defn(dict(arm="Part Arm", leg="Part Leg")[kind]); p = J[0].lerp(J[1], f); st = state(d, kind, Vector((p.x, 0, p.z)) + N * 40, -N)
    if st.get("flat"): A.begin_drop(bpy.context, st, d)
    return st.get("flat")
c = "h08_sixpiece"; p = os.path.join(W, "hold_script", "blend", c); open_blend(p + ".blend"); T = json.load(open(p + ".json"))
for l, js in T["joints"].items():
    m = go(l[:3], [Vector(v) for v in js.values()])
    k = FU.pending(); part = A.ADJ["parts"][A.ADJ["sel"]]; n = m["names"][k[0]]; a = part["pos"][n].copy(); o = FU.blocked()
    msg = FU.click(bpy.context, a + N * 40, -N); print("RES ring", l, part["label"], "| asked", k, "|", o, "|", msg, "| moved %.5f of the limb" % ((part["pos"][n] - a).length / limb_len(T, l)), "| left to ask", FU.pending())
A.end_session(bpy.context)
CH = os.path.join(os.path.dirname(W), "shared_input", "cc0_cutouts", "characters"); c = json.load(open(os.path.join(os.path.dirname(CH), "SPLIT.json")))["tune"][1]
open_blend(os.path.join(CH, c, c + ".blend")); T = json.load(open(os.path.join(CH, c, c + ".json"))); J = {l: [Vector(v["co"]) for v in s["joints"].values()] for l, s in T["limbs"].items()}
lab = lambda: [p["label"] for p in A.ADJ["parts"]]
go("leg", J["leg.L"]); a = lab(); go("leg", J["leg.R"]); b = lab(); A.history_undo(); u = lab(); go("leg", J["leg.R"]); d = lab(); FU.remove_limb(0); r = lab(); go("leg", J["leg.L"]); print("RES pair", a, b, "undo", u, "again", d, "first removed", r, "dropped again", lab())
