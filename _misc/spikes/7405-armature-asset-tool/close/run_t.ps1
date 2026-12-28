# SPDX-License-Identifier: GPL-2.0-or-later
param([string]$Backend="opengl",[string]$Script="live_t.py",[string]$Tag="t",[string]$Blend="blend\body3d.blend")
$W = $PSScriptRoot
if ($Blend -ne "") { & "$W\run_live.ps1" -Backend $Backend -Script $Script -Tag $Tag -Blend (Join-Path $W $Blend) } else { & "$W\run_live.ps1" -Backend $Backend -Script $Script -Tag $Tag }
Select-String -Path "$W\logs\live_${Tag}_$Backend.log" -Pattern "CHECK FAIL|RESULT|Error|Traceback|line \d+|SHOW" | ForEach-Object { $_.Line } | Select-Object -First 60
"passes: " + (Select-String -Path "$W\logs\live_${Tag}_$Backend.log" -Pattern "CHECK PASS").Count
