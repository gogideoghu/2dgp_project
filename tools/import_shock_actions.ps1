# Rebuild SHOCK's atlas with its dedicated 4 x 3 movement sheet.
if ((Get-Content "$PSScriptRoot/../atlas_manifest.json" -Raw | ConvertFrom-Json).dummy.version -eq 2) {
 throw 'Uniform atlas: edit tools/atlas_sources/recipe.json and run build_uniform_atlases.ps1 instead.'
}
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$library=Get-Content "$PSScriptRoot/audit_frame_bounds.ps1" -Raw
Invoke-Expression ($library.Substring(0,$library.IndexOf('$root=Split-Path')))
$m=Get-Content "$root/atlas_manifest.json" -Raw|ConvertFrom-Json
$source=[Drawing.Bitmap]::FromFile("$root/shock_actions.png")
$old=[Drawing.Bitmap]::FromFile("$root/shock_atlas.png")
$items=@()
foreach($entry in $m.shock.frames.psobject.Properties) {
 $f=$entry.Value;$image=$old
 if($entry.Name -like 'actions.*') {
  $index=[int]($entry.Name.Split('.')[-1]);$col=$index%4;$row=[int][Math]::Floor($index/4)
  $rows=@(0,[int]($source.Height*.375),[int]($source.Height*.745),$source.Height)
  $left=[int]($col*$source.Width/4);$right=[int](($col+1)*$source.Width/4)
  $f=[FrameBounds]::Find($source,$left,($source.Height-$rows[$row+1]),($right-$left),($rows[$row+1]-$rows[$row]))
  $image=$source
 }
 $items+=,@($entry.Name,$f,$image)
}
$x=64;$y=64;$rowHeight=0;$packed=@()
foreach($item in ($items|Sort-Object {$_.Item(1)[3]} -Descending)) {
 $f=$item[1]
 if($x+$f[2]+64 -gt 4096){$x=64;$y+=$rowHeight+128;$rowHeight=0}
 $packed+=,@($item[0],$f,$item[2],$x,$y)
 $x+=$f[2]+128;$rowHeight=[Math]::Max($rowHeight,$f[3])
}
$height=$y+$rowHeight+64
if($height -gt 4096){throw 'Atlas exceeds 4096 pixels'}
$out=New-Object Drawing.Bitmap(4096,$height,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g=[Drawing.Graphics]::FromImage($out)
foreach($item in $packed) {
 $f=$item[1];$image=$item[2]
 $g.DrawImage($image,(New-Object Drawing.Rectangle($item[3],$item[4],$f[2],$f[3])),(New-Object Drawing.Rectangle($f[0],($image.Height-$f[1]-$f[3]),$f[2],$f[3])),[Drawing.GraphicsUnit]::Pixel)
 $m.shock.frames.($item[0])=@($item[3],($height-$item[4]-$f[3]),$f[2],$f[3])
}
$g.Dispose();$old.Dispose();$source.Dispose()
$out.Save("$root/shock_atlas.png",[Drawing.Imaging.ImageFormat]::Png);$out.Dispose()
$m.shock.height=$height
$m|ConvertTo-Json -Depth 7|Set-Content -Encoding utf8 "$root/atlas_manifest.json"
