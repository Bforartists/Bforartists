# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H4: how often a drop along the whole arm of a clean body opens the adjust mode, and why ("the root is far from where you dropped" is the new rule).
-- <subject light|heavy|female|male>. 11 drop points from the shoulder to the hand tip (front, orthographic and perspective), both arms."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
S = {"light": ("mesh__biped_light.blend", "BIPED Light", "ref_light.json"), "heavy": ("mesh__biped_heavy.blend", "BIPED Heavy", "ref_heavy.json"),
     "female": ("mesh__body_female_stylized.blend", "GEO-body_female_stylized", "ref_body_female_stylized.json"),
     "male": ("mesh__body_male_stylized.blend", "GEO-body_male_stylized", "ref_body_male_stylized.json")}
subj = args()[0]
f, on, rf = S[subj]
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, f))
register_all()
body = bpy.data.objects[on]
REF = json.load(open(os.path.join(BLEND, rf)))
d = defn()
res = dict(subject=subj, drops=[])
for side in "LR":
    J = {k: body.matrix_world @ Vector(v) for k, v in REF[side].items() if v}
    chain = [J["shoulder"], J["elbow"], J["wrist"], J["hand_tip"]]
    seg = [(chain[i + 1] - chain[i]).length for i in range(3)]
    Ltot = sum(seg)
    for persp in (False, True):
        for k in range(11):
            s = Ltot * k / 10.0
            i = 0
            while i < 2 and s > seg[i]:
                s -= seg[i]; i += 1
            p = chain[i].lerp(chain[i + 1], min(1.0, s / max(seg[i], 1e-9)))
            view = View((0, 1, 0), focus=body.matrix_world @ Vector((0, 0, 1.0)), dist=6.0, persp=persp)
            st = state_at(d, "arm", p, view)
            g = st.get("guess") or {}
            reasons = (g.get("notes") or {}).get("reasons") or []
            res["drops"].append(dict(side=side, persp=persp, frac=k / 10.0, kind=st["kind"], guess=g.get("kind"), needs_adjust=bool(st.get("needs_adjust")),
                                     root_far="the root is far from where you dropped" in reasons, reason=st.get("reason") if st["kind"] != "ok" else None,
                                     root_to_shoulder_mm=round((st["tube"]["joints"][0][1] - J["shoulder"]).length * 1000) if st["kind"] == "ok" else None))
            drop._guess_memo.clear()
dr = res["drops"]
res["summary"] = dict(drops=len(dr), ok=sum(x["kind"] == "ok" for x in dr), adjust=sum(x["needs_adjust"] for x in dr), root_far=sum(x["root_far"] for x in dr),
                      root_far_by_frac={str(fr / 10): sum(1 for x in dr if x["root_far"] and abs(x["frac"] - fr / 10) < 1e-6) for fr in range(11)},
                      adjust_by_frac={str(fr / 10): sum(1 for x in dr if x["needs_adjust"] and abs(x["frac"] - fr / 10) < 1e-6) for fr in range(11)},
                      wrong_root_when_built=sum(1 for x in dr if x["kind"] == "ok" and not x["needs_adjust"] and (x["root_to_shoulder_mm"] or 0) > 80))
print("RESULT", json.dumps(res["summary"]))
write("h4_rootfar_" + subj, res)
