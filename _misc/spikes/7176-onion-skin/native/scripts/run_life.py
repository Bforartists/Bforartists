"""Run lifetime cases, one process each, record exit codes. Usage: python run_life.py <char> [case[:env] ...]
env suffix: nohooks, noval"""
import subprocess, sys, os, json, uuid
EXE = r"D:\bfa_spikes_work\7176-native\bfa_build_windows_Lite_x64_vc17_Release\bin\bforartists.exe"
ROOT = r"D:\bfa_spikes_work\7176-native"
key = sys.argv[1]
cases = sys.argv[2:] or ["key_edit", "pose_edit", "time_tag", "modifier_edit", "constraint_add", "constraint_add_target", "modifier_add", "modifier_add_object_ref", "new_dependent", "unrelated_object", "hide_target", "delete_mesh", "delete_armature", "delete_scene", "undo", "undo_pose_with_cache", "load_file", "new_file", "scene_frame_driver", "exit_alive", "churn", "constraint_noguard", "delete_mesh:noval", "delete_scene:noval", "delete_armature:noval", "undo:nohooks", "load_file:nohooks", "new_file:nohooks", "exit_alive:nohooks"]
summary = {}
for c in cases:
    name, _, flag = c.partition(":")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    res = os.path.join(ROOT, "userres_life_" + uuid.uuid4().hex[:6]); os.makedirs(res)
    env["BLENDER_USER_RESOURCES"] = res
    if flag == "nohooks": env["BFA_GHOST_NO_HOOKS"] = "1"
    if flag == "noval": env["BFA_GHOST_NO_VALIDATE"] = "1"
    args = [EXE, "-b", "--factory-startup"]
    if name == "exit_alive": args += ["--debug-memory"]
    args += ["--python", os.path.join(ROOT, "scripts", "n2_lifetime.py"), "--", key, name]
    p = subprocess.run(args, env=env, capture_output=True, text=True, timeout=600)
    log = os.path.join(ROOT, "results", "log_life_%s_%s%s.txt" % (key, name, "_" + flag if flag else ""))
    open(log, "w", encoding="utf-8").write(p.stdout + "\n--STDERR--\n" + p.stderr)
    steps = [l for l in p.stdout.splitlines() if l.startswith("STEP") or l.startswith("CASE_DONE")]
    tail = [l for l in (p.stdout + p.stderr).splitlines() if "assert" in l.lower() or "Error" in l or "leak" in l.lower() or "Not freed" in l][:6]
    summary[c] = dict(exit=p.returncode, case_done=any(s.startswith("CASE_DONE") for s in steps), asserts_or_errors=tail)
    print(c, "exit", p.returncode, "done", summary[c]["case_done"], tail[:2]); sys.stdout.flush()
json.dump(summary, open(os.path.join(ROOT, "results", "life_summary_%s.json" % key), "w"), indent=1)
