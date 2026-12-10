"""R3 D: try to provoke fill/evict loops or unbounded work through the real runtime tick. bforartists -b --factory-startup --python r3_stress.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
import scene_dep

rep = Rep("r3_stress" + os.environ.get("R_TAG", ""))


def build(nv_ring=40, rings=50, build_mod=False, frames=(1, 250)):
    clear_scene()
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = frames
    arm = scene_dep.make_armature("ArmS", [("b0", (0, 0, 0), (0, 0, 2), None, False), ("b1", (0, 0, 2), (0, 0, 4), "b0", True)])
    for i, n in enumerate(("b0", "b1")):
        pb = arm.pose.bones[n]; pb.rotation_mode = 'XYZ'
        for f in range(frames[0], frames[1] + 1, 20):
            pb.rotation_euler = (0.4 * math.sin(f * 0.05 + i), 0, 0); pb.keyframe_insert("rotation_euler", frame=f)
    ang = np.linspace(0, 2 * np.pi, nv_ring, endpoint=False); zs = np.linspace(0, 4, rings)
    V = np.zeros((rings, nv_ring, 3), np.float32); V[:, :, 0] = 0.3 * np.cos(ang); V[:, :, 1] = 0.3 * np.sin(ang); V[:, :, 2] = zs[:, None]; V = V.reshape(-1, 3)
    r_i, s_i = np.meshgrid(np.arange(rings - 1), np.arange(nv_ring), indexing='ij')
    a0 = r_i * nv_ring + s_i; a1 = r_i * nv_ring + (s_i + 1) % nv_ring
    quads = np.stack([a0, a1, a1 + nv_ring, a0 + nv_ring], -1).reshape(-1, 4)
    me = bpy.data.meshes.new("M"); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel())
    me.loops.add(quads.size); me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
    me.polygons.add(len(quads)); me.polygons.foreach_set("loop_start", (np.arange(len(quads)) * 4).astype(np.int32)); me.update()
    ob = bpy.data.objects.new("M", me); sc.collection.objects.link(ob)
    for i in range(2):
        g = ob.vertex_groups.new(name="b%d" % i); g.add(np.nonzero((V[:, 2] >= 2 * i) & (V[:, 2] <= 2 * i + 2))[0].tolist(), 1.0, 'REPLACE')
    m = ob.modifiers.new("Armature", 'ARMATURE'); m.object = arm; ob.parent = arm
    if build_mod:
        b = ob.modifiers.new("Build", 'BUILD'); b.frame_start = frames[0]; b.frame_duration = frames[1] - frames[0]
    for o in sc.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True)
    sc.frame_set((frames[0] + frames[1]) // 2)
    return sc, arm, ob


def run(tag, n_ticks=400, scrub=None, **kw):
    RT = R.RT
    cf = cfg(**kw)
    RT.setup(cf, bpy.context.scene)
    RT.active = True
    RT.targets_flag = True
    sc = bpy.context.scene
    hist = []; ms = []
    clears = [0]
    orig = C.PoseCache._fill_mesh
    def counting(self, mc, ob, dg, f, _o=orig):
        n0 = len(mc.pos)
        _o(self, mc, ob, dg, f)
        if len(mc.pos) < n0:
            clears[0] += 1
    C.PoseCache._fill_mesh = counting
    zero_at = None
    try:
        for i in range(n_ticks):
            if i % 10 == 0:
                RT.targets_flag = True                   # what the 0.25 s refresh does in a window
            if scrub and i % scrub[0] == 0 and i:
                sc.frame_set(sc.frame_current + scrub[1])
            t = time.perf_counter(); RT.tick(bpy.context); ms.append((time.perf_counter() - t) * 1e3)
            p = len(RT.cache.pending())
            hist.append(p)
            if p == 0 and zero_at is None and not scrub:
                zero_at = i
    finally:
        C.PoseCache._fill_mesh = orig
    c = RT.cache
    out = dict(window=c.window, frames_in_window=len(c.frames()), frames_filled=c.stats["frames_filled"], evicted=c.stats["evicted"], trimmed=c.stats.get("trimmed", 0),
               mesh_clears_by_vertex_count_change=clears[0], pending_first_zero_tick=zero_at, pending_last=hist[-1], pending_max=max(hist),
               want_mesh=len(c.want_mesh), mesh_frames_held=sum(len(m.pos) for m in c.meshes.values()), cache_mb=round(c.bytes() / 1048576, 2), budget_mb=c.budget,
               tick_ms_median=round(float(np.median(ms)), 2), tick_ms_max=round(max(ms), 1), ticks=n_ticks,
               hidden_scene_alive_at_end=any(s.name.startswith(C.HID) for s in bpy.data.scenes))
    rep(tag, out)
    RT.active = False
    c.drop_all()
    return out


# S1: a Build modifier after the armature modifier: the evaluated vertex count changes with the frame
build(build_mod=True)
run("S1 Build modifier (vertex count changes per frame), ghosts every 4, 3/3, budget 256", ghost_mode='EVERY', ghost_step=4, ghost_before=3, ghost_after=3)
# S1b: same mesh without Build (control)
build(build_mod=False)
run("S1b control: same mesh without Build", ghost_mode='EVERY', ghost_step=4, ghost_before=3, ghost_after=3)
# S2: 50k mesh, tiny budget 0.5 MB (below the UI minimum; reachable by script), window +-1000 frames (2000 cap), 12/12 every frame
build(nv_ring=250, rings=200, frames=(1, 2500))
run("S2 50k verts, budget 0.5 MB, around 1000 (2000 cap), every frame 12/12", n_ticks=300, budget_mb=0.5, range_mode='AROUND', around=1000, ghost_mode='EVERY', ghost_step=1, ghost_before=12, ghost_after=12)
# S3: budget 8 MB (UI minimum), 12/12, scene range 250, with scrubbing one frame every 5 ticks
build(nv_ring=250, rings=200, frames=(1, 250))
run("S3 50k verts, budget 8 MB, every frame 12/12, no scrub", n_ticks=300, budget_mb=8.0, ghost_mode='EVERY', ghost_step=1, ghost_before=12, ghost_after=12)
run("S3b same, scrubbing +1 frame every 5 ticks", n_ticks=300, scrub=(5, 1), budget_mb=8.0, ghost_mode='EVERY', ghost_step=1, ghost_before=12, ghost_after=12)
# S4: arm mats alone over budget: 2000-frame window, budget 0.1 MB
build(frames=(1, 2000))
run("S4 armature matrices alone above the budget (2000 frames, 0.1 MB)", n_ticks=200, budget_mb=0.1, ghost_mode='EVERY', ghost_step=4, ghost_before=3, ghost_after=3)
# S5: Build modifier with Bone-lines style (no meshes wanted) as a control for S1 and with ghosts off
build(build_mod=True)
run("S5 Build modifier, ghost style Bone lines (meshes not wanted)", ghost_mode='EVERY', ghost_step=4, ghost_before=3, ghost_after=3, ghost_style='BONES')
rep.save()
