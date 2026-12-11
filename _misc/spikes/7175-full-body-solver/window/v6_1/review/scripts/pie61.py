"""REVIEW v6.1, check B: the pie menu through the window path. -- <out> <kind>
RMB press (keymap rules) on joint A -> the pie is drawn (recording layout) -> the mouse hovers joint B -> each entry's operator (puppet.pie_action, the properties the
layout gave it) -> state, keys; one undo step per entry (ed.undo_push as Blender does for an UNDO operator, then ed.undo): exact? Auto key on and off.
Entries offered inside a contact / on its first frame / outside; RMB on empty space; RMB during a drag."""
import sys, os, json, math, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, evr
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, V60, PW = G["C"], G["R"], G["S"], G["V60"], G["PW"]
import puppet_v61_live as LIVE
Pw_ = bpy.context.window_manager.puppet_w5; Pw_.surface_drag = True
cam = evr.Cam(R, R.map["meshes"]); region, rv3d = evr.install(PW, cam); ctx = evr.Ctx(G["arm"], region, rv3d); OPS = evr.opclasses(PW)
REC = []
class _Ops:
    def __init__(s): s.wm = types.SimpleNamespace(call_menu_pie=lambda name="": REC.append(name), call_menu=lambda name="": REC.append(name)); s.ed = bpy.ops.ed
class _B:
    def __init__(s): s.ops = _Ops()
    def __getattr__(s, k): return getattr(bpy, k)
PW.bpy = _B()
class L:
    def __init__(s, log, name="root"): s.log = log; s.name = name; s.scale_y = 1.0; s.enabled = True
    def menu_pie(s): return L(s.log, "pie")
    def box(s): return L(s.log, s.name + "/box")
    def column(s, align=False): return L(s.log, s.name + "/col")
    def row(s, align=False): return L(s.log, s.name + "/row")
    def separator(s): s.log.append(("sep", s.name))
    def label(s, text="", icon='NONE'): s.log.append(("label", s.name, text))
    def operator(s, idname, text="", icon='NONE', depress=False, emboss=True):
        o = types.SimpleNamespace(what=None, joint=None); s.log.append(("op", s.name, idname, text, icon, bool(depress), o, s.enabled)); return o
def draw_pie():
    log = []; m = types.SimpleNamespace(layout=L(log)); PW.PUPPET_MT_pie.draw(m, ctx); return log
def entries(log): return [(e[6].what, e[6].joint, e[5], e[1], e[7]) for e in log if e[0] == "op"]
def dot(jn): return cam.to2(C.joint_positions()[rv.jidx(jn)])
def state():
    R.rebind(); ob = rv.arm()
    return dict(act=rv.adump(), pins={k: (None if v["loc"] is None else 1, None if v["rot"] is None else 1, v["stop"], v["lrot"]) for k, v in C.pins.items()}, st=ob.get(V60.STATE_KEY) if hasattr(V60, "STATE_KEY") else None,
                cons=[(c["jn"], c["kind"], c["a"], c["b"]) for c in C.contacts.read()], P=rv.Pw().copy())
def same(a, b):
    rows = rv.adiff(a["act"], b["act"]); dP = float(np.linalg.norm(a["P"] - b["P"], axis=1).max() * 1e3)
    return dict(action_rows=len(rows), pins_equal=a["pins"] == b["pins"], contacts_equal=a["cons"] == b["cons"], pose_mm=round(dP, 3))
res = dict(kind=KIND, rows=[])
names = list(S.names); jA = names[len(names) // 2]; jB = names[len(names) // 2 + 2]
end_j = [n for n in names if S.is_end[S.idx[n]]][0]
# a contact on jA: Auto key on, P at 10, off at 20 (tentacle: the scene's own tip contact)
sc = bpy.context.scene
if KIND == "tentacle": cj = names[-1]; ca, cb = 15, 40
else:
    cj = [n for n in names if "Foot" in n or "foot" in n][0]; ca, cb = 10, 20
    V60.key_prop(C, cj, "loc", ca, True); V60.key_prop(C, cj, "loc", cb, False); LIVE.mark_dirty(); PW.tool_sync()
res["contact"] = (cj, ca, cb)
bpy.ops.ed.undo_push(message="start")
def rmb(jn):
    REC.clear(); x, y = dot(jn); t = evr.handle(PW, ctx, evr.ev('RIGHTMOUSE', 'PRESS', x, y), OPS); return [(a, b) for a, b, _ in t], list(REC)
for ak in (False, True):
    rv.autokey(ak)
    for f, where in ((ca + 4, "inside"), (ca, "first frame"), (cb + 3, "outside")):
        rv.at(f); PW.tool_sync()
        tried, rec = rmb(cj); stored = C.pie_joint
        # the mouse moves on to another joint before the entry is clicked
        x2, y2 = dot(jB); evr.handle(PW, ctx, evr.ev('MOUSEMOVE', 'NOTHING', x2, y2), OPS)
        log = draw_pie(); ent = entries(log)
        offered = [e[0] for e in ent]; joints = sorted({e[1] for e in ent})
        row = dict(autokey=ak, frame=f, where=where, keymap=tried, menu=rec, stored=stored, hover_now=C.hover, entries=offered, entry_joints=joints,
                   n_remove=offered.count("REMOVE_CONTACT"), n_end=offered.count("END_CONTACT"), pressed=[e[0] for e in ent if e[2]], greyed=[e[0] for e in ent if not e[4]], clear_all_in_box=any(e[0] == "CLEAR_ALL" and "/box" in e[3] for e in ent), effects={})
        for what in offered:
            if what == "CLEAR_ALL" and not ak: pass
            rv.at(f); PW.tool_sync(); bpy.ops.ed.undo_push(message="before " + what); before = state()
            op = evr.make_op(PW.PUPPET_OT_pie_action, dict(what=what, joint=[e[1] for e in ent if e[0] == what][0]))
            r = op.execute(ctx); PW.tool_sync(); bpy.ops.ed.undo_push(message="Puppet pie entry"); after = state()
            ch = same(before, after); cons_after = after["cons"]
            bpy.ops.ed.undo(); ctx.object = rv.arm(); PW.tool_sync(); rv.at(f); PW.tool_sync(); back = state(); ub = same(before, back)
            row["effects"][what] = dict(result=sorted(r), msg=C.msg, pins_before=before["pins"], pins_undo=back["pins"], changed=ch, contacts_after=cons_after, pins_after=after["pins"], undo_exact=ub)
        res["rows"].append(row); rv.log("PIE", KIND, json.dumps({k: row[k] for k in ("autokey", "frame", "where", "keymap", "stored", "hover_now", "entries", "n_remove", "n_end", "pressed", "greyed")}, default=str))
        for k, v in row["effects"].items(): rv.log("   ", k, v["result"], v["msg"][:90], "pins", v["pins_before"], v["pins_after"], v["pins_undo"], "changed", v["changed"], "contacts", v["contacts_after"], "UNDO", v["undo_exact"])
# right-click on empty space
REC.clear(); t = evr.handle(PW, ctx, evr.ev('RIGHTMOUSE', 'PRESS', 5, 5), OPS); res["rmb_empty"] = ([(a, b) for a, b, _ in t], list(REC)); rv.log("RMB empty", res["rmb_empty"])
# right-click during a drag: the drag's modal sees it first
x, y = dot(jA); t = evr.handle(PW, ctx, evr.ev('LEFTMOUSE', 'PRESS', x, y), OPS); op = t[-1][2]; P0 = rv.Pw().copy()
for s in range(1, 6): op.modal(ctx, evr.ev('MOUSEMOVE', 'NOTHING', x + 10 * s, y))
REC.clear(); r = op.modal(ctx, evr.ev('RIGHTMOUSE', 'PRESS', x + 50, y)); R.vl.update()
res["rmb_during_drag"] = dict(modal=sorted(r), menu=list(REC), pose_back_mm=round(float(np.linalg.norm(rv.Pw() - P0, axis=1).max() * 1e3), 3)); rv.log("RMB during drag", res["rmb_during_drag"])
# pie drawn with no stored joint / a joint name that is gone
C.pie_joint = None; res["draw_none"] = [e for e in draw_pie() if e[0] == "label"]; C.pie_joint = "no such joint"; res["draw_bad"] = [e for e in draw_pie() if e[0] == "label"]
rv.log("draw none/bad", res["draw_none"], res["draw_bad"])
rv.dumpj("pie_%s.json" % KIND, res)
