# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H4: the cut leg built with the trial fix of hfix.py (the aligned-bone pass extended to orientation and aim relations), then the same analysis as H3.
Result in results/h4_leg_fix.json."""
import sys, os, runpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rc, hfix
hfix.install()
os.environ["H3OUT"] = "h4_leg_fix.json"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "h3_leg.py"), run_name="__main__")
print("NREL", len(hfix.REL), sum(len(v) for v in hfix.REL.values()))
