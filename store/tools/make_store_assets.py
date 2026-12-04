# Draws all the Foldy pictures the Microsoft Store package needs (tiles, taskbar icons, store logo),
# crisp at every size. Usage: python make_store_assets.py <Assets folder>     (needs Pillow)
import sys, os
from PIL import Image, ImageDraw
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)                     # foldy_anims.py (Foldy's drawing) sits next to this file
import foldy_anims as FA

FA.OX, FA.OY = 9, 9
BOX = (6, 5, 26, 27)                         # the part of the 32 x 32 grid that Foldy really uses (20 x 22)

def foldy_image(scale):
    im = Image.new("RGBA", (32 * scale, 32 * scale), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for x, y, w, h, c in FA.foldy():
        d.rectangle([x * scale, y * scale, (x + w) * scale - 1, (y + h) * scale - 1], fill=c)
    return im.crop(tuple(v * scale for v in BOX))

def square(size, fill=0.9):
    """Foldy centred on a transparent square. Whole-number pixel sizes when possible, so the edges stay sharp."""
    target = size * fill / 22
    if target >= 2:
        art = foldy_image(int(target))
    else:
        big = foldy_image(16); h = max(1, round(size * fill)); w = max(1, round(h * 20 / 22))
        art = big.resize((w, h), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(art, ((size - art.width) // 2, (size - art.height) // 2), art)
    return canvas

def wide(w, h):
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0)); art = square(h)
    canvas.paste(art, ((w - h) // 2, 0), art); return canvas

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for f in os.listdir(out):
    os.remove(os.path.join(out, f))                       # start clean (this folder only holds made pictures)
def save(im, name): im.save(os.path.join(out, name))
for sc in (100, 200, 400):
    k = sc / 100
    save(square(int(44 * k)), f"Square44x44Logo.scale-{sc}.png")
    save(square(int(150 * k), 0.7), f"Square150x150Logo.scale-{sc}.png")
    save(square(int(71 * k), 0.8), f"SmallTile.scale-{sc}.png")
    save(wide(int(310 * k), int(150 * k)), f"Wide310x150Logo.scale-{sc}.png")
    save(square(int(50 * k)), f"StoreLogo.scale-{sc}.png")
for ts in (16, 24, 32, 48, 256):                          # taskbar and Start menu sizes, without a coloured plate
    save(square(ts), f"Square44x44Logo.targetsize-{ts}.png")
    save(square(ts), f"Square44x44Logo.targetsize-{ts}_altform-unplated.png")
    save(square(ts), f"Square44x44Logo.targetsize-{ts}_altform-lightunplated.png")
print("assets ok:", len(os.listdir(out)))
