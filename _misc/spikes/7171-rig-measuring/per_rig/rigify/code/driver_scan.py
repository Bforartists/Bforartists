import bpy, json, re, collections
bpy.ops.wm.open_mainfile(filepath="D:/bfa_spikes_work/7171-measure/rigs/rigify_human.blend", load_ui=False, use_scripts=False)
rig = bpy.data.objects["rig"]; ad = rig.animation_data
kinds = collections.Counter(); ex = {}; srcprops = collections.defaultdict(set)
for fc in ad.drivers:
    p = fc.data_path
    k = re.sub(r'"[^"]*"', '"*"', p); k = re.sub(r'\[\d+\]', '[n]', k)
    kinds[k] += 1; ex.setdefault(k, p)
    for v in fc.driver.variables:
        for t in v.targets:
            if t.data_path: srcprops[re.sub(r'pose.bones\["[^"]*"\]', 'pb', t.data_path)].add(p[:70])
out = dict(n_drivers=len(ad.drivers), kinds=dict(kinds), examples=ex, driver_expr_types=dict(collections.Counter(fc.driver.type for fc in ad.drivers)), srcprops={k: len(v) for k, v in srcprops.items()},
           scripted_exprs=sorted({fc.driver.expression for fc in ad.drivers if fc.driver.type == 'SCRIPTED'})[:20])
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/rigify/results/driver_scan.json", "w"), indent=1)
print("SCAN DONE")
