import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/scripts"))
from colour34 import over, hexc
BG = hexc("666666")
MARKS = {"loc live ORANGE": (1.0, 0.55, 0.0), "loc recorded RED": (0.90, 0.10, 0.12), "rot live BLUE": (0.16, 0.45, 1.0), "rot recorded PURPLE": (0.55, 0.10, 0.75), "lock live GREEN": (0.30, 0.85, 0.35), "lock recorded DARK GREEN": (0.05, 0.50, 0.15)}
OTHERS = {"drag line (white)": (0.97, 0.97, 0.97), "hover disc over bg (a 0.22)": over((1, 1, 1), 0.22, BG), "bone tint pin-rot (blue a.6 over bg)": over((0.16, 0.45, 1.0), 0.6, BG), "bone tint lock (green a.45 over bg)": over((0.30, 0.85, 0.35), 0.45, BG)}
LIVE_REC = [("loc live ORANGE", "loc recorded RED"), ("rot live BLUE", "rot recorded PURPLE"), ("lock live GREEN", "lock recorded DARK GREEN")]
