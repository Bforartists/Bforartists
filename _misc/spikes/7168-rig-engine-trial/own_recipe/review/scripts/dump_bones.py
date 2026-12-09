"""dump armature bones (name, parent, head, tail, deform) and mesh names of the open file to json"""
import bpy, sys, json
out = sys.argv[sys.argv.index("--") + 1]
filt = sys.argv[sys.argv.index("--") + 2] if len(sys.argv) > sys.argv.index("--") + 2 else ""
res = {"objects": [(o.name, o.type, o.parent.name if o.parent else None) for o in bpy.data.objects]}
for o in bpy.data.objects:
    if o.type != 'ARMATURE':
        continue
    bl = []
    for b in o.data.bones:
        if filt and filt not in b.name and not b.use_deform:
            continue
        bl.append([b.name, b.parent.name if b.parent else None, [round(x, 4) for x in b.head_local],
                   [round(x, 4) for x in b.tail_local], b.use_deform, b.bbone_segments])
    res[o.name] = bl
json.dump(res, open(out, "w"), indent=0)
print("DUMPED", out)
