# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325: parent chain depth of every bone of the named armature (the hop census counts parents as free, so it does not show this).
#   run.sh bfa r_parents.py <blend> -- <armature> <out.json>
import sys, json
import bpy
a = sys.argv[sys.argv.index("--") + 1:]
ob = bpy.data.objects[a[0]]
out = {}
for b in ob.data.bones:
    d, p, chain = 0, b.parent, [b.name]
    while p is not None:
        d += 1; chain.append(p.name); p = p.parent
    out[b.name] = dict(depth=d, chain=chain)
json.dump(dict(armature=ob.name, max_depth=max(v["depth"] for v in out.values()), bones=out), open(a[1], "w"), indent=1)
print("PARENTS", {k: v["depth"] for k, v in out.items()})
