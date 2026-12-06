"""One generic guesser: from an armature alone, propose the reduced body skeleton, the FK control of every joint,
the IK/FK switch properties and the torso/root control. No per-rig code. Runs inside Blender (reads bpy data only).

Evidence used: bone names (token based, camelCase / separators / side markers), the deform flag, the bone hierarchy,
constraint targets (a deform bone is followed back through Copy Transforms / Copy Rotation / Copy Location / Child Of /
Armature constraints to the bone that moves it), drivers on constraint influences (-> switch properties), custom properties.
"""
import re, math
import numpy as np
# REVIEW 2: copy of p2/guess.py with switches for the rules the spike's author added while looking at the six rigs.
FLAGS = dict(shape_stop=True, ik_overlay=True, parent_tweak=True, parent_chain=True, nondeform_fallback=True)

JOINTS_BODY = ["hips", "spine1", "spine2", "spine3", "neck", "head"] + [j + "_" + s for s in "LR" for j in ("clav", "uarm", "farm", "hand", "thigh", "shin", "foot", "toe")]

FINGER = {"thumb", "index", "middle", "ring", "pinky", "pinkie", "little", "finger", "fing", "f", "digit", "carpal", "palm", "metacarpal", "meta"}
EXCL = {"twist", "roll", "ik", "fk", "pole", "target", "ctrl", "control", "cntrl", "helper", "tweak", "mch", "corrective", "jiggle", "correct", "master",
        "proxy", "stretch", "bendy", "offset", "socket", "attach", "shape", "vis", "cs", "gun", "weapon", "end", "nub", "hair", "cloth", "skirt", "cape", "tail",
        "breast", "boob", "face", "eye", "jaw", "tongue", "teeth", "ear", "lip", "brow", "lid", "nose", "cheek", "parent", "pivot", "heel", "wgt", "twk", "swing",
        "elbow", "knee", "bend", "auto", "aux", "fix", "pv", "ankle2", "tip", "twst", "scap", "scapula", "marker", "dummy", "mid", "sub", "extra"}
PREFIX = {"def", "org", "mixamorig", "bip01", "bip001", "bip", "cc", "base", "bone", "rig", "armature", "skel", "jnt", "joint", "sk", "b", "c", "bn"}
ORDINAL = re.compile(r"^\d+$")

def toks(name):
    s = re.sub(r"([a-z])([A-Z])", r"\1_\2", name)
    s = re.sub(r"(\d+)", r"_\1_", s)
    return [t.lower() for t in re.split(r"[^A-Za-z0-9]+", s) if t]

def side_of(t):
    ts = set(t)
    if ts & {"left", "lt"} or ("l" in ts): return "L"
    if ts & {"right", "rt"} or ("r" in ts): return "R"
    return None

def role_of(t):
    """Role from tokens, or None. t = tokens without side markers and prefixes."""
    s = set(x for x in t if not ORDINAL.match(x))
    if s & FINGER: return None
    ex_ = {"twist", "roll", "ik", "fk", "pole", "target", "tweak", "mch", "corrective", "jiggle", "helper", "stretch", "bendy", "proxy", "ctrl", "control", "cntrl", "offset", "socket", "attach", "end", "nub", "swing", "pv", "twst", "scap", "scapula", "marker", "dummy", "extra", "aux", "fix", "mid", "sub", "assistant", "point", "master", "pivot", "heel", "parent", "stretch", "flex", "ribs", "rib", "cs"}
    if not FLAGS.get("fitted_words", True): ex_ = ex_ - {"assistant", "point", "flex", "ribs", "rib"}
    if s & ex_: return None
    if s & {"hair", "cloth", "skirt", "cape", "tail", "breast", "boob", "face", "eye", "jaw", "tongue", "teeth", "ear", "lip", "brow", "lid", "nose", "cheek", "gun", "weapon"}: return None
    if "hand" in s or "wrist" in s: return "hand"
    if "forearm" in s or "lowerarm" in s or ("lower" in s and "arm" in s) or ("fore" in s and "arm" in s) or "elbow" in s: return "farm"
    if "upperarm" in s or "uparm" in s or ("upper" in s and "arm" in s) or ("up" in s and "arm" in s): return "uarm"
    if "clavicle" in s or "collar" in s or "clav" in s or ("shoulder" in s and "arm" not in s): return "clav"
    if "arm" in s: return "uarm"
    if "thigh" in s or "upleg" in s or "upperleg" in s or ("upper" in s and "leg" in s) or ("up" in s and "leg" in s): return "thigh"
    if "calf" in s or "shin" in s or "lowerleg" in s or ("lower" in s and "leg" in s) or ("low" in s and "leg" in s) or "lowleg" in s: return "shin"
    if "leg" in s: return "thigh"
    if "foot" in s or "ankle" in s: return "foot"
    if "toe" in s or "toes" in s or "ball" in s: return "toe"
    if "pelvis" in s or "hips" in s or "hip" in s: return "hips"
    if "neck" in s: return "neck"
    if "head" in s: return "head"
    if "spine" in s or "chest" in s or "abdomen" in s or "torso" in s or "waist" in s or "back" in s or "belly" in s: return "spine"
    return None

def clean_tokens(name):
    t = toks(name)
    side = side_of(t)
    t2 = [x for x in t if x not in ("l", "r", "left", "right", "lt", "rt") and x not in PREFIX]
    return t2, side

class RigInfo:
    def __init__(self, rig):
        self.rig = rig; self.bones = rig.data.bones; self.pb = rig.pose.bones
        self.names = [b.name for b in self.bones]
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in self.bones}
        self.children = {n: [] for n in self.names}
        for n, p in self.parent.items():
            if p: self.children[p].append(n)
        self.depth = {}
        for n in self.names:
            d = 0; p = self.parent[n]
            while p: d += 1; p = self.parent[p]
            self.depth[n] = d
        self.deform = {b.name for b in self.bones if b.use_deform}
        self.cand = self.deform if len(self.deform) >= 15 else set(self.names)
        Mw = np.array(rig.matrix_world)
        self.head = {b.name: Mw[:3, :3] @ np.array(b.head_local) + Mw[:3, 3] for b in self.bones}      # world space
        self.tail = {b.name: Mw[:3, :3] @ np.array(b.tail_local) + Mw[:3, 3] for b in self.bones}

    def ancestors(self, n):
        out = []; p = self.parent[n]
        while p: out.append(p); p = self.parent[p]
        return out
    def is_desc(self, n, anc):
        return anc in self.ancestors(n)
    def lca(self, a, b):
        sa = [a] + self.ancestors(a); sb = set([b] + self.ancestors(b))
        for x in sa:
            if x in sb: return x
        return None
    def n_deform_desc(self, n):
        cnt = 0; stack = list(self.children[n])
        while stack:
            c = stack.pop()
            if c in self.deform: cnt += 1
            stack += self.children[c]
        return cnt

def _score(n):
    t, _ = clean_tokens(n)
    extra = [x for x in t if not ORDINAL.match(x)]
    nums = sum(int(x) for x in t if ORDINAL.match(x))
    return (len(extra), nums)

def _pick(cands, info, role):
    """From bones with the same role and side: fewest extra tokens, then smallest ordinal, then shallowest."""
    return sorted(cands, key=lambda n: (_score(n), info.depth[n]))[0] if cands else None

def guess_skeleton(rig):
    info = RigInfo(rig)
    notes = []
    byrole = {}; byrole_all = {}
    for n in info.names:
        t, side = clean_tokens(n)
        r = role_of(t)
        if not r: continue
        byrole_all.setdefault((r, side), []).append(n)
        if n in info.cand: byrole.setdefault((r, side), []).append(n)
    G = {}
    def put(j, bone, how, end="head"):
        if bone: G[j] = dict(bone=bone, end=end, how=how)
    LIMB = ("clav", "uarm", "farm", "hand", "thigh", "shin", "foot", "toe")
    for s in "LR":
        for role in LIMB:
            c = byrole.get((role, s), [])
            if c: put(role + "_" + s, _pick(c, info, role), "name")
            elif FLAGS["nondeform_fallback"]:
                c = byrole_all.get((role, s), [])     # no deform bone carries that name: a non-deform bone (e.g. a DEF_ helper that lost its deform flag)
                if c: put(role + "_" + s, _pick(c, info, role), "name (non-deform bone)")
    # sides encoded by position only (no side token)
    for role in LIMB:
        c = byrole.get((role, None), [])
        if c and not (role + "_L" in G and role + "_R" in G) and len(set(round(float(info.head[n][0]), 3) for n in c)) > 1:
            put(role + "_L", _pick([n for n in c if info.head[n][0] > 0], info, role), "name+position")
            put(role + "_R", _pick([n for n in c if info.head[n][0] < 0], info, role), "name+position")
    # chain sanity by geometry: the head of the next joint sits near the tail of the previous bone
    for s in "LR":
        for a, b in (("uarm", "farm"), ("farm", "hand"), ("thigh", "shin"), ("shin", "foot")):
            ja, jb = a + "_" + s, b + "_" + s
            if ja in G and jb in G:
                ba, bb = G[ja]["bone"], G[jb]["bone"]
                L = np.linalg.norm(info.tail[ba] - info.head[ba]) + 1e-9
                if np.linalg.norm(info.head[bb] - info.tail[ba]) > 0.35 * L and np.linalg.norm(info.head[bb] - info.head[ba]) < 0.5 * L:
                    notes.append("geometry: %s head is not near the tail of %s" % (bb, ba))
    # --- hips: a named bone, else the spine-like bone nearest to the mid point of the thighs, else the common ancestor of the thighs
    both_th = "thigh_L" in G and "thigh_R" in G
    mid_th = (info.head[G["thigh_L"]["bone"]] + info.head[G["thigh_R"]["bone"]]) / 2 if both_th else None
    named = _pick(byrole.get(("hips", None), []), info, "hips")
    hips = None; how = None
    if named: hips, how = named, "name"
    elif both_th:
        pool = [n for n in info.cand if role_of(clean_tokens(n)[0]) in ("spine", "hips") and side_of(toks(n)) is None]
        if pool:
            hips = min(pool, key=lambda n: np.linalg.norm(info.head[n] - mid_th)); how = "geometry (spine-like bone nearest to the thighs)"
        if not hips or np.linalg.norm(info.head[hips] - mid_th) > 0.25:
            l = info.lca(G["thigh_L"]["bone"], G["thigh_R"]["bone"])
            while l and l not in info.cand: l = info.parent[l]
            if l: hips, how = l, "topology"
    if hips: put("hips", hips, how)
    # --- spine chain, neck, head: names + heights
    zc = None
    if "clav_L" in G and "clav_R" in G: zc = (info.head[G["clav_L"]["bone"]][2] + info.head[G["clav_R"]["bone"]][2]) / 2
    elif "uarm_L" in G and "uarm_R" in G: zc = (info.head[G["uarm_L"]["bone"]][2] + info.head[G["uarm_R"]["bone"]][2]) / 2
    sp = [n for n in byrole.get(("spine", None), []) if n != hips]
    nk = _pick(byrole.get(("neck", None), []), info, "neck")
    hd = _pick(byrole.get(("head", None), []), info, "head")
    head = hd
    if not head:
        above = [n for n in sp if zc is None or info.head[n][2] > zc]
        if above:
            head = max(above, key=lambda n: (info.n_deform_desc(n) >= 3, info.head[n][2])); notes.append("head chosen without a 'head' name: %s (highest spine-like bone with the most deform children)" % head)
    if head: put("head", head, "name" if hd else "geometry")
    if nk: put("neck", nk, "name")
    sp = [n for n in sp if n != head and n != nk]
    sp.sort(key=lambda n: info.head[n][2])
    below = [n for n in sp if zc is None or info.head[n][2] <= zc + 1e-3]
    abovesp = [n for n in sp if n not in below]
    if "neck" not in G and abovesp: put("neck", abovesp[0], "geometry (first spine-like bone above the shoulders)")
    if hips and "hips" in G:
        below = [n for n in below if info.head[n][2] >= info.head[hips][2] - 1e-3]
    if below:
        put("spine3", below[-1], "geometry (top spine-like bone at or below the shoulder height)")
        rest = below[:-1]
        if len(rest) >= 2: put("spine1", rest[0], "geometry"); put("spine2", rest[len(rest) // 2], "geometry")
        elif len(rest) == 1: put("spine1", rest[0], "geometry"); notes.append("only %d spine bones between hips and chest: spine2 missing" % (len(rest) + 1))
        else: notes.append("only one spine bone between hips and chest")
    notes.append("spine-like bones by height: %s" % (below + abovesp))
    return G, notes, info

# ---------------------------------------------------------------- controls
FOLLOW = ("COPY_TRANSFORMS", "COPY_ROTATION", "COPY_LOCATION", "CHILD_OF", "ARMATURE")
AIM = ("STRETCH_TO", "DAMPED_TRACK", "TRACK_TO", "LOCKED_TRACK")

def influence_drivers(rig):
    """{(bone, constraint name): [(prop owner bone or None, data_path)]} for drivers that drive a constraint influence."""
    out = {}
    for owner in (rig, rig.data):
        ad = owner.animation_data
        if not ad: continue
        for fc in ad.drivers:
            m = re.match(r'pose\.bones\["([^"]+)"\]\.constraints\["([^"]+)"\]\.influence', fc.data_path)
            if not m: continue
            vars_ = []
            for v in fc.driver.variables:
                for t in v.targets:
                    if t.id is not None: vars_.append((t.id.name, t.data_path, t.bone_target, t.transform_type if v.type == 'TRANSFORMS' else None))
            out.setdefault((m.group(1), m.group(2)), []).append(dict(expr=fc.driver.expression if fc.driver.type == 'SCRIPTED' else fc.driver.type, vars=vars_))
    return out

def trace(rig, name, drv, prefer="fk", max_depth=14):
    """Follow a bone back to the bone that moves it. Returns dict(control, path, kind, switches, ik, aim)."""
    pb = rig.pose.bones; path = [name]; switches = []; ik = None; aim = []; cur = name; kind = "plain"; chosen = []
    for _ in range(max_depth):
        p = pb[cur]; cands = []
        if FLAGS["shape_stop"] and p.custom_shape is not None:      # a bone with a custom shape is something the animator picks: that is the control
            kind = kind if kind != "plain" else "plain (custom shape)"
            for c in p.constraints:         # constraints on a control whose influence is driven are the IK/FK switch (e.g. an FK bone that follows the IK chain)
                for d in drv.get((cur, c.name), []):
                    switches.append(dict(bone=cur, constraint=c.name, target=getattr(c, "subtarget", ""), vars=d["vars"], expr=d["expr"]))
            break
        for c in p.constraints:
            if c.mute: continue
            if c.type in FOLLOW:
                if c.type == "ARMATURE":
                    for t in c.targets:
                        if t.target == rig and t.subtarget: cands.append((t.subtarget, c))
                elif getattr(c, "target", None) == rig and c.subtarget: cands.append((c.subtarget, c))
            elif c.type == "IK":
                ik = dict(bone=cur, target=c.subtarget, pole=c.pole_subtarget, chain=c.chain_count, use_tail=c.use_tail, use_rotation=c.use_rotation, influence=c.influence)
            elif c.type in AIM and getattr(c, "target", None) == rig and c.subtarget:
                aim.append((cur, c.type, c.subtarget))
        # an IK overlay: the bone is an FK control that an IK chain overrides through a constraint (Copy Rotation to an IK bone)
        if FLAGS["ik_overlay"] and prefer == "fk" and cands:
            fk_c = [(t, c) for t, c in cands if "ik" not in set(toks(t)) or "fk" in set(toks(t))]
            if not fk_c:
                for t, c in cands:
                    for d in drv.get((cur, c.name), []): switches.append(dict(bone=cur, constraint=c.name, target=t, vars=d["vars"], expr=d["expr"]))
                kind = kind if kind != "plain" else "plain (IK overlay ignored)"
                cands = []
        if not cands:
            ts_ = set(toks(cur)); par_ = pb[cur].parent
            # a tweak/twist helper, or a deform bone whose non-deform parent is the one that follows a control: continue from the parent
            go = par_ is not None and par_.name not in path and (bool(ts_ & {"tweak", "twist", "offset"}) or (pb[cur].bone.use_deform and not par_.bone.use_deform and any(
                (c.type in FOLLOW and getattr(c, "subtarget", "")) for c in pb[par_.name].constraints)))
            if go and FLAGS["parent_tweak"]:
                chosen.append((cur, "(parent)", par_.name, 1)); path.append(par_.name); cur = par_.name; kind = "constraint"; continue
            # a deform bone moved only through its parents (helper chain without Copy constraints): look up the parent chain for the control:
            # first an ancestor named like an FK control, else the first ancestor with a custom shape
            if FLAGS["parent_chain"] and pb[cur].bone.use_deform and par_ is not None:
                anc = []; a_ = par_
                while a_ is not None and len(anc) < 10: anc.append(a_.name); a_ = a_.parent
                fk_a = [n for n in anc if prefer in set(toks(n)) and pb[n].custom_shape is not None]
                sh_a = [n for n in anc if pb[n].custom_shape is not None and not pb[n].bone.use_deform]
                tgt_ = (fk_a or sh_a or [None])[0]
                if tgt_ and tgt_ not in path:
                    chosen.append((cur, "(ancestor with custom shape)", tgt_, 1)); path.append(tgt_); cur = tgt_; kind = "parent chain"; continue
            break
        kind = "constraint"
        # a switch: several targets (or influence driven) -> pick the one that looks like FK
        sw = [(t, c) for t, c in cands if (cur, c.name) in drv]
        for t, c in cands:
            for d in drv.get((cur, c.name), []):
                switches.append(dict(bone=cur, constraint=c.name, target=t, vars=d["vars"], expr=d["expr"]))
        def sc(tc):
            t, c = tc; ts = set(toks(t))
            return (0 if prefer in ts else (2 if ("ik" in ts and prefer == "fk") else 1), 0 if c.influence > 0.5 else 1)
        t, c = sorted(cands, key=sc)[0]
        if t in path: break
        chosen.append((cur, c.name, t, len(cands)))
        path.append(t); cur = t
    return dict(control=cur, path=path, kind=kind, switches=switches, ik=ik, aim=aim, chosen=chosen)

def guess_controls(rig, G):
    drv = influence_drivers(rig)
    C = {}
    for j, g in G.items():
        C[j] = trace(rig, g["bone"], drv)
    return C

def find_switch_props(rig, C):
    """Switch properties: custom properties read by the drivers of constraint influences along the traced paths,
    plus custom properties whose name looks like an IK/FK switch on bones near the limbs. Returns {limb_side: dict}."""
    props = {}
    for j, c in C.items():
        base = j.split("_")[0]
        if base not in ("uarm", "farm", "hand", "thigh", "shin", "foot"): continue
        limb = ("arm_" if base in ("uarm", "farm", "hand") else "leg_") + j.split("_")[1]
        for sw in c["switches"]:
            for (idn, dp, bt, tt) in sw["vars"]:
                m = re.match(r'pose\.bones\["([^"]+)"\]\["([^"]+)"\]', dp or "")
                if m: props.setdefault(limb, {})[(m.group(1), m.group(2))] = props.get(limb, {}).get((m.group(1), m.group(2)), 0) + 1
    out = {}
    for limb, d in props.items():
        (b, p), n = sorted(d.items(), key=lambda kv: -kv[1])[0]
        out[limb] = dict(bone=b, prop=p, votes=n)
    # fallback by property name on pose bones
    for pbn in rig.pose.bones:
        for k in pbn.keys():
            kl = k.lower()
            if ("ik" in kl and "fk" in kl) or "ikfk" in kl.replace("_", "") or "switch" in kl:
                t, side = clean_tokens(pbn.name)
                limb = None
                s = set(t)
                if s & {"arm", "upperarm", "hand", "forearm", "clavicle", "shoulder"} and side: limb = "arm_" + side
                if s & {"leg", "thigh", "foot", "calf", "shin"} and side: limb = "leg_" + side
                if limb and limb not in out: out[limb] = dict(bone=pbn.name, prop=k, votes=0, found_by="name")
    return out

def guess_root(rig, G, C, info):
    """Root / torso control: the control that carries the hips (top-most non-deform ancestor with a custom shape, else the hips control)."""
    hc = C.get("hips", {}).get("control")
    if not hc: return None
    best = hc; cur = info.parent[hc]
    chain = []
    while cur:
        chain.append(cur); cur = info.parent[cur]
    # candidates among ancestors: custom-shape bones that are not the world root (the very top bone)
    cs = [a for a in chain if rig.pose.bones[a].custom_shape is not None and info.parent[a] is not None]
    if cs and hc not in info.deform: best = cs[-1]
    elif cs and not info.deform.intersection(cs): best = cs[-1]
    return dict(rotation_control=hc, translation_control=best, world_root=chain[-1] if chain else None)

def guess(rig):
    G, notes, info = guess_skeleton(rig)
    C = guess_controls(rig, G)
    sw = find_switch_props(rig, C)
    root = guess_root(rig, G, C, info)
    return dict(skeleton=G, controls=C, switches=sw, root=root, notes=notes), info
