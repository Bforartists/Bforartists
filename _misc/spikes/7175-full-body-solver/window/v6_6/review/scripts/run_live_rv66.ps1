# RV66 reviewer: ONE self-quitting test window (event simulation), own settings folder, minimised; waits at most 400 s and stops only its own PID.
# usage: run_live_rv66.ps1 -Code <code dir> -Script <py> -Tag <name> [-Kind rigify|plain|octopus] [-Fast] [-Style Minimized|Normal]
param([string]$Code, [string]$Script, [string]$Tag, [string]$Kind = "rigify", [switch]$Fast, [string]$Style = "Minimized", [int]$X = 1300, [int]$Y = 60)
$R = "$env:PUPPET_WORK/window/v6_6\review"
$exe = "$env:BFORARTISTS\bin\bforartists.exe"
$L = Join-Path $R "live\$Tag"; $ures = Join-Path $L "userres"; $tmp = Join-Path $L "tmp"; $res = Join-Path $L "results"; $scr = Join-Path $L "screens"; $sess = Join-Path $L "session"
New-Item -ItemType Directory -Force -Path $ures, $tmp, $res, $scr, $sess | Out-Null
$names = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE","PUPPET_TUNING","PUPPET_PRIORITY","PUPPET_SOFT_LIMITS","PUPPET_L1_FAST","PUPPET_CODE"
$old = @{}; foreach ($n in $names) { $old[$n] = [Environment]::GetEnvironmentVariable($n, "Process") }
try {
  Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" } | ForEach-Object { Remove-Item ("Env:\" + $_.Name) }
  $env:BLENDER_USER_RESOURCES = $ures; $env:TEMP = $tmp; $env:TMP = $tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
  $env:PUPPET_TUNING = "1"; $env:PUPPET_PRIORITY = "1"; $env:PUPPET_CODE = $Code     # the normal start of the window (soft limits on)
  if ($Fast) { $env:PUPPET_L1_FAST = "1" }
  $userpref = Join-Path $ures "config\userpref.blend"; if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
  if ($Kind -eq "octopus") {
    $blend = Join-Path $sess "octopus.blend"; Copy-Item -LiteralPath (Join-Path $R "kit\scenes\tentacle_octopus.blend") -Destination $blend -Force
    $lj = Join-Path $sess "launch.json"; $j = Get-Content -LiteralPath (Join-Path $R "kit\scenes\launch_tentacle_octopus.json") -Raw -Encoding UTF8 | ConvertFrom-Json; $j.blend = $blend
    [IO.File]::WriteAllText($lj, ($j | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
    $a = @("--factory-startup","--enable-event-simulate","-p","$X","$Y","1400","850",$blend,"--python",$Script,"--",$res,$scr,$tmp,$lj)
  } else {
    $src = if ($Kind -eq "plain") { "$env:PUPPET_WORK/plain-chains/blends\A.blend" } else { "$env:PUPPET_RIGS\rigify__biped_light.blend" }
    $blend = Join-Path $sess "$Kind.blend"; Copy-Item -LiteralPath $src -Destination $blend -Force
    $a = @("--factory-startup","--enable-event-simulate","-p","$X","$Y","1400","850",$blend,"--python",$Script,"--",$res,$scr,$tmp,$Kind)
  }
  $p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -WindowStyle $Style -RedirectStandardOutput (Join-Path $tmp "win.out.txt") -RedirectStandardError (Join-Path $tmp "win.err.txt")
} finally { foreach ($n in $names) { [Environment]::SetEnvironmentVariable($n, $old[$n], "Process") } }
"started PID $($p.Id) $(Get-Date -Format o) ($Tag, $Kind, code $Code, fast $Fast)"
$ok = $p.WaitForExit(400000)
if (-not $ok) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode) $(Get-Date -Format o)"
