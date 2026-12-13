"""Generate desktop/dss.ico (run once; the .ico is committed)."""
import os
from PIL import Image, ImageDraw, ImageFont

S = 256
img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((8, 8, S - 8, S - 8), radius=48, fill=(27, 122, 74))
# simple bin outline
d.rectangle((78, 70, 178, 86), fill=(255, 255, 255))
d.rectangle((112, 56, 144, 70), fill=(255, 255, 255))
d.polygon([(86, 94), (170, 94), (160, 196), (96, 196)], fill=(255, 255, 255))
for x in (110, 128, 146):
    d.line((x, 108, x - (x - 128) * 0.15, 182), fill=(27, 122, 74), width=8)
try:
    font = ImageFont.truetype('arialbd.ttf', 34)
except OSError:
    font = ImageFont.load_default()
d.text((S // 2, 222), 'DSS', font=font, fill=(255, 255, 255), anchor='mm')
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dss.ico')
img.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.save(out.replace('.ico', '.png'))
print('wrote', out)
