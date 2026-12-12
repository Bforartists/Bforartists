# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""The 'launcher' of the headless runs: puts the kit and the shim on the path, imports native_shim (the one line a window launcher would have), then runs the target script as __main__.
usage (inside bforartists -b): --python run_with_shim.py -- <target script> [args of the target ...]   (the target sees sys.argv with its own args after '--', as if started directly)"""
import sys, os, runpy
A = sys.argv; i = A.index("--"); TARGET = A[i + 1]; sys.argv = A[:i + 1] + A[i + 2:]
WIN = os.environ["PUPPET_WIN"]
SHIM = os.environ.get("PUPPET_SHIM", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shim"))
for p in (WIN + "/code", WIN + "/code/solver", SHIM):
    if p not in sys.path: sys.path.insert(0, p)
import native_shim   # <- the one line (needs PUPPET_NATIVE=1|shadow in the environment, PUPPET_NATIVE_DIR for the folder of puppet_native.pyd)
runpy.run_path(TARGET, run_name="__main__")
