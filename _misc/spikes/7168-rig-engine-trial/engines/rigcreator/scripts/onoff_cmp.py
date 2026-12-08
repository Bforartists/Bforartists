import json, math, sys
from mathutils import Matrix
R = "<work>/engines/rigcreator/results/"
def M(l): return Matrix([l[0:4], l[4:8], l[8:12], l[12:16]])
def cmp(a, b):
    mt = mr = 0; n = over = overrot = 0; worst = None
    for k in a:
        m1, m2 = M(a[k]), M(b[k]); d = (m1.translation - m2.translation).length * 1000
        q = m1.to_quaternion().rotation_difference(m2.to_quaternion()).angle; r = math.degrees(min(q, 2 * math.pi - q))
        n += 1; over += d > 0.1; overrot += r > 0.01
        if d > mt: mt = d; worst = k
        mr = max(mr, r)
    return {"deform_bones": n, "max_mm": round(mt, 2), "max_deg": round(mr, 2), "bones_over_0.1mm": over, "bones_over_0.01deg": overrot, "worst_bone": worst}
out = {}
for id in sys.argv[sys.argv.index("--") + 1:]:
    off = json.load(open(R + "onoff_%s_off.json" % id)); on = json.load(open(R + "onoff_%s_on.json" % id)); o = {}
    o["group_registered_off_on"] = (off["group_registered"], on["group_registered"])
    o["drivers_off"] = off["rest_pose_state"]["drivers"]; o["drivers_on"] = on["rest_pose_state"]["drivers"]
    o["influences_at_load_off"] = off["constraint_influences_at_load"]; o["influences_at_load_on"] = on["constraint_influences_at_load"]
    for p in off["poses"]: o["pose:" + p] = cmp(off["poses"][p], on["poses"][p])
    # motion of each state: how far the pose moved away from its own rest
    for tag, d in (("off", off), ("on", on)):
        for p in d["poses"]:
            if p != "rest_as_loaded": o["moved_from_rest_" + tag + ":" + p] = cmp(d["poses"]["rest_as_loaded"], d["poses"][p])
    out[id] = o
json.dump(out, open(R + "onoff_compare.json", "w"), indent=1)
for k, v in out.items():
    print("=====", k)
    for a, b in v.items(): print(a, b)
