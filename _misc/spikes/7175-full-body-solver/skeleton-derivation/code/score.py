# Compare a derived skeleton.json with a hand-made truth.json.
# Run with any python 3 (no bpy needed):  python score.py --skeleton skeleton.json --truth truth.json [--out score.json]
# Matching: derived joint D is matched to truth joint T by the number of shared deform bones (greedy, one to one).
import json, argparse, sys


def load(a):
    sk = json.load(open(a.skeleton))
    tr = json.load(open(a.truth))
    return sk, tr


def score(sk, tr):
    D = {j['id']: j for j in sk['joints']}
    d_bones = {j['id']: set(b['name'] for b in j['bones']) for j in sk['joints']}
    d_main = {j['id']: j['main_bone'] for j in sk['joints']}
    T = {j['id']: j for j in tr['joints']}
    t_bones = {j['id']: set(j['bones']) for j in tr['joints']}
    # greedy matching by overlap
    pairs = []
    for d, bs in d_bones.items():
        for t, ts in t_bones.items():
            ov = len(bs & ts)
            if ov:
                # a shared main bone is worth more than shared riders
                bonus = 0.5 if (d_main[d] == T[t]['main']) else 0.0
                pairs.append((ov + bonus, d, t))
    pairs.sort(key=lambda x: -x[0])
    d2t, t2d = {}, {}
    for _, d, t in pairs:
        if d in d2t or t in t2d:
            continue
        # require that the truth main bone or the derived main bone lies in the other set
        if T[t]['main'] in d_bones[d] or d_main[d] in t_bones[t] or len(d_bones[d] & t_bones[t]) * 2 >= min(len(d_bones[d]), len(t_bones[t])):
            d2t[d] = t
            t2d[t] = d
    matched = len(d2t)
    missing = [t for t in T if t not in t2d]
    extra = [d for d in D if d not in d2t]

    # wrong parents: nearest matched ancestor of the derived joint should be the truth parent
    def matched_ancestor(d):
        p = D[d]['parent']
        while p >= 0 and p not in d2t:
            p = D[p]['parent']
        return d2t.get(p) if p >= 0 else None
    wrong_parent = []
    for d, t in d2t.items():
        got = matched_ancestor(d)
        want = T[t]['parent']
        # if the truth parent is missing in the derived skeleton, accept its nearest present ancestor
        w = want
        while w is not None and w not in t2d:
            w = T[w]['parent']
        if got != w:
            wrong_parent.append(dict(truth=t, derived=D[d]['main_bone'], derived_parent=got, truth_parent=want))
    # bone assignment
    bone_truth = {}
    for t, j in T.items():
        for b in j['bones']:
            bone_truth[b] = t
    truth_ign = {i['bone'] for i in tr['ignored']}
    bone_der = {}
    for d, j in D.items():
        for b in j['bones']:
            bone_der[b['name']] = d
    der_ign = {i['bone'] for i in sk['ignored']}
    cnt = dict(correct=0, wrong_joint=0, truth_joint_but_derived_ignored=0, truth_ignored_but_derived_joint=0,
               ignored_agree=0, truth_joint_not_in_derived=0)
    wrong_list = []
    for b, t in bone_truth.items():
        if b in bone_der:
            if d2t.get(bone_der[b]) == t:
                cnt['correct'] += 1
            else:
                cnt['wrong_joint'] += 1
                wrong_list.append((b, T[t]['id'], D[bone_der[b]]['main_bone']))
        elif b in der_ign:
            cnt['truth_joint_but_derived_ignored'] += 1
            wrong_list.append((b, T[t]['id'], 'IGNORED'))
        else:
            cnt['truth_joint_not_in_derived'] += 1
    for b in truth_ign:
        if b in bone_der:
            cnt['truth_ignored_but_derived_joint'] += 1
        elif b in der_ign:
            cnt['ignored_agree'] += 1
    nb_truth = len(bone_truth)
    res = dict(truth_joints=len(T), derived_joints=len(D), matched=matched, missing=len(missing), extra=len(extra),
               wrong_parent=len(wrong_parent),
               parent_correct_of_matched=matched - len(wrong_parent),
               truth_bones_assigned_to_joints=nb_truth, bones=cnt,
               bones_correct_pct=100.0 * cnt['correct'] / max(nb_truth, 1),
               joint_recall_pct=100.0 * matched / max(len(T), 1),
               joint_precision_pct=100.0 * matched / max(len(D), 1),
               missing_joints=[T[t]['id'] for t in missing],
               extra_joints=[D[d]['main_bone'] for d in extra],
               wrong_parent_detail=wrong_parent,
               wrongly_attached_bones=wrong_list)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--skeleton', required=True)
    ap.add_argument('--truth', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    sk, tr = load(a)
    r = score(sk, tr)
    s = json.dumps(r, indent=1)
    if a.out:
        open(a.out, 'w').write(s)
    brief = {k: r[k] for k in ('truth_joints', 'derived_joints', 'matched', 'missing', 'extra', 'wrong_parent',
                               'bones', 'bones_correct_pct', 'joint_recall_pct', 'joint_precision_pct')}
    print(json.dumps(brief))
    print('missing:', r['missing_joints'])
    print('extra:', r['extra_joints'])
    for w in r['wrong_parent_detail']:
        print('wrong parent:', w)
    for w in r['wrongly_attached_bones'][:40]:
        print('wrong bone:', w)


if __name__ == '__main__':
    main()
