# SPDX-License-Identifier: GPL-2.0-or-later
"""W0 (headless): the wizard's answers on every test rig, without the window: template, proposals against the joints the rig was made with, the contract, the preview fit, and
Save Armature Asset. -- [rig ...]"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import contract as C, wizard as Z, partedit as P
import w_rigs

bfa_rigging.register()
res = {}
for name in (args() or list(w_rigs.RIGS)):
    rig, truth, tpl, n = w_rigs.open_rig(name)
    Z.begin(bpy.context, rig)
    Z.set_template(tpl, n)
    got = []
    for i, j in enumerate(Z.WZ["joints"]):
        got.append(None if j is None else list(Z.place_pos(j)))
    tol = Z.WZ["tol"]
    right = [g is not None and (Vector(g) - t).length < tol for g, t in zip(got, truth)]
    for i, ok in enumerate(right):
        if not ok:
            opts = Z.places()
            k = min(range(len(opts)), key=lambda q: (opts[q][2] - truth[i]).length)
            Z.set_joint(i, opts[k][0], opts[k][1])
    here = [len(Z.turning_here(Z.place_pos(j))) for j in Z.WZ["joints"]]
    before = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in rig.data.bones}
    t0 = time.perf_counter()
    f = Z.fit()
    t_fit = (time.perf_counter() - t0) * 1000
    mid = len(Z.WZ["joints"]) // 2
    p = Z.place_pos(Z.WZ["joints"][mid])
    Z.WZ["drag"] = (mid, p.copy())
    same = max(max((a - before[n_][0]).length, (b - before[n_][1]).length) for n_, (a, b) in Z.preview_bones().items())
    t0 = time.perf_counter()
    for k in range(50):
        Z.WZ["drag"] = (mid, p + Vector((0.001 * k, 0, 0.002 * k)))
        moved = Z.preview_bones()
    t_frame = (time.perf_counter() - t0) / 50 * 1000
    moved_n = sum(1 for n_, (a, b) in moved.items() if (a - before[n_][0]).length > 1e-4 or (b - before[n_][1]).length > 1e-4)
    Z.WZ["drag"] = None
    untouched = all((b.head_local - before[b.name][0]).length < 1e-9 for b in rig.data.bones)
    Z.go(100)
    c = Z.contract()
    joints = [(j["id"], j["bone"], j["end"]) for j in c["variants"][0]["joints"]]
    ok, msgs = Z.save(bpy.context)
    r = dict(template=tpl, joints=len(truth), proposals_right=sum(right), proposed_wrong=[Z.__name__ and i for i, x in enumerate(right) if not x], bones_turning=here,
             bones=len(before), fit_ms=round(t_fit, 1), frame_ms=round(t_frame, 2), preview_at_rest_mm=round(same * 1000, 4), moved_bones=moved_n, source_untouched=untouched,
             saved=ok, messages=msgs, contract_joints=joints, sockets=[(s["kind"], s["joint"]) for s in c["variants"][0]["sockets"]], plug=c["plug"],
             asset=bool(rig.asset_data), in_asset_edit_mode=P.active(), hidden=rig.hide_get())
    P.done(bpy.context)
    res[name] = r
    print("W0", name, json.dumps(r, default=str))
bfa_rigging.unregister()
write_json("w0_headless.json", res)
