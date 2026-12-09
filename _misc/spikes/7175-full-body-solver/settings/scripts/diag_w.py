import bpy, sys, json, numpy as np
a = sys.argv[sys.argv.index("--")+1:]
bpy.ops.wm.open_mainfile(filepath=a[0], load_ui=False, use_scripts=False)
run = json.load(open(a[1])); mapped = {v[0] for v in run["final"]["bone"].values()}
print("MAPPED", sorted(mapped)[:30])
for ob in bpy.data.objects:
    if ob.type != 'MESH' or not any(m.type == 'ARMATURE' for m in ob.modifiers) or not ob.vertex_groups: continue
    names = {g.index: g.name for g in ob.vertex_groups}
    dom = []; mp = 0
    for v in ob.data.vertices:
        if not v.groups: continue
        tot = sum(g.weight for g in v.groups); g = max(v.groups, key=lambda g: g.weight)
        dom.append(g.weight / tot); mp += (g.weight / tot >= 0.95 and names[g.group] in mapped)
    if dom: print("W", ob.name, "verts", len(ob.data.vertices), "dom>=0.95", int(np.sum(np.array(dom) >= 0.95)), "and mapped", mp, "sample groups", list(names.values())[:4])
