"""Q4: do sessions change the animator's switches? Every custom property of every pose bone and of the object, and every constraint's mute / influence, before and after
a few drags (mode keep, as the window), stored state."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drg as G
import numpy as np
R = G.R
def snap():
    d = {}
    for pb in R.ob.pose.bones:
        for k in pb.keys():
            try: d["%s[%s]" % (pb.name, k)] = float(pb[k])
            except Exception: pass
        for c in pb.constraints: d["%s/%s" % (pb.name, c.name)] = (bool(c.mute), round(float(c.influence), 6), bool(getattr(c, "use_stretch", False)))
        d[pb.name + ".ik_stretch"] = round(float(pb.ik_stretch), 6)
    return d
R.clear_animation(); R.reset_pose(None); R.vl.update(); a = snap()
for sc in ("TW1", "SH3", "HD"):
    for di, (dn, wp, pins) in enumerate(G.scen(sc)):
        rng = np.random.default_rng(di); G.run_drag(dn, G.hand_events(G.pt(dn), wp(), rng), pins=pins)
b = snap(); ch = {k: (a[k], b.get(k)) for k in a if a[k] != b.get(k)}
print("SWITCH_CHANGES", len(a), "checked", json.dumps(ch))
