import bpy, sys, json
argv = sys.argv[sys.argv.index("--") + 1:]
mo = bpy.data.objects[argv[0]]
names = {g.index: g.name for g in mo.vertex_groups}
out = []
for v in mo.data.vertices:
    gs = sorted(((g.weight, names[g.group]) for g in v.groups), reverse=True)
    out.append(gs[0][1] if gs else None)
json.dump({"mesh": mo.name, "dominant_group": out, "co": [[round(c, 4) for c in v.co] for v in mo.data.vertices]}, open(argv[1], "w"))
print("VG DONE")
