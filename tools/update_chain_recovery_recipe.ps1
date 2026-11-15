$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$path="$PSScriptRoot/atlas_sources/recipe.json"
$recipe=Get-Content $path -Raw|ConvertFrom-Json
# Source is the isolated imagegen repair. Coordinates use the recipe's
# bottom-left convention and preserve the existing fixed cell placement.
$frame=$recipe.chain.'air_combat.5'
$frame.source=@(381,321,700,715)
# Tight crop has no old cell margins: normalize body height and put feet on 128.
$height=128.0
$width=700.0*$height/715.0
$frame.bounds=@(202.0,128.0,$width,$height)
if($frame.PSObject.Properties['source_file']) {$frame.source_file='chain_recovery_fixed.png'}
else {$frame|Add-Member -NotePropertyName source_file -NotePropertyValue 'chain_recovery_fixed.png'}
$recipe|ConvertTo-Json -Depth 8|Set-Content -Encoding utf8 $path
