# Quick Rig from Mesh (#7301) + Puppet Pose: starts the Puppet Pose window on a rigged file with the generic form and -Priority.
#   .\launch_puppet.ps1 -Rig duck|tree|teddy|octopus|tentacle       one of the prepared rigged files in blend\rigged\
#   .\launch_puppet.ps1 -Blend <file you saved after Quick Rig>      your own file (the first armature is used; give -Armature <name> if there are several)
#   add -DryRun to only print what would start.
# It is a thin wrapper: the Puppet Pose launcher (v6.5, read-only, in wp_d_puppet) does the work: fresh working copy, own settings folder,
# `-Map auto` (the automatic map from the bones and the mesh), `-Priority` (the graceful-limits level solve). Nothing of yours is changed and no other process is touched.
#   Review patch: -SelfTestSeconds N is passed to the Puppet Pose launcher (its own test flag: the window takes a screenshot and quits after N seconds).
param([ValidateSet("", "duck", "tree", "teddy", "octopus", "tentacle")][string]$Rig = "", [string]$Blend = "", [string]$Armature = "", [switch]$DryRun, [double]$SelfTestSeconds = 0)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
$Puppet = if ($env:QR_PUPPET_LAUNCHER) { $env:QR_PUPPET_LAUNCHER } else { "$env:RIG_WORK\wp_d_puppet\v6_5p_window\launch_user_window.ps1" }
if (-not (Test-Path -LiteralPath $Puppet)) { throw "Puppet Pose launcher not found: $Puppet (set QR_PUPPET_LAUNCHER)" }
$prep = @{ duck = "duck_rubber"; tree = "tree_bare"; teddy = "teddy_biped"; octopus = "octopus"; tentacle = "tentacle" }
if ($Rig -ne "" -and $Blend -ne "") { throw "use either -Rig or -Blend, not both" }
if ($Rig -eq "" -and $Blend -eq "") { throw "give -Rig duck|tree|teddy|octopus|tentacle or -Blend <file>" }
if ($Rig -ne "") {
    $Blend = Join-Path $Work ("blend\rigged\" + $prep[$Rig] + "_rig.blend")
    if ($Armature -eq "") { $Armature = $prep[$Rig] + " Rig" }       # the operator names the armature "<first mesh> Rig"
    $Label = "Quick Rig: $Rig"
} else {
    if (-not (Test-Path -LiteralPath $Blend)) { throw "file not found: $Blend" }
    $Blend = (Resolve-Path -LiteralPath $Blend).Path
    $Label = "Quick Rig: " + [System.IO.Path]::GetFileNameWithoutExtension($Blend)
}
if (-not (Test-Path -LiteralPath $Blend)) { throw "rigged file not found: $Blend (run tests\make_rigged.py or use -Blend)" }
$p2 = @{ Blend = $Blend; Map = "auto"; Priority = $true; Label = $Label }
if ($Armature -ne "") { $p2["Armature"] = $Armature }
if ($DryRun) { $p2["DryRun"] = $true }
if ($SelfTestSeconds -gt 0) { $p2["SelfTestSeconds"] = $SelfTestSeconds }
"calling: $Puppet " + (($p2.GetEnumerator() | ForEach-Object { "-" + $_.Key + " " + $_.Value }) -join " ")
& $Puppet @p2
