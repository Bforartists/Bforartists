import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p60"))
import cProfile, pstats, io, runpy
sys.argv = [sys.argv[0], "--", sys.argv[sys.argv.index("--")+1], "LAYER", "plain", "tag=prof"]
pr = cProfile.Profile(); pr.enable()
try: runpy.run_path((__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p60/tB.py"), run_name="__main__")
finally:
    pr.disable(); s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(28); print("PROF\n" + s.getvalue()[:6000])
