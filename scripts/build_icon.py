"""Generate the Windows application icon using Pillow (build-time only)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)
SIZE = 512

image = Image.new("RGBA", (SIZE, SIZE), (5, 11, 24, 255))
pixels = image.load()
for y in range(SIZE):
    for x in range(SIZE):
        glow = max(0.0, 1.0 - (((x - 255) / 390) ** 2 + ((y - 230) / 390) ** 2) ** 0.5)
        pixels[x, y] = (
            int(5 + 7 * glow),
            int(12 + 20 * glow),
            int(28 + 38 * glow),
            255,
        )

mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(mask).rounded_rectangle((12, 12, 500, 500), radius=108, fill=255)
image.putalpha(mask)

glow_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
gd = ImageDraw.Draw(glow_layer)
gd.ellipse((95, 110, 420, 420), fill=(0, 210, 220, 72))
glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(54))
image = Image.alpha_composite(image, glow_layer)

draw = ImageDraw.Draw(image)
# Gold halo
draw.arc((88, 72, 424, 414), start=202, end=338, fill=(255, 211, 126, 255), width=8)
# Cyan waveform behind the note
bar_x = list(range(116, 397, 18))
heights = [34, 62, 94, 126, 82, 148, 190, 136, 224, 164, 122, 196, 142, 96, 68, 42]
for x, h in zip(bar_x, heights):
    draw.rounded_rectangle((x, 255 - h // 2, x + 7, 255 + h // 2), radius=4,
                           fill=(28, 203, 224, 235))
# Piano keys
draw.rounded_rectangle((84, 292, 428, 442), radius=34, fill=(17, 34, 56, 255),
                       outline=(44, 211, 218, 255), width=7)
key_w = 48
for i in range(7):
    x0 = 94 + i * 47
    draw.rounded_rectangle((x0, 305, x0 + key_w, 428), radius=8,
                           fill=(246, 241, 224, 255), outline=(190, 205, 210, 255), width=2)
for i in (0, 1, 3, 4, 5):
    x0 = 128 + i * 47
    draw.rounded_rectangle((x0, 305, x0 + 27, 378), radius=5,
                           fill=(8, 17, 31, 255), outline=(55, 88, 112, 255), width=2)
# Central golden musical note
draw.ellipse((190, 248, 270, 314), fill=(255, 213, 137, 255),
             outline=(255, 241, 197, 255), width=5)
draw.rounded_rectangle((256, 108, 272, 278), radius=8, fill=(255, 222, 157, 255))
draw.arc((254, 91, 333, 192), start=270, end=90, fill=(255, 222, 157, 255), width=18)
# Small star
draw.polygon([(124, 115), (132, 139), (156, 147), (132, 155),
              (124, 179), (116, 155), (92, 147), (116, 139)],
             fill=(255, 221, 151, 255))

# Export both the multi-size Windows icon and a preview PNG.
image.convert("RGB").save(ASSETS / "gcl_icon.png", optimize=True)
image.save(ASSETS / "gcl_icon.ico", format="ICO",
           sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                  (128, 128), (256, 256)])
print(f"Created {ASSETS / 'gcl_icon.ico'}")
