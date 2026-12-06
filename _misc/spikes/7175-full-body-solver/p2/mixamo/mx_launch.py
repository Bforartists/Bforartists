"""Launcher: registers the key 'mixamo' in rigio.RIGS (without editing the shared file), then runs a shared p2 script unchanged.
Run: bforartists.exe -b --factory-startup --disable-autoexec --python mx_launch.py -- <p2 script name> <script args...>
Same FBX importer call as plainskel (import_scene.fbx with filepath only, defaults)."""
import sys, os, runpy
P2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, P2); sys.path.insert(0, os.path.dirname(P2))
import rigio
rigio.RIGS["mixamo"] = dict(path=r"D:\LIBRARY\RIGS\Mixamo\xbot.fbx", kind="fbx")
i = sys.argv.index("--"); script = sys.argv[i + 1]
sys.argv = sys.argv[:i + 1] + sys.argv[i + 2:]
runpy.run_path(os.path.join(P2, script), run_name="__main__")
