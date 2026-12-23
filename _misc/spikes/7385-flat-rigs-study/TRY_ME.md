# 🧪 Try the flat rigs trial

Each line opens one Bforartists window on a copy of a test character, with private settings. Close it yourself. Run in PowerShell:

```powershell
& "<work>\flat_rigs_study\try.ps1" -Character image
& "<work>\flat_rigs_study\try.ps1" -Character mesh
& "<work>\flat_rigs_study\try.ps1" -Character gp
& "<work>\flat_rigs_study\try.ps1" -Character gp_onearm
& "<work>\flat_rigs_study\try.ps1" -Character image_onepiece
& "<work>\flat_rigs_study\try.ps1" -Character image_across
& "<work>\flat_rigs_study\try.ps1" -Character gp -Backend vulkan
& "<work>\flat_rigs_study\try.ps1" -Character image -Today
```

Other names: `image_bent`, `image_margin`, `image_gap`, `mesh_bent`, `mesh_onepiece`, `gp_bent`, `gp_onepiece`. `-Today` uses the add-on as it was before the study.

## 👉 What to try
1. Stay in front view. Drag **Arm** from the shelf onto the upper arm, forearm or hand. The visible drawing should light up in green.
2. Release, move a handle if you like, press **Build**.
3. Switch to Pose Mode. The new hand IK control drives the arm; set its `ik` value to 0 to rotate the FK bones instead.
4. Drag **Leg** onto a shin or thigh.
5. `image_across`: drop the Leg on the thigh where the hand covers it, to see the wrong reading.
6. `image_onepiece`: check the elbow position before Build.
