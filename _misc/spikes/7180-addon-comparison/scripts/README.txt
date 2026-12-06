7180 add-on comparison: how to rerun (Windows, Git Bash). Everything is headless; nothing opens a window.

Env: scripts/run_bf.sh  = Bforartists build (path inside), BLENDER_USER_RESOURCES=userres, BLENDER_USER_EXTENSIONS=userext (private)
     scripts/run_blender.sh = Blender daily 5.4.0 alpha fbe82a461016, private userres_plain/userext_plain, no add-ons

0. Downloads (hash-checked against the extensions API listing) are in downloads/, unpacked read-only copies in addons/<name>/.
   Install into the private extension repo:  run_bf.sh scripts\t0_install.py <zip> [<zip>...]
1. Retarget matrix:   scripts/run_all_matrix.sh      (rt_bulletproof.py, rt_retarget.py; rt_common.py has loaders and metrics)
   BoneCraft (PR 7088): scripts/run_bc_matrix.sh     (imports the boneforge package from a copy, does NOT register the add-on)
   Retarget "tuned" variant: run_bf.sh rt_retarget.py <src> <tgt> x x tuned
2. Result files checked without the add-on:   scripts/run_verify.sh blender|bforartists <out.json>   (rt_verify.py)
3. Summaries:   python scripts/aggregate_retarget.py  -> results/retarget_summary.csv ;  python scripts/aggregate_weights.py -> results/weights_summary.csv
4. Paths:  emp_s1_sparse.py, emp_s2_dense.py, emp_s3_auxscene.py (Editable Motion Paths via its own scripting api); ghost_s1.py (Ghost Tool PR 7087, imported from a copy and register()ed)
   no-add-on check:  emp_verify.py <scenario.json> <out.json>  (run with run_blender.sh)
5. Weights:  scripts/run_weights_matrix.sh  (w_weights.py) ; t5_ch29heat.py = the native bone heat failure probe on Mixamo Ch29.
   The MIT solver was built with:  cd addons/surface_heat_diffuse/src && g++ *.cpp -std=c++11 -pthread -O2 -o ../shd.exe   (source from github.com/meshonline/Surface-Heat-Diffuse-Skinning, MIT)
Test inputs (read-only): D:\LIBRARY\RIGS\Mixamo (Animations\F_Walking.fbx, F_Fast Run.fbx, Ch29_nonPBR.fbx), D:\LIBRARY\RIGS\Body Mechanics Rigs CC0.blend (Jack),
   C:\3D_Stuff\bfa_spikes\7181-mesh2motion\decoded\human (walk.glb, run-female.glb, model.glb). Rigify target is generated in-script (human metarig).
Not reproducible without the original folders: the library rig files themselves.
