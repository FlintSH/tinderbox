#!/usr/bin/env python3
"""sheet.py <out.png> <columns> <label>=<picture> ...   puts pictures on contact sheets with a label over each, and prints the files.

A sheet is never larger than about 1950 x 2000 px. Most models and chats scale down what is larger, and then nobody can judge small type.
What doesn't fit goes on <out>-2.png, <out>-3.png and so on.
"""
import glob
import os
import sys

from PIL import Image, ImageDraw, ImageFont

out, cols, items = sys.argv[1], int(sys.argv[2]), [a.split("=", 1) for a in sys.argv[3:]]
first = Image.open(items[0][1])
w = min(first.width, (1950 - 6) // cols - 6)
h = round(first.height * w / first.width)
page = cols * max(1, (2000 - 6) // (h + 30))
base = out.removesuffix(".png")
for old in glob.glob(f"{glob.escape(base)}-[0-9]*.png"):
    if old[len(base) + 1 : -4].isdigit():
        os.remove(old)
font = ImageFont.load_default(18)
for n in range(0, len(items), page):
    part = items[n : n + page]
    sheet = Image.new("RGB", (min(cols, len(part)) * (w + 6) + 6, -(-len(part) // cols) * (h + 30) + 6), (32, 34, 40))
    draw = ImageDraw.Draw(sheet)
    for i, (label, path) in enumerate(part):
        im = Image.open(path).convert("RGB")
        x, y = 6 + i % cols * (w + 6), 6 + i // cols * (h + 30)
        sheet.paste(im.resize((w, h), Image.LANCZOS) if im.width != w else im, (x, y + 24))
        draw.text((x + 2, y + 1), label, fill=(230, 230, 230), font=font)
    name = f"{base}.png" if n == 0 else f"{base}-{n // page + 1}.png"
    sheet.save(name)
    print(name)
