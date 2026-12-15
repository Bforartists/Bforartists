# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Part A: does "flat Image + custom property group of Image pointers" hold?
# Run: bforartists.exe --factory-startup -b --python test_datamodel.py
import bpy, os, sys, time, glob, subprocess, shutil, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = r"D:\bfa_wt\paint-spike\tmp\py_layers"
os.makedirs(TMP, exist_ok=True)
RES = []


def rep(n, status, detail=""):
    RES.append((n, status, detail))
    print(f"[{status}] {n}: {detail}", flush=True)


def fill(img, rgba):
    w, h = img.size
    a = np.empty((w * h, 4), np.float32)
    a[:] = rgba
    img.pixels.foreach_set(a.ravel())
    img.update()


def px0(img):
    return tuple(round(float(x), 3) for x in img.pixels[0:4])


def write_stack(flat, layers, fake=True):
    """layers: list of (name, image) bottom first. Writes FORMAT.md v1."""
    flat.use_fake_user = fake  # test 2 showed: a flat with no user is not saved (its packed layers are still written, as orphans)
    grp = {}
    for i, (name, im) in enumerate(layers):
        grp["L%03d" % i] = {"image": im, "name": name, "visible": 1, "locked": 0, "opacity": 1.0,
                            "blend": 0, "reference": 0, "offset_x": 0, "offset_y": 0}
    flat["bfa_paint"] = {"version": 1, "active": len(layers) - 1, "count": len(layers), "layers": grp}


def reload(path):
    bpy.ops.wm.open_mainfile(filepath=path)


COLORS = [(1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)]

# ---------------------------------------------------------------- 1
def t1():
    flat = bpy.data.images.new("Flat1", 16, 16)
    ls = []
    for i in range(3):
        im = bpy.data.images.new("Flat1.L%d" % i, 16, 16, alpha=True)
        ls.append(("L%d" % i, im))
    write_stack(flat, ls)
    g = flat["bfa_paint"]
    im = g["layers"]["L001"]["image"]
    rep("1a nested group ID pointer", "PASS" if im == ls[1][1] else "FAIL",
        f"type={type(g).__name__}, read back={im!r}, is same object={im == ls[1][1]}, "
        f"layer keys order={list(g['layers'].keys())}")
    # modify in place
    g["layers"]["L001"]["opacity"] = 0.25
    g["active"] = 0
    rep("1a in-place edit of nested value", "PASS" if abs(flat["bfa_paint"]["layers"]["L001"]["opacity"] - 0.25) < 1e-6
        else "FAIL", f"opacity={flat['bfa_paint']['layers']['L001']['opacity']} active={flat['bfa_paint']['active']}")
    # replace pointer in place
    other = bpy.data.images.new("Other", 4, 4)
    g["layers"]["L001"]["image"] = other
    rep("1a re-assign pointer in place", "PASS" if g["layers"]["L001"]["image"] == other else "FAIL",
        f"{g['layers']['L001']['image']!r}")
    g["layers"]["L001"]["image"] = ls[1][1]
    # list of dicts
    f2 = bpy.data.images.new("Flat1List", 16, 16)
    try:
        f2["x"] = [{"image": ls[0][1], "name": "a"}, {"image": ls[1][1], "name": "b"}]
        v = f2["x"]
        rep("1b list of dicts with ID pointers", "PASS" if v[0]["image"] == ls[0][1] else "FAIL",
            f"type={type(v).__name__}, item0={v[0]['image']!r}, item1={v[1]['image']!r}")
    except Exception as e:
        rep("1b list of dicts with ID pointers", "FAIL", f"{type(e).__name__}: {e}")
    # list append / mutation of idprop arrays of groups
    try:
        v = f2["x"]
        v.append({"image": ls[2][1], "name": "c"})
        rep("1b append to list of groups", "PASS", f"len={len(f2['x'])}")
    except Exception as e:
        rep("1b append to list of groups", "FAIL (no append)", f"{type(e).__name__}: {e}")
    # add a layer in nested group by new key
    try:
        g["layers"]["L003"] = {"image": other, "name": "x"}
        rep("1c add new key to existing nested group", "PASS", f"keys={list(g['layers'].keys())}")
        del g["layers"]["L003"]
        rep("1c delete key from nested group", "PASS" if "L003" not in g["layers"] else "FAIL", f"keys={list(g['layers'].keys())}")
    except Exception as e:
        rep("1c add/delete key in nested group", "FAIL", f"{type(e).__name__}: {e}")
    # does reordering via rebuild work: assign whole group again (what a move op would do)
    old = flat["bfa_paint"].to_dict() if hasattr(flat["bfa_paint"], "to_dict") else None
    rep("1d to_dict() on group with ID pointers", "OBS", f"keys of L000 in dict={list(old['layers']['L000'].keys()) if old else None}; image value type={type(old['layers']['L000']['image']).__name__ if old else None}")
    try:
        rebuilt = {k: dict(v) for k, v in flat["bfa_paint"]["layers"].items()}
        rep("1d dict(v) copy of a layer keeps ID pointer", "OBS", f"{type(rebuilt['L000']['image']).__name__}")
    except Exception as e:
        rep("1d dict copy", "FAIL", str(e))
    return flat, ls


# ---------------------------------------------------------------- 2
def t2():
    f = {}
    # A: generated, untouched, unpacked
    # B: generated, painted (dirty), unpacked
    # C: generated, painted, packed
    # D: painted then saved to external PNG file (not packed)
    for tag in "ABCDE":
        flat = bpy.data.images.new("F" + tag, 16, 16)
        ls = []
        for i in range(3):
            im = bpy.data.images.new("F%s.L%d" % (tag, i), 16, 16, alpha=True)
            ls.append(("L%d" % i, im))
        if tag != "A":
            for i, (_, im) in enumerate(ls):
                fill(im, COLORS[i])
        write_stack(flat, ls, fake=(tag != "E"))
        f[tag] = ls
    for _, im in f["E"]:
        im.pack()
    for _, im in f["C"]:
        im.pack()
    for i, (_, im) in enumerate(f["D"]):
        p = os.path.join(TMP, "FD_L%d.png" % i)
        im.filepath_raw = p
        im.file_format = 'PNG'
        im.save()
    users = {tag: [(im.users, im.use_fake_user, im.is_dirty, im.packed_file is not None, im.source) for _, im in ls]
             for tag, ls in f.items()}
    rep("2a users/fake/dirty/packed/source before save", "OBS", f"{users}")
    path = os.path.join(TMP, "dm2.blend")
    t = time.perf_counter()
    bpy.ops.wm.save_as_mainfile(filepath=path)
    rep("2 save ok", "OBS", f"{time.perf_counter() - t:.3f}s")
    reload(path)
    rep("2b E (flat WITHOUT fake user, never shown in an editor)", "OBS", f"flat present after reload={bpy.data.images.get('FE') is not None}, its packed layers present={[bpy.data.images.get('FE.L%d' % i) is not None for i in range(3)]}")
    for tag in "ABCD":
        flat = bpy.data.images.get("F" + tag)
        try:
            g = flat["bfa_paint"]
            out = []
            for k in sorted(g["layers"].keys()):
                im = g["layers"][k]["image"]
                out.append((im.name if im else None, px0(im) if im else None, im.size[:] if im else None,
                            im.users if im else None, im.source if im else None))
            exp = "red,green,blue" if tag != "A" else "(0,0,0,1)? generated default"
            rep(f"2b reload F{tag}", "OBS", f"expected {exp}; got {out}")
        except Exception as e:
            rep(f"2b reload F{tag}", "FAIL", f"{type(e).__name__}: {e}")
    names = sorted(i.name for i in bpy.data.images)
    rep("2b all images in file after reload", "OBS", f"{names}")
    # orphan purge with layers referenced only by custom props
    n_before = len(bpy.data.images)
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    n_after = len(bpy.data.images)
    gone = [f"FE.L{i}" for i in range(3) if bpy.data.images.get(f"FE.L{i}") is None]
    rep("2c orphans_purge keeps layers of live flats", "PASS" if n_before - n_after == 3 and len(gone) == 3 else "FAIL",
        f"images before={n_before}, after={n_after}; only the layers of the flat that was never saved (FE) went: {gone}")
    # delete the flat image, then purge: are layers orphaned?
    flatC = bpy.data.images["FC"]
    lay = [flatC["bfa_paint"]["layers"][k]["image"] for k in sorted(flatC["bfa_paint"]["layers"].keys())]
    lay_names = [i.name for i in lay]
    rep("2c users of layer image while flat exists", "OBS", f"{[i.users for i in lay]}")
    bpy.data.images.remove(flatC)
    lay2 = [bpy.data.images.get(n) for n in lay_names]
    rep("2c after removing flat: layers still exist, users", "OBS", f"{[(i.name, i.users) if i else None for i in lay2]}")
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    rep("2c after purge: layers of deleted flat", "OBS", f"remaining={[bpy.data.images.get(n) is not None for n in lay_names]}  -> cleanup rule: removing the flat must also remove its layer images, or purge does it")


# ---------------------------------------------------------------- 3
def t3():
    flat = bpy.data.images.new("Flat3", 8, 8)
    ls = [("a", bpy.data.images.new("Flat3.a", 8, 8)), ("b", bpy.data.images.new("Flat3.b", 8, 8))]
    write_stack(flat, ls)
    b = ls[1][1]
    b.name = "Renamed.b"
    im = flat["bfa_paint"]["layers"]["L001"]["image"]
    rep("3a rename layer image: pointer still linked", "PASS" if im and im.name == "Renamed.b" else "FAIL",
        f"pointer->{im!r}; layer 'name' prop still '{flat['bfa_paint']['layers']['L001']['name']}' (convention name drifts)")
    users_before = ls[0][1].users
    bpy.data.images.remove(ls[0][1])
    im = flat["bfa_paint"]["layers"]["L000"]["image"]
    rep("3b images.remove(layer): pointer becomes", "PASS" if im is None else "OBS",
        f"{im!r} (users before remove was {users_before}); key still present={'image' in flat['bfa_paint']['layers']['L000']}")
    try:
        bpy.data.images.remove(ls[1][1])
        rep("3b second remove", "OBS", f"{flat['bfa_paint']['layers']['L001']['image']!r}")
    except Exception as e:
        rep("3b second remove", "FAIL", str(e))
    # does remove with users>0 even work -> yes shown above. what about flat removed while layers remain: covered in 2c


# ---------------------------------------------------------------- 4
def t4():
    flat = bpy.data.images.new("Flat4", 8, 8)
    ls = [("a", bpy.data.images.new("Flat4.a", 8, 8)), ("b", bpy.data.images.new("Flat4.b", 8, 8))]
    write_stack(flat, ls)
    fill(ls[0][1], (1, 0, 0, 1))
    cp = flat.copy()
    ga = flat["bfa_paint"]["layers"]
    gb = cp["bfa_paint"]["layers"] if "bfa_paint" in cp else None
    if gb is None:
        rep("4 flat.copy() keeps custom props", "FAIL", "bfa_paint missing in copy")
        return
    same = gb["L000"]["image"] == ga["L000"]["image"]
    rep("4a copy: both stacks point at the SAME layer images", "CONFIRMED (problem)" if same else "no (good)",
        f"copy name={cp.name}, L000 -> {gb['L000']['image']!r}, same={same}, layer users now={ga['L000']['image'].users}")
    # painting on the shared one shows in both
    fill(ga["L000"]["image"], (0, 1, 0, 1))
    rep("4b shared pixels visible through copy's stack", "OBS", f"copy L000 px0={px0(gb['L000']['image'])}")
    # property write on copy independent of original?
    gb["L000"]["opacity"] = 0.1
    rep("4c copy's property group independent of original's", "PASS" if ga["L000"]["opacity"] == 1.0 else "FAIL",
        f"orig opacity={ga['L000']['opacity']}, copy={gb['L000']['opacity']}")
    # what duplicate must do: clone each layer image. Image.copy() is NOT enough (see 4d-a).
    want = px0(ga["L000"]["image"])
    probe = ga["L000"]["image"].copy()
    got = px0(probe)
    rep("4d-a Image.copy() of a generated, painted layer keeps its pixels?", "CONFIRMED (problem: pixels lost)" if got != want else "no problem",
        f"original px0={want}, copy px0={got}")
    bpy.data.images.remove(probe)
    for k in sorted(gb.keys()):
        L = gb[k]
        src = L["image"]
        w, h = src.size
        new = bpy.data.images.new(src.name + ".clone", w, h, alpha=True)
        buf = np.empty(w * h * 4, np.float32)
        src.pixels.foreach_get(buf)
        new.pixels.foreach_set(buf)
        new.update()
        L["image"] = new
    cl = px0(gb["L000"]["image"])
    rep("4d-b clone through pixels, then repoint: new image AND same pixels", "PASS" if gb["L000"]["image"] != ga["L000"]["image"] and cl == want else "FAIL",
        f"copy L000->{gb['L000']['image'].name}; original px0={want}, clone px0={cl}")
    # also Outliner/bpy.data.images duplicates with ".001" suffix naming
    rep("4e copied layer image names", "OBS", f"{[gb[k]['image'].name for k in sorted(gb.keys())]} (naming convention drifts)")


# ---------------------------------------------------------------- 5
def t5():
    flat = bpy.data.images.new("Flat5", 16, 16)
    ls = []
    for i in range(3):
        im = bpy.data.images.new("Flat5.L%d" % i, 16, 16)
        fill(im, COLORS[i])
        im.pack()
        ls.append(("L%d" % i, im))
    write_stack(flat, ls)
    # unrelated image to check we don't drag whole file
    bpy.data.images.new("Unrelated", 4, 4)
    path = os.path.join(TMP, "dm5.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    for link in (False, True):
        bpy.ops.wm.read_homefile(use_empty=True)
        with bpy.data.libraries.load(path, link=link) as (src, dst):
            dst.images = ["Flat5"]
        names = sorted((i.name, i.library is not None) for i in bpy.data.images)
        got = bpy.data.images.get("Flat5")
        extra = ""
        try:
            g = got["bfa_paint"]
            extra = f" stack readable, L000->{g['layers']['L000']['image']!r} px0={px0(g['layers']['L000']['image'])}"
        except Exception as e:
            extra = f" stack: {type(e).__name__}: {e}"
        n_layers = len([n for n, _ in names if n.startswith("Flat5.")])
        rep(f"5 libraries.load(link={link}) of only 'Flat5'", "PASS" if n_layers == 3 else "FAIL (layers do not come along)",
            f"images in new file={names};{extra}")
    # explicit: load flat + layers by name
    bpy.ops.wm.read_homefile(use_empty=True)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.images = [n for n in src.images if n.startswith("Flat5")]
    g = bpy.data.images["Flat5"]["bfa_paint"]
    ok = all(g["layers"][k]["image"] is not None and g["layers"][k]["image"].library is None for k in g["layers"].keys())
    rep("5b load flat + layers by name (append)", "PASS" if ok else "FAIL", f"{sorted(i.name for i in bpy.data.images)}, pointers local and valid={ok}")


# ---------------------------------------------------------------- 6
def t6():
    bpy.ops.wm.read_homefile(use_empty=True)
    flat = bpy.data.images.new("Flat6", 8, 8)
    im = bpy.data.images.new("Flat6.a", 8, 8)
    write_stack(flat, [("a", im)])
    try:
        bpy.ops.ed.undo_push(message="state0")
        bpy.data.images["Flat6"]["bfa_paint"]["layers"]["L000"]["opacity"] = 0.5
        bpy.ops.ed.undo_push(message="state1 opacity 0.5")
        bpy.data.images["Flat6"]["bfa_paint"]["layers"]["L000"]["opacity"] = 0.9
        bpy.data.images["Flat6"]["bfa_paint"]["active"] = 5
        bpy.ops.ed.undo_push(message="state2 opacity 0.9")
        r = bpy.ops.ed.undo()
        g = bpy.data.images["Flat6"]["bfa_paint"]
        rep("6a undo of custom property edit (headless)", "PASS" if abs(g["layers"]["L000"]["opacity"] - 0.5) < 1e-6 else "FAIL",
            f"op result={r}, opacity={g['layers']['L000']['opacity']}, active={g['active']}, pointer={g['layers']['L000']['image']!r}")
        r = bpy.ops.ed.redo()
        g = bpy.data.images["Flat6"]["bfa_paint"]
        rep("6b redo", "PASS" if abs(g["layers"]["L000"]["opacity"] - 0.9) < 1e-6 else "FAIL", f"op result={r}, opacity={g['layers']['L000']['opacity']}")
        # undo restores pixels of generated, unpainted layer? painted pixel undo through memfile
        im = bpy.data.images["Flat6.a"]
        fill(im, (1, 0, 0, 1))
        bpy.ops.ed.undo_push(message="after fill red")
        fill(im, (0, 1, 0, 1))
        bpy.ops.ed.undo_push(message="after fill green")
        bpy.ops.ed.undo()
        im = bpy.data.images["Flat6.a"]
        rep("6c undo of pixel change made from Python (memfile undo)", "OBS", f"px0 after undo={px0(im)} (red = restored, green = pixels not covered by undo)")
    except Exception as e:
        rep("6 undo headless", "NOT TESTABLE", f"{type(e).__name__}: {e}")


# ---------------------------------------------------------------- 7
def t7():
    bpy.ops.wm.read_homefile(use_empty=True)
    S = 4096
    rng = np.random.default_rng(1)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    base = np.stack([xx / S, yy / S, (xx + yy) / (2 * S), np.ones_like(xx)], -1)

    def make(name, k):
        im = bpy.data.images.new(name, S, S, alpha=True)
        a = base.copy()
        a[..., :3] = np.roll(a[..., :3], k, axis=-1) * (0.6 + 0.04 * k)
        # soft shapes + mild noise (photo-like compressibility)
        a[..., :3] += rng.random((S, S, 3), dtype=np.float32) * 0.03
        cx, cy = (k * 400 + 300) % S, (k * 250 + 500) % S
        m = ((xx - cx) ** 2 + (yy - cy) ** 2) < 600 ** 2
        a[m] = (0.9, 0.2, 0.1 * k, 1)
        im.pixels.foreach_set(np.clip(a, 0, 1).ravel())
        im.update()
        return im

    out = {}
    # single 4K PNG-packed
    t = time.perf_counter()
    one = make("One4K", 0)
    t_make = time.perf_counter() - t
    one.file_format = 'PNG'
    one.use_fake_user = True
    t = time.perf_counter(); one.pack(); t_pack1 = time.perf_counter() - t
    p1 = os.path.join(TMP, "size_one.blend")
    t = time.perf_counter(); bpy.ops.wm.save_as_mainfile(filepath=p1, compress=False); t_save1 = time.perf_counter() - t
    s1 = os.path.getsize(p1) / 1e6
    rep("7a one 4K image, PNG-packed", "OBS", f"file={s1:.1f} MB, pack={t_pack1:.2f}s, save={t_save1:.2f}s (make {t_make:.1f}s)  packed bytes={len(one.packed_file.data) / 1e6:.1f} MB")
    bpy.data.images.remove(one)
    # ten layers + flat
    flat = bpy.data.images.new("Flat7", S, S)
    ls = []
    t_pack = 0
    for i in range(10):
        im = make("Flat7.L%d" % i, i + 1)
        im.file_format = 'PNG'
        t = time.perf_counter(); im.pack(); t_pack += time.perf_counter() - t
        ls.append(("L%d" % i, im))
    write_stack(flat, ls)
    p10 = os.path.join(TMP, "size_ten.blend")
    t = time.perf_counter(); bpy.ops.wm.save_as_mainfile(filepath=p10, compress=False); t_save10 = time.perf_counter() - t
    s10 = os.path.getsize(p10) / 1e6
    pb = sum(len(im.packed_file.data) for _, im in ls) / 1e6
    rep("7b ten 4K byte layers, PNG-packed (+ unpainted generated flat)", "OBS", f"file={s10:.1f} MB (packed bytes {pb:.1f} MB), pack total={t_pack:.2f}s, save={t_save10:.2f}s")
    t = time.perf_counter(); bpy.ops.wm.open_mainfile(filepath=p10); t_load = time.perf_counter() - t
    rep("7c load of the ten-layer file", "OBS", f"{t_load:.2f}s (pixels decode lazily on first use)")
    # same but compress=True
    t = time.perf_counter(); bpy.ops.wm.save_as_mainfile(filepath=p10, compress=True); t_savec = time.perf_counter() - t
    rep("7d ten layers saved with file compression", "OBS", f"file={os.path.getsize(p10) / 1e6:.1f} MB save={t_savec:.2f}s")
    # unpacked generated: what does it cost? (these lose pixels, shown in test 2) - size only
    for p in (p1, p10):
        try:
            os.remove(p)
        except OSError:
            pass
    for p in glob.glob(p10 + "*") + glob.glob(p1 + "*"):
        try:
            os.remove(p)
        except OSError:
            pass
    rep("7e big test files deleted", "OK", "")


# ---------------------------------------------------------------- 8
def find_vanilla():
    cands = []
    for pat in [r"D:\Software\Blender\stable\*\blender.exe", r"D:\Software\Blender\daily\*\blender.exe",
                r"C:\Program Files\Blender Foundation\*\blender.exe", r"C:\3D_Stuff\Blender*\blender.exe"]:
        cands += glob.glob(pat)
    return sorted(cands)


def t8(src_blend, flat_name):
    cands = find_vanilla()
    if not cands:
        rep("8 vanilla round trip", "NOT TESTED", "no vanilla Blender found")
        return
    # prefer the stable one
    exe = [c for c in cands if "stable" in c][0] if any("stable" in c for c in cands) else cands[0]
    dst = os.path.join(TMP, "vanilla_saved.blend")
    if os.path.exists(dst):
        os.remove(dst)
    r = subprocess.run([exe, "--factory-startup", "-b", "--python", os.path.join(HERE, "vanilla_roundtrip.py"), "--",
                        src_blend, dst, flat_name], capture_output=True, text=True, timeout=300)
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith("VANILLA") or "rror" in l or "newer" in l.lower() or "Warning" in l]
    rep("8a vanilla Blender run", "OBS", f"exe={exe} rc={r.returncode}\n    " + "\n    ".join(lines[:30]))
    if not os.path.exists(dst):
        rep("8b vanilla saved file", "FAIL", "output not written")
        return
    bpy.ops.wm.open_mainfile(filepath=dst)
    flat = bpy.data.images.get(flat_name)
    try:
        g = flat["bfa_paint"]
        ok = g["count"] == 3 and all(g["layers"]["L%03d" % i]["image"] is not None for i in range(3))
        pxs = [px0(g["layers"]["L%03d" % i]["image"]) for i in range(3)]
        rep("8b reopen vanilla-saved file in Bforartists: stack intact", "PASS" if ok and pxs == [(1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)] else "FAIL",
            f"count={g['count']} active={g['active']} px0={pxs} names={[g['layers']['L%03d' % i]['name'] for i in range(3)]}")
    except Exception as e:
        rep("8b reopen vanilla-saved file", "FAIL", f"{type(e).__name__}: {e}")


VW, VH = 37, 23


def _gradient(i):
    yy, xx = np.mgrid[0:VH, 0:VW].astype(np.float32)
    return np.stack([xx / VW, yy / VH, np.full_like(xx, i / 4), 0.25 + 0.75 * (xx + yy) / (VW + VH)], -1).astype(np.float32)


def _props(flat):
    g = flat["bfa_paint"]
    out = {"version": g["version"], "active": g["active"], "count": g["count"], "layers": {}}
    for k in sorted(g["layers"].keys()):
        L = g["layers"][k]
        out["layers"][k] = {kk: (L[kk].name if kk == "image" and L[kk] else L[kk]) for kk in sorted(L.keys())}
    return out


def make_vanilla_source():
    """Four 37x23 gradient layers: three byte and one float (premultiplied, alpha_mode PREMUL), every property
    non-default. Returns (path, reference pixels, reference props)."""
    bpy.ops.wm.read_homefile(use_empty=True)
    flat = bpy.data.images.new("VFlat", VW, VH, alpha=True)
    flat.use_fake_user = True
    grp, ref = {}, {}
    for i in range(4):
        fl = (i == 3)
        im = bpy.data.images.new("VFlat.L%d" % i, VW, VH, alpha=True, float_buffer=fl)
        if fl:
            im.alpha_mode = 'PREMUL'
        a = _gradient(i)
        if fl:
            a = blend_premul(a)
        im.pixels.foreach_set(a.ravel()); im.update(); im.pack()
        ref["L%d" % i] = px_all(im)
        grp["L%03d" % i] = {"image": im, "name": "Layer %d" % i, "visible": int(i != 1), "locked": int(i == 2),
                            "opacity": [1.0, 0.5, 0.25, 0.75][i], "blend": [0, 1, 3, 0][i], "reference": int(i == 2),
                            "offset_x": i * 3, "offset_y": -i}
    flat["bfa_paint"] = {"version": 1, "active": 2, "count": 4, "layers": grp}
    flat.pixels.foreach_set(_gradient(7).ravel()); flat.update(); flat.pack()
    ref["flat"] = px_all(flat)
    p = os.path.join(TMP, "vsrc.blend")
    bpy.ops.wm.save_as_mainfile(filepath=p)
    return p, ref, _props(flat)


def blend_premul(a):
    o = a.copy(); o[..., :3] *= o[..., 3:4]; return o


def px_all(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)


def t8(src_blend, ref, props0, flat_name="VFlat"):
    cands = find_vanilla()
    if not cands:
        rep("8 vanilla round trip", "NOT TESTED", "no vanilla Blender found")
        return
    exe = [c for c in cands if "stable" in c][0] if any("stable" in c for c in cands) else cands[0]
    dst = os.path.join(TMP, "vanilla_saved.blend")
    if os.path.exists(dst):
        os.remove(dst)
    r = subprocess.run([exe, "--factory-startup", "-b", "--python", os.path.join(HERE, "vanilla_roundtrip.py"), "--",
                        src_blend, dst, flat_name], capture_output=True, text=True, timeout=300)
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith("VANILLA")]
    rep("8a vanilla Blender run", "OBS", f"exe={exe} rc={r.returncode}\n    " + "\n    ".join(lines[:30]))
    if not os.path.exists(dst):
        rep("8b vanilla saved file", "FAIL", "output not written")
        return
    bpy.ops.wm.open_mainfile(filepath=dst)
    flat = bpy.data.images.get(flat_name)
    props1 = _props(flat)
    rep("8b all custom properties identical after the vanilla save (version, active, count, 4 layers x 10 keys, names)", "PASS" if json.loads(json.dumps(props1)) == json.loads(json.dumps(props0)) else "FAIL",
        "identical" if props1 == props0 else f"{props0} vs {props1}")
    g = flat["bfa_paint"]["layers"]
    worst = {}
    for i in range(4):
        im = g["L%03d" % i]["image"]
        worst["L%d" % i] = float(np.abs(px_all(im) - ref["L%d" % i]).max())
    worst["flat"] = float(np.abs(px_all(flat) - ref["flat"]).max())
    types = ["float" if g["L%03d" % i]["image"].is_float else "byte" for i in range(4)]
    rep("8c every pixel of every layer and the flat equal after vanilla round trip (37x23 gradients, 3 byte + 1 float layer)", "PASS" if max(worst.values()) < 1e-6 else "FAIL",
        f"max abs diff per image {worst}; buffer types {types}")


if __name__ == "__main__":
    print("Bforartists", bpy.app.version_string)
    bpy.ops.wm.read_homefile(use_empty=True)
    for f in (t1,):
        f()
    bpy.ops.wm.read_homefile(use_empty=True); t2()
    bpy.ops.wm.read_homefile(use_empty=True); t3()
    bpy.ops.wm.read_homefile(use_empty=True); t4()
    t5()
    t6()
    t7()
    _p, _ref, _pr = make_vanilla_source()
    t8(_p, _ref, _pr)
    print("\n===== SUMMARY =====")
    for n, s, d in RES:
        print(f"{s:28s} {n}")
