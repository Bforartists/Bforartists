# SPDX-License-Identifier: GPL-2.0-or-later
"""B4 (headless, #7382): is the root end right? Every biped subject (and the two-mesh scene), arm, leg and spine, drop points spread along the limb (the hand and the foot
included), two views; each drop once without the world bias and once with it. Writes results/b4_roots.json."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
from bfa_rigging import bias

real = bias.decide
OFF = lambda *a, **k: (False, "none", "")
res = {}
ASSETS = {"arm": "Part Arm", "leg": "Part Leg", "spine": "Part Spine"}
SUBS = [a for a in args()] or ["light", "heavy", "female", "male"]
for sub in SUBS:
    S = SUBJECTS[sub]
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
    drop.register()
    obj = bpy.data.objects[S["obj"]]
    R = refs(sub, obj)
    if any("hip" not in R[x] or "knee" not in R[x] for x in "LR"):          # female and male reference files have arms only: take the legs from the Rigify fit of the same body
        rf = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % S["blend"][6:-6])))
        off = Vector(rf["DEF-upper_arm.L"]["head"]) - R["L"]["shoulder"]
        for x in "LR":
            R[x]["hip"] = Vector(rf["DEF-thigh." + x]["head"]) - off
            R[x]["knee"] = Vector(rf["DEF-shin." + x]["head"]) - off
            R[x]["ankle"] = Vector(rf["DEF-foot." + x]["head"]) - off
    dg = bpy.context.evaluated_depsgraph_get()
    for variant, asset in ASSETS.items():
        defn = drop.read_definition_from_file(ASSET, asset)
        aims = []
        if variant == "spine":
            if "hip" not in R["L"]:
                continue
            lo, hi = R["L"]["hip"].z, R["L"]["shoulder"].z
            for f in (0.15, 0.4, 0.65, 0.85):
                aims.append(("spine_%02d" % int(f * 100), Vector(((R["L"]["shoulder"].x + R["R"]["shoulder"].x) / 2 + 0.031, R["L"]["hip"].y, lo + f * (hi - lo))), None, None))
        else:
            for side in "LR":
                r = dict(R[side])
                if "knee" in r and "hip" in r:          # the reference files have no ankle: one more thigh length down from the knee is near enough to tell the ends apart
                    r.setdefault("ankle", r["knee"] + (r["knee"] - r["hip"]))
                chain = ["shoulder", "elbow", "wrist", "hand_tip"] if variant == "arm" else ["hip", "knee", "ankle"]
                if any(k not in r for k in chain):
                    continue
                root, tip = r[chain[0]], r["wrist" if variant == "arm" else "ankle"]
                for i in range(len(chain) - 1):
                    aims.append(("%s_%s_%s" % (side, chain[i], chain[i + 1]), r[chain[i]].lerp(r[chain[i + 1]], 0.5), root, tip))
                aims.append(("%s_at_%s" % (side, chain[-2]), r[chain[-2]].copy(), root, tip))
        rows = []
        for label, p, root, tip in aims:
            for vname in ("front", "three_q_fl"):
                view = HV.MatView(vname, p, True, dist=5.0)
                o, d = view.ray_at(view.project(p))
                row = dict(aim=label, view=vname)
                for mode, fn in (("before", OFF), ("after", real)):
                    bias.decide = fn
                    drop._guess_memo.clear()
                    st = drop.make_state(dg, bpy.context.scene, defn, variant, o, d)
                    if st["kind"] != "ok":
                        row[mode] = dict(kind=st["kind"], reason=st.get("reason", "")[:80])
                        continue
                    J = st["tube"]["joints"]
                    a, b = Vector(J[0][1]), Vector(J[-1][1])
                    good = a.z < b.z if root is None else (a - root).length < (a - tip).length
                    row[mode] = dict(kind="ok", right=bool(good), guess=(st.get("guess") or {}).get("kind"), needs_adjust=bool(st.get("needs_adjust")), bias=st.get("bias"),
                                     root_mm=None if root is None else round((a - root).length * 1000, 1), root=[round(x, 3) for x in a], tip=[round(x, 3) for x in b])
                rows.append(row)
        bias.decide = real
        for mode in ("before", "after"):
            ok = [r[mode] for r in rows if r[mode]["kind"] == "ok"]
            print("ROOT", sub, variant, mode, "right", sum(r["right"] for r in ok), "of", len(ok), "needs adjust", sum(r["needs_adjust"] for r in ok), "no limb", len(rows) - len(ok))
        changed = [r for r in rows if r["before"] != r["after"] and r["after"]["kind"] == "ok" and (r["before"].get("root") != r["after"].get("root") or r["before"].get("needs_adjust") != r["after"].get("needs_adjust"))]
        for r in changed[:6]:
            print("  CHANGED", r["aim"], r["view"], r["before"].get("right"), "->", r["after"].get("right"), r["after"]["bias"], "adjust", r["before"].get("needs_adjust"), "->", r["after"]["needs_adjust"])
        print("  changed", len(changed))
        for why in sorted({r["after"].get("reason") for r in rows if r["after"]["kind"] != "ok"}):
            print("  reason", why)
        res[sub + "_" + variant] = rows
    drop.unregister()
write_json("b4_roots%s.json" % ("_" + "_".join(args()) if args() else ""), res)
