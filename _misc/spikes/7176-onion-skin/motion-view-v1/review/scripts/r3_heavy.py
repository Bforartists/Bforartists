"""R3 C: heavy character mesh cost. bforartists -b --factory-startup --python r3_heavy.py -- <nverts approx, e.g. 50000>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
sys.path.insert(0, os.path.join(V1, "tests"))
import gfx
import gpu
import scene_dep

NV = int(args()[0]) if args() else 50000
rep = Rep("r3_heavy_%dk" % (NV // 1000))
clear_scene()
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 100
arm = scene_dep.make_armature("ArmH", [("b0", (0, 0, 0), (0, 0, 1), None, False), ("b1", (0, 0, 1), (0, 0, 2), "b0", True),
                                       ("b2", (0, 0, 2), (0, 0, 3), "b1", True), ("b3", (0, 0, 3), (0, 0, 4), "b2", True)])
for i, pbn in enumerate(("b0", "b1", "b2", "b3")):
    pb = arm.pose.bones[pbn]; pb.rotation_mode = 'XYZ'
    for f in (1, 25, 50, 75, 100):
        pb.rotation_euler = (0.3 * math.sin(f * 0.1 + i), 0, 0.2 * math.cos(f * 0.07 + i))
        pb.keyframe_insert("rotation_euler", frame=f)
# cylinder of rings with ~NV vertices, quads between rings
ring = int(math.sqrt(NV / 2)); rings = NV // ring
ang = np.linspace(0, 2 * np.pi, ring, endpoint=False)
zs = np.linspace(0, 4, rings)
V = np.zeros((rings, ring, 3), np.float32)
V[:, :, 0] = 0.3 * np.cos(ang)[None]; V[:, :, 1] = 0.3 * np.sin(ang)[None]; V[:, :, 2] = zs[:, None]
V = V.reshape(-1, 3)
r_i, s_i = np.meshgrid(np.arange(rings - 1), np.arange(ring), indexing='ij')
a0 = r_i * ring + s_i; a1 = r_i * ring + (s_i + 1) % ring; b1 = a1 + ring; b0 = a0 + ring
quads = np.stack([a0, a1, b1, b0], -1).reshape(-1, 4)
me = bpy.data.meshes.new("Heavy")
me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel())
me.loops.add(quads.size); me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
me.polygons.add(len(quads)); me.polygons.foreach_set("loop_start", (np.arange(len(quads)) * 4).astype(np.int32))
me.update(); me.validate()
ob = bpy.data.objects.new("Heavy", me); sc.collection.objects.link(ob)
for i in range(4):
    g = ob.vertex_groups.new(name="b%d" % i)
    idx = np.nonzero((V[:, 2] >= i - 1e-6) & (V[:, 2] <= i + 1 + 1e-6))[0].tolist()
    g.add(idx, 1.0, 'REPLACE')
mod = ob.modifiers.new("Armature", 'ARMATURE'); mod.object = arm; ob.parent = arm
bpy.context.view_layer.objects.active = arm
sc.frame_set(50)
rep("mesh", dict(verts=len(me.vertices), polys=len(me.polygons)))


def timed_fill(pc, budget=0.025):
    slices = []; n = 0
    while pc.pending():
        t = time.perf_counter(); k = pc.fill_slice(budget); slices.append((time.perf_counter() - t) * 1e3); n += k
        if k == 0:
            break
    pc.finish()
    return n, slices


# bones-only window: cache WITHOUT meshes vs cache that tracks the meshes (linked into the hidden scene, deformed every frame)
pc0 = C.PoseCache(sc); a0 = pc0.track_arm(arm); pc0.need_bones[arm.name] = {0, 1, 2, 3}; pc0.set_window(1, 100)
n, sl = timed_fill(pc0)
rep("bones only, meshes NOT tracked: ms per frame / worst slice ms", dict(frames=n, ms_per_frame=round(sum(sl) / n, 3), worst_slice_ms=round(max(sl), 1)))
pc0.drop_all()
pc = C.PoseCache(sc); a = pc.track_arm(arm); pc.track_meshes(arm); pc.need_bones[arm.name] = {0, 1, 2, 3}; pc.set_window(1, 100)
pc.want_mesh = set()
n, sl = timed_fill(pc)
rep("bones only, meshes tracked (no ghost frame wanted): ms per frame / worst slice ms", dict(frames=n, ms_per_frame=round(sum(sl) / n, 3), worst_slice_ms=round(max(sl), 1), slices=len(sl)))
GH = [26, 34, 42, 58, 66, 74]
pc.want_mesh = set(GH)
n, sl = timed_fill(pc)
mc = pc.meshes["Heavy"]
rep("6 ghost frames: fill ms per ghost frame, MB per ghost frame, worst slice", dict(frames=n, ms_per_ghost_frame=round(sum(sl) / max(1, n), 2), mb_per_frame=round(mc.pos[GH[0]].nbytes / 1048576, 2), worst_slice_ms=round(max(sl), 1), total_mb=round(pc.bytes() / 1048576, 2)))
# an edit inside the span of all ghosts (key value) -> scan -> refill: the hitch the animator feels after an edit
fc = [f for f in C.iter_fcurves(arm) if f.data_path.endswith('"b1"].rotation_euler') and f.array_index == 0][0]
fc.keyframe_points[2].co[1] += 0.3; fc.update()
t = time.perf_counter(); pc.scan_changes(); scan_ms = (time.perf_counter() - t) * 1e3
n, sl = timed_fill(pc)
rep("after one key edit: scan ms, frames refilled, total refill ms, worst slice ms", dict(scan_ms=round(scan_ms, 2), frames=n, refill_ms=round(sum(sl), 1), worst_slice_ms=round(max(sl), 1), slices=len(sl)))
# drawing: build of 6 ghost batches (vertex_shade) and redraw
W, H = 1280, 720
off = gfx.Offscreen(W, H)
RT = R.RT
cf = cfg(ghost_mode='PINNED', ghost_pins=tuple(GH), ghost_style='SOLID', paths_on=False)
RT.setup(cf, sc); RT.active = True; RT.cache = pc
view = gfx.look_at((8, -8, 3), (0, 0, 2)); proj = gfx.persp(0.7, W / H, 0.01, 1000)
D.STATS.update(ghost_build_ms=0.0, ghost_built=0)
t = time.perf_counter()
with off.frame(view, proj):
    RT.drawer.ghosts.draw(RT, sc, cf, W, H)
    gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, 'UBYTE')
first_ms = (time.perf_counter() - t) * 1e3
t = time.perf_counter(); D.vertex_shade(mc.pos[GH[0]], mc.tris); vs_ms = (time.perf_counter() - t) * 1e3
cpu = []; gp = []
for i in range(15):
    t = time.perf_counter()
    with off.frame(view, proj):
        RT.drawer.ghosts.draw(RT, sc, cf, W, H)
        cpu.append((time.perf_counter() - t) * 1e3)
        gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, 'UBYTE')
    gp.append((time.perf_counter() - t) * 1e3)
rep("ghost drawing: first draw (6 batch builds) ms, build ms total, vertex_shade ms per ghost, redraw ms CPU / with GPU", dict(first_draw_ms=round(first_ms, 1), build_ms=round(D.STATS["ghost_build_ms"], 1), vertex_shade_ms=round(vs_ms, 1), redraw_cpu_ms=round(float(np.median(cpu)), 3), redraw_gpu_ms=round(float(np.median(gp)), 2), gpu_bytes_mb=round(D.STATS["ghost_bytes"] / 1048576, 1)))
if NV <= 60000:
    with off.frame(view, proj):
        RT.drawer.ghosts.draw(RT, sc, cf, W, H)
        gfx.save_png(os.path.join(PIC, "r3_heavy_ghosts.png"), off.read())
# budget: what the minimum budget (8 MB) holds
pc.budget = 8.0
cut = pc.trim_wanted()
rep("budget 8 MB (UI minimum): ghost frames kept of 6, cut", dict(kept=len(pc.want_mesh), cut=cut))
RT.active = False
pc.drop_all()
rep.save()
