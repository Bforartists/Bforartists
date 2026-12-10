"""Review (own probe, no kit code): the axis FK-Toes.L/R turns the toe about, read from the ORG bone (Toes.L) and the deform bone (DEF-Toes.L),
against the hinge axis written in the map. Legs in FK, rest pose, 0.2 rad about each local axis of the control.
args: <map.json> <out.json>"""
import bpy, sys, json, math
import numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; m = json.load(open(A[0]))
ob = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("CLOUD RIG")); pb = ob.pose.bones; vl = bpy.context.view_layer
for k in ("ik_left_leg", "ik_right_leg"): pb["Properties"][k] = 0.0
ob.update_tag(); vl.update()
def R(b): M = np.array(pb[b].matrix)[:3, :3]; return M / np.linalg.norm(M, axis=0)
def axang(Rm):
    ang = math.acos(max(-1.0, min(1.0, (np.trace(Rm) - 1) / 2))); ax = np.array([Rm[2, 1] - Rm[1, 2], Rm[0, 2] - Rm[2, 0], Rm[1, 0] - Rm[0, 1]])
    return ax / (np.linalg.norm(ax) + 1e-15), math.degrees(ang)
out = {}
for side in ("L", "R"):
    h = m["joints"]["toe_" + side]["hinge"]
    if h.get("axis", "bone_x") == "bone_x":      # the puppet's frame: lateral made orthogonal to the bone (as the kit builds it; the character's forward from foot -> toe tip)
        bb = ob.data.bones["DEF-Toes." + side]; y = np.array(bb.tail_local - bb.head_local); y /= np.linalg.norm(y)
        fw = np.zeros(3)
        for s in ("L", "R"):
            t = ob.data.bones["DEF-Toes." + s]; f = ob.data.bones["DEF-Foot." + s]; d = np.array(t.tail_local - f.head_local); d[2] = 0; fw += d
        fw /= np.linalg.norm(fw); lat = np.cross([0, 0, 1.0], fw); mx = lat - (lat @ y) * y
    else: mx = np.array(h["axis"], float)
    mx /= np.linalg.norm(mx)
    c = "FK-Toes." + side; rows = {}
    for a in range(3):
        for b in ("Toes." + side, "DEF-Toes." + side):
            pb[c].rotation_euler = (0, 0, 0); ob.update_tag(); vl.update(); R0 = R(b)
            e = [0.0, 0.0, 0.0]; e[a] = 0.2; pb[c].rotation_euler = e; ob.update_tag(); vl.update(); R1 = R(b)
            ax, ang = axang(R1 @ R0.T)
            rows["%s|%s" % ("XYZ"[a], b)] = dict(turn_deg=ang, angle_to_map_axis_deg=math.degrees(math.acos(min(1.0, abs(float(ax @ mx))))) if ang > 1e-3 else None)
    pb[c].rotation_euler = (0, 0, 0)
    out["toe_" + side] = dict(map_axis=mx.tolist(), per_axis=rows)
    print("TOE", side, json.dumps({k: {q: (round(v, 3) if v is not None else None) for q, v in r.items()} for k, r in rows.items()}))
json.dump(out, open(A[1], "w"), indent=1)
