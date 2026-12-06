import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigio import open_rig, args
open_rig(args()[0])
for t in bpy.data.texts:
    if t.name.lower() in ("license", "readme.txt", "text") and len(t.lines) < 20:
        print("TEXT", t.name, "|", " / ".join(l.body for l in t.lines)[:600])
