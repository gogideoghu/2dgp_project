$ErrorActionPreference = 'Stop'
if ((Get-Content "$PSScriptRoot/../atlas_manifest.json" -Raw | ConvertFrom-Json).dummy.version -eq 2) {
 throw 'Uniform atlas: edit tools/atlas_sources/recipe.json and run build_uniform_atlases.ps1 instead.'
}
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Drawing;
public static class FrameBounds {
 public static int[] Find(Bitmap image, int x, int y, int w, int h) {
  int top=image.Height-y-h;
  bool[] seen=new bool[w*h];
  int best=0; int[] result=new int[]{x,y,w,h};
  for(int start=0;start<w*h;start++) {
   if(seen[start]) continue;
   seen[start]=true;
   if(image.GetPixel(x+start%w,top+start/w).A<40) continue;
   var queue=new Queue<int>(); queue.Enqueue(start);
   int count=0,l=w,r=0,t=h,b=0;
   while(queue.Count>0) {
    int i=queue.Dequeue(),px=i%w,py=i/w; count++;
    l=Math.Min(l,px);r=Math.Max(r,px);t=Math.Min(t,py);b=Math.Max(b,py);
    for(int dy=-1;dy<=1;dy++) for(int dx=-1;dx<=1;dx++) {
     int nx=px+dx,ny=py+dy;
     if(nx<0||ny<0||nx>=w||ny>=h) continue;
     int n=ny*w+nx;if(seen[n])continue;seen[n]=true;
     if(image.GetPixel(x+nx,top+ny).A>=40)queue.Enqueue(n);
    }
   }
   if(count>best) {best=count;result=new int[]{x+l,image.Height-(top+b+1),r-l+1,b-t+1};}
  }
  return result;
 }
}
'@
$root=Split-Path -Parent $PSScriptRoot
$manifest=Get-Content (Join-Path $root 'atlas_manifest.json') -Raw | ConvertFrom-Json
foreach($name in 'dummy','chain','tail','gauntlet','shock') {
 $bitmap=[Drawing.Bitmap]::FromFile((Join-Path $root "${name}_atlas.png"))
 $changed=0
 foreach($entry in $manifest.$name.frames.psobject.Properties) {
  $f=$entry.Value
  if($name -in @('dummy','tail')) {continue}
  if($name -eq 'chain' -and $entry.Name -notin @('air_combat.3','air_combat.4','air_combat.5')) {continue}
  # Keep detached particles and skill effects. These need explicit art review.
  if($entry.Name -like 'hook.*' -or $entry.Name -like 'skill.*') {continue}
  $bounds=[FrameBounds]::Find($bitmap,$f[0],$f[1],$f[2],$f[3])
  if(($bounds -join ',') -ne ($f -join ',')) {$changed++}
  $entry.Value=@($bounds)
 }
 $bitmap.Dispose()
 Write-Output "$name : $changed crop bounds tightened"
}
$manifest | ConvertTo-Json -Depth 7 | Set-Content -Encoding utf8 (Join-Path $root 'atlas_manifest.json')
