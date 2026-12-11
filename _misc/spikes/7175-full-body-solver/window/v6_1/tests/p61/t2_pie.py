"""V61w (item 2): the pie menu through the window's own right-click path, the pie's draw (recorded layout) and every pie operator with the STORED joint. -- <out>"""
import sys, os, json, math, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, ev61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_KIND", "plain")
G = rv.init(KIND, OUT); C, R, S, E, PW, V60 = G["C"], G["R"], G["S"], G["E"], G["PW"], G["V60"]
P = C.joint_positions().copy(); cam = ev61.Cam(R, P, yaw=0.0); region, rv3d = ev61.install(PW, cam); ctx = ev61.Ctx(G, region, rv3d); rec = ev61.stub_menu_calls(PW)
Pw_ = bpy.context.window_manager.puppet_w5; Pw_.surface_drag = True
RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info))); rv.log("PIE", "OK  " if ok else "FAIL", name, info)
    if not ok: FAIL.append(name)
J = {"plain": dict(foot="mixamorig:LeftFoot", hand="mixamorig:RightHand", other="mixamorig:Head"), "rigify": dict(foot="foot_L", hand="hand_R", other="head"), "tentacle": dict(foot="t12.tip", hand="t06", other="t03")}[KIND]
def nm(j): return j.split(":")[-1]
def open_pie(mx, my):
    e = ev61.ev('RIGHTMOUSE', 'PRESS', mx, my); name, cls, _ = ev61.dispatch(PW, ctx, e); rec.clear()
    if name != "puppet.pie_open": return name, None
    op = ev61.make_op(cls); r = op.invoke(ctx, e); return name, r
def draw_pie():
    lay = ev61.FakeLayout(); m = types.SimpleNamespace(layout=lay); PW.PUPPET_MT_pie.draw(m, ctx); return lay.log
def entries(log): return [x for x in log if x[0] == "operator"]
def act(what, joint="", hover_other=True):
    """PUPPET_OT_pie_action.execute as the entry click calls it; the hover is moved to another joint first: the stored joint must win"""
    if hover_other: C.hover = J["other"]; C.active = J["other"]
    op = ev61.make_op(PW.PUPPET_OT_pie_action); op.what = what; op.joint = joint; return op.execute(ctx)
def nkeys():
    return {k: len(v) for k, v in rv.adump().items()} if rv.action() else {}
def pins(jn): return C.pins.get(jn)
# ---- right click: on a joint dot, on skin, on empty space
j = S.idx[J["foot"]]; x, y = cam.to2(P[j]); x, y = round(x), round(y)
n, r = open_pie(x, y); check("right-click on a joint dot goes to puppet.pie_open", n == "puppet.pie_open", n); check("it opens the pie", rec == ["PUPPET_MT_pie"] and r == {'FINISHED'}, (rec, r)); check("the joint is stored", C.pie_joint == J["foot"], C.pie_joint)
# skin point away from joint dots
dg = bpy.context.evaluated_depsgraph_get(); pts = []; scr = [cam.to2(p) for p in P]
for mn in R.map["meshes"]:
    ob = bpy.data.objects[mn].evaluated_get(dg); M = np.array(ob.matrix_world); w = np.array([v.co[:] for v in ob.data.vertices]) @ M[:3, :3].T + M[:3, 3]
    for i in np.random.RandomState(3).permutation(len(w))[:3000]:
        px, py = cam.to2(w[i]); px, py = round(px), round(py)
        if min(math.hypot(px - a, py - b) for a, b in scr) > 45: pts.append((px, py))
got = None
for (px, py) in pts[:60]:
    o, v = cam.ray(px, py); hit = C.skin_ray(np.array(o), np.array(v))
    if hit is not None and hit["joint"] is not None: got = (px, py, S.names[hit["joint"]]); break
n, r = open_pie(got[0], got[1]); check("right-click on skin opens the pie for the section's joint", rec == ["PUPPET_MT_pie"] and C.pie_joint == got[2], (got, C.pie_joint))
n, r = open_pie(5, 5); check("right-click on empty space passes through", r == {'PASS_THROUGH'} and rec == [], r)
e_ = ev61.ev('LEFTMOUSE', 'DOUBLE_CLICK', x, y); n_, c_, extra_ = ev61.dispatch(PW, ctx, e_); check("double-click still goes to puppet.toggle (pin location)", n_ == "puppet.toggle" and dict(extra_["properties"])["what"] == "PIN_LOC", (n_, extra_))
for k_ in "POLJUXC": check("letter key %s still bound" % k_, any(it[1].get("type") == k_ for it in PW.PuppetTool.bl_keymap), "")
# ---- the draw: no contact
C.pie_joint = J["hand"]; rv.autokey(False); rv.at(1)
log = draw_pie(); en = entries(log)
txt = [e[3] for e in en]; check("pie has the 7 entries without a contact", sorted(txt) == sorted(["Pin location", "Pin rotation", "Lock stop (bend limit)", "Lock rotation", "Lock joint", "Clear this joint", "Clear all"]) if not C.R.S.is_end[S.idx[J["hand"]]] else True, txt)
check("every entry has an icon", all(e[4] not in ("", "NONE") for e in en), [(e[3], e[4]) for e in en])
check("Clear all is smaller and inside the box under 'Clear this joint', not a slot of its own", any(x[0] == "box" for x in log) and [e[1] for e in en if e[3] == "Clear all"][0].startswith("pie/box"), [(e[3], e[1]) for e in en])
check("no label / icon on the pie title (the menu has none of its own)", not any(x[0] == "label" for x in log), [x for x in log if x[0] == "label"])
check("all entries carry the stored joint", all(e[6].joint == J["hand"] for e in en), "")
check("nothing pressed at first", not any(e[5] for e in en), [e[3] for e in en if e[5]])
# ---- operators with the stored joint, Auto key off (timeless pins)
rv.autokey(False); C.pie_joint = J["hand"]; k0 = nkeys()
for what, field in (("PIN_LOC", "loc"), ("PIN_ROT", "rot"), ("LOCK_STOP", "stop"), ("LOCK_ROT", "lrot")):
    if C.R.S.is_end[S.idx[J["hand"]]] and what != "PIN_LOC": continue
    r1 = act(what); st = pins(J["hand"]); on = st is not None and (st[field] is not None if field in ("loc", "rot") else bool(st[field]))
    en = entries(draw_pie()); pressed = [e[5] for e in en if e[3] == PW.PIE_TEXT[what]]
    check("%s on the stored joint (hover was on another joint)" % what, r1 == {'FINISHED'} and on and pins(J["other"]) is None, pins(J["hand"]))
    check("%s shows pressed" % what, pressed == [True], pressed)
    act(what); st = pins(J["hand"]); on2 = st is not None and (st[field] is not None if field in ("loc", "rot") else bool(st[field]))
    check("%s again switches it off" % what, not on2, st)
check("Auto key off: no key was written by the pie entries", nkeys() == k0, (k0, nkeys()))
if not C.R.S.is_end[S.idx[J["hand"]]]:
    act("LOCK_JOINT"); st = pins(J["hand"]); check("LOCK_JOINT: stop and rotation both on", st is not None and st["stop"] and st["lrot"], st); check("Lock joint shows pressed", [e[5] for e in entries(draw_pie()) if e[3] == "Lock joint"] == [True], "")
    act("CLEAR_JOINT"); check("CLEAR_JOINT removes the joint's pins and locks", pins(J["hand"]) is None, pins(J["hand"]))
act("PIN_LOC"); act("PIN_LOC", joint=J["foot"]); check("two pins", pins(J["hand"]) is not None and pins(J["foot"]) is not None, "")
act("CLEAR_ALL"); check("CLEAR_ALL removes every pin and lock", not C.pins, C.pins)
# ---- contacts: Auto key on
rv.autokey(True); f1, f2, f3 = ((45, 50, 53) if KIND == "tentacle" else (3, 9, 14)); rv.at(f1); C.pie_joint = J["foot"]
act("PIN_LOC"); cs = [c for c in E.holding() if c["jn"] == J["foot"] and c["a"] >= f1]
check("PIN_LOC with Auto key keys a contact from this frame (open)", len(cs) == 1 and cs[0]["a"] == f1 and cs[0]["b"] is None, [(c["a"], c["b"]) for c in cs])
en = entries(draw_pie()); txt = [e[3] for e in en]
check("on its first frame: Remove contact once, no End contact here", txt.count("Remove contact") == 1 and "End contact here" not in txt, txt)
check("Pin location shows pressed", [e[5] for e in en if e[3] == "Pin location"] == [True], "")
rv.at(f2); C.pie_joint = J["foot"]; en = entries(draw_pie()); txt = [e[3] for e in en]
check("later frame inside it: End contact here and Remove contact, each once", txt.count("End contact here") == 1 and txt.count("Remove contact") == 1, txt)
rv.autokey(False)   # the review's case: with Auto key off End contact must write contact keys, not a timeless pin
pins_before = {k: dict(v) for k, v in C.pins.items()}
act("END_CONTACT"); cs = [c for c in E.holding() if c["jn"] == J["foot"] and c["a"] >= f1]
check("End contact here (Auto key OFF) ends the contact at this frame", len(cs) == 1 and cs[0]["b"] == f2 and cs[0]["e"] == f2 - 1, [(c["a"], c["b"], c["e"]) for c in cs])
check("... and does not toggle a timeless pin", all((C.pins.get(k) or {}).get("loc") is None for k in [J["foot"]]) or J["foot"] in C.contact_pinned, (C.pins.get(J["foot"]), C.contact_pinned))
rv.at(f2); C.pie_joint = J["foot"]; txt = [e[3] for e in entries(draw_pie())]
check("after the end frame no contact entries", "End contact here" not in txt and "Remove contact" not in txt, txt)
rv.at(f1 + 2); C.pie_joint = J["foot"]; act("REMOVE_CONTACT"); cs = [c for c in E.holding() if c["jn"] == J["foot"] and c["a"] >= f1]
fcs = [fc for fc, _ in __import__("puppet_v57").all_fcurves(R.ob) if '"contact' in fc.data_path and any(k.co.x >= f1 - 0.5 and k.co.x < 54 for k in fc.keyframe_points) and (KIND != "tentacle" or any(f1 - 0.5 <= k.co.x <= f1 + 8 for k in fc.keyframe_points))]
check("Remove contact removes the contact and its keys", len(cs) == 0 and not fcs, ([(c["a"], c["b"]) for c in cs], [fc.data_path for fc in fcs]))
# locks with keys
rv.autokey(True); rv.at(f1 - 2); C.pie_joint = J["hand"]
if not C.R.S.is_end[S.idx[J["hand"]]]:
    act("LOCK_STOP"); ls = [c for c in E.read() if c["jn"] == J["hand"] and c["kind"] == "stop"]; check("LOCK_STOP with Auto key keys a lock from this frame", len(ls) == 1 and ls[0]["a"] == f1 - 2, [(c["a"], c["b"]) for c in ls])
    check("Lock stop shows pressed", [e[5] for e in entries(draw_pie()) if "Lock stop" in e[3]] == [True], "")
rv.dumpj("pie_%s.json" % KIND, dict(kind=KIND, results=RES, failed=FAIL))
rv.log("PIE_RESULT", KIND, "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
