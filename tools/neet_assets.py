#!/usr/bin/env python3
"""Provisional art for the NEET girl appearance (option 5).

Everything is derived from the game's own "Short" girl (appearance 3) so the
style matches: the headband becomes messy hair, skin gets paler, eyes get dark
circles and the green/white school uniform turns into a frumpy grey hoodie.
Replace these files with final art later (same names and layouts).

Outputs (inside GAME_DIR):
  CharSet/neet.png, CharSet/neet2.png   map sprites (see SPRITES for slots)
  FaceSet/neet-face.png                 from sprites/neet_ref (the user's art):
                                        0 normal, 1 shaded, 2 blush, 3 teary,
                                        4 panic, 5 creepy grin, 6 grin + blush,
                                        7 drooling
  Picture/lady-5.png                    full body for the appearance screen
  Picture/shasin-neetshoujo.png         group photo with the Crusaders

Usage: python3 tools/neet_assets.py GAME_DIR
"""
import colorsys
import os
import sys

from PIL import Image

KEY = (1, 137, 255)

# (source sheet, slot) of the Short girl -> (NEET sheet, slot)
SPRITES = {
    ("jojo9", 2): ("neet", 0),             # everyday
    ("shujinko5", 5): ("neet", 1),
    ("shujinko4", 5): ("neet", 2),
    ("jojo-bani", 5): ("neet", 3),
    ("bathing", 5): ("neet", 4),
    ("wasou", 5): ("neet", 5),
    ("jojo-mirai", 6): ("neet", 6),        # epilogue (adult)
    ("syujinko-neardeath", 5): ("neet", 7),
    ("shujinko-hidame", 5): ("neet2", 0),
    ("Ruber Soul Protag", 5): ("neet2", 1),
    ("Ruber Soul Protag", 6): ("neet2", 2),
    ("jojo-kids", 6): ("neet2", 3),
}
# picture -> (output, [(box, headband rule), ...]); boxes limit edits to the girl
PICTURES = {
    "lady-3": ("lady-5", [(None, False), ((90, 18, 152, 40), True)]),
    "shasin-kogarashoujo": ("shasin-neetshoujo", [((40, 92, 96, 226), False), ((52, 92, 90, 108), True)]),
}

PALE = 0.55          # how much skin moves towards a paler tone


def is_key(c, key):
    return c == key or c == KEY or c == (0, 136, 255)


def hsv(c):
    return colorsys.rgb_to_hsv(*(v / 255 for v in c))


def to_rgb(h, s, v):
    return tuple(int(round(x * 255)) for x in colorsys.hsv_to_rgb(h, s, v))


def neetify_colour(c, headband=True):
    """Clothes -> grey hoodie, headband -> hair (optional), skin -> paler."""
    h, s, v = hsv(c)
    hd = h * 360
    # green uniform parts (skirt, collar, scarf) -> grey-violet hoodie
    if 70 <= hd <= 170 and s > 0.18 and v > 0.12:
        return to_rgb(0.72, 0.08, min(1, v * 0.95 + 0.08))
    # yellow/orange headband & accessories -> dark hair
    if headband and 25 <= hd <= 50 and s > 0.6 and 0.25 < v:
        return (24, 20, 26) if v > 0.6 else (8, 6, 10)
    # skin (warm, light, moderately saturated) -> paler
    if 30 <= hd <= 60 and 0.12 < s < 0.45 and v > 0.75:
        tgt = (240, 234, 222)
        return tuple(int(a + (b - a) * PALE) for a, b in zip(c, tgt))
    # near-white shirt -> light grey
    if s < 0.08 and v > 0.85:
        return (196, 194, 204)
    return c


def neetify(img, key, box=None, headband=True):
    img = img.convert("RGB")
    px = img.load()
    x0, y0, x1, y1 = box or (0, 0, img.width, img.height)
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = px[x, y]
            if not is_key(c, key):
                px[x, y] = neetify_colour(c, headband)
    return img


def save_indexed(img, path, key=KEY):
    img = img.convert("RGB")
    data = img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()
    colours = [key] + sorted({c for c in data if c != key})
    if len(colours) > 256:
        q = img.quantize(255, dither=Image.Dither.NONE)
        img = q.convert("RGB")
        data = img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()
        colours = [key] + sorted({c for c in data if c != key})
    pal = [v for c in colours for v in c]
    out = Image.new("P", img.size, 0)
    out.putpalette(pal + [0] * (768 - len(pal)))
    index = {c: i for i, c in enumerate(colours)}
    src, dst = img.load(), out.load()
    for y in range(img.height):
        for x in range(img.width):
            dst[x, y] = index[src[x, y]]
    out.save(path)


def open_keyed(path):
    im = Image.open(path)
    key = tuple(im.getpalette()[:3]) if im.mode == "P" else KEY
    return im.convert("RGB"), key


def normalise_key(img, key):
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            if is_key(px[x, y], key):
                px[x, y] = KEY
    return img


# ------------------------------------------------------------------ faces

REF_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sprites", "neet_ref")
BLUSH = (238, 150, 160)
TEARS = (170, 215, 255)
DROOL = (205, 230, 250)


def paint(img, pts, col):
    for x, y in pts:
        if 0 <= x < img.width and 0 <= y < img.height:
            img.putpixel((x, y), col)


def ref_face(name, mirror):
    """48x48 face from the user's 50x50 reference (profile turned to the left
    like every face in the game)."""
    im = Image.open(os.path.join(REF_DIR, name)).convert("RGB").crop((1, 1, 49, 49))
    return im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if mirror else im


def hatch(face, x0, y0, x1, y1, col=BLUSH):
    """Manga blush: short diagonal strokes."""
    for x in range(x0, x1, 3):
        for k in range(3):
            if y0 + k < y1:
                paint(face, [(x + 2 - k, y0 + k)], col)


def darker(face, f=0.55):
    return face.point(lambda v: int(v * f))


def make_faces(game):
    """0 normal, 1 shaded, 2 blush, 3 teary, 4 panic, 5 creepy grin,
    6 grin + blush (pervy), 7 drooling."""
    calm = ref_face("ref_neutral.png", True)
    grin = ref_face("ref_grin.png", False)
    v = [calm, darker(calm)]
    b = calm.copy(); hatch(b, 11, 31, 26, 34); v.append(b)
    t = b.copy(); paint(t, [(20, 30), (20, 31), (19, 32), (19, 33), (19, 34), (18, 35), (18, 36), (18, 37)], TEARS); v.append(t)
    p = calm.copy()
    paint(p, [(30, 2), (29, 3), (30, 3), (31, 3), (29, 4), (30, 4), (31, 4), (30, 5),
              (6, 8), (5, 9), (6, 9), (7, 9), (6, 10)], TEARS)
    paint(p, [(2, 28), (3, 29), (4, 30), (2, 33), (3, 33), (4, 33)], (3, 3, 3))      # shiver lines
    v.append(p)
    v.append(grin)
    gb = grin.copy(); hatch(gb, 35, 25, 46, 29); hatch(gb, 23, 26, 30, 29); v.append(gb)
    d = gb.copy()
    paint(d, [(24, 41), (24, 42), (23, 43), (23, 44), (23, 45), (24, 46), (24, 47)], DROOL)
    paint(d, [(25, 43), (25, 44)], (250, 250, 255))
    v.append(d)
    sheet = Image.new("RGB", (192, 192), KEY)
    for i, f in enumerate(v):
        sheet.paste(f, ((i % 4) * 48, (i // 4) * 48))
    save_indexed(sheet, os.path.join(game, "FaceSet", "neet-face.png"))


# ---------------------------------------------------------------- sprites

HAIR = (22, 18, 28)
HAIR_BLACK = (8, 6, 10)
GLINT = (246, 246, 246)
PHONE, PHONE_DARK = (168, 168, 168), (98, 98, 98)        # headphones (from the reference)
STRINGS = (226, 224, 232)
# variants that get the hoodie hood on the back (everyday clothes)
HOODIE = {("jojo9", 2), ("shujinko5", 5), ("shujinko4", 5), ("shujinko-hidame", 5),
          ("syujinko-neardeath", 5), ("Ruber Soul Protag", 5), ("Ruber Soul Protag", 6)}
# variants whose head is covered (no hair edits)
COVERED = {("jojo-bani", 5)}


def head_box(cell):
    """Top row and x-extent of the head (first 6 opaque rows) in a 24x32 cell."""
    px = cell.load()
    rows = [y for y in range(32) if any(px[x, y] != KEY for x in range(24))]
    if not rows:
        return None
    top = rows[0]
    xs = [x for y in range(top, min(top + 6, 32)) for x in range(24) if px[x, y] != KEY]
    return top, min(xs), max(xs)


def neet_cell(cell, direction, hoodie, covered):
    """One 24x32 frame: hoodie colours, long hair over the eyes, headphones."""
    px = cell.load()
    hb = head_box(cell)
    if not hb:
        return cell
    top, x0, x1 = hb
    cx = (x0 + x1) // 2
    for y in range(32):
        for x in range(24):
            c = px[x, y]
            if c == KEY:
                continue
            h, s, v = hsv(c)
            hd = h * 360
            in_head = y < top + 7
            if in_head and not covered and 20 <= hd <= 45 and s > 0.6 and v < 0.75:
                px[x, y] = HAIR                                   # headband -> hair
            elif not in_head and 40 <= hd <= 65 and s > 0.6:
                px[x, y] = STRINGS                                # scarf -> hoodie strings
            else:
                px[x, y] = neetify_colour(c, headband=False)
    if covered:
        return cell

    def put(x, y, col, only_bg=False):
        if 0 <= x < 24 and 0 <= y < 32 and (not only_bg or px[x, y] == KEY):
            px[x, y] = col

    def skin(x, y):
        h, s, v = hsv(px[x, y])
        return px[x, y] != KEY and 30 <= h * 360 <= 60 and 0.08 < s < 0.4 and v > 0.8

    # long bangs over the eyes (only a creepy glint shows through)
    rows = range(top + 3, top + 8)
    for y in rows:
        for x in range(x0, x1 + 1):
            if skin(x, y):
                put(x, y, HAIR_BLACK)
    if direction == 2:
        put(cx - 2, top + 7, GLINT)
    elif direction in (1, 3):
        front = x1 - 2 if direction == 1 else x0 + 2
        if px[front, top + 7] == HAIR_BLACK:
            put(front, top + 7, GLINT)
    # headphones: band over the head, cups over the ears
    if direction in (0, 2):
        for x in range(x0 + 2, x1 - 1):
            put(x, top + 1, PHONE)
        for ex in (x0 - 1, x1 + 1):
            for y in range(top + 4, top + 7):
                put(ex, y, PHONE_DARK)
        put(x0, top + 5, PHONE); put(x1, top + 5, PHONE)
    else:
        for y in range(top, top + 4):
            put(cx, y, PHONE)
        for x in range(cx - 1, cx + 2):
            for y in range(top + 4, top + 7):
                put(x, y, PHONE_DARK)
        put(cx, top + 5, PHONE)
    # long hair down to the elbows
    for y in range(top + 8, min(top + 14, 32)):
        if direction == 0:
            xs = range(x0 + 1, x1)
        elif direction == 2:
            xs = (x0, x0 + 1, x1 - 1, x1)
        else:
            back = x0 if direction == 1 else x1
            step = 1 if direction == 1 else -1
            xs = (back, back + step, back + 2 * step)
        for x in xs:
            put(x, y, HAIR_BLACK, only_bg=direction == 2 and y > top + 11)
    return cell


def make_sprites(game):
    sheets = {}
    for (src, s_slot), (dst, d_slot) in SPRITES.items():
        im, key = open_keyed(os.path.join(game, "CharSet", src + ".png"))
        im = normalise_key(im, key)
        bx, by = (s_slot % 4) * 72, (s_slot // 4) * 128
        block = im.crop((bx, by, bx + 72, by + 128))
        for d in range(4):
            for f in range(3):
                box = (f * 24, d * 32, f * 24 + 24, d * 32 + 32)
                cell = neet_cell(block.crop(box), d, (src, s_slot) in HOODIE, (src, s_slot) in COVERED)
                block.paste(cell, box[:2])
        sheet = sheets.setdefault(dst, Image.new("RGB", (288, 256), KEY))
        sheet.paste(block, ((d_slot % 4) * 72, (d_slot // 4) * 128))
    for name, sheet in sheets.items():
        save_indexed(sheet, os.path.join(game, "CharSet", name + ".png"))


# Restyle of the girl in the full-body pictures, in coordinates relative to
# `origin`: bangs over the eyes, headphones, long hair behind the shoulders.
PORTRAITS = {
    "lady-5": dict(origin=(86, 10), bangs=(17, 19, 36, 33), glint=[(22, 29), (23, 29)],
                   cup=(37, 33, 5), band=[(39, 28), (38, 18), (33, 11), (26, 8), (18, 10)],
                   hair=[[(11, 36), (19, 41), (21, 64), (16, 67), (12, 62), (9, 50)],
                         [(39, 38), (46, 40), (49, 58), (45, 64), (41, 60)]], behind=True),
    "shasin-neetshoujo": dict(origin=(40, 88), bangs=(12, 20, 31, 31), glint=[(16, 28)],
                              cup=(32, 29, 4), band=[(34, 25), (33, 17), (29, 11), (23, 9), (15, 11)],
                              hair=[[(8, 34), (13, 37), (15, 52), (11, 56), (7, 50)]], behind=False),
}


def restyle_portrait(im, key, spec):
    from PIL import ImageDraw
    ox, oy = spec["origin"]
    px = im.load()
    bx0, by0, bx1, by1 = spec["bangs"]
    for x in range(ox + bx0, ox + bx1):
        bottom = by1 - (0, 2, 1, 3, 0, 1)[x % 6]                       # ragged fringe
        for y in range(oy + by0, oy + bottom):
            h, s, v = hsv(px[x, y])
            if not is_key(px[x, y], key) and v > 0.45:                 # skin, eyes, highlights
                px[x, y] = HAIR_BLACK
    for x, y in spec["glint"]:
        px[ox + x, oy + y] = GLINT
    mask = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(mask)
    for poly in spec["hair"]:
        md.polygon([(ox + x, oy + y) for x, y in poly], fill=255)
    mp = mask.load()
    for y in range(im.height):
        for x in range(im.width):
            if mp[x, y] and (not spec["behind"] or is_key(px[x, y], key)):
                px[x, y] = HAIR_BLACK
    d = ImageDraw.Draw(im)
    band = [(ox + x, oy + y) for x, y in spec["band"]]
    d.line(band, fill=(3, 3, 3), width=4)
    d.line(band, fill=PHONE, width=2)
    cx, cy, r = spec["cup"]
    cx, cy = ox + cx, oy + cy
    d.ellipse((cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1), fill=(3, 3, 3))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=PHONE)
    d.ellipse((cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2), fill=PHONE_DARK)
    d.point((cx, cy), fill=(3, 3, 3))
    return im


def make_pictures(game):
    for src, (dst, passes) in PICTURES.items():
        im, key = open_keyed(os.path.join(game, "Picture", src + ".png"))
        for box, headband in passes:
            im = neetify(im, key, box, headband)
        im = restyle_portrait(im, key, PORTRAITS[dst])
        save_indexed(normalise_key(im, key), os.path.join(game, "Picture", dst + ".png"))


def main():
    game = sys.argv[1]
    make_faces(game)
    make_sprites(game)
    make_pictures(game)
    print("NEET assets written to", game)


if __name__ == "__main__":
    main()
