"""V61w (item 3): the sidebar status rows and the viewport line, drawn into a recording layout (the GPU is not used): the three states, the progress bar, the buttons, the checkbox. -- <out>"""
import sys, os, json, math, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61, ev61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]
G = scn61.open_scene("steps", OUT); C, R, S, E, PW, LAY = G["C"], G["R"], G["S"], G["E"], G["PW"], G["LAY"]
import puppet_v61_live as LIVE
rv.autokey(False); RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:300])); rv.log("PN", "OK  " if ok else "FAIL", name, str(info)[:300])
    if not ok: FAIL.append(name)
P = bpy.context.window_manager.puppet_w5
def draw():
    lay = ev61.FakeLayout(); PW.VIEW3D_PT_puppet_w5._contacts_box(types.SimpleNamespace(), lay, types.SimpleNamespace(), P); return lay.log
def rows(log): return [(x[2], x[3]) for x in log if x[0] == "label"], [x[3] for x in log if x[0] == "operator"], [x[2] for x in log if x[0] == "prop"], [x for x in log if x[0] == "progress"]
LIVE.mark_dirty(); LIVE.refresh(C); log = draw(); lab, ops, props, prog = rows(log)
st = [l for l in lab if "Live: contacts are solved" in l[0]]
check("live: the status row says the full Live text with a warning icon", len(st) == 1 and st[0][1] == 'ERROR', st)
check("live: 'Not baked: plain Blender and exports will not see the holds' is in the text", "Not baked: plain Blender and exports will not see the holds" in " ".join(l[0].strip() for l in lab), "")
check("live: buttons 'Bake holds to the rig' (no Remove bake), checkbox 'bake_on_leave'", "Bake holds to the rig" in ops and "Remove bake" not in ops and "bake_on_leave" in props, (ops, props))
check("the box title 'Contacts and locks' has no icon", [l for l in lab if l[0] == "Contacts and locks"] == [("Contacts and locks", 'NONE')], [l for l in lab if "Contacts" in l[0]])
check("viewport line (live)", LIVE.overlay_line(C)[0] == "Live: not baked", LIVE.overlay_line(C))
LIVE.bake_blocking(C); LIVE.refresh(C); lab, ops, props, prog = rows(draw())
check("baked: 'Baked: up to date' (V62: and what the file on disk holds) with a check icon, Remove bake offered", any(l[0].startswith("Baked: up to date") and l[1] == 'CHECKMARK' for l in lab) and "not saved yet" in " ".join(l[0] for l in lab) and "Remove bake" in ops, (lab[:3], ops))  # V62 (item 2): the text now says what the file on disk holds
check("viewport line (baked)", LIVE.overlay_line(C)[0] == "Baked: up to date", LIVE.overlay_line(C))
# make it stale: move a key
act = rv.action(); fc = [f for f in rv.fcurves_of(act) if f.data_path.startswith('pose.bones["mixamorig:LeftLeg"].')][0]; fc.keyframe_points[0].co.y += 0.01; fc.update(); bpy.context.view_layer.update(); rv.at(3); LIVE.sync(C)
lab, ops, props, prog = rows(draw())
check("out of date: 'Baked: out of date (keys changed since the bake)' with a warning icon", ("Baked: out of date (keys changed since the bake)", 'ERROR') in lab or any("out of date" in l[0] and l[1] == 'ERROR' for l in lab), lab[:4])
check("viewport line (out of date)", LIVE.overlay_line(C)[0] == "Baked: out of date", LIVE.overlay_line(C))
# running bake: progress bar and the viewport line show the percentage
ok, _ = LIVE.bake_start(C, "button"); V60 = G["V60"]; V60._rv_continue(); lab, ops, props, prog = rows(draw())
check("while baking: a progress bar with the percentage, no Bake button", len(prog) == 1 and "%" in prog[0][2] and "Bake holds to the rig" not in ops, (prog, ops))
check("viewport line while baking shows the percentage and Esc", "Baking holds to the rig:" in LIVE.overlay_line(C)[0] and "Esc" in LIVE.overlay_line(C)[0], LIVE.overlay_line(C)[0])
rv.dumpj("panel.json", dict(results=RES, failed=FAIL)); rv.log("PN_RESULT", "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
