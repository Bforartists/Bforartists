"""REVIEW v6.3 item 3: every pie entry (and P / O) through the REAL operators, Auto key on / off: what changes (rows by channel kind), status line, one undo step each.
-- <out> <kind steps|tentacle> <autokey 0|1> """
import sys, os, json, re, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, AK = A[0], A[1], bool(int(A[2]))
G = rv.init(KIND, OUT); C, R, S, PW, V60 = G["C"], G["R"], G["S"], G["PW"], G["V60"]
res = dict(kind=KIND, autokey=AK, steps=[]); L = lambda *a: print("OPS34", *a, flush=True)
def cl(): return sorted((c["jn"].split(":")[-1], c["kind"], c["a"], c["b"], c["e"]) for c in C.contacts.read() if c["kind"] in ("loc", "rot"))
def kinds(rows):
    out = {}
    for r in rows:
        k = ("contact-prop" if ('["contact' in r[1] or '["lock_' in r[1]) else "pose-channel") + ":" + r[0]; out.setdefault(k, set()).add(r[3])
    return {k: sorted(v) for k, v in out.items()}
def sigs(): return rv.adump()
snaps = []   # (label, dump) before each action
def do(label, op, **kw):
    d0 = sigs(); n0 = cl(); C.msg = ""
    r = op('EXEC_DEFAULT', True, **kw); R.rebind(); d1 = sigs()
    rows = rv.adiff(d0, d1); st = dict(label=label, frame=bpy.context.scene.frame_current, ret=list(r), msg=C.msg, contacts_before=n0, contacts_after=cl(), rows=len(rows), kinds=kinds(rows))
    res["steps"].append(st); snaps.append((label, d0, d1)); L(json.dumps(st, default=str)[:900]); return st
loc = [c for c in C.contacts.read() if c["kind"] == "loc"]; c0 = loc[0]; jn = c0["jn"]; a, e, b = c0["a"], c0["e"], c0["b"]; L("test contact", jn, a, b, e)
rv.autokey(AK); rv.enter(); PW.tool_sync(); bpy.ops.ed.undo_push(message="start")
pie = lambda f, what: (rv.at(f), do("%s@%d" % (what, f), bpy.ops.puppet.pie_action, what=what, joint=jn))[1]
tg = lambda f, what: (rv.at(f), do("TOGGLE %s@%d" % (what, f), bpy.ops.puppet.toggle, what=what, joint=jn))[1]
# sequence
pie(e + 6, "KEY_CONTACT_LOC")
pie(e + 6, "KEY_CONTACT_LOC")              # again: refused
pie(e + 10, "END_CONTACT")
pie(a + 3, "END_CONTACT")                  # inside the first contact
pie(a, "END_CONTACT")                      # first frame: refused
pie(a + 1, "KEY_CONTACT_ROT")
pie(a + 1, "REMOVE_CONTACT")
tg(e + 14, "PIN_LOC"); tg(e + 14, "PIN_LOC"); tg(a, "PIN_LOC") ; tg(a + 2, "PIN_ROT")
pie(a + 2, "REMOVE_JOINT_CONTACTS")
pie(a + 2, "REMOVE_ALL_CONTACTS")
pie(a + 2, "REMOVE_ALL_CONTACTS")
res["final_contacts"] = cl()
# undo: one step per action? go back through the actions that changed something; after each undo the animator's dump must equal the 'before' dump of that action
bad = []; changed_steps = [s for s, sn in zip(res["steps"], snaps) if sn[1] != sn[2]]
undo_log = []
for (label, d0, d1) in reversed(snaps):
    
    try:
        with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]): bpy.ops.ed.undo()
    except Exception as e_:
        undo_log.append((label, 'UNDO POLL FAILED (no step left)')); bad.append(label); continue
    R.rebind(); now = sigs(); same_before = (now == d0); undo_log.append((label, same_before))
    if not same_before: bad.append(label)
res["undo"] = dict(n_changing_actions=len(changed_steps), each_undo_restores_previous=not bad, bad=bad, log=undo_log)
L("UNDO", json.dumps(res["undo"], default=str))
rv.dumpj("ops34_%s_%d.json" % (KIND, int(AK)), res); L("DONE")
