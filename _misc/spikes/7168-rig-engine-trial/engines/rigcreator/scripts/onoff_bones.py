import json, math, collections
from mathutils import Matrix
R = "<work>/engines/rigcreator/results/"
def M(l): return Matrix([l[0:4], l[4:8], l[8:12], l[12:16]])
off = json.load(open(R + "onoff_biped_light_off.json")); on = json.load(open(R + "onoff_biped_light_on.json"))
out = {}
for p in ("rest_as_loaded", "pose_ik", "pose_fk"):
    rows = []
    for k in off["poses"][p]:
        a, b = M(off["poses"][p][k]), M(on["poses"][p][k]); d = (a.translation - b.translation).length * 1000
        q = a.to_quaternion().rotation_difference(b.to_quaternion()).angle; r = math.degrees(min(q, 2 * math.pi - q)); rows.append((k, d, r))
    def grp(n):
        for key, g in (("arm", "arm"), ("leg", "leg"), ("feet", "foot"), ("hand", "hand"), ("finger", "fingers"), ("thumb", "fingers"), ("index", "fingers"), ("middle", "fingers"), ("ring", "fingers"), ("pinky", "fingers"), ("spine", "spine"), ("hip", "spine"), ("shoulder", "shoulder"), ("neck", "head/neck"), ("head", "head/neck")):
            if key in n: return g
        return "face/other"
    byg = collections.defaultdict(lambda: [0, 0.0, 0.0, 0])
    for n, d, r in rows:
        g = grp(n); e = byg[g]; e[0] += 1; e[1] = max(e[1], d); e[2] = max(e[2], r); e[3] += d > 1.0
    out[p] = {g: {"bones": v[0], "max_mm": round(v[1], 2), "max_deg": round(v[2], 2), "bones_over_1mm": v[3]} for g, v in byg.items()}
    out[p + "_top5"] = [(n, round(d, 1), round(r, 1)) for n, d, r in sorted(rows, key=lambda x: -x[1])[:5]]
json.dump(out, open(R + "onoff_biped_groups.json", "w"), indent=1)
for k, v in out.items(): print(k, v)
