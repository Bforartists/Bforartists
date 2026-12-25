# Issue #7356: what should a piece inside another (eyeballs) or on top of another (clothes) get?
# Measures how rigid each piece stays under five ways of weighting it. Read-only.
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import native_repaired as nr
from measure_lib import bend, joint_list

out = {}


def piece_stats(points, edges, W, piece, arm, joints):
    """spread: largest difference of one bone's weight across the piece (0 = the piece moves rigidly
    or not at all). stretch: worst change of an edge length of the piece over all bends, percent."""
    w = W[piece]
    inside = np.isin(edges[:, 0], piece)
    e = edges[inside]
    rest = np.linalg.norm(points[e[:, 0]] - points[e[:, 1]], axis=1)
    worst = 0.0
    for j in joints:
        p = bend(points, W, arm, j)
        now = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1)
        worst = max(worst, float((np.abs(now - rest) / np.maximum(rest, 1e-9)).max()))
    names = deform_names(arm)
    main = {names[i]: round(float(x), 2) for i, x in enumerate(w.mean(0)) if x > 0.05}
    return dict(points=len(piece), spread=round(float(np.ptp(w, axis=0).max()), 3),
                stretch_pct=round(100 * worst, 2), mean_weights=main)


def read_parts(objs):
    pts, edges, pieces, base = [], [], [], 0
    for o in objs:
        part = nr._read_mesh(o)
        pts.append(part["world"].astype(np.float64))
        edges.append(part["edges"] + base)
        pieces += [p + base for p in part["pieces"]]
        base += len(part["world"])
    return np.vstack(pts), np.vstack(edges), pieces


for subj in ["head_stylized", "biped_heavy"]:
    objs, arm = load_subject(subj)
    order = [o.name for o in objs]
    Wsep = np.vstack(native(objs, arm)[0])
    pts, edges, pieces = read_parts(objs)
    joints = joint_list(subj, arm)
    if subj == "head_stylized":  # the bones an eye could be torn by
        near = [n for n in deform_names(arm) if any(k in n.lower() for k in ("lid", "jaw", "eye", "brow"))]
        joints = joints + near[:12]
    sep = [piece_stats(pts, edges, Wsep, p, arm, joints) for p in pieces]
    sep_keys = [pts[p].mean(0) for p in pieces]
    jobj, jarm = load_subject(subj, join=True)
    jpts, jedges, jpieces = read_parts(jobj)
    Wjoin = native(jobj, jarm)[0][0]
    nr.compute_weights(jobj, jarm, {"pieces": "always", "fill": True})
    Walways = read_weights(jobj[0], deform_names(jarm))
    r = {"joints": joints, "pieces": []}
    big = max(range(len(jpieces)), key=lambda i: len(jpieces[i]))
    for i, piece in enumerate(jpieces):
        # the same piece in the separate-object order, found by position
        key = jpts[piece].mean(0)
        k = min(range(len(sep_keys)), key=lambda q: np.linalg.norm(sep_keys[q] - key))
        entry = {"size": len(piece), "largest": i == big,
                 "own object, plain operator": sep[k],
                 "joined, plain operator": piece_stats(jpts, jedges, Wjoin, piece, jarm, joints),
                 "joined, every piece alone": piece_stats(jpts, jedges, Walways, piece, jarm, joints)}
        if i != big:
            Wn = Wjoin.copy()
            Wn[piece] = 0
            part = nr._read_mesh(jobj[0])
            nr._fill_from_surface([part], [Wn])
            entry["joined, from nearest surface"] = piece_stats(jpts, jedges, Wn, piece, jarm, joints)
            Wr = Wjoin.copy()
            Wr[piece] = Walways[piece].mean(0)
            entry["joined, rigid average"] = piece_stats(jpts, jedges, Wr, piece, jarm, joints)
            d = np.abs(Walways[piece] - Wjoin[piece]).max()
            entry["alone_vs_whole_max_diff"] = round(float(d), 4)
        r["pieces"].append(entry)
        print("@@P", subj, i, entry, flush=True)
    out[subj] = r
save_json("pieces.json", out)
