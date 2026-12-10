"""map facts: what the automatic map decides for a tube/tail: frame, root, stages (trunk / limb), masses, limb chains; saves maps/<S>.json; runs the kit's map checker (check_map.run) and records result or error"""
import sys, json, os, traceback
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
import solve_puppet as SP
subj = sys.argv[sys.argv.index("--") + 1]
V = tl.V
G = tl.init(subj); S = G["S"]; R = G["R"]
m = G["map"]
json.dump(m, open(V + "maps/%s.json" % subj, "w"), indent=1)
st = SP.derive_stages(S, R.up, None)
nm = lambda v: [S.names[i] for i in v] if isinstance(v, (list, set)) else S.names[v]
sol = G["SOLV"]
out = dict(subject=subj, n_joints=S.N, n_bones=len([j for j in S.names if not S.is_end[S.idx[j]]]), frame=m["_frame_info"], up=R.up.tolist(), fwd=R.fwd.tolist(), height=R.height, scale_m=R.scale, K=R.K,
           root=S.names[0], tips=[S.names[i] for i in G["tips"]], stages={k: nm(v) for k, v in st.items()}, limb_chains=[[S.names[i] if isinstance(i, (int, np.integer)) else i for i in lc[:3]] + [lc[3]] for lc in sol.limb_chains],
           masses=dict(zip(S.names, np.round(R.joint_masses(), 4).tolist())), m_lo=list(sol.m_lo), pin_parts=m["pins"]["parts"], default_pins=m["pins"]["default"], limbs=m["limbs"], translate=m.get("translate"),
           n_map_lines=len(json.dumps(m, indent=1).splitlines()))
# the kit's checker, first on the pure automatic map (expected to stop: the checker's pose rows need the biped scenarios reach / crouch / step), then with three one-line scenarios added (VAR: only for the checker)
tl.init(subj); R = G["R"]; S = G["S"]
try:
    import check_map
    check_map.run(R); out["kit_check_auto_map"] = "ran"
except Exception as e:
    out["kit_check_auto_map"] = repr(e)
m2 = json.loads(json.dumps(m)); tip = S.names[G["tips"][0]]; mid = [n for n in S.names if not S.is_end[S.idx[n]]][len([n for n in S.names if not S.is_end[S.idx[n]]]) // 2]
m2["scenarios"] = dict(reach=dict(joint=tip, pins=[], fwd=0.15, up=-0.1, inward=0.0), crouch=dict(joint=mid, pins=[], fwd=0.1, up=-0.05, inward=0.0), step=dict(joint=tip, pins=[], fwd=-0.1, up=-0.2, inward=0.0))
json.dump(m2, open(V + "maps/%s__check.json" % subj, "w"), indent=1)
tl.init(subj, map_override=m2); R = G["R"]; S = G["S"]
try:
    sys.path.insert(0, V + 'code_patch'); import importlib; import check_map; importlib.reload(check_map); out['kit_check_used'] = check_map.__file__
    r = check_map.run(R)
    out["kit_check"] = dict(problems=r.get("problems"), warnings=r.get("warnings"), notes=r.get("notes"), rest_vs_deform_mm=r.get("rest_vs_deform_mm"), stopped=r.get("stopped"), keys=sorted(r.keys()),
                            fk_single_joint_worst_mm=max([x["worst_mm"] for x in r.get("fk_single_joint", [])], default=None), switch_states=r.get("switch_states"))
except Exception as e:
    out["kit_check"] = dict(error=repr(e), trace=traceback.format_exc()[-1500:])
tl.jd(V + "results/map_%s.json" % subj, out)
print("MAPFACTS", json.dumps({k: out[k] for k in ("subject", "frame", "up", "height", "stages", "limb_chains", "m_lo", "n_map_lines")}))
print("CHECK", json.dumps(out["kit_check"])[:1500])
