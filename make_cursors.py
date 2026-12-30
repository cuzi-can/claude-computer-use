"""Draws arrow.png and hand.png, the cursors with the orange glow, and writes spots.json (where their tips are)."""
import os, json
from PIL import Image, ImageChops, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); PAD, BIG, spots = 20, 8, {}
def arrow(d, grow, color):
    p = [(3, 2), (3, 24), (8.5, 19), (12.5, 28), (16.5, 26.2), (12.6, 17.5), (20, 17.5)]; p = [(x * BIG, y * BIG) for x, y in p]
    d.polygon(p, fill=color); d.line(p + p[:2], fill=color, width=int(grow * BIG), joint='curve')
def hand(d, grow, color):
    g = grow / 2
    for x0, y0, x1, y1, r in ((9, 2, 13, 20, 2), (13, 10, 17, 20, 2), (17, 11, 21, 20, 2), (21, 12.5, 25, 21, 2), (9, 15, 25, 28, 5), (4, 14, 8.5, 22, 2.2), (6, 17, 14, 25, 3.5)): d.rounded_rectangle([(x0 - g) * BIG, (y0 - g) * BIG, (x1 + g) * BIG, (y1 + g) * BIG], (r + g) * BIG, fill=color)
for name, draw, tip in (('arrow', arrow, (3, 2)), ('hand', hand, (11, 2))):
    im = Image.new('RGBA', (32 * BIG, 32 * BIG)); d = ImageDraw.Draw(im); draw(d, 2.6, 'white'); draw(d, .1, (20, 20, 26, 255)); im = im.resize((32, 32), Image.LANCZOS)
    big = Image.new('RGBA', (32 + 2 * PAD, 32 + 2 * PAD)); big.alpha_composite(im, (PAD, PAD)); fat = big.getchannel('A').filter(ImageFilter.MaxFilter(5)); near = fat.filter(ImageFilter.GaussianBlur(2.2)); far = fat.filter(ImageFilter.GaussianBlur(7)).point(lambda v: min(255, int(v * 1.5)))
    glow = Image.new('RGBA', big.size, (255, 122, 24, 0)); glow.putalpha(ImageChops.lighter(near.point(lambda v: int(v * .92)), far)); glow.alpha_composite(big); glow.save(f'{HERE}/{name}.png'); spots[name] = (tip[0] + PAD, tip[1] + PAD)
json.dump(spots, open(f'{HERE}/spots.json', 'w')); print(spots)
