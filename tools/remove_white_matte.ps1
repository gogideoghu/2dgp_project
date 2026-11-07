Add-Type -AssemblyName System.Drawing

$root = Split-Path -Parent $PSScriptRoot

# Source art was composited on white before its background became transparent.
# Undo that white matte on only partially transparent edge pixels while keeping
# the alpha channel and all atlas coordinates unchanged.
Add-Type -ReferencedAssemblies System.Drawing @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

public static class WhiteMatteCleaner {
    public static void Clean(string path) {
        string temporary = path + ".matte.png";
        using (var original = new Bitmap(path))
        using (var bitmap = new Bitmap(original.Width, original.Height, PixelFormat.Format32bppArgb)) {
            using (var graphics = Graphics.FromImage(bitmap)) graphics.DrawImageUnscaled(original, 0, 0);
            var rect = new Rectangle(0, 0, bitmap.Width, bitmap.Height);
            var data = bitmap.LockBits(rect, ImageLockMode.ReadWrite, PixelFormat.Format32bppArgb);
            try {
                int bytes = Math.Abs(data.Stride) * bitmap.Height;
                var pixels = new byte[bytes];
                Marshal.Copy(data.Scan0, pixels, 0, bytes);
                for (int y = 0; y < bitmap.Height; y++) {
                    int row = y * data.Stride;
                    for (int x = 0; x < bitmap.Width; x++) {
                        int i = row + x * 4;
                        int alpha = pixels[i + 3];
                        if (alpha == 0 || alpha == 255) continue;
                        // B,G,R are premultiplied against a white background.
                        for (int channel = 0; channel < 3; channel++) {
                            int value = (pixels[i + channel] * 255 - (255 - alpha) * 255) / alpha;
                            pixels[i + channel] = (byte)Math.Max(0, Math.Min(255, value));
                        }
                    }
                }
                // Some generated sheets retained a one-pixel opaque white rim
                // instead of a semi-transparent matte. Feather only neutral,
                // near-white pixels touching transparent atlas space; interior
                // metallic highlights remain untouched.
                for (int y = 1; y < bitmap.Height - 1; y++) {
                    int row = y * data.Stride;
                    for (int x = 1; x < bitmap.Width - 1; x++) {
                        int i = row + x * 4;
                        int alpha = pixels[i + 3];
                        int minimum = Math.Min(pixels[i], Math.Min(pixels[i + 1], pixels[i + 2]));
                        int maximum = Math.Max(pixels[i], Math.Max(pixels[i + 1], pixels[i + 2]));
                        if (alpha != 255 || minimum < 235 || maximum - minimum > 20) continue;
                        bool touchesTransparent = false;
                        for (int dy = -1; dy <= 1 && !touchesTransparent; dy++)
                            for (int dx = -1; dx <= 1; dx++)
                                if (pixels[(y + dy) * data.Stride + (x + dx) * 4 + 3] == 0) {
                                    touchesTransparent = true;
                                    break;
                                }
                        if (touchesTransparent)
                            pixels[i + 3] = (byte)Math.Max(0, Math.Min(255, (255 - minimum) * 4));
                    }
                }
                Marshal.Copy(pixels, 0, data.Scan0, bytes);
            } finally { bitmap.UnlockBits(data); }
            bitmap.Save(temporary, ImageFormat.Png);
        }
        System.IO.File.Copy(temporary, path, true);
        System.IO.File.Delete(temporary);
    }
}
'@

foreach ($name in 'gauntlet_atlas.png', 'shock_atlas.png') {
    [WhiteMatteCleaner]::Clean((Join-Path $root $name))
}
