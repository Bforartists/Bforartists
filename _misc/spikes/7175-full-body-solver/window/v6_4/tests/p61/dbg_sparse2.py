import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
OUT = sys.argv[sys.argv.index("--") + 1]
G = scn61.open_scene("sparse_plain", OUT); C, R, S, E, V60, LAY = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"]
import puppet_v61_live as LIVE
rv.autokey(False)
LIVE.S["on"] = False; rv.at(1); st0 = rv.static_channels(); LIVE.S["on"] = True; LIVE.mark_dirty()
def diff(tag):
    rv.at(1); s = rv.static_channels(); d = {k: round(float(np.abs(s[k] - st0[k]).max()), 4) for k in st0 if k in s and float(np.abs(s[k] - st0[k]).max()) > 1e-6}; rv.log("DIFF", tag, len(d), list(d.items())[:3], "lw", len(LIVE.S["lw"]))
diff("start")
for f in range(5, 15): rv.at(f)
diff("after scrub in contact")
LIVE.bake_blocking(C); diff("after bake (baked)")
for f in range(5, 15): rv.at(f)
diff("after scrub while baked")
LIVE.remove_bake(C); diff("after remove bake")
for f in range(5, 15): rv.at(f)
diff("after scrub live again")
LIVE.bake_start(C, "button"); E.__dict__.pop("_rv_cache", None); n = 0
while n < 3: V60._rv_continue(); n += 1
diff("after 3 slices (mid bake)")
LIVE.bake_cancel(C); V60._rv_continue(); diff("after cancel")
for f in range(5, 15): rv.at(f)
diff("after scrub after cancel")
