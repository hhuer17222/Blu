#!/usr/bin/env python3
"""Turn an AI-generated illustration into 7SU-R style pixel art.

Steps: remove the flat background (flood fill from the corners), crop, scale
down to the target size, reduce colours, darken edges into black ink
outlines, and put the game's colour key (#0189FF) behind the figure.

Usage:
  python3 tools/ai_to_sprite.py IN.jpg OUT.png --crop X0 Y0 X1 Y1 --size W H
                                [--colors 24] [--canvas W H --at X Y] [--bg-tol 40]
"""
import argparse
from collections import deque

from PIL import Image, ImageFilter

KEY = (1, 137, 255)


def remove_background(img, tol):
    """Flood fill from the borders over colours close to each border seed."""
    img = img.convert("RGB")
    w, h = img.size
    px = img.load()
    mask = Image.new("L", img.size, 0)
    m = mask.load()
    seeds = [(x, 0) for x in range(0, w, 4)] + [(x, h - 1) for x in range(0, w, 4)] + \
            [(0, y) for y in range(0, h, 4)] + [(w - 1, y) for y in range(0, h, 4)]
    q = deque()
    for s in seeds:
        q.append((s, px[s]))
    while q:
        (x, y), ref = q.popleft()
        if m[x, y]:
            continue
        c = px[x, y]
        if sum(abs(a - b) for a, b in zip(c, ref)) > tol:
            continue
        m[x, y] = 255
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not m[nx, ny]:
                q.append(((nx, ny), c))
    return img, mask


def stylise(img, mask, size, colors):
    small = img.resize(size, Image.LANCZOS)
    alpha = mask.resize(size, Image.BILINEAR).point(lambda v: 255 if v > 110 else 0)
    # cel look: fewer colours, a bit more contrast/saturation
    q = small.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    px, a = q.load(), alpha.load()
    w, h = size
    out = Image.new("RGB", size, KEY)
    o = out.load()
    lum = lambda c: 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    for y in range(h):
        for x in range(w):
            if a[x, y]:                       # background
                continue
            c = px[x, y]
            edge = False
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if not (0 <= nx < w and 0 <= ny < h) or a[nx, ny]:
                    edge = True
                    break
                if abs(lum(px[nx, ny]) - lum(c)) > 70 and lum(c) < lum(px[nx, ny]):
                    edge = True
                    break
            o[x, y] = (8, 6, 10) if edge else c
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("--crop", nargs=4, type=int)
    ap.add_argument("--size", nargs=2, type=int, required=True)
    ap.add_argument("--colors", type=int, default=24)
    ap.add_argument("--bg-tol", type=int, default=40)
    ap.add_argument("--canvas", nargs=2, type=int)
    ap.add_argument("--at", nargs=2, type=int, default=(0, 0))
    a = ap.parse_args()
    img, mask = remove_background(Image.open(a.inp), a.bg_tol)
    if a.crop:
        img, mask = img.crop(a.crop), mask.crop(a.crop)
    out = stylise(img, mask, tuple(a.size), a.colors)
    if a.canvas:
        canvas = Image.new("RGB", tuple(a.canvas), KEY)
        canvas.paste(out, tuple(a.at))
        out = canvas
    out.save(a.out)


if __name__ == "__main__":
    main()
