# Quick Rig from Mesh (#7301), research prototype, round 2: starts ONE Bforartists window for you to try by hand.
#   .\launch_user_window.ps1 -Mesh duck            a rubber duck (a blob: wings, neck, head, tail)
#   .\launch_user_window.ps1 -Mesh tree            a bare tree (29 branch ends)
#   .\launch_user_window.ps1 -Mesh tree_shells     the same tree made of 28 loose, overlapping tubes
#   .\launch_user_window.ps1 -Mesh octopus|teddy|tentacle|tail|glove|cactus|lamp|starfish
#   .\launch_user_window.ps1 -Mesh chair|trousers|trex|spider|centipede|coral|hand_long      (round 2: assemblies, open cloth, new shapes)
#   .\launch_user_window.ps1 -Mesh all             the 19 test meshes in a grid (click one, then Object > Quick Rig from Mesh)
#   .\launch_user_window.ps1 -Mesh <path to a .blend file of your own>
#   .\launch_user_window.ps1 -Mesh duck -DryRun    only prints what it would start (no copy, no folder, no Bforartists)
#   .\launch_user_window.ps1 -Mesh duck -SelfTestSeconds 6   test flag: the window runs the operator, takes two screenshots (screens\selftest_*.png) and quits itself
# What it does: copies the file to a fresh working copy in session\ (the original is never opened), starts a separate Bforartists
# window with --factory-startup and its own settings folder, loads bfa_quick_rig AND bfa_quick_bendy with --python and returns. No event
# simulation, no time limit, no watchdog; it never stops or touches any other Bforartists or Blender process. Close the window yourself.
param([string]$Mesh = "duck", [switch]$DryRun, [double]$SelfTestSeconds = 0)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
# Review patch: the meshes and the Quick Bendy Bone add-on are found by walking up from this folder (the launcher also works from a copy of the folder)
function Find-Up([string]$from, [string]$rel) { $d = $from; while ($d) { if (Test-Path -LiteralPath (Join-Path $d $rel)) { return $d }; $d = Split-Path -Parent $d }; return $null }
$Stage1 = Find-Up $Work "meshes\out"
if (-not $Stage1) { throw "folder meshes\out not found above $Work" }
$exe = if ($env:QR_BFA_EXE) { $env:QR_BFA_EXE } else { "$env:BFORARTISTS" }
$map = @{ duck = "duck_rubber"; tree = "tree_bare"; tree_shells = "tree_bare_shells"; octopus = "octopus"; teddy = "teddy_biped"; tentacle = "tentacle"; tail = "tail_fluffy"; glove = "glove_hand"; cactus = "cactus"; lamp = "lamp_desk"; starfish = "starfish" }
# round 2: more shapes; the folders are found by walking up from here (the test meshes of the stage 1 / review rounds and this round's own four)
$NewDir = $null; $d0 = Find-Up $Work "7301_quick_rig\review\newshapes\out"; if ($d0) { $NewDir = Join-Path $d0 "7301_quick_rig\review\newshapes\out" }
$New2Dir = $null; $d1 = Find-Up $Work "newshapes2\out"; if ($d1) { $New2Dir = Join-Path $d1 "newshapes2\out" }
$extra = @{ chair = @($NewDir, "chair"); trousers = @($NewDir, "trousers"); trex = @($NewDir, "trex"); hand_long = @($New2Dir, "hand_long"); centipede = @($New2Dir, "centipede"); coral = @($New2Dir, "coral"); spider = @($New2Dir, "spider") }
if ($Mesh -eq "all") { $Src = Join-Path $Work "blend\all_meshes.blend"; $Tag = "all" }
elseif ($map.ContainsKey($Mesh)) { $Src = Join-Path $Stage1 ("meshes\out\" + $map[$Mesh] + ".blend"); $Tag = $Mesh }
elseif ($extra.ContainsKey($Mesh) -and $extra[$Mesh][0]) { $Src = Join-Path $extra[$Mesh][0] ($extra[$Mesh][1] + ".blend"); $Tag = $Mesh }
else {
    if (-not (Test-Path -LiteralPath $Mesh)) { throw "unknown -Mesh '$Mesh': use duck|tree|tree_shells|octopus|teddy|tentacle|tail|glove|cactus|lamp|starfish|chair|trousers|trex|spider|centipede|coral|hand_long|all or the path of a .blend file" }
    $Src = (Resolve-Path -LiteralPath $Mesh).Path
    $Tag = "custom_" + ([System.IO.Path]::GetFileNameWithoutExtension($Src) -replace '[^A-Za-z0-9_-]', '_')
}
if (-not (Test-Path -LiteralPath $exe)) { throw "Bforartists not found: $exe (set QR_BFA_EXE to another build)" }
if (-not (Test-Path -LiteralPath $Src)) { throw "file not found: $Src" }
$RigDir = $Work                                   # contains bfa_quick_rig\
# Review patch: the CURRENT Quick Bendy Bone add-on of the sister prototype (7292_bendy\bfa_quick_bendy, the reviewed one), not the older copy in code_ref\
$BendyRoot = Find-Up $Work "7292_bendy\bfa_quick_bendy"
if (-not $BendyRoot) { throw "7292_bendy\bfa_quick_bendy not found above $Work" }
$BendyDir = Join-Path $BendyRoot "7292_bendy"     # contains bfa_quick_bendy\
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "session"; $Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"
$UserRes = Join-Path $Work "userres_user"
$Copy = Join-Path $Sess ("{0}_{1}.blend" -f $Tag, $stamp)
$script = Join-Path $Work "code\launch_user.py"
$a = @("--factory-startup", "-p", "80", "60", "1500", "900", $Copy, "--python", $script, "--", $RigDir, $BendyDir, $Tag, $Logs)
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Copy"; "add-ons: $RigDir\bfa_quick_rig and $BendyDir\bfa_quick_bendy"; "settings folder: $UserRes"; return }
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes | Out-Null
Copy-Item -LiteralPath $Src -Destination $Copy
# remember the caller's environment and put it back after the start (a later Bforartists started from this console must not use these folders)
$names = "BLENDER_USER_RESOURCES", "TEMP", "TMP", "PYTHONDONTWRITEBYTECODE", "QR_SELFTEST"
$old = @{}; foreach ($n in $names) { $old[$n] = [System.Environment]::GetEnvironmentVariable($n, "Process") }
try {
    $env:BLENDER_USER_RESOURCES = $UserRes; $env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
    if ($SelfTestSeconds -gt 0) { $env:QR_SELFTEST = "$SelfTestSeconds" } else { Remove-Item Env:\QR_SELFTEST -ErrorAction SilentlyContinue }
    # first start with a fresh settings folder: write the settings once in the background so the first-run splash does not cover the window
    $userpref = Join-Path $UserRes "config\userpref.blend"
    if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
    $out = Join-Path $Logs ("user_{0}_{1}.out.txt" -f $Tag, $stamp); $err = Join-Path $Logs ("user_{0}_{1}.err.txt" -f $Tag, $stamp)
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
    foreach ($n in $names) { [System.Environment]::SetEnvironmentVariable($n, $old[$n], "Process") }
}
$p.Id | Out-File (Join-Path $Sess ("last_user_pid_{0}.txt" -f $Tag))
"Quick Rig from Mesh: started PID $($p.Id), working copy $Copy"
if ($SelfTestSeconds -gt 0) {      # test flag only: wait for the window to quit by itself; stop only this PID if it hangs
    $ok = $p.WaitForExit([int](($SelfTestSeconds + 90) * 1000))
    if (-not $ok) { "self test: still running, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
    "self test finished, exit code $($p.ExitCode)"
}
