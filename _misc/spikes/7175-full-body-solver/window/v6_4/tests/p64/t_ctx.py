"""V64 (item 1): the right-click CONTEXT MENU through the window's own path. -- <out>   env P64_KIND = steps | tentacle (default steps), P64_UNDO=1 (default) real operator + real ed.undo
What is driven: the tool keymap (PuppetTool.bl_keymap) with RMB PRESS / CLICK / CLICK_DRAG as Blender's window manager would send them (ev64.rmb), the operators' own invoke(), the menu's draw function
into a recording layout, and the REAL operator bpy.ops.puppet.pie_action (+ real bpy.ops.ed.undo). NOT driven (needs a window): the popup itself, Bforartists' own keymaps for the events passed on."""
import sys, os, json, math, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "p61"))
import numpy as np, bpy, rv, ev64
from ev64 import ev61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P64_KIND", "steps")
G = rv.init(KIND, OUT); C, R, S, E, PW, V57 = G["C"], G["R"], G["S"], G["E"], G["PW"], G["V57"]
loc = [c for c in E.read() if c["kind"] == "loc"]; c0 = loc[0]; jn = c0["jn"]; a, e = c0["a"], c0["e"]; fin = a + 3; fout = e + 6
other = [n for n in S.names if n != jn and not S.is_end[S.idx[n]]][1]
endpt = [n for n in S.names if S.is_end[S.idx[n]]][0]
rv.at(fin); rv.autokey(False); C.dirty = True   # the dots and the camera are made at the frame the clicks happen on
P = C.joint_positions().copy(); cam = ev61.Cam(R, P, yaw=0.0); region, rv3d = ev61.install(PW, cam); ctx = ev61.Ctx(G, region, rv3d)
pops = []; ctx.window_manager.popup_menu = lambda draw, title="", icon='NONE': pops.append((draw, title, icon))
wmp = bpy.context.window_manager.puppet_w5; wmp.surface_drag = True
RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:600])); rv.log("CTX", "OK  " if ok else "FAIL", name, str(info)[:300])
    if not ok: FAIL.append(name)
rv.log("CTX", "kind", KIND, "joint", jn, "contact", a, c0["b"], e, "other", other, "end point", endpt)
def autokey(on): rv.autokey(on)
def pretty(j): return V57.pretty(j)
check("default Right-click setting is Context Menu (PUPPET_RMB unset)", PW.rmb_mode(ctx) == "MENU" and wmp.right_click == "MENU", (PW.rmb_mode(ctx), wmp.right_click, os.environ.get("PUPPET_RMB")))
# ---------------------------------------------------------------- A: the event path
def state_light(): return json.dumps([sorted((c["jn"], c["kind"], c["a"], c["b"]) for c in E.read()), sorted((k, str(v)) for k, v in C.pins.items()), C.pie_joint], default=str)
rv.at(fin); autokey(False)
x, y = [round(v) for v in cam.to2(P[S.idx[jn]])]
dg = bpy.context.evaluated_depsgraph_get(); pts = []; scr = [cam.to2(p) for p in P]
for mn in R.map["meshes"]:
    ob = bpy.data.objects[mn].evaluated_get(dg); M = np.array(ob.matrix_world); w = np.array([v.co[:] for v in ob.data.vertices]) @ M[:3, :3].T + M[:3, 3]
    for i in np.random.RandomState(3).permutation(len(w))[:3000]:
        px, py = cam.to2(w[i]); px, py = round(px), round(py)
        if min(math.hypot(px - a_, py - b_) for a_, b_ in scr) > 45: pts.append((px, py))
sk = None
for (px, py) in pts[:80]:
    o, v = cam.ray(px, py); hit = C.skin_ray(np.array(o), np.array(v))
    if hit is not None and hit["joint"] is not None: sk = (px, py, S.names[hit["joint"]]); break
C.pie_joint = None; n0 = len(pops)
r = ev64.rmb(PW, ctx, x, y)
check("A1 right button PRESS on a joint dot is taken by nobody (no pie, no menu on press)", r["press"] == (None, None), r)
check("A1 the CLICK (press and release, no drag) on a joint dot goes to puppet.context_open and opens the menu", r["click"] == ("puppet.context_open", {'FINISHED'}) and len(pops) == n0 + 1, r)
check("A1 the menu title is the joint name, and the joint is stored", pops[-1][1] == pretty(C.pie_joint) and C.pie_joint == jn and C.active == jn, (pops[-1][1], C.pie_joint))
check("A1 the popup title carries no icon", pops[-1][2] == 'NONE', pops[-1][2])
C.pie_joint = None; n0 = len(pops); r = ev64.rmb(PW, ctx, sk[0], sk[1])
check("A2 click on the SKIN opens the menu for the section's joint", r["click"] == ("puppet.context_open", {'FINISHED'}) and len(pops) == n0 + 1 and C.pie_joint == sk[2] and pops[-1][1] == pretty(sk[2]), (sk, C.pie_joint, r))
C.pie_joint = None; n0 = len(pops); r = ev64.rmb(PW, ctx, 5, 5)
check("A3 click on empty space: not taken (PASS_THROUGH, no menu): Bforartists' own right-click answers", r["click"] == ("puppet.context_open", {'PASS_THROUGH'}) and len(pops) == n0 and C.pie_joint is None, r)
snap0 = state_light(); keys0 = json.dumps(sorted((k, sorted(v)) for k, v in rv.adump().items()), default=str); n0 = len(pops)
for (nm_, sx, sy) in (("dot", x, y), ("skin", sk[0], sk[1]), ("empty", 5, 5)):
    for dx, dy in ((40, 0), (0, -25), (6, 6), (-300, 90)):
        r = ev64.rmb(PW, ctx, sx, sy, drag_to=(sx + dx, sy + dy))
        check("A4 right press-and-drag from %s by (%d,%d): no operator, no menu, no CLICK; the drag event finds no tool item" % (nm_, dx, dy), r["press"] == (None, None) and r["click"] is None and r["drag"] == (None,) and len(pops) == n0, r)
check("A4 after twelve right drags nothing changed (pins, contacts, joint, animator keys)", state_light() == snap0 and json.dumps(sorted((k, sorted(v)) for k, v in rv.adump().items()), default=str) == keys0, "")
r = ev64.rmb(PW, ctx, x, y, drag_to=(x + 2, y + 1)); check("A5 a 2 px wobble is still a click (below the drag threshold)", r["click"] == ("puppet.context_open", {'FINISHED'}), r)
check("A6 no RMB item in the tool keymap except PRESS (pie, gated) and CLICK (menu); none for CLICK_DRAG", sorted((it[0], it[1]["value"]) for it in PW.PuppetTool.bl_keymap if it[1]["type"] == 'RIGHTMOUSE') == [("puppet.context_open", "CLICK"), ("puppet.pie_open", "PRESS")], [(it[0], it[1]["value"]) for it in PW.PuppetTool.bl_keymap if it[1]["type"] == 'RIGHTMOUSE'])
for k_ in "POLJUXC": check("A7 letter key %s still bound" % k_, any(it[1].get("type") == k_ for it in PW.PuppetTool.bl_keymap), "")
e_ = ev61.ev('LEFTMOUSE', 'DOUBLE_CLICK', x, y); n_, c_, extra_ = ev64.dispatch64(PW, ctx, e_); check("A7 double-click still goes to puppet.toggle (pin location)", n_ == "puppet.toggle" and dict(extra_["properties"])["what"] == "PIN_LOC", (n_, extra_))
# the Pie setting: the v6.3 path
rec = ev61.stub_menu_calls(PW); wmp.right_click = 'PIE'; C.pie_joint = None; n0 = len(pops)
r = ev64.rmb(PW, ctx, x, y)
check("B1 setting Pie Menu: the PRESS on a dot opens the pie (v6.3), no popup menu, no click follows", r["press"] == ("puppet.pie_open", {'FINISHED'}) and rec == ["PUPPET_MT_pie"] and len(pops) == n0 and r["click"] is None and C.pie_joint == jn, (r, rec))
rec.clear(); r = ev64.rmb(PW, ctx, sk[0], sk[1]); check("B1 Pie Menu on the skin", r["press"] == ("puppet.pie_open", {'FINISHED'}) and rec == ["PUPPET_MT_pie"] and C.pie_joint == sk[2], (r, rec))
rec.clear(); r = ev64.rmb(PW, ctx, 5, 5); check("B1 Pie Menu on empty space: PRESS passes through, the CLICK is nobody's (Bforartists' own answers), no menu", r["press"] == ("puppet.pie_open", {'PASS_THROUGH'}) and r["click"] == (None, None) and rec == [] and len(pops) == n0, r)
wmp.right_click = 'MENU'; PW.bpy = bpy
check("B2 the hint line follows the setting", PW.hint_text(ctx) == PW.HINT_MENU and "context menu" in PW.HINT_MENU, PW.hint_text(ctx))
wmp.right_click = 'PIE'; check("B2 hint with Pie Menu is the v6.3 text", PW.hint_text(ctx) == PW.HINT and "pie menu" in PW.HINT, PW.hint_text(ctx)); wmp.right_click = 'MENU'
# ---------------------------------------------------------------- C: the menu draw
def draw_menu(j): lay = ev64.RL(); PW.draw_context_menu(lay, C, j); return lay.log
def draw_pie(j):
    C.pie_joint = j; lay = ev64.RL(); PW.PUPPET_MT_pie.draw(types.SimpleNamespace(layout=lay), ctx); return lay.log
ORDER = ["Pin location", "Pin rotation", "Lock stop (bend limit)", "Lock rotation", "Lock joint", "|", "Key contact here (location)", "Key contact here (rotation)", "End contact here", "|", "Remove contact", "Remove all contacts on this joint", "Remove all contacts", "|", "Clear this joint", "Clear all"]
def tokens(log):   # the entry text without the grey reason (two spaces + bracket) and without the count of "Remove all contacts (n)"
    out = []
    for x_ in log:
        if x_[0] == "separator": out.append("|")
        elif x_[0] == "operator": out.append("Remove all contacts" if x_[2].startswith("Remove all contacts (") else x_[2].split("  (")[0])
    return out
log = draw_menu(jn); lb = [x_ for x_ in log if x_[0] == "label"]
check("C1 title: ONE plain label with the joint name, no icon; nothing else is a label", len(lb) == 1 and lb[0][1] == pretty(jn) and lb[0][2] == 'NONE' and log[0] == lb[0], lb)
tk = tokens(log); tk2 = [t.replace("Lock stop (bend limit)", "Lock stop (bend limit)") for t in tk]
check("C1 order: pins and locks | key / end contact | remove | clear, three separators", tk2 == ORDER, tk2)
check("C1 every entry has an icon (a built-in one); the label has none", all(x_[3] not in ("", "NONE") for x_ in ops_ if True) if (ops_ := ev64.ops_of(log)) else False, [(x_[2], x_[3]) for x_ in ev64.ops_of(log)])
check("C1 all entries are puppet.pie_action with the stored joint", all(x_[1] == "puppet.pie_action" and x_[6].joint == jn for x_ in ev64.ops_of(log)), "")
frames = [("before the contact", a - 3), ("first frame", a), ("inside", fin), ("last held frame", e), ("after", e + 3), ("far after", fout)]
diff_rows = []
for ak in (False, True):
    autokey(ak)
    for lab, f in frames:
        rv.at(f)
        for jj, jl in ((jn, "contact joint"), (other, "other joint"), (endpt, "end point")):
            m, p_ = ev64.sig(draw_menu(jj)), ev64.sig(draw_pie(jj))
            # the menu has Clear this joint and Clear all as full entries, the pie too (Clear all in a smaller column): same texts, icons, depress, enabled
            ok = m == p_
            if not ok: diff_rows.append((ak, lab, jl, [x_ for x_ in m if x_ not in p_], [x_ for x_ in p_ if x_ not in m]))
check("C2 the menu and the v6.3 pie show the same entries (text, icon, pressed, greyed, operator values) at 6 frames x 3 joints x Auto key on / off", not diff_rows, diff_rows[:3])
def enabled_of(log, text_start):
    r_ = [x_ for x_ in ev64.ops_of(log) if x_[2].startswith(text_start)]; return (r_[0][5], r_[0][2]) if r_ else None
autokey(False)
rv.at(a - 3); L1 = draw_menu(jn); rv.at(a); L2 = draw_menu(jn); rv.at(fin); L3 = draw_menu(jn); rv.at(e + 3); L4 = draw_menu(jn); rv.at(fin); L5 = draw_menu(other); rv.at(fin); L6 = draw_menu(endpt)
g = enabled_of
check("C3 reasons before the contact: End contact / Remove contact greyed with the frame in brackets, Key contact (location) usable", g(L1, "End contact") == (False, "End contact here  (no contact holds it on frame %d)" % (a - 3)) and g(L1, "Remove contact")[0] is False and "no contact on frame %d" % (a - 3) in g(L1, "Remove contact")[1] and g(L1, "Key contact here (location)")[0] is True, (g(L1, "End contact"), g(L1, "Remove contact"), g(L1, "Key contact here (location)")))
check("C3 first frame: End contact greyed 'it starts on this frame: remove it', Key location greyed 'already held on frame', Remove contact usable", "it starts on this frame: remove it" in g(L2, "End contact")[1] and g(L2, "End contact")[0] is False and "already held on frame %d" % a in g(L2, "Key contact here (location)")[1] and g(L2, "Remove contact")[0] is True, (g(L2, "End contact"), g(L2, "Key contact here (location)")))
check("C3 inside: End contact, Remove contact, Remove on this joint, Remove all (n) usable; Key location greyed", all(g(L3, t)[0] for t in ("End contact", "Remove contact", "Remove all contacts on this joint", "Remove all contacts (")) and g(L3, "Key contact here (location)")[0] is False, [g(L3, t) for t in ("End contact", "Remove contact", "Remove all contacts on this joint", "Remove all contacts (", "Key contact here (location)")])
check("C3 after the contact: End greyed, Remove contact greyed, Remove on this joint usable", g(L4, "End contact")[0] is False and g(L4, "Remove contact")[0] is False and g(L4, "Remove all contacts on this joint")[0] is True, (g(L4, "End contact"), g(L4, "Remove contact")))
check("C3 a joint without contact: 'none on this joint'", g(L5, "Remove all contacts on this joint") == (False, "Remove all contacts on this joint  (none on this joint)"), g(L5, "Remove all contacts on this joint"))
check("C3 end point: Pin rotation and the locks greyed, Pin location usable, Key contact (rotation) says 'only Pin location on an end point'", all(g(L6, t)[0] is False for t in ("Pin rotation", "Lock stop", "Lock rotation", "Lock joint")) and g(L6, "Pin location")[0] is True and "only Pin location on an end point" in g(L6, "Key contact here (rotation)")[1], [g(L6, t) for t in ("Pin rotation", "Pin location", "Key contact here (rotation)")])
check("C3 the 'Remove all contacts' label carries the count", g(L3, "Remove all contacts (")[1].startswith("Remove all contacts (%d)" % len([c for c in E.read() if c["kind"] in ("loc", "rot")])), g(L3, "Remove all contacts ("))
# ---------------------------------------------------------------- D: every entry, real operator, real undo
def adump_noncontact(): return {k: v for k, v in rv.adump().items() if k[0].startswith("pose.bones")}
def state():
    return dict(contacts=sorted((c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in E.read() if c["kind"] in ("loc", "rot", "stop", "lrot")), pins=str(rv.arm().get(PW.PINS_KEY))  , pins_all=json.dumps(sorted((k, str(v)) for k, v in C.pins.items())), anim=json.dumps(sorted((k, sorted(v.items())) for k, v in adump_noncontact().items()), default=str),
                allkeys=json.dumps(sorted((k, sorted(v)) for k, v in rv.adump().items()), default=str), raw=rv.adump())
def run_entry(what, f, j, ak, pre=None):
    global E
    autokey(ak); rv.at(f); C.pie_joint = j
    if pre: pre()
    bpy.ops.ed.undo_push(message="p64 base"); S0 = state(); rv.at(f)
    cnt = dict(n=0); _pl, _pu = PW._push_later, C.push_undo
    PW._push_later = lambda m: cnt.__setitem__("n", cnt["n"] + 1); C.push_undo = lambda m: (cnt.__setitem__("n", cnt["n"] + 1), _pu(m))[1]   # count undo pushes the entry makes ITSELF (there must be none)
    res = bpy.ops.puppet.pie_action(what=what, joint=j); PW._push_later, C.push_undo = _pl, _pu
    bpy.ops.ed.undo_push(message="p64 operator step")   # headless Blender does not push the step an operator's UNDO flag asks for: this is that ONE step, made by hand
    S1 = state(); msg = C.msg
    try: bpy.ops.ed.undo(); uerr = None
    except Exception as ex: uerr = repr(ex)[:120]
    PW._after_undo(); E = C.contacts; E._cl_key = None; rv.arm(); S2 = state()   # the window's own undo handler (rebind, reload pins, forget the remembered pose), then the contact list cache is dropped
    dd = {k: (str(S0[k])[:400], str(S2[k])[:400]) for k in S0 if k not in ("raw", "pins_all") and S0[k] != S2[k]}; adk = rv.adiff(S0["raw"], S1["raw"])[:8]
    return dict(contacts_list_before=S0["contacts"], own_undo_pushes=cnt["n"], undo_diff=dd, key_changes=[str(x) for x in adk], undo_error=uerr, what=what, frame=f, autokey=ak, result=sorted(res), msg=msg, changed=S1 != S0 and (S1["pins_all"] != S0["pins_all"] or S1["contacts"] != S0["contacts"] or S1["allkeys"] != S0["allkeys"]), restored_by_ONE_undo=all(S2[k] == S0[k] for k in S0 if k != "pins_all"), animator_keys_changed=any(x_[0] in ("VALUE", "REMOVED") and "contact" not in x_[1] for x_ in rv.adiff(S0["raw"], S1["raw"])), tool_keys_added=len([x_ for x_ in rv.adiff(S0["raw"], S1["raw"]) if x_[0] == "ADDED" and "contact" not in x_[1]]), contact_keys_changed=len([x_ for x_ in rv.adiff(S0["raw"], S1["raw"]) if "contact" in x_[1]]), contacts_before=len(S0["contacts"]), contacts_after=len(S1["contacts"]))
rows = []
cases = [("PIN_LOC", fin, jn), ("PIN_ROT", fin, jn), ("LOCK_STOP", fin, jn), ("LOCK_ROT", fin, jn), ("LOCK_JOINT", fin, jn), ("KEY_CONTACT_ROT", fin, jn), ("END_CONTACT", fin, jn), ("REMOVE_CONTACT", fin, jn),
         ("REMOVE_JOINT_CONTACTS", fin, jn), ("REMOVE_ALL_CONTACTS", fin, jn), ("KEY_CONTACT_LOC", fout, jn), ("CLEAR_JOINT", fin, other), ("CLEAR_ALL", fin, other), ("PIN_LOC", fin, other), ("PIN_ROT", fin, other), ("LOCK_JOINT", fin, other)]
snapP = C.snap_all()
for ak in (False, True):
    for what, f, j in cases:
        pre = None
        if what in ("CLEAR_JOINT", "CLEAR_ALL"): pre = (lambda jj=j: (autokey(False), C.toggle(jj, "PIN_LOC"), autokey(ak)))
        rows.append(run_entry(what, f, j, ak, pre))
        if what in ("CLEAR_JOINT", "CLEAR_ALL"): C.restore_all(snapP); C.dirty = True
json.dump(rows, open(os.path.join(OUT, "entries_%s.json" % KIND), "w"), indent=1, default=str)
for r_ in rows: rv.log("CTX", "ENTRY", r_["what"], "f%d" % r_["frame"], "ak" if r_["autokey"] else "no-ak", "changed" if r_["changed"] else "no-change", "ONE-undo-restores" if r_["restored_by_ONE_undo"] else "UNDO-DIFFERS", "ANIMATOR-KEYS-CHANGED" if r_["animator_keys_changed"] else "animator-keys-untouched", "added-seen-pose-key-rows=%d contact-key-rows=%d" % (r_["tool_keys_added"], r_["contact_keys_changed"]), "|", r_["msg"], "| UNDODIFF", str(r_["undo_diff"])[:500], "| KEYCH", r_["key_changes"][:3])
check("D1 every entry (16 cases x Auto key on / off) is ONE real undo step: one ed.undo restores contacts, pins and every key", all(r_["restored_by_ONE_undo"] for r_ in rows), [(r_["what"], r_["autokey"]) for r_ in rows if not r_["restored_by_ONE_undo"]])
check("D1b no entry pushes an undo step of its own (so the operator's single UNDO step is the only one)", all(r_["own_undo_pushes"] == 0 for r_ in rows) and "UNDO" in PW.PUPPET_OT_pie_action.bl_options, [(r_["what"], r_["own_undo_pushes"]) for r_ in rows if r_["own_undo_pushes"]])
check("D2 every entry returns FINISHED", all(r_["result"] == ["FINISHED"] for r_ in rows), [(r_["what"], r_["result"]) for r_ in rows if r_["result"] != ["FINISHED"]])
check("D3 the entries that should act changed something (pins / contacts / keys), Auto key on and off", all(r_["changed"] for r_ in rows if r_["what"] in ("PIN_LOC", "PIN_ROT", "END_CONTACT", "REMOVE_CONTACT", "REMOVE_JOINT_CONTACTS", "REMOVE_ALL_CONTACTS", "KEY_CONTACT_LOC", "KEY_CONTACT_ROT", "CLEAR_JOINT", "CLEAR_ALL") and "end point" not in r_["msg"]), [(r_["what"], r_["autokey"], r_["msg"]) for r_ in rows if not r_["changed"] and "end point" not in r_["msg"]])   # (an end point refuses Pin rotation and the locks: greyed in the menu, and the entry says so if forced)
check("D4 no existing key of the animator (pose.bones channels other than the tool's contact channels) is changed or removed by any entry (new Extreme keys of the seen pose are listed per entry)", not any(r_["animator_keys_changed"] for r_ in rows), [(r_["what"], r_["autokey"]) for r_ in rows if r_["animator_keys_changed"]])
check("D5 the status line says what happened for every entry", all(r_["msg"] for r_ in rows), [(r_["what"]) for r_ in rows if not r_["msg"]])
# the stored joint, hover elsewhere
autokey(False); rv.at(fin); C.pie_joint = jn; C.hover = other; C.active = other; bpy.ops.ed.undo_push(message="p64 base"); bpy.ops.ed.undo_push(message="p64 base2"); S0 = state()
bpy.ops.puppet.pie_action(what="PIN_LOC", joint=""); bpy.ops.ed.undo_push(message="p64 operator step"); S1 = state(); bpy.ops.ed.undo(); PW._after_undo(); E = C.contacts; E._cl_key = None
check("D6b joint='' (as a menu entry without an explicit joint would) acts on the STORED joint, not the hover", any(jn in r_ for r_ in [str(S1["contacts"]) + S1["pins"]]) and S1 != S0 and other not in S1["pins"], (S1["pins"][:200]))

# ---------------------------------------------------------------- E: the round trip puppet -> normal -> puppet after menu entries (the standard: 0.0 mm; the tool does not touch the solver)
import numpy as _np
def rt_error(frames):
    rv.enter(); A_ = {}
    for f in frames: rv.at(f); A_[f] = _np.array(rv.Pw()).copy()
    rv.leave()
    for f in frames: rv.at(f)
    rv.enter(); worst = 0.0
    for f in frames: rv.at(f); worst = max(worst, float(_np.abs(_np.array(rv.Pw()) - A_[f]).max()) * 1e3)
    return worst
fr_all = sorted(set([max(1, a - 2), a + 1, fin, e, e + 2, fout, fout + 3]))
rt = {}
for ak, what, f, j in ((False, "END_CONTACT", fin, jn), (True, "KEY_CONTACT_LOC", fout, jn), (False, "REMOVE_CONTACT", fin, jn), (True, "PIN_LOC", fin, other)):
    autokey(ak); rv.at(f); C.pie_joint = j; bpy.ops.puppet.pie_action(what=what, joint=j); rt["%s autokey=%s" % (what, ak)] = rt_error(fr_all)
check("E1 round trip puppet -> normal -> puppet after menu entries: worst joint difference <= 0.001 mm", all(v <= 0.001 for v in rt.values()), {k: round(v, 6) for k, v in rt.items()})
RES.append(dict(test="E1 numbers (mm)", ok=True, info=json.dumps(rt)))
json.dump(dict(kind=KIND, joint=jn, frames=dict(a=a, e=e, inside=fin, outside=fout), results=RES, failed=FAIL), open(os.path.join(OUT, "ctx_%s.json" % KIND), "w"), indent=1, default=str)
rv.log("CTX_RESULT", KIND, "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
