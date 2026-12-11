# SPDX-License-Identifier: GPL-2.0-or-later
# Review: list objects of a blend (headless).
import bpy, sys, json
out = []
for o in bpy.data.objects:
    d = dict(name=o.name, type=o.type, parent=o.parent.name if o.parent else None, users_scene=[s.name for s in o.users_scene],
             hide=o.hide_get() if o.name in bpy.context.view_layer.objects else None, loc=[round(x, 3) for x in o.matrix_world.translation],
             scale=[round(x, 3) for x in o.matrix_world.to_scale()])
    if o.type == 'MESH':
        d["verts"] = len(o.data.vertices)
        d["mods"] = [(m.type, getattr(m, "object", None) and m.object.name) for m in o.modifiers]
        d["groups"] = len(o.vertex_groups)
    if o.type == 'ARMATURE':
        d["bones"] = len(o.data.bones)
        d["rigver"] = "bfa_rig_version" in o.data
        d["sockets"] = [(b.name, b.get("bfa_rig_socket"), list(b.get("bfa_rig_socket_offset", [])), b.get("bfa_rig_socket_side"), list(b.get("bfa_rig_socket_dir", []))) for b in o.data.bones if "bfa_rig_socket" in b]
    out.append(d)
print("INSPECT", bpy.data.filepath)
for d in out:
    print(json.dumps(d))
print("TEXTS", [t.name for t in bpy.data.texts])
