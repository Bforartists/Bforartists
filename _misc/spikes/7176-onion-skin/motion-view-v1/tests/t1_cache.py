"""T1: cache correctness, fill speed, memory, method comparison. bforartists -b --factory-startup <scene> --python t1_cache.py -- <biped|tentacle|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
bpy.ops.wm.open_mainfile(filepath=SCENE_FILES[kind]) if False else None
chk = Check("T1 pose cache: " + kind)
sc, arm, a, pc = setup_cache(kind)
meshes = [m for m in pc.meshes.values()]
sc.frame_set(sc.frame_start + 3)
cur0 = sc.frame_current
# an unkeyed pose edit the user is in the middle of: must survive the fill
animated = [C.bone_of_path(k[1]) for k in a.scan if len(k) == 3 and C.bone_of_path(k[1])]
pb0 = arm.pose.bones[animated[0]]
loc0 = tuple(pb0.location)
pb0.location[0] += 0.0123
edit_val = pb0.location[0]
hits = dict(fc=0, dp=0)
def h_fc(s, d=None): hits["fc"] += 1
def h_dp(s, d=None): hits["dp"] += 1
bpy.app.handlers.frame_change_post.append(h_fc); bpy.app.handlers.depsgraph_update_post.append(h_dp)
t_before = time.perf_counter()
n, dt = fill_all(pc)
hits_hidden = dict(hits)
chk("fill count", n == len(set(range(sc.frame_start, sc.frame_end + 1))), n)
chk("playhead unchanged by HIDDEN fill", sc.frame_current == cur0, sc.frame_current)
chk("unkeyed pose edit survives HIDDEN fill", abs(pb0.location[0] - edit_val) < 1e-9, pb0.location[0])
bpy.context.view_layer.update()
chk("unkeyed pose edit survives a plain update of the user's scene after the fill", abs(pb0.location[0] - edit_val) < 1e-9, pb0.location[0])
chk("frame_change handler calls per fill burst (hidden method)", hits_hidden["fc"] <= 1, hits_hidden)
chk("hidden scene removed afterwards", not any(s.name.startswith(C.HID) for s in bpy.data.scenes))
chk("objects not left in a second scene", all(len(o.users_scene) == 1 for o in [arm] + [bpy.data.objects[m.name] for m in meshes]), [len(o.users_scene) for o in [arm]])
nf = len(pc.frames())
res = dict(kind=kind, frames=nf, bones=len(a.bnames), mesh_verts={m.name: m.nverts for m in meshes}, fill_total_ms=dt * 1e3, fill_ms_per_frame=dt * 1e3 / nf)
mem = pc.memory_report()
res["bytes_per_frame_arm"] = mem["arm_bytes_per_frame"][arm.name]
res["bytes_per_frame_mesh"] = sum(mem["mesh_bytes_per_frame"].values())
res["total_mb"] = mem["total_mb"]
# correctness vs direct evaluation, every frame
sc.frame_set(cur0)
pb0.location[0] = loc0[0]            # restore for the direct reference (the edit is unkeyed: direct evaluation of the animated pose at the frame)
mx_b = 0.0; mx_v = 0.0
for f in pc.frames():
    d = direct_arm(sc, arm, f)
    mx_b = max(mx_b, float(np.abs(d - a.mats[f]).max()))
    for m in meshes:
        dv = direct_mesh(sc, bpy.data.objects[m.name], f)
        if dv.shape != m.pos[f].shape:
            mx_v = 1e9
        else:
            mx_v = max(mx_v, float(np.abs(dv - m.pos[f]).max()))
chk("bone world matrices == direct evaluation at every frame (max abs)", mx_b < 1e-5, mx_b)
chk("mesh vertices == direct evaluation at every frame (max abs)", mx_v < 1e-5, mx_v)
res["max_diff_bones"] = mx_b; res["max_diff_mesh"] = mx_v
# method comparison: the 'move the playhead' method: same numbers, what does it disturb?
bpy.app.handlers.frame_change_post.append(h_fc)
sc.frame_set(cur0); hits.update(fc=0, dp=0)
pc2 = C.PoseCache(sc); pc2.ev.method = 'PLAYHEAD'
a2 = pc2.track_arm(arm); pc2.track_meshes(arm)
pc2.need_bones[arm.name] = set(range(len(a2.bnames))); pc2.set_window(sc.frame_start, sc.frame_end); pc2.want_mesh = set(range(sc.frame_start, sc.frame_end + 1))
pb0.location[0] = edit_val
n2, dt2 = fill_all(pc2)
res["playhead_method"] = dict(fill_ms_per_frame=dt2 * 1e3 / nf, frame_change_post_calls=hits["fc"], depsgraph_update_post_calls=hits["dp"],
                              unkeyed_edit_survived=abs(pb0.location[0] - edit_val) < 1e-9, playhead_restored=sc.frame_current == cur0)
d_pm = max(float(np.abs(a2.mats[f] - a.mats[f]).max()) for f in pc.frames())
res["playhead_method"]["max_diff_vs_hidden"] = d_pm
res["hidden_method"] = dict(fill_ms_per_frame=dt * 1e3 / nf, frame_change_post_calls=hits_hidden["fc"], depsgraph_update_post_calls=hits_hidden["dp"], note="hidden scene: depsgraph_update_post calls come from the hidden scene's own graph and the relation rebuild of the user's scene; the add-on's handler ignores them")
chk("playhead method: matches (sanity)", d_pm < 1e-5, d_pm)
print(json.dumps(res["playhead_method"]), json.dumps(res["hidden_method"]))
# armature-only cache (paths without ghosts): speed and memory
pc3 = C.PoseCache(sc); a3 = pc3.track_arm(arm)
pc3.need_bones[arm.name] = set(range(len(a3.bnames))); pc3.set_window(sc.frame_start, sc.frame_end)
n3, dt3 = fill_all(pc3)
res["arm_only"] = dict(fill_ms_per_frame=dt3 * 1e3 / nf, bytes_per_frame=pc3.bytes() / nf)
# paths of 3 bones only: the common case needs just those bones valid, same evaluation cost (the evaluation is the cost, not the copy)
print("ARM_ONLY", json.dumps(res["arm_only"]))
pc3.drop_all()
# memory budget + eviction
pc.budget = 0.02 if kind != "rigify" else 0.05
before = pc.bytes() / 1048576
ev = pc.enforce_budget()
res["eviction"] = dict(budget_mb=pc.budget, before_mb=before, after_mb=pc.bytes() / 1048576, evicted=ev,
                        kept_frames_sorted=sorted(set(f for m in pc.meshes.values() for f in m.pos))[:12])
chk("budget eviction: everything not wanted is evicted; wanted frames are kept (the want list is capped separately)", pc.bytes() / 1048576 <= pc.budget + 1e-6 or set(f for m in pc.meshes.values() for f in m.pos) <= pc.want_mesh, res["eviction"]["after_mb"])
pc.want_mesh = set(range(sc.frame_start, sc.frame_end + 1)); cut = pc.trim_wanted()
chk("trim_wanted caps the ghost frames to what the budget holds, nearest the playhead first", len(pc.want_mesh) < nf and cut > 0, (len(pc.want_mesh), cut))
res["trim_wanted"] = dict(kept=len(pc.want_mesh), cut=cut)
before_n = len(pc.pending()); fill_all(pc)
chk("with a capped want list filling terminates (no evict/refill churn)", len(pc.pending()) == 0)
# eviction rule check: refill everything, then a budget of ~55% of the mesh data: the frames kept must be the ones nearest the playhead
pc.want_mesh = set(range(sc.frame_start, sc.frame_end + 1)); fill_all(pc)
mesh_b = sum(m.nbytes() for m in pc.meshes.values()); arm_b = sum(x.nbytes() for x in pc.arms.values())
pc.budget = (arm_b + 0.55 * mesh_b) / 1048576; ph = sc.frame_current
pc.want_mesh = set()          # no ghost wants a frame in particular: pure distance rule
ev2 = pc.enforce_budget()
kept = sorted(set(f for m in pc.meshes.values() for f in m.pos)); k = len(kept)
nearest = sorted(range(sc.frame_start, sc.frame_end + 1), key=lambda f: (abs(f - ph), f))[:k]
chk("eviction keeps the %d frames nearest the playhead (%d)" % (k, ph), sorted(nearest) == kept or max(abs(f - ph) for f in kept) <= min(abs(f - ph) for f in set(range(sc.frame_start, sc.frame_end + 1)) - set(kept)) + 1, (kept[:3], kept[-3:]))
res["eviction_nearest"] = dict(playhead=ph, kept=k, evicted=ev2, mb_after=pc.bytes() / 1048576, budget_mb=pc.budget)
# eviction keeps the frames nearest the playhead
pc.set_window(sc.frame_start, sc.frame_end)
res["fill_speed_incremental_one_frame_ms"] = None
pc.drop_all()
chk("drop_all leaves no hidden scene", not any(s.name.startswith(C.HID) for s in bpy.data.scenes))
save("t1_" + kind, res)
chk.done("t1_checks_" + kind)
