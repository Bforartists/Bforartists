import pickle, numpy as np, sys
for v in ("base","bothw"):
    res = pickle.load(open("../results/search_%s_L4.pkl" % v, "rb"))
    keys = list(res); M = np.array([res[k] for k in keys])   # (n_orders, 9)
    RIG = ["sky","rigify","mixamo","cartoon","bm_jack","bm_jill","mrb","doll","rain"]
    print("##", v, "orders", len(keys))
    tot = 0; rows = []
    for i, r in enumerate(RIG):
        tr = [j for j in range(9) if j != i]; sc = M[:, tr].sum(1); b = int(np.argmax(sc))
        # ties: among max, take the shortest order
        mx = sc.max(); cand = [k for k in range(len(keys)) if sc[k] == mx]; b = min(cand, key=lambda k: len(keys[k]))
        rows.append((r, M[b, i], keys[b], int(sc[b]))); tot += M[b, i]
    for r in rows: print("  LOO hold out %-8s picked %-45s train %d -> test %d" % (r[0], r[2], r[3], r[1]))
    print("  LOO total", tot, "of 198")
    # dev-trained -> held-out
    tr = [0,1,2]; te = [3,4,5,6,7,8]; sc = M[:, tr].sum(1); mx = sc.max(); cand = [k for k in range(len(keys)) if sc[k] == mx]; b = min(cand, key=lambda k: len(keys[k]))
    print("  dev-trained pick", keys[b], "dev", int(sc[b]), "held-out", M[b, te].tolist(), M[b, te].sum())
    # V0, V1 references on same table
    for name, order in (("V0", ()), ("V1 shape first", ("shape",))):
        k = order
        if k in res: print("  ", name, res[k], sum(res[k]))
    b = int(np.argmax(M.sum(1))); print("  in-sample best", keys[b], M[b].tolist(), int(M[b].sum()))
