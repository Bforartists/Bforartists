"""REVIEW v6.3 item 4.5: which colour does every marker get (live / recorded) and the contact label, for each contact form, through the real draw callback (recorded primitives).  -- <out> <kind>"""
import sys, os, json, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, draw34h
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, PW, V60 = G["C"], G["R"], G["S"], G["PW"], G["V60"]
rec, area, clock, ctx = draw34h.install(PW, G); L = lambda *a: print("MRK34", *a, flush=True)
bpy.context.window_manager.puppet_w5.show_overlay = True
names = {tuple(round(c, 3) for c in v): k for k, v in PW.MARK_COLORS.items()}
def tick(n=2):
    for _ in range(n): PW.tool_sync()
def look(label, jn):
    """draw once; which marker colours were filled / stroked near the joint; the contact label texts"""
    rec.clear(); C.hover = None; clock.t += 1; PW._draw_overlay(); j = S.idx[jn]
    x, y = PW.view3d_utils.location_3d_to_region_2d(None, None, C.joint_positions()[j]); got = []; texts = []
    for it in rec.items:
        if it[0] in ("fill", "lines"):
            col = tuple(round(c, 3) for c in it[2]); pts = it[1]; cx = np.mean([p[0] for p in pts]); cy = np.mean([p[1] for p in pts])
            if col in names and abs(cx - x) < 40 and abs(cy - y) < 40: got.append(names[col])
        elif it[0] == "text" and abs(it[2][0] - x) < 120 and abs(it[2][1] - y) < 60 and not it[1].startswith(("PIN", "LOCK")): texts.append(it[1])
    r = dict(label=label, frame=bpy.context.scene.frame_current, joint=jn.split(":")[-1], marker_colours=sorted(set(got)), texts_near=texts, pins=json.loads(json.dumps(C.pins.get(jn, {}), default=lambda o: "ndarray")) if C.pins.get(jn) else None, contacts=[(c["kind"], c["a"], c["b"], c["e"], PW.contact_numbers(c)) for c in C.contacts.read() if c["jn"] == jn])
    L(json.dumps(r, default=str)); RES.append(r); return r
RES = []
loc = [c for c in C.contacts.read() if c["kind"] == "loc"]; c0 = loc[0]; jn = c0["jn"]; a, e, b = c0["a"], c0["e"], c0["b"]
rv.autokey(False); rv.enter(); tick()
if os.environ.get('MRK_PRIME'): C.hover = S.names[3]; clock.t += 1; PW._draw_overlay(); C.hover = None   # old code: the first draw raises KeyError until a joint has been hovered once
rv.at(a + 2); tick(); look("inside the loc contact (recorded: red)", jn)
rv.at(e + 4); tick(); look("outside the contact, no pin (a faint label only)", jn)
C.toggle(jn, "PIN_LOC"); rv.at(e + 4); tick(); look("outside, timeless pin (live: orange); the contact is elsewhere", jn)
rv.at(a + 2); tick(); look("inside again, with the timeless pin of frame e+4 still there", jn)
C.toggle(jn, "PIN_LOC") if False else None
C.toggle(jn, "CLEAR_JOINT"); rv.at(e + 4); tick()
C.toggle(jn, "PIN_ROT"); look("timeless rotation pin (live: blue)", jn); C.toggle(jn, "CLEAR_JOINT")
C.toggle(jn, "LOCK_JOINT"); look("timeless lock joint (live: green)", jn); C.toggle(jn, "CLEAR_JOINT")
# contacts of every form: Auto key on: lock keyed (recorded), rotation contact, ended, one-frame
rv.autokey(True); rv.at(e + 6); tick(); C.toggle(jn, "LOCK_JOINT"); tick(); look("lock joint keyed with Auto key, same frame (recorded: dark green)", jn)
rv.at(e + 10); tick(); look("lock keyed earlier, open-ended, later frame", jn)
rv.autokey(False); rv.at(e + 12); C.pie_do(jn, "KEY_CONTACT_ROT"); tick(); look("rotation contact keyed (recorded: purple)", jn)
rv.at(e + 14); C.pie_do(jn, "END_CONTACT"); tick(); look("rotation contact ended on this frame", jn)
rv.at(e + 15); tick(); look("the frame after the end", jn)
# label forms: open ('12-'), ended ('12-30'), one frame ('5-5') and the sidebar text
V60.key_prop(C, jn, "loc", 40, True); V60.key_prop(C, jn, "loc", 41, False); C.contacts._cl_key = None
lab = [(c["kind"], c["a"], c["b"], c["e"], PW.contact_numbers(c), V60.range_text(c)) for c in C.contacts.read() if c["jn"] == jn]
L("LABELS", json.dumps(lab)); json.dump(dict(look=RES, labels=lab), open(os.path.join(OUT, "marks34_%s.json" % KIND), "w"), indent=1, default=str)
