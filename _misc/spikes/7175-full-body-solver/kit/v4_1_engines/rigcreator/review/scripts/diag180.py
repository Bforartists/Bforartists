"""A control turned exactly 180 deg. (1) body control turned about its up axis by 170..190 deg: hand and hips drags, the puppet's read of the hand against the rig.
(2) head turned 180 deg about its own Y (static, no keys) and keyed 150-210: 0.1 mm and 1 mm hand drags, which controls are written, how far the head turns."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = sys.argv[:sys.argv.index("--") + 1] + ["keys"] if "--" in sys.argv else sys.argv + ["--", "keys"]
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cases.py")).read().split("\nt0 = time.time()")[0]
exec(compile(_src, "cases.py", "exec"), globals())
sts = [dict(name="body|Y%g" % a, group="b180", ops=[("turn", TR, "Y", a)]) for a in (170, 175, 179, 179.9, 180, 180.1, 181, 185, 190)]
sts += [dict(name="head|Y%g" % a, group="h180", ops=[("turn", "head", "Y", a)]) for a in (150, 179, 180, 181)]
sts += [dict(name="k|head Y 150-210|B", group="h180", keys=[("q", "head", "Y", [(1, 150), (21, 210)])], interp="BEZIER", drag_frames=[11, 10])]
for st in sts:
    for f in st.get("drag_frames", [1]):
        for role, size in (("hand", "full"), ("hips", "full"), ("hand", 1.0), ("hand", 0.1)):
            st2 = dict(st, frame=f); build(st2); sc.frame_set(f); upd()
            q0 = rot_of("head"); qb0 = rot_of(TR)
            run_row(st2, role, size, f)
            r = rows[-1]
            log("D180 %-22s f%-2d %-5s %-4s miss %8.2f read-off %8.2f pins %6.2f mesh %7.2f written %s" % (st["name"], f, role, size, r["miss_mm"], r["read_off_mm"], r["pins_mm"], r["mesh_change_mm"], r["written"]))
zero(); dump("rows.json", dict(rows=rows))
