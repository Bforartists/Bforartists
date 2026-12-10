
import sys
which = sys.argv[1].split(",") if len(sys.argv) > 1 else []
NL = chr(10)


def carry_sheets():
    if "carry" not in which: return
    modes = (("rigid", "rigid (default, V5.2): arm and head keep their pose relative to the chest"), ("hang", "hang: shoulder carried, arm hangs from it"), ("room", "room: arms stay in the room, head follows the chest"))
    for case, fname, title in (("carry_1", "v53_carry_hips_sideways.png", "Hips dragged 300 mm sideways, left hand pinned: the three carry modes (V5.3), both rigs"),
                               ("carry_2", "v53_carry_chest_forward.png", "Chest dragged 200 mm forward, nothing pinned: the three carry modes (V5.3), both rigs")):
        cols = []
        for kind in ("plain", "rigify"):
            for mo, lab in modes:
                c = cap("carry_final/caps_%s_v53%s_cp.npz" % (kind, mo), case); c["head"] = "%s, %s" % (kind, mo)
                r = json.load(open(OUT + "carry_final/r_%s_v53%s_cp.json" % (kind, mo)))["carrypic"][int(case[-1]) - 1]
                c["cap"] = NL.join([lab[:40], "chest tilt %.0f deg, R arm vs chest %.0f deg" % (r["chest_tilt_deg"], r["R_arm_vs_chest_deg"]),
                                    "L arm vs chest %.0f deg, head vs chest %.0f deg" % (r["L_arm_vs_chest_deg"], r["head_vs_chest_deg"]), "R hand %+.0f mm up, L hand %+.0f mm" % (r["R_hand_up_mm"], r["L_hand_up_mm"])])
                c["Xcmp"] = None; cols.append(c)
        sheet(fname, title, cols, "pale ghost = pose before the drag, blue = pose at release, yellow x = mouse target. 60 smooth moves, evaluated rig mesh, same drag on all six.", group=3, size=(17, 11))


def elbow_sheet():
    if "elbow" not in which: return
    cols = []
    for kind in ("plain", "rigify"):
        for ver, lab in (("v52", "V5.2"), ("v53", "V5.3")):
            c = cap("elbowpic/caps_%s_%s_ep.npz" % (kind, ver), "elbow_1")
            r = json.load(open(OUT + "elbowpic/r_%s_%s_ep.json" % (kind, ver)))["elbowpic"][1]
            c["head"] = "%s %s" % (kind, lab); c["Xcmp"] = c["X0"]; c["hot_mm"] = 20.0
            c["cap"] = NL.join(["hand placed, elbow pinned", "chest moved %.0f mm, head %.0f mm" % (r["chest_mm"], r["head_mm"]), "hand %.1f mm from the mouse" % r["miss"], "red = moved more than 20 mm"])
            cols.append(c)
    sheet("v53_hand_around_pinned_elbow.png", "Hand placed around a pinned elbow (feet pinned): before (V5.2) and now (V5.3)", cols, "pale ghost = pose before the hand drag (elbow already placed and pinned), blue = pose at release, red = parts that moved more than 20 mm, yellow x = mouse target.", group=2, size=(15, 9))


def stall_chart():
    if "stall" not in which: return
    fig, axs = plt.subplots(1, 2, figsize=(15, 5.4), dpi=100)
    for ax, (key, title) in zip(axs, [("T12|B|0", "plain, feet + hips pinned: head top dragged down (T12, route B)"), ("T09|A|1", "plain, feet + elbow pinned: hand placed around the elbow (T09 drag 2, route A)")]):
        for ver, col, lab in (("v52", "#d0502a", "V5.2"), ("v53", "#2a7a3a", "V5.3")):
            z = np.load(OUT + "solo/raw_plain_%s_all.npz" % ver); g = lambda n: z[key + "##" + n]
            t = g("wall") / 1000.0; miss = g("miss")
            ax.plot(t, miss, color=col, lw=1.6, label="%s: dragged joint to mouse (mm)" % lab)
            ag = g("att") if ver == "v53" else g("at_goal")
            ax.fill_between(t, 0, miss.max() * 1.05, where=~ag.astype(bool), color=col, alpha=0.12, step="mid", label="%s: newest mouse point not yet solved%s" % (lab, " (even loosely)" if ver == "v53" else ""))
        ax.set_title(title, fontsize=10); ax.set_xlabel("seconds of real time (mouse events 16.7 ms apart, compute time included)"); ax.set_ylabel("mm"); ax.legend(fontsize=8, loc="upper left"); ax.grid(alpha=0.3)
    fig.suptitle("Stall: how far the shown pose is from the mouse over time, V5.2 against V5.3 (solo run, same scripted hand paths)", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94)); save(fig, "v53_stall_lag.png")


carry_sheets(); elbow_sheet(); stall_chart()
