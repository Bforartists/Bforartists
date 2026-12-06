"""Review 2: outside Blender. Which editor (Space*) structs and data block types does each file hold? Used to see what the
files that fail File > Open have in common. Usage: python -I rv_blendscan.py file1.blend file2.blend ..."""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blendfile

for path in sys.argv[1:]:
    try:
        bf = blendfile.open_blend(path)
    except Exception as e:
        print("SCAN FAIL", path, e); continue
    types = collections.Counter()
    for b in bf.blocks:
        if b.code == b'ENDB' or b.code == b'DNA1': continue
        try:
            types[bf.structs[b.sdna_index].dna_type_id.decode()] += 1
        except Exception:
            pass
    spaces = {k: v for k, v in types.items() if k.startswith("Space") or k in ("View3D", "SpaceSeq", "ARegion", "ScrArea")}
    mism = []
    for b in bf.blocks:
        if b.code in (b'ENDB', b'DNA1'): continue
        if bf.structs[b.sdna_index].dna_type_id != b'ScrArea': continue
        try:
            st = b.get(b'spacetype'); first = b.get_pointer((b'spacedata', b'first'))
            fst = first.get(b'spacetype') if first is not None else None
            fname = bf.structs[first.sdna_index].dna_type_id.decode() if first is not None else None
            if first is not None and fst != st: mism.append((st, fst, fname))
        except Exception as e:
            mism.append(("err", repr(e)[:80]))
    print("FILE", os.path.basename(path), "version", bf.header.version)
    print("   spaces", dict(sorted(spaces.items())))
    print("   area/space mismatches", mism[:10])
    bf.close()
