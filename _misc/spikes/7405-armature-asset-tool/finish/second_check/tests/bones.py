# SPDX-License-Identifier: GPL-2.0-or-later
"""every bone matrix, collection and mark of the saved rigs. bones.py -- <folder of posed files> <out.json> [resave folder]   (no add-on)"""
import bpy, sys, glob, os, json
a = sys.argv[sys.argv.index("--") + 1:]
out = {}
for f in sorted(glob.glob(a[0] + "/*.blend")):
    bpy.ops.wm.open_mainfile(filepath=f)
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o.type != 'ARMATURE': continue
        r = {}
        for b in o.data.bones: r["rest " + b.name] = [x for row in b.matrix_local for x in row]
        for b in o.pose.bones: r["pose " + b.name] = [x for row in b.matrix for x in row]
        cs = {c.name: [len(c.bones), bool(c.is_visible), c.get("bfa_rigging_made", 0), c.parent.name if c.parent else None] for c in o.data.collections_all}
        out[os.path.basename(f)[:-6] + "/" + o.name] = dict(m=r, c=cs, bad=[d.data_path for ad in (o.animation_data, o.data.animation_data) if ad for d in ad.drivers if not d.is_valid])
    if len(a) > 2:
        os.makedirs(a[2], exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a[2], os.path.basename(f)), copy=True)
json.dump(dict(v=bpy.app.version_string, addon="bfa_rigging" in sys.modules, rigs=out), open(a[1], "w"))
print("RES", bpy.app.version_string, len(out), "rigs")
