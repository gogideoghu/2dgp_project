$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$path="$PSScriptRoot/atlas_sources/recipe.json"
$recipe=Get-Content $path -Raw|ConvertFrom-Json
# Source is the isolated imagegen repair. Coordinates use the recipe's
# bottom-left convention and preserve the existing fixed cell placement.
$frame=$recipe.chain.'air_combat.5'
$frame.source=@(381,321,700,715)
$frame.bounds=@(147.2,74.4,204.8,204.8)
if($frame.PSObject.Properties['source_file']) {$frame.source_file='chain_recovery_fixed.png'}
else {$frame|Add-Member -NotePropertyName source_file -NotePropertyValue 'chain_recovery_fixed.png'}
$recipe|ConvertTo-Json -Depth 8|Set-Content -Encoding utf8 $path
