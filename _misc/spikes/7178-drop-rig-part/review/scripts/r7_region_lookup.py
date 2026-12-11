"""R7: the region lookup under the mouse with region overlap (stand-in window, screen, area and regions; no window opened).
A 3D View area 1500 x 900 px: WINDOW region over the whole area (as with region overlap), asset shelf at the bottom
(height 120), shelf header above it (26), sidebar on the right (300), toolbar on the left (40), header on top (26).
args: <code dir> <out json>"""
import os, sys, types, json
code_dir, out_path = sys.argv[sys.argv.index("--") + 1:][:2]
sys.path.insert(0, code_dir)
import bfa_rig_drop as rd

def reg(t, x, y, w, h):
    return types.SimpleNamespace(type=t, x=x, y=y, width=w, height=h, data="rv3d")
regions = [reg('HEADER', 0, 874, 1500, 26), reg('TOOLS', 0, 146, 40, 728), reg('UI', 1200, 146, 300, 728),
           reg('ASSET_SHELF', 0, 0, 1500, 120), reg('ASSET_SHELF_HEADER', 0, 120, 1500, 26), reg('WINDOW', 0, 0, 1500, 900)]
win = types.SimpleNamespace(screen=types.SimpleNamespace(areas=[types.SimpleNamespace(type='VIEW_3D', regions=regions)]))
points = {"viewport centre": (700, 500), "over the asset shelf": (700, 60), "over the shelf header": (700, 130),
          "over the sidebar": (1350, 500), "over the toolbar": (20, 500), "over the header": (700, 885), "outside the area": (700, 950)}
res = {k: ("viewport" if rd.view3d_under_mouse(win, *p) else "none") for k, p in points.items()}
json.dump(dict(code=os.path.basename(os.path.dirname(code_dir)), lookup=res), open(out_path, "w"), indent=1)
print("R7", os.path.basename(os.path.dirname(code_dir)), res)
