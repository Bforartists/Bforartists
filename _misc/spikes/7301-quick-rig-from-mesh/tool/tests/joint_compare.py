"""joint_compare.py - R1 joint placement before/after place_junctions: python joint_compare.py <tag_before> <tag_after> -> table (truth radii)."""
import json, sys, numpy as np
W = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/7301_quick_rig/results/'
a = json.load(open(W + sys.argv[2] + '/scores.json')); b = json.load(open(W + sys.argv[1] + '/scores.json'))
allb, alla = [], []
print('| mesh | truth junctions | before: median / max (truth radii) | after: median / max | within 1 radius before -> after |')
print('|---|---|---|---|---|')
for n in sorted(a):
    if n.startswith('_'):
        continue
    ea, eb = a[n]['joint_err'], b[n]['joint_err']
    if not ea:
        continue
    allb += eb; alla += ea
    print('| %s | %d | %.2f / %.2f | %.2f / %.2f | %.2f -> %.2f |' % (n, len(ea), np.median(eb), max(eb), np.median(ea), max(ea), np.mean(np.array(eb) <= 1), np.mean(np.array(ea) <= 1)))
print('| **all %d junctions** | | median %.2f, mean %.2f | median %.2f, mean %.2f | %.2f -> %.2f |' % (len(alla), np.median(allb), np.mean(allb), np.median(alla), np.mean(alla), np.mean(np.array(allb) <= 1), np.mean(np.array(alla) <= 1)))
