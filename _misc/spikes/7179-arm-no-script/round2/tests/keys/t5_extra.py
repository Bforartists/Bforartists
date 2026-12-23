# Test (#7179): change of mind on the same frame, switch one frame before an earlier one, the panel's half-blend buttons.
import sys, os, types; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
O = load_ops()
R = {}
fresh(); fk_animation()
original = measure()
call("switch_ikfk", 20, mode='IK'); call("switch_ikfk", 20, mode='FK')
after = measure()
R["to_IK_then_back_on_the_same_frame_vs_original"] = diff(original, after, lambda x: x <= 19 or x >= 20)
R["to_IK_then_back_subframes_19_20"] = diff(original, after, lambda x: 19 < x < 20)
fresh(); fk_animation()
call("switch_ikfk", 30, mode='IK'); first = measure()
out, a, b = switched("switch_ikfk", 29, mode='IK')
out["from_30_vs_first_switch"] = diff(first, b, lambda x: x >= 30)
fc = next(c for c in curves() if c.data_path.endswith('["ik"]'))
out["prop_28_29_30"] = [fc.evaluate(x) for x in (28, 29, 30)]
R["one_frame_before_an_earlier_switch"] = out


class Lay:
    """records what the panel draws; not a visual check"""
    def __init__(self, log): self.log = log
    def column(self, **kw): return self
    def label(self, text="", **kw): self.log.append(("label", text))
    def prop(self, *a, **kw): self.log.append(("prop", kw.get("text")))
    def operator(self, idname, **kw):
        op = types.SimpleNamespace(); self.log.append(("operator", idname, kw.get("text"), op)); return op
    def operator_menu_enum(self, *a, **kw): self.log.append(("menu", kw.get("text")))


fresh()
for v in (0.0, 0.5, 1.0):
    pb("ik_hand.L")["ik"] = v
    log = []
    O.VIEW3D_PT_bfa_rig.draw(types.SimpleNamespace(layout=Lay(log)), bpy.context)
    R["panel_at_%s" % v] = [[e[0], e[2] if e[0] == "operator" else e[1], vars(e[3]) if e[0] == "operator" else ""] for e in log]
save_json("t5_extra", R)
