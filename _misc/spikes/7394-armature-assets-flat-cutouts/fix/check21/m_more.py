# SPDX-License-Identifier: GPL-2.0-or-later
"""The rest: register twice, 4096 px, 60 pieces, the subdivided copy of a one-piece limb, adjusting a built flat limb again, Save Armature Asset, Grease Pencil."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
import gen
out = {}
def names(): return sorted(n for n in dir(bpy.types) if "bfa_rig" in n.lower() or n.startswith("BFA_RIG")), sorted(n for n in dir(bpy.types.WindowManager) if n.startswith("bfa_rig"))
on = names(); bfa_rigging.unregister(); off = names()
for i in range(2): bfa_rigging.register(); a = names(); bfa_rigging.unregister(); b = names(); say("register", i, "same on", a == on, "same off", b == off, len(on[0]), len(off[0]), off)
bfa_rigging.register()

def timing(tag, T):
    first, rest = [], []
    for r in range(3):
        fresh()
        J = [Vector(p) for p in T["joints"]["arm.L"].values()]
        for i in range(40):
            p = J[i % 3].lerp(J[i % 3 + 1], .2 + .06 * (i % 10)); t = time.perf_counter(); state("arm", *ray(p, T)); (first if i == 0 else rest).append((time.perf_counter() - t) * 1000)
    out[tag] = dict(first=round(float(np.median(first))), median=round(float(np.median(rest)), 2), max=round(max(rest), 1)); say("time", tag, out[tag])
for n in (512, 1024, 2048):
    p = os.path.join(W, "blend", "perf", "px_%d" % n); open_file(p + ".blend"); T = json.load(open(p + ".json")); T.setdefault("normal", [0, -1, 0]); T.setdefault("size", 1.8); timing("px_%d" % n, T)
# the 2048 file with every picture doubled
for im in bpy.data.images:
    if im.size[0]: im.scale(im.size[0] * 2, im.size[1] * 2)
say("sizes", {tuple(i.size) for i in bpy.data.images}); timing("px_4096", T)
T = open_case("face")
import random
R = random.Random(4); src = [o for o in bpy.context.scene.objects if o.name.startswith("Button")]
while len([o for o in bpy.context.scene.objects if o.type == 'MESH']) < 60:
    s = R.choice(src or [o for o in bpy.context.scene.objects if o.type == 'MESH' and "Eye" in o.name]); o = s.copy(); o.data = s.data.copy(); bpy.context.scene.collection.objects.link(o); o.location = (R.uniform(-.15, .15), -.03 - .001 * R.random(), R.uniform(.9, 1.3))
bpy.context.view_layer.update(); timing("60_pieces", T); st = state("arm", *ray((Vector(T["joints"]["arm.L"]["elbow"]) + Vector(T["joints"]["arm.L"]["wrist"])) / 2, T)); say("60 pieces: arm", st["kind"], st.get("flat") is not None, st.get("flat_refused"))

# subdivided copy
def meshinfo(): return {o.name: (o.data.name, o.data.users, o.data.use_fake_user, len(o.data.vertices)) for o in bpy.context.scene.objects if o.type == 'MESH'}
for path, case in ((os.path.join(W, "blend", "simple", "flat_image_onepiece"), "onepiece"), (os.path.join(HERE, "blend", "two_piece"), "two_piece")):
    open_file(path + ".blend"); T = json.load(open(path + ".json")); T.setdefault("normal", [0, -1, 0]); T.setdefault("size", 1.8)
    a = meshinfo(); m0 = {m.name for m in bpy.data.meshes}; p0 = points(); J = list(T["joints"]["arm.L"].values())
    st = state("arm", *ray(Vector(J[0]).lerp(Vector(J[1]), .6), T)); say(case, st["kind"], st.get("flat_refused"))
    rep, rig = build(st, "arm", True, T, "arm.L"); b = meshinfo()
    ch = {n: (a[n], b[n]) for n in a if a[n] != b[n]}; say(case, "changed", ch, "new meshes", {m.name: (m.users, m.use_fake_user) for m in bpy.data.meshes if m.name not in m0}, "originals", {v[0][0]: (bpy.data.meshes[v[0][0]].users, bpy.data.meshes[v[0][0]].use_fake_user, len(bpy.data.meshes[v[0][0]].vertices)) for v in ch.values()})
    # bend: does the picture tear or fold
    set_ik(rig, 0.0); fk = [n for n in rep["bones"] if "fk_forearm" in n][0]; pb = rig.pose.bones[fk]; h = rig.matrix_world @ pb.head; Mx = Matrix.Translation(h) @ Matrix.Rotation(1.2, 4, Vector(T["normal"])) @ Matrix.Translation(-h); pb.matrix = rig.matrix_world.inverted() @ Mx @ rig.matrix_world @ pb.matrix; bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); nrm = Vector(T["normal"]); neg = tot = 0.0; worst = 0
    for n in ch:
        o = bpy.data.objects[n]; ev = o.evaluated_get(dg); me = ev.to_mesh()
        for q in me.polygons:
            vs = [ev.matrix_world @ me.vertices[i].co for i in q.vertices]; r = [o.matrix_world @ o.data.vertices[i].co for i in q.vertices]
            ar = lambda P: sum(((P[i] - P[0]).cross(P[i + 1] - P[0])).dot(nrm) for i in range(1, len(P) - 1)) / 2
            x, y = ar(r), ar(vs); tot += abs(x)
            if x * y < 0: neg += abs(y)
    say(case, "folded area share at 69 degrees", round(neg / max(tot, 1e-9), 4))
    pb.matrix_basis = Matrix(); drop.remove_last_built(); c = meshinfo(); say(case, "after Remove same", c == a, "left meshes", {m.name for m in bpy.data.meshes} - m0, "moved mm", round(far(p0, points()) * 1000, 4), {n: (a[n], c[n]) for n in a if a[n] != c[n]})

# adjust again
T = open_case("lanky" if "code_patched" in ADDON else "tpose"); J = list(T["joints"]["arm.L"].values()); st = state("arm", *ray((Vector(J[1]) + Vector(J[2])) / 2, T)); rep, rig = build(st, "arm", True, T, "arm.L"); p0, q0 = points(), parents()
for mode in ("OBJECT", "POSE", "EDIT"):
    try:
        bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode=mode); A.begin_rig(bpy.context, rig); nm = list(A.ADJ["parts"][0]["pos"]); say("adjust again", mode, nm, "flat model", FU.model() is not None)
        A.ADJ["parts"][0]["pos"][nm[1]] = A.ADJ["parts"][0]["pos"][nm[1]] + Vector((.03, 0, .01))
        for f in ("dirty", "touched"):
            if f in A.ADJ["parts"][0]: A.ADJ["parts"][0][f] = True
        A.ADJ["parts"][0].setdefault("moved", set())
        A.apply_session(bpy.context); r2 = A.ADJ.get("last_report"); say("applied", mode, {k: (r2 or {}).get(k) for k in ("armature",)})
    except Exception: traceback.print_exc()
    finally:
        if A.active(): A.end_session(bpy.context)
        if bpy.context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; q = parents(); say("pieces after", mode, "moved mm", round(far(p0, points()) * 1000, 3), {n: q[n][:3] for n in T["own"]["arm.L"]}, "same parents", all(q[n][:3] == q0[n][:3] for n in q0))
    b = next((b for b in rig.data.bones if "fk_forearm" in b.name), None); say("elbow bone", [round(x, 3) for x in rig.matrix_world @ b.head_local] if b else None)
    set_ik(rig, 0.0); pb = rig.pose.bones[b.name]; pb.rotation_mode = 'XYZ'; r0 = points(); pb.rotation_euler = (.5, 0, 0); bpy.context.view_layer.update(); now = points(); say("posed after", mode, {n: round(float(np.linalg.norm(now[n] - r0[n], axis=1).max()) * 1000) for n in T["own"]["arm.L"]}); pb.rotation_euler = (0, 0, 0); set_ik(rig, 1.0)

for gp in ("flat_gp", "flat_gp_onearm"):
    p = os.path.join(W, "blend", "gp", gp); open_file(p + ".blend"); T = json.load(open(p + ".json")); J = T["joints"]["arm.L"]; a = Vector(J["shoulder"]).lerp(Vector(J["elbow"]), .5); st = state("arm", a + Vector((0, -20, 0)), Vector((0, 1, 0))); say(gp, st["kind"], st.get("flat_refused") or st.get("reason"))
dump("more.json", out)
