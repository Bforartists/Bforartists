import bpy, numpy as np

def make_img(name, w, h, flt):
    return bpy.data.images.new(name, w, h, alpha=True, float_buffer=flt)

def set_color(img, rgba, buf_cache={}):
    w, h = img.size
    key = (w, h)
    if key not in buf_cache:
        buf_cache.clear()
        buf_cache[key] = np.empty(w * h * 4, dtype=np.float32)
    b = buf_cache[key]
    b.reshape(-1, 4)[:] = rgba
    img.pixels.foreach_set(b)
    img.update()

def build_stack(flat, layers):
    """layers: list of dict(name,color,opacity,blend,visible,reference,locked), bottom first."""
    w, h = flat.size
    grp = {}
    for i, l in enumerate(layers):
        li = make_img(flat.name + "." + l["name"], w, h, flat.is_float)
        set_color(li, l["color"])
        grp["L%03d" % i] = {
            "image": li, "name": l["name"], "visible": int(l.get("visible", 1)),
            "locked": int(l.get("locked", 0)), "opacity": float(l.get("opacity", 1.0)),
            "blend": int(l.get("blend", 0)), "reference": int(l.get("reference", 0)),
            "offset_x": 0, "offset_y": 0,
        }
    flat["bfa_paint"] = {"version": 1, "active": len(layers) - 1, "count": len(layers), "layers": grp}
    return flat
