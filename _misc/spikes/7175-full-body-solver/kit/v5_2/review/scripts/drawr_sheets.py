# sheets for drawr.py (exec'd there)
import glob


def task_info(L):
    out = {}
    for f in glob.glob(OUT + L + "/r_*.json"):
        d = json.load(open(f))
        for t in d.get("tasks", []):
            if t["route"] != "A": continue
            dr = t["drags"]
            out[(d["kind"], d["ver"], t["task"].split()[0])] = dict(name=t["task"], pops=sum(x["pops"] for x in dr), pin=sum(x["pops_in_reach"] for x in dr), popmax=max(x["pop_max_mm"] for x in dr),
                                                                      miss=dr[-1]["miss_release_mm"], free=max(x["free_moved_mm"] for x in dr))
    return out


def task_sheets(L="tasks2"):
    info = task_info(L)
    groups = {"a": ["T01", "T02", "T03", "T05"], "b": ["T06", "T07", "T09", "T11"], "c": ["T12", "T13", "T14", "T16"]}
    for kind in ("plain", "rigify"):
        for gname, tl in groups.items():
            if "tasks_" + kind + "_" + gname not in which and "tasks" not in which: continue
            cols = []
            for t in tl:
                part = "a" if int(t[1:]) <= 8 else "b"
                c51 = cap(L + "/caps_%s_v51_%s.npz" % (kind, part), t + "_A"); c52 = cap(L + "/caps_%s_v52_%s.npz" % (kind, part), t + "_A")
                c51["Xcmp"] = c52["X1"]; c52["Xcmp"] = c51["X1"]
                for ver, c in (("v5.1", c51), ("v5.2", c52)):
                    i_ = info[(kind, ver.replace(".", ""), t)]
                    c["head"] = "%s %s" % (t, ver)
                    c["cap"] = "%s\npops %d (in reach %d), worst %.0f mm\nmiss %.1f mm, free parts %.0f mm" % (i_["name"][4:][:34], i_["pops"], i_["pin"], i_["popmax"], i_["miss"], i_["free"])
                cols += [c51, c52]
            sheet("rv52_tasks_%s_%s.png" % (kind, gname), "End poses of animator tasks, %s: v5.1 (left) vs v5.2 (right) of each pair, route A" % kind, cols,
                  "pale ghost = rest pose, blue = end pose after the last release, red = more than 30 mm away from the other version's end pose, yellow x = last mouse target. Drawn from the evaluated rig mesh (headless).")


task_sheets()


def carry_sheet():
    if "carry" not in which: return
    cols = []
    for kind in ("plain", "rigify"):
        for ver, lab in (("v51", "v5.1: free arm keeps its room direction"), ("v52", "v5.2: free arm rigid on the chest"), ("v52mix", "review patch: shoulder carried, arm hangs")):
            c = cap("carry/caps_%s_%s_car.npz" % (kind, ver), "carry_1"); c["head"] = "%s %s" % (kind, {"v51": "v5.1", "v52": "v5.2", "v52mix": "patch carry-mix"}[ver])
            r = [x for x in json.load(open(OUT + "carry/r_%s_%s_car.json" % (kind, ver)))["carry3"] if x["case"].startswith("hips side 300, L hand")][0]
            c["cap"] = "%s\nchest tilt %.0f deg, R arm vs chest %.0f deg\nhead vs chest %.0f deg, R hand %+.0f mm up" % (lab, r["chest_tilt_deg"], r["free_arm_vs_chest_deg"]["R_upper"], r["head_vs_chest_deg"], r["hand_height_mm"]["R"])
            c["Xcmp"] = None
            cols.append(c)
    sheet("rv52_carry_three_ways.png", "Hips dragged 300 mm sideways with the left hand pinned: three ways to carry the free arm and head", cols,
          "pale ghost = rest pose (T pose), blue = pose at release, yellow x = mouse target. Same drag (60 smooth moves) on both rigs. Drawn from the evaluated rig mesh.", group=3)


def stall_chart():
    if "stall" not in which: return
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(15, 5.2), dpi=100)
    for ax, (key, title) in zip(axs, [("T12|B|0", "plain, feet + hips pinned: head top dragged down (task T12, route B)"), ("T09|A|1", "plain, feet + elbow pinned: hand placed (task T09 drag 2, route A)")]):
        for ver, col in (("v51", "#4a7ab0"), ("v52", "#d0502a")):
            z = np.load(OUT + "solo/raw_plain_%s_all.npz" % ver); g = lambda n: z[key + "##" + n]
            kd = g("kind"); t = np.cumsum(np.where(kd == 0, 30.0, 16.7)) / 1000.0
            ax.plot(t, g("miss"), color=col, lw=1.6, label="%s: dragged joint to mouse (mm)" % ver)
            if ver == "v52":
                ag = g("at_goal"); ax.fill_between(t, 0, g("miss").max() * 1.05, where=~ag, color=col, alpha=0.10, step="mid", label="v5.2 still on its way to the newest mouse point")
            ms = g("ms"); ax.plot(t, ms, color=col, lw=0.8, ls=":", label="%s: ms per call" % ver)
        ax.set_title(title, fontsize=10); ax.set_xlabel("seconds of mouse time (16.7 ms per mouse event, 30 ms per timer tick)"); ax.set_ylabel("mm  /  ms"); ax.legend(fontsize=8, loc="upper left"); ax.grid(alpha=0.3)
    fig.suptitle("v5.2 anytime step(): the shown pose can fall up to 250 mm behind the mouse for up to 1.4 s (solo run, no other process; v5.1 has no lag but hangs 150-330 ms on single moves)", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94)); save(fig, "rv52_stall_lag.png")


carry_sheet()
stall_chart()
