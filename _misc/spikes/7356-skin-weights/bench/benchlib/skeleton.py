"""Plain deform-only skeletons taken from the Rigify test rigs (issue #7356, test bench).

Reads a rig file without running its scripts and never saves it. A skeleton is a list of
dicts in parent-before-child order, so it can be posed with plain numpy and rebuilt as a
Blender armature.
"""
import os
import os
import re
import bpy

SPLIT = os.environ.get("SKIN_RIGS", "testdata/rigs")

# Face deform bones of the bodies: out of scope for the first version of the design, so the
# plain body cases leave them out ("body_male_face" keeps them).
FACE = re.compile(r"DEF-(forehead|temple|brow|lid|ear|tongue|chin|jaw|cheek|nose|lip)")


def rig_path(subject):
    """The test rig files are not part of the repository; SKIN_RIGS names the folder that holds them."""
    path = os.path.join(SPLIT, "rigify__%s.blend" % subject)
    if not os.path.isfile(path):
        raise FileNotFoundError("%s (set SKIN_RIGS to the folder of test rig files)" % path)
    return path


def kind_of(subject):
    for key, kind in (("hand", "hand"), ("foot", "foot"), ("head", "head"), ("quad", "quad"), ("wing", "wing")):
        if subject.startswith(key):
            return kind
    return "biped"


def open_rig(subject):
    bpy.ops.wm.open_mainfile(filepath=rig_path(subject), load_ui=False, use_scripts=False)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith('RIG '))
    meshes = sorted((o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('RGF ')),
                    key=lambda o: o.name)
    return rig, meshes


def _deform_parent(bone, deform):
    """Nearest ancestor that stands for a deform bone. Rigify hangs DEF bones under ORG bones,
    so ORG-x is read as DEF-x; control and MCH bones are walked through."""
    p = bone.parent
    while p is not None:
        if p.name in deform and p.name != bone.name:
            return p.name
        if p.name.startswith("ORG-"):
            stem = "DEF-" + p.name[4:]
            own = bone.name == stem or bone.name.startswith(stem + ".0")
            if not own:
                # A limb bone split in two continues from its second half.
                half = stem + ".001"
                if half in deform and re.search(r"(thigh|shin|upper_arm|forearm)\.[LR]$", stem):
                    return half
                if stem in deform:
                    return stem
        p = p.parent
    return None


def extract(rig, subject, keep_face):
    """Deform bones of the rig in world space (the rig file's row offset removed)."""
    mw = rig.matrix_world
    offset = mw.translation.copy()
    offset.z = 0.0
    bones = [b for b in rig.data.bones if b.use_deform]
    if not keep_face:
        bones = [b for b in bones if not FACE.match(b.name)]
    deform = {b.name for b in bones}
    out = {}
    for b in bones:
        out[b.name] = {
            "name": b.name,
            "head": list((mw @ b.head_local) - offset),
            "tail": list((mw @ b.tail_local) - offset),
            "z_axis": list((mw.to_3x3() @ b.matrix_local.to_3x3().col[2]).normalized()),
            "head_radius": b.head_radius,
            "tail_radius": b.tail_radius,
            "envelope_distance": b.envelope_distance,
            "parent": _deform_parent(b, deform),
        }
    if kind_of(subject) in ("quad", "wing"):
        _turn_tail_round(out)
    return _parents_first(out), list(offset)


def _turn_tail_round(bones):
    """Rigify runs the tail from its tip to the hips. For posing, the tail must hang from the
    hips, so those four bones are reversed (the bone segment stays where it is)."""
    chain = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003"]
    if not all(n in bones for n in chain) or "DEF-spine.004" not in bones:
        return
    parent = "DEF-spine.004"
    for name in reversed(chain):
        b = bones[name]
        b["head"], b["tail"] = b["tail"], b["head"]
        b["head_radius"], b["tail_radius"] = b["tail_radius"], b["head_radius"]
        b["parent"] = parent
        parent = name


def _parents_first(bones):
    done, order = set(), []

    def add(name, seen=()):
        if name in done:
            return
        if name in seen:
            raise RuntimeError("parent cycle at " + name)
        p = bones[name]["parent"]
        if p is not None:
            add(p, seen + (name,))
        done.add(name)
        order.append(bones[name])

    for n in bones:
        add(n)
    return order


def build_armature(bones, name="Bench Rig"):
    """A plain armature object at the origin: no constraints, no bendy segments."""
    data = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    from mathutils import Vector
    for b in bones:
        e = data.edit_bones.new(b["name"])
        e.head, e.tail = Vector(b["head"]), Vector(b["tail"])
        e.align_roll(Vector(b["z_axis"]))
        e.head_radius, e.tail_radius = b["head_radius"], b["tail_radius"]
        e.envelope_distance = b["envelope_distance"]
        if b["parent"]:
            e.parent = data.edit_bones[b["parent"]]
    bpy.ops.object.mode_set(mode='OBJECT')
    return obj
