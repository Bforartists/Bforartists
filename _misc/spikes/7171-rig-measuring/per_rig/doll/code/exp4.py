import exp, itertools, time, json
feats = ["ik","carry","pivot","mixed","shape","dof"]
tail = "nmoved,nall,depth,state,pivotv,ratio"
t0=time.time(); rows=[]
for p in itertools.permutations(feats):
    o = ",".join(p)+","+tail
    out = exp.run(exp.order_rank(o))
    rows.append((sum(x["A"] for x in out.values()), ",".join(p), {k: x["A"] for k,x in out.items()}))
rows.sort(key=lambda r:-r[0])
print("time", time.time()-t0)
for r in rows[:12]: print(r[0], r[1], r[2])
print("...")
for r in rows[-3:]: print(r[0], r[1], r[2])
import statistics
print("median", statistics.median(r[0] for r in rows), "n", len(rows))
# rank of B
for i,r in enumerate(rows):
    if r[1]=="ik,carry,pivot,mixed,shape,dof": print("B rank", i, r[0])
json.dump(rows, open("D:/bfa_spikes_work/7171-measure/per_rig/doll/results/perm_grid.json","w"))
