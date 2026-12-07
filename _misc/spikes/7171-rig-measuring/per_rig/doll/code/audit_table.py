import json, exp, truth as TR
dump = json.load(open('../results/rigdump.json')); B = {b['name']: b for b in dump['bones']}
d = exp.load('doll'); tr, _ = TR.load('doll')
RB = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio"
r0 = exp.run(exp.order_rank(exp.V0), rigs=['doll'])['doll']['rows']; r1 = exp.run(exp.order_rank(exp.V1), rigs=['doll'])['doll']['rows']; rR = exp.run(exp.order_rank(RB), rigs=['doll'])['doll']['rows']
lines = ["| joint | truth bone | truth control | truth ctrl: axes 1:1 at own head / own pivot mm / shape / visible | frozen pick | v2 pick | rule R pick |", "|---|---|---|---|---|---|---|"]
for i, j in enumerate(TR.JOINTS):
    t = tr[j]; tc = t['ctrl']; b = t['bone']
    if b not in d['analysis']['fk']: continue
    if r0[i]['virtual']: lines.append("| %s | %s | none (no bone of its own) | - | - | - | - |" % (j, b)); continue
    f = [x for x in d['analysis']['fk'][b]['allfeats'] if x['ctrl'] == tc]
    if f:
        x = min(f, key=lambda x: (x['mixed'], x['pivot'], x['pivotv'])); info = "%d of 3 / %.1f / %s / %s" % (x['nchan'], x['pivotv'] * 1000, 'yes' if x['shape'] == 0 else 'no', 'yes' if not B[tc]['hide'] else 'no')
    else: info = "does not qualify"
    lines.append("| %s | %s | %s | %s | %s%s | %s%s | %s%s |" % (j, b, tc, info, r0[i]['measured_ctrl'], '' if r0[i]['A'] else ' (X)', r1[i]['measured_ctrl'], '' if r1[i]['A'] else ' (X)', rR[i]['measured_ctrl'], '' if rR[i]['A'] else ' (X)'))
open('../results/audit_table.md', 'w').write("\n".join(lines))
print("\n".join(lines))
