# Weights Test (issue #7356): headless tests of every operator. Must never: write outside the handson folder.
# Usage: bforartists -b --factory-startup --python-exit-code 1 --python tests/test_headless.py -- [part ...]
import os
import sys
import time
import traceback

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import bpy
import numpy as np

import weights_test
from weights_test import cases, common as C, compare, controls, posing, ui, view

FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        FAILS.append(what)


def counts():
    return {k: len(getattr(bpy.data, k)) for k in
            ("objects", "meshes", "armatures", "curves", "materials", "fonts", "collections", "shape_keys",
             "actions", "texts", "images", "node_groups")}


def everything(meshes, arm):
    """All the artist's data a tool could disturb."""
    out = [tuple((b.name, round(b.head_radius, 6), round(b.tail_radius, 6)) for b in arm.data.bones),
           arm.data.display_type, arm.data.pose_position]
    for o in meshes:
        out.append((o.name, [(n, sorted((i, round(w, 5)) for i, w in d.items())) for n, d in C.snapshot(o)],
                    [m.type for m in o.modifiers], o.parent.name if o.parent else None,
                    tuple(np.round(np.array(o.matrix_world), 5).ravel()),
                    [a.name for a in o.data.color_attributes]))
    return out


def fresh(case):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ui.fill_ticks(bpy.context.scene)
    check(bpy.ops.wtest.case(case=case) == {'FINISHED'}, "open case " + case)
    arm = bpy.data.objects["Test Rig"]
    meshes = [o for o in bpy.data.collections[cases.COLLECTION].objects if o.type == 'MESH']
    return arm, meshes


def use(short):
    entry = next(e for e in C.methods() if e["short"] == short)
    bpy.context.scene.wtest_method = entry["name"]
    return entry


def deform_total(meshes, arm):
    return min(view.dense(o, C.deform_names(arm)).sum(1).min() for o in meshes)


def part_register():
    for i in range(2):
        weights_test.unregister()
        check(not hasattr(bpy.types.Scene, "wtest_arm") and not hasattr(bpy.types, "WTEST_PT_weigh"),
              "unregister %d leaves nothing" % (i + 1))
        weights_test.register()
        check(hasattr(bpy.types.Scene, "wtest_arm"), "register again %d" % (i + 1))


def part_weigh(case, shorts):
    arm, meshes = fresh(case)
    for short in shorts:
        use(short)
        before = everything(meshes, arm)
        bpy.ops.ed.undo_push(message="before")
        t = time.perf_counter()
        result = bpy.ops.wtest.weigh('EXEC_DEFAULT', True)
        check(result == {'FINISHED'}, "%s: weigh %s in %.1f s: %s" % (
            case, short, time.perf_counter() - t, C.last.get("result")))
        arm, meshes = refs()
        low = deform_total(meshes, arm)
        check(low > 0.99 or short.startswith(("Today", "Repaired")), "%s %s: lowest weight sum %.2f" % (case, short, low))
        check(sum(m.type == 'ARMATURE' for m in meshes[0].modifiers) == 1, short + ": one armature modifier")
        check(arm.data.pose_position == 'POSE', short + ": pose position put back")
        bpy.ops.ed.undo()
        arm, meshes = refs()
        check(everything(meshes, arm) == before, "%s %s: undo restores groups, modifiers and radii" % (case, short))


def refs():
    arm = bpy.data.objects["Test Rig"]
    return arm, [o for o in bpy.data.collections[cases.COLLECTION].objects if o.type == 'MESH']


def part_estimate():
    """A time measured on one character must not be quoted for another whose mesh has the same name."""
    arm, meshes = fresh("hand_realistic")
    entry = use("Volume ring")
    bpy.ops.wtest.weigh()
    check(C.estimate(entry, meshes, arm)[1].startswith("Last run"), "last run is quoted on the same character")
    arm, meshes = fresh("body_male_realistic")
    seconds, words = C.estimate(entry, meshes, arm)
    check(seconds > 20 and words.startswith("Recorded"), "another body is not quoted the hand's time: " + words)


def part_old_weights_and_parent():
    arm, meshes = fresh("biped_light")
    body = meshes[0]
    body.parent = arm
    body.location = (0, 0, 0)
    keep = body.vertex_groups.new(name="my_pin")
    keep.add([0, 1, 2], 0.5, 'REPLACE')
    body.vertex_groups.new(name="DEF-spine").add(range(len(body.data.vertices)), 1.0, 'REPLACE')
    for short in ("Today", "Volume ring"):
        use(short)
        check(bpy.ops.wtest.weigh() == {'FINISHED'}, "parented weigh " + short)
        check(body.parent == arm, short + ": parent kept")
        check(round(body.vertex_groups["my_pin"] and view.dense(body, ["my_pin"]).sum(), 3) == 1.5,
              short + ": own group kept")
        check(sum(m.type == 'ARMATURE' for m in body.modifiers) == 1, short + ": still one armature modifier")


def part_failure():
    arm, meshes = fresh("biped_light")
    use("Volume core")
    check(bpy.ops.wtest.weigh() == {'FINISHED'}, "weigh before failure test")
    before = everything(meshes, arm)
    entry = use("Volume core")
    with C.loaded(entry) as module:
        real = module.compute_weights

        def broken(*a, **k):
            raise RuntimeError("test failure")
        module.compute_weights = broken
    try:
        result = bpy.ops.wtest.weigh()
    except RuntimeError as error:
        result = str(error)
    finally:
        module.compute_weights = real
    check(result != {'FINISHED'}, "a failing method is reported: %s" % result)
    check(everything(meshes, arm) == before, "a failing method leaves the weights as they were")


def part_compare(case, shorts):
    arm, meshes = fresh(case)
    use("Today")
    bpy.ops.wtest.weigh()
    for t in bpy.context.scene.wtest_ticks:
        t.use = C.method(t.name)["short"] in shorts
    before, n = everything(meshes, arm), counts()
    for round_ in (1, 2):
        check(bpy.ops.wtest.compare() == {'FINISHED'}, "%s compare %s (round %d): %s" % (
            case, shorts, round_, C.last.get("compare")))
    made = compare.copies()
    check(len(made) == len(shorts) * len(meshes), "%d copies" % len(made))
    check(all(o.modifiers[-1].type == 'DISPLACE' for o in made), "offset is the last modifier")
    check(all(next(m for m in o.modifiers if m.type == 'ARMATURE').object == arm for o in made),
          "copies follow the artist's armature")
    check(everything(meshes, arm) == before, "originals untouched by compare")
    # no overlap in x, and each copy deforms like its own weights would at the original place
    bpy.ops.wtest.pose(pose=posing.BUTTONS[posing.kind_of(arm)][0][0])
    dg = bpy.context.evaluated_depsgraph_get()

    def evaluated(o):
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        co = np.array([e.matrix_world @ v.co for v in me.vertices])
        e.to_mesh_clear()
        return co
    spans = sorted((evaluated(o)[:, 0].min(), evaluated(o)[:, 0].max(), o["wtest_method"]) for o in made
                   if o["wtest_source"] == meshes[0].name)
    original = evaluated(meshes[0])
    spans = [(original[:, 0].min(), original[:, 0].max(), "yours")] + spans
    check(all(a[1] < b[0] for a, b in zip(spans, spans[1:])), "copies do not overlap: %s" % [
        (round(float(a), 2), round(float(b), 2)) for a, b, _ in spans])
    same = next((o for o in made if o["wtest_method"] == C.reference()["name"]
                 and o["wtest_source"] == meshes[0].name), None)
    far = max(abs(original[:, 0].min()), abs(original[:, 2].min())) > 50
    if same is not None and not far:
        off = evaluated(same)
        off[:, 0] -= same.modifiers[-1].strength
        err = float(np.abs(off - original).max())
        check(err < 1e-4 * max(meshes[0].dimensions), "today's copy poses like the original (max %.2g)" % err)
    bpy.ops.wtest.pose_reset()
    check(bpy.ops.wtest.difference() == {'FINISHED'}, "difference: %s" % C.last.get("difference"))
    check(everything(meshes, arm) == before, "originals untouched by the difference view")
    check(bpy.ops.wtest.repaint() == {'FINISHED'}, "repaint: %s" % C.last.get("repaint"))
    check(bpy.ops.wtest.normal_shading() == {'FINISHED'}, "normal colours")
    bpy.ops.wtest.compare_remove()
    check(counts() == n, "remove copies leaves no data: %s" % {k: (n[k], v) for k, v in counts().items() if n[k] != v})
    check(everything(meshes, arm) == before, "originals the same after remove")


def part_far_in_place():
    arm, meshes = fresh("biped_light_far100")
    use("Today")
    bpy.ops.wtest.weigh()
    for t in bpy.context.scene.wtest_ticks:
        t.use = C.method(t.name)["short"] == "Today"
    bpy.context.scene.wtest_at_origin = False
    check(bpy.ops.wtest.compare() == {'FINISHED'}, "compare in place")
    names = C.deform_names(arm)
    diff = float(np.abs(view.dense(compare.copies()[0], names) - view.dense(meshes[0], names)).max())
    check(diff < 1e-5, "with the box off the far copy is weighed like the original (max %.2g)" % diff)
    bpy.context.scene.wtest_at_origin = True
    bpy.ops.wtest.compare()
    diff = float(np.abs(view.dense(compare.copies()[0], names) - view.dense(meshes[0], names)).max())
    check(diff > 0.1, "weighed at the origin it differs from today far away (max %.2g)" % diff)
    bpy.ops.wtest.compare_remove()


def part_rings_fresh():
    for item in cases.listed():
        if "body_male" in item["case"] or "heavy" in item["case"]:
            continue
        arm, meshes = fresh(item["case"])
        use("Volume ring")
        check(bpy.ops.wtest.weigh() == {'FINISHED'} and not any("kept as you" in n for n in C.last["result"]),
              "%s: fresh rings all measured %s" % (item["case"], C.last["result"]))


def part_poses(case):
    arm, meshes = fresh(case)
    use("Today")
    bpy.ops.wtest.weigh()
    kind = posing.kind_of(arm)
    b = C.bench()
    bones = posing.bone_list(arm)
    for label, names in posing.buttons(arm):
        check(bpy.ops.wtest.pose(pose=label) == {'FINISHED'}, "pose " + label)
        bpy.context.view_layer.update()
        # The posed bones must stand where the bench's own numpy rule puts them.
        if len(names) == 1:
            ops = b["poses"].poses_for(kind)[names[0]]
            height = max(x["tail"][2] for x in bones) - min(x["head"][2] for x in bones)
            mats = b["poses"].transforms(bones, ops, height / 1.8)
            err = max(np.linalg.norm(np.array(arm.matrix_world @ arm.pose.bones[x["name"]].tail)
                                     - (m[:3, :3] @ np.array(x["tail"]) + m[:3, 3])) for x, m in zip(bones, mats))
            moved = max(np.linalg.norm(np.array(arm.matrix_world @ arm.pose.bones[x["name"]].tail) - x["tail"])
                        for x in bones)
            check(err < 1e-4 * height and moved > 1e-3 * height,
                  "%s %s: matches the bench (error %.1e, moved %.3f)" % (case, label, err, moved))
    bpy.ops.wtest.pose_reset()
    check(all(np.allclose(np.array(pb.matrix_basis), np.eye(4), atol=1e-6) for pb in arm.pose.bones), "reset pose")
    pb = arm.pose.bones[0]
    pb.constraints.new('LIMIT_ROTATION')
    check(bpy.ops.wtest.pose(pose=posing.BUTTONS[kind][0][0]) == {'CANCELLED'}, "control rig is not posed")


def part_controls(case, joint, method="Volume ring"):
    arm, meshes = fresh(case)
    body = meshes[0]
    use(method)
    check(bpy.ops.wtest.weigh() == {'FINISHED'}, "ring weigh: %s" % C.last.get("result"))
    check(not any("kept as you set" in n for n in C.last["result"]), "first weigh measures every ring")
    bone = arm.data.bones[joint]
    measured = bone.head_radius
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    for p in arm.pose.bones:
        p.select = p.name == joint
    bpy.context.scene.wtest_ring_factor = 2.0
    check(bpy.ops.wtest.rings_scale() == {'FINISHED'}, "scale selected ring")
    check(abs(bone.head_radius - 2 * measured) < 1e-5, "ring doubled %.4f -> %.4f" % (measured, bone.head_radius))
    check(arm.mode == 'POSE', "stays in pose mode")
    bpy.ops.object.mode_set(mode='OBJECT')
    C.select_only(bpy.context, meshes + [arm], body)
    first = view.dense(body, C.deform_names(arm))
    t = time.perf_counter()
    check(bpy.ops.wtest.resolve() == {'FINISHED'}, "re-solve: %s" % C.last.get("result"))
    check(C.last["result"][0].startswith("Re-solved 1 "), "only the changed joint was solved (%.2f s)" % (
        time.perf_counter() - t))
    second = view.dense(body, C.deform_names(arm))
    changed = int((np.abs(second - first).max(1) > 0.01).sum())
    check(changed > 0, "the ring changed %d points" % changed)
    bpy.ops.wtest.weigh()
    full = view.dense(body, C.deform_names(arm))
    check(abs(bone.head_radius - 2 * measured) < 1e-5, "a full weigh keeps the dragged ring")
    check(float(np.abs(full - second).max()) < 0.06, "drag against full solve: max %.3f" % np.abs(full - second).max())
    check(any("1 rings kept" in n for n in C.last["result"]), "the kept ring is counted: %s" % C.last["result"])
    check(bpy.ops.wtest.rings_measure() == {'FINISHED'}, "measure rings again")
    check(abs(bone.head_radius - measured) < 1e-5, "the dragged ring is replaced by the measured one")
    bpy.ops.wtest.weigh()
    check(not any("kept as you set" in n for n in C.last["result"]), "measured rings are not counted as dragged: %s"
          % C.last["result"])
    for b in arm.data.bones:
        b.head_radius = b.tail_radius = 0.1
    bpy.ops.wtest.rings_show()
    check(abs(bone.head_radius - measured) < 1e-5, "show rings measures rings that were never set")
    bpy.ops.wtest.rings_show()
    shown = arm.data.display_type
    bpy.ops.wtest.rings_show()
    check(arm.data.display_type == 'ENVELOPE', "show rings")
    bpy.ops.wtest.rings_show()
    check(arm.data.display_type == shown, "hide rings restores the display")
    check(bpy.ops.wtest.rings_measure() == {'FINISHED'}, "measure again")

    # protect: paint nonsense on some points, protect them, weigh: unchanged
    picked = list(range(0, 40))
    for v in body.data.vertices:
        v.select = v.index in picked
    check(bpy.ops.wtest.mark_protect() == {'FINISHED'}, "protect selected")
    head = body.vertex_groups[C.deform_names(arm)[-1]]
    for g in body.vertex_groups:
        if g.name in C.deform_names(arm):
            g.remove(picked)
    head.add(picked, 1.0, 'REPLACE')
    painted = view.dense(body, C.deform_names(arm))[picked]
    bpy.ops.wtest.weigh()
    check(np.allclose(view.dense(body, C.deform_names(arm))[picked], painted, atol=1e-5), "protected weights kept")
    bone.head_radius *= 1.5
    bpy.ops.wtest.resolve()
    check(np.allclose(view.dense(body, C.deform_names(arm))[picked], painted, atol=1e-5), "kept by re-solve too")
    use("Volume walls")
    bpy.ops.wtest.weigh()
    check(any("does not know Protect" in s for s in C.last["result"]), "a method without protect says so")
    use(method)
    bpy.ops.wtest.mark_protect(clear=True)
    check(C.PROTECT not in body.vertex_groups, "clear protect")

    # cut
    for v in body.data.vertices:
        v.select = False
    check(bpy.ops.wtest.mark_cut() == {'CANCELLED'}, "mark cut with nothing selected refuses")
    face = body.data.polygons[10]
    for i in face.vertices:
        body.data.vertices[i].select = True
    check(bpy.ops.wtest.mark_cut() == {'FINISHED'}, "mark cut")
    check(C.CUT in body.vertex_groups, "cut group written")
    check(bpy.ops.wtest.weigh() == {'FINISHED'}, "weigh with cut")
    bpy.ops.wtest.mark_cut(clear=True)
    check(C.CUT not in body.vertex_groups, "clear cut")


def part_clothes(method="Volume ring"):
    arm, meshes = fresh("biped_heavy_dressed")
    check(sum(o.wtest_clothing for o in meshes) == 4, "clothing ticked: %s" % [
        o.name for o in meshes if o.wtest_clothing])
    use(method)
    bpy.context.scene.wtest_clothes = 'COPY'
    check(bpy.ops.wtest.weigh() == {'FINISHED'}, "clothes copy: %s" % C.last.get("result"))
    check(deform_total(meshes, arm) > 0.99, "skin and clothes all weighted")
    C.select_only(bpy.context, meshes + [arm], meshes[0])
    bone = arm.data.bones["DEF-forearm.L"]
    if next(e for e in C.methods() if e["short"] == method)["options"].get("radii") == "marked":         # a hand-set radius is ignored there
        scale_ring(meshes, arm, bone.name, 2.0)
    else:
        bone.head_radius *= 2
    check(bpy.ops.wtest.resolve() == {'FINISHED'} and C.last["result"][0].startswith("Re-solved 1 "),
          "re-solve with clothes: %s" % C.last["result"])
    check(deform_total(meshes, arm) > 0.99, "still all weighted")


def part_merged_measured():
    """Rig radii that are neither default nor measured: the measured entry must replace them, and hides rings."""
    arm, meshes = fresh("biped_light")
    entry = use("Volume merged, measured")
    check("ring" not in entry["controls"], "measured entry shows no ring controls")
    bone = arm.data.bones["DEF-forearm.L"]
    bpy.ops.wtest.weigh()
    measured = bone.head_radius
    bone.head_radius = 0.33 * measured
    check(bpy.ops.wtest.weigh() == {'FINISHED'} and abs(bone.head_radius - measured) < 1e-5,
          "own radius replaced by the measured one: %s" % C.last["result"])


def part_clothes_weigh(method):
    """Clothes copy without a re-solve, for an entry without ring controls."""
    arm, meshes = fresh("biped_heavy_dressed")
    use(method)
    bpy.context.scene.wtest_clothes = 'COPY'
    check(bpy.ops.wtest.weigh() == {'FINISHED'}, "clothes copy: %s" % C.last.get("result"))
    check(deform_total(meshes, arm) > 0.99, "skin and clothes all weighted")


def part_cases():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mine = bpy.data.objects.new("mine", bpy.data.meshes.new("mine"))
    bpy.context.scene.collection.objects.link(mine)
    seen = None
    for item in cases.listed():
        t = time.perf_counter()
        ok = bpy.ops.wtest.case(case=item["case"]) == {'FINISHED'}
        arm, meshes = refs()
        check(ok and meshes and "mine" in bpy.data.objects, "%s: %d meshes, %d points, %d bones, %.1f s" % (
            item["case"], len(meshes), sum(len(o.data.vertices) for o in meshes), len(arm.data.bones),
            time.perf_counter() - t))
        weighted = deform_total(meshes, arm)
        check(weighted > 0.8 or item["case"].endswith(("far100", "tiny")), "%s: starts with today's weights (lowest sum %.2f)" % (
            item["case"], weighted))
        n = counts()
        bpy.ops.wtest.case(case=item["case"])
        check(counts() == n, "%s: opening twice adds no data %s" % (
            item["case"], {k: (n[k], v) for k, v in counts().items() if n[k] != v}))
    check(len(bpy.data.texts) == 0 and len(bpy.data.actions) == 0, "no rig scripts or actions left")


def select_bone(meshes, arm, name):
    """Pose Mode with one bone selected, as the artist would before Scale Selected Rings."""
    C.select_only(bpy.context, meshes + [arm], arm)
    bpy.ops.object.mode_set(mode='POSE')
    for p in arm.pose.bones:
        p.select = p.name == name


def scale_ring(meshes, arm, name, factor):
    select_bone(meshes, arm, name)
    bpy.context.scene.wtest_ring_factor = factor
    result = bpy.ops.wtest.rings_scale('EXEC_DEFAULT', True)
    bpy.ops.object.mode_set(mode='OBJECT')
    C.select_only(bpy.context, meshes + [arm], meshes[0])
    return result


def part_marked():
    """The "rings marked" entry: weigh, drag to 2x, re-solve, property, ignored radii, show, measure, undo."""
    arm, meshes = fresh("biped_light")
    body, joint = meshes[0], "DEF-forearm.L"
    entry = use("Volume merged, marked")
    check(entry["options"]["radii"] == "marked" and "ring" in entry["controls"], "marked entry has ring controls")
    check(bpy.ops.wtest.weigh('EXEC_DEFAULT', True) == {'FINISHED'} and not C.last["error"],
          "marked weigh: %s" % C.last["result"])
    bone = arm.data.bones[joint]
    measured = bone.head_radius
    first = view.dense(body, C.deform_names(arm))
    check("volume_ring" not in bone, "a plain weigh stores no ring")
    bpy.ops.ed.undo_push(message="weighed")

    check(scale_ring(meshes, arm, joint, 2.0) == {'FINISHED'}, "scale ring 2x")
    check(abs(bone.get("volume_ring", 0) - 2.0) < 1e-6, "property volume_ring = %s on the bone" % bone.get("volume_ring"))
    check(abs(bone.head_radius - 2 * measured) < 1e-5, "ball drawn at twice the size %.4f" % bone.head_radius)
    check([b.name for b in arm.data.bones if "volume_ring" in b] == [joint], "only that bone is marked")
    check(bpy.ops.wtest.resolve('EXEC_DEFAULT', True) == {'FINISHED'} and not C.last["error"],
          "re-solve: %s" % C.last["result"])
    check(C.last["result"][0].startswith("Re-solved 1 "), "only the changed joint was solved")
    arm, meshes = refs()
    body = meshes[0]
    second = view.dense(body, C.deform_names(arm))
    changed = int((np.abs(second - first).max(1) > 0.01).sum())
    check(changed > 0, "the ring changed %d points, largest %.3f" % (changed, np.abs(second - first).max()))

    bpy.ops.ed.undo()                                   # the re-solve
    arm, meshes = refs()
    check(np.allclose(view.dense(meshes[0], C.deform_names(arm)), first, atol=1e-5), "undo: weights back")
    check(abs(arm.data.bones[joint].get("volume_ring", 0) - 2.0) < 1e-6, "undo: the ring still set")
    bpy.ops.ed.undo()                                   # the scale
    arm, meshes = refs()
    check("volume_ring" not in arm.data.bones[joint] and abs(arm.data.bones[joint].head_radius - measured) < 1e-5,
          "undo twice: property and ball back")
    bpy.ops.ed.redo()
    arm, meshes = refs()
    check("volume_ring" in arm.data.bones[joint], "redo: property back")
    body, bone = meshes[0], arm.data.bones[joint]

    bpy.ops.wtest.weigh('EXEC_DEFAULT', True)
    full = view.dense(body, C.deform_names(arm))
    check(float(np.abs(full - second).max()) < 0.06, "full weigh keeps the ring (against drag: %.3f)"
          % np.abs(full - second).max())
    check(any("1 rings kept" in n for n in C.last["result"]), "kept ring counted: %s" % C.last["result"])

    scale_ring(meshes, arm, joint, 0.5)
    check("volume_ring" not in bone, "2x then 0.5x removes the property")
    bpy.ops.wtest.weigh('EXEC_DEFAULT', True)
    check(np.allclose(view.dense(body, C.deform_names(arm)), first, atol=1e-5), "weights as without a ring")

    bone.head_radius = 3 * measured                     # a ball scaled by hand
    bpy.ops.wtest.weigh('EXEC_DEFAULT', True)
    check(np.allclose(view.dense(body, C.deform_names(arm)), first, atol=1e-5)
          and abs(bone.head_radius - measured) < 1e-5, "a hand-set radius is ignored and redrawn as measured")

    scale_ring(meshes, arm, joint, 2.0)
    for b in arm.data.bones:
        b.head_radius = b.tail_radius = 0.1
    bpy.ops.wtest.rings_show('EXEC_DEFAULT', True)
    check(arm.data.display_type == 'ENVELOPE' and abs(bone.head_radius - 2 * measured) < 1e-5,
          "show rings draws from the property: %.4f" % bone.head_radius)
    bpy.ops.wtest.rings_show('EXEC_DEFAULT', True)
    check(bpy.ops.wtest.rings_measure('EXEC_DEFAULT', True) == {'FINISHED'}, "measure rings again")
    check("volume_ring" not in bone and abs(bone.head_radius - measured) < 1e-5, "measure forgets the ring")


def part_finding1(method, fault=False):
    """Review finding 1: female body, neck ring to 2x. A drag must move points or say it failed.
    fault: the code is the unfixed one, so the check is that the silent nothing really happens."""
    arm, meshes = fresh("body_female_stylized")
    entry = use(method)
    neck = "DEF-spine.006"
    bpy.ops.wtest.weigh('EXEC_DEFAULT', True)
    arm, meshes = refs()
    before = [view.dense(o, C.deform_names(arm)) for o in meshes]
    for name in (neck, "DEF-shoulder.L"):
        scale_ring(meshes, arm, name, 2.0)
        t = time.perf_counter()
        try:
            bpy.ops.wtest.resolve('EXEC_DEFAULT', True)
        except RuntimeError as error:
            print("reported:", error)
        arm, meshes = refs()
        after = [view.dense(o, C.deform_names(arm)) for o in meshes]
        moved = sum(int((np.abs(a - b).sum(1) / 2 > 0.1).sum()) for a, b in zip(after, before))
        before = after
        silent = not moved and not C.last["error"]
        check(silent == fault, "%s%s %s 2x: %d points moved over 0.1, error %s, %.1f s, %s" % (
            "fault reproduced, " if fault else "", method, name, moved, C.last["error"], time.perf_counter() - t, C.last["result"]))


def part_errors():
    """A solver that does not finish, and a run with ok = False, must show as errors (solver faked)."""
    arm, meshes = fresh("biped_light")
    entry = use("Volume merged, marked")
    bpy.ops.wtest.weigh('EXEC_DEFAULT', True)
    with C.loaded(entry) as module:
        ring = module.controls.vh_ring
        real = ring.solve_columns
        ring.solve_columns = lambda *a, **k: (0, float("nan"))
    try:
        for label, call in (("re-solve", lambda: bpy.ops.wtest.resolve('EXEC_DEFAULT', True)),
                            ("weigh", lambda: bpy.ops.wtest.weigh('EXEC_DEFAULT', True))):
            arm, meshes = refs()
            if label == "re-solve":
                scale_ring(meshes, arm, "DEF-forearm.L", 2.0)
            C.last["error"] = None
            try:
                call()
                said = None
            except RuntimeError as error:            # an ERROR report raises for a script
                said = str(error)
            check(bool(said) and "NOT SOLVED" in (C.last["error"] or ""), "%s: %s" % (label, C.last["error"]))
        check(not controls._session, "a failed solve is not kept for the next Re-solve")
    finally:
        ring.solve_columns = real
    bpy.ops.wtest.weigh('EXEC_DEFAULT', True)
    check(C.last["error"] is None, "a good run clears the error line")
    from weights_test import weigh
    check(weigh.failure(entry, {"ok": False, "message": "m", "warnings": []}).startswith("FAILED"), "ok = False is an error")
    check(weigh.failure(C.methods()[0], {"ok": False, "warnings": []}) is None, "old entries are not changed")


PARTS = {
    "register": part_register,
    "cases": part_cases,
    "weigh_biped": lambda: part_weigh("biped_light", [e["short"] for e in C.methods()]),
    "weigh_hand": lambda: part_weigh("hand_realistic", [e["short"] for e in C.methods()]),
    "estimate": part_estimate,
    "parent": part_old_weights_and_parent,
    "failure": part_failure,
    "compare_biped": lambda: part_compare("biped_light", ["Today", "Volume walls", "Volume ring"]),
    "far_in_place": part_far_in_place,
    "rings_fresh": part_rings_fresh,
    "compare_far": lambda: part_compare("biped_light_far100", ["Today", "Repaired"]),
    "compare_hand": lambda: part_compare("hand_closed", ["Today", "Volume ring"]),
    "compare_dressed": lambda: part_compare("biped_heavy_dressed", ["Today", "Repaired"]),
    "poses_biped": lambda: part_poses("biped_light"),
    "poses_hand": lambda: part_poses("hand_realistic"),
    "poses_quad": lambda: part_poses("quad_dog"),
    "controls": lambda: part_controls("biped_light", "DEF-forearm.L"),
    "controls_hand": lambda: part_controls("hand_realistic", "DEF-f_index.02.L"),
    "clothes": part_clothes,
    "compare_merged": lambda: part_compare("biped_light", ["Today", "Volume merged", "Volume merged, measured"]),
    "controls_merged": lambda: part_controls("biped_light", "DEF-forearm.L", "Volume merged"),
    "controls_hand_merged": lambda: part_controls("hand_realistic", "DEF-f_index.02.L", "Volume merged"),
    "clothes_merged": lambda: part_clothes("Volume merged"),
    "clothes_merged_measured": lambda: part_clothes_weigh("Volume merged, measured"),
    "merged_measured": part_merged_measured,
    "marked": part_marked,
    "clothes_marked": lambda: part_clothes("Volume merged, marked"),
    "compare_marked": lambda: part_compare("biped_light", ["Today", "Volume merged", "Volume merged, marked"]),
    "finding1": lambda: part_finding1("Volume merged"),
    "finding1_marked": lambda: part_finding1("Volume merged, marked"),
    "errors": part_errors,
}

weights_test.register()
chosen = (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or list(PARTS)
for part in chosen:
    print("=== " + part, flush=True)
    try:
        PARTS[part]()
    except Exception:
        traceback.print_exc()
        check(False, part + " raised")
weights_test.unregister()
print("FAILS %d: %s" % (len(FAILS), FAILS), flush=True)
sys.exit(1 if FAILS else 0)
