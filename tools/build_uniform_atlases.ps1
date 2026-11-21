# Deterministic asset compilation. Source pixels and placement recipe are immutable inputs.
param([string]$Only)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=Split-Path -Parent $PSScriptRoot
$recipe=Get-Content "$PSScriptRoot/atlas_sources/recipe.json" -Raw|ConvertFrom-Json
# Pack as much original artwork as fits about the existing pivot. Reserve two
# extra pixels for the bicubic filter inside the required transparent gutter.
function Get-FrameReferenceHeight($source, $bounds, $pivotY) {
 $left,$bottom,$width,$height=$bounds
 $limits=@($source[2]/$width; $source[3]/$height)
 if($left -lt 256){$limits+=222/(256-$left)}
 if($left+$width -gt 256){$limits+=222/($left+$width-256)}
 if($bottom -lt $pivotY){$limits+=($pivotY-34)/($pivotY-$bottom)}
 if($bottom+$height -gt $pivotY){$limits+=(478-$pivotY)/($bottom+$height-$pivotY)}
 $scale=($limits | Measure-Object -Minimum).Minimum
 return [Math]::Max(128,[int][Math]::Floor(128*$scale+0.000001))
}
$manifest=[ordered]@{}
if($Only){(Get-Content "$root/atlas_manifest.json" -Raw|ConvertFrom-Json).psobject.Properties | ForEach-Object {$manifest[$_.Name]=$_.Value}}
foreach($character in $recipe.psobject.Properties) {
 $name=$character.Name
 if($Only -and $name -ne $Only){continue}
 $sourceImages=@{}
 $sourceImages['default']=[Drawing.Bitmap]::FromFile("$PSScriptRoot/atlas_sources/$name.png")
 $rows=[Math]::Max(6,[int][Math]::Ceiling(@($character.Value.psobject.Properties).Count/8.0))
 $height=512*$rows
 $dst=New-Object Drawing.Bitmap(4096,$height,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
 $g=[Drawing.Graphics]::FromImage($dst)
 $g.CompositingMode=[Drawing.Drawing2D.CompositingMode]::SourceCopy
 $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
 $frames=[ordered]@{};$bounds=[ordered]@{};$references=[ordered]@{};$i=0
 foreach($entry in $character.Value.psobject.Properties) {
  $f=$entry.Value.source;$b=$entry.Value.bounds
  $sourceFile=if($entry.Value.source_file){$entry.Value.source_file}else{'default'}
  if(-not $sourceImages.ContainsKey($sourceFile)) {
   $sourceImages[$sourceFile]=[Drawing.Bitmap]::FromFile("$PSScriptRoot/atlas_sources/$sourceFile")
  }
  $src=$sourceImages[$sourceFile]
  if($f[0] -lt 0 -or $f[1] -lt 0 -or $f[2] -le 0 -or $f[3] -le 0 -or
     $f[0]+$f[2] -gt $src.Width -or $f[1]+$f[3] -gt $src.Height){throw "Invalid source crop: $name/$($entry.Name)"}
  if($b[0] -lt 32 -or $b[1] -lt 32 -or $b[0]+$b[2] -gt 480 -or $b[1]+$b[3] -gt 480){throw "Unsafe bounds: $name/$($entry.Name)"}
  $x=($i%8)*512;$top=[int][Math]::Floor($i/8)*512
  # Isolate the source crop before filtering so neighbouring art cannot bleed in.
  $crop=$src.Clone((New-Object Drawing.Rectangle($f[0],($src.Height-$f[1]-$f[3]),$f[2],$f[3])),[Drawing.Imaging.PixelFormat]::Format32bppArgb)
  # Optional neighbouring artwork inside the crop, in local top-left pixels.
  $exclude=$entry.Value.exclude_rect
  if($exclude) {
   $mask=[Drawing.Graphics]::FromImage($crop)
   $mask.CompositingMode=[Drawing.Drawing2D.CompositingMode]::SourceCopy
   $mask.FillRectangle([Drawing.Brushes]::Transparent,[int]$exclude[0],[int]$exclude[1],[int]$exclude[2],[int]$exclude[3])
   $mask.Dispose()
  }
  $pivotY=if($entry.Name -like 'hook.*'){256}else{128}
  $reference=Get-FrameReferenceHeight $f $b $pivotY
  $density=$reference/128.0
  $packed=@((256+($b[0]-256)*$density),($pivotY+($b[1]-$pivotY)*$density),($b[2]*$density),($b[3]*$density))
  $target=New-Object Drawing.RectangleF(($x+$packed[0]),($top+512-$packed[1]-$packed[3]),$packed[2],$packed[3])
  $g.DrawImage($crop,$target)
  $crop.Dispose()
  $frames[$entry.Name]=@($x,($height-$top-512),512,512)
  $bounds[$entry.Name]=$packed
  $references[$entry.Name]=$reference
  $i++
 }
 $g.Dispose();foreach($image in $sourceImages.Values){$image.Dispose()};$dst.Save("$root/${name}_atlas.png");$dst.Dispose()
 $manifest[$name]=[ordered]@{version=2;width=4096;height=$height;cell_size=512;reference_height=128;anchor=@(256,128);padding=32;frames=$frames;content_bounds=$bounds;frame_reference_heights=$references}
}
$manifest|ConvertTo-Json -Depth 8|Set-Content -Encoding utf8 "$root/atlas_manifest.json"
