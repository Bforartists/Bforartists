# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1: compare tests_headless result jsons of the window (own code, not the builder's cmp_tests.py). Lists EVERY boolean / string entry that differs, grouped by test, for:
  0 vs 0 (two runs of the Python solver: the noise of the clock), 1 vs 1, 0 vs 1, 0 vs shadow, 0 vs patched-1. Numbers: count of differing entries and the largest differences of the entries that describe a pose (mm / deg).
usage: python cmp_hl_rvs.py <runs dir> <kind> <out.json>"""
import sys, os, json, glob, re
D, KIND, OUT = sys.argv[1:4]


def load(tag):
    f = glob.glob(os.path.join(D, tag, "headless_*.json"))
    return json.load(open(f[0])) if f else None


def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o


POSE = re.compile(r"(_mm|_deg|mm$|deg$|miss|jump|joint_mm|mesh_mm)", re.I)
TIMEY = re.compile(r"(ms|_s$|seconds|time|fps|tick|calls|substeps|iters|rounds|series)", re.I)


def cmp(a, b):
    fa = dict(flat(a)); fb = dict(flat(b)); flips = []; nd = 0; pose = []
    for k in fa:
        if k not in fb: continue
        x, y = fa[k], fb[k]
        if isinstance(x, bool) or isinstance(y, bool) or isinstance(x, str) or isinstance(y, str) or x is None or y is None:
            if x != y and not k.endswith("puppet_py_sha"): flips.append((k, x, y))
        elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
            if x != y:
                nd += 1
                if POSE.search(k) and not TIMEY.search(k.split("/")[-1]): pose.append((abs(x - y), k, x, y))
    pose.sort(reverse=True)
    return dict(only_in_one=len(set(fa) ^ set(fb)), flips=flips, n_flips=len(flips), numeric_differ=nd, pose_entries_differ=len(pose), pose_top=[(k, x, y) for d, k, x, y in pose[:12]])


tags = {t: "C_hl_%s_%s" % (KIND, t) for t in ("m0a", "m0b", "m1a", "m1b", "sh", "p1")}
R = {t: load(v) for t, v in tags.items()}
res = {}
for a, b in (("m0a", "m0b"), ("m1a", "m1b"), ("m0a", "m1a"), ("m0b", "m1b"), ("m0a", "sh"), ("m0a", "p1"), ("m1a", "p1")):
    if R[a] is None or R[b] is None: res[a + " vs " + b] = "missing"; continue
    res[a + " vs " + b] = cmp(R[a], R[b])
json.dump(res, open(OUT, "w"), indent=1, default=str)
for k, v in res.items():
    if isinstance(v, str): print(k, v); continue
    print("%s: %d flags differ, %d numbers differ (%d pose entries), %d entries only in one" % (k, v["n_flips"], v["numeric_differ"], v["pose_entries_differ"], v["only_in_one"]))
    for f in v["flips"]: print("    ", f)
