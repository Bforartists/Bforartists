"""Own script. Makes rig_tests_cr.py: a copy of the frozen v4.1 rig_tests.py with three small patches so that touchkeys / dragkeys / repeat run on CloudRig,
where every control is Euler (the kit picks 'upper_arm_fk.L' or a quaternion control, which does not exist here). The kit's code under test (puppet.py, solver) is untouched.
Patches: (1) HERE points to the frozen code folder, (2) the quat / axis control is FK-UpperArm.L, (3) for kind quat the control's rotation mode is set to QUATERNION."""
src = open((__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code/rig_tests.py")).read()
a = 'HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\\\", "/")'
assert a in src
src = src.replace(a, 'HERE = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code")   # PATCH 1')
b = 'else: c = "upper_arm_fk.L" if "upper_arm_fk.L" in FK_CTL else next(x for x in FK_CTL if ctl_mode(x) == "QUATERNION"); a = 0'
assert b in src
src = src.replace(b, 'else: c = "FK-UpperArm.L"; a = 0   # PATCH 2')
c = '    if kind == "axis": pb.rotation_mode = \'AXIS_ANGLE\''
assert c in src
src = src.replace(c, c + '\n    if kind == "quat": pb.rotation_mode = \'QUATERNION\'   # PATCH 3')
open((__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1_engines/cloudrig/scripts/rig_tests_cr.py"), "w").write(src)
print("ok")
