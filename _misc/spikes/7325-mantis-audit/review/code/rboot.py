# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325: enable Mantis from the existing patched copy of the audit folder, in this process only.
# Why a copy of the builder's helper: no bytecode may be written into the builder's folders (sys.dont_write_bytecode first),
# and the review must not depend on the builder's helper being right.
import os
import sys
import time
sys.dont_write_bytecode = True
import bpy

REVIEW = os.environ.get("REVIEW_DIR", "" + os.environ.get("RIG_WORK", ".") + "/7325_mantis_audit/review")
AUDIT = os.path.dirname(REVIEW)
REPO = os.environ.get("MANTIS_REPO", AUDIT + "/mantis_patched")
MODULE = "bl_ext.repos.mantis"


def enable():
    assert not bpy.app.online_access, "online access is on"
    t0 = time.perf_counter()
    repos = bpy.context.preferences.extensions.repos
    repo = next((r for r in repos if r.module == "repos"), None)
    if repo is None:
        repo = repos.new(name="repos", module="repos", custom_directory=REPO)
    repo.use_remote_url = False
    import addon_utils
    addon_utils.modules_refresh()
    mod = addon_utils.enable(MODULE, default_set=True, persistent=False, handle_error=None)
    if mod is None:
        raise RuntimeError("Mantis did not enable")
    return time.perf_counter() - t0


def disable():
    import addon_utils
    addon_utils.disable(MODULE, default_set=True)
