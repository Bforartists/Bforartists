# Runs one script in the existing build, background mode, auto execution off, with a timeout. Only kills the process it started.
# Usage: powershell -File run_bf.ps1 <script.py> <timeoutSeconds> <args after --...>
param([string]$Script, [int]$Timeout, [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
$exe = "C:\3D_Stuff\bfa_build_windows_Release_x64_vc17_Release\bin\bforartists.exe"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force "$here\logs" | Out-Null
$tag = [IO.Path]::GetFileNameWithoutExtension($Script) + "_" + (($Rest | Select-Object -First 2) -join "_").Replace("\", "_").Replace(":", "_")
$a = @("-b", "--factory-startup", "--disable-autoexec", "--python", "$here\$Script", "--") + $Rest
$p = Start-Process -FilePath $exe -ArgumentList $a -NoNewWindow -PassThru -RedirectStandardOutput "$here\logs\$tag.out.txt" -RedirectStandardError "$here\logs\$tag.err.txt"
$null = $p.Handle
if (-not $p.WaitForExit($Timeout * 1000)) { Stop-Process -Id $p.Id -Force; Write-Host "TIMEOUT after $Timeout s ($tag)"; exit 2 }
Write-Host "exit $($p.ExitCode) ($tag)"
