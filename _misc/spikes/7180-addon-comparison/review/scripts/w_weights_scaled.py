"""Weights comparison: native automatic weights (ARMATURE_AUTO / ENVELOPE) vs authored weights vs the MIT 'Surface Heat Diffuse
Skinning' solver binary (built from source, driven by this script with the same text protocol the add-on uses).
args: char_key condition [methods...]   char_key: mannequin|ch29|jack   condition: clean|holes|loose|flipped"""
import bpy, bmesh, sys, os, json, time, math, random, subprocess, traceback
from mathutils import Vector, Quaternion, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "D:/bfa_spikes_work/7180-addon-comparison/scripts")
from rt_common import ROOT, M2M_MODEL, MIX, BODYMECH, dump, import_any
REVIEW = "D:/bfa_spikes_work/7180-addon-comparison/review"

a = sys.argv[sys.argv.index('--') + 1:]
char, cond = a[0], a[1]
WORLD = char.endswith('+w')
SCALE = 10.0 if 'x10' in char else 1.0
TAG = char
char = char.replace('x10', '')
char = char.replace('+w', '')
SHD = ROOT + r"\addons\surface_heat_diffuse\shd.exe"
res = dict(char=char, condition=cond)

def load_char():
    if char == 'mannequin':
        objs = import_any(M2M_MODEL)
    elif char == 'ch29':
        objs = import_any(MIX + r"\Ch29_nonPBR.fbx")
        for o in list(bpy.data.objects):   # drop the action: pose is set by us
            pass
    elif char == 'jack':
        bpy.ops.wm.open_mainfile(filepath=BODYMECH, load_ui=False)
        keep = ('Jack Controls', 'Jack')
        for o in list(bpy.data.objects):
            if o.name not in keep: bpy.data.objects.remove(o, do_unlink=True)
        objs = list(bpy.data.objects)
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    if SCALE != 1.0:  # review: whole character SCALE times larger in world units (mesh is parented to the armature)
        arm.scale = arm.scale * SCALE; bpy.context.view_layer.update()
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    if arm.animation_data: arm.animation_data.action = None
    return arm, meshes

arm, meshes = load_char()
assert len(meshes) >= 1
# single body mesh = the one with most vertices
meshes.sort(key=lambda m: -len(m.data.vertices))
body = meshes[0]
for m in meshes[1:]: bpy.data.objects.remove(m, do_unlink=True)
res['mesh'] = body.name; res['verts'] = len(body.data.vertices); res['polys'] = len(body.data.polygons)
res['n_shells_original'] = None
# authored weights as {vgroup name: {vi: w}}
def get_weights(obj, n=None):
    names = {g.index: g.name for g in obj.vertex_groups}
    W = [dict() for _ in range(len(obj.data.vertices) if n is None else n)]
    for v in obj.data.vertices:
        if v.index < len(W):
            for g in v.groups:
                if g.weight > 1e-6: W[v.index][names[g.group]] = g.weight
    return W
orig_W = get_weights(body)
# detach: clear parent/modifiers; world-space geometry fixed
bpy.ops.object.select_all(action='DESELECT')
mw = body.matrix_world.copy()
# --- build the deform-only copy armature (decouples from constraints/IK) ---
def deform_copy(src_arm):
    ad = bpy.data.armatures.new('DefCopyData'); ob = bpy.data.objects.new('DefCopy', ad); bpy.context.collection.objects.link(ob)
    M = Matrix.Identity(4) if WORLD else src_arm.matrix_world.copy()
    ob.matrix_world = M
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    sb = src_arm.data.bones
    def nearest_def_parent(b):
        p = b.parent
        while p is not None and not p.use_deform: p = p.parent
        return p
    for b in sb:
        if b.use_deform:
            e = ad.edit_bones.new(b.name)
            if WORLD:
                e.head = src_arm.matrix_world @ b.head_local; e.tail = src_arm.matrix_world @ b.tail_local
                e.roll = 0.0
                e.matrix = src_arm.matrix_world @ b.matrix_local
            else:
                e.head = b.head_local; e.tail = b.tail_local
                e.roll = 0.0
                e.matrix = b.matrix_local
    for b in sb:
        if b.use_deform:
            p = nearest_def_parent(b)
            if p is not None: ad.edit_bones[b.name].parent = ad.edit_bones[p.name]
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.select_set(False)
    return ob
dc = deform_copy(arm)
bones = [b for b in dc.data.bones]
res['deform_bones'] = len(bones)
# --- height ---
zs = [(mw @ v.co).z for v in body.data.vertices]; H = max(zs) - min(zs); res['height_m'] = H
# --- condition ---
random.seed(7)
bm = bmesh.new(); bm.from_mesh(body.data)
nv_orig = len(bm.verts)
if cond == 'holes':
    faces = list(bm.faces); random.shuffle(faces)
    bmesh.ops.delete(bm, geom=faces[:max(1, int(0.03 * len(faces)))], context='FACES_ONLY')
elif cond == 'flipped':
    faces = list(bm.faces); random.shuffle(faces)
    for f in faces[:int(0.2 * len(faces))]: f.normal_flip()
elif cond == 'loose':
    # add loose shells: a small icosphere near the right hand and a box floating at the belly (like props/buttons)
    hand = None
    for b in dc.data.bones:
        if 'hand' in b.name.lower() and ('r' in b.name.lower().split('_')[-1] or b.name.endswith('.R') or 'Right' in b.name): hand = b; break
    centre = (dc.matrix_world @ (hand.head_local if hand else Vector((0.5, 0, 1))))
    inv = body.matrix_world.inverted()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.04 * H / 1.8, matrix=Matrix.Translation(inv @ (centre + Vector((0.0, 0.0, 0.02 * H)))))
    bmesh.ops.create_cube(bm, size=0.05 * H / 1.8, matrix=Matrix.Translation(inv @ Vector((0, 0.02, 0.55 * H))))
bm.to_mesh(body.data); bm.free()
res['verts_after_condition'] = len(body.data.vertices)
# shells count (connected components of faces/edges)
def shells(me):
    bm = bmesh.new(); bm.from_mesh(me); seen = set(); n = 0
    for v in bm.verts:
        if v.index in seen: continue
        n += 1; st = [v]; seen.add(v.index)
        while st:
            x = st.pop()
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in seen: seen.add(o.index); st.append(o)
    nm = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary is False) if False else sum(1 for e in bm.edges if not e.is_manifold)
    bm.free(); return n, nm
res['shells'], res['non_manifold_edges'] = shells(body.data)
# clean mesh + vertex groups, parent to copy via method
body.vertex_groups.clear()
body.parent = None; body.matrix_world = mw
for m in list(body.modifiers): body.modifiers.remove(m)
base_mesh = body.data.copy()   # geometry with the condition applied

def fresh_body():
    ob = body.copy(); ob.data = base_mesh.copy(); bpy.context.collection.objects.link(ob)
    ob.vertex_groups.clear(); ob.parent = None; ob.matrix_world = mw
    for m in list(ob.modifiers): ob.modifiers.remove(m)
    return ob

def method_native(kind):
    ob = fresh_body()
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); dc.select_set(True); bpy.context.view_layer.objects.active = dc
    t = time.perf_counter()
    try:
        r = bpy.ops.object.parent_set(type=kind)
    except Exception as e:
        return ob, dict(error=repr(e)), time.perf_counter() - t
    return ob, dict(op=list(r), n_vertex_groups_created=len(ob.vertex_groups), n_groups_with_any_weight=sum(1 for g in ob.vertex_groups if any(g.index == x.group for v in ob.data.vertices for x in v.groups))), time.perf_counter() - t

def method_shd():
    ob = fresh_body()
    wd = os.path.join(REVIEW, 'work', 'shd'); os.makedirs(wd, exist_ok=True)
    mf, bf, wf = [os.path.join(wd, f'{char}_{cond}_{x}.txt') for x in ('mesh', 'bone', 'weight')]
    with open(mf, 'w') as f:
        f.write("# surface heat diffuse mesh export.\n")
        for v in ob.data.vertices:
            p = ob.matrix_world @ v.co; f.write("v,%s,%s,%s\n" % (p[0], p[1], p[2]))
        for poly in ob.data.polygons:
            f.write("f" + "".join(",%d" % ob.data.loops[l].vertex_index for l in poly.loop_indices) + "\n")
    names = []
    with open(bf, 'w') as f:
        f.write("# surface heat diffuse bone export.\n")
        for b in dc.data.bones:
            h = dc.matrix_world @ b.head_local; t_ = dc.matrix_world @ b.tail_local
            f.write("b,%s,%s,%s,%s,%s,%s,%s\n" % (b.name.replace(",", "\;"), h[0], h[1], h[2], t_[0], t_[1], t_[2])); names.append(b.name)
    t = time.perf_counter()
    p = subprocess.run([SHD, os.path.basename(mf), os.path.basename(bf), os.path.basename(wf), '128', '5', '64', '8', '0.2', '3', 'n'], cwd=wd, capture_output=True, timeout=600)
    dt = time.perf_counter() - t
    info = dict(returncode=p.returncode, stdout_tail=p.stdout.decode(errors='ignore')[-300:], stderr_tail=p.stderr.decode(errors='ignore')[-200:])
    if p.returncode != 0 or not os.path.exists(wf): return ob, dict(info, error='solver failed'), dt
    for n in names: ob.vertex_groups.new(name=n)
    bones_out = []
    for line in open(wf):
        tk = line.strip().split(',')
        if tk[0] == 'b': bones_out.append(tk[1].replace("\;", ","))
        elif tk[0] == 'w':
            ob.vertex_groups[bones_out[int(tk[2])]].add([int(tk[1])], float(tk[3]), 'REPLACE')
    # bind like the add-on does
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); dc.select_set(True); bpy.context.view_layer.objects.active = dc
    bpy.ops.object.parent_set(type='ARMATURE')
    return ob, info, dt

def method_native_fill():
    """review: native heat, then a trivial fallback: every unweighted vertex copies the weights of the nearest weighted vertex
    (what Data Transfer 'nearest vertex' would do). Shows what 'native + fallback' could look like without any outside code."""
    from mathutils.kdtree import KDTree
    ob, info, dt = method_native('ARMATURE_AUTO')
    t = time.perf_counter()
    W = get_weights(ob); mwo = ob.matrix_world
    wv = [i for i in range(len(W)) if sum(W[i].values()) > 1e-3]
    uv = [i for i in range(len(W)) if sum(W[i].values()) <= 1e-3]
    kd = KDTree(len(wv))
    for k, i in enumerate(wv): kd.insert(mwo @ ob.data.vertices[i].co, k)
    kd.balance()
    gi = {g.name: g for g in ob.vertex_groups}
    for i in uv:
        _, k, _ = kd.find(mwo @ ob.data.vertices[i].co)
        for n, x in W[wv[k]].items(): gi[n].add([i], x, 'REPLACE')
    info = dict(info, filled_verts=len(uv))
    return ob, info, dt + (time.perf_counter() - t)

def method_authored():
    ob = fresh_body()
    for b in dc.data.bones: ob.vertex_groups.new(name=b.name)
    gi = {g.name: g for g in ob.vertex_groups}
    for vi, w in enumerate(orig_W):
        if vi >= nv_orig: break
        for n, x in w.items():
            if n in gi: gi[n].add([vi], x, 'REPLACE')
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); dc.select_set(True); bpy.context.view_layer.objects.active = dc
    bpy.ops.object.parent_set(type='ARMATURE')
    return ob, {}, 0.0

# --- pose ---
POSES = {}
def side_of(n):
    l = n.lower()
    if l.endswith(('_l', '.l', '-l')) or 'left' in l: return 'L'
    if l.endswith(('_r', '.r', '-r')) or 'right' in l: return 'R'
    return ''
def apply_pose(name):
    for pb in dc.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion()
    rnd = random.Random({'p1': 1, 'p2': 2}[name])
    for pb in dc.pose.bones:
        n = pb.name.lower()
        if any(k in n for k in ('leaf', 'end', 'ball', 'toe')): continue
        key = any(k in n for k in ('arm', 'shoulder', 'clavicle', 'thigh', 'calf', 'shin', 'leg', 'spine', 'neck', 'head', 'hand', 'foot', 'index', 'middle', 'ring', 'pinky', 'thumb', 'pelvis', 'hips'))
        if not key: continue
        ang = math.radians(rnd.uniform(-35, 45))
        ax = Vector((1, 0, 0)) if name == 'p1' else Vector((rnd.uniform(-1, 1), rnd.uniform(-.3, .3), rnd.uniform(-1, 1))).normalized()
        pb.rotation_quaternion = Quaternion(ax, ang)
    bpy.context.view_layer.update()
def deformed(ob):
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    P = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear(); return P

# weights metrics
def wmetrics(ob, ref_W, nref):
    W = get_weights(ob)
    un = sum(1 for i in range(len(W)) if sum(W[i].values()) < 1e-3)
    un_orig = sum(1 for i in range(min(nref, len(W))) if sum(W[i].values()) < 1e-3)
    nonn = sum(1 for i in range(len(W)) if abs(sum(W[i].values()) - 1.0) > 0.05 and sum(W[i].values()) >= 1e-3)
    out = dict(unweighted_total=un, unweighted_orig_verts=un_orig, unweighted_orig_pct=100.0 * un_orig / max(1, nref), not_normalised=nonn,
               avg_influences=sum(len(w) for w in W) / max(1, len(W)))
    # compare to authored for original verts
    l1 = []; dom_mis = 0; cross = []; cross_ref = []; dom_n = 0
    finger = ('index', 'middle', 'ring', 'pinky', 'thumb')
    fing_mis = 0; fing_n = 0
    for i in range(min(nref, len(W))):
        r = ref_W[i]
        if not r: continue
        w = W[i]; sw = sum(w.values())
        wn = {k: v / sw for k, v in w.items()} if sw > 1e-3 else {}
        rs = sum(r.values()); rn = {k: v / rs for k, v in r.items()}
        keys = set(wn) | set(rn)
        l1.append(sum(abs(wn.get(k, 0) - rn.get(k, 0)) for k in keys))
        rd = max(rn, key=rn.get); wd = max(wn, key=wn.get) if wn else None
        dom_n += 1; dom_mis += (rd != wd)
        if any(f in rd.lower() for f in finger):
            fing_n += 1; fing_mis += (rd != wd)
        sd = side_of(rd)
        if sd:
            opp = 'R' if sd == 'L' else 'L'
            cross.append(sum(v for k, v in wn.items() if side_of(k) == opp)); cross_ref.append(sum(v for k, v in rn.items() if side_of(k) == opp))
    out.update(l1_mean=sum(l1) / max(1, len(l1)), dominant_bone_mismatch_pct=100.0 * dom_mis / max(1, dom_n),
               finger_dominant_mismatch_pct=100.0 * fing_mis / max(1, fing_n), finger_verts=fing_n,
               opposite_side_weight_mean=sum(cross) / max(1, len(cross)), opposite_side_weight_mean_authored=sum(cross_ref) / max(1, len(cross_ref)),
               opposite_side_verts_over_0_1_pct=100.0 * sum(1 for c in cross if c > 0.1) / max(1, len(cross)))
    return out

methods = a[2:] or ['native_auto', 'native_envelope', 'shd']
try:
    # reference: authored on the (conditioned) mesh
    ref_ob, _, _ = method_authored()
    poses = {}
    for pn in ('p1', 'p2'):
        apply_pose(pn); poses[pn] = deformed(ref_ob)
    res['methods'] = {}
    for m in methods:
        try:
            if m == 'native_auto': ob, info, dt = method_native('ARMATURE_AUTO')
            elif m == 'native_envelope': ob, info, dt = method_native('ARMATURE_ENVELOPE')
            elif m == 'shd': ob, info, dt = method_shd()
            elif m == 'native_fill': ob, info, dt = method_native_fill()
            ent = dict(info=info, seconds=dt)
            ent['weights'] = wmetrics(ob, orig_W, nv_orig)
            pe = {}
            for pn in ('p1', 'p2'):
                apply_pose(pn); P = deformed(ob)
                d = [(P[i] - poses[pn][i]).length for i in range(min(nv_orig, len(P)))]
                d.sort()
                pe[pn] = dict(mean_mm=1000 * sum(d) / len(d), p95_mm=1000 * d[int(.95 * len(d))], max_mm=1000 * d[-1],
                              mean_pct_height=100 * sum(d) / len(d) / H, p95_pct_height=100 * d[int(.95 * len(d))] / H, max_pct_height=100 * d[-1] / H)
            ent['pose_error_vs_authored'] = pe
            # loose shell check: do appended shell verts move with some bone?
            if len(ob.data.vertices) > nv_orig:
                ext = get_weights(ob)[nv_orig:]
                ent['appended_shell_verts'] = len(ext); ent['appended_shell_unweighted'] = sum(1 for w in ext if sum(w.values()) < 1e-3)
            res['methods'][m] = ent
        except Exception as e:
            res['methods'][m] = dict(error=repr(e), trace=traceback.format_exc()[-600:])
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump(os.path.join(REVIEW, 'results', f'weights__{TAG}__{cond}.json'), res)
print("RESULT weights", TAG, cond, res.get('error'), {k: (v.get('weights', {}).get('unweighted_orig_pct'), v.get('seconds')) for k, v in res.get('methods', {}).items()})
