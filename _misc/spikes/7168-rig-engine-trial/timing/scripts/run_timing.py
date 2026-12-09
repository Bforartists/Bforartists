"""Sequential timing pass. One process at a time, -t 1, section C only, rounds interleaved with rotated row order.
usage: python run_timing.py <round list e.g. 1,2,3,4,5> [--rows a,b,c] [--only-new]
Raw results: raw/r<k>__<row>.json (harness output), raw/r<k>__<row>.meta.json (wall time, return code, load sample)."""
import json, os, subprocess, sys, time, hashlib, shutil

T = "<work>/timing"
E = "<work>/engines"
S = "<rigs>/"
H = "<work>/method/harness_v2.py"
BF = "<bforartists>/bin/bforartists.exe"
SHA = "66dd189c2e8fdd181565ad74d14bd2468806311134bf383f2a966b68eb09f87f"
assert hashlib.sha256(open(H, "rb").read()).hexdigest() == SHA, "harness changed"

B = T + "/blend"
# row id -> (blend file, config, user resources, extra command-line args before the file)
ROWS = [
    ("rigify_leg", S + "/rigify__leg_single.blend", E + "/rigify/configs/rigify__leg_single.json", "plain", []),
    ("rigify_biped", S + "/rigify__biped_light.blend", E + "/rigify/configs/rigify__biped_light.json", "plain", []),
    ("rigify_light_leg", B + "/rigify_light_leg.blend", T + "/configs/rigify_light_leg.json", "plain", []),
    ("rigify_light_biped", B + "/rigify_light_biped.blend", T + "/configs/rigify_light_biped.json", "plain", []),
    ("arp_leg", S + "/arp__leg_single.blend", E + "/arp/configs/arp__leg_single.json", "plain", []),
    ("arp_biped", S + "/arp__biped_light.blend", E + "/arp/configs/arp__biped_light.json", "plain", []),
    ("arp_light_leg", B + "/arp_light_leg.blend", E + "/arp/configs/arp__leg_single.json", "plain", []),
    ("arp_light_biped", B + "/arp_light_biped.blend", E + "/arp/configs/arp__biped_light.json", "plain", []),
    ("cloudrig_leg", S + "/cloudrig__leg_single.blend", E + "/cloudrig/configs/cloudrig__leg_single.json", "plain", []),
    ("cloudrig_biped", S + "/cloudrig__biped_light.blend", E + "/cloudrig/configs/cloudrig__biped_light.json", "plain", []),
    ("cloudrig_light_leg", B + "/cloudrig_light_leg.blend", E + "/cloudrig/configs/cloudrig__leg_single.json", "plain", []),
    ("cloudrig_light_biped", B + "/cloudrig_light_biped.blend", T + "/configs/cloudrig_light_biped.json", "plain", []),
    ("rigcreator_leg", S + "/rigcreator__leg_single.blend", E + "/rigcreator/configs/rigcreator__leg_single.json", "plain", []),
    ("rigcreator_biped_addon_off", S + "/rigcreator__biped_light.blend", E + "/rigcreator/configs/rigcreator__biped_light.json", "plain", []),
    ("rigcreator_biped_addon_on", S + "/rigcreator__biped_light.blend", E + "/rigcreator/configs_on/rigcreator__biped_light.json", "rc_on",
     ["--addons", "bl_ext.user_default.rig_creator"]),
    ("mixamo_leg_cut", E + "/mixamo/mixamo__leg_isolated.blend", E + "/mixamo/configs/mixamo__leg_isolated.json", "plain", []),
    ("mixamo_leg_engine_made", E + "/mixamo/review/mixamo__leg_engine_made.blend", E + "/mixamo/configs/mixamo__leg_isolated.json", "plain", []),
    ("mixamo_biped", S + "/mixamo__biped_light.blend", E + "/mixamo/configs/mixamo__biped_light.json", "plain", []),
    ("mixamo_lt123_leg", B + "/mixamo_lt123_leg.blend", E + "/mixamo/configs/mixamo__leg_isolated.json", "plain", []),
    ("mixamo_lt123_biped", B + "/mixamo_lt123_biped.blend", E + "/mixamo/configs/mixamo__biped_light.json", "plain", []),
    ("own_leg_zero", E + "/own/blend/own2__leg_single__zero.blend", E + "/own/configs/h_own2__leg_single__zero.json", "plain", []),
    ("own_leg_drv", E + "/own/blend/own2__leg_single__drv.blend", E + "/own/configs/h_own2__leg_single__drv.json", "plain", []),
    ("own_biped_zero", E + "/own/blend/own2__biped__zero.blend", E + "/own/configs/h_own2__biped__zero.json", "plain", []),
    ("own_biped_drv", E + "/own/blend/own2__biped__drv.blend", E + "/own/configs/h_own2__biped__drv.json", "plain", []),
    ("own_prod_curl", E + "/own/review/blend/prod_curl.blend", T + "/configs/own2r__biped_prod_curl.json", "plain", []),
]
REF_ID = "ref_chains"
REF_SIZES = "12,22,29,31,35,42,49,53,57,74,85,98,123,160,176,200,210,222,242,338,962"

RES = {"plain": T + "/userres/plain", "rc_on": T + "/userres/rc_on"}
for v in RES.values():
    os.makedirs(v, exist_ok=True)


def load_sample():
    """total CPU percentage over 3 s and the busiest other processes, via PowerShell counters"""
    ps = ("$c=(Get-Counter '\\Processor(_Total)\\% Processor Time' -SampleInterval 1 -MaxSamples 3).CounterSamples.CookedValue;"
          "($c | Measure-Object -Average).Average")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
        return round(float(r.stdout.strip().replace(",", ".")), 1)
    except Exception as e:
        return None


def run_row(rnd, rid, blend, cfg, res, extra):
    out = "%s/raw/r%d__%s.json" % (T, rnd, rid)
    env = dict(os.environ)
    env["BLENDER_USER_RESOURCES"] = RES[res]
    env["TEMP"] = env["TMP"] = T + "/tmp"
    work = "%s/work/%s" % (T, rid)
    os.makedirs(work, exist_ok=True)
    cmd = [BF, "-b", "-t", "1", "--factory-startup"] + extra + [blend, "--python-exit-code", "1", "--python", H, "--",
           cfg, out, "--work", work, "--only", "C"]
    return cmd, env, out


def go(rnd, rid, cmd, env, out, meta_extra=None):
    cpu = load_sample()
    t0 = time.time()
    log = open("%s/logs/r%d__%s.log" % (T, rnd, rid), "w")
    p = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT)
    pid = p.pid
    rc = p.wait()
    log.close()
    meta = {"round": rnd, "row": rid, "pid": pid, "returncode": rc, "wall_s": round(time.time() - t0, 1),
            "cpu_percent_before": cpu, "started": time.strftime("%H:%M:%S", time.localtime(t0)), "output_exists": os.path.exists(out)}
    if meta_extra:
        meta.update(meta_extra)
    json.dump(meta, open(out.replace(".json", ".meta.json"), "w"), indent=1)
    return meta


def drift_bad(out):
    try:
        d = json.load(open(out))
        dr = d["C_cost"]["reference_chain"]["drift_between_before_and_after_percent"]
        return max(dr["frame_step"], dr["full_reevaluation"])
    except Exception:
        try:
            d = json.load(open(out))
            for k, v in d.items():
                if isinstance(v, dict) and "reference_chain" in v:
                    dr = v["reference_chain"]["drift_between_before_and_after_percent"]
                    return max(dr["frame_step"], dr["full_reevaluation"])
        except Exception:
            pass
        return None


def main():
    rounds = [int(x) for x in sys.argv[1].split(",")]
    only = None
    if "--rows" in sys.argv:
        only = sys.argv[sys.argv.index("--rows") + 1].split(",")
    skip_done = "--skip-done" in sys.argv
    all_rows = ROWS + [(REF_ID, None, None, "plain", [])]
    n = len(all_rows)
    for rnd in rounds:
        off = ((rnd - 1) * 6) % n
        order = all_rows[off:] + all_rows[:off]
        print("ROUND", rnd, "order", [r[0] for r in order], flush=True)
        for (rid, blend, cfg, res, extra) in order:
            if only and rid not in only:
                continue
            out_probe = "%s/raw/r%d__%s.json" % (T, rnd, rid)
            if skip_done and os.path.exists(out_probe) and os.path.exists(out_probe.replace(".json", ".meta.json")):
                m = json.load(open(out_probe.replace(".json", ".meta.json")))
                if m["returncode"] == 0:
                    continue
            if rid == REF_ID:
                out = "%s/raw/r%d__%s.json" % (T, rnd, rid)
                env = dict(os.environ)
                env["BLENDER_USER_RESOURCES"] = RES["plain"]
                env["TEMP"] = env["TMP"] = T + "/tmp"
                cmd = [BF, "-b", "-t", "1", "--factory-startup", "--python-exit-code", "1", "--python", T + "/scripts/ref_chains.py", "--", out, REF_SIZES]
                m = go(rnd, rid, cmd, env, out)
            else:
                cmd, env, out = run_row(rnd, rid, blend, cfg, res, extra)
                m = go(rnd, rid, cmd, env, out)
                dr = drift_bad(out) if m["returncode"] == 0 else None
                m["ref_drift_percent"] = dr
                if dr is not None and dr > 10:
                    # repeat once, keep both
                    shutil.copy(out, out.replace(".json", ".first_attempt.json"))
                    m2 = go(rnd, rid, cmd, env, out, {"repeat_after_drift_over_10": dr})
                    m2["ref_drift_percent"] = drift_bad(out) if m2["returncode"] == 0 else None
                    m = m2
                    json.dump(m, open(out.replace(".json", ".meta.json"), "w"), indent=1)
            print(time.strftime("%H:%M:%S"), "r%d" % rnd, rid, "rc", m["returncode"], "wall", m["wall_s"], "cpu_before", m["cpu_percent_before"],
                  "drift", m.get("ref_drift_percent"), flush=True)


main()
