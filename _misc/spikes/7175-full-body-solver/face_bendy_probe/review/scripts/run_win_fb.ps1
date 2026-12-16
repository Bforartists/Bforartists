# REVIEW: ONE self-quitting test window (event simulation), own settings folder, the window's solver settings (soft limits on); waits at most 330 s and stops only its own PID.
# usage: run_win_fb.ps1 -Launch <launch.json> -Case tail|face_hand|face_fixed -Tag <name> [-Style Minimized|Normal]
param([string]$Launch, [string]$Case, [string]$Tag, [string]$Style = "Minimized", [int]$X = 1300, [int]$Y = 60)
$R = "$env:PUPPET_WORK/face_bendy_probe/review"
$exe = "$env:BFORARTISTS\bin\bforartists.exe"
$L = Join-Path $R "live\$Tag"; $ures = Join-Path $L "userres"; $tmp = Join-Path $L "tmp"; $res = Join-Path $L "results"; $scr = Join-Path $L "screens"; $sess = Join-Path $L "session"
New-Item -ItemType Directory -Force -Path $ures, $tmp, $res, $scr, $sess | Out-Null
$j = Get-Content -LiteralPath $Launch -Raw -Encoding UTF8 | ConvertFrom-Json
$blend = Join-Path $sess ([IO.Path]::GetFileName($j.blend)); Copy-Item -LiteralPath $j.blend -Destination $blend -Force
$j.blend = $blend; $lj = Join-Path $sess "launch.json"; [IO.File]::WriteAllText($lj, ($j | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
$names = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE","PUPPET_TUNING","PUPPET_PRIORITY","PUPPET_SOFT_LIMITS","PUPPET_L1_FAST","PUPPET_CODE"
$old = @{}; foreach ($n in $names) { $old[$n] = [Environment]::GetEnvironmentVariable($n, "Process") }
try {
  Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" } | ForEach-Object { Remove-Item ("Env:\" + $_.Name) }
  $env:BLENDER_USER_RESOURCES = $ures; $env:TEMP = $tmp; $env:TMP = $tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
  $env:PUPPET_TUNING = "1"; $env:PUPPET_PRIORITY = "1"; $env:PUPPET_L1_FAST = "1"     # what launch_user_window.ps1 gives the window (soft limits on, fast solve)
  $a = @("--factory-startup","--enable-event-simulate","-p","$X","$Y","1400","850",$blend,"--python",(Join-Path $R "scripts\win_fb.py"),"--",$res,$scr,$tmp,$lj,$Case)
  $p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -WindowStyle $Style -RedirectStandardOutput (Join-Path $tmp "win.out.txt") -RedirectStandardError (Join-Path $tmp "win.err.txt")
} finally { foreach ($n in $names) { [Environment]::SetEnvironmentVariable($n, $old[$n], "Process") } }
"started PID $($p.Id) $(Get-Date -Format o) ($Tag, $Case)"
$ok = $p.WaitForExit(330000)
if (-not $ok) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode) $(Get-Date -Format o)"
