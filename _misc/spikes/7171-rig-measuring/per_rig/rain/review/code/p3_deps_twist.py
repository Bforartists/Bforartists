"""Live probe 3 (headless, read only, never saved).
(A) Dependency closure of the weighted deform bones read from the rig data: pose parent, constraint targets (subtarget, pole_subtarget, Armature targets),
    drivers on the bone or its constraints (bone_target and pose.bones["x"] paths of every variable target), bbone custom handles. Iterated to a fixed point.
    Reports how many of the measurer's candidate controls are upstream of a deform bone, and how many channel nudges that would cost.
(B) Spine twist and bend through the Stretch To spine: rotate FK-Spine / FK-RibCage / FK-Chest by 0.2 rad about each local axis; read the pose-matrix
    rotation of the deform spine and the evaluated top/body mesh (mean angle of vertices about the spine axis in the chest band, and fraction moved).
(C) head_hinge: FK-Chest bend with head_hinge 1 (file) and 0."""
import bpy, sys, json, re, math, time
import numpy as np
from mathutils import Matrix, Quaternion, Vector
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
rigload.open_rig("rain"); rig = rigload.find_armature(None)
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/review/out/"
meta = json.load(open("D:/bfa_spikes_work/7171-measure/results/heldF_rain.json"))["meta"]
DEF = [d["name"] for d in meta["deform"]]; CANDS = {c["name"]: c for c in meta["controls"]}
pb = rig.pose.bones; res = {}
# ---------------- (A) dependency closure
NOBB = "--nobb" in sys.argv
drv_by_bone = {}
for fc in rig.animation_data.drivers:
    m = re.match(r'pose\.bones\["(.+?)"\]', fc.data_path)
    if not m: continue
    if NOBB and re.search(r'\.bbone_', fc.data_path): continue
    srcs = set()
    for v in fc.driver.variables:
        for t in v.targets:
            if t.id == rig or (t.id and t.id.name == rig.data.name):
                if t.bone_target: srcs.add(t.bone_target)
                for mm in re.finditer(r'bones\["(.+?)"\]', t.data_path or ""): srcs.add(mm.group(1))
    drv_by_bone.setdefault(m.group(1), set()).update(srcs)
def ups(n):
    p = pb[n]; out = {}
    if p.parent: out.setdefault("parent", set()).add(p.parent.name)
    for c in p.constraints:
        for attr in ("subtarget", "pole_subtarget"):
            s = getattr(c, attr, None)
            if s and getattr(c, "target" if attr == "subtarget" else "pole_target", None) == rig: out.setdefault("constraint", set()).add(s)
        for t in getattr(c, "targets", []):
            if getattr(t, "target", None) == rig and getattr(t, "subtarget", ""): out.setdefault("constraint", set()).add(t.subtarget)
    if n in drv_by_bone: out.setdefault("driver", set()).update(drv_by_bone[n])
    b = p.bone
    for h in (() if NOBB else ("bbone_custom_handle_start", "bbone_custom_handle_end")):
        hb = getattr(b, h, None)
        if hb: out.setdefault("bbone_handle", set()).add(hb.name)
    return out
closure = set(DEF); frontier = list(DEF); via = {}
while frontier:
    n = frontier.pop()
    if n not in pb: continue
    for kind, s in ups(n).items():
        for u in s:
            if u in pb and u not in closure: closure.add(u); frontier.append(u); via[u] = kind
cand_in = [c for c in CANDS if c in closure]
recs0 = [r for r in meta["responses"] if r["state"] == 0]
per0 = {}
for r in recs0: per0[r["ctrl"]] = per0.get(r["ctrl"], 0) + 1
live = {}
for r in meta["responses"]:
    if r["moved"]: live.setdefault(r["ctrl"], set()).add(r["state"])
res["deps"] = dict(n_pose_bones=len(pb), n_closure=len(closure), n_candidates=len(CANDS), n_candidates_in_closure=len(cand_in),
                   channels_state0_all=len(recs0), channels_state0_closure=sum(per0.get(c, 0) for c in cand_in),
                   live_controls=len(live), live_not_in_closure=sorted(c for c in live if c not in closure)[:40], n_live_not_in_closure=sum(1 for c in live if c not in closure),
                   closure_not_live=sum(1 for c in cand_in if c not in live), via_counts={k: sum(1 for v in via.values() if v == k) for k in set(via.values())})
print("deps", res["deps"]["n_candidates_in_closure"], res["deps"]["n_live_not_in_closure"])
if NOBB:
    json.dump(res, open(OUT + "p3_deps_nobb.json", "w"), indent=1, default=str); print("done nobb"); raise SystemExit
# ---------------- (B)(C) twist / bend
vl = bpy.context.view_layer
meshes = [bpy.data.objects[n] for n in ("GEO-rain_top", "GEO-rain_body") if n in bpy.data.objects]
names = list(pb.keys()); W = np.array(rig.matrix_world)
WATCH = ["DEF-Spine1", "DEF-Spine2", "DEF-Spine3", "DEF-Neck", "DEF-Head", "DEF-Clavicle.L", "DEF-Upperarm1.L"]
def ev():
    vl.update(); dg = bpy.context.evaluated_depsgraph_get(); e = rig.evaluated_get(dg)
    buf = np.empty(len(e.pose.bones) * 16, np.float32); e.pose.bones.foreach_get("matrix", buf)
    M = buf.reshape(-1, 4, 4).transpose(0, 2, 1).astype(np.float64)
    V = []
    for o in meshes:
        me = o.evaluated_get(dg).data; a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a)
        V.append((np.array(o.matrix_world)[:3, :3] @ a.reshape(-1, 3).T).T + np.array(o.matrix_world)[:3, 3])
    return M, V
def rel_rot(M1, M0, n):
    i = names.index(n); R1 = M1[i, :3, :3]; R0 = M0[i, :3, :3]
    R1 = R1 / np.linalg.norm(R1, axis=0); R0 = R0 / np.linalg.norm(R0, axis=0); Rd = R1 @ R0.T
    ang = math.acos(max(-1, min(1, (np.trace(Rd) - 1) / 2)))
    ax = np.array([Rd[2, 1] - Rd[1, 2], Rd[0, 2] - Rd[2, 0], Rd[1, 0] - Rd[0, 1]]); ax = ax / (np.linalg.norm(ax) + 1e-12)
    return ang, ax
def mesh_twist(V0, V1, zlo, zhi, center):
    out = []
    for a, b in zip(V0, V1):
        sel = (a[:, 2] > zlo) & (a[:, 2] < zhi)
        if sel.sum() < 10: out.append(None); continue
        pa = a[sel, :2] - center; pb_ = b[sel, :2] - center
        da = np.arctan2(pb_[:, 1], pb_[:, 0]) - np.arctan2(pa[:, 1], pa[:, 0]); da = (da + np.pi) % (2 * np.pi) - np.pi
        moved = np.linalg.norm(b[sel] - a[sel], axis=1) > 1e-3
        out.append(dict(n=int(sel.sum()), mean_twist_rad=round(float(np.median(da)), 4), frac_moved=round(float(moved.mean()), 3), max_mm=round(float(np.linalg.norm(b[sel] - a[sel], axis=1).max() * 1000), 1)))
    return out
def rot(bone, axis, amt):
    p = pb[bone]; s = (tuple(p.rotation_quaternion), tuple(p.rotation_euler), p.rotation_mode)
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(p.rotation_quaternion) @ Quaternion(Vector([1.0 if j == axis else 0.0 for j in range(3)]), amt)
    else:
        e0 = p.rotation_euler; R = e0.to_matrix() @ Matrix.Rotation(amt, 3, 'XYZ'[axis]); p.rotation_euler = R.to_euler(e0.order, e0)
    return s
def unrot(bone, s):
    p = pb[bone]; p.rotation_quaternion = s[0]; p.rotation_euler = s[1]
M0, V0 = ev()
sp = [names.index(n) for n in ("DEF-Spine1", "DEF-Spine2", "DEF-Spine3")]
center = np.mean([(W @ np.append(M0[i, :3, 3], 1))[:2] for i in sp], axis=0)
rows = []
for bone in ("FK-Spine", "FK-RibCage", "FK-Chest"):
    for ax in (0, 1, 2):
        s = rot(bone, ax, 0.2); M1, V1 = ev(); unrot(bone, s)
        r = dict(bone=bone, local_axis="XYZ"[ax], amt=0.2, deform={n: (round(rel_rot(M1, M0, n)[0] / 0.2, 3), np.round(rel_rot(M1, M0, n)[1], 2).tolist()) for n in WATCH},
                 mesh_chest_band_1p10_1p25=mesh_twist(V0, V1, 1.10, 1.25, center), mesh_belly_band_0p90_1p05=mesh_twist(V0, V1, 0.90, 1.05, center))
        rows.append(r)
ev()
res["twist"] = rows
# (C) head hinge
hh = []
for hv in (1.0, 0.0):
    old = pb["Properties_Face"]["head_hinge"]; pb["Properties_Face"]["head_hinge"] = hv; rig.update_tag(); A0, _ = ev()
    for ax in (0, 2):
        s = rot("FK-Chest", ax, 0.2); A1, _ = ev(); unrot("FK-Chest", s)
        hh.append(dict(head_hinge=hv, axis="XYZ"[ax], DEF_Head=round(rel_rot(A1, A0, "DEF-Head")[0] / 0.2, 3), DEF_Neck=round(rel_rot(A1, A0, "DEF-Neck")[0] / 0.2, 3)))
    pb["Properties_Face"]["head_hinge"] = old; rig.update_tag(); ev()
res["head_hinge"] = hh
json.dump(res, open(OUT + "p3_deps_twist.json", "w"), indent=1, default=str)
print("done")
