# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Layer groups (FORMAT.md v1.3) and the Paint Over readers: no plane for a group, effective visibility / opacity.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *      # noqa: E402,F401,F403

reset()
s = make_scene()
s.render.filter_size = 0.01
flat = make_stack(s, npaint=3)           # Render (reference) + P0 P1 P2... paint layers
n = stack_min.layer_count(flat)
names = [stack_min.layer(flat, i)["name"] for i in range(n)]
# a group above layer 2 holding layers 2 and 3 (group_new makes a group above the active layer, then move_to puts layers in)
bpy.ops.image.bfa_layer_set(image=flat.name, index=n - 1, make_active=True)
bpy.ops.image.bfa_layer_group_new(image=flat.name)
def group_index():
    return next(i for i in range(stack_min.layer_count(flat)) if stack_min.layer(flat, i).get("group"))


gi = group_index()
bpy.ops.image.bfa_layer_set(image=flat.name, index=gi, name="Grp")
for child in (n - 2, n - 2):             # the layer below the group, twice: the second one slides down to the same index
    bpy.ops.image.bfa_layer_move_to(image=flat.name, index=child, target=group_index(), location='INTO')
n2 = stack_min.layer_count(flat)
groups = [i for i in range(n2) if stack_min.layer(flat, i).get("group")]
check("a group exists with two children", len(groups) == 1 and int(stack_min.layer(flat, groups[0]).get("level", 0)) == 0
      and sum(1 for i in range(n2) if int(stack_min.layer(flat, i).get("level", 0)) == 1) == 2,
      str([(stack_min.layer(flat, i)["name"], stack_min.layer(flat, i).get("group"), stack_min.layer(flat, i).get("level")) for i in range(n2)]))
views = stack_min.leaf_views(flat)
check("leaf_views skips the group", len(views) == n2 - 1)
vis = spike.visible_layers(flat)
check("visible_layers: no entry for the group, every paint layer once", len(vis) == 3 and all(v["image"] is not None for k, v in vis), str([k for k, v in vis]))
bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, method='NODES')
check("planes: one plane per leaf layer (no plane for the group)", len(spike.plane_layer_keys(flat.name)) == 3)
err0, _, _, _ = render_both(s, flat, "groups flat")
check("planes with a group equal flat-over-render", err0 < 3e-3, "max err %.5f" % err0)
# group opacity multiplies into its children
gk = groups[0]
bpy.ops.image.bfa_layer_set(image=flat.name, index=gk, opacity=0.5)
flat.update_tag()
bpy.context.view_layer.update()
ops_ = {k: v["opacity"] for k, v in spike.visible_layers(flat)}
kids = [i for i in range(n2) if int(stack_min.layer(flat, i).get("level", 0)) == 1]
check("effective opacity of a layer in a 50 % group is halved", all(abs(ops_["L%03d" % i] - 0.5 * float(stack_min.layer(flat, i)["opacity"])) < 1e-6 for i in kids), str(ops_))
err1, _, _, _ = render_both(s, flat, "groups half")
check("planes follow the group opacity (equal to flat-over-render of the blended stack)", err1 < 3e-3, "max err %.5f" % err1)
# hidden group removes its layers from the planes
bpy.ops.image.bfa_layer_set(image=flat.name, index=gk, visible=False)
flat.update_tag()
bpy.context.view_layer.update()
check("a hidden group takes its layers out of the planes", len(spike.plane_layer_keys(flat.name)) == 1, str(spike.plane_layer_keys(flat.name)))
bpy.ops.image.bfa_layer_set(image=flat.name, index=gk, visible=True, opacity=1.0)
# depth composite and blend warning skip the group
bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=True)
ng = s.compositing_node_group
check("depth composite: one Image node per leaf layer", len([x for x in ng.nodes if x.name.startswith("BFA Depth Img")]) == 3)
check("blend_ignored does not fail on a group", isinstance(spike.sync.blend_ignored(flat), list))
bpy.ops.image.bfa_layer_set(image=flat.name, index=gk, reference=True)
check("a reference group makes its layers reference (no planes for them)", len(spike.visible_layers(flat)) == 1)
finish("t11")
