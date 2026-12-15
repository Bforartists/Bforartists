# SPDX-License-Identifier: GPL-2.0-or-later
"""T9 (#7324 fix round): the default shape of a made part. (1) finder use "none": a ray on the mesh gives no search, the part's own shape at the cursor, scaled to the thickness there;
(2) the finder finds nothing (a part whose limits cannot fit the mesh): the same, never the whole body's shape; sizes against the part's own length. Headless."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, contract as C
from mathutils import Vector
res = dict(checks=[])


def check(name, ok, **kw):
    res["checks"].append(dict(name=name, ok=bool(ok), **kw))
    print("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:400])


bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "two_meshes.blend"))
body = bpy.data.objects["BIPED Light"]
R = json.load(open(os.path.join(W, "blend", "ref_light.json")))
J = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
defn = drop.read_definition_from_file(os.path.join(W, "library", "live", "hand_arm.blend"), "Hand arm")
vid = defn["contract"]["variants"][0]["id"]
rest = defn["contract"]["variants"][0].get("rest")
check("the made part carries its own rest shape in the contract", rest is not None and len(rest) == 4, rest=rest)
part_len = sum((Vector(b) - Vector(a)).length for a, b in zip(rest, rest[1:]))
dg = bpy.context.evaluated_depsgraph_get()
aim = (J["elbow"] + J["wrist"]) / 2
o = Vector((aim.x, aim.y - 3.0, aim.z))
d = Vector((0, 1, 0))
for tag, use in (("none", "none"), ("limb", "limb")):
    dd = json.loads(json.dumps({k: v for k, v in defn.items() if k not in ("contract",)}, default=str)) if False else dict(defn)
    c = json.loads(json.dumps(defn["contract"]))
    c["variants"][0]["finder"]["use"] = use
    if use == "none":
        dd = C.definition_from_contract(c, origin="test")
        dd["asset"], dd["path"] = defn["asset"], defn.get("path")
    else:
        dd = defn
    st = drop.make_state(dg, bpy.context.scene, dd, vid, o, d)
    g = st.get("guess") or {}
    t = st.get("tube") or {}
    length = t.get("length")
    if use == "none":
        check("finder none: no search, the part's own default shape at the cursor, needs adjust", st["kind"] == "ok" and g.get("kind") == "default" and st.get("needs_adjust") is True, guess=g.get("kind"), length_m=round(length or 0, 3), part_len_m=round(part_len, 3))
        check("finder none: the shape is the part's own size scaled by the thickness under the cursor (between 0.25 and 1.5 times)", length is not None and 0.25 * part_len - 1e-6 <= length <= 1.5 * part_len + 1e-6, ratio=round((length or 0) / part_len, 3))
    else:
        check("finder limb: the clean arm is still found on the mesh (unchanged)", st["kind"] == "ok" and g.get("kind") == "mesh", guess=g.get("kind"))
# a ray that hits the mesh where the limb finder gives nothing (the chest): the made part must not lay itself across the body
o2 = Vector((0.0, -3.0, 1.2)) + (body.matrix_world.translation - Vector((0, 0, 0)))
st = drop.make_state(dg, bpy.context.scene, defn, vid, o2, d)
t = st.get("tube") or {}
g = st.get("guess") or {}
check("a made part dropped where the finder fails keeps its own size (no joints laid across the body)", st["kind"] in ("ok", "doubtful") and ((t.get("length") or 0) <= 1.5 * part_len + 1e-6), guess=g.get("kind"), state=st["kind"], length_m=round(t.get("length") or 0, 3), part_len_m=round(part_len, 3))
res["all_ok"] = all(x["ok"] for x in res["checks"])
write_json("t9_default_shape.json", res)
print("T9 all_ok", res["all_ok"])
