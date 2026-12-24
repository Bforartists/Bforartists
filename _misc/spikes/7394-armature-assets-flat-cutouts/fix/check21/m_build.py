# SPDX-License-Identifier: GPL-2.0-or-later
"""One armature per character on the second check's characters: spine and four limbs dropped, built, posed; Remove Last Armature Asset after each; where the limbs hang; bones and kinds.
-> results/build.json, posed/<case>.blend + .npz   (asked joints are answered with the truth; a wrong first proposal is built as proposed)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
import gen
POSED = os.path.join(HERE, "posed"); os.makedirs(POSED, exist_ok=True)
rows = []
for case in ARGS or ["chibi", "lanky", "tiny_far", "huge_floor", "run_left", "tpose", "two_piece", "two_close", "ape", "face"]:
    T = open_case(case)
    size = T["size"]
    out = dict(case=case, parts={})
    pre = sorted({l.split("arm")[0] for l in T["joints"] if "arm" in l})
    nrm = Vector(T["normal"])
    built = []
    start = points()
    for pr in pre:
        order = [pr + "spine"] + [l for l in T["joints"] if l.startswith(pr)]
        for limb in order:
            kind = "spine" if "spine" in limb else "arm" if "arm" in limb else "leg"
            b_pts, b_par = points(), parents()
            res = out["parts"][limb] = {}
            J = T["joints"]
            tries = [(J[pr + "arm.L"]["shoulder"], J[pr + "leg.R"]["hip"], .5)] if kind == "spine" else [(list(J[limb].values())[i], list(J[limb].values())[i + 1], f) for i, f in ((0, .6), (1, .5), (1, .75), (2, .5))]
            for a, b, f in tries:
                st = state(kind, *ray(Vector(a).lerp(Vector(b), f), T))
                if st.get("flat") is not None:
                    break
            if st.get("flat") is None:
                res["refused"] = st.get("flat_refused") or st.get("reason"); continue
            if kind == "spine":
                sk = {}
                for nm, p, k, sd, _x in st["tube"]["socket_points"]:
                    ref = dict(limb_root=pr + "arm." + sd, leg_root=pr + "leg." + sd).get(k)
                    if ref in J:
                        v = Vector(p) - Vector(list(J[ref].values())[0]); v -= nrm * v.dot(nrm)
                        sk[nm] = round(v.length / llen(T, ref) * 100, 1)
                res["sockets_off_pct"] = sk
            try:
                rep, rig = build(st, kind, True, T, limb)
                res["moved_mm"] = round(far(b_pts, points()) / size * 1000, 4)
                drop.remove_last_built(); fresh_ = parents()
                res["remove_mm"] = round(far(b_pts, points()) / size * 1000, 4)
                res["remove_changed"] = [n for n in b_par if b_par[n] != fresh_[n]]
                st = state(kind, *ray(Vector(a).lerp(Vector(b), f), T))
                rep, rig = build(st, kind, True, T, limb)
                own = set(rep["bones"])
                res.update(rig=rig.name, bones=len(own), pieces=len(rep["flat_attach"]["pieces"]), hangs=sorted({rig.data.bones[n].parent.name for n in own if rig.data.bones[n].parent and rig.data.bones[n].parent.name not in own}))
                # plane: deform joints of the limb on one plane
                dj = [rig.matrix_world @ rig.data.bones[n].head_local for n in rep["deform_bones"] if n in rig.data.bones] + [rig.matrix_world @ rig.data.bones[n].tail_local for n in rep["deform_bones"] if n in rig.data.bones]
                q = [p.dot(nrm) for p in dj]
                res["off_plane_mm"] = round((max(q) - min(q)) / size * 1000, 4)
                built.append((limb, rep, rig.name))
            except Exception:
                res["exception"] = traceback.format_exc(); print(res["exception"])
                if A.active(): A.end_session(bpy.context)
    out["rigs"] = sorted({r for _l, _r, r in built})
    # pose each limb alone
    for limb, rep, rn in built:
        if "spine" in limb: continue
        rig = bpy.data.objects[rn]
        set_ik(rig, 0.0)
        rest = points()
        fk = [n for n in rep["bones"] if "fk" in n.lower()][:2]
        for n in fk:
            pb = rig.pose.bones[n]; h = rig.matrix_world @ pb.head
            M = Matrix.Translation(h) @ Matrix.Rotation(.5, 4, nrm) @ Matrix.Translation(-h)
            pb.matrix = rig.matrix_world.inverted() @ M @ rig.matrix_world @ pb.matrix
            bpy.context.view_layer.update()
        now = points()
        mine = {i.split("#")[0] for i in rep["flat_attach"]["pieces"]}
        mv = {n: float(np.linalg.norm(now[n] - rest[n], axis=1).max()) / size * 1000 for n in rest}
        out["parts"][limb].update(posed_other_mm=round(max([v for n, v in mv.items() if n not in mine] or [0]), 4), own_still=[n for n in mine if mv[n] < 1], own=len(mine),
                                  left=[n for n in T["own"][limb] if mv[n] < 1], out_of_plane_mm=round(max(float(np.abs((now[n] - rest[n]) @ np.array(nrm)).max()) for n in rest) / size * 1000, 4), fk=fk)
        for n in fk: rig.pose.bones[n].matrix_basis = Matrix()
        set_ik(rig, 1.0)
    for limb, rep, rn in built:
        set_ik(bpy.data.objects[rn], 0.0)
        for n in [n for n in rep["bones"] if "fk" in n.lower()][:2]:
            bpy.data.objects[rn].pose.bones[n].rotation_mode = 'XYZ'; bpy.data.objects[rn].pose.bones[n].rotation_euler = (.3, .2, .25)
    bpy.context.view_layer.update()
    np.savez(os.path.join(POSED, case + ".npz"), **points())
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(POSED, case + ".blend"), compress=True, copy=True)
    rows.append(out)
    say(case, "rigs", out["rigs"])
    for l, p in out["parts"].items():
        print("   ", l, {k: v for k, v in p.items() if k not in ("fk", "exception")}, flush=True)
dump("build.json", rows)
