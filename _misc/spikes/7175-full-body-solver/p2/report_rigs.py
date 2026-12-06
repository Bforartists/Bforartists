"""Builds RIGS_RESULTS.md (part 2) from p2/results/*.json plus the hand-written notes in rig_notes.py. Run: python report_rigs.py"""
import json, os, glob
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "RIGS_RESULTS.md")
from rig_notes import NOTES, LICENCE, WALLS, GENERALISED
ORDER = [("plainskel", "Plain game skeleton (FBX, local measurement only)"), ("sky", "animation_fundamental_rigs_release_01 / sky.blend"), ("rain", "Rain v2 / rain_v2.1.blend"),
         ("cartoon", "Fantasy Cartoon Character / cartoon_character.blend"), ("gamechar", "Game character rig (local measurement only) / game-character.blend"), ("mrb", "MrBHead.blend")]
def load(p):
    return json.load(open(p)) if os.path.exists(p) else None
def f(x, n=1): return ("%." + str(n) + "f") % x
R = {k: (load(os.path.join(HERE, "results", "inv_%s.json" % k)), load(os.path.join(HERE, "results", "run_%s.json" % k))) for k, _ in ORDER}
def wb(run, drag, mesh=True, mode="fk"):
    if not run: return None
    lst = run.get("writeback_ik", []) if mode == "ik" else run.get("writeback", [])
    for w in lst:
        if w["drag"] == drag and w["with_mesh"] == mesh: return w
def arm(inv, run):
    if not inv: return None
    for a in inv["armatures"]:
        if run and a["name"] == run.get("armature"): return a
    return inv["armatures"][0] if inv["armatures"] else None
out = []; w = out.append
w("# Part 2: the full body solver on rigs we did not build\n")
w("Throwaway research spike (issue 7175). Every number comes from `p2/results/*.json`, produced by the scripts in `p2/` with the existing Release build in background mode "
  "(`--disable-autoexec`, no window, nothing saved, library files read only). Headless means no drawing, no GPU, no viewport: timings are rig evaluation plus numpy, not frame times. "
  "The solver is the one of part 1, unchanged (`../skel.py`, `../solvers.py`, damped least squares with Levenberg-Marquardt damping). Estimates are marked as estimates.\n")
w("## Comparison table\n")
w("Write-back error = distance between the deform bone heads read from the evaluated rig and the solver's joint positions, in mm (rig scaled so the character is about 1.75 m where needed). "
  "Drags: D1 hand arc, D3 hips down and sideways (crouch), D5 both feet and both hands pinned, hips dragged. 'Feet' = pinned feet and toes max over the drag. "
  "'Full step' = solve + write + rig update(s) + evaluation of the character meshes, median over 300 steps, D1.\n")
hdr = ["rig", "bones", "mesh vertices (visible character meshes, as evaluated)", "rig update ms (armature only / with meshes, median)", "joints guessed without help / total", "corrections needed", "write-back error mm D1 (feet max, hand mean/max, worst joint max)", "write-back error mm D3 / D5 (worst joint max)", "full step ms D1 (updates per step), steps/s", "blockers"]
w("| " + " | ".join(hdr) + " |"); w("|" + "|".join("---" for _ in hdr) + "|")
for k, title in ORDER:
    inv, run = R[k]; a = arm(inv, run)
    if not run or "score" not in run:
        w("| %s | %s | - | - | - | - | - | - | - | %s |" % (k, a["bones"] if a else "-", (run or {}).get("blocker", "no run")))
        continue
    d1, d3, d5 = wb(run, "D1"), wb(run, "D3"), wb(run, "D5")
    u = run["cost"]["update_ms"]
    w("| %s | %d (%d deform, %d with custom shape) | %d | %s / %s | %d / %d | %d | feet %s, hand %s / %s, worst %s | %s / %s | %s (%d), %s | %s |" % (
        k, a["bones"], a["deform"], a["likely_controls"], run["cost"]["char_mesh_visible_evaluated_verts"], f(u["armature_only"]["median"], 2), f(u["with_meshes"]["median"], 2),
        run["score"]["joints_guessed_without_help"], run["score"]["joints_total"], len(run["score"]["corrections"]),
        f(d1["err_mm"]["pinned_feet_and_toes"]["max"], 2), f(d1["err_mm"]["dragged"]["mean"], 2), f(d1["err_mm"]["dragged"]["max"], 2), f(d1["err_mm"]["worst_joint_vs_solver"]["max"], 2),
        f(d3["err_mm"]["worst_joint_vs_solver"]["max"], 1), f(d5["err_mm"]["worst_joint_vs_solver"]["max"], 1),
        f(d1["ms"]["total"]["median"], 1), round(d1["rig_updates_per_step"]), f(d1["steps_per_second_median"], 0), NOTES[k]["blockers"]))
w("")
w("Part 1 for comparison (Rigify meta-rig generated here, 706 bones, 100k stand-in mesh, one update per step): rig update about 2.5 ms, full step about 6 to 9 ms, feet 0.07 mm, hand 0.19/0.37 mm, worst joint 0.001 mm.\n")
w("How to read the error columns: 'worst joint' compares every one of the 20 body joints with the solver, so it includes joints whose control pivot is not where the deform bone is (see Walls). "
  "The drag columns of D3 and D5 in the per-rig tables also include the solver's own tracking error (the hips target is a crouch scaled with the leg length and can be out of reach); the write-back column is the one that measures the rig.\n")

for k, title in ORDER:
    inv, run = R[k]; a = arm(inv, run); n = NOTES[k]
    w("## %s\n" % title)
    w("Licence as stated next to the files: %s\n" % LICENCE[k])
    if inv:
        w("### a. Inventory\n")
        rows = [["Blender version the file was saved with", ("%d.%d.%d" % tuple(inv["file_saved_with"])) if inv.get("file_saved_with") else "n/a (FBX, no .blend)"],
                ["opened by", inv["import_info"].get("opened_via") or inv["import_info"].get("fbx_operator")],
                ["armature objects in the file", ", ".join("%s (%d bones)" % (x["name"], x["bones"]) for x in inv["armatures"][:12]) + (" ..." if len(inv["armatures"]) > 12 else "")],
                ["character armature used", "%s: %d bones, %d deform, %d non-deform, %d with a custom shape (likely controls), %d prefixed helper bones (MCH/ORG/DEF/...)" % (a["name"], a["bones"], a["deform"], a["non_deform"], a["likely_controls"], a["prefixed_helpers"])],
                ["constraints / drivers", "%d constraints, %d drivers" % (a["constraints"], a["drivers"])],
                ["drivers that need scripts or fail without them", "%d python-expression drivers, %d invalid drivers%s" % (a["drivers_python_expression"], a["drivers_invalid_without_scripts"], (" (e.g. %s)" % a["invalid_examples"][0][0]) if a["invalid_examples"] else "")],
                ["text datablocks", ", ".join("%s (%d lines)" % (t["name"], t["lines"]) for t in inv["texts"]) or "none"],
                ["character meshes (armature modifier or parented)", "%d objects, %d vertices as evaluated by the depsgraph (viewport settings); subdivision: %s" % (len(a["meshes"]), a["mesh_verts_evaluated_total"],
                    "; ".join(sorted(set("%s viewport %d / render %d%s" % (s["name"], s["viewport"], s["render"], "" if s["show_viewport"] else " (off in viewport)") for m in a["meshes"] for s in m["subsurf"]))[:4]) or "none")],
                ["linked libraries / missing files", "%s; missing image files: %d of %d" % ("; ".join("%s (%s)" % (l["name"], "found" if l["exists"] else "MISSING") for l in inv["libraries"]) or "no linked libraries", inv["missing_images"], inv["images"])],
                ["object transform", "scale %s, rotation %s deg" % (a["matrix_world_scale"], a["matrix_world_euler_deg"])]]
        w("| item | value |\n|---|---|")
        for r_ in rows: w("| %s | %s |" % tuple(r_))
        w("")
    if not run or "cost" not in run:
        w("No run: %s\n" % (run or {}).get("blocker", n["blockers"])); w(n["text"] + "\n"); continue
    u = run["cost"]["update_ms"]
    w("### b. Rig cost\n")
    w("One pose update after changing one control (`view_layer.update()`), 300 repetitions, limbs in FK: armature only median %s ms, p95 %s ms; with the character's real meshes evaluated (%d vertices, first vertex of each mesh read to force the evaluation) median %s ms, p95 %s ms. Check that the meshes really deform: largest vertex shift after a big hand rotation %s (scene units). Headless: no drawing.\n" % (
        f(u["armature_only"]["median"], 2), f(u["armature_only"]["p95"], 2), run["cost"]["char_mesh_visible_evaluated_verts"], f(u["with_meshes"]["median"], 2), f(u["with_meshes"]["p95"], 2), f(run["deform_check_max_vertex_shift"], 3)))
    sc = run["score"]
    w("### c. Guessing the rig description\n")
    w("The generic guesser (`guess.py`, same code for every rig) resolved %d of %d body joints to a deform bone; %d joints were right in both deform bone and control with no help; %d needed a correction (table). "
      "Strict count: anything I only got right after looking at the rig counts as a correction. Guess time %s ms.\n" % (22 - len(run["unresolved"]), 22, sc["joints_guessed_without_help"], len(sc["corrections"]), f(run["guess_seconds"] * 1e3, 0)))
    if run["guess"]["root"]:
        w("Guessed root/torso control: rotation `%s`, translation `%s`, world root `%s`. Guessed switch properties: %s.\n" % (run["guess"]["root"]["rotation_control"], run["guess"]["root"]["translation_control"], run["guess"]["root"]["world_root"],
          ", ".join("%s: %s [%s]" % (l, s["bone"], s["prop"]) for l, s in run["guess"]["switches"].items()) or "none found"))
    if sc["corrections"]:
        w("| joint | what | guessed | final (hand-written) | kind of knowledge | why |\n|---|---|---|---|---|---|")
        for c in sc["corrections"]: w("| %s | %s | %s | %s | %s | %s |" % (c["joint"], c["what"], c["guessed"], c["final"], c["kind"], c.get("why", "")))
        w("")
    else:
        w("No corrections.\n")
    w("Kinds of knowledge: %s.\n" % (", ".join("%s: %d" % kv for kv in sc["by_kind"].items()) or "none"))
    w("### d. Write-back accuracy\n")
    sw = run["switch_info"]
    if sw:
        w("IK/FK switch properties found by the guesser: " + "; ".join("%s: `%s[%s]` default %s, FK value %s%s" % (l, s["bone"], s["prop"], s.get("original"), s.get("fk_value"), "" if s.get("default_is_fk") else " (the limb is in IK by default)") for l, s in sw.items()) +
          ". For the FK tests these property values were set to the FK value and restored afterwards (property values only; nothing added or removed).\n")
    w("All write-back tests start from the true rest pose (all pose bone transforms zero; the skeleton is built from the rest pose); the file's own pose is restored at the end.\n")
    w("| drag | mesh | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | pinned hands max | step ms median / p95 | steps/s |\n|---|---|---|---|---|---|---|---|---|")
    for x in run["writeback"]:
        e = x["err_mm"]
        w("| %s | %s | %.1f | %s / %s | %s / %s | %s / %s | %s | %s / %s | %s |" % (x["drag"], "real meshes" if x["with_mesh"] else "no mesh evaluation", x["rig_updates_per_step"], f(e["pinned_feet_and_toes"]["mean"], 2), f(e["pinned_feet_and_toes"]["max"], 2),
            f(e["dragged"]["mean"], 2), f(e["dragged"]["max"], 2), f(e["worst_joint_vs_solver"]["mean"], 2), f(e["worst_joint_vs_solver"]["max"], 2), f(e["pinned_hands"]["max"], 2) if "pinned_hands" in e else "-",
            f(x["ms"]["total"]["median"], 1), f(x["ms"]["total"]["p95"], 1), f(x["steps_per_second_median"], 0)))
    w("")
    d3 = wb(run, "D3")
    if d3:
        top = sorted(d3["per_joint_max_mm"].items(), key=lambda kv: -kv[1])[:5]
        w("Worst joints in D3 (max mm): " + ", ".join("%s %s" % kv for kv in top) + ". Rest baseline (deform bone heads vs the skeleton at rest): max %s mm at %s.\n" % (f(d3["rest_baseline_mm_max"], 2), d3["rest_baseline_mm_worst_joint"]))
    if run.get("writeback_ik"):
        w("**Limbs in IK** (switch properties set to IK, hands and feet written to the IK controls, elbows and knees to the pole controls, rest as FK):\n")
        w("| drag | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | step ms median | IK targets |\n|---|---|---|---|---|---|---|")
        for x in run["writeback_ik"]:
            e = x["err_mm"]
            w("| %s | %.1f | %s / %s | %s / %s | %s / %s | %s | %s |" % (x["drag"], x["rig_updates_per_step"], f(e["pinned_feet_and_toes"]["mean"], 2), f(e["pinned_feet_and_toes"]["max"], 2), f(e["dragged"]["mean"], 2), f(e["dragged"]["max"], 2),
                f(e["worst_joint_vs_solver"]["mean"], 2), f(e["worst_joint_vs_solver"]["max"], 2), f(x["ms"]["total"]["median"], 1), "; ".join("%s: %s / pole %s" % (j, v["control"], v["pole_control"]) for j, v in x["ik_targets"].items())))
        w("")
    w("### e. Full step cost\n")
    d1 = wb(run, "D1")
    w("Hand drag D1 with the real meshes: median %s ms per step (%s steps/s), solve %s ms, write %s ms, rig update(s) with mesh evaluation %s ms, %.0f rig update(s) per step. Without mesh evaluation: %s ms. Headless; excludes drawing.\n" % (
        f(d1["ms"]["total"]["median"], 1), f(d1["steps_per_second_median"], 0), f(d1["ms"]["solve"]["median"], 2), f(d1["ms"]["write"]["median"], 2), f(d1["ms"]["update"]["median"], 2), d1["rig_updates_per_step"],
        f(wb(run, "D1", mesh=False)["ms"]["total"]["median"], 1) if wb(run, "D1", mesh=False) else "-"))
    na = run["nothing_added"]
    w("### f. Nothing added\n")
    w("Bones %s -> %s, constraints %s -> %s, drivers %s -> %s, bone collections %s -> %s; identical (names of bones and constraints, custom property keys on bones, object and armature): %s; custom property values restored: %s.\n" % (
        na["before"]["bones"], na["after"]["bones"], na["before"]["constraints"], na["after"]["constraints"], na["before"]["drivers"], na["after"]["drivers"], na["before"]["collections"], na["after"]["collections"],
        "yes" if all(na["identical"].values()) else "NO: " + ", ".join(k for k, v in na["identical"].items() if not v), na["props_restored"]))
    w("### Notes\n")
    w(n["text"] + "\n")

w("## What generalised, what did not\n")
w(GENERALISED + "\n")
w("## Walls found\n")
for i, (title, ev) in enumerate(WALLS, 1):
    w("%d. **%s** %s\n" % (i, title, ev))
open(OUT, "w", encoding="utf-8").write("\n".join(out))
print("wrote", OUT, len("\n".join(out)))
