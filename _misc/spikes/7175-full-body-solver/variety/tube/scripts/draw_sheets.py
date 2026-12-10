# exec'd by draw.py: sheets
def has(w): return w in which or "all" in which
if has("T12a"): tasks_sheet("T12", "base", ["G01", "G02", "G04", "G06"], "tube_T12_tasks_a.png", "Tentacle (12 bones, 2 m): G01 base pinned, tip arcs / G02 curl in / G04 both ends pinned, bow the middle / G06 nothing pinned", ("front", "top"))
if has("T12b"): tasks_sheet("T12", "base", ["G03", "G05", "G09", "G10"], "tube_T12_tasks_b.png", "Tentacle: G03 tip pinned, root moved / G05 middle pinned / G09 S curve / G10 swing around a post", ("front", "top"))
if has("SNa"): tasks_sheet("SN", "base", ["S01", "S02", "S03", "S05"], "tube_SN_tasks_a.png", "Snake (16 spine bones + head with two jaws): S01 head draws an S / S02 rear up / S03 curl then pin head, drag tail / S05 middle pinned", ("side", "top"))
if has("SNb"): tasks_sheet("SN", "base", ["S04", "S06", "S07", "S08"], "tube_SN_tasks_b.png", "Snake: S04 jaws (head pinned) / S06 both ends pinned, push the middle / S07 nothing pinned / S08 coil", ("side", "top"))
if has("C4"): tasks_sheet("C4", "base", ["Y01", "Y02", "Y03", "Y05"], "tube_C4_Y.png", "Y rig (root + two 3-bone limbs): Y01 limb A (trunk) tip / Y02 limb B (limb) tip, same moves / Y03 B tip pinned / Y05 both tips pinned, drag the root", ("front", "top"), foot="auto map: limb A = trunk, limb B = limb (tie on subtree size). ghost = start, solid = end, red ring = pinned, yellow x = last mouse target.")
if has("C2"): tasks_sheet("C2", "base", ["G01", "G02", "G04", "G10"], "tube_C2_tail_tasks.png", "Tail (6 bones, 0.9 m): G01 arc / G02 curl / G04 both ends pinned / G10 swing around a post", ("side", "top"))
if has("bend"):
    out = []
    for sj, views, ttl in (("T12", ("front", "top"), "Tentacle T12"), ("SN", ("side", "top"), "Snake SN")):
        z = load("caps_%s_pics.npz" % sj)
        cols = []
        for k, lab in (("default", "default map (preset puppet)"), ("share", "share group along the chain"), ("stages", "stages split in 3 (stiff base)"), ("stiff", "stiffness table 8 -> 1 + stiff flag")):
            cols.append(cap(z, "%s_0.5_90" % k, lab, "tip to 0.5 L at 90 deg, root pinned"))
        sheet("tube_bend_%s.png" % sj, "%s: the same tip target (0.5 L at 90 deg from the chain axis, root pinned), four settings" % ttl, cols, "ghost = straight start, solid = end. Numbers per joint in REPORT.md.", views=views)
if has("wrong"):
    cols = []
    z = load("caps_C1_wrong.npz"); cols.append(cap(z, "C1_pull_90", "A. 3-bone arm pulled out at 90 deg", "mouse 1.5 L away, root pinned: tip stops at 0.76 L, base will not swing (stiff root)"))
    z = load("caps_T12_wrong.npz"); cols.append(cap(z, "T12_taut_mid", "C. tentacle, both ends pinned, taut", "middle dragged 200 mm: moved 86 mm, pins slip 4.8 mm"))
    sheet("tube_what_went_wrong_a.png", "What went wrong (1): stops short at a wide angle / taut chain with both ends pinned", cols, "ghost = start, solid = end, red ring = pinned, yellow x = mouse target.", views=("front", "top"), size=(11, 8.5), common=False)
    z = load("caps_SN_wrong.npz"); cols = [cap(z, "SN_root_B_straight", "B1. snake: tail dragged to B (straight path)", "head pinned, straight start: chain buckles one way"), cap(z, "SN_root_B_detour", "B2. same mouse point B, reached via C and back", "same pins, same B: shape 1015 mm away")]
    sheet("tube_what_went_wrong_b.png", "What went wrong (2): one mouse point, two shapes (tail dragged to the pinned head)", cols, "ghost = start, solid = end, red ring = pinned head, yellow x = mouse target.", views=("side", "top"), size=(11, 8.5), common=False)
