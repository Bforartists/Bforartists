# #7179 headless check of the confirm panel: draw() into a text recorder, Guess, Confirm, then one snap operator.
# No window: this proves the code runs, not how it looks. Never saves the .blend. Usage: -- <out.txt>
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_guess_panel, bfa_rig_ops
out = sys.argv[sys.argv.index("--") + 1]
lines = []


class Lay:
    """stands in for UILayout and writes down what would be drawn"""
    def __init__(self, depth=0):
        self.d = depth
    def label(self, text="", **kw):
        lines.append("  " * self.d + text)
    def operator(self, idname, text=None, **kw):
        cls = bpy.types.Operator.bl_rna_get_subclass_py(idname.replace("bfa_rig.", "BFA_RIG_OT_"))
        lines.append("  " * self.d + "[ %s ]" % (text or cls.bl_label))
        return type("P", (), {})()
    def operator_menu_enum(self, idname, prop, text="", **kw):
        lines.append("  " * self.d + "[ %s v ]" % text)
    def prop(self, data, name, text="", **kw):
        value = data[name[2:-2]] if name.startswith('["') else getattr(data, name)
        lines.append("  " * self.d + ("[x] " if value is True else "[ ] " if value is False else "<%s> " % value) + text)
    def box(self):
        lines.append("  " * self.d + "----")
        return Lay(self.d + 1)
    def column(self, **kw):
        return self


def draw(panel):
    lines.append("== " + panel.bl_label)
    if not panel.poll(bpy.context):
        lines.append("(panel hidden)")
        return
    panel.draw(type("Self", (), {"layout": Lay()})(), bpy.context)


rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and not o.name.startswith(("META", "CMETA"))]
rig = max(rigs, key=lambda o: len(o.data.bones))
bpy.context.view_layer.objects.active = rig
rig.hide_set(False)
rig.select_set(True)
rig_guess_panel.register()
bfa_rig_ops.register()
bpy.ops.object.mode_set(mode='POSE')
draw(rig_guess_panel.VIEW3D_PT_bfa_rig_guess)
bpy.ops.bfa_rig.guess()
draw(rig_guess_panel.VIEW3D_PT_bfa_rig_guess)
if bpy.ops.bfa_rig.guess_confirm.poll():
    bpy.ops.bfa_rig.guess_confirm()
    part = next(c for c in rig.data.collections_all if "bfa_rig_kind" in c)
    ik = next(b for b in rig.data.bones if b.get("bfa_rig_part") == part["bfa_rig_id"] and b.get("bfa_rig_mode") == "ik")
    rig.data.bones.active = ik
    draw(bfa_rig_ops.VIEW3D_PT_bfa_rig)
    lines.append("snap operator: %s" % bpy.ops.bfa_rig.switch_ikfk(mode='FK'))
else:
    lines.append("(Confirm is greyed out)")
open(out, "w").write("\n".join(lines) + "\n")
print("PANEL ok")
