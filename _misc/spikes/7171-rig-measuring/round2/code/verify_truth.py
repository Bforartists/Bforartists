"""Pose-check a truth table (or probe controls). Independent of the measurer. Runs inside Blender on the split file; changes are in memory only.
  -- probe <rig object> <ctrl,ctrl,...> [--set "bone|prop=value;..."]       print, per control and axis, the deform bones it turns (ratio of applied angle, pivot distance)
  -- verify <rig object> <truth.json> <out.json>                             check every claim of the truth table
Checks for one claim 'control C turns joint J' (rotation 0.2 rad about each unlocked local axis of C, limb switches set as the claim says):
  turns:    the joint bone turns by 0.8..1.25 x the applied angle for at least one axis
  pivot:    for that axis the joint bone head stays within 8 % of the character height of the rotation axis (it turns about its own head)
  upstream: every deform bone above the joint (its deform ancestors) turns by less than 0.1 x the applied angle
"""
import bpy, sys, json, math
import numpy as np
from mathutils import Quaternion, Vector, Matrix
A = sys.argv[sys.argv.index("--") + 1:]
mode = A[0]; rig = bpy.data.objects[A[1]]; pb = rig.pose.bones
TH = 0.2
deform = [b.name for b in rig.data.bones if b.use_deform]
# deform ancestry (nearest deform ancestors chain)
dset = set(deform)
def dparent(n):
    p = rig.data.bones[n].parent
    while p is not None and p.name not in dset: p = p.parent
    return p.name if p else None
def anc(n):
    out = []; p = dparent(n)
    while p: out.append(p); p = dparent(p)
    return out
def eval_mats():
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); ev = rig.evaluated_get(dg)
    return {n: np.array(ev.matrix_world @ ev.pose.bones[n].matrix) for n in deform}
M0 = eval_mats()
Z = [M0[n][2, 3] for n in deform]; HEIGHT = max(Z) - min(Z)
def setprops(spec):
    saved = []
    for item in [s for s in (spec or "").split(";") if s]:
        left, val = item.split("="); bone, prop = left.split("|")
        old = pb[bone][prop]; saved.append((bone, prop, old)); pb[bone][prop] = type(old)(float(val)) if isinstance(old, (bool, int)) else float(val)
    rig.update_tag(); bpy.context.view_layer.update()
    return saved
def restore(saved):
    for bone, prop, v in saved: pb[bone][prop] = v
    rig.update_tag(); bpy.context.view_layer.update()
def rot_channel(p, axis, ang):
    if p.rotation_mode == 'QUATERNION':
        old = p.rotation_quaternion.copy(); v = [0, 0, 0]; v[axis] = 1
        p.rotation_quaternion = Quaternion(v, ang); return ("q", old)
    if p.rotation_mode == 'AXIS_ANGLE':
        old = tuple(p.rotation_axis_angle); v = [0, 0, 0]; v[axis] = 1
        p.rotation_axis_angle = (ang, *v); return ("a", old)
    old = p.rotation_euler.copy(); e = p.rotation_euler.copy(); e[axis] = ang; p.rotation_euler = e; return ("e", old)
def undo_rot(p, tok):
    k, old = tok
    if k == "q": p.rotation_quaternion = old
    elif k == "a": p.rotation_axis_angle = old
    else: p.rotation_euler = old
def response(ctrl, axis, M_ref):
    p = pb[ctrl]; tok = rot_channel(p, axis, TH)
    M1 = eval_mats(); undo_rot(p, tok); bpy.context.view_layer.update()
    out = {}
    for n in deform:
        R = M1[n][:3, :3] @ np.linalg.inv(M_ref[n][:3, :3]); R = R / np.cbrt(abs(np.linalg.det(R)))
        c = (np.trace(R) - 1) / 2; ang = math.acos(max(-1, min(1, c)))
        d = M1[n][:3, 3] - M_ref[n][:3, 3]
        if ang > 1e-5:
            u = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]); u = u / (np.linalg.norm(u) + 1e-12)
            dperp = d - u * (d @ u); piv = np.linalg.norm(dperp) / (2 * math.sin(ang / 2))
        else: piv = 0.0
        out[n] = (ang / TH, piv / HEIGHT, float(np.linalg.norm(d)) / HEIGHT)
    return out
def free_axes(ctrl):
    p = pb[ctrl]
    return [i for i in range(3) if not p.lock_rotation[i]]
if mode == "probe":
    ctrls = A[2].split(","); spec = A[A.index("--set") + 1] if "--set" in A else ""
    saved = setprops(spec); Mref = eval_mats()
    for c in ctrls:
        for ax in free_axes(c):
            r = response(c, ax, Mref)
            moved = {n: v for n, v in r.items() if v[0] > 0.05}
            print("PROBE %-22s axis %s moved %2d: " % (c, "XYZ"[ax], len(moved)) + " ".join("%s=%.2f(p%.2f)" % (n.replace("DEF-", ""), v[0], v[1]) for n, v in sorted(moved.items(), key=lambda kv: -kv[1][0])[:14]))
    restore(saved)
elif mode == "verify":
    T = json.load(open(A[2])); res = {}
    def spec_of(sw): return ";".join("%s|%s=%s" % (k.split("[")[0], k.split("[")[1].rstrip("]"), val) for k, val in (sw or {}).items())
    for j, e in T["joints"].items():
        bone = e["bone"]
        for kind in ("fk", "ik"):
            ent = e.get(kind)
            if not ent: continue
            for c in ([ent["primary"]] if ent.get("primary") else []) + list(ent.get("valid", [])) + list(ent.get("partial", [])) + list(ent.get("reject", [])):
                saved = setprops(spec_of(ent.get("switches"))); Mref = eval_mats(); rows = []
                for ax in free_axes(c):
                    r = response(c, ax, Mref); v = r[bone]
                    up = max([r[a][0] for a in anc(bone)] or [0.0])
                    rows.append(dict(axis="XYZ"[ax], ratio=round(v[0], 3), pivot_frac_height=round(v[1], 4), upstream_max_ratio=round(up, 3), n_moved=sum(1 for n, x in r.items() if x[0] > 0.05),
                                     ok=bool(0.8 <= v[0] <= 1.25 and v[1] <= 0.08 and up < 0.1)))
                restore(saved)
                okaxes = [r["axis"] for r in rows if r["ok"]]
                res["%s|%s|%s" % (j, kind, c)] = dict(joint=j, kind=kind, bone=bone, ctrl=c, claimed_as=("primary" if c == ent.get("primary") else "valid" if c in ent.get("valid", []) else "partial" if c in ent.get("partial", []) else "reject"), switches=ent.get("switches", {}), passes=bool(okaxes), axes_ok=okaxes, all_free_axes_ok=bool(rows) and len(okaxes) == len(rows), per_axis=rows)
                print("VERIFY %-9s %-3s %-22s [%s] pass=%-5s axes_ok=%-4s of %d  best: %s" % (j, kind, c, res["%s|%s|%s" % (j, kind, c)]["claimed_as"], bool(okaxes), "".join(okaxes), len(rows), max(rows, key=lambda r: (r["ok"], r["ratio"])) if rows else None))
    # limb IK checks: translate the end control and the pole by a step, in IK state
    STEP = 0.05
    for name, L in T.get("ik_limbs", {}).items():
        saved = setprops(spec_of(L.get("switches"))); Mref = eval_mats()
        chain = L["chain"]; end = L["end_bone"]
        for role in ("end", "pole"):
            c = L.get(role)
            if not c: continue
            best = None
            for ax in range(3):
                p = pb[c]; old = p.location.copy(); l = old.copy(); l[ax] += STEP; p.location = l
                M1 = eval_mats(); p.location = old; bpy.context.view_layer.update()
                dend = np.linalg.norm(M1[end][:3, 3] - Mref[end][:3, 3]) / STEP
                droot = np.linalg.norm(M1[chain[0]][:3, 3] - Mref[chain[0]][:3, 3]) / STEP
                bend = max(math.acos(max(-1, min(1, (np.trace(M1[b][:3, :3] @ np.linalg.inv(Mref[b][:3, :3])) - 1) / 2))) for b in chain)
                row = dict(axis="XYZ"[ax], end_moves_ratio=round(dend, 3), chain_root_moves_ratio=round(droot, 3), max_chain_rotation_rad=round(bend, 3))
                row["ok"] = bool((dend >= 0.8 and droot < 0.2) if role == "end" else (dend < 0.15 and bend > 0.02))
                if best is None or (row["ok"], row["end_moves_ratio"] if role == "end" else row["max_chain_rotation_rad"]) > (best["ok"], best["end_moves_ratio"] if role == "end" else best["max_chain_rotation_rad"]): best = row
            res["ik_limb|%s|%s" % (name, role)] = dict(limb=name, role=role, ctrl=c, passes=best["ok"], best_axis=best, switches=L.get("switches", {}))
            print("VERIFY ik_limb %-10s %-5s %-22s pass=%s %s" % (name, role, c, best["ok"], best))
        restore(saved)
    json.dump(res, open(A[3], "w"), indent=1, default=float)
