"""VAR: pictures of the ARP light biped from the caps npz of rvw_arp.py. Mesh drawing from v5_3/scripts/drawr.py (imported, paths redirected). ghost = start, solid = end, red dots = pinned joints, yellow x = mouse target, dark lines = solver joints."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import drawr as D
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/arp/")
D.PIC = V + "pictures/"; os.makedirs(D.PIC, exist_ok=True)
Zt = np.load(V + "results/tasks2/caps_arp_v53_tasks.npz"); Zl = np.load(V + "results/limbs/caps_arp_v53_limbs.npz")
NAMES = list(Zt["names"]); F = Zt["FACES"]; PAR = Zt["parent"]
FEET = ["foot_L", "foot_R", "toe_L", "toe_R"]


def col(Z, key, head, cap, pins=(), tgt=True):
    d = dict(F=F, par=PAR, X0=Z[key + "|X0"].astype(float), X1=Z[key + "|X1"].astype(float), P1=Z[key + "|P1"].astype(float), tgt=(Z[key + "|target"].astype(float) if tgt and key + "|target" in Z.files else None), head=head, cap=cap, pins=[NAMES.index(p) for p in pins])
    return d


def panel(fig, x, w, c, views, lim):
    for r, view in enumerate(views):
        h = 0.80 / len(views)
        ax = fig.add_axes([x, 0.14 + (len(views) - 1 - r) * (h + 0.005), w - 0.006, h]); ax.set_aspect("equal"); ax.axis("off")
        D.mesh(ax, c["X0"], F, view, D.GHOST, 1, shade=False); D.mesh(ax, c["X1"], F, view, D.SOLID, 2)
        xy = D.proj(c["P1"], view); ax.add_collection(LineCollection([[xy[PAR[k]], xy[k]] for k in range(1, len(PAR)) if PAR[k] >= 0], colors="#1b2838", linewidths=0.6, zorder=3))
        for j in c["pins"]: ax.plot([xy[j, 0]], [xy[j, 1]], "o", color="#d62020", ms=7, mec="white", mew=0.8, zorder=5)
        if c.get("tgt") is not None: q = D.proj(c["tgt"][None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=4)
        lo, hi = lim[view]; ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1])
        if r == 0: ax.set_title(c["head"], fontsize=9.5, fontweight="bold")
        ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
    fig.text(x + 0.003, 0.13, c["cap"], fontsize=7.6, family="monospace", va="top")


def sheet(name, title, cols, foot, views=("front", "side")):
    n = len(cols); fig = plt.figure(figsize=(16, 10.5), dpi=100); fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.99)
    lim = D.limits([dict(X0=c["X0"], X1=c["X1"], tgt=c["tgt"]) for c in cols], views)
    for i, c in enumerate(cols): panel(fig, 0.005 + i * (0.99 / n), 0.99 / n, c, views, lim)
    fig.text(0.5, 0.006, foot, ha="center", fontsize=8.5); D.save(fig, name)


T = lambda k, h, c, p, tg=True: col(Zt, k, h, c, p, tg)
which = sys.argv[1].split(",")
foot = "ghost = start, solid = end, red dots = pinned joints, yellow x = where the mouse ended, dark lines = puppet joints. Auto-Rig Pro light biped, FK, puppet preset, evaluated rig mesh."
if "s1" in which:
    sheet("arp_1_reach_and_step.png", "ARP light biped: hand reaches and a step (route A of each task)", [
        T("T01_A", "T01 hips pinned: hand up, forward, down", "hips pinned; last drag hand forward-down\nmiss 0.9 mm, 2 pops (19 mm)", ["hips"]),
        T("T02_A", "T02 hips + head pinned: hand forward", "hand 300 mm past reach, back arches\nmiss 129 mm (out of reach)", ["hips", "head"]),
        T("T05_A", "T05 step forward, shift weight", "feet pinned, hips forward-down\n0 pops, miss 4 mm", FEET),
        T("T06_A", "T06 feet pinned: left hand to right knee", "miss 11 mm, 6 pops (73 mm worst)", FEET)], foot)
if "s2" in which:
    sheet("arp_2_crouch_chest_head.png", "ARP light biped: crouch, elbow pinned, chest, head", [
        T("T07_A", "T07 crouch, then hand to floor", "feet pinned; hips down 350 asked,\nankles stop it ~290 mm; hand misses 192 mm", FEET),
        T("T09_A", "T09 elbow pinned: place the hand", "feet + right elbow pinned\nmiss 2.7 mm, 25 pops (wrist/elbow swings)", FEET + ["farm_R"]),
        T("T11_A", "T11 feet pinned: chest back, side, forward", "chest block moves, spine barely bends\nmiss 12 mm, 0 pops", FEET),
        T("T12_A", "T12 feet + hips pinned: head looks down", "miss 27 mm, route A-B differ 141 mm", FEET + ["hips"])], foot)
if "s3" in which:
    sheet("arp_3_knee_sideways_hands.png", "ARP light biped: knee up, hips sideways, hands and feet pinned, shoulder pinned", [
        T("T14_A", "T14 knee up, then foot onto a step", "foot_R pinned; foot 300 fwd 250 up\nmiss 10 mm, knee bends ~78 deg", ["foot_R", "toe_R"]),
        T("T16_A", "T16 left hand pinned: hips sideways", "hips 300 mm right: miss 165 mm,\nfree right arm rises 551 mm (rigid)", ["hand_L"]),
        T("T03_A", "T03 hands + feet pinned: shift hips", "miss 18 mm; knees move 206 mm", FEET + ["hand_L", "hand_R"]),
        T("T08_A", "T08 shoulder pinned: sweep the arm", "miss 0.8 mm, 1 pop of 3 mm", FEET + ["uarm_R"])], foot)
if "s4" in which:
    sheet("arp_4_wrong_things.png", "ARP light biped: what looks wrong or surprises", [
        col(Zl, "kneeup", "Knee dragged up: leg stays straight", "knee bend 5.5 deg, miss 10 mm\n(foot sticks out like a stick)", ["foot_R", "toe_R"]),
        col(Zl, "fk2ik_crouch30", "Switch FK to IK after a crouch", "no snapping: mesh jumps 261 mm\n(ghost = FK pose, solid = IK as stored)", [], tgt=False),
        T("T07_A", "Crouch limit: ankles stop the squat", "hips 290 of 350 mm down, hand 192 mm\nshort of the floor", FEET),
        T("T16_A", "Free arm flies up when hips move sideways", "carry rigid: +551 mm; hang +148; room +69", ["hand_L"])], foot)
if "s5" in which:
    sheet("arp_5_arm_cases.png", "ARP light biped: elbow direction for five arm targets (feet pinned)", [
        col(Zl, "arm_chest", "hand to chest", "right elbow 116 deg, flares out 204 mm", FEET),
        col(Zl, "arm_shoulder", "hand to other shoulder", "elbow 88 deg", FEET),
        col(Zl, "arm_mouth", "hand to mouth", "elbow 96 deg, out 190 mm, up 55", FEET),
        col(Zl, "arm_overhead", "hand overhead", "elbow 49 deg", FEET)], foot)
