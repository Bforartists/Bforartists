"""patch_build2.py - review patch (build.py): rig recognition that survives Quick Bendy Bone, and B-Bone display size from the thickness."""
import os, sys
D = sys.argv[1]
p = os.path.join(D, 'build.py'); s = open(p).read()
old = "NAME_RE = re.compile(r'^([A-Z]+\\.)?(root|spine(\\.\\d{3})?|limb\\.[A-Z]+(\\.\\d{3})?(\\.[LR])?)$')"
new = """# Review patch: names are matched by their chain PREFIX (root, spine, limb.A, with the piece letter), not the full name: Quick Bendy Bone
# renames a converted chain (spine.bendy, spine.ctrl.001), and with the full-name rule Remove no longer saw the rig and a second run was
# refused only by a vertex group clash. Still name-based: a rig whose bones were renamed by hand is not recognised (see REVIEW.md).
NAME_RE = re.compile(r'^([A-Z]+\\.)?(root|spine|limb\\.[A-Z]+)(\\..+)?$')"""
assert old in s, 'name'; s = s.replace(old, new)
old = """        eb.use_deform = True
        eb.align_roll(_roll_target(t - h))"""
new = """        eb.use_deform = True
        # Review patch: B-Bone display size = half the thickness (the default 0.1 m drew boxes four times wider than the tentacle as soon as
        # Quick Bendy Bone switched the armature to B-Bone display)
        eb.bbone_x = eb.bbone_z = max(0.5 * min(float(b['rh']), float(b['rt'])), 1e-4)
        eb.align_roll(_roll_target(t - h))"""
assert old in s, 'bbone'; s = s.replace(old, new)
open(p, 'w').write(s)
print('patched')
