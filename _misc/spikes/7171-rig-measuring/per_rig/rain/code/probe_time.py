import bpy, sys, time, json
import numpy as np
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
rigload.open_rig("rain"); rig = rigload.find_armature(None)
vl = bpy.context.view_layer; pb = rig.pose.bones
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
names = ["FK-Spine", "FK-Head", "MSTR-Hips", "IK-Hand.L", "ROOT"]
buf = np.empty(len(pb) * 16, np.float32)
def run(label, n=60, hide=True, how="vl"):
    for o in meshes: o.hide_viewport = hide
    vl.update()
    t_up = t_get = 0.0
    for i in range(n):
        p = pb[names[i % len(names)]]; v = list(p.location); v[0] += 0.001 * (1 if i % 2 else -1); p.location = v
        t0 = time.perf_counter()
        if how == "vl": vl.update()
        else: bpy.context.evaluated_depsgraph_get().update()
        t1 = time.perf_counter()
        ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); ev.pose.bones.foreach_get("matrix", buf)
        t2 = time.perf_counter(); t_up += t1 - t0; t_get += t2 - t1
    for nm in names: pb[nm].location = (0, 0, 0)
    vl.update()
    print("%-34s update %.2f ms   read %.2f ms   total %.2f ms" % (label, 1000 * t_up / n, 1000 * t_get / n, 1000 * (t_up + t_get) / n))
    return dict(label=label, update_ms=1000 * t_up / n, read_ms=1000 * t_get / n)
out = []
out.append(run("meshes hidden, view_layer.update", hide=True))
out.append(run("meshes hidden, depsgraph.update", hide=True, how="dg"))
out.append(run("meshes visible, view_layer.update", n=20, hide=False))
out.append(run("meshes hidden again", hide=True))
# modifiers off on all meshes (what 'evaluate with modifiers disabled' would give when meshes are visible)
for o in meshes:
    o.hide_viewport = False
    for m in o.modifiers: m.show_viewport = False
out.append(run("meshes visible, modifiers off", n=20, hide=False))
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/rain/out/probe_time.json", "w"), indent=1)
