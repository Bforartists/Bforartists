# Which drivers act on the follow-switch constraints that DO exist? args: <out.json>
import bpy, sys, json, re
out = sys.argv[sys.argv.index("--") + 1:][0]
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RC RIG"))
res = {}
keys = ("ik_arm_L.003", "ik_arm_R.003", "ik_leg_L", "ik_leg_R", "subeyes", "ik_thumb_L", "eyes", "ROOT_POLE")
for fc in rig.animation_data.drivers:
    p = fc.data_path
    m = re.match(r'pose\.bones\["([^"]+)"\]', p)
    b = m.group(1) if m else ""
    if any(b.startswith(k) for k in keys):
        ok = True
        try: rig.path_resolve(p)
        except Exception: ok = False
        res[p] = {"resolves": ok, "expr": fc.driver.expression,
                  "vars": [(v.name, v.targets[0].data_path) for v in fc.driver.variables]}
# constraints of type ARMATURE and their targets
arm = {}
for pb in rig.pose.bones:
    for c in pb.constraints:
        if c.type == 'ARMATURE':
            arm[pb.name + "/" + c.name] = [(t.subtarget, round(t.weight, 3)) for t in c.targets]
json.dump({"drivers": res, "armature_constraints": arm}, open(out, "w"), indent=1)
for p, v in sorted(res.items()): print(("OK  " if v["resolves"] else "DEAD"), p, v["expr"], v["vars"])
print("ARMATURE constraints:", len(arm))
for k, v in arm.items():
    if any(s in k for s in ("ik_arm", "ik_leg", "eye", "POLE", "pole", "thumb")): print("  ", k, v)
