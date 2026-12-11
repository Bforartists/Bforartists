"""V58 items 3, 8, 12: the sidebar draw() with a recording layout (no GPU): text and buttons per state (no range, offer on a 2-bone limb, offer on a long chain, held by holder, baked, stale, FK, blocked). -- <code> <plain|tube|rigify> <out> <tag>"""
import sys, os, json, types
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/tests/scripts"))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"], G["PW"]
TUBE = KIND == "tube"; body = CT["body"]; PINJ = [J["tip"]] if TUBE else [J["foot_L"]]
class L:
    def __init__(s, out): s.out = out; s.enabled = True; s.use_property_split = False
    def label(s, text="", **k): s.out.append(("label", text, s.enabled))
    def prop(s, d, n, **k): s.out.append(("prop", n, s.enabled))
    def operator(s, idn, text="", **k): s.out.append(("button", text, s.enabled)); return types.SimpleNamespace()
    def box(s): return s
    def column(s, **k): return s
    def row(s, **k): return s
    def separator(s): pass
def draw():
    out = []; ctx = types.SimpleNamespace(window_manager=bpy.context.window_manager, scene=bpy.context.scene, area=None, workspace=bpy.context.workspace)
    PW.tool_active = lambda c: True
    PW.VIEW3D_PT_puppet_w5.draw(types.SimpleNamespace(layout=L(out), _hold_box=lambda tb, jn, rs: PW.VIEW3D_PT_puppet_w5._hold_box(types.SimpleNamespace(), tb, jn, rs)), ctx); return out
def held_part(out): 
    i = [k for k, o in enumerate(out) if o[1] == "Held over time"][0]; j = [k for k, o in enumerate(out) if o[1] == "Skin drag and highlight"][0]; return [(o[0], o[1]) + ((o[2],) if o[2] is False else ()) for o in out[i:j]]
res = {}
B.reset("fk"); res["no_range"] = held_part(draw())
B.keyctrl(body, 1); B.at(24); r5.move(body, (B.lat() * 0.25) if TUBE else B.lat() * 0.3); B.keyctrl(body, 24); B.at(1); B.pin_range(PINJ[0], 6, 16); B.autokey(False); C.refresh_offers()
res["offer"] = held_part(draw()); res["offer_info"] = {k: v for k, v in C.offers[PINJ[0]]["info"].items()}
C.holds[PINJ[0]] = dict(method="BAKE" if TUBE else "HOLDER", sig=None, blend=0); V57.apply_all(C, 4, 1); res["held"] = held_part(draw())
C.holds[PINJ[0]]["dirty"] = True; res["stale"] = held_part(draw())
json.dump(res, open(os.path.join(OUT, "t9_panel_%s.json" % TAG), "w"), indent=1, default=str)
for k, v in res.items():
    if k != "offer_info": print(TAG, k, [x[1] for x in v if x[0] != "prop"])
print("DONE", TAG)
