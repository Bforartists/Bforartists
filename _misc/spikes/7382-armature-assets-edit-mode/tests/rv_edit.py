"""Review live 1: shelves per mode; drop, one Ctrl+Z, redo, second drop, Ctrl+Z of the second only; own bones; a second armature in Edit Mode at the same time."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L, live_e as E, bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, entry

def shot(n): L.screenshot(n)
def bones(): o = bpy.context.object; return sorted(b.name for b in o.data.edit_bones)
def setmode(m):
    with L.override(): bpy.ops.object.mode_set(mode=m)
def dropit(part, p):
    yield from L.drag_part(part, p); yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0); yield L.sleep(.5)
    L.OUT.setdefault("drops", []).append(dict(part=part, kind=L.state().get("kind"), adjust=L.state().get("needs_adjust"), attach=str(L.state().get("attach")), bias=L.state().get("bias")))
    yield from L.release_at(p); yield L.sleep(1.2)

def test():
    yield L.sleep(1.5); yield from E.escape_splash()
    body = bpy.data.objects["BIPED Light"]; ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}; K = {k: body.matrix_world @ Vector(v) for k, v in ref["R"].items() if v}
    yield from L.frame_on([body], 'FRONT', height_px=430)
    shelves = {}
    L.set_selected([body])
    for m in ('OBJECT', 'EDIT', 'SCULPT', 'WEIGHT_PAINT', 'OBJECT'):
        setmode(m); yield L.sleep(.7); shelves[bpy.context.mode] = (L.active_shelf(), L.regions_info().get("ASSET_SHELF"))
    yield from E.add_armature_assets(); yield L.sleep(.7)
    shelves[bpy.context.mode] = (L.active_shelf(), L.regions_info().get("ASSET_SHELF"))
    L.OUT["shelves"] = shelves; L.log("SHELVES", shelves)
    L.check("only Armature Edit Mode has the armature asset shelf", all((v[0] == "VIEW3D_AST_bfa_rig_parts") == (k == 'EDIT_ARMATURE') for k, v in shelves.items()))
    arm_pt = L.view_to_window((J["elbow"] + J["wrist"]) / 2); leg_pt = L.view_to_window((J["hip"] + J["knee"]) / 2); arm2 = L.view_to_window((K["elbow"] + K["wrist"]) / 2)
    b0 = bones(); yield from dropit("arm", arm_pt); b1 = bones(); shot("1_arm")
    L.check("drop 1 built, Edit Mode", bpy.context.mode == 'EDIT_ARMATURE' and len(b1) > 5, n=len(b1))
    # --- the same drop undone and dropped again elsewhere
    yield from E.key('Z', 700, 500, ctrl=True); yield L.sleep(1)
    L.check("one Ctrl+Z: gone", bpy.context.mode == 'EDIT_ARMATURE' and bones() == b0, bones=bones()[:4], mods=[m.type for m in bpy.data.objects["BIPED Light"].modifiers])
    yield from dropit("leg", leg_pt); b2 = bones(); shot("2_leg_after_undo")
    L.check("second drop after the undo builds a leg and no arm", len(b2) > 5 and not any("arm" in b for b in b2), bones=b2[:8], mode=bpy.context.mode)
    yield from dropit("arm", arm_pt); b3 = bones(); shot("3_arm_too")
    L.check("arm added to the leg rig", set(b2) < set(b3), n=len(b3), mode=bpy.context.mode)
    g3 = len(bpy.data.objects["BIPED Light"].vertex_groups)
    yield from E.key('Z', 700, 500, ctrl=True); yield L.sleep(1)
    L.check("one Ctrl+Z takes only the arm", bpy.context.mode == 'EDIT_ARMATURE' and bones() == b2, n=len(bones()), want=len(b2), groups=(g3, len(bpy.data.objects["BIPED Light"].vertex_groups)))
    yield from E.key('Z', 700, 500, ctrl=True, shift=True); yield L.sleep(1)
    L.check("redo brings the arm back", bpy.context.mode == 'EDIT_ARMATURE' and bones() == b3, n=len(bones()))
    # --- own bones: an edit made just before the drop must survive, and the other selected bones are deselected after
    setmode('OBJECT'); yield L.sleep(.3)
    for o in [o for o in bpy.data.objects if o.type == 'ARMATURE']: bpy.data.objects.remove(o)
    body = bpy.data.objects["BIPED Light"]; body.modifiers.clear(); body.vertex_groups.clear()
    a = bpy.data.armatures.new("Mine"); mine = bpy.data.objects.new("Mine", a); bpy.context.scene.collection.objects.link(mine)
    a2 = bpy.data.armatures.new("Other"); other = bpy.data.objects.new("Other", a2); bpy.context.scene.collection.objects.link(other); other.location = (1.2, 0, 0); bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="review objects")
    L.set_selected([mine]); setmode('EDIT')
    e = a.edit_bones.new("own_a"); e.head, e.tail = (0, 0, 1), (0, 0, 1.2); f = a.edit_bones.new("own_b"); f.head, f.tail = (0, 0, 1.2), (0, 0, 1.35); f.parent = e
    setmode('OBJECT'); L.set_selected([other]); setmode('EDIT'); q = a2.edit_bones.new("other_a"); q.head, q.tail = (0, 0, 1), (0, 0, 1.2); setmode('OBJECT')
    L.set_selected([mine, other]); setmode('EDIT'); yield L.sleep(.6)
    L.OUT["multi_before"] = [o.name for o in bpy.context.objects_in_mode]; shot("4_multi_before")
    a.edit_bones["own_b"].tail = (0.1, 0, 1.4)          # an edit that is only in the edit data
    a.edit_bones["own_b"].select = True; bpy.ops.ed.undo_push(message="review own edit")
    body = bpy.data.objects["BIPED Light"]
    yield from dropit("arm", L.view_to_window((J["elbow"] + J["wrist"]) / 2)); shot("5_multi_after")
    o = bpy.context.object
    L.OUT["multi_after"] = [x.name for x in bpy.context.objects_in_mode]
    L.check("built into the active one of two armatures in Edit Mode; own bones and the unsaved edit kept", o.name == "Mine" and "own_a" in o.data.edit_bones and abs(o.data.edit_bones["own_b"].tail.x - .1) < 1e-4 and len(o.data.edit_bones) > 8, active=o.name, n=len(o.data.edit_bones))
    L.check("own bones not selected after", not o.data.edit_bones["own_b"].select)
    L.check("the other armature is still in Edit Mode", sorted(L.OUT["multi_after"]) == ["Mine", "Other"], before=L.OUT["multi_before"], after=L.OUT["multi_after"], other_mode=bpy.data.objects["Other"].mode)
    L.check("the other armature got no bones", len(bpy.data.objects["Other"].data.bones) <= 1)
    yield from E.key('Z', 700, 500, ctrl=True); yield L.sleep(1)
    L.OUT["multi_undo"] = [x.name for x in bpy.context.objects_in_mode] if bpy.context.mode == 'EDIT_ARMATURE' else bpy.context.mode
    L.check("Ctrl+Z after it", bpy.context.mode == 'EDIT_ARMATURE' and len(bpy.context.object.data.edit_bones) <= 2, modes=L.OUT["multi_undo"], n=len(bpy.context.object.data.edit_bones) if bpy.context.mode == 'EDIT_ARMATURE' else None)
L.run(test, limit=170)
