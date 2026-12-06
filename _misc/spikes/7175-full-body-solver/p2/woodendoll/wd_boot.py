"""Wrapper: registers the key 'woodendoll' in rigio.RIGS at run time (rigio.py itself is not edited), then runs a shared script unchanged.
Run: bforartists.exe -b --factory-startup --disable-autoexec --python wd_boot.py -- <script in p2 or review2> <the script's own args...>
The file opened is the WORKING COPY p2/work/woodendoll.blend, never the library file."""
import sys, os, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(HERE); SP = os.path.dirname(P2)
sys.path.insert(0, P2); sys.path.insert(0, SP)
import rigio
rigio.RIGS["woodendoll"] = dict(path=os.path.join(P2, "work", "woodendoll.blend"), kind="blend")
i = sys.argv.index("--"); script = sys.argv[i + 1]
sys.argv = sys.argv[:i + 1] + sys.argv[i + 2:]
path = os.path.join(P2, script) if os.path.exists(os.path.join(P2, script)) else os.path.join(SP, "review2", script)
runpy.run_path(path, run_name="__main__")
