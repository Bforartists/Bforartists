# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 (finding 9): the one extra --python script a launcher needs to switch the native solver on. It must come BEFORE the window's own script on the command line:
    bforartists --factory-startup <rig copy> --python <step1>\\shim\\native_boot.py --python <window>\\code\\launch_user.py -- ...
It puts the window's kit (PUPPET_NATIVE_CODE, default: <window>\\code) and the shim on sys.path and imports native_shim, which reads PUPPET_NATIVE (0 | 1 | shadow), PUPPET_NATIVE_DIR (folder of
puppet_native.pyd), PUPPET_NATIVE_LOG, PUPPET_NATIVE_BUDGET. Any failure prints one line and leaves the window exactly as without this script."""
import os, sys
try:
    here = os.path.dirname(os.path.abspath(__file__))
    code = os.environ.get("PUPPET_NATIVE_CODE", "")
    for p in (code, os.path.join(code, "solver") if code else "", os.environ.get("PUPPET_SHIM", here)):
        if p and p not in sys.path: sys.path.insert(0, p)
    import native_shim  # noqa: F401  (patches the solver factory if PUPPET_NATIVE is 1 or shadow; does nothing for 0 / unset)
except Exception as e:
    print("native_boot: native solver not switched on (%s: %s); the window runs the Python solver" % (type(e).__name__, e), flush=True)
