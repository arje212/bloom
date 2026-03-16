"""
Generate all required BloomAR PWA icons.
Run this once: python generate_icons.py
Place in your project root (next to manage.py).
"""

from PIL import Image, ImageDraw, ImageFont
import os

SIZES = [72, 96, 128, 144, 152, 192, 384, 512]
OUT_DIR = os.path.join('static', 'icons')
os.makedirs(OUT_DIR, exist_ok=True)

BG_COLOR   = (13,  4,   7)    # #0d0407 — same as BloomAR dark bg
PINK_COLOR = (255, 92, 138)   # #FF5C8A

def make_icon(size):
    img  = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded square background
    r = size // 5
    draw.rounded_rectangle([0, 0, size-1, size-1], radius=r, fill=BG_COLOR)

    # Pink circle accent
    pad = size // 8
    draw.ellipse([pad, pad, size-pad, size-pad],
                 outline=PINK_COLOR, width=max(2, size//32))

    # Flower emoji in center using PIL text
    emoji = '💐'
    font_size = int(size * 0.48)

    try:
        # Try to load a font that supports emoji
        font = ImageFont.truetype(
            '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', font_size)
    except Exception:
        try:
            font = ImageFont.truetype(
                '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', font_size)
        except Exception:
            font = ImageFont.load_default()

    try:
        bbox = draw.textbbox((0, 0), emoji, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
    except Exception:
        tw = th = font_size

    x = (size - tw) // 2
    y = (size - th) // 2

    try:
        draw.text((x, y), emoji, font=font, embedded_color=True)
    except Exception:
        # Fallback: draw a simple flower shape
        cx, cy = size // 2, size // 2
        pr = size // 5
        # 5 petals
        import math
        for i in range(5):
            angle = math.radians(i * 72 - 90)
            px = cx + int(pr * math.cos(angle))
            py = cy + int(pr * math.sin(angle))
            draw.ellipse([px-pr//2, py-pr//2, px+pr//2, py+pr//2],
                         fill=PINK_COLOR)
        # Center
        draw.ellipse([cx-pr//3, cy-pr//3, cx+pr//3, cy+pr//3],
                     fill=(255, 220, 100))

    path = os.path.join(OUT_DIR, f'icon-{size}.png')
    img.save(path, 'PNG')
    print(f'  ✅ {path}')

print('Generating BloomAR PWA icons...')
for s in SIZES:
    make_icon(s)

# Also create a placeholder screenshot (users can replace with real one)
ss = Image.new('RGB', (390, 844), BG_COLOR)
draw = ImageDraw.Draw(ss)
draw.text((195, 420), '💐 BloomAR', fill=PINK_COLOR, anchor='mm')
ss.save(os.path.join(OUT_DIR, 'screenshot-mobile.png'))
print(f'  ✅ static/icons/screenshot-mobile.png (placeholder — replace with real screenshot)')
print('\nDone! All icons saved to static/icons/')
