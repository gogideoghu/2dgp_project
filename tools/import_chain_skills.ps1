# Run with Windows PowerShell. Import only the CHAIN sheet and manifest entries.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=Split-Path -Parent $PSScriptRoot
Add-Type -ReferencedAssemblies System.Drawing @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
public class ChainPixels {
 static double Luma(Color c) { return (54*c.R+183*c.G+19*c.B)/256.0; }
 static int ClampChannel(double v) { return (int)Math.Round(Math.Max(0,Math.Min(255,v))); }
 // Apply local contrast once at import. Average only equally covered neighbours
 // so a bright background cannot become a rim on the dark armour.
 public static void Sharpen(Bitmap sheet) {
  using(var original=(Bitmap)sheet.Clone()) {
   int[] kernel={1,4,6,4,1};
   for(int y=2;y<sheet.Height-2;y++) for(int x=2;x<sheet.Width-2;x++) {
    var c=original.GetPixel(x,y);
    if(c.A<128) continue;
    double sum=0, weights=0;
    for(int j=-2;j<=2;j++) for(int i=-2;i<=2;i++) {
     var n=original.GetPixel(x+i,y+j);
     double wt=kernel[i+2]*kernel[j+2]*Math.Max(0,1-Math.Abs(n.A-c.A)/64.0);
     sum+=wt*Luma(n); weights+=wt;
    }
    double detail=Luma(c)-sum/weights;
    double gain=Math.Min(1.0,Math.Abs(detail)/3.0)*c.A/255.0;
    double d=Math.Max(-22,Math.Min(30,1.55*detail))*gain;
    sheet.SetPixel(x,y,Color.FromArgb(c.A,ClampChannel(c.R+d),ClampChannel(c.G+d),ClampChannel(c.B+d)));
   }
  }
 }
 // The character sheet was flattened onto white. Recover coverage only
 // in the light field connected to the background; keep interior armour intact.
 public static Bitmap Character(Bitmap src) {
  int w=src.Width,h=src.Height;
  var field=new bool[w*h];
  var queue=new System.Collections.Generic.Queue<int>();
  for(int y=0;y<h;y++) for(int x=0;x<w;x++)
   if(x==0 || y==0 || x==w-1 || y==h-1 || src.GetPixel(x,y).B>=246) queue.Enqueue(y*w+x);
  while(queue.Count>0) {
   int i=queue.Dequeue(); if(field[i]) continue;
   int x=i%w,y=i/w; var c=src.GetPixel(x,y);
   if(Math.Max(c.R,Math.Max(c.G,c.B))<110) continue;
   field[i]=true;
   if(x>0) queue.Enqueue(i-1); if(x+1<w) queue.Enqueue(i+1);
   if(y>0) queue.Enqueue(i-w); if(y+1<h) queue.Enqueue(i+w);
  }
  var dst=new Bitmap(w,h,PixelFormat.Format32bppArgb);
  for(int y=0;y<h;y++) for(int x=0;x<w;x++) {
   var c=src.GetPixel(x,y);
   int min=Math.Min(c.R,Math.Min(c.G,c.B));
   if(min>=246) continue;
   if(!field[y*w+x]) {dst.SetPixel(x,y,c);continue;}
   // Model an edge pixel as foreground * coverage + white * (1-coverage).
   // Gold trails retain their warm colour as the white contribution fades.
   int warmth=Math.Max(0,c.R-c.B);
   int alpha=Math.Min(255,(255-min)*255/215 + warmth/2);
   dst.SetPixel(x,y,Color.FromArgb(alpha,Math.Max(0,255-(255-c.R)*255/alpha),
    Math.Max(0,255-(255-c.G)*255/alpha),Math.Max(0,255-(255-c.B)*255/alpha)));
  }
  return dst;
 }
 public static Bitmap Clean(Bitmap src, Rectangle rect) {
  var dst=new Bitmap(rect.Width,rect.Height,PixelFormat.Format32bppArgb);
  for(int y=0;y<dst.Height;y++) for(int x=0;x<dst.Width;x++) {
   var c=src.GetPixel(rect.X+x,rect.Y+y);
   int m=Math.Min(c.R,Math.Min(c.G,c.B));
   int alpha=Math.Min(c.A,Math.Min(255,Math.Max(0,(248-m)*8)));
   if(alpha>0) dst.SetPixel(x,y,Color.FromArgb(alpha,
      Math.Max(0,255-(255-c.R)*255/alpha),Math.Max(0,255-(255-c.G)*255/alpha),
      Math.Max(0,255-(255-c.B)*255/alpha)));
  }
  return dst;
 }
}
'@
$src=[Drawing.Bitmap]::FromFile("$root/assets/chain_skills.png")
$clean=[ChainPixels]::Character($src)
# Isolate the trailing flame above the stomp's left shoulder.
for($y=315;$y -lt 341;$y++){for($x=409;$x -lt 454;$x++){
 if($x -lt 454-($y-315)*0.7){$clean.SetPixel($x,$y,[Drawing.Color]::Transparent)}
}}
[ChainPixels]::Sharpen($clean)
$clean.Save("$PSScriptRoot/atlas_sources/chain_skills.png")
$src.Dispose();$clean.Dispose()
$wall=[Drawing.Bitmap]::FromFile("$root/assets/chain_wall.png")
$rock=[ChainPixels]::Clean($wall,[Drawing.Rectangle]::new(116,42,522,674))
$rock.Save("$root/assets/chain_monolith.png")
$rock.Dispose();$wall.Dispose()
$path="$PSScriptRoot/atlas_sources/recipe.json"
$recipe=Get-Content $path -Raw|ConvertFrom-Json
# name, top-left crop, body centre X and feet Y in the artist's sheet
$poses=@(
 @('chain_dash.0',20,3,143,149,86,150),@('chain_dash.1',204,3,140,149,277,149),
 @('chain_dash.2',386,2,193,149,465,148),@('chain_dash.3',589,3,168,149,646,150),
 @('chain_rise.0',23,175,146,123,85,294),@('chain_rise.1',196,152,164,152,279,294),
 @('chain_rise.2',400,152,129,151,473,294),@('chain_rise.3',600,152,134,150,669,299),
 @('chain_wall.0',40,303,98,125,85,427),@('chain_wall.1',222,304,116,124,278,426),
 @('chain_wall.2',377,315,198,113,476,425))
foreach($f in $poses){
 # Standing helmet-to-sole span on the input is 134px. Apply a single
 # body scale about the feet, including crouches and extended weapon trails.
 $scale=128.0/134
 $value=@{source_file='chain_skills.png';source=@($f[1],(428-$f[2]-$f[4]),$f[3],$f[4]);bounds=@((256+($f[1]-$f[5])*$scale),(128+($f[6]-$f[2]-$f[4])*$scale),($f[3]*$scale),($f[4]*$scale))}
 $recipe.chain|Add-Member -Force NoteProperty ("skill."+$f[0]) $value
}
$recipe|ConvertTo-Json -Depth 8|Set-Content -Encoding utf8 $path
& "$PSScriptRoot/build_uniform_atlases.ps1" -Only chain
