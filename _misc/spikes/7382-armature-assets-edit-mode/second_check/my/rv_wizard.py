"""B + C (headless): the wizard's answers on my rigs and on the builder's, corrected by "clicks" the way the pick operator does it, saved, dropped through the real drop path
(make_state + build_from_state, Armature Edit Mode) on the light biped, posed. -- <addon root> <out json> <set mine|theirs> [names]"""
import sys, os, json, math
A = sys.argv[sys.argv.index("--") + 1:]
ROOT, OUTJ, SET = A[:3]
sys.dont_write_bytecode = True
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import bpy
from mathutils import Vector, Matrix
import headless_views as HV
import intree_swap; intree_swap.swap(quiet=True)
import bfa_rigging
from bfa_rigging import wizard as Z, contract as C, partedit as P, drop, entry
H = os.path.dirname(os.path.abspath(__file__))
if SET == "mine":
    D = os.path.join(H, "rigs"); names = A[3:] or ["hero_arm", "gap_leg", "flat_arm", "two_arms", "cloudrig_leg", "arp_leg", "rigify_leg"]; pre = ""
else:
    D = os.path.join(ROOT, "blend"); names = A[3:] or ["arm", "tail", "leg", "hindleg", "wing", "neck", "insect"]; pre = "wz_"
os.makedirs(os.path.join(H, "results", "built"), exist_ok=True)
bfa_rigging.register()
res = {}
def upd(o): o.update_tag(); bpy.context.view_layer.update()
def rest_jump(rig, names):
    upd(rig)
    d = {n: max((rig.pose.bones[n].head - rig.data.bones[n].head_local).length, (rig.pose.bones[n].tail - rig.data.bones[n].tail_local).length) * 1000 for n in names}
    w = max(d, key=d.get); return round(d[w], 2), w

for name in names:
    r = res[name] = {}
    try:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(D, pre + name + ".blend"))
        info = json.load(open(os.path.join(D, pre + name + ".json")))
        rig = bpy.data.objects[info["rig"]]; truth = [Vector(t) for t in info["truth"]]; tpl = info["template"]
        for o in bpy.context.view_layer.objects: o.select_set(o == rig)
        bpy.context.view_layer.objects.active = rig
        r["bones"] = len(rig.data.bones); r["src_rest_jump_mm"] = rest_jump(rig, [b.name for b in rig.data.bones if b.use_deform])
        r["source_hash_before"] = sum(b.head_local.length + b.tail_local.length for b in rig.data.bones)
        L = sum((b - a).length for a, b in zip(truth, truth[1:]))
        for mode in ("card", "propose"):
            Z.begin(bpy.context, rig)
            Z.set_template(tpl if mode == "card" else "propose", None)
            n0 = len(Z.WZ["joints"])
            got = [None if j is None else Z.place_pos(j) for j in Z.WZ["joints"]]
            r[mode] = dict(template=Z.WZ["template"], joints=n0, want=len(truth), tol_mm=round(Z.WZ["tol"] * 1000, 1), offered=[(None if j is None else j["bone"] + ":" + j["end"]) for j in Z.WZ["joints"]],
                           error_mm=[None if g is None else round((g - t).length * 1000, 1) for g, t in zip(got, truth)] if n0 == len(truth) else "count differs")
            if mode == "propose": Z.end(bpy.context)
            else:
                clicks = 0
                while len(Z.WZ["joints"]) != len(truth):
                    Z.set_bends(1 if len(truth) > len(Z.WZ["joints"]) else -1); clicks += 1
                got = [None if j is None else Z.place_pos(j) for j in Z.WZ["joints"]]
                tol = max(0.02 * L, 1e-4)
                ok = [g is not None and (g - t).length < tol for g, t in zip(got, truth)]
                r["proposals_right"], r["joints"], r["bend_clicks"] = sum(ok), len(truth), clicks
                r["wrong"] = [(Z.WZ["names"][i], None if got[i] is None else round((got[i] - truth[i]).length * 1000)) for i, x in enumerate(ok) if not x]
                fixes, unreachable = 0, []
                for i, x in enumerate(ok):
                    if x: continue
                    opts = Z.places(); k = min(range(len(opts)), key=lambda q: (opts[q][2] - truth[i]).length)
                    e = (opts[k][2] - truth[i]).length
                    if e > tol: unreachable.append((Z.WZ["names"][i], round(e * 1000, 1)))
                    Z.set_joint(i, opts[k][0], opts[k][1]); fixes += 1
                r["fix_clicks"], r["unreachable"] = fixes, unreachable
                r["turning"] = [Z.turning_here(Z.place_pos(j))[:6] for j in Z.WZ["joints"]]
                Z.WZ["name"] = "RV " + name
                okk, msgs = Z.save(bpy.context); r["saved"], r["messages"] = okk, msgs
                P.done(bpy.context)
                r["hidden_after"] = rig.hide_get()
                c = C.read(rig)
                js = c["variants"][0]["joints"]
                r["saved_joint_err_mm"] = [round(((rig.data.bones[j["bone"]].head_local if j["end"] == "head" else rig.data.bones[j["bone"]].tail_local) - t).length * 1000, 1) for j, t in zip(js, truth)]
                rig.asset_clear() if False else None
        # second session would open Asset Edit Mode: the wizard is not offered any more
        r["wizard_wanted_again"] = Z.wanted(rig)
        r["source_unchanged"] = abs(r.pop("source_hash_before") - sum(b.head_local.length + b.tail_local.length for b in rig.data.bones)) < 1e-6
        # ---- the drop on another body
        for x in bpy.data.objects: x.hide_viewport = True
        with bpy.data.libraries.load(os.path.join(ROOT, "blend", "mesh__biped_light.blend"), link=False) as (s, d): d.objects = ["BIPED Light"]
        body = d.objects[0]; bpy.context.scene.collection.objects.link(body); bpy.context.view_layer.update()
        ref = {k: body.matrix_world @ Vector(v) for k, v in json.load(open(os.path.join(ROOT, "blend", "ref_light.json")))["L"].items() if v}
        defn = drop.definition_from_object(rig) if hasattr(drop, "definition_from_object") else C.definition(rig)
        aim = (ref["hip"] + ref["knee"]) / 2 if tpl == "leg" else (ref["elbow"] + ref["shoulder"]) / 2
        bpy.ops.bfa_rig.armature_assets_add(); tgt = bpy.context.object
        view = HV.MatView("front", aim, True, dist=4.0); o_, d_ = view.ray_at(view.project(aim))
        dg = bpy.context.evaluated_depsgraph_get()
        st = drop.make_state(dg, bpy.context.scene, defn, c["variants"][0]["id"], o_, d_, sockets=[], allowed={body.name}); st["attach"] = None
        r["drop"] = dict(kind=st["kind"], reason=st.get("reason"), guess=(st.get("guess") or {}).get("kind"), needs_adjust=st.get("needs_adjust"), bias=st.get("bias"))
        if st["kind"] == "ok":
            J = [Vector(p) for p in [q[1] for q in st["tube"]["joints"]]]
            keys = ("hip", "knee", "ankle") if tpl == "leg" else ("shoulder", "elbow", "wrist")
            r["drop"]["found_vs_body_mm"] = {k: round((J[i] - ref[k]).length * 1000) for i, k in enumerate(keys) if k in ref and i < len(J) and tpl in ("arm", "leg")}
            rep = drop.build_from_state(bpy.context, st, defn)
            bpy.ops.object.mode_set(mode='OBJECT')
            nm = rep.get("name_map") or {}
            M = tgt.matrix_world
            r["drop"]["built_vs_placed_mm"] = round(max((M @ (tgt.data.bones[nm[j["bone"]]].head_local if j["end"] == "head" else tgt.data.bones[nm[j["bone"]]].tail_local) - p).length for j, p in zip(js, J)) * 1000, 3)
            defs = [n for n in rep["deform_bones"]]
            r["drop"]["rest_jump_mm"] = rest_jump(tgt, defs)
            r["drop"]["bones"] = len(rep["bones"]); r["drop"]["into"] = rep["armature"] == tgt.name; r["drop"]["fits"] = rep.get("fits")
            r["drop"]["bind"] = (rep.get("bind") or {}).get("mode")
            LL = sum((b - a).length for a, b in zip(J, J[1:]))
            iks = []
            for pb in tgt.pose.bones:
                for cn in pb.constraints:
                    if cn.type == 'IK' and cn.target == tgt and cn.subtarget and cn.influence > 0.5 and not cn.mute and pb.name in rep["bones"]:
                        h = tgt.pose.bones[cn.subtarget]
                        d0 = (pb.tail - h.head).length; p0 = pb.tail.copy(); h0 = h.matrix.copy()
                        chain0 = J[0]
                        dirv = ((M.inverted() @ J[0]) - h.head).normalized() * 0.15 * LL
                        h.matrix = Matrix.Translation(dirv) @ h.matrix; upd(tgt)
                        iks.append(dict(bone=pb.name, target=cn.subtarget, gap_before_mm=round(d0 * 1000, 2), gap_after_mm=round((pb.tail - h.head).length * 1000, 2), target_moved_mm=round((h.head - h0.translation).length * 1000), tip_moved_mm=round((pb.tail - p0).length * 1000)))
                        h.matrix_basis = Matrix.Identity(4); upd(tgt)
            r["drop"]["ik"] = iks[:4]
            # every control of the built asset turned by 0.5 rad on X: does any deform bone follow
            moved = 0; cands = [n for n in rep["bones"] if not tgt.data.bones[n].use_deform]
            base = {n: tgt.pose.bones[n].matrix.copy() for n in defs}
            for n in cands:
                pb = tgt.pose.bones[n]; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (.5, .3, .2); upd(tgt)
                if any((tgt.pose.bones[k].matrix.translation - base[k].translation).length > 1e-3 or abs(tgt.pose.bones[k].matrix.to_quaternion().rotation_difference(base[k].to_quaternion()).angle) > .02 for k in defs): moved += 1
                pb.rotation_euler = (0, 0, 0)
            upd(tgt); r["drop"]["controls_that_move_a_deform_bone"] = "%d of %d" % (moved, len(cands))
            # file for the plain Blender check
            for o in bpy.data.objects: o.select_set(False)
            keep = os.path.join(H, "results", "built", SET + "_" + name + ".blend")
            rest = {b.name: [list(M @ b.head_local), list(M @ b.tail_local), [list(x) for x in b.matrix_local]] for b in tgt.data.bones}
            pose = {p.name: [list(x) for x in p.matrix] for p in tgt.pose.bones}
            json.dump(dict(rig=tgt.name, source=rig.name, rest=rest, pose=pose, ik=iks), open(keep[:-6] + ".json", "w"))
            bpy.ops.wm.save_as_mainfile(filepath=keep, compress=True, copy=True)
    except Exception as ex:
        import traceback; r["error"] = traceback.format_exc()[-900:]
        try: Z.end(bpy.context); P.end_session(bpy.context, quiet=True)
        except Exception: pass
    print("RV", name, json.dumps(r, default=str))
json.dump(res, open(OUTJ, "w"), indent=1, default=str)
