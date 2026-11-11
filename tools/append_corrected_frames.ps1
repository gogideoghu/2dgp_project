Add-Type -AssemblyName System.Drawing
if ((Get-Content "$PSScriptRoot/../atlas_manifest.json" -Raw | ConvertFrom-Json).dummy.version -eq 2) {
 throw 'Uniform atlas: edit tools/atlas_sources/recipe.json and run build_uniform_atlases.ps1 instead.'
}
$root=Split-Path -Parent $PSScriptRoot
$m=Get-Content "$root/atlas_manifest.json" -Raw | ConvertFrom-Json
foreach($name in 'shock','chain') {
 $file=if($name -eq 'shock'){'shock_corrected.png'}else{'chain_air_corrected.png'}
 $source=[Drawing.Bitmap]::FromFile("$root/$file")
 $old=[Drawing.Bitmap]::FromFile("$root/${name}_atlas.png")
 $scale=if($name -eq 'chain'){0.5}else{1.0}
 $extra=[int]($source.Height*$scale)+128
 $height=$old.Height+$extra
 $out=New-Object Drawing.Bitmap(4096,$height,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
 $g=[Drawing.Graphics]::FromImage($out)
 $g.DrawImageUnscaled($old,0,0)
 foreach($p in $m.$name.frames.psobject.Properties){$p.Value[1]+=$extra}
 $g.DrawImage($source,64,($old.Height+64),[int]($source.Width*$scale),[int]($source.Height*$scale))
 if($name -eq 'shock') {
  # Tight silhouette bounds; each attack keeps the complete forward spear.
  $rects=@(@('actions.4',190,45,330,465),@('combat.0',835,100,610,420),@('combat.1',45,610,665,398),@('combat.2',790,610,740,398))
 } else {
  $rects=@()
  for($i=0;$i -lt 6;$i++) {$cx=($i%3)*512; $cy=[int][math]::Floor($i/3)*512; $rects+= ,@("air_combat.$i",$cx,$cy,512,512)}
 }
 foreach($r in $rects){$x=64+[int]($r[1]*$scale);$y=$extra-64-[int](($r[2]+$r[4])*$scale);$m.$name.frames.($r[0])=@($x,$y,[int]($r[3]*$scale),[int]($r[4]*$scale))}
 $g.Dispose();$old.Dispose();$source.Dispose()
 $out.Save("$root/${name}_atlas.png",[Drawing.Imaging.ImageFormat]::Png);$out.Dispose()
 $m.$name.height=$height
}
$m|ConvertTo-Json -Depth 7|Set-Content -Encoding utf8 "$root/atlas_manifest.json"
