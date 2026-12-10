# Second round: float alpha ground truth, float pack cycles, ORA with float and 16 bit, ownership, merge, linked data.
# Run: bforartists.exe --factory-startup -b --python test_review_fixes.py
import os, sys, zlib, struct, zipfile, hashlib, shutil
import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import load_addon
addon = load_addon.load()
from bfa_paint_layers_spike import stack, ora, ops, blend_np

TMP = r"D:\bfa_wt\paint-spike\tmp\py_layers"
ora.TMP_ROOT = TMP
R = []


def check(name, cond, detail=""):
    R.append(bool(cond))
    d = str(detail)
    print(("PASS  " if cond else "FAIL  ") + name + ("   " + d if d else ""), flush=True)


def fresh():
    bpy.ops.wm.read_homefile(use_empty=True)
    ops._state.update(sig=None, flat="", cache={}, paint_sum=None, pending_flatten=0.0)


def pattern(w, h, seed=0, alpha_levels=True):
    """Non-uniform, asymmetric straight RGBA: gradients plus a coarse blotchy alpha with exact 0 and 1."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rng = np.random.default_rng(seed)
    a = np.stack([xx / max(w - 1, 1), yy / max(h - 1, 1), ((xx * 3 + yy * 5 + seed) % 7) / 6, (0.1 + 0.9 * ((xx + 2 * yy + seed) % 9) / 8)], -1).astype(np.float32)
    if alpha_levels:
        a[(xx + yy + seed) % 11 == 0, 3] = 0.0
        a[(xx * 2 + yy + seed) % 13 == 0, 3] = 1.0
    return a


def to_float_conv(straight):
    return blend_np.premultiply(straight)


def new_flat(name, w, h, is_float, px=None):
    f = bpy.data.images.new(name, w, h, alpha=True, float_buffer=is_float)
    stack.set_pixels(f, px if px is not None else np.zeros((h, w, 4), np.float32))
    return f


# ====================================================================== independent PNG codec (no Blender)
def png_decode(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat = 8, b""
    while pos < len(data):
        ln, = struct.unpack(">I", data[pos:pos + 4]); typ = data[pos + 4:pos + 8]; body = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            idat += body
        pos += 12 + ln
    assert ctype == 6 and inter == 0 and depth in (8, 16), (ctype, inter, depth)
    bpp = 4 * depth // 8
    raw = zlib.decompress(idat)
    stride = w * bpp
    rows, prev = [], bytearray(stride)
    p = 0
    for _ in range(h):
        ft = raw[p]; line = bytearray(raw[p + 1:p + 1 + stride]); p += 1 + stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ft == 1: line[i] = (line[i] + a) & 255
            elif ft == 2: line[i] = (line[i] + b) & 255
            elif ft == 3: line[i] = (line[i] + (a + b) // 2) & 255
            elif ft == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        rows.append(bytes(line)); prev = line
    if depth == 8:
        arr = np.frombuffer(b"".join(rows), np.uint8).reshape(h, w, 4).astype(np.float64) / 255
    else:
        arr = np.frombuffer(b"".join(rows), ">u2").reshape(h, w, 4).astype(np.float64) / 65535
    return arr   # row 0 = TOP of the picture


def png_encode(arr, depth):
    """arr (h,w,4) float 0..1, row 0 = TOP. Straight alpha. Filter 0."""
    h, w = arr.shape[:2]
    if depth == 8:
        b = np.round(arr * 255).astype(np.uint8)
    else:
        b = np.round(arr * 65535).astype(">u2")
    raw = b"".join(b"\x00" + b[y].tobytes() for y in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def srgb_enc(c):   # independent formula
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def srgb_dec(c):
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))


# ====================================================================== 1. float alpha vs the compositor
def compositor_truth(images, w, h, tag):
    """Alpha Over chain bottom -> top of float premultiplied images rendered to an EXR."""
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    ng = bpy.data.node_groups.new("comp_" + tag, "CompositorNodeTree")
    sc.compositing_node_group = ng
    N = ng.nodes
    nodes = []
    for im in images:
        n = N.new("CompositorNodeImage"); n.image = im; nodes.append(n)
    cur = nodes[0].outputs["Image"]
    for n in nodes[1:]:
        ao = N.new("CompositorNodeAlphaOver")
        ins = [s for s in ao.inputs if s.type == 'RGBA']
        ng.links.new(cur, ins[0]); ng.links.new(n.outputs["Image"], ins[1])
        cur = ao.outputs[0]
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    go = N.new("NodeGroupOutput")
    ng.links.new(cur, go.inputs[0])
    vw = N.new("CompositorNodeViewer"); ng.links.new(cur, vw.inputs[0])
    sc.render.use_compositing = True; sc.render.use_sequencer = False
    sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_mode = 'RGBA'
    sc.render.image_settings.color_depth = '32'
    p = os.path.join(TMP, "truth_%s.exr" % tag)
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    e = bpy.data.images.load(p, check_existing=False)
    a = np.empty(w * h * 4, np.float32); e.pixels.foreach_get(a)
    bpy.data.images.remove(e)
    return a.reshape(h, w, 4)


def t_float_truth():
    fresh()
    W, H = 19, 11
    # three float layers, premultiplied, opacities 1 / 0.6 / 0.8 ; truth images are pre-scaled by opacity
    straight = [pattern(W, H, s) for s in (1, 2, 3)]
    ops_ = [1.0, 0.6, 0.8]
    for bgalpha in ("opaque", "translucent"):
        st = [s.copy() for s in straight]
        if bgalpha == "opaque":
            st[0][..., 3] = 1.0
        prem = [blend_np.premultiply(s) for s in st]
        flat = new_flat("TF_" + bgalpha, W, H, True)
        stack.make_layered(flat)
        L0 = stack.layer(flat, 0); stack.set_pixels(L0.image, prem[0])
        for i in (1, 2):
            L = stack.add_layer(flat, "L%d" % i); stack.set_pixels(L.image, prem[i]); L.set(opacity=ops_[i])
        stack.flatten(flat)
        got = stack.get_pixels(flat)
        imgs = []
        for i in range(3):
            im = new_flat("truth_in_%s_%d" % (bgalpha, i), W, H, True, prem[i] * np.float32(ops_[i]))
            im.alpha_mode = 'PREMUL'
            imgs.append(im)
        truth = compositor_truth(imgs, W, H, bgalpha)
        d = np.abs(got - truth).max()
        check("float alpha: 3 float layers (%s bottom), flatten == compositor Alpha Over EXR" % bgalpha, d < 2e-6, "max abs diff %.2e, alpha range %.2f..%.2f" % (d, truth[..., 3].min(), truth[..., 3].max()))
        # the old (straight) behaviour would differ a lot: show the test can fail
        wrong = blend_np.flatten([{"px": prem[i], "opacity": ops_[i]} for i in range(3)], (H, W), premul=False)
        check("   sanity: treating the same float data as straight alpha is clearly wrong", np.abs(wrong - truth).max() > 0.05, "%.3f" % np.abs(wrong - truth).max())
        # merge down the top layer, picture must stay, still equal to the compositor
        stack.merge_down(flat, 2); stack.flatten(flat)
        d2 = np.abs(stack.get_pixels(flat) - truth).max()
        check("float alpha: after merge_down(top) the picture still equals the compositor", d2 < 2e-6, "max abs diff %.2e" % d2)
        # reviewer's case: lower layer at 50% opacity, then merge the layer above it
    fresh()
    f = new_flat("RV", 4, 4, True)
    stack.make_layered(f)
    a = np.zeros((4, 4, 4), np.float32); a[:] = (1, 0, 0, 1); stack.set_pixels(stack.layer(f, 0).image, a)
    Lb = stack.add_layer(f, "blue50"); a[:] = (0, 0, 0.5, 0.5); stack.set_pixels(Lb.image, a)
    stack.flatten(f)
    check("reviewer case: opaque red + 50% blue float layer -> (0.5, 0, 0.5, 1)", np.allclose(stack.get_pixels(f)[1, 1], (0.5, 0, 0.5, 1), atol=1e-6), stack.get_pixels(f)[1, 1])
    stack.merge_down(f, 1); stack.flatten(f)
    check("reviewer case: merge_down gives the same (0.5, 0, 0.5, 1)", np.allclose(stack.get_pixels(f)[1, 1], (0.5, 0, 0.5, 1), atol=1e-6), stack.get_pixels(f)[1, 1])
    # byte straight: the same picture with straight values
    fb = new_flat("RVB", 4, 4, False); stack.make_layered(fb)
    a = np.zeros((4, 4, 4), np.float32); a[:] = (1, 0, 0, 1); stack.set_pixels(stack.layer(fb, 0).image, a)
    Lb = stack.add_layer(fb, "blue50"); a[:] = (0, 0, 1, 0.5); stack.set_pixels(Lb.image, a)
    stack.flatten(fb)
    check("byte buffer is straight: opaque red + straight 50% blue -> (0.5, 0, 0.5, 1)", np.allclose(stack.get_pixels(fb)[1, 1], (0.5, 0, 0.5, 1), atol=4e-3), stack.get_pixels(fb)[1, 1])


# ====================================================================== 2. float layers through pack / save / reload twice
def t_float_cycles():
    fresh()
    W, H = 6, 5
    straight = pattern(W, H, 4)
    prem = blend_np.premultiply(straight)
    f = new_flat("FC", W, H, True)
    stack.make_layered(f)
    L = stack.add_layer(f, "half")
    stack.set_pixels(L.image, prem)
    check("float layer gets alpha_mode PREMUL from the add-on", L.image.alpha_mode == 'PREMUL' and f.alpha_mode == 'PREMUL', (L.image.alpha_mode, f.alpha_mode))
    stack.flatten(f)
    ref_layer, ref_flat = prem.copy(), stack.get_pixels(f).copy()
    p = os.path.join(TMP, "fcycle.blend")
    for cycle in (1, 2):
        bpy.ops.wm.save_as_mainfile(filepath=p)           # save_pre handler packs
        bpy.ops.wm.open_mainfile(filepath=p)
        f = bpy.data.images["FC"]
        got = stack.get_pixels(stack.layer(f, 1).image)
        gf = stack.get_pixels(f)
        check("float half-transparent layer, save/reload cycle %d: layer exact" % cycle, np.abs(got - ref_layer).max() < 1e-6, "max diff %.2e, alpha_mode %s" % (np.abs(got - ref_layer).max(), stack.layer(f, 1).image.alpha_mode))
        check("   cycle %d: flat exact" % cycle, np.abs(gf - ref_flat).max() < 1e-6, "max diff %.2e" % np.abs(gf - ref_flat).max())
        stack.set_pixels(stack.layer(f, 1).image, got)        # touch: dirty again like a stroke would
        stack.flatten(f)
    # why PREMUL is needed: the same with STRAIGHT halves colour every cycle
    fresh()
    f = new_flat("FS", W, H, True); stack.make_layered(f)
    L = stack.add_layer(f, "half"); L.image.alpha_mode = 'STRAIGHT'; stack.set_pixels(L.image, prem)
    vals = []
    for cycle in (1, 2):
        stack.pack_all(f); L.image.pack()
        bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p)
        f = bpy.data.images["FS"]; L = stack.layer(f, 1)
        g = stack.get_pixels(L.image); vals.append(float(np.abs(g - prem).max()))
        stack.set_pixels(L.image, g); L.image.alpha_mode = 'STRAIGHT'
    check("control: with alpha_mode STRAIGHT the colour drifts (this is the bug PREMUL fixes)", vals[0] > 1e-3, vals)
    # external FILE flat is not packed
    fresh()
    png = os.path.join(TMP, "ext_flat.png")
    t = new_flat("tmpx", 8, 6, False, pattern(8, 6, 9)); t.filepath_raw = png; t.file_format = 'PNG'; t.save(); bpy.data.images.remove(t)
    ef = bpy.data.images.load(png, check_existing=False); ef.name = "EXT"
    h0 = hashlib.md5(open(png, "rb").read()).hexdigest()
    stack.make_layered(ef); stack.add_layer(ef, "a"); stack.set_pixels(stack.layer(ef, 1).image, pattern(8, 6, 3)); stack.flatten(ef)
    check("external flat is dirty and source FILE before save", ef.source == 'FILE' and ef.is_dirty, (ef.source, ef.is_dirty))
    pe = os.path.join(TMP, "ext.blend")
    bpy.ops.wm.save_as_mainfile(filepath=pe)
    ef = bpy.data.images["EXT"]
    check("external flat is NOT packed by the add-on and its file on disk is untouched", ef.packed_file is None and hashlib.md5(open(png, "rb").read()).hexdigest() == h0 and ef.filepath_raw.endswith("ext_flat.png"), (ef.packed_file is None, ef.filepath))
    check("   layers of that stack are packed (they are generated)", all(L.image.packed_file is not None for L in stack.layers(ef)))


# ====================================================================== 3. ORA with float layers, independent decode, 16 bit import
def t_ora():
    fresh()
    W, H = 13, 7
    for is_float in (False, True):
        tag = "float" if is_float else "byte"
        straight = pattern(W, H, 5)
        # byte layer holds straight sRGB; float layer holds premultiplied linear
        if is_float:
            lin = straight.copy(); lin[..., :3] = srgb_dec(straight[..., :3]); store = blend_np.premultiply(lin.astype(np.float32))
        else:
            store = straight
        f = new_flat("OR_" + tag, W, H, is_float); stack.make_layered(f)
        stack.set_pixels(stack.layer(f, 0).image, store)
        L2 = stack.add_layer(f, "top"); stack.set_pixels(L2.image, store[::-1, ::-1].copy()); L2.set(opacity=0.5, visible=0)
        pth = os.path.join(TMP, "ora_%s.ora" % tag)
        ora.export_ora(f, pth)
        with zipfile.ZipFile(pth) as z:
            png = png_decode(z.read("data/layer0.png"))
            merged = png_decode(z.read("mergedimage.png"))
        exp = straight[::-1]                                   # PNG row 0 is the top
        # the stored value for byte layers went through float->byte once: compare with 1/255 tolerance
        a_ok = np.abs(png[..., 3] - exp[..., 3]).max() <= 1.5 / 255
        mask = exp[..., 3] > 0.02
        c_err = np.abs(png[..., :3] - exp[..., :3])[mask].max()
        check("ora export %s layer: independently decoded PNG equals the sRGB straight pattern (asymmetric %dx%d)" % (tag, W, H), a_ok and c_err < 3.5 / 255, "alpha ok %s, max colour err %.4f (%.1f/255)" % (a_ok, c_err, c_err * 255))
        check("ora export %s: pattern is really asymmetric (guards against flips)" % tag, not np.allclose(exp, exp[::-1]) and not np.allclose(exp, exp[:, ::-1]))
        # merged = layer 0 only (layer 1 hidden)
        m_err = np.abs(merged[..., :3] - exp[..., :3])[mask].max()
        check("ora export %s: mergedimage.png equals the visible stack" % tag, m_err < 3.5 / 255 and np.abs(merged[..., 3] - exp[..., 3]).max() <= 1.5 / 255, "%.4f" % m_err)
        # reimport into the same kind of flat
        back = ora.import_ora(pth, name="BACK_" + tag, float_buffer=is_float)
        g = stack.get_pixels(stack.layer(back, 0).image)
        tol = 4e-3 if not is_float else 6e-3
        d = np.abs(g - store)[(store[..., 3] > 0.02)].max()
        check("ora import back (%s): layer equals the original (within 8 bit rounding)" % tag, d < tol and stack.layer(back, 0).image.is_float == is_float, "max diff %.4f" % d)
    # 16 bit PNG layers written by an independent encoder
    for is_float in (False, True):
        tag = "float" if is_float else "byte"
        straight = pattern(W, H, 8)
        data = png_encode(straight[::-1], 16)
        pf = os.path.join(TMP, "ora16.ora")
        with zipfile.ZipFile(pf, "w") as z:
            z.writestr(zipfile.ZipInfo("mimetype"), "image/openraster", compress_type=zipfile.ZIP_STORED)
            z.writestr("stack.xml", '<image w="%d" h="%d" version="0.0.3"><stack><layer name="g16" src="data/g.png" x="0" y="0" opacity="1.0"/></stack></image>' % (W, H))
            z.writestr("data/g.png", data)
        imp = ora.import_ora(pf, name="G16_" + tag, float_buffer=is_float)
        got = stack.get_pixels(stack.layer(imp, 0).image)
        if is_float:
            lin = straight.copy(); lin[..., :3] = srgb_dec(straight[..., :3]); expect = blend_np.premultiply(lin.astype(np.float32))
        else:
            expect = straight
        m = straight[..., 3] > 0.02
        d = np.abs(got - expect)[m].max()
        check("ora import 16 bit PNG layer into a %s flat (asymmetric pattern, independent encoder)" % tag, d < 2e-3, "max diff %.5f" % d)
    # what Blender itself does with a 16 bit PNG (information)
    p16 = os.path.join(TMP, "g16.png"); open(p16, "wb").write(png_encode(np.full((2, 2, 4), (0.5, 0.5, 0.5, 0.5)), 16))
    im = bpy.data.images.load(p16); a = np.empty(16, np.float32); im.pixels.foreach_get(a)
    print("   info: Blender loads 16 bit sRGB 0.5 grey alpha 0.5 as is_float=%s pixel=%s (linear premultiplied would be 0.107,0.107,0.107,0.5)" % (im.is_float, np.round(a[:4], 4)))


# ====================================================================== 4. ownership + merge
def t_ownership():
    fresh()
    f = new_flat("OW", 8, 8, False); stack.make_layered(f)
    L = stack.add_layer(f, "shared")
    shared = L.image
    g = new_flat("OW2", 8, 8, False); stack.make_layered(g)
    stack.add_layer(g, "also", image=shared)
    mat = bpy.data.materials.new("m"); mat.use_fake_user = True; mat.use_nodes = True
    n = mat.node_tree.nodes.new("ShaderNodeTexImage"); n.image = shared
    check("shared layer image has 3 users (two stacks and a material)", shared.users == 3, shared.users)
    stack.remove_layer(f, 1)
    check("remove_layer of a shared image: image kept, other stack and material still use it", bpy.data.images.get(shared.name) is not None and stack.layer(g, 1).image == shared and n.image == shared and shared.users == 2, shared.users)
    stack.remove_layer(g, 1)
    check("   second stack drops it: still kept for the material", bpy.data.images.get(shared.name) is not None and n.image == shared and shared.users == 1, shared.users)
    mat.node_tree.nodes.remove(n)
    check("   once nothing uses it it becomes an orphan (purge removes it)", shared.users == 0)
    # make_plain with a shared layer
    fresh()
    f = new_flat("MP", 8, 8, False); stack.make_layered(f); L = stack.add_layer(f, "s"); sh = L.image; own = stack.layer(f, 0).image
    keeper = bpy.data.images.new("keeper", 2, 2); keeper["ref"] = sh
    names = (sh.name, own.name)
    stack.make_plain(f)
    check("make_plain keeps a layer image that another datablock still uses", bpy.data.images.get(names[0]) is not None and keeper["ref"] == sh and bpy.data.images.get(names[1]) is None, [i.name for i in bpy.data.images])
    # fake user layer
    fresh()
    f = new_flat("FU", 8, 8, False); stack.make_layered(f); L = stack.add_layer(f, "fu"); L.image.use_fake_user = True; nm = L.image.name
    stack.remove_layer(f, 1)
    check("remove_layer keeps a layer image with a fake user", bpy.data.images.get(nm) is not None)


def t_merge():
    cases, allowed, refused, bad = 0, 0, 0, []
    for is_float in (False, True):
        for lop in (1.0, 0.5):
            for lblend in (blend_np.MIX, blend_np.ADD, blend_np.MUL):
                for tblend in (blend_np.MIX, blend_np.ADD):
                    for lvis in (1, 0):
                        for base_visible in (True, False):
                            fresh()
                            W, H = 9, 6
                            f = new_flat("MG", W, H, is_float); stack.make_layered(f)
                            conv = (lambda s: blend_np.premultiply(s)) if is_float else (lambda s: s)
                            stack.set_pixels(stack.layer(f, 0).image, conv(pattern(W, H, 1, False) * np.array([1, 1, 1, 0]) + np.array([0, 0, 0, 1])))
                            if not base_visible:
                                stack.layer(f, 0).set(visible=0)
                            Lo = stack.add_layer(f, "low"); stack.set_pixels(Lo.image, conv(pattern(W, H, 2))); Lo.set(opacity=lop, blend=lblend, visible=lvis)
                            Tp = stack.add_layer(f, "top"); stack.set_pixels(Tp.image, conv(pattern(W, H, 3))); Tp.set(opacity=0.7, blend=tblend)
                            stack.flatten(f); before = stack.get_pixels(f).copy()
                            cases += 1
                            try:
                                stack.merge_down(f, 2)
                            except stack.StackError:
                                refused += 1
                                continue
                            stack.flatten(f); after = stack.get_pixels(f)
                            allowed += 1
                            d = np.abs(after - before).max()
                            if d > (3e-6 if is_float else 5e-3):
                                bad.append((is_float, lop, lblend, tblend, lvis, base_visible, round(float(d), 4)))
    check("merge_down matrix (%d cases: float/byte x lower opacity x lower blend x top blend x lower visible x base visible): every allowed merge leaves the picture unchanged" % cases, not bad and allowed > 0, "allowed %d, refused %d, picture changed in %d: %s" % (allowed, refused, len(bad), bad[:3]))
    # reviewer's exact case on byte
    fresh()
    f = new_flat("RC", 4, 4, False); stack.make_layered(f)
    a = np.zeros((4, 4, 4), np.float32); a[:] = (0, 1, 0, 1); stack.set_pixels(stack.layer(f, 0).image, a)
    L1 = stack.add_layer(f, "red"); a[:] = (1, 0, 0, 1); stack.set_pixels(L1.image, a); L1.set(opacity=0.5)
    L2 = stack.add_layer(f, "blue"); a[:] = (0, 0, 1, 1); stack.set_pixels(L2.image, a)
    stack.flatten(f); before = stack.get_pixels(f)[0, 0].copy()
    stack.merge_down(f, 2); stack.flatten(f)
    check("reviewer case: merge onto a 50% opacity layer keeps the picture, lower opacity baked to 1", np.allclose(before, stack.get_pixels(f)[0, 0], atol=4e-3) and abs(stack.layer(f, 1).opacity - 1.0) < 1e-6, (before, stack.get_pixels(f)[0, 0], stack.layer(f, 1).opacity))


# ====================================================================== 5. linked data
def t_linked():
    fresh()
    f = new_flat("LK", 8, 8, False, pattern(8, 8, 1)); stack.make_layered(f); stack.add_layer(f, "a", pixels=pattern(8, 8, 2))
    stack.pack_all(f)
    lib = os.path.join(TMP, "rf_lib.blend")
    bpy.ops.wm.save_as_mainfile(filepath=lib)
    # (a) flat linked
    bpy.ops.wm.read_homefile(use_empty=True)
    with bpy.data.libraries.load(lib, link=True) as (src, dst):
        dst.images = ["LK"]
    lk = bpy.data.images["LK"]
    ops._state.update(flat="LK", sig=None)
    r = stack.linked_reason(lk)
    check("linked flat: linked_reason gives a reason", bool(r), r)
    polls = {}
    for n in ("new", "duplicate", "delete", "merge_down", "flatten", "add_image", "paste", "paint_toggle", "export_ora", "make_plain"):
        polls[n] = getattr(bpy.ops.bfa_pl, n).poll()
    check("linked flat: every operator poll refuses", not any(polls.values()), polls)
    polls2 = {n: getattr(bpy.ops.bfa_pl, n).poll() for n in ("move",)}
    check("   move poll refuses", not any(polls2.values()), polls2)
    errs = []
    for fn in (lambda: stack.add_layer(lk), lambda: stack.remove_layer(lk, 0), lambda: stack.move_layer(lk, 0, 1), lambda: stack.merge_down(lk, 1),
               lambda: stack.flatten(lk), lambda: stack.set_active(lk, 0), lambda: stack.duplicate_layer(lk, 0), lambda: stack.make_plain(lk)):
        try:
            fn(); errs.append("ALLOWED")
        except stack.StackError:
            errs.append("refused")
    check("linked flat: every stack mutation raises StackError", all(e == "refused" for e in errs), errs)
    # mirror edits are ignored
    ops.sync(force=True)
    wm = bpy.context.window_manager
    before = stack.layer(lk, 1).opacity
    wm.bfa_pl_items[0].opacity = 0.3
    check("linked flat: an edit in the UI mirror does not write to the linked data", stack.layer(lk, 1).opacity == before, (before, stack.layer(lk, 1).opacity))
    check("linked flat: save_pre packing skips it", stack.pack_all(lk) == 0)
    # (b) local flat with a linked layer image
    bpy.ops.wm.read_homefile(use_empty=True)
    with bpy.data.libraries.load(lib, link=True) as (src, dst):
        dst.images = ["LK.a"]
    fl = new_flat("LOC", 8, 8, False); stack.make_layered(fl)
    ents = [dict(L.group) for L in stack.layers(fl)] + [{"image": bpy.data.images["LK.a"], "name": "linked layer"}]
    stack._write(fl, ents, 1)
    ops._state.update(flat="LOC", sig=None)
    check("local flat with a linked layer image: reason names the layer", "linked layer" in (stack.linked_reason(fl) or ""), stack.linked_reason(fl))
    check("   polls refuse", not bpy.ops.bfa_pl.new.poll() and not bpy.ops.bfa_pl.merge_down.poll())
    try:
        stack.flatten(fl); check("   flatten refused", False)
    except stack.StackError:
        check("   flatten refused", True)
    # a linked PLAIN image cannot be made layered
    fresh()
    pl = new_flat("PL", 8, 8, False, pattern(8, 8, 1)); pl.use_fake_user = True; pl.pack()
    lib2 = os.path.join(TMP, "rf_lib2.blend"); bpy.ops.wm.save_as_mainfile(filepath=lib2)
    bpy.ops.wm.read_homefile(use_empty=True)
    with bpy.data.libraries.load(lib2, link=True) as (src, dst):
        dst.images = ["PL"]
    try:
        stack.make_layered(bpy.data.images["PL"]); check("make_layered refuses a linked plain image", False)
    except stack.StackError as e:
        check("make_layered refuses a linked plain image", True, str(e))


def t_bring_in():
    fresh()
    pat_ = pattern(10, 6, 2)
    png = os.path.join(TMP, "bring.png")
    with open(png, "wb") as fh:
        fh.write(png_encode(pat_[::-1], 8))        # independent encoder, straight sRGB 8 bit
    for is_float in (False, True):
        f = new_flat("BI%d" % is_float, 10, 6, is_float); stack.make_layered(f)
        lay = stack.add_image_file(f, png)
        got = stack.get_pixels(lay.image)
        if is_float:
            lin = pat_.copy(); lin[..., :3] = srgb_dec(np.round(pat_[..., :3] * 255) / 255); lin[..., 3] = np.round(pat_[..., 3] * 255) / 255
            exp = blend_np.premultiply(lin.astype(np.float32))
        else:
            exp = pat_
        m = pat_[..., 3] > 0.02
        d = np.abs(got - exp)[m].max()
        check("Add Image as Layer into a %s flat: pixels in the flat's convention (%s)" % ("float" if is_float else "byte", "premultiplied linear" if is_float else "straight sRGB"), d < 4e-3, "max diff %.4f, no resample (same size)" % d)
        # a smaller picture is resampled with alpha handled once
        small = os.path.join(TMP, "bring_small.png")
        sp_ = pattern(5, 3, 4); sp_[..., 3] = 1.0; sp_[:, :, :3] = 0.5
        open(small, "wb").write(png_encode(sp_[::-1], 8))
        l2 = stack.add_image_file(f, small, "FILL")
        c = stack.get_pixels(l2.image)[3, 5]
        want = (srgb_dec(np.array([128 / 255] * 3)).tolist() + [1.0]) if is_float else [128 / 255] * 3 + [1.0]
        check("   resampled (5x3 -> 10x6 stretch) opaque grey stays opaque and same colour (%s)" % ("float" if is_float else "byte"), np.allclose(c, want, atol=4e-3), c)


if __name__ == "__main__":
    for t in (t_bring_in, t_float_truth, t_float_cycles, t_ora, t_ownership, t_merge, t_linked):
        try:
            t()
        except Exception as e:
            import traceback; traceback.print_exc()
            check("%s ran without exception" % t.__name__, False, repr(e))
    print("\n%d checks, %d passed, %d failed" % (len(R), sum(R), len(R) - sum(R)))
    sys.exit(0 if all(R) else 1)
