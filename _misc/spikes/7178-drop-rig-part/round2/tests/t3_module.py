"""T3: the drop module headless (no GPU, no window): variants, flip, preview data for a tube / socket / doubtful case, session cleanup on
finish, cancel and exception, build through the operator and one undo step, nothing built when there is no limb, asset not in the scene.
  bforartists -b -Y --factory-startup blend/torso_socket.blend --python t3_module.py"""
import sys, os, types, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rig_drop as drop
import tube
import bfa_rig_ops as ops
from headless_views import MatView
import view_extra

checks = {}
info = {}


def check(name, ok, extra=None):
    checks[name] = bool(ok)
    if extra is not None:
        info[name] = extra
    print("T3 %-62s %s %s" % (name, "ok" if ok else "FAIL", "" if extra is None else str(extra)[:160]))


drop.register()
ctx = bpy.context
wm = ctx.window_manager
dg = ctx.evaluated_depsgraph_get()
scene_objs0 = sorted(o.name for o in ctx.scene.objects)
N_BONES0 = len(bpy.data.objects['Arm'].data.bones)
all_objs0 = sorted(o.name for o in bpy.data.objects)

# ---- the asset: local object, never in the scene
with bpy.data.libraries.load(os.path.join(ROOT, "assets", "rig_parts.blend"), link=False, assets_only=True) as (src, dst):
    dst.objects = list(src.objects)
part = bpy.data.objects["Part Arm"]
check("asset object loaded and not linked to any scene/collection", len(part.users_collection) == 0 and "Part Arm" not in [o.name for o in ctx.scene.objects], len(part.users_collection))
defn, nm = drop.resolve_definition(ctx, "LOCAL", "", "Part Arm")
check("local asset resolves, 3 variants, recipes travel with the asset", drop.variant_ids(defn) == ["arm", "chain2", "chain3"] and set(defn["recipes"]) == {"arm", "chain2", "chain3"}, drop.variant_ids(defn))
defn_f = drop.read_definition_from_file(os.path.join(ROOT, "assets", "rig_parts.blend"), "Part Arm")
check("file asset resolves without leaving an object or armature behind", sorted(o.name for o in bpy.data.objects) == sorted(all_objs0 + ["Part Arm"]) and defn_f["default"] == "arm",
      [a.name for a in bpy.data.armatures])
d3 = None
try:
    d3, _n = drop.resolve_definition(ctx, "CUSTOM", "Rig Parts", "rig_parts.blend/Part Arm")
except Exception as ex:
    d3 = str(ex)
check("custom-library route fails cleanly with no library registered", isinstance(d3, str), d3)

# ---- modal logic through stubs: wheel cycles variants, F flips
class Ev:
    def __init__(self, type, value='PRESS', x=0, y=0):
        self.type, self.value, self.mouse_x, self.mouse_y = type, value, x, y
        self.is_repeat = False


class FakeWindow:
    def __init__(self): self.cursor = None; self.sets = 0; self.restores = 0
    def cursor_modal_set(self, c): self.cursor = c; self.sets += 1
    def cursor_modal_restore(self): self.cursor = None; self.restores += 1


ns = types.SimpleNamespace(defn=defn, state={"kind": "outside", "sockets": []}, sockets=[], release_mode=True, dirty=False, last_cost=0.0, last_end=0.0, last_xy=None)
ns.session = drop.DropSession()
ns.search = types.MethodType(drop.BFA_RIG_OT_drop_part.search, ns)
ns.set_status = lambda c: None
ns.update = types.MethodType(drop.BFA_RIG_OT_drop_part.update, ns)
ns.cancel_drop = types.MethodType(drop.BFA_RIG_OT_drop_part.cancel_drop, ns)
ns.confirm = types.MethodType(drop.BFA_RIG_OT_drop_part.confirm, ns)
ns.report = lambda lvl, msg: info.setdefault("reports", []).append(msg)
modal = types.MethodType(drop.BFA_RIG_OT_drop_part._modal, ns)
wm.bfa_rig_variant = "arm"
seen = []
for _ in range(4):
    modal(ctx, Ev('WHEELUPMOUSE', 'PRESS'))
    seen.append(wm.bfa_rig_variant)
check("wheel up cycles arm > chain2 > chain3 > arm", seen == ["chain2", "chain3", "arm", "chain2"], seen)
modal(ctx, Ev('WHEELDOWNMOUSE', 'PRESS'))
check("wheel down goes back", wm.bfa_rig_variant == "arm", wm.bfa_rig_variant)
wm.bfa_rig_flip_root = False
modal(ctx, Ev('F', 'PRESS'))
a = wm.bfa_rig_flip_root
modal(ctx, Ev('F', 'PRESS'))
check("F flips the root and back", a is True and wm.bfa_rig_flip_root is False)
rep_ev = Ev('F', 'PRESS'); rep_ev.is_repeat = True
modal(ctx, rep_ev)
check("review patch: a key repeat of F does nothing", wm.bfa_rig_flip_root is False)

# ---- preview data: tube case on the light biped (front, ortho), aim at the right forearm
rig = bpy.data.objects["Arm"]
body = bpy.data.objects["BIPED Light"]
refs = json.load(open(os.path.join(ROOT, "blend", "ref_light.json")))
M = rig.matrix_world
# a bare (unbound) copy of the body for the cases without a socket: a mesh an armature already deforms is refused by the module (review patch)
bare = body.copy(); bare.data = body.data.copy(); bare.name = "Bare Copy"
for m_ in [m_ for m_ in bare.modifiers if m_.type == 'ARMATURE']:
    bare.modifiers.remove(m_)
bare.parent = None; bare.vertex_groups.clear(); ctx.scene.collection.objects.link(bare); bare.matrix_world = body.matrix_world.copy(); bare.location.y += 6.0      # 6 m behind the original along the view: same pixels, no coincident surfaces
ctx.view_layer.update(); dg = ctx.evaluated_depsgraph_get()
R = {k: M @ Vector(refs["R"][k]) for k in ("shoulder", "elbow", "wrist", "hand_tip")}
view = MatView("front", M @ Vector((0, 0, 0.9)), False)
aim = (R["elbow"] + R["wrist"]) / 2
o, d = view.ray_at(view.project(aim))
sockets = drop.find_sockets(ctx.scene, "limb_root")
sockets = drop.find_sockets(ctx.scene, defn["plug"])
check("one socket (limb_root on spine_3) found on the stand before anything is built", len(sockets) == 1 and sockets[0]["bone"] == "spine_3", [s["label"] for s in sockets])
t0 = time.perf_counter()
st = drop.make_state(dg, ctx.scene, defn, "arm", o, d, sockets=sockets, target=bare)
info["make_state_ms_tube"] = (time.perf_counter() - t0) * 1000
g = drop.preview_geometry(st, (Vector((1, 0, 0)), Vector((0, 0, 1))))
roles = [p["role"] for p in g["polylines"]]
need = {"centre_line", "ring", "root", "tip", "socket"}
check("tube case: state ok, fields present (centre line, rings, root, tip, joint dots, ghost bones, socket ring)",
      st["kind"] == "ok" and need <= set(roles) and sum(1 for r in roles if r.startswith("joint:")) == 4 and any(r.startswith("bone:") for r in roles) and not g["doubtful"],
      dict(n=len(roles), joints=[r for r in roles if r.startswith("joint:")]))
check("tube case: socket ring is not hot (cursor is on the forearm, far from the socket)", "socket_hot" not in roles and st["socket_index"] is None)
# variants change the ghost
sts = {v: drop.make_state(dg, ctx.scene, defn, v, o, d, sockets=sockets, target=bare) for v in drop.variant_ids(defn)}
bones = {v: len([p for p in drop.preview_geometry(s)["polylines"] if p["role"].startswith("bone:")]) // 2 for v, s in sts.items()}
check("ghost changes with the variant (bones: arm 3, chain2 4, chain3 5)", bones == {"arm": 3, "chain2": 4, "chain3": 5}, bones)
seg = [(sts["chain2"]["tube"]["joints"][i + 1][2] - sts["chain2"]["tube"]["joints"][i][2]) for i in range(3)]
check("review patch: chain2 on a straight arm spaces its elbows evenly (3 segments within 25 % of each other)", max(seg) / min(seg) < 1.25, [round(x, 3) for x in seg])
# flip
sf = drop.make_state(dg, ctx.scene, defn, "arm", o, d, flip=True, sockets=sockets, target=bare)
check("flip moves the root to the other end", (sf["tube"]["points"][0] - st["tube"]["points"][0]).length > 0.3, round((sf["tube"]["points"][0] - st["tube"]["points"][0]).length, 3))
# socket case: aim at the right shoulder socket
o2, d2 = view.ray_at(view.project(sockets[0]["pos"]))
t0 = time.perf_counter()
ss = drop.make_state(dg, ctx.scene, defn, "arm", o2, d2, sockets=sockets, target=body)
info["make_state_ms_socket"] = (time.perf_counter() - t0) * 1000
gs = drop.preview_geometry(ss)
rs = [p["role"] for p in gs["polylines"]]
check("socket case: the socket is hot and the tube root sits on it", ss["socket_index"] == 0 and "socket_hot" in rs and (ss["tube"]["points"][0] - sockets[0]["pos"]).length < 1e-6,
      round((ss["tube"]["points"][0] - sockets[0]["pos"]).length, 6))
# doubtful case: a view along the arm (left side), ray through the thick chord
vs = MatView("front", M @ Vector((0, 0, 0.9)), False)
o3, d3 = vs.ray_at(vs.project(M @ Vector((0.0, 0.0, 1.25))))          # the middle of the chest: far thicker than a limb
sd = drop.make_state(dg, ctx.scene, defn, "arm", o3, d3, sockets=sockets, target=None, max_radius=0.04)
gd = drop.preview_geometry(sd)
check("doubtful case (aim at the chest, limb radius limit 4 cm): flagged, message given, only seed marks and sockets drawn", sd["kind"] == "doubtful" and gd["doubtful"] and gd["message"] and
      all(p["role"] in ("seed", "socket", "socket_hot") for p in gd["polylines"]), (sd["kind"], gd["message"]))
try:
    drop.build_from_state(ctx, sd, defn)
    nb = False
except RuntimeError as ex:
    nb = True
check("release in the doubtful case builds nothing (raises, objects and bones unchanged)", nb and sorted(o_.name for o_ in bpy.data.objects) == sorted(all_objs0 + ["Part Arm", "Bare Copy"]) and len(rig.data.bones) == N_BONES0)
miss = drop.make_state(dg, ctx.scene, defn, "arm", Vector((0, -50, 5)), Vector((0, 1, 0)), sockets=sockets)
check("a ray that hits nothing: doubtful, 'no mesh' message", miss["kind"] == "doubtful" and "no mesh" in miss["reason"], miss["reason"])

# ---- session cleanup: finish, cancel, exception
h0 = len(drop._session_handles)
win = FakeWindow()
fw = types.SimpleNamespace(timers=0, status=[])
fake_wm = types.SimpleNamespace(event_timer_add=lambda *a, **k: (setattr(fw, "timers", fw.timers + 1) or "T"), event_timer_remove=lambda t: setattr(fw, "timers", fw.timers - 1))
fake_ws = types.SimpleNamespace(status_text_set=lambda s: fw.status.append(s))
s1 = drop.DropSession(); s1.begin(win, fake_wm, fake_ws)
open_state = (len(drop._session_handles) - h0, win.cursor, fw.timers)
s1.end(); s1.end()
check("session: begin adds handler, cursor and timer; end (twice) removes them", open_state == (1, 'CROSSHAIR', 1) and len(drop._session_handles) == h0 and win.cursor is None and fw.timers == 0 and fw.status[-1] is None, open_state)
# finish path: confirm with an ok state builds, then the session is ended
ns2 = types.SimpleNamespace(defn=defn, state=st, session=drop.DropSession(), report=lambda lvl, msg: info.setdefault("reports", []).append(msg))
ns2.session.begin(win, fake_wm, fake_ws)
ns2.cancel_drop = types.MethodType(drop.BFA_RIG_OT_drop_part.cancel_drop, ns2)
n_obj0 = len(bpy.data.objects)
r_fin = drop.BFA_RIG_OT_drop_part.confirm(ns2, ctx)
check("finish: confirm builds, returns FINISHED, handler/cursor/timer gone", r_fin == {'FINISHED'} and len(drop._session_handles) == h0 and win.cursor is None and fw.timers == 0 and len(bpy.data.objects) == n_obj0 + 1 and drop.LAST_BUILT.get("new_armature") is True,
      (r_fin, sorted(drop.LAST_BUILT.get("new_objects", []))))
# cancel path
ns3 = types.SimpleNamespace(defn=defn, state=sd, session=drop.DropSession(), report=lambda lvl, msg: None)
ns3.session.begin(win, fake_wm, fake_ws)
ns3.cancel_drop = types.MethodType(drop.BFA_RIG_OT_drop_part.cancel_drop, ns3)
r_c = drop.BFA_RIG_OT_drop_part.confirm(ns3, ctx)
check("cancel (release with no limb): CANCELLED, nothing left behind", r_c == {'CANCELLED'} and len(drop._session_handles) == h0 and win.cursor is None and fw.timers == 0)
ns4 = types.SimpleNamespace(defn=defn, state=st, session=drop.DropSession(), report=lambda lvl, msg: info.setdefault("reports", []).append(msg))
ns4.session.begin(win, fake_wm, fake_ws)
ns4._modal = lambda c, e: (_ for _ in ()).throw(RuntimeError("boom"))
r_e = drop.BFA_RIG_OT_drop_part.modal(ns4, ctx, Ev('MOUSEMOVE'))
check("exception in modal: CANCELLED, handler/cursor/timer gone", r_e == {'CANCELLED'} and len(drop._session_handles) == h0 and win.cursor is None and fw.timers == 0)
r_x = drop.BFA_RIG_OT_drop_part.cancel(ns4, ctx)
check("cancel() from outside after end is safe", r_x is None)
bound_st = drop.make_state(ctx.evaluated_depsgraph_get(), ctx.scene, defn, "arm", o, d, sockets=sockets, target=body)
check("review patch: a drop without a socket on a mesh an armature already deforms is doubtful and refused", bound_st["kind"] == "doubtful" and "already bound" in bound_st["reason"], bound_st["reason"])
check("review patch: a new armature carries bfa_rig_body (the root bone)", "bfa_rig_body" in bpy.data.objects[drop.LAST_BUILT["armature"]].data, list(bpy.data.objects[drop.LAST_BUILT["armature"]].data.keys())[:6])
# take the part the finish test built (a new armature on the mesh) out again
msg0 = drop.remove_last_built()
check("remove last built part (new armature on the mesh): armature, modifier and groups gone", msg0 == "removed" and sorted(o_.name for o_ in ctx.scene.objects) == sorted(scene_objs0 + ["Bare Copy"]) and
      not [m for m in bare.modifiers if m.type == 'ARMATURE' and m.object and m.object.name != "Arm"], msg0)

# ---- build through the operator, one undo step
bpy.context.view_layer.objects.active = rig
names0 = sorted(b.name for b in rig.data.bones)
cols0 = sorted(c.name for c in rig.data.collections_all)
drop._state_for_exec.update(state=ss, defn=defn)
bpy.ops.ed.undo_push(message="start")          # background mode: the undo system must be started explicitly
res_op = bpy.ops.bfa_rig.build_state()
names1 = sorted(b.name for b in rig.data.bones)
built = len(names1) - len(names0)
check("operator build: bones added, part collection added", res_op == {'FINISHED'} and built > 0 and len(rig.data.collections_all) > len(cols0), built)
# the undo step itself is checked at the end of this file (it replaces the Python objects, so nothing may be used after it)
check("the build runs inside one operator with the UNDO flag", "UNDO" in drop.BFA_RIG_OT_build_state.bl_options and "UNDO" in drop.BFA_RIG_OT_drop_part.bl_options)
drop.remove_last_built()
check("the part built through the operator is removed again (bones and collection back)", sorted(b.name for b in rig.data.bones) == names0 and sorted(c.name for c in rig.data.collections_all) == cols0)
# a second part on the first arm's wrist socket
st_a = drop.make_state(ctx.evaluated_depsgraph_get(), ctx.scene, defn, "arm", o2, d2, sockets=drop.find_sockets(ctx.scene, defn["plug"]), target=bpy.data.objects["BIPED Light"])
rep_a = drop.build_from_state(ctx, st_a, defn)
socks2 = drop.find_sockets(ctx.scene, defn["plug"])
wrist = [s for s in socks2 if s["kind"] == "digit_root"]
check("the built arm exposes a digit_root socket at its wrist, and the shelf part can plug into it", len(wrist) == 1 and wrist[0]["bone"] == "DEF-hand.R", [s["label"] for s in socks2])
ow, dw = view.ray_at(view.project(wrist[0]["pos"]))
st_w = drop.make_state(ctx.evaluated_depsgraph_get(), ctx.scene, defn, "chain2", ow, dw, sockets=socks2, target=bpy.data.objects["BIPED Light"])
check("aim at the wrist socket: it is the hot one", st_w["socket_index"] is not None and socks2[st_w["socket_index"]]["bone"] == "DEF-hand.R", st_w["socket_index"])
bones_before_w = set(b.name for b in rig.data.bones)
rep_w = drop.build_from_state(ctx, st_w, defn)
newb = [b for b in rep_w["bones"]]
d_w = ops.Desc(rig)
check("second part built on the wrist: its first bone is parented to DEF-hand.R, names are new, ids unique, no duplicate description ids",
      rig.data.bones[newb[0]].parent is not None and rig.data.bones[newb[0]].parent.name == "DEF-hand.R" and not (set(newb) & bones_before_w) and not d_w.duplicates,
      (newb, rig.data.bones[newb[0]].parent.name if rig.data.bones[newb[0]].parent else None))
drop.remove_last_built()
drop._state_for_exec.clear()
n_a = drop.LAST_BUILT
# the arm built first stays; take it out through its own record
drop.LAST_BUILT.update(dict(armature=rep_a["armature"], new_armature=rep_a["new_armature"], bones=rep_a["bones"], collection=rep_a["part_collection"], mesh="BIPED Light", deform_bones=rep_a["deform_bones"], weights_before=None))
drop.remove_last_built()
check("both parts removed again (bones back to the stand's)", sorted(b.name for b in rig.data.bones) == names0)
# remove-last operator on a new build
rig2 = bpy.data.objects["Arm"]
body = bpy.data.objects["BIPED Light"]
w_before = {v.index: {body.vertex_groups[g.group].name: g.weight for g in v.groups} for v in body.data.vertices}
st2 = drop.make_state(ctx.evaluated_depsgraph_get(), ctx.scene, defn, "chain2", o2, d2, sockets=drop.find_sockets(ctx.scene, "limb_root"), target=body)
rep = drop.build_from_state(ctx, st2, defn)
n_groups_built = len(body.vertex_groups)
msg = drop.remove_last_built()
check("remove last built part (chain2 at the socket): bones, collection and groups gone", msg == "removed" and sorted(b.name for b in bpy.data.objects["Arm"].data.bones) == names0 and len(body.vertex_groups) < n_groups_built, (msg, n_groups_built, len(body.vertex_groups)))
bpy.data.objects.remove(bare)
w_after = {v.index: {body.vertex_groups[g.group].name: g.weight for g in v.groups} for v in body.data.vertices}
worst = max((abs(w_before[i].get(g, 0.0) - w_after[i].get(g, 0.0)) for i in w_before for g in set(w_before[i]) | set(w_after[i])), default=0.0)
check("weights of the body are back as before the part was built (max difference)", worst < 1e-4, worst)
check("scene objects unchanged after all builds on the stand", sorted(o_.name for o_ in ctx.scene.objects) == scene_objs0, sorted(o_.name for o_ in ctx.scene.objects))
check("part asset armature not in the scene", "Part Arm" not in [o_.name for o_ in ctx.scene.objects])
# ---- one undo step (headless: ed.undo_push starts the undo system, ed.undo needs a window and screen override). The exec path
# (BFA_RIG_OT_build_state, the same build_from_state a release calls) is checked; the modal path pushing its step when it returns FINISHED is inferred.
rigx, bodyx = bpy.data.objects["Arm"], bpy.data.objects["BIPED Light"]
stx = drop.make_state(ctx.evaluated_depsgraph_get(), ctx.scene, defn, "arm", o2, d2, sockets=drop.find_sockets(ctx.scene, defn["plug"]), target=bodyx)
drop._state_for_exec.update(state=stx, defn=defn)
nb0, ng0, nc0 = len(rigx.data.bones), len(bodyx.vertex_groups), len(rigx.data.collections_all)
bpy.ops.ed.undo_push(message="before the build")
r_b = bpy.ops.bfa_rig.build_state()
nb1 = len(bpy.data.objects["Arm"].data.bones)
w_ = wm.windows[0]
with ctx.temp_override(window=w_, screen=w_.screen):
    up = bpy.ops.ed.undo.poll()
    bpy.ops.ed.undo()
rig_u, body_u = bpy.data.objects["Arm"], bpy.data.objects["BIPED Light"]
check("one undo step takes the whole built part away (bones, groups, collections back)",
      r_b == {'FINISHED'} and up and nb1 > nb0 and len(rig_u.data.bones) == nb0 and len(body_u.vertex_groups) == ng0 and len(rig_u.data.collections_all) == nc0, (nb0, nb1, len(rig_u.data.bones), up))
check("after the undo 'Remove Last Built Part' is disabled (the stored part is gone)", not drop.last_built_valid() and not bpy.ops.bfa_rig.remove_last.poll())
drop.unregister()
check("unregister leaves no handler", len(drop._session_handles) == 0)
res = dict(program=bpy.app.version_string, passed=sum(checks.values()), total=len(checks), checks=checks, info=info)
write_json("t3_module.json", res)
print("T3 %d of %d checks pass" % (res["passed"], res["total"]))
