$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
public static class AtlasValidation {
 public static void Check(string path, int height) {
  using(var image=new Bitmap(path)) {
   if(image.Width!=4096 || image.Height!=height) throw new Exception("Invalid atlas size: "+path);
   var data=image.LockBits(new Rectangle(0,0,image.Width,image.Height),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
   try {
    byte[] pixels=new byte[data.Stride*image.Height];Marshal.Copy(data.Scan0,pixels,0,pixels.Length);
    for(int y=0;y<image.Height;y++) for(int x=0;x<image.Width;x++) {
     int cx=x%512,cy=y%512;
     if((cx<32||cy<32||cx>=480||cy>=480) && pixels[y*data.Stride+x*4+3]!=0)
      throw new Exception("Nontransparent cell gutter at "+x+","+y+" in "+path);
    }
   } finally {image.UnlockBits(data);}
  }
 }
}
'@
$manifest=Get-Content "$PSScriptRoot/../atlas_manifest.json" -Raw|ConvertFrom-Json
foreach($name in $manifest.psobject.Properties.Name) {
 [AtlasValidation]::Check("$PSScriptRoot/../${name}_atlas.png",$manifest.$name.height)
 Write-Output "$name : size and transparent cell gutters verified"
}
