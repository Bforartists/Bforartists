# SPDX-License-Identifier: GPL-2.0-or-later
"""Scans the console logs of every live window (logs\\win_*.out.txt and .err.txt, rvfix\\logs\\win_*) for Traceback, ValueError, KeyError, AttributeError, TypeError,
RuntimeError and 'Error:' lines. Plain Python. Usage: python scan_logs.py"""
import glob, os, re, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pat = re.compile(r"Traceback|ValueError|KeyError|AttributeError|TypeError|RuntimeError|ReferenceError|NameError|Error:")
files = sorted(glob.glob(os.path.join(W, "logs", "win_*")) + glob.glob(os.path.join(W, "rvfix", "logs", "win_*")))
bad = {}
for f in files:
    try:
        lines = open(f, errors="replace").read().splitlines()
    except OSError:
        continue
    hits = [l for l in lines if pat.search(l)]
    if hits:
        bad[f] = hits
print("logs scanned:", len(files), "with error lines:", len(bad))
for f, h in bad.items():
    print(os.path.relpath(f, W), len(h), h[0][:140])
sys.exit(1 if bad else 0)
