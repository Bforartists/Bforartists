# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H10: H2 (the refit cases on the reviewer's parts and the hand arm) run again with the trial fix of hfix.py installed: does the fix change anything where H2 was
clean, and does it remove the broken aim relations (neck eyes, wing)? Result in results/h10_refit_fix.json."""
import sys, os, runpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rc, hfix
hfix.install()
os.environ["H2OUT"] = "h10_refit_fix.json"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "h2_refit.py"), run_name="__main__")
