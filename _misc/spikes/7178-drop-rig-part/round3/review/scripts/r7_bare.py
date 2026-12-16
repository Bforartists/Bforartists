# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test R7: drops on bare meshes from several views (arm and leg), mid-drag screenshot, release, joints against the
references, undo between drops. -- <backend> <tag> <subject light|heavy|female|sculpt>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy
from mathutils import Vector, Euler

SUBJ = L.ARGS[2] if len(L.ARGS) > 2 else "light"
OBJ = {"light": "BIPED Light", "heavy": "BIPED Heavy", "female": "GEO-body_female_stylized", "sculpt": "Mirrored skin modifier mesh__0.001"}[SUBJ]
REF = {"light": "ref_light.json", "heavy": "ref_heavy.json", "female": "ref_body_female_stylized.json"}.get(SUBJ)


def q34():
    return Euler((math.radians(75), 0, math.radians(35)), 'XYZ').to_quaternion()


def drops(J, body):
    if SUBJ == "sculpt":
        cen = sum((body.matrix_world @ Vector(c) for c in body.bound_box), Vector()) / 8
        v = min((body.matrix_world @ vv.co for vv in body.data.vertices), key=lambda w: (w - cen).length)
        return [("sculpt_front", 'FRONT', None, False, v, "arm"), ("sculpt_q34", None, q34(), True, v, "arm")]
    L_ = J["L"]
    up = L_["shoulder"].lerp(L_["elbow"], 0.5)
    fo = L_["elbow"].lerp(L_["wrist"], 0.5)
    th = L_["hip"].lerp(L_["knee"], 0.5) if "hip" in L_ else None
    out = [("arm_front", 'FRONT', None, False, up, "arm"),
           ("arm_q34", None, q34(), True, up, "arm"),
           ("forearm_top_ortho", 'TOP', None, False, fo, "arm"),
           ("arm_side_ortho", 'RIGHT', None, False, up, "arm"),
           ("leg_front", 'FRONT', None, False, th, "leg")]
    out = [d for d in out if d[4] is not None]
    if SUBJ in ("light", "female"):
        out.append(("hand_front", 'FRONT', None, False, L_["wrist"].lerp(L_["hand_tip"], 0.5), "arm"))
    return out


def test():
    L.boot()
    drop = L.drop_mod()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    body = bpy.data.objects[OBJ]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    body.select_set(True); bpy.context.view_layer.objects.active = body
    L.send('MOUSEMOVE', 'NOTHING', 950, 200); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'PRESS', 950, 200); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', 950, 200); yield L.sleep(0.4)
    if SUBJ == "sculpt":
        wm.bfa_rig_max_radius = 0.2
    wm.bfa_rig_kit = True
    yield L.sleep(1.5)
    J = None
    if REF:
        R = json.load(open(os.path.join(L.W, "blend", REF)))
        J = {s: {k: body.matrix_world @ Vector(v) for k, v in R[s].items() if v} for s in "LR"}
    res = {}
    fails = []
    for name, axis, rot, persp, aim, limb_ in drops(J, body):
        L.view(axis or 'FRONT', [body], persp=persp, rot=rot, dist_scale=(1.0 if persp else 1.05) if SUBJ != "sculpt" else 1.4)
        yield L.sleep(0.8)
        # the pixel of the aim point; when the aim lies inside the mesh the cursor ray hits the near surface
        T = L.to_px(aim)
        p0 = L.tile()
        if T is None:
            res[name] = dict(error="aim off screen"); continue
        names0 = L.scene_names()
        started = False
        for k in range(3):
            n0 = L.n_invokes()
            yield from L.press_drag(p0, L.small_then(p0, T, 12))
            if L.n_invokes() > n0:
                started = True; break
            fails.append(name)
            L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(0.5)
            if drop._session_handles:
                L.send('ESC', 'PRESS', *T); yield L.sleep(0.05); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.3)
        st = drop._preview["state"]; t = st.get("tube") or {}
        mid = L.shot("%s_mid" % name)
        r = dict(started=started, kind=st.get("kind"), reason=st.get("reason"), patch=t.get("patch_verts"), length_m=t.get("length"),
                 root=t.get("root_end"), search_ms=t.get("ms"), mid_shot=mid, target_px=T)
        L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(1.5)
        r["after_shot"] = L.shot("%s_after" % name)
        rig = bpy.data.objects.get(OBJ + " Rig")
        r["built"] = rig is not None
        r["new_objects"] = sorted(set(L.scene_names()) - set(names0))
        if rig is not None:
            errs = {}
            for suf in (".L", ".R"):
                bs = {k: rig.data.bones.get(n + suf) for k, n in (("root", "DEF-upper_arm"), ("mid", "DEF-forearm"), ("end", "DEF-hand"))}
                if all(bs.values()) and J:
                    P = {k: rig.matrix_world @ b.head_local for k, b in bs.items()}
                    side = "L" if suf == ".L" else "R"
                    if limb_ == "arm":
                        errs[suf] = {"shoulder": (P["root"] - J[side]["shoulder"]).length * 1000, "elbow": (P["mid"] - J[side]["elbow"]).length * 1000,
                                     "wrist": (P["end"] - J[side]["wrist"]).length * 1000}
                    else:
                        errs[suf] = {"hip": (P["root"] - J[side]["hip"]).length * 1000, "knee": (P["mid"] - J[side]["knee"]).length * 1000}
                    # which limb did it build on: the nearest reference shoulder / hip / wrist
                    errs[suf]["nearest_ref_to_root"] = min((((k + s2), (P["root"] - p).length * 1000) for s2 in "LR" for k, p in J[s2].items()), key=lambda x: x[1])
                    errs[suf] = {k: (round(v, 1) if isinstance(v, float) else (v[0], round(v[1], 1))) for k, v in errs[suf].items()}
                elif all(bs.values()):
                    errs[suf] = {k: [round(x, 3) for x in rig.matrix_world @ b.head_local] for k, b in bs.items()}
            r["joint_err_mm"] = errs
            r["rig_visible_in_front"] = rig.show_in_front
            # undo the build so the next drop finds a bare mesh
            with L.override():
                bpy.ops.ed.undo()
            yield L.sleep(1.0)
            r["undo_removed"] = bpy.data.objects.get(OBJ + " Rig") is None or (OBJ + " Rig") not in [o.name for o in bpy.context.scene.objects]
        res[name] = r
        L.log("DROP", name, json.dumps(r, default=str))
        body = bpy.data.objects[OBJ]
        L.send('MOUSEMOVE', 'NOTHING', 600, 450); yield L.sleep(0.2)
    L.note("drops", res)
    L.note("drag_start_failures", fails)


L.run(test)
