"""V61w: compare tests_headless.py output of v6.0 (reference) and v6.1: every boolean and string leaf, and numbers that differ by more than a tolerance (timings listed separately). usage: python cmp_hl.py <ref json> <new json> [out txt]"""
import json, sys
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
ref = dict(flat(json.load(open(sys.argv[1])))); new = dict(flat(json.load(open(sys.argv[2])))); out = []
TIM = ("ms", "time", "_s/", "sec", "fps", "ticks", "latency", "lag", "wall", "elapsed", "_t_", "settle", "polish", "median", "worst")
bs = [(k, ref[k], new.get(k)) for k in ref if isinstance(ref[k], (bool, str)) and ref[k] != new.get(k)]
only_ref = [k for k in ref if k not in new]; only_new = [k for k in new if k not in ref]
nums = [(k, ref[k], new[k]) for k in ref if k in new and isinstance(ref[k], (int, float)) and not isinstance(ref[k], bool) and isinstance(new[k], (int, float)) and abs(ref[k] - new[k]) > max(1e-6, 1e-6 * abs(ref[k]))]
tim = [x for x in nums if any(t in x[0].lower() for t in TIM)]; non = [x for x in nums if x not in tim]
out.append("leaves: ref %d new %d; boolean/string leaves that differ: %d; missing in new %d, only in new %d; numbers differing: %d (timing-like %d, other %d)" % (len(ref), len(new), len(bs), len(only_ref), len(only_new), len(nums), len(tim), len(non)))
for k, a, b in bs: out.append("BOOL/STR  %s: %r -> %r" % (k, a, b))
for k in only_ref[:60]: out.append("MISSING   " + k)
for k in only_new[:60]: out.append("ONLY NEW  " + k)
for k, a, b in non[:200]: out.append("NUMBER    %s: %r -> %r" % (k, a, b))
txt = "\n".join(out); print(txt)
if len(sys.argv) > 3: open(sys.argv[3], "w").write(txt)
