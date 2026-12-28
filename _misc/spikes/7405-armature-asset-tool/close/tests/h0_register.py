# SPDX-License-Identifier: GPL-2.0-or-later
"""The add-on turns on and off twice and leaves nothing behind: runs the add-on's own test (its old import of a helper that does not exist failed before the test ran)."""
import os, sys, runpy
sys.dont_write_bytecode = True
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.environ.get("RV_ADDON") or W
runpy.run_path(os.path.join(ADDON, "bfa_rigging", "tests", "test_register.py"), run_name="__main__")
