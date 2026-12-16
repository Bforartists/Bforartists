# SPDX-License-Identifier: GPL-3.0-or-later
# Spike #7325 helper: enable the Mantis add-on from a private extension repository folder
# inside the work folder, in this process only. Why: the brief allows Mantis only in
# processes we start, never in the real user settings. Factory startup + private
# BLENDER_USER_RESOURCES keep everything local; the repo is a plain local folder, no network.
import os
import sys
import time

import bpy

WORK = os.environ.get("MANTIS_WORK", "" + os.environ.get("RIG_WORK", ".") + "/7325_mantis_audit")
REPO_DIR = os.environ.get("MANTIS_REPO")
MODULE = "bl_ext.repos.mantis"


def enable(repo_dir=None, verbose=True):
    """Register a local repo (named 'repos') and enable Mantis from it. Returns seconds taken."""
    repo_dir = repo_dir or REPO_DIR or os.path.join(WORK, "ext_repo")
    t0 = time.perf_counter()
    if bpy.app.online_access:
        raise RuntimeError("online access is on: run with --offline-mode")
    repos = bpy.context.preferences.extensions.repos
    repo = None
    for r in repos:
        if r.module == "repos":
            repo = r
    if repo is None:
        repo = repos.new(name="repos", module="repos", custom_directory=repo_dir)
    repo.use_remote_url = False
    import addon_utils
    # make Blender rescan so the extension is visible
    addon_utils.modules_refresh()
    mod = addon_utils.enable(MODULE, default_set=True, persistent=False, handle_error=None)
    dt = time.perf_counter() - t0
    if verbose:
        print("MANTIS enable:", mod is not None, "in %.2f s" % dt, "repo:", repo.directory)
    if mod is None:
        raise RuntimeError("Mantis did not enable")
    return dt


def disable():
    import addon_utils
    addon_utils.disable(MODULE, default_set=True)
    print("MANTIS disabled; module loaded:", MODULE in sys.modules)
