"""Reviewer probe: a generic switch finder by RESPONSE DIFFERENCE instead of driver tracing.  -- <rigkey> <out json>
For every numeric custom property on the armature object, its data and every pose bone (no names used in the rule):
flip it ALONE to the alternative value (same rule as frozen alt_value: the far end of its UI range), re-run the frozen measurer's full
nudge pass (all candidate controls, rot + loc) from that state, and compare with the file-default pass:
  - n_resp_changed: (control, channel) responses whose deform-bone rotation or head motion differs by > tol
  - live_on / live_off: controls that become live / dead
  - rest_moved: does the flip alone move a deform bone (max head motion)
  - driven: what the property's drivers write to (data paths), and whether the frozen switch finder lists it.
Everything is restored; the hash check of the frozen code is repeated at the end."""
import bpy, sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import rigload, numpy as np, measure_frozen as M

a = rigload.args(); key, outp = a[0], a[1]
rigload.open_rig(key); rig = rigload.find_armature(rigload.RIGS[key].get("arm")); bpy.context.view_layer.objects.active = rig
for x in a[2:]:       # optional preset: set:<bone>:<prop>=<value> (in memory, before the hash)
    _, b, pv = x.split(":"); pn, pval = pv.split("="); rig.pose.bones[b][pn] = type(rig.pose.bones[b][pn])(float(pval))
rig.update_tag(); bpy.context.view_layer.update()
h0, _ = M.state_hash(rig)
m = M.Measurer(rig, log=lambda *x: None); m.setup(); cands, _ = m.candidates(); m.hide_on()
R0, H0 = m.baseline(); height, _, _ = m.height(H0)
m.eps_r = max(2e-5, 20 * m.noise_rot); m.eps_t = max(1e-6 * height, 20 * m.noise_pos)
recs0, ROT0, DP0 = m.run_pass(cands, R0, H0, height)
live0 = {}
for r in recs0: live0[r["ctrl"]] = live0.get(r["ctrl"], False) or r["moved"]
tol_r, tol_t = 1e-3 * m.rot_step * 20, 1e-3 * height * m.loc_frac * 20     # 2% of a nudge's own size
# frozen switch finder, for comparison
known = {(s["owner"][1] if s.get("owner_kind") == "bone" else s.get("owner", [None])[0], s.get("name")) for s in m.switch_candidates() if s["kind"] == "prop"}
# drivers: which data paths read each property
dg = M.driver_graph(rig)
reads = {}
for r in dg["reads"]:
    s = r["src"]
    if s[0] == "prop": reads.setdefault((s[2][1] if s[1] == "bone" else s[2][0], s[3]), []).append(r["driven"])
props = []
for owner_kind, idb, oname in [("object", rig, rig.name), ("armature", rig.data, rig.data.name)] + [("bone", p, p.name) for p in rig.pose.bones]:
    for k in idb.keys():
        v = idb[k]
        if isinstance(v, (int, float)) and not k.startswith("_"): props.append((owner_kind, idb, oname, k))
out = dict(rig=key, n_props=len(props), tol=[tol_r, tol_t], results=[])
for owner_kind, idb, oname, k in props:
    v0 = idb[k]; lo, hi = 0.0, 1.0
    try:
        ui = idb.id_properties_ui(k).as_dict(); lo = ui.get("min", ui.get("soft_min", 0)); hi = ui.get("max", ui.get("soft_max", 1))
    except Exception: pass
    sw = dict(value=v0, lo=lo, hi=hi, is_int=isinstance(v0, int))
    alt = m.alt_value(sw)
    idb[k] = alt; rig.update_tag()
    Rk, Hk = m.pose_of(m.evaluate())
    rest_moved = float(np.abs(Hk - H0).max())
    recsk, ROTk, DPk = m.run_pass(cands, Rk, Hk, height)
    idb[k] = v0; rig.update_tag(); m.evaluate()
    dr = np.abs(ROTk - ROT0).max(axis=(1, 2)); dt = np.abs(DPk - DP0).max(axis=(1, 2))
    ch = (dr > tol_r) | (dt > tol_t)
    livek = {}
    for r in recsk: livek[r["ctrl"]] = livek.get(r["ctrl"], False) or r["moved"]
    on = sorted(c for c in livek if livek[c] and not live0.get(c)); off = sorted(c for c in livek if live0.get(c) and not livek[c])
    changed_ctrls = sorted({recs0[i]["ctrl"] for i in np.where(ch)[0]})
    res = dict(owner=oname, owner_kind=owner_kind, prop=k, value=v0, alt=alt, range=[lo, hi], rest_moved=round(rest_moved, 5), n_resp_changed=int(ch.sum()), n_ctrls_changed=len(changed_ctrls),
               ctrls_changed=changed_ctrls[:40], live_on=on, live_off=off, in_frozen_finder=(oname, k) in known, driven=sorted(set(reads.get((oname, k), []))))
    out["results"].append(res)
    print("PROP %-22s %-16s %s->%s finder=%s resp_changed=%d ctrls=%d on=%d off=%d rest=%.4f" % (oname, k, v0, alt, res["in_frozen_finder"], res["n_resp_changed"], len(changed_ctrls), len(on), len(off), rest_moved), flush=True)
m.hide_off(); bpy.context.view_layer.update()
h1, _ = M.state_hash(rig); out["unchanged"] = (h0 == h1); out["n_resp"] = len(recs0)
json.dump(out, open(outp, "w"), indent=1, default=str)
print("DONE unchanged", h0 == h1)
