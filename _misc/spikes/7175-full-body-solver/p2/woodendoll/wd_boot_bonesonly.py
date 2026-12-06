"""Same as wd_boot.py, but key 'woodendoll_b0' whose overrides hold only the deform-bone fixes (the minimum so the skeleton is complete);
every control stays as the guesser chose it. Gives the error before the control overrides. Output file names use the key woodendoll_b0."""
import sys, os, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(HERE); SP = os.path.dirname(P2)
sys.path.insert(0, P2); sys.path.insert(0, SP)
import rigio, overrides
rigio.RIGS["woodendoll_b0"] = dict(path=os.path.join(P2, "work", "woodendoll.blend"), kind="blend")
overrides.OVERRIDES["woodendoll_b0"] = dict(bone=overrides.OVERRIDES["woodendoll"]["bone"])
i = sys.argv.index("--"); script = sys.argv[i + 1]
sys.argv = sys.argv[:i + 1] + sys.argv[i + 2:]
runpy.run_path(os.path.join(P2, script), run_name="__main__")
