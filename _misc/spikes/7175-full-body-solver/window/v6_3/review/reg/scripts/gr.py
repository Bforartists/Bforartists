"""gr.py -- <out> : prints the env, solver.solve_puppet.GRACEFUL and the graceful flag of a PuppetStaged made through the window's own R.make_solver("puppet") (env PUPPET_CODE = code dir)"""
import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/reg/scripts/rvlib"))
import rv
print("GR env PUPPET_TUNING=%r PUPPET_GRACEFUL=%r" % (os.environ.get("PUPPET_TUNING"), os.environ.get("PUPPET_GRACEFUL")), flush=True)
G = rv.init("plain", sys.argv[sys.argv.index("--") + 1])
import solver.solve_puppet as SP
sv = G["R"].make_solver("puppet", spring=1.0)
print("GR module", SP.__file__, flush=True)
print("GR GRACEFUL=%r  PuppetStaged.graceful=%r  window solver type=%s graceful=%r g_hold=%r g_share=%r" % (SP.GRACEFUL, sv.graceful, type(sv).__name__, getattr(G["PW"].CORE, "solver", None) and getattr(G["PW"].CORE.solver, "graceful", None), sv.g_hold, sv.g_share), flush=True)
