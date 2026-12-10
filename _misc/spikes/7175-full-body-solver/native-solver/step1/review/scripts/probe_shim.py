# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 probe (headless, after run_with_shim.py imported native_shim): is anything patched, which classes do the window's solvers get, what did the shim print.
-- <out json>"""
import sys, os, json
OUT = sys.argv[sys.argv.index("--") + 1]
import bpy, numpy as np
import native_shim as NS, solve_puppet as SP, puppet as pp, puppet_window as PW, automap
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
m = automap.auto_map(arm, meshes); mp = os.path.join(os.environ.get("TEMP", "."), "probe_map.json"); json.dump(m, open(mp, "w"))
C = PW.CORE; C.setup(mp, os.environ.get("TEMP", "."), mode="keep", solver="PUPPET")
st = C.solver; inn = st.inner(0); inn2 = st.inner(5, True)
C.set_solver("PRESS_E+") if hasattr(C, "set_solver") else None
bare = C.solver
res = dict(env=os.environ.get("PUPPET_NATIVE"), mode=NS.mode(), patched=NS._ST["patched"], native_err=NS._ST["native_err"], staged_init_is_original=getattr(SP.PuppetStaged.__init__, "_native_wrapped", False) is False,
           staged_class=type(st).__name__, inner_class=type(inn).__name__, inner2_class=type(inn2).__name__, bare_class=type(bare).__name__, shim_stats=NS.stats())
json.dump(res, open(OUT, "w"), indent=1, default=str); print("PROBE", json.dumps(res, default=str)[:600], flush=True)
