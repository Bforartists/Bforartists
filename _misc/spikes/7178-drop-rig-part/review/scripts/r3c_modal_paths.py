"""R3c: the modal event paths with a stand-in operator (no window): Esc, right button, release / click confirm in both
modes, pass-through, and that every ending path removes the drop handler. Run on the original and the patched copy.
args: <code dir> <out json>"""
import os, sys, types, json
code_dir, out_path = sys.argv[sys.argv.index("--") + 1:][:2]
sys.path.insert(0, code_dir)
import bpy
import bfa_rig_drop as rd
Op = rd.BFA_RIG_OT_drop_part

def make(release_mode):
    f = types.SimpleNamespace(release_mode=release_mode, state={"kind": "outside"}, defn=dict(names=[]), reports=[])
    f.session = rd.DropSession(); f.session.begin(None)
    f.update = lambda c, e: None
    f.report = lambda lvl, msg: f.reports.append(msg)
    f.cancel_drop = lambda c: Op.cancel_drop(f, c)
    f.confirm = lambda c: Op.confirm(f, c)
    if hasattr(Op, "_modal"):
        f._modal = lambda c, e: Op._modal(f, c, e)
    return f

def ev(t, v):
    return types.SimpleNamespace(type=t, value=v, mouse_x=0, mouse_y=0)

cases = [("release mode, ESC", True, [("ESC", "PRESS")]), ("release mode, right button", True, [("RIGHTMOUSE", "PRESS")]),
         ("release mode, left release (nothing under the mouse)", True, [("LEFTMOUSE", "RELEASE")]),
         ("release mode, left press is ignored", True, [("LEFTMOUSE", "PRESS")]),
         ("click mode, left release is ignored", False, [("LEFTMOUSE", "RELEASE")]),
         ("click mode, left press confirms (nothing under the mouse)", False, [("LEFTMOUSE", "PRESS")]),
         ("wheel passes through", True, [("WHEELUPMOUSE", "PRESS")]), ("mouse move", True, [("MOUSEMOVE", "NOTHING")])]
res = {}
for name, mode, evs in cases:
    f = make(mode)
    rets = [sorted(Op.modal(f, bpy.context, ev(t, v))) for t, v in evs]
    res[name] = dict(returns=rets, handlers_left=len(rd._session_handles), reports=f.reports)
    f.session.end()
json.dump(res, open(out_path, "w"), indent=1)
print("R3c", os.path.basename(os.path.dirname(code_dir)))
for k, v in res.items():
    print("  %-58s %s" % (k, v))
