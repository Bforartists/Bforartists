# SPDX-License-Identifier: GPL-2.0-or-later
"""F3 pull-apart, F4 parents, F5 one armature: every limb of the listed characters is dropped, built and posed; then everything is taken back.
-> results/t_build.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
from bfa_rigging import flat_attach
register()
FU, FC = sys.modules["bfa_rigging.flat_ui"], sys.modules["bfa_rigging.flat_chain"]
CASES = [("simple", c) for c in ("flat_image", "flat_image_bent", "flat_image_onepiece", "flat_mesh", "flat_mesh_onepiece", "flat_image_across")] + \
        [("hard", c) for c in ("base", "sleeve", "side_view", "plane_empties", "rigged", "image_hard", "size_17", "tilt_x30", "alpha_wash", "square")] + \
        [("new", c) for c in ("front_clothes", "side_walk", "three_quarter", "one_mesh", "quadruped", "watercolour", "tilted_parented")]
if ARGS:
    CASES = [(f, c) for f, c in CASES if c in ARGS]
PART = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")


def state_of():
    """world points as shown, and the parent data of every object"""
    bpy.context.view_layer.update()
    par = {o.name: (o.parent.name if o.parent else None, o.parent_type, o.parent_bone, tuple(np.round(np.array(o.matrix_parent_inverse).ravel(), 6)),
                    o.data.name if o.data else None, tuple(g.name for g in getattr(o, "vertex_groups", ())), tuple(m.name for m in o.modifiers))
           for o in bpy.context.scene.objects if o.type == 'MESH'}
    return points(), par


def moved_mm(a, b, scale):
    """largest distance per object in mm on a 1.7 m character; inf when the number of points differs"""
    return {n: (float(np.linalg.norm(a[n] - b[n], axis=1).max()) / scale * 1000 if n in b and len(a[n]) == len(b[n]) else float("inf")) for n in a}


def drop_limb(T, limb, variant=None):
    kind = limb[:3] if limb != "spine" else "spine"
    names = list(T["joints"][limb]) if limb in T["joints"] else None
    d = defn(PART[kind])
    for i, f in ((0, 0.6), (1, 0.5), (1, 0.8), (2, 0.5), (0, 0.85)):          # the far arm of a side view is partly behind the body: drop where it shows
        p = Vector(T["joints"][limb][names[i]]).lerp(Vector(T["joints"][limb][names[i + 1]]), f)
        o, dr = ray(p, T["normal"], T)
        st = state(d, variant or kind, o, dr)
        if st.get("flat") is not None:
            break
    return d, st


rows = []
for folder, case in CASES:
    T = open_case(folder, case)
    size = T["size"]
    limbs = [l for l in T["joints"]]
    pts0, par0 = state_of()
    rest_pts = pts0
    rigs = []
    r = dict(case=case, limbs={}, armatures=None)
    built = []
    for limb in limbs:
        L = dict()
        r["limbs"][limb] = L
        try:
            d, st = drop_limb(T, limb)
            if st.get("flat") is None:
                L["refused"] = st.get("flat_refused") or st.get("reason")
                continue
            before_pts, before_par = state_of()
            A.begin_drop(bpy.context, st, d)
            A.ADJ["replace_parents"] = True
            m = FU.model()
            tr = list(T["joints"][limb].values())
            L["asked"] = list(FU.pending())
            for k in FU.pending():          # the artist's click where the drawing shows no joint
                FC.click_joint(m, k, m["F"].q_of(tr[k]))
                FU.update_part()
            A.apply_session(bpy.context)
            rep = A.ADJ["last_report"]
            A.end_session(bpy.context)
            rig = bpy.data.objects[rep["armature"]]
            fa = rep["flat_attach"]
            L.update(pieces={k: v[0] for k, v in fa["pieces"].items()}, kept=fa["kept"], bones=len(rep["bones"]))
            after_pts, after_par = state_of()
            L["build_moved_mm"] = round(max(moved_mm(before_pts, after_pts, size).values()), 4) if all(len(before_pts[n]) == len(after_pts[n]) for n in before_pts) else "cut"
            built.append((limb, rep, rig, set(k.split("#")[0] for k in fa["pieces"]), fa["pieces"]))
            rigs.append(rig.name)
        except Exception as ex:
            L["exception"] = traceback.format_exc()
    r["armatures"] = sorted(set(rigs))
    r["n_armature_objects"] = sum(1 for o in bpy.context.scene.objects if o.type == 'ARMATURE' and not o.name.startswith("Old rig"))
    # F3: pose one limb at a time (FK, every deform segment turned in the plane): only its own pieces move
    for limb, rep, rig, objs, pieces in built:
        L = r["limbs"][limb]
        try:
            set_ik(rig, 0.0)
            rest = points()
            bones = rep["flat_attach"]["pieces"]
            names = []
            for _how, bs in bones.values():
                names += [b for b in bs if b not in names]
            ctrl = [c for c in (b.replace("DEF-", "").replace("DEF_", "") for b in names) if c in rig.pose.bones]
            coll = rig.data.collections_all[rep["part_collection"]]
            own = set(json.loads(coll["bfa_rigging_bones"]))
            fk = [pb for pb in rig.pose.bones if pb.name in own and ("fk" in pb.name.lower())]
            L["fk_controls"] = [pb.name for pb in fk]
            n = Vector(T["normal"])
            worst_other, least_own = 0.0, None
            for pb in (fk[:2] if fk else []):
                turn(rig, pb.name, 35.0, n)
            now = points()
            mv = moved_mm(rest, now, size)
            if "Body" not in objs:
                worst_other = max([v for k, v in mv.items() if k not in objs] or [0.0])
            else:          # one mesh: vertices outside the chosen loose parts must stay
                ob = bpy.data.objects["Body"]
                lab = flat_attach.part_vertices
                mine = set()
                for pid in pieces:
                    mine |= set(int(i) for i in lab(ob.data, int(pid.split("#")[1])))
                other = [i for i in range(len(rest["Body"])) if i not in mine]
                worst_other = float(np.linalg.norm(rest["Body"][other] - now["Body"][other], axis=1).max()) / size * 1000
            L["posed_own_mm"] = {k: round(mv[k]) for k in objs}
            L["posed_other_mm"] = round(worst_other, 4)
            for pb in (fk[:2] if fk else []):
                pb.matrix_basis = Matrix()
            set_ik(rig, 1.0)
        except Exception:
            L["exception"] = traceback.format_exc()
    rows.append(r)
    worst = max((L.get("posed_other_mm", 0.0) for L in r["limbs"].values()), default=0)
    bm = [L.get("build_moved_mm") for L in r["limbs"].values() if "build_moved_mm" in L]
    stuck = [(k, o) for k, L in r["limbs"].items() for o, v in L.get("posed_own_mm", {}).items() if v < 1]
    nofk = [k for k, L in r["limbs"].items() if "fk_controls" in L and not L["fk_controls"]]
    print("RESX %-17s asked %s own pieces that did not move %s no-fk %s" % (case, [k for k, L in r["limbs"].items() if L.get("asked")], stuck, nofk))
    print("RES %-18s built %d/%d armatures %d (%s) other moved %.3f mm, build moved %s, kept %d %s" % (case, len(built), len(limbs), r["n_armature_objects"], ",".join(r["armatures"]), worst, bm,
          sum(len(L.get("kept", [])) for L in r["limbs"].values()), [(k, L.get("refused", "EXC")) for k, L in r["limbs"].items() if "refused" in L or "exception" in L]), flush=True)
    for L in r["limbs"].values():
        if "exception" in L:
            print(L["exception"]); break
dump("t_build.json", rows)
