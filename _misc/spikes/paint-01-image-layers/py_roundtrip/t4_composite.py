# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 4 and 6: Composite Over Render end to end, both methods (EFFECT and SPLICE)
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

def setup():
    reset()
    s = make_scene(view="Standard")
    plain = render_file_array(s, "plain")
    bpy.ops.render.render()
    bpy.ops.bfa_paint.paint_over_render()
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    P = stack_min.layer(flat, 1)["image"]
    art = np.zeros((270, 480, 4), np.float32)
    art[50:100, 50:150] = (1, 0, 0, 1)
    art[150:200, 250:350] = (0, 0.5, 0, 0.5)       # green at 50 %, premultiplied
    tl.set_pixels(P, art)
    tl.flatten(flat)
    return s, plain, flat, art

MASK = np.ones((270, 480), bool); MASK[50:100, 50:150] = False; MASK[150:200, 250:350] = False

def check(out, label, bgref):
    red = out[60:90, 60:140, :3]
    rep(label + ": red rectangle is red", np.abs(red - (1, 0, 0)).max() < 1e-3, "max dev %.4g" % np.abs(red - (1, 0, 0)).max())
    exp = bgref[160:190, 260:340, :3] * 0.5 + np.array([0, 0.5, 0], np.float32)
    got = out[160:190, 260:340, :3]
    rep(label + ": half green = 0.5*bg + (0,.5,0)", np.abs(got - exp).max() < 2e-3, "max dev %.4g" % np.abs(got - exp).max())
    dd = np.abs(out[..., :3] - bgref[..., :3])[MASK].max()
    rep(label + ": outside the paint equals plain render", dd < 1e-4, "max diff %.3g" % dd)

def run(method):
    print("=== method", method)
    s, plain, flat, art = setup()
    print("start: effects", [(e.name, e.node_group and e.node_group.name) for e in s.compositor_effects], "cng", s.compositing_node_group)
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False, method=method)
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False, method=method)   # twice
    if method == 'EFFECT':
        fx = [e for e in s.compositor_effects if e.name == spike.FX_NAME]
        ng = fx[0].node_group
        print("effects now:", [(e.name, e.is_active) for e in s.compositor_effects])
        rep("EFFECT: one effect, 4 nodes after two calls", len(fx) == 1 and len(ng.nodes) == 4)
    else:
        ng = s.compositing_node_group
        rep("SPLICE: no duplicate nodes after two calls", sum(1 for n in ng.nodes if n.name.startswith("BFA Paint")) == 2 and len(ng.nodes) == 4)
    out1 = render_file_array(s, "comp1")
    check(out1, "run1", plain)
    bpy.data.objects["Sun"].data.energy = 1.0
    bpy.data.materials["Bright"].node_tree.nodes["Emission"].inputs[0].default_value = (0.1, 1.0, 0.1, 1.0)
    bpy.data.objects["Sun"].data.color = (1.0, 0.6, 0.6)
    bpy.ops.bfa_paint.composite_remove()
    plain2 = render_file_array(s, "plain2")
    rep("scene change really changed the plain render", np.abs(plain2 - plain).max() > 0.05)
    rem = render_file_array(s, "removed")
    rep("after remove the render equals the plain render again", np.abs(rem - plain2).max() < 1e-6, "max diff %.3g" % np.abs(rem - plain2).max())
    if method == 'EFFECT':
        rep("EFFECT remove clean: effect and node group gone", spike._fx_find(s) is None and not any(g.name.startswith("BFA Paint Over") for g in bpy.data.node_groups),
            "effects left %s" % [e.name for e in s.compositor_effects])
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False, method=method)
    out2 = render_file_array(s, "comp2")
    check(out2, "after change", plain2)
    dch = np.abs(out2[..., :3] - out1[..., :3])[MASK].max()
    rep("outside the paint the render changed between runs", dch > 0.05, "max diff %.3f" % dch)
    rep("paint pixels identical between runs", np.array_equal(out2[60:90, 60:140], out1[60:90, 60:140]))
    return s, flat, plain2

# EFFECT
run('EFFECT')
# stacking after a user effect that already exists: make a user effect with a Exposure node, then add ours
s, plain, flat, art = setup()
ue = s.compositor_effects.active
ug = bpy.data.node_groups.new("UserFX", "CompositorNodeTree")
ug.interface.new_socket("Image", in_out='INPUT', socket_type='NodeSocketColor')
ug.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
gi, go = ug.nodes.new("NodeGroupInput"), ug.nodes.new("NodeGroupOutput")
gm = ug.nodes.new("CompositorNodeExposure"); gm.inputs["Exposure"].default_value = 1.0
ug.links.new(gi.outputs[0], gm.inputs["Image"]); ug.links.new(gm.outputs[0], go.inputs[0])
ue.node_group = ug
gam = render_file_array(s, "userexposure")
bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False, method='EFFECT')
print("effects order:", [(e.name, e.node_group and e.node_group.name) for e in s.compositor_effects], "active:", s.compositor_effects.active.name)
out = render_file_array(s, "userexposure_paint")
rep("EFFECT stacks after the user's effect: paint stays pure red over user's exposure", np.abs(out[60:90, 60:140, :3] - (1, 0, 0)).max() < 1e-3)
rep("EFFECT: user's exposure still applied outside the paint", np.abs(out[..., :3] - gam[..., :3])[MASK].max() < 1e-4)
bpy.ops.bfa_paint.composite_remove()
out = render_file_array(s, "userexposure_removed")
rep("after remove the user's effect result is back", np.abs(out - gam).max() < 1e-6 and s.compositor_effects[0].node_group == ug)
print("user effect list after remove", [(e.name, e.is_active) for e in s.compositor_effects])
# user adds an effect AFTER ours: ours then runs before theirs (no reorder API)
bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False, method='EFFECT')
e2 = s.compositor_effects.new("Late User Effect")
e2.node_group = ug
out = render_file_array(s, "late_user")
print("late user exposure effect after ours: red region mean", out[60:90, 60:140, :3].mean((0, 1)), "(1,0,0 stays only if our effect is last)")
bpy.ops.bfa_paint.composite_remove()

# SPLICE
s, flat, plain2 = run('SPLICE')
# Group Output unlinked: must still feed through
bpy.ops.bfa_paint.composite_remove()
rep("remove gives back the compositor tree the add-on made (none existed before)", s.compositing_node_group is None)
ng = spike._ensure_comp_tree(s)       # from here on the "user" has a compositor tree
for l in list(ng.nodes["Group Output"].inputs[0].links): ng.links.remove(l)
bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False, method='SPLICE')
go = ng.nodes["Group Output"]
rep("SPLICE: unlinked Group Output now fed by Alpha Over <- Render Layers", go.inputs[0].is_linked and go.inputs[0].links[0].from_node.name == "BFA Paint Over" and ng.nodes["BFA Paint Over"].inputs["Background"].links[0].from_node.bl_idname == 'CompositorNodeRLayers')
out = render_file_array(s, "unlinked")
rep("SPLICE: unlinked case renders the paint", np.abs(out[60:90, 60:140, :3] - (1, 0, 0)).max() < 1e-3)
bpy.ops.bfa_paint.composite_remove()
# user node added after ours stays connected on remove
bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False, method='SPLICE')
over = ng.nodes["BFA Paint Over"]
gm = ng.nodes.new("CompositorNodeExposure")
ng.links.new(over.outputs[0], gm.inputs["Image"]); ng.links.new(gm.outputs[0], go.inputs[0])
bpy.ops.bfa_paint.composite_remove()
rl = [n for n in ng.nodes if n.bl_idname == 'CompositorNodeRLayers'][0]
ok = gm.inputs["Image"].is_linked and gm.inputs["Image"].links[0].from_node == rl and go.inputs[0].links[0].from_node == gm
rep("SPLICE: after remove the user's later Exposure node is relinked to Render Layers and still feeds the output", ok)

# picture
s.view_settings.view_transform = 'Standard'
