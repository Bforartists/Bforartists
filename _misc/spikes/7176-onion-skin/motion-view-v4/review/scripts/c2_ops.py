"""C: every Motion View operator called the way the tool shelf / menus call it (no hovered point): poll, poll message, result, what changed. -- walk <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
kind, tag = args()[0], args()[1]
rows = Rows("c2_ops %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
fill_all()
O = bpy.ops.motion_view


def msg(idname):
    try:
        return bpy.ops.motion_view.__getattr__(idname).get_rna_type().description
    except Exception as e:
        return repr(e)


def call(label, idname, **kw):
    op = getattr(O, idname)
    p = op.poll()
    keys_before = sum(len(fc.keyframe_points) for fc in C.iter_fcurves(arm))
    pins = len(RT.pins)
    r = None
    if p:
        try:
            r = op('EXEC_DEFAULT', **kw)
        except Exception as e:
            r = repr(e)[:160]
    keys_after = sum(len(fc.keyframe_points) for fc in C.iter_fcurves(arm))
    rows("%-34s poll %s -> %s; keys %d -> %d, pins %d -> %d, selection %s | %s" % (label, p, r, keys_before, keys_after, pins, len(RT.pins),
         {str(k[1:]): sorted(v) for k, v in RT.sel.items()}, msg(idname)[:110]), True)


for mode in ('POSE', 'OBJECT'):
    set_sel([arm] if mode == 'POSE' else [bpy.data.objects["Ball"]], arm if mode == 'POSE' else bpy.data.objects["Ball"], mode)
    bpy.context.view_layer.update(); RT.targets_flag = True; fill_all()
    rows("== %s mode, specs %s" % (mode, [s.key[1:] for s in RT.specs]), True)
    call("Insert Key (at_mouse False)", "insert_key", at_mouse=False)
    call("Delete Key", "delete_key")
    call("Select All", "select_all", action='SELECT')
    call("Select None", "select_all", action='DESELECT')
    call("Handle Type Vector", "handle_type", type='VECTOR')
    call("Pin Path", "pin_bones")
    call("Unpin Path", "pin_bones", remove=True)
    call("Clear Pins", "pin_bones", clear=True)
    call("Pin Ghost at This Frame", "pin_ghost")
    call("Bake to Legacy Motion Paths", "bake_blender")
    call("Live Motion Paths toggle", "toggle_live_paths")
    call("Live Motion Paths toggle back", "toggle_live_paths")
rows.done("c2_ops_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
