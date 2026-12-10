"""R55 (item 3): sidebar order and folding of the Notes box, with a recording stand-in for the layout (no window in -b).
bforartists -b <copy> --python q3_sidebar.py -- <code dir> <kind> <out dir> <tag>"""
import sys, os, json, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = r5.init(CODE, KIND, OUT, register=True); C, R, S, J, PW = G["C"], G["R"], G["S"], G["J"], G["PW"]
class Lay:
    def __init__(self, log, tag="root"): self.log = log; self.tag = tag; self.enabled = True; self.use_property_split = True
    def label(self, text="", **k): self.log.append(("label", self.tag, text))
    def prop(self, data, name, text=None, **k): self.log.append(("prop", self.tag, name))
    def operator(self, idname, text="", **k): self.log.append(("operator", self.tag, text or idname)); return types.SimpleNamespace(what="", joint="")
    def separator(self, **k): pass
    def box(self): return Lay(self.log, "box")
    def column(self, **k): return Lay(self.log, self.tag)
    def row(self, **k): return Lay(self.log, self.tag)
ctx = types.SimpleNamespace(window_manager=bpy.context.window_manager, scene=bpy.context.scene, workspace=None)
PW.tool_active = lambda c: True
def draw():
    log = []; pan = PW.VIEW3D_PT_puppet_w5; self_ = types.SimpleNamespace(layout=Lay(log)); pan.draw(self_, ctx); return log
long_notes = ("note line one two three four five six seven eight nine. " * 40)
res = {}
for name, notes in (("long notes (>8 lines)", long_notes), ("short notes (<=8 lines)", "Pin the feet with P and O.")):
    C.notes = notes; C.label = "demo"; C.notes_open = None; C.pins = {}; C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC")
    n_lines = len(PW._wrap(notes, 38)); P = bpy.context.window_manager.puppet_w5
    log = draw(); kinds = [(k, t) for k, tag, t in log]
    idx = lambda pred: next((i for i, (k, t) in enumerate(kinds) if pred(k, t)), None)
    i_sw = idx(lambda k, t: k == "prop" and t == "pin_loc"); i_pins = idx(lambda k, t: k == "label" and str(t).startswith("Pins and locks")); i_notes = idx(lambda k, t: k == "prop" and t == "notes_open")
    nlab = sum(1 for k, tag, t in log if tag == "box" and k == "label" and i_notes is not None and t in PW._wrap(notes, 38))
    r = dict(sidebar_note_lines=n_lines, default_open=bool(P.notes_open), index_joint_switches=i_sw, index_pin_list=i_pins, index_notes_box=i_notes, notes_box_is_last=(i_notes == max(i for i, (k, t) in enumerate(kinds) if k in ("prop",)) or i_notes > i_pins),
             note_lines_drawn_when_default=nlab)
    P.notes_open = not P.notes_open; log2 = draw(); r["after_click_open=%s: note lines drawn" % P.notes_open] = sum(1 for k, tag, t in log2 if tag == "box" and k == "label" and t in PW._wrap(notes, 38))
    res[name] = r; print(TAG, name, json.dumps(r), flush=True)
r5.dumpj("q3_sidebar_%s_%s.json" % (KIND, TAG), res)
bpy.ops.wm.quit_blender()
