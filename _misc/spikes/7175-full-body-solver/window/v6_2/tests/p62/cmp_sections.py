"""V62: tests_headless.py of the final code against the v6.1 review final (rv61_final_*): per section, how many numeric leaves differ and by how much (largest absolute difference). usage: python cmp_sections.py <ref json> <new json>"""
import json, sys, collections
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
ref = dict(flat(json.load(open(sys.argv[1])))); new = dict(flat(json.load(open(sys.argv[2])))); sec = collections.defaultdict(lambda: [0, 0.0])
for k in ref:
    if k in new and isinstance(ref[k], (int, float)) and not isinstance(ref[k], bool) and isinstance(new[k], (int, float)):
        d = abs(ref[k] - new[k])
        if d > max(1e-6, 1e-6 * abs(ref[k])): s = k.split("/")[1]; sec[s][0] += 1; sec[s][1] = max(sec[s][1], d)
for s, (n, m) in sorted(sec.items()): print("%-34s %3d leaves differ, largest %.4g" % (s, n, m))
