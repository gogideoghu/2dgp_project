$ErrorActionPreference='Stop'
if ((Get-Content "$PSScriptRoot/../atlas_manifest.json" -Raw | ConvertFrom-Json).dummy.version -eq 2) {
 throw 'Uniform atlas: edit tools/atlas_sources/recipe.json and run build_uniform_atlases.ps1 instead.'
}
Add-Type -AssemblyName System.Drawing
$root=Split-Path -Parent $PSScriptRoot
$m=Get-Content "$root/atlas_manifest.json" -Raw|ConvertFrom-Json
foreach($name in 'dummy','chain','tail','gauntlet','shock') {
 $src=[Drawing.Bitmap]::FromFile("$root/${name}_atlas.png")
 $items=@();$x=64;$y=64;$row=0
 foreach($entry in ($m.$name.frames.psobject.Properties|Sort-Object {$_.Value[3]} -Descending)) {
  $f=$entry.Value
  if($x+$f[2]+64 -gt 4096){$x=64;$y+=$row+128;$row=0}
  $items+= ,@($entry.Name,$f,$x,$y)
  $x+=$f[2]+128;$row=[Math]::Max($row,$f[3])
 }
 $height=$y+$row+64
 if($height -gt 4096){throw "$name exceeds texture limit"}
 $dst=New-Object Drawing.Bitmap(4096,$height,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
 $g=[Drawing.Graphics]::FromImage($dst)
 foreach($item in $items){
  $f=$item[1];$top=$src.Height-$f[1]-$f[3]
  $g.DrawImage($src,(New-Object Drawing.Rectangle($item[2],$item[3],$f[2],$f[3])),(New-Object Drawing.Rectangle($f[0],$top,$f[2],$f[3])),[Drawing.GraphicsUnit]::Pixel)
  $bottom=$height-$item[3]-$f[3]
  $m.$name.frames.($item[0])=@($item[2],$bottom,$f[2],$f[3])
 }
 $g.Dispose();$src.Dispose();$dst.Save("$root/${name}_atlas.png",[Drawing.Imaging.ImageFormat]::Png);$dst.Dispose()
 $m.$name.height=$height
}
$m|ConvertTo-Json -Depth 7|Set-Content -Encoding utf8 "$root/atlas_manifest.json"
