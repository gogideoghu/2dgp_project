$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$path="$PSScriptRoot/atlas_sources/recipe.json"
$recipe=Get-Content $path -Raw|ConvertFrom-Json
# Source is the isolated imagegen repair. Coordinates use the recipe's
# bottom-left convention and preserve the existing fixed cell placement.
$frame=$recipe.chain.'air_combat.5'
$frame.source=@(381,321,700,715)
# Recovery art has a broader torso than idle. Reduce all three poses by 15%
# around (256,128); keep the fixed 512px cells and 128px reference unchanged.
$height=108.8
$width=700.0*$height/715.0
$frame.bounds=@((256.0+(202.0-256.0)*0.85),128.0,$width,$height)
# Scale the landing/recoil poses about the shared feet anchor, too.
$recipe.chain.'air_combat.3'.bounds=@(191.4,75.64,174.08,174.08)
$recipe.chain.'air_combat.4'.bounds=@(179.84,79.04,174.08,174.08)
if($frame.PSObject.Properties['source_file']) {$frame.source_file='chain_recovery_fixed.png'}
else {$frame|Add-Member -NotePropertyName source_file -NotePropertyValue 'chain_recovery_fixed.png'}
$recipe|ConvertTo-Json -Depth 8|Set-Content -Encoding utf8 $path
