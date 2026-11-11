# Correct only the known contaminated edges; keep intentional detached effects.
if ((Get-Content "$PSScriptRoot/../atlas_manifest.json" -Raw | ConvertFrom-Json).dummy.version -eq 2) {
 throw 'Uniform atlas: edit tools/atlas_sources/recipe.json and run build_uniform_atlases.ps1 instead.'
}
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$source=Get-Content "$PSScriptRoot/audit_frame_bounds.ps1" -Raw
Invoke-Expression ($source.Substring(0,$source.IndexOf('$root=Split-Path')))
$m=Get-Content "$root/atlas_manifest.json" -Raw|ConvertFrom-Json
foreach($name in 'dummy','chain','tail') {
 $image=[Drawing.Bitmap]::FromFile("$root/${name}_atlas.png")
 foreach($index in 4..10) {
  $entry=$m.$name.frames.psobject.Properties["combat.$index"]
  $f=$entry.Value
  $b=[FrameBounds]::Find($image,$f[0],$f[1],$f[2],$f[3])
  $entry.Value=@($f[0],$f[1],$f[2],[Math]::Min($f[3],$b[1]+$b[3]-$f[1]+3))
 }
 if($name -eq 'tail') {
  foreach($key in 'combat.3','skill.grapple.4','skill.grapple.5') {
   $entry=$m.$name.frames.psobject.Properties[$key];$f=$entry.Value
   $b=[FrameBounds]::Find($image,$f[0],$f[1],$f[2],$f[3])
   $left=[Math]::Max($f[0],$b[0]-3)
   $entry.Value=@($left,$f[1],($f[2]-($left-$f[0])),$f[3])
  }
 }
 $image.Dispose()
}
$m|ConvertTo-Json -Depth 7|Set-Content -Encoding utf8 "$root/atlas_manifest.json"
