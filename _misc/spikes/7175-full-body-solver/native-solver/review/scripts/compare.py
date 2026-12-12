"""REVIEW: compare the RAW C++ results (dump.exe) with the Python results recorded inside Bforartists, joint-complete (every joint's world position
P, world rotation W, rotation vector rv, the root). Also: how far each solve moved the body (so a 'copy of the input' would show up), iteration
count mismatches and what they do to the pose.  usage: python compare.py <out.json> <nsd> <bin> [<nsd> <bin> ...]"""
import sys, json, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rnsd import read_nsd, read_dump, rot_deg

out = sys.argv[1]; pairs = list(zip(sys.argv[2::2], sys.argv[3::2])); RES = {}
for nsdp, binp in pairs:
    recs = read_nsd(nsdp); hdr = recs[0][1]; K = float(hdr["K"]); calls = [d for k, d in recs if k == 2]; dm = read_dump(binp)
    assert len(calls) == len(dm), (len(calls), len(dm))
    rows = []
    for d, r in zip(calls, dm):
        if r["status"] != 0: rows.append(dict(status=r["status"])); continue
        N = d["rv"].shape[0]; assert r["N"] == N
        dp = np.linalg.norm(r["P"] - d["o.P"], axis=1) / K * 1e3          # mm, every joint (Euclidean)
        da = rot_deg(r["W"], d["o.W"])                                     # deg, every joint
        drv = np.abs(r["rv"] - d["o.rv"]).max(); droot = np.linalg.norm(r["root"] - d["o.root"]) / K * 1e3
        moved = float(np.linalg.norm(d["o.P"] - d["ref_P"], axis=1).max() / K * 1e3)   # how far the Python solve put the body from the press pose
        mv_turn = float(rot_deg(d["o.W"], d["ref_W"]).max())
        rows.append(dict(status=0, N=N, pos_mm=float(dp.max()), pos_mm_joint=int(dp.argmax()), rot_deg=float(da.max()), rv=float(drv), root_mm=float(droot),
                         it_py=int(d["o.iters"]), it_cpp=int(r["iters"]), rej_py=int(d["o.rejected"]), rej_cpp=int(r["rejected"]), cost_py=float(d["o.cost"]), cost_cpp=float(r["cost"]),
                         moved_mm=moved, turned_deg=mv_turn, cut=bool(d["deadline_given"] and d["o.deadline_hit"]), has_drag=bool(d["has_drag"]),
                         n_pins=int(d["n_pins"]), n_soft=int(len(d["sp_j"])), n_frozen=int(len(d["frozen"])), n_pinrot=int(len(d["pin_rot"])), fc=int(len(d["fc_j"])),
                         carry_mode=int(d["carry_mode"]), kscale=bool(d["has_kscale"]), bend_k=bool(d["has_bend_k"]), along=bool(np.any(d["pins_hasc"])) if len(d["pins_hasc"]) else False,
                         no_share=bool(d["no_share"]), chest_free=bool(d["chest_free"]), frozen_root=bool(d["frozen_root"]), root_k=float(d["root_k"])))
    ok = [x for x in rows if x["status"] == 0]
    P = np.array([x["pos_mm"] for x in ok]); A = np.array([x["rot_deg"] for x in ok]); itd = [x for x in ok if x["it_py"] != x["it_cpp"]]
    name = os.path.basename(nsdp)
    RES[name] = dict(calls=len(rows), compared=len(ok), not_compared=len(rows) - len(ok), max_pos_mm=float(P.max()), p99_pos_mm=float(np.percentile(P, 99)), median_pos_mm=float(np.median(P)),
                     max_rot_deg=float(A.max()), max_rv=float(max(x["rv"] for x in ok)), max_root_mm=float(max(x["root_mm"] for x in ok)), over_001=int(np.sum((P > 0.01) | (A > 0.01))),
                     iter_differs=len(itd), iter_differs_max_pos_mm=float(max([x["pos_mm"] for x in itd], default=0.0)), iter_differs_max_rot=float(max([x["rot_deg"] for x in itd], default=0.0)),
                     iter_diff_hist={str(k): int(v) for k, v in zip(*np.unique([x["it_cpp"] - x["it_py"] for x in itd], return_counts=True))} if itd else {},
                     iter_differs_moved_mm_median=float(np.median([x["moved_mm"] for x in itd])) if itd else None,
                     median_moved_mm=float(np.median([x["moved_mm"] for x in ok])), max_moved_mm=float(max(x["moved_mm"] for x in ok)), median_turned_deg=float(np.median([x["turned_deg"] for x in ok])),
                     deadline_cut=int(sum(x["cut"] for x in ok)), median_iters_py=float(np.median([x["it_py"] for x in ok])), max_iters_py=int(max(x["it_py"] for x in ok)),
                     features=dict(pins=int(sum(x["n_pins"] > 0 for x in ok)), soft_pins=int(sum(x["n_soft"] > 0 for x in ok)), frozen=int(sum(x["n_frozen"] > 0 for x in ok)), pin_rot=int(sum(x["n_pinrot"] > 0 for x in ok)),
                                   frame_carry=int(sum(x["fc"] > 0 for x in ok)), hang=int(sum(x["carry_mode"] == 1 for x in ok)), room=int(sum(x["carry_mode"] == 2 for x in ok)), kscale=int(sum(x["kscale"] for x in ok)),
                                   bend_k=int(sum(x["bend_k"] for x in ok)), along=int(sum(x["along"] for x in ok)), no_share=int(sum(x["no_share"] for x in ok)), chest_free=int(sum(x["chest_free"] for x in ok)),
                                   frozen_root=int(sum(x["frozen_root"] for x in ok)), root_k=int(sum(x["root_k"] > 0 for x in ok)), no_drag=int(sum(not x["has_drag"] for x in ok))))
    print(name, json.dumps({k: v for k, v in RES[name].items() if k != "features"}), flush=True)
    RES[name]["rows"] = rows
json.dump(RES, open(out, "w"))
