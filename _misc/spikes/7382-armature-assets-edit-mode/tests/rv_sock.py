"""Review live 8 (G): the things only the shimmed tests covered, through the real entry: in Armature Edit Mode of the torso rig, drag the arm on a chest socket, F during the drag, Esc, drop, one Ctrl+Z."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L, live_e as E, bpy
from mathutils import Vector
from bfa_rigging import drop
def test():
    yield L.sleep(2); yield from E.escape_splash()
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json"))); JR = {k: body.matrix_world @ Vector(v) for k, v in ref["R"].items() if v}
    yield from L.frame_on([body], 'FRONT', height_px=430); L.set_selected([rig])
    with L.override(): bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.ed.undo_push(message="review edit"); yield L.sleep(.8)
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"]
    L.check("the chest socket is found in Edit Mode", len(sock) == 1); pt = L.view_to_window(sock[0]["pos"]); n0 = {b.name for b in rig.data.edit_bones}
    yield from L.drag_part("arm", pt); yield L.sleep(.8); st = L.state(); L.screenshot("1_on_socket")
    L.check("snaps to the socket", st.get("kind") == "ok" and st.get("socket_index") is not None, kind=st.get("kind"), sock=st.get("socket_index"), adjust=st.get("needs_adjust"))
    j0 = [tuple(round(c, 3) for c in q[1]) for q in (st.get("tube") or {}).get("joints", [])]
    L.send('F', 'PRESS', *pt); yield L.sleep(.1); L.send('F', 'RELEASE', *pt); yield L.sleep(.8); st = L.state()
    j1 = [tuple(round(c, 3) for c in q[1]) for q in (st.get("tube") or {}).get("joints", [])]; L.log("CHECK F", j0, j1, st.get("kind"), st.get("bias"))
    L.send('ESC', 'PRESS', *pt); yield L.sleep(.1); L.send('ESC', 'RELEASE', *pt); L.send('LEFTMOUSE', 'RELEASE', *pt); yield L.sleep(.6)
    L.check("Esc during the drag: nothing built, Edit Mode stays", bpy.context.mode == 'EDIT_ARMATURE' and {b.name for b in rig.data.edit_bones} == n0)
    yield from L.drag_part("arm", pt); yield L.sleep(.8); yield from L.release_at(pt); yield L.sleep(1.2); L.screenshot("2_built")
    if bpy.context.mode != 'EDIT_ARMATURE': yield from E.key('RET', 600, 500); yield L.sleep(1)
    eb = bpy.data.objects["Arm"].data.edit_bones; new = {b.name for b in eb} - n0; M = rig.matrix_world
    up = [b for b in new if b.startswith("DEF-upper_arm") and "twist" not in b]
    err = {k: round(min((M @ eb[b].head - JR[k]).length for b in new if b.startswith(p)) * 1000) for k, p in (("shoulder", "DEF-upper_arm"), ("elbow", "DEF-forearm"), ("wrist", "DEF-hand"))} if up else None
    top = eb[up[0]] if up else None
    while top is not None and top.parent is not None and top.parent.name in new: top = top.parent
    L.check("built on the socket in Edit Mode, hangs from spine_3", bool(up) and top.parent is not None and top.parent.name == "spine_3", mode=bpy.context.mode, n=len(new), parent=top.parent.name if top and top.parent else None, err_mm=err)
    yield from E.key('Z', 700, 500, ctrl=True); yield L.sleep(1)
    L.check("one Ctrl+Z", bpy.context.mode == 'EDIT_ARMATURE' and {b.name for b in bpy.context.object.data.edit_bones} == n0)
L.run(test, limit=120)
