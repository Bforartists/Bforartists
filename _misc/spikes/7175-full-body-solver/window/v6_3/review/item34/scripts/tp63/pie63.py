"""V6.3 item 3: the contact pie entries and the three suspected reasons why switching a contact OFF felt hard. bforartists -b biped_steps.blend --python pie63.py -- <out>"""
import sys, os, json, types
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/scripts/tp61"))
import numpy as np, bpy
import rv, ev61
OUT = sys.argv[sys.argv.index("--") + 1]; G = rv.init("steps", OUT); C, R, S, PW, V60 = G["C"], G["R"], G["S"], G["PW"], G["V60"]
res = {}; log = lambda *a: print("PIE63", *a, flush=True)
def cl(): return sorted((c["jn"].split(":")[-1], c["kind"], c["a"], c["b"], c["e"]) for c in C.contacts.read() if c["kind"] in ("loc", "rot"))
def jpos(jn, f): rv.at(f); R.rebind(); return np.array(R.joint_world()[0][S.idx[jn]]).copy() * 1e3
log("contacts at start", cl())
loc = [c for c in C.contacts.read() if c["kind"] == "loc"]; c0 = loc[0]; jn = c0["jn"]; a, e = c0["a"], c0["e"]; log("test contact", jn, a, c0["b"], e)
snap = C.snap_all()
def reset(): C.restore_all(snap); C.dirty = True; rv.at(a); R.rebind(); C.contacts._cl_key = None  # (keys are not restored: the tests are ordered so that the destructive ones come last)
if os.environ.get("P63_R2"):   # reason 2 on a clean file: P on the first frame of a contact, Auto key on
    reset(); rv.autokey(True); rv.at(a); n0 = cl(); msg = C.toggle(jn, "PIN_LOC"); n1 = cl()
    log("reason2_clean", json.dumps(dict(message=msg, before=n0, after=n1, whole_contact_removed=not any(c[0] == "LeftFoot" for c in n1)))); sys.exit(0)
# (1) Auto key OFF: P on a joint inside its contact
reset(); rv.autokey(False); rv.at(a + 3); n0 = cl(); msg = C.toggle(jn, "PIN_LOC"); n1 = cl()
res["reason1_autokey_off"] = dict(message=msg, contacts_before=len(n0), contacts_after=len(n1), changed=n0 != n1)
# the pie draws: which entries are enabled / greyed with a reason, at three frames
reset(); C.pie_joint = jn; rows = []
class FL:
    def __init__(self, log, enabled=True): self.log = log; self.enabled = enabled; self.scale_y = 1.0
    def menu_pie(self): return FL(self.log)
    def box(self): return FL(self.log)
    def column(self, align=False): return FL(self.log)
    def row(self, align=False): return FL(self.log)
    def separator(self): pass
    def label(self, text="", icon='NONE'): pass
    def operator(self, idname, text="", icon='NONE', depress=False, emboss=True): o = types.SimpleNamespace(what=None, joint=None); self.log.append((text, self.enabled, o)); return o
for f in (a - 3, a, a + 3, e + 3):
    rv.at(f); lg = []; PW.PUPPET_MT_pie.draw(types.SimpleNamespace(layout=FL(lg)), bpy.context)
    rows.append(dict(frame=f, entries=[(t, "on" if en else "GREY") for t, en, _ in lg if o_ if False] if False else [(t, "on" if en else "GREY") for t, en, o in lg]))
res["pie_draw"] = rows
# (3) the off frame is already free: End contact at a + 4
reset(); rv.autokey(False); f = a + 4; before = [jpos(jn, k) for k in (f - 1, f, f + 1)]; rv.at(f); msg = C.pie_do(jn, "END_CONTACT"); after = [jpos(jn, k) for k in (f - 1, f, f + 1)]
res["reason3_off_frame"] = dict(message=msg, contacts=cl(), move_mm_f_minus1_to_f_before=float(np.linalg.norm(before[1] - before[0])), move_mm_f_minus1_to_f_after=float(np.linalg.norm(after[1] - after[0])), move_mm_f_to_f_plus1_after=float(np.linalg.norm(after[2] - after[1])),
                                  note="the held frames are a .. f-1 when the off key is on f: f itself is free (the foot leaves on the pressed frame)")
# new entries
reset(); rv.autokey(False); rv.at(e + 6); n0 = cl(); m1 = C.pie_do(jn, "KEY_CONTACT_LOC"); n1 = cl(); m1b = C.pie_do(jn, "KEY_CONTACT_LOC")
rv.at(e + 3); m2 = C.pie_do(jn, "END_CONTACT") if False else None
res["key_contact_autokey_off"] = dict(frame=e + 6, message=m1, again=m1b, before=n0, after=n1)
rv.at(a + 2); m3 = C.pie_do(jn, "REMOVE_CONTACT"); res["remove_contact"] = dict(message=m3, after=cl())
# (2) Auto key ON, P on the contact's first frame
reset(); rv.autokey(True); rv.at(a); n0 = cl(); msg = C.toggle(jn, "PIN_LOC"); n1 = cl()
res["reason2_first_frame"] = dict(message=msg, contacts_before=n0, contacts_after=n1, whole_contact_removed=len(n1) < len(n0))
reset(); rv.at(a + 2); m4 = C.pie_do(jn, "REMOVE_JOINT_CONTACTS"); res["remove_joint"] = dict(message=m4, after=cl())
reset(); m5 = C.pie_do(jn, "REMOVE_ALL_CONTACTS"); res["remove_all"] = dict(message=m5, after=cl())
m6 = C.pie_do(jn, "REMOVE_ALL_CONTACTS"); res["remove_all_again"] = dict(message=m6)
json.dump(res, open(os.path.join(OUT, "pie63.json"), "w"), indent=1, default=str); log("DONE"); [log(k, json.dumps(v, default=str)[:700]) for k, v in res.items()]
