"""Negative control for the unchanged-proof: the hash must DIFFER after a one-channel change, a custom property change, a constraint influence change and a hide flag change, and be equal again after restoring."""
import bpy, sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload, measure_frozen as M
key = rigload.args()[0]
rigload.open_rig(key); rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
h0, _ = M.state_hash(rig); out = dict(rig=key, base=h0[:12], tests={})
pb = rig.pose.bones[0]
def test(name, do, undo):
    do(); h1, parts = M.state_hash(rig); undo(); h2, _ = M.state_hash(rig)
    out["tests"][name] = dict(differs_after_change=h1 != h0, equal_after_restore=h2 == h0)
l0 = tuple(pb.location)
test("pose location 1e-6", lambda: setattr(pb, "location", (l0[0] + 1e-6, l0[1], l0[2])), lambda: setattr(pb, "location", l0))
e0 = tuple(pb.rotation_euler)
test("pose rotation_euler 1e-6", lambda: setattr(pb, "rotation_euler", (e0[0] + 1e-6, e0[1], e0[2])), lambda: setattr(pb, "rotation_euler", e0))
prop = next(((p, k) for p in rig.pose.bones for k in p.keys() if isinstance(p[k], (int, float)) and not isinstance(p[k], bool)), None)
if prop:
    p, k = prop; v = p[k]
    test("custom prop on pose bone", lambda: p.__setitem__(k, v + 0.5), lambda: p.__setitem__(k, v))
con = next(((p, c) for p in rig.pose.bones for c in p.constraints), None)
if con:
    p, c = con; v = c.influence
    test("constraint influence", lambda: setattr(c, "influence", 0.5 if v != 0.5 else 0.25), lambda: setattr(c, "influence", v))
ob = next((o for o in bpy.data.objects if o.type == 'MESH'), None)
if ob:
    v = ob.hide_viewport
    test("mesh hide_viewport", lambda: setattr(ob, "hide_viewport", not v), lambda: setattr(ob, "hide_viewport", v))
v = rig.get("_x_probe")
test("object custom prop added", lambda: rig.__setitem__("_x_probe", 1), lambda: rig.__delitem__("_x_probe"))
json.dump(out, open("D:/bfa_spikes_work/7171-measure/results/hash_test_%s.json" % key, "w"), indent=1)
print("HASHTEST", json.dumps(out["tests"]))
