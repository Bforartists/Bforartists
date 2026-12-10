"""List the code hashes recorded in the tester's result files (run with plain python, outside Bforartists)."""
import json, glob, collections, os, sys
root = sys.argv[1]
c = collections.Counter()
for p in glob.glob(os.path.join(root, 'results', '*', '*.json')) + glob.glob(os.path.join(root, 'kits', '*', 'results', '*.json')):
    p = p.replace('\\', '/')
    try: d = json.load(open(p))
    except Exception: c[('unreadable', p)] += 1; continue
    i = d.get('info') if isinstance(d, dict) else None
    grp = p.split('/')[-3] if '/kits/' in p else 'results/' + p.split('/')[-2][:6]
    if not i: c[(grp, 'no info')] += 1; continue
    c[(grp, i.get('code_dir', '?')[-12:], str(i.get('puppet_py_sha256'))[:8], str(i.get('rig_tests_py_sha256'))[:8], str(i.get('map_sha256'))[:8])] += 1
for k, v in sorted(c.items(), key=str): print(v, k)
