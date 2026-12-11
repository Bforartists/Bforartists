"""M2 (IK holder) cleanup: everything the method added disappears when the contact's keys are deleted. Plain biped, left foot contact 1-12. -- <out>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/tests/p59"))
import h59, json, numpy as np, bpy
from h59 import G, at
G.update(h59.init("plain", sys.argv[sys.argv.index("--") + 1])); C, R, E, V59, V57 = G["C"], G["R"], G["E"], G["V59"], G["V57"]
h59.autokey(True); CT = "mixamorig:Hips"; FT = "mixamorig:LeftFoot"
for f in (1, 12, 24): at(f); h59.key_all(f)
at(12); h59.move_ctrl(CT, np.array(R.fwd, float) * 0.12); h59.key_bone(CT, 12)
at(1); C.toggle(FT, "PIN_LOC"); at(12); C.toggle(FT, "PIN_LOC"); E.dirty_hint = True
def state(): return dict(objs=sorted(o.name for o in bpy.data.objects if o.name.startswith("PuppetHold")), colls=[c.name for c in bpy.data.collections], cons=[(p.name, c.name) for p in R.pb for c in p.constraints if "Puppet" in c.name], counts=h59.counts(), method=[c["method"] for c in E.list()])
def raw():
    out = {}
    for fc, _ in V57.all_fcurves(R.ob): out[(fc.data_path, fc.array_index)] = [(round(k.co.x, 3), round(k.co.y, 6), k.type) for k in fc.keyframe_points]
    return out
pre_raw = raw(); pre_user = h59.user_digest(); pre_series = h59.series(range(1, 25))
E.refresh_now(); on = state(); 
c = E.list()[0]; V59.delete_contact(C, dict(c)); E.dirty_hint = True; E.refresh_now(); off = state(); post_series = h59.series(range(1, 25))
post_raw = raw(); dd = [k for k in set(pre_raw) | set(post_raw) if pre_raw.get(k) != post_raw.get(k)]; print("M2DIFF", [(k, pre_raw.get(k), post_raw.get(k)) for k in dd][:2])
print("M2", json.dumps(dict(with_contact=on, after_delete=off, raw_keys_identical=(raw() == pre_raw), curves_differing=sum(1 for k in set(pre_raw) | set(raw()) if pre_raw.get(k) != raw().get(k)), user_digest_same=(h59.user_digest() == pre_user), max_playback_change_vs_before_mm=max(float(np.linalg.norm(post_series[f] - pre_series[f], axis=1).max()) * 1e3 for f in pre_series))))
