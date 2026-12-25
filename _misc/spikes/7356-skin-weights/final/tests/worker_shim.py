# What it is: the bench's own scene builder without its command line, for tests (issue #7356).
# Must never: save .blend files. The function is read from bench2/worker.py, which is not changed.
import os
import bpy
from benchlib import cases as C, skeleton as SK

_text = open(os.path.join(os.path.dirname(C.__file__), os.pardir, "worker.py"), encoding="utf-8").read()
_part = _text[_text.index("def _faces_for_file"):_text.index("def state(")]
exec(_part)
scene = build_scene
