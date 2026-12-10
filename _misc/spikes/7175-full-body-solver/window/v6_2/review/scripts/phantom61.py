"""REVIEW v6.1: does the live solve leave pins behind? -- <out> <kind>
Fresh scene, no timeless pin. Scrub the held frames (the live handler solves), then: (a) the stored pin property, (b) the pins after Ctrl+Z (load_pins), (c) after save + reload,
(d) a puppet drag of the root joint afterwards (does it move?), (e) how often check_pins reports "the rig changed outside the tool" while only the live solve wrote."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
import puppet_v61_live as LIVE
res = dict(kind=KIND); sc = bpy.context.scene
cons = C.contacts.holding(); a, e = cons[0]["a"], cons[0]["e"]
rv.autokey(False); rv.enter(); rv.at(sc.frame_start); PW.tool_sync()
def stored(): return sorted(json.loads(rv.arm().get(PW.PINS_KEY) or "{}").get("pins", {}).keys())
res["pins_start"] = sorted(C.pins); res["stored_start"] = stored()
msgs = 0
for f in range(a, e + 1):
    rv.at(f); C.msg = ""; PW.tool_sync()
    if "changed outside the tool" in (C.msg or ""): msgs += 1
res["outside_edit_messages_while_scrubbing_in_tool"] = msgs; res["frames_scrubbed"] = e - a + 1
rv.at(sc.frame_end); PW.tool_sync()   # a frame without contact: the tool's own pins are the timeless ones only (none)
res["pins_in_memory_after_scrub"] = sorted(C.pins); res["stored_after_scrub"] = stored()
bpy.ops.ed.undo_push(message="x"); rv.at(sc.frame_end - 1); bpy.ops.ed.undo_push(message="y"); bpy.ops.ed.undo(); C.load_pins(); PW.tool_sync()
res["pins_after_undo_free_frame"] = sorted(C.pins)
# the window case: the animator is on a held frame (the handler solved it), does one undoable thing, presses Ctrl+Z
mid = (a + e) // 2; rv.at(mid); res["stored_after_landing_on_held_frame"] = stored(); bpy.ops.ed.undo_push(message="landed")
C.toggle(S.names[2], "LOCK_ROT"); bpy.ops.ed.undo_push(message="lock"); bpy.ops.ed.undo(); C.load_pins(); rv.at(mid)
res["pins_after_undo_on_held_frame"] = {k: [v["loc"] is not None, v["rot"] is not None, v["stop"], v["lrot"]] for k, v in C.pins.items()}
sc = bpy.context.scene; rv.at(sc.frame_end); PW.tool_sync(); res["pins_after_undo_then_free_frame"] = sorted(C.pins)
p = os.path.join(OUT, "ph.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
# the root joint: drag it 50 mm at a free frame; does it move?
sc = bpy.context.scene; root = S.names[0]; rv.at(sc.frame_end); PW.tool_sync(); res["pins_before_root_drag"] = sorted(C.pins); P0 = rv.Pw().copy(); rv.drag(root, np.array(R.up, float) * 0.05, ak=False); P1 = rv.Pw().copy()
res["root_drag_moved_mm"] = round(float(np.linalg.norm(P1[0] - P0[0]) * 1e3), 2)
rv.log("PHANTOM", json.dumps(res)); rv.dumpj("phantom_%s.json" % KIND, res)
