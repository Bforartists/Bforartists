"""Review 3: run the unchanged run_rig.py on mixamo with one change in memory only: the ankle flexion limit (foot, x of the
rotation vector) widened from +-0.8 to +-1.2 rad. Shared files are not edited.
Run: bforartists.exe -b --factory-startup --disable-autoexec --python rv3_launch_ankle.py -- <key> full <out json>"""
import sys, os, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); SP = os.path.dirname(os.path.dirname(os.path.dirname(HERE))); P2 = os.path.join(SP, "p2")
sys.path.insert(0, P2); sys.path.insert(0, SP)
import rigio, skel
rigio.RIGS["mixamo"] = dict(path=r"D:\LIBRARY\RIGS\Mixamo\xbot.fbx", kind="fbx")
lo, hi = skel.LIMITS["foot"]
skel.LIMITS["foot"] = ([-1.2] + list(lo[1:]), [1.2] + list(hi[1:]))
print("foot limits now", skel.LIMITS["foot"])
runpy.run_path(os.path.join(P2, "run_rig.py"), run_name="__main__")
