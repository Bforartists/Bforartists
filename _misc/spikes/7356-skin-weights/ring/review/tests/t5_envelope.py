# What it is: measured, dragged or default? (issue #7356 review) What the editor does to envelope radii by itself, and
#   how well the rule "not a default, not equal to the measurement = dragged" works. Must never: save outside tmp.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
def rig(L=1.0, r=.25):
    reset(); V, F = tube((-2*L,0,0),(2*L,0,0),r*L,24,80); ob = mesh("tube",V,F); arm = armature([("a",(-2*L,0,0),(-1*L,0,0)),("b",(-1*L,0,0),(0,0,0)),("c",(0,0,0),(L,0,0)),("d",(L,0,0),(2*L,0,0))])
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT"); e = arm.data.edit_bones
    for x, y in ("ba","cb","dc"): e[x].parent = e[y]; e[x].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT"); return ob, arm
R = lambda arm: {b.name: (round(b.head_radius,4), round(b.tail_radius,4)) for b in arm.data.bones}
def edit(arm, fn):
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT"); fn(arm.data.edit_bones); bpy.ops.object.mode_set(mode="OBJECT")
ob, arm = rig(); print("defaults of bones made by script (head, tail):", R(arm))
ring_heat.compute_weights([ob], arm, {}); print("after a full run:", R(arm))
def longer(e): e["d"].tail = (3, 0, 0)
edit(arm, longer); print("tail of d moved by script:", R(arm)["d"])
def grab(e):
    for b in e: b.select = b.select_head = b.select_tail = False
    e["c"].select_tail = True; e["d"].select_head = True
    try: print("   transform says", bpy.ops.transform.translate(value=(.4,0,0)))
    except Exception as x: print("   transform not possible headless:", str(x)[:90])
edit(arm, grab); print("joint c/d grabbed 0.4 along the limb:", R(arm))
# siblings on one tip
reset(); arm = armature([("p",(0,0,0),(1,0,0)),("x",(1,0,0),(2,.3,0)),("y",(1,0,0),(2,-.3,0))])
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT"); e = arm.data.edit_bones
for n in "xy": e[n].parent = e["p"]; e[n].use_connect = True
bpy.ops.object.mode_set(mode="OBJECT"); arm.data.bones["x"].head_radius = .3; arm.data.bones["p"].tail_radius = .2; arm.data.bones["y"].head_radius = .2
print("two connected children, rings 0.3 and 0.2:", R(arm))
def touch(e): e["p"].tail_radius = e["p"].tail_radius
edit(arm, touch); print("  after the parent's tail radius is touched in Edit Mode:", R(arm))
if os.environ.get("RV_METHODS", "patched") == "patched":
    for L in (1.0, .01, 100.0):
        ob, arm = rig(L); s = ring_heat.Session([ob], arm, {}); a = R(arm); kept0 = s.rings_kept
        s = ring_heat.Session([ob], arm, {}); k1 = s.rings_kept
        s.drag("c", 2*s.radii[1]); want = arm.data.bones["c"].head_radius
        s = ring_heat.Session([ob], arm, {}); print("size %g: kept on run 1/2/after a drag: %d %d %d, dragged ring still %.4f of %.4f" % (L, kept0, k1, s.rings_kept, arm.data.bones["c"].head_radius, want))
    ob, arm = rig(); ring_heat.Session([ob], arm, {})
    for v in ob.data.vertices: v.co.y *= 1.3; v.co.z *= 1.3
    ob.data.update(); s = ring_heat.Session([ob], arm, {}); print("body made 1.3 x thicker after the first run: rings wrongly taken as dragged: %d of 3" % s.rings_kept)
    ob, arm = rig(r=.1); s = ring_heat.Session([ob], arm, {}); s.drag("c", .1); s.drag("b", .08); s = ring_heat.Session([ob], arm, {}); print("ring dragged to exactly 0.1 is taken as a default:", s.rings_kept, "of 2 drags kept (measured is %.4f)" % s.joints[0]["body"])
# a stored hint: custom property on the bone
if "save" in sys.argv:
    ob, arm = rig(); 
    for b in arm.data.bones: b["volume_ring"] = .25
    arm.data["volume_rings"] = 1; bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "tmp", "hint.blend")); print("saved")
if "load" in sys.argv:
    f = os.path.join(ROOT, "tmp", "hint.blend"); bpy.ops.wm.open_mainfile(filepath=f); arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); print(bpy.app.version_string, "loaded:", {b.name: b.get("volume_ring") for b in arm.data.bones}, arm.data.get("volume_rings"))
    def dup(e): n = e.new("new"); n.head, n.tail = (0,1,0), (0,2,0); e["b"].name = "renamed"
    edit(arm, dup); bpy.ops.wm.save_as_mainfile(filepath=f); bpy.ops.wm.open_mainfile(filepath=f); arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); print("  after Edit Mode, save and load:", {b.name: b.get("volume_ring") for b in arm.data.bones}, arm.data.get("volume_rings"))
