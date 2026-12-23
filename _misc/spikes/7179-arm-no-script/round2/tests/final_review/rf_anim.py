# #7179 final check: two round trips (IK at 11, FK at 23, IK at 31, FK at 37) on every offered limb whose name matches.
import json, pickle, os, sys
sys.path.insert(0, os.environ["RF_HERE"])
from rf_lib import *
FILE = bpy.data.filepath; O.register()
want, out = A[1], A[2]
S = [x / 2 for x in range(2, 100)]
R = {}
r = start(FILE); g = rig_guess.guess(r)
names = [(n, "%s %s %s" % (l["side"], l.get("place", ""), l["kind"])) for n, l in enumerate(g["limbs"]) if l["status"] == "guessed"]
print("RF offered", [x[1] for x in names])
for n, nm in names:
    if not any(all(w in nm.split() for w in q.split("+")) for q in want.split(",")): continue
    r = start(FILE); g = rig_guess.guess(r); l = g["limbs"][n]
    rig_guess.write_description(r, g); animate(r, l)
    r.data.bones.active = r.data.bones[l["ik_control"]]
    bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
    film0 = film(r, S); rec = {"check": l.get("self_check_pct")}
    prev = film0
    for F, mode in ((11, 'IK'), (23, 'FK'), (31, 'IK'), (37, 'FK')):
        fr(F); bpy.ops.ed.undo_push(message="x")
        c0 = curves(r)
        res = switch(mode); L = dict(O.LAST)
        now = film(r, S)
        rec["%s@%d" % (mode, F)] = {"res": res, "says": [round(L.get("residual_mm", -1), 4), round(L.get("residual_deg", -1), 3)], "keys": L.get("keys"),
            "before": gaps(prev, now, lambda x: x < F - 1), "F-1": gaps(prev, now, lambda x: x == F - 1), "F": gaps(prev, now, lambda x: x == F)}
        if F == 11:     # undo and do it again
            bpy.ops.ed.undo(); r = rig_of()
            rec["undo"] = [curves(r) == c0, gaps(prev, film(r, S), lambda x: True)]
            fr(F); switch(mode); now = film(r, S)
        prev = now
    rec["original_from_44"] = gaps(film0, prev, lambda x: x >= 44)
    rec["original_upto_10"] = gaps(film0, prev, lambda x: x <= 10)
    R[nm] = rec; print("RF", os.path.basename(FILE), nm, json.dumps(rec))
    if len(A) > 3:
        p = os.path.join(A[3], os.path.basename(FILE)[:-6] + "_%d.blend" % n)
        bpy.ops.wm.save_as_mainfile(filepath=p, copy=True, compress=True)
        pickle.dump((r.name, {x: {k: (tuple(h), tuple(t), tuple(q)) for k, (h, t, q) in d.items()} for x, d in prev.items()}), open(p + ".pk", "wb"))
json.dump(R, open(out, "w"), indent=1)
