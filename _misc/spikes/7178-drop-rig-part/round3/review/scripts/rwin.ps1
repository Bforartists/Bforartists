# Review: starts ONE test window (own process, simulated events, private settings and temp in the review folder), waits at most
# 180 s, then stops exactly that PID if it is still running. Never touches any other process.
# -Patched loads the review's patched copy (review\code_patched\bfa_rigging) instead of the builder's add-on.
# Usage: rwin.ps1 -Backend opengl|vulkan -Script <file in review\scripts> -Tag <tag> [-Blend <file in the builder's blend folder>] [-Extra a,b]
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [string]$Script, [string]$Tag, [string]$Blend = "", [string[]]$Extra = @(), [switch]$Patched)
$Extra = @($Extra | ForEach-Object { $_ -split "," } | Where-Object { $_ -ne "" })
$Rev = Split-Path -Parent $PSScriptRoot
$Work = Split-Path -Parent $Rev
$exe = "$env:BFORARTISTS"
$userres = Join-Path $Rev "userres\live_$Backend"
$tmp = Join-Path $Rev "tmp"
New-Item -ItemType Directory -Force -Path $userres, $tmp, (Join-Path $Rev "logs") | Out-Null
$out = Join-Path $Rev "logs\win_${Tag}_$Backend.out.txt"; $err = Join-Path $Rev "logs\win_${Tag}_$Backend.err.txt"
$a = @("--factory-startup","--enable-event-simulate","--gpu-backend",$Backend,"-p","60","60","1300","800")
if ($Blend -ne "") {
  $copy = Join-Path $tmp ("{0}_{1}.blend" -f $Tag, $Backend)
  Copy-Item -LiteralPath (Join-Path $Work ("blend\" + $Blend)) -Destination $copy -Force
  $a += $copy
}
$a += @("--python", (Join-Path $PSScriptRoot $Script), "--", $Backend, $Tag) + $Extra
$envNames = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE","REVIEW_ADDON_ROOT"
$old = @{}; foreach ($n in $envNames) { $old[$n] = [System.Environment]::GetEnvironmentVariable($n, "Process") }
try {
  $env:BLENDER_USER_RESOURCES = $userres; $env:TEMP = $tmp; $env:TMP = $tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
  if ($Patched) { $env:REVIEW_ADDON_ROOT = Join-Path $Rev "code_patched" } else { $env:REVIEW_ADDON_ROOT = $null }
  $p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
  foreach ($n in $envNames) { [System.Environment]::SetEnvironmentVariable($n, $old[$n], "Process") }
}
"started PID $($p.Id)"
if (-not $p.WaitForExit(180000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode)"
