# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round: what a Spine drop takes, on every character with arm and leg truth. -> run_bfa.sh - fix/t_head.py"""
import sys, os, glob
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(W, "tests"))
from flib import *
register()
paths = sorted(glob.glob(os.path.join(W, "second_check/my/blend/*.json"))) + [os.path.join(W, "blend/new", c + ".json") for c in ("front_clothes", "side_walk", "three_quarter", "one_mesh", "watercolour", "tilted_parented")] + \
        [os.path.join(W, "blend/simple/flat_image.json")] + [os.path.join(W, "blend/hard", c + ".json") for c in ("base", "side_view", "image_hard", "image_harder", "backdrop", "sleeve")]
for p in paths:
    if not os.path.exists(p.replace(".json", ".blend")):
        continue
    T = json.load(open(p))
    open_blend(p.replace(".json", ".blend"))
    J = T.get("joints", {})
    arms = [k for k in J if "arm" in k]; legs = [k for k in J if "leg" in k]
    if not arms or not legs:
        continue
    pre = arms[0].split("arm")[0]
    sh = [Vector(J[a]["shoulder"]) for a in arms if a.startswith(pre)]
    hp = [Vector(J[a]["hip"]) for a in legs if a.startswith(pre)]
    mid = (sum(sh, Vector()) / len(sh) + sum(hp, Vector()) / len(hp)) / 2
    st = state(defn("Part Spine"), "spine", *ray(mid, T.get("normal", (0, -1, 0)), dict(size=T.get("size", 1.0))))
    m = st.get("flat")
    if m is None:
        print("RES %-18s REFUSED %s" % (os.path.basename(p)[:-5], st.get("flat_refused") or st.get("reason"))); continue
    rest = [i for i in m["comp"] if i not in m["chosen"]]
    print("RES %-18s front %d chosen %s | left %s" % (os.path.basename(p)[:-5], m.get("front", 0), m["chosen"], [i for i in rest if not any(k in i for k in ("Arm","arm","Hand","hand","Thigh","thigh","Shin","shin","Foot","foot","Finger"))]))
