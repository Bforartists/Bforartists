"""Leaving Asset Edit Mode, the operator name in the header class and the mirrored mode keys. args: swap|stock"""
import sys, os
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(H))
sys.path.insert(0, os.path.join(W, "tests"))
import bpy
SW = sys.argv[-1] == "swap"
if SW:
    import intree_swap; intree_swap.swap()
sys.path.insert(0, os.environ["RV_ADDON"])
import bfa_rigging
from bfa_rigging import entry as E, partedit as P, wizard as WZ_
import bl_ui.space_view3d as sv
def res(name, ok, **k): print("RES", "PASS" if ok else "FAIL", name, k, flush=True)
def op(): return getattr(sv.VIEW3D_HT_header, "mode_operator", "(none)")
def keys():
    kc = bpy.context.window_manager.keyconfigs.addon
    return [(km.name, i.type, i.shift, i.properties.mode) for km in kc.keymaps for i in km.keymap_items if i.idname == "bfa_rig.mode_set"]
def allkeys():
    return sorted((km.name, i.idname, i.type) for km in bpy.context.window_manager.keyconfigs.addon.keymaps for i in km.keymap_items)
STOCK = "object.mode_set" if SW else "(none)"; OURS = "bfa_rig.mode_set" if SW else "(none)"
def clean(): return op() == STOCK and not keys() and not userkeys() and not E.in_asset_mode()
KC = os.path.join(bpy.utils.system_resource('SCRIPTS'), "presets", "keyconfig", "Bforartists.py")
if "blenderkeys" not in sys.argv: bpy.utils.keyconfig_set(KC)          # a background start has no active keymap: load it
wm = bpy.context.window_manager; wm.keyconfigs.update()
def userkeys(): wm.keyconfigs.update(); return [(i.idname, i.type, i.shift, i.properties.mode) for km in wm.keyconfigs.user.keymaps for i in km.keymap_items if i.idname in ("bfa_rig.mode_set",)]
k0 = allkeys(); bfa_rigging.register(); k1 = allkeys()
def rig(n=3):
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True) if False else None
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    bpy.ops.object.armature_add(enter_editmode=True)
    for i in range(n - 1): bpy.ops.armature.extrude_move(ARMATURE_OT_extrude={}, TRANSFORM_OT_translate=dict(value=(0.1 * i, 0, 1)))
    ob = bpy.context.object
    me = bpy.data.meshes.new("Piece"); mo = bpy.data.objects.new("Piece", me); bpy.context.collection.objects.link(mo)
    return ob, mo
def enter(wizard):
    ob, mo = rig()
    bpy.ops.bfa_rig.asset_edit_mode()
    if not wizard and WZ_.active(): WZ_.leave(bpy.context)
    return ob, mo
print("user keymap has", [(i.type, i.shift, i.properties.mode) for i in bpy.context.window_manager.keyconfigs.user.keymaps["Object Non-modal"].keymap_items if i.idname == "object.mode_set"] if "Object Non-modal" in bpy.context.window_manager.keyconfigs.user.keymaps else "none")
for wizard in (True, False):
    w = "wizard" if wizard else "asset mode"
    for mode in ('OBJECT', 'EDIT', 'POSE'):
        ob, mo = enter(wizard)
        on = len(keys()) == len(userkeys()) == 3 and E.in_asset_mode() and WZ_.active() == wizard and op() == OURS
        nk = keys()
        r = bpy.ops.bfa_rig.mode_set(mode=mode)
        res("%s, our operator to %s" % (w, mode), on and clean() and ob.mode == mode and bpy.context.view_layer.objects.active == ob and not ob.hide_get(), was_on=on, keys_on=nk, mode=ob.mode, op=op(), r=str(r))
    for mode in ('EDIT', 'POSE'):          # by the stock operator (the pie of an unchanged interface script, a script, a menu)
        ob, mo = enter(wizard)
        try: r = str(bpy.ops.object.mode_set(mode=mode))
        except Exception as ex: r = str(ex)[:90]
        E._mode_watch()
        res("%s, stock operator to %s, then the watch" % (w, mode), clean() and ob.mode == mode, mode=ob.mode, r=r, in_mode=E.in_asset_mode())
        if E.in_asset_mode(): E.leave_to(bpy.context, 'OBJECT')
    ob, mo = enter(wizard)
    try: r = str(bpy.ops.object.mode_set(mode='OBJECT'))
    except Exception as ex: r = str(ex)[:90]
    t = E._mode_watch()
    res("%s, stock Object Mode in Object Mode is not noticed (why the script changed)" % w, E.in_asset_mode() and t == 0.2, r=r)
    ob, mo = E.bpy.context.object, mo
    mo.select_set(True); bpy.context.view_layer.objects.active = mo
    E._mode_watch()
    res("%s, another object active" % w, clean() and bpy.context.view_layer.objects.active == mo, active=bpy.context.view_layer.objects.active.name)
    # the armature deleted
    ob, mo = enter(wizard); bpy.data.objects.remove(ob)
    for h in bpy.app.handlers.undo_post: h(bpy.context.scene, None)
    t = E._mode_watch()
    res("%s, armature deleted" % w, clean(), in_mode=E.in_asset_mode(), watch=t, op=op(), keys=len(keys()))
    if E.in_asset_mode(): P.end_session(bpy.context, quiet=True); WZ_.end(bpy.context); E._mode_watch()
    # another file
    ob, mo = enter(wizard); before = len(keys())
    bpy.ops.wm.read_homefile(use_factory_startup=False)
    now = (E.in_asset_mode(), op(), len(keys())); reg = bpy.app.timers.is_registered(E._mode_watch); t = E._mode_watch()
    res("%s, file load: mode over, name and keys back at the next watch" % w, not now[0] and clean() and (reg or now[1] == STOCK), right_after=now, timer_alive=reg, keys_before=before)
    # enter twice: no double keys
    ob, mo = enter(wizard); a = len(keys()); E.watch_mode(); E.watch_mode()
    res("%s, no double keys" % w, len(keys()) == a, keys=a)
    # unregister in the mode
    bfa_rigging.unregister()
    res("%s, unregister inside the mode" % w, op() == STOCK and not keys() and allkeys() == k0 and not bpy.app.timers.is_registered(E._mode_watch) and len(getattr(sv.VIEW3D_HT_header, "mode_hooks", [])) == 0, op=op(), left=[k for k in allkeys() if k not in k0], hidden=[o.name for o in bpy.data.objects if o.hide_get()], in_mode=E.in_asset_mode())
    bfa_rigging.register()
    res("%s, registered again" % w, allkeys() == k1 and op() == STOCK)
bfa_rigging.unregister(); res("clean at the end", allkeys() == k0)
