# SPDX-License-Identifier: GPL-2.0-or-later
"""Re-open a built file (plain Blender or Bforartists, -Y so no script runs): text blocks, rig description intact, no errors.
 -- <out json>"""
import bpy, sys, json
out = sys.argv[sys.argv.index("--") + 1]
res = dict(program=bpy.app.version_string, file=bpy.path.basename(bpy.data.filepath), texts=len(bpy.data.texts),
           objects=sorted(o.name for o in bpy.data.objects), armatures=[], )
for o in bpy.data.objects:
    if o.type == 'ARMATURE':
        a = o.data
        parts = [c for c in a.collections_all if "bfa_rig_kind" in c]
        ids = [int(b["bfa_rig_id"]) for b in a.bones if "bfa_rig_id" in b]
        ctl = [b for b in a.bones if "bfa_rig_part" in b]
        pid = {int(c["bfa_rig_id"]) for c in parts}
        res["armatures"].append(dict(name=o.name, version=a.get("bfa_rig_version"), parts=[(c.name, c["bfa_rig_kind"]) for c in parts], bones=len(a.bones),
                                     ids=len(ids), ids_unique=len(ids) == len(set(ids)), controls=len(ctl),
                                     controls_with_known_part=sum(1 for b in ctl if int(b["bfa_rig_part"]) in pid),
                                     sockets=[(b.name, b["bfa_rig_socket"]) for b in a.bones if "bfa_rig_socket" in b],
                                     constraints=sum(len(p.constraints) for p in o.pose.bones), drivers=len(o.animation_data.drivers) if o.animation_data else 0))
        # the pose evaluates: IK arm at rest
        bpy.context.view_layer.update()
json.dump(res, open(out, "w"), indent=1)
print("REOPEN", json.dumps(res)[:600])
