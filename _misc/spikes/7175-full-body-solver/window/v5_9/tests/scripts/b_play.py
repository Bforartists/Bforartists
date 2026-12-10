"""review v5.7 B7: a file saved with holders, opened in a NEW process with the tool NOT loaded: play frames 1-30, compare every pose bone head / tail with what the tool's process recorded.
bforartists -b <holders file copy> --python b_play.py -- <ref json> <out> <tag>"""
import sys, os, json
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; REF, OUT, TAG = A[0], A[1], A[2]
ref = {int(k): np.array(v) for k, v in json.load(open(REF)).items()}
ob = [o for o in bpy.data.objects if o.type == 'ARMATURE' and "META" not in o.name][0]; Mw = np.array(ob.matrix_world)
worst = 0.0
for f in sorted(ref):
    bpy.context.scene.frame_set(f)
    now = np.array([list((Mw @ np.append(np.array(p.head), 1))[:3]) + list((Mw @ np.append(np.array(p.tail), 1))[:3]) for p in ob.pose.bones])
    worst = max(worst, float(np.abs(now - ref[f]).max()))
mods = [m for m in sys.modules if "puppet" in m]
res = dict(file=bpy.data.filepath, frames=len(ref), worst_mm=round(worst * 1e3, 5), puppet_modules_loaded=mods, holders=[o.name for o in bpy.data.objects if o.name.startswith("PuppetHold")],
           constraints=[(p.name, c.name) for p in ob.pose.bones for c in p.constraints if c.name.startswith("Puppet")])
print(TAG, json.dumps(res)); json.dump(res, open(os.path.join(OUT, "b_play.json"), "w"), indent=1)
