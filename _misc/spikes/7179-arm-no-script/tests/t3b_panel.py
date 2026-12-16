"""T3b: run the panel's draw() with a recording layout (no window): no exception, every operator button has an icon, no label has an icon,
plus poll on the plain file. Not a visual check.
  bforartists -b -Y --factory-startup <rig.blend> --python t3b_panel.py -- <code dir> <out.json>
"""
import bpy, sys, json
argv = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, argv[0])
import bfa_rig_ops as ops
ops.register()
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
rig.data.bones.active = rig.data.bones["ik_hand.L"]
calls = []


class Row:
    def __init__(self, tag): self.tag = tag
    def row(self, **k): return Row(self.tag + "/row")
    def column(self, **k): return Row(self.tag + "/col")
    def prop(self, data, path, **k): calls.append(("prop", path, k))
    def label(self, **k): calls.append(("label", k))
    def operator(self, idname, **k):
        calls.append(("operator", idname, k))
        class P: pass
        return P()
    def operator_menu_enum(self, idname, prop, **k): calls.append(("operator_menu_enum", idname, prop, k))


P = ops.VIEW3D_PT_bfa_rig
out = {}
for ip in (0, 1, 2):
    rig.pose.bones["ik_hand.L"]["parent"] = ip
    calls.clear()
    P.draw(type("S", (), {"layout": Row("top")})(), bpy.context)
    out["parent=%d" % ip] = [list(map(str, c)) for c in calls]
ok_icons = all(c[2].get("icon") for c in calls if c[0] == "operator") and all(c[3].get("icon") for c in calls if c[0] == "operator_menu_enum")
out["every_operator_button_has_an_icon"] = ok_icons
out["labels_with_icon"] = [c for c in calls if c[0] == "label" and c[1].get("icon")]
out["poll_in_pose_mode"] = bool(P.poll(bpy.context))
bpy.ops.object.mode_set(mode='OBJECT')
out["poll_in_object_mode"] = bool(P.poll(bpy.context))
json.dump(out, open(argv[1], "w"), indent=1)
print("T3b panel draw ok; icons on all operator buttons:", ok_icons, "; poll pose/object:", out["poll_in_pose_mode"], out["poll_in_object_mode"])
print(json.dumps(out["parent=1"]))
