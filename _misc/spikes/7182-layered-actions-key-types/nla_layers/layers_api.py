"""Layer helpers on top of NLA tracks. Everything here is plain Python data API unless stated."""
import bpy
from lib import set_influence

def _scene_range():
    s = bpy.context.scene
    return s.frame_start, s.frame_end

def push_down_if_needed(obj):
    """Data-API push down (the operator nla.action_pushdown needs NLA context; there is no BKE function in RNA)."""
    ad = obj.animation_data_create()
    act = ad.action
    if act is None:
        return None
    if ad.use_tweak_mode:
        raise RuntimeError("leave tweak mode first")
    slot = ad.action_slot
    fr = act.curve_frame_range
    tr = ad.nla_tracks.new(); tr.name = "Base"
    st = tr.strips.new(act.name, int(fr[0]), act)
    if slot is not None:
        st.action_slot = slot
    st.blend_type = ad.action_blend_type
    if ad.action_influence != 1.0:
        set_influence(st, ad.action_influence)
    st.extrapolation = 'HOLD'
    ad.action = None
    return tr, st

def new_layer(obj, name, blend='COMBINE', influence=1.0, enter_tweak=True):
    ad = obj.animation_data_create()
    if ad.use_tweak_mode:
        ad.use_tweak_mode = False          # NOTE leaves scene.is_nla_tweakmode stale (see t5 output)
    push_down_if_needed(obj)
    f0, f1 = _scene_range()
    act = bpy.data.actions.new(name)
    slot = act.slots.new(id_type=obj.id_type, name=obj.name)
    # empty action: give it a fixed frame range so the strip covers the scene range
    act.use_frame_range = True
    act.frame_start = f0; act.frame_end = f1
    tr = ad.nla_tracks.new(); tr.name = name
    st = tr.strips.new(name, f0, act)
    if st.action_slot is None:
        st.action_slot = slot
    st.blend_type = blend
    st.extrapolation = 'NOTHING'
    if influence != 1.0:
        set_influence(st, influence)
    if enter_tweak:
        select_only(ad, tr, st)
        ad.use_tweak_mode = True
    return tr, st

def select_only(ad, tr, st):
    for t in ad.nla_tracks:
        t.select = False
        for s in t.strips: s.select = False
    ad.nla_tracks.active = tr
    tr.select = True
    st.select = True

def layer_tracks(obj):
    return [t for t in obj.animation_data.nla_tracks]

def rebuild_order(obj, order):
    """Reorder layers by rebuilding tracks (no RNA/operator to move a track in this build).
    order: list of existing tracks, bottom first. Copies the single strip of each. Loses animated influence F-curve unless copied."""
    ad = obj.animation_data
    specs = []
    for t in order:
        st = t.strips[0]
        spec = dict(name=t.name, mute=t.mute, solo=t.is_solo, strip=st, act=st.action, slot=st.action_slot,
                    start=st.frame_start, blend=st.blend_type, ext=st.extrapolation,
                    infl=st.influence, animinfl=st.use_animated_influence, smute=st.mute)
        specs.append(spec)
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    out = []
    for sp in specs:
        tr = ad.nla_tracks.new(); tr.name = sp['name']
        st = tr.strips.new(sp['act'].name, int(sp['start']), sp['act'])
        st.action_slot = sp['slot']
        st.blend_type = sp['blend']; st.extrapolation = sp['ext']
        set_influence(st, sp['infl']) if sp['animinfl'] else None
        tr.mute = sp['mute']; st.mute = sp['smute']
        out.append((tr, st))
    return out
