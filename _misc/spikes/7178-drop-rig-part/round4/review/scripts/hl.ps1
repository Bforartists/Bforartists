# Review: runs ONE headless Bforartists (or plain Blender with -Blender) on a script; private settings and temp inside review\; output to review\logs\<Tag>.txt
param([string]$Script, [string]$Blend = "", [string]$Tag = "hl", [string[]]$Extra = @(), [switch]$Blender, [int]$TimeoutS = 900)
$R = Split-Path $PSScriptRoot -Parent
$exe = if ($Blender) { "$env:BLENDER" } else { "$env:BFORARTISTS" }
$env:BLENDER_USER_RESOURCES = Join-Path $R ("userres\" + $(if ($Blender) { "hl_blender" } else { "hl_bfa" }))
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES, (Join-Path $R "tmp") | Out-Null
$env:TEMP = Join-Path $R "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$a = @("-b", "-Y", "--factory-startup")
if ($Blend -ne "") { $a += $Blend }
$a += @("--python-exit-code", "1", "--python", (Join-Path $PSScriptRoot $Script), "--") + $Extra
$out = Join-Path $R ("logs\" + $Tag + ".txt"); $err = Join-Path $R ("logs\" + $Tag + ".err.txt")
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError $err
if (-not $p.WaitForExit($TimeoutS * 1000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit $($p.ExitCode)"
