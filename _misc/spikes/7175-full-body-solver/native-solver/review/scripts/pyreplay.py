"""REVIEW: Python side checks, outside Bforartists, with Bforartists' own Python.
  check   <out.json> <stride> <nsd...>      replay every <stride>-th call from the arrays and test BIT identity with the result recorded inside Bforartists
  perturb <out_dir> <n_per_file> <nsd...>   make perturbed copies of n calls per file (drag target +1 mm, or one start rotation +0.002 rad when there is no drag),
                                            solve them in Python, write <out_dir>/<name>_pert.nsd (the C++ input) and <name>_pert_py.npz (the Python result)
The solver is rebuilt with the builder's nspack.build_* (that mapping is what is under test); comparisons are the review's own."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.environ["NS_WORK"] + "/scripts"); sys.path.insert(0, os.environ["PUPPET_CODE"] + "/solver")
sys.dont_write_bytecode = True
from rnsd import read_nsd, write_nsd, rot_deg
import nspack, solve_puppet as SP
from skel_gen import SkelGen


def setup(path):
    recs = read_nsd(path); hdr = recs[0][1]; nspack.set_globals(SP, hdr)
    skels = {int(d["sid"]): nspack.build_skeleton(SkelGen, d) for k, d in recs if k == 1}
    return recs, hdr, skels


def solve_rec(skels, d):
    S = skels[int(d["sid"])]; sol = nspack.build_solver(SP, S, d); args, kw = nspack.build_args(SP, d); return sol.solve(*args, **kw)


mode = sys.argv[1]
if mode == "check":
    out, stride, files = sys.argv[2], int(sys.argv[3]), sys.argv[4:]; RES = {}
    for f in files:
        recs, hdr, skels = setup(f); calls = [d for k, d in recs if k == 2]; n = 0; nbit = 0; worst = 0.0; itd = 0
        for q in range(0, len(calls), stride):
            d = calls[q]; o = solve_rec(skels, d); n += 1
            bit = np.array_equal(o.P, d["o.P"]) and np.array_equal(o.W, d["o.W"]) and np.array_equal(o.rv, d["o.rv"]) and np.array_equal(o.root, d["o.root"])
            nbit += bit; worst = max(worst, float(np.abs(o.P - d["o.P"]).max())); itd += int(o.iters != int(d["o.iters"]))
        RES[os.path.basename(f)] = dict(sampled=n, bit_identical=nbit, max_abs_P_diff=worst, iter_differs=itd); print(os.path.basename(f), RES[os.path.basename(f)], flush=True)
    json.dump(RES, open(out, "w"), indent=1)
elif mode in ("perturb", "perturbpin"):
    PIN_MODE = mode == "perturbpin"
    od, nper, files = sys.argv[2], int(sys.argv[3]), sys.argv[4:]; rng = np.random.default_rng(12345); os.makedirs(od, exist_ok=True)
    for f in files:
        recs, hdr, skels = setup(f); K = float(hdr["K"].item()); calls = [(i, d) for i, (k, d) in enumerate(recs) if k == 2 and "unsupported" not in d]
        pick = sorted(rng.choice(len(calls), size=min(nper, len(calls)), replace=False))
        newrecs = [r for r in recs if r[0] in (0, 1)]; pyres = dict(idx=[], P=[], W=[], rv=[], root=[], iters=[], P0=[], W0=[], kind=[])
        for q in pick:
            i, d = calls[q]; d2 = {k: v.copy() for k, v in d.items()}
            if PIN_MODE and int(d2["n_pins"].item()) > 0:  # perturbpin: one pin target +1 mm
                p_ = int(rng.integers(int(d2["n_pins"].item()))); v = rng.normal(size=3); v /= np.linalg.norm(v); d2["pins_xyz"] = d2["pins_xyz"].copy(); d2["pins_xyz"][p_] += v * 1e-3 * K; kind = 2
            elif PIN_MODE:  # no pin: the start rotation of one ball joint
                S = skels[int(d2["sid"])]; j = int(rng.choice([j for j in S.dof_joints if not S.is_hinge[j]])); a = int(rng.integers(3)); d2["rv"] = d2["rv"].copy(); d2["rv"][j, a] += 0.002; kind = 1
            elif bool(d2["has_drag"]):
                v = rng.normal(size=3); v /= np.linalg.norm(v); d2["drag_xyz"] = d2["drag_xyz"] + v * 1e-3 * K; kind = 0
            else:
                S = skels[int(d2["sid"])]; j = int(rng.choice([j for j in S.dof_joints if not S.is_hinge[j]])); a = int(rng.integers(3)); d2["rv"] = d2["rv"].copy(); d2["rv"][j, a] += 0.002; kind = 1
            o = solve_rec(skels, d2); newrecs.append((2, d2))
            for k_, v_ in (("idx", q), ("P", o.P), ("W", o.W), ("rv", o.rv), ("root", o.root), ("iters", o.iters), ("P0", d["o.P"]), ("W0", d["o.W"]), ("kind", kind)): pyres[k_].append(v_)
        b = os.path.basename(f)[:-4]; write_nsd(os.path.join(od, b + "_pert.nsd"), newrecs)
        np.savez(os.path.join(od, b + "_pert_py.npz"), K=K, **{k: np.array(v) for k, v in pyres.items()}); print(b, "perturbed", len(pick), flush=True)
