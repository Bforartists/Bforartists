# Rigging Kit prototype (#7178 round 4, #7288, #7324, #7382): starts ONE Bforartists window for you to try by hand, with the changed interface script swapped in for that window only.
#   .\launch_user_window.ps1 -Subject start      (#7382: the light biped; then Add > Armature > Armature Assets)
#   .\launch_user_window.ps1 -Subject wzarm      (#7382: an arm rig that is no asset yet: choose Asset Edit Mode in the mode list for the wizard. Also wztail, wzleg, wzhindleg, wzwing, wzneck, wzinsect)
#   .\launch_user_window.ps1 -Subject partarm   (#7324: the hand-built FK/IK arm as an ordinary armature: Make Part. Also parttail, parttorso, partleg (the Rigify leg cut), tube (the light biped and a tapered tube))
#   .\launch_user_window.ps1 -Backend opengl -Subject stand      (torso stand: a socket for the right arm)
#   .\launch_user_window.ps1 -Backend vulkan -Subject light      (light biped, bare mesh)
#   .\launch_user_window.ps1 -Subject apose                      (an A-posed female body)
#   .\launch_user_window.ps1 -Subject sculpt                     (the two sculpted arm meshes: 198k vertices and the 3k one with booleaned hand)
#   .\launch_user_window.ps1 -Subject two                         (the light biped and the A-posed female side by side: target highlight, selection filter)
#   .\launch_user_window.ps1 -Subject flow                        (the bare light biped: drop Spine, then Arms on the shoulder rings, Legs on the hip rings)
#   .\launch_user_window.ps1 -Subject robot                       (#7288: the robot arm, 28 rigid pieces under a tree of empties: the object-tree guess, rigid parenting)
#   .\launch_user_window.ps1 -Subject alien                       (#7288: the alien arm, two meshes: the group guess)
#   .\launch_user_window.ps1 -Subject bones                       (#7288: the skeleton arm, one open mesh: the shape guess)
#   .\launch_user_window.ps1 -Subject rigged                      (#7288: a body that already has a Rigify rig and weights: bones only, skinning off with a warning)
# -DryRun    only prints what would start: no copy, no folder, no Bforartists.
# -SelfCheck starts the same start-up script with a flag that makes the window take a screenshot and quit by itself; a watchdog stops exactly
#            that PID after 60 s. Used to verify the launcher; you do not need it.
# It copies the blend to session\<stamp>.blend (the originals are never opened), starts a separate Bforartists instance with its own
# settings folder (--factory-startup), enables the add-on from this folder (nothing is installed) and returns.
# The log (logs\launch_user_<subject>.log) prints KIT READY with the active shelf and the backend. It never stops or touches any other
# Bforartists or Blender process. Close the window yourself when you are done.
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [ValidateSet("stand","light","apose","sculpt","two","flow","robot","alien","bones","rigged","partarm","parttail","parttorso","partleg","tube","dog","wing","neck","start","wzarm","wztail","wzleg","wzhindleg","wzwing","wzneck","wzinsect")][string]$Subject = "start", [switch]$DryRun, [switch]$SelfCheck)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
$exe = if ($env:DROP_BFA_EXE) { $env:DROP_BFA_EXE } else { "$env:BFORARTISTS" }
if (-not $DryRun -and -not (Test-Path $exe)) { throw "Bforartists not found: $exe" }
$srcName = @{ stand = "torso_socket.blend"; light = "mesh__biped_light.blend"; apose = "mesh__body_female_stylized.blend"; sculpt = "Arm-Sculpt-CC0.blend"; two = "two_meshes.blend"; flow = "mesh__biped_light.blend"; robot = "arms_test.blend"; alien = "arms_test.blend"; bones = "arms_test.blend"; rigged = "rigify_biped_light.blend"; partarm = "test_part_arm.blend"; parttail = "test_part_tail.blend"; parttorso = "test_part_torso.blend"; partleg = "test_part_leg_rigify.blend"; tube = "mesh__biped_light.blend"; dog = "rv_live_dog.blend"; wing = "rv_live_wing.blend"; neck = "rv_live_neck.blend"; start = "mesh__biped_light.blend"; wzarm = "wz_arm.blend"; wztail = "wz_tail.blend"; wzleg = "wz_leg.blend"; wzhindleg = "wz_hindleg.blend"; wzwing = "wz_wing.blend"; wzneck = "wz_neck.blend"; wzinsect = "wz_insect.blend" }[$Subject]
$Src = Join-Path $Work ("blend\" + $srcName)
if (-not (Test-Path -LiteralPath $Src)) { throw "subject file not found: $Src" }
if (-not (Test-Path -LiteralPath (Join-Path $Work "bfa_rigging\parts.blend"))) { throw "bfa_rigging\parts.blend missing: run tools\make_parts.py (it lives next to the add-on folder, not inside it) (see TRY_ME.md)" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "session"
$Blendcopy = Join-Path $Sess ("{0}_{1}_{2}.blend" -f $Subject, $Backend, $stamp)
$Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"
$UserRes = Join-Path $Work ("userres_user_" + $Backend)
$script = Join-Path $Work "tests\launch_user.py"
$a = @("--factory-startup","--gpu-backend",$Backend,"-p","80","60","1500","900",$Blendcopy,"--python",$script,"--",$Subject,$Logs)
if ($SelfCheck) { $a += "selfquit" }
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Blendcopy"; "settings folder: $UserRes"; return }
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes | Out-Null
Copy-Item -LiteralPath $Src -Destination $Blendcopy
$envNames = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE"
$envOld = @{}; foreach ($n in $envNames) { $envOld[$n] = [System.Environment]::GetEnvironmentVariable($n, "Process") }
try {
    $env:BLENDER_USER_RESOURCES = $UserRes
    $env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
    # first start with a fresh settings folder: write the settings once in the background so the first-run splash does not cover the window
    $userpref = Join-Path $UserRes "config\userpref.blend"
    if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
    $out = Join-Path $Logs ("user_{0}_{1}_{2}.out.txt" -f $Subject, $Backend, $stamp); $err = Join-Path $Logs ("user_{0}_{1}_{2}.err.txt" -f $Subject, $Backend, $stamp)
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
    foreach ($n in $envNames) { [System.Environment]::SetEnvironmentVariable($n, $envOld[$n], "Process") }
}
$p.Id | Out-File (Join-Path $Sess ("last_user_pid_{0}_{1}.txt" -f $Subject, $Backend))
"Rigging Kit prototype: started PID $($p.Id), backend $Backend, working copy $Blendcopy. Log: $out"
if ($SelfCheck) {
    if (-not $p.WaitForExit(60000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
    "self-check finished"
}
