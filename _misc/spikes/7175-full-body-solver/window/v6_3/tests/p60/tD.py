"""v6.0 item 6 (pin matrix), item 7 (locks), item 2 (markers): tentacle, method HOLDER_LONG. Usage: -- <out>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p60"))
import h60, json, numpy as np, bpy
import puppet_v60 as V60
from h60 import G, at
G.update(h60.init("tube", sys.argv[sys.argv.index("--")+1])); C, R, E, V57 = G["C"], G["R"], G["E"], G["V57"]; V60.set_force("HOLDER_LONG"); sc = h60.sc(); sc.frame_end = 60; h60.autokey(True); TIP = "t12.tip"; RES = {}
for f in (1, 60): at(f); h60.key_all(f)
def reset():
    for c in E.read():
        if c["jn"] == TIP: V60.delete_contact(C, c)
    for fc, ow in list(V57.all_fcurves(R.ob)):
        if "contact" in fc.data_path or "lock_" in fc.data_path: ow.remove(fc)
def rng(kind="loc"): return [(c["a"], c["b"]) for c in E.read() if c["jn"] == TIP and c["kind"] == kind]
def setup(a=34, b=42):
    reset(); at(a); C.toggle(TIP, "PIN_LOC"); at(b); C.toggle(TIP, "PIN_LOC"); return rng()
def pose(f): at(f); h60.drag("t07", (0.0, 0.01, 0.0))
base = setup(); RES["initial"] = base; mat = {}
for name, f in (("before(30)", 30), ("first(34)", 34), ("middle(38)", 38), ("last held frame(41)", 41), ("off frame(42)", 42), ("after(45)", 45)):
    setup(); at(f); txt = C.toggle(TIP, "PIN_LOC"); r1 = rng(); pose(f); r2 = rng()
    mat[name] = dict(text=txt, after_press=r1, after_a_pose=r2, stays=(r1 == r2))
RES["pin_matrix_contact_34_42"] = mat
# the user's case: at 42 switch off, then pose: it must stay off
setup(34, 42); at(42); C.toggle(TIP, "PIN_LOC"); r1 = rng(); pose(42); RES["case_42_toggle_then_pose"] = (r1, rng())
# two contacts in a row on one joint
reset(); at(34); C.toggle(TIP, "PIN_LOC"); at(40); C.toggle(TIP, "PIN_LOC"); at(41); C.toggle(TIP, "PIN_LOC"); at(48); C.toggle(TIP, "PIN_LOC"); pose(44); RES["two_in_a_row"] = rng()
cs = E.read(); RES["two_in_a_row_methods"] = [E.methods.get(c.key()) for c in cs]
# item 7 locks over time
reset(); cnt0 = h60.counts(); at(20); C.toggle(TIP, "LOCK_STOP"); at(30); C.toggle(TIP, "LOCK_STOP")
RES["lock_stop_ranges"] = rng("stop"); ps = {}
for f in (10, 25, 35): at(f); C.pins = {}; C.contact_pinned = set(); V60.apply_frame(C, f); ps[f] = bool(C.pins.get(TIP, {}).get("stop"))
RES["lock_stop_active_at"] = ps; RES["lock_writes_nothing_generated_keys"] = h60.counts()["generated"] - cnt0["generated"]
at(20); C.toggle("t07", "LOCK_JOINT"); at(30); C.toggle("t07", "LOCK_JOINT"); RES["lock_joint_ranges"] = {k: [(c["a"], c["b"]) for c in E.read() if c["jn"] == "t07" and c["kind"] == k] for k in ("stop", "lrot")}
h60.dump("tD.json", RES); print("TD DONE", json.dumps(RES)[:3000])
