# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare two tests_headless result jsons: every boolean / string result must be equal; numeric entries are reported (max abs and relative diff). Timing / speed dependent entries are listed apart:
anything whose key says pending, stopped_early, ticks, *_ms*, seconds, series (length depends on how many settle ticks the speed allows), cap, forced_flag, all_were_pending.
usage: cmp_tests.py a.json b.json [out.json]"""
import json, sys, re
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
TIMING = re.compile(r"pending|stopped_early|tick|_ms|ms_|seconds|_s$|time|series|cap|forced_flag|default_flags|n_substeps|substeps|iters|rounds|calls|fps|speed|latency|release/", re.I)
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
fa = dict(flat(a)); fb = dict(flat(b)); only = sorted(set(fa) ^ set(fb))
same = 0; boolstr_diff = []; boolstr_timing = []; num = []; nonnum_only = []
for k in fa:
    if k not in fb: continue
    x, y = fa[k], fb[k]
    if isinstance(x, (int, float)) and not isinstance(x, bool) and isinstance(y, (int, float)) and not isinstance(y, bool):
        if x == y: same += 1
        else: num.append((k, x, y))
    elif x == y: same += 1
    else: (boolstr_timing if TIMING.search(k) else boolstr_diff).append((k, x, y))
out = dict(entries_a=len(fa), entries_b=len(fb), equal=same, only_in_one=len(only), only_in_one_examples=only[:8], bool_or_string_diffs_non_timing=boolstr_diff, bool_or_string_diffs_timing_flags=boolstr_timing, numeric_diffs=len(num))
rel = []
for k, x, y in num:
    d = abs(x - y); rel.append((d, k, x, y))
rel.sort(reverse=True); out["numeric_top"] = [(k, x, y) for d, k, x, y in rel[:15]]
print(json.dumps({k: (v if k != "bool_or_string_diffs_timing_flags" else len(v)) for k, v in out.items()}, indent=1, default=str))
if len(sys.argv) > 3: json.dump(out, open(sys.argv[3], "w"), indent=1, default=str)
