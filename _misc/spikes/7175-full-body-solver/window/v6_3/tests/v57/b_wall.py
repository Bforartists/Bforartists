"""v5.7 B: wall contact: a hand pinned over 10-20 (switched on at frame 10, off at frame 21, Auto key on) while the chest is keyed moving. bforartists -b <rig> --python b_wall.py -- <code> <kind> <out> <tag>"""
import sys, os, json, math, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/v57"))
import numpy as np, bpy
import v57h as H
from r5 import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, TAG = A[1], A[2], A[3]
H.init(KIND, OUT, register=True); C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
PW.puppet_tool_now = lambda: True; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
SC = lambda: bpy.context.scene; out = dict(kind=KIND, cases={})
def case(n, d): out["cases"][n] = d; print(TAG, n, json.dumps(r5.r2(d, 2), default=str), flush=True)
def at(f): SC().frame_set(f); R.rebind(); R.vl.update()
def keyctrl(c, f):
    for dp in ("location", "rotation_quaternion", "rotation_euler"): R.pb[c].keyframe_insert(data_path=dp, frame=f)
def setup():
    r5.reset("fk"); C.pins = {}; C.tracks = {}; SC().tool_settings.use_keyframe_insert_auto = True; at(1); c = CT["chest"]; keyctrl(c, 1); at(30); r5.rot(c, R.up, 40); keyctrl(c, 30); at(1)
    at(10); C.toggle(J["hand_R"], "PIN_LOC"); plant = np.array(C.tracks[J["hand_R"]][0]["loc"]); at(21); C.toggle(J["hand_R"], "PIN_LOC"); at(1)
    return plant
def slide(plant, fr):
    s = {}
    for f in fr: at(f); s[f] = float(np.linalg.norm(r5.rigP_world()[S.idx[J["hand_R"]]] - R.to_world(plant)) * 1e3)
    return s
plant = setup(); rg = [(r["a"], r["b"]) for r in C.tracks[J["hand_R"]]]
s0 = slide(plant, range(1, 31)); case("ranges after on at 10, off at 21", dict(ranges=rg, prop_keys=V57.keys_of(R.ob, J["hand_R"]), slide_before_max_10_20=max(s0[f] for f in range(10, 21)), slide_before_by_frame={f: round(s0[f], 1) for f in (10, 15, 20, 21, 25)}))
for method in ("BAKE", "HOLDERS", "AUTO"):
    plant = setup(); t0 = time.perf_counter(); res = V57.hold_pins(C, method, None, None, 1); ms = (time.perf_counter() - t0) * 1e3
    s = slide(plant, range(1, 31)); used = sorted(set(m for m, _ in res["per_joint"].values()))
    if used == ["none"]: case(method, dict(not_possible=[m for _, m in res["per_joint"].values()])); continue
    case(method, dict(used=used, ms=ms, frames=(len(res["bake"]["frames"]) if res["bake"] else None), slide_10_20_max=max(s[f] for f in range(10, 21)), slide_outside_range_max=max(s[f] for f in list(range(1, 10)) + list(range(21, 31)) if True) - 0 if False else None,
                      hand_frame_to_frame_at_end_mm=abs(s[21] - s[20]), message=[m for _, m in res["per_joint"].values()]))
    V57.remove_baked(C); V57.remove_holders(C)
r5.dumpj("b_wall_%s.json" % KIND, out)
