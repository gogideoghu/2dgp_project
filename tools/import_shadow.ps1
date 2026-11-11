# Import transparent source sheets, separating poses before uniform atlas compilation.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System.Drawing;
public static class ShadowBounds {
 public static int[] Find(Bitmap b,int x,int y,int w,int h) {
  int l=x+w,t=y+h,r=x,bottom=y;
  for(int py=y;py<y+h;py++)for(int px=x;px<x+w;px++)if(b.GetPixel(px,py).A>16){
   l=System.Math.Min(l,px);t=System.Math.Min(t,py);r=System.Math.Max(r,px);bottom=System.Math.Max(bottom,py);
  }
  return new int[]{l,t,r-l+1,bottom-t+1};
 }
}
'@
$dir="$PSScriptRoot/atlas_sources"
$library=Get-Content "$PSScriptRoot/audit_frame_bounds.ps1" -Raw
$start=$library.IndexOf('Add-Type -ReferencedAssemblies')
$end=$library.IndexOf('$root=Split-Path')
Invoke-Expression $library.Substring($start,($end-$start))
$images=@{};$tops=@{};$height=0;$width=0
foreach($name in 'locomotion','actions','combat','air') {
 $b=[Drawing.Bitmap]::FromFile("$dir/shadow_$name.png");$images[$name]=$b;$tops[$name]=$height
 $height+=$b.Height;$width=[Math]::Max($width,$b.Width)
}
$combined=New-Object Drawing.Bitmap($width,$height,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g=[Drawing.Graphics]::FromImage($combined)
$crops=@{}
foreach($name in 'locomotion','actions','combat','air') {
 $b=$images[$name];$g.DrawImageUnscaled($b,0,$tops[$name])
 $rows=if($name -eq 'locomotion'){@(0,.50,1)}elseif($name -eq 'actions'){@(0,.37,.715,1)}elseif($name -eq 'combat'){@(0,.355,.70,1)}else{@(0,.365,.705,1)}
 $list=@()
 for($i=0;$i -lt (($rows.Count-1)*4);$i++) {
  $col=$i%4;$row=[int][Math]::Floor($i/4)
  $x=[int]($col*$b.Width/4);$right=[int](($col+1)*$b.Width/4)
  $y=[int]($rows[$row]*$b.Height);$bottom=[int]($rows[$row+1]*$b.Height)
  $f=[ShadowBounds]::Find($b,$x,$y,($right-$x),($bottom-$y))
  if($name -eq 'actions') {
   # No detached effects in movement poses: exclude fragments of adjacent rows.
   $body=[FrameBounds]::Find($b,$x,($b.Height-$bottom),($right-$x),($bottom-$y))
   $f=@($body[0],($b.Height-$body[1]-$body[3]),$body[2],$body[3])
  }
  $list+=,@($f[0],($height-$tops[$name]-$f[1]-$f[3]),$f[2],$f[3])
 }
 $crops[$name]=$list
}
$g.Dispose();$combined.Save("$dir/shadow.png");$combined.Dispose()
foreach($b in $images.Values){$b.Dispose()}
$frames=[ordered]@{}
function Add-Pose($key,$sheet,$index,$reference) {
 $f=$crops[$sheet][$index];$scale=128.0/$reference
 $w=$f[2]*$scale;$h=$f[3]*$scale
 $frames[$key]=@{source=$f;bounds=@((256-$w/2),128,$w,$h)}
}
$walkReference=$crops.locomotion[0][3]
Add-Pose 'idle.0' 'locomotion' 0 $walkReference
for($i=0;$i -lt 6;$i++){Add-Pose "walk.$i" 'locomotion' ($i+1) $walkReference}
$actionReference=$crops.actions[1][3]
for($i=0;$i -lt 12;$i++) {
 $sourceIndex=if($i -eq 6){2}else{$i}
 Add-Pose "actions.$i" 'actions' $sourceIndex $actionReference
}
# Effects may extend above the head; keep one body reference for the entire attack.
$combatReference=$crops.combat[0][3]
for($i=0;$i -lt 12;$i++){Add-Pose "combat.$i" 'combat' $i $combatReference}
for($i=0;$i -lt 3;$i++){Add-Pose "air_combat.$i" 'air' $i $combatReference}
$recipe=Get-Content "$dir/recipe.json" -Raw|ConvertFrom-Json
$recipe|Add-Member -NotePropertyName shadow -NotePropertyValue $frames -Force
$recipe|ConvertTo-Json -Depth 8|Set-Content -Encoding utf8 "$dir/recipe.json"
