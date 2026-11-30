#!/usr/bin/env python3
"""Provisional art for the NEET girl appearance (option 5).

Everything is derived from the game's own "Short" girl (appearance 3) so the
style matches: the headband becomes messy hair, skin gets paler, eyes get dark
circles and the green/white school uniform turns into a frumpy grey hoodie.
Replace these files with final art later (same names and layouts).

Outputs (inside GAME_DIR):
  CharSet/neet.png, CharSet/neet2.png   map sprites (see SPRITES for slots)
  FaceSet/neet-face.png                 0 normal, 1 shaded, 2 blush, 3 teary,
                                        4 panic, 5 smug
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
FACES = {("jojo-orichara", 3): 0, ("jojo-orichara2", 15): 1}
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

def paint(img, pts, col):
    for x, y in pts:
        if 0 <= x < img.width and 0 <= y < img.height:
            img.putpixel((x, y), col)


def messy_hair(face, key):
    """Stray strands sticking out of the hair silhouette (profile, facing left)."""
    hair = (8, 6, 10)
    strands = [(4, 0), (3, 1), (2, 2), (1, 3), (0, 4), (1, 2), (0, 6), (1, 7),
               (2, 18), (3, 19), (2, 19), (6, 20), (7, 21)]
    for x, y in strands:
        if is_key(face.getpixel((x, y)), key) or face.getpixel((x, y)) == KEY:
            face.putpixel((x, y), hair)


def eye_bags(face):
    # the eye sits at x 13-18, y 18-23 (profile facing left)
    paint(face, [(14, 24), (15, 24), (16, 24), (17, 24)], (150, 128, 150))
    paint(face, [(15, 25), (16, 25)], (200, 182, 196))


def blush(face):
    paint(face, [(14, 27), (15, 27), (16, 27), (17, 27), (15, 28), (16, 28), (17, 28), (18, 28)], (240, 160, 165))


def tear(face):
    paint(face, [(13, 24), (12, 25), (12, 26), (11, 27)], (150, 210, 255))


def sweat(face):
    paint(face, [(20, 11), (20, 12), (19, 13), (20, 13)], (170, 220, 255))


def make_faces(game):
    sheet = Image.new("RGB", (192, 192), KEY)
    base = {}
    for (name, idx), slot in FACES.items():
        im, key = open_keyed(os.path.join(game, "FaceSet", name + ".png"))
        x, y = (idx % 4) * 48, (idx // 4) * 48
        f = normalise_key(neetify(im.crop((x, y, x + 48, y + 48)), key), key)
        messy_hair(f, key)
        eye_bags(f)
        base[slot] = f
    variants = [base[0], base[1]]
    b = base[0].copy(); blush(b); variants.append(b)                    # 2 blush
    t = base[0].copy(); blush(t); tear(t); variants.append(t)           # 3 teary
    p = base[0].copy(); sweat(p); variants.append(p)                    # 4 panic
    s = base[0].copy()                                                 # 5 smug (half-closed eye)
    paint(s, [(x, y) for x in range(13, 19) for y in (18, 19, 20)], (8, 6, 10)); blush(s); variants.append(s)
    for i, f in enumerate(variants):
        sheet.paste(f, ((i % 4) * 48, (i // 4) * 48))
    save_indexed(sheet, os.path.join(game, "FaceSet", "neet-face.png"))


# ---------------------------------------------------------------- sprites

HAIR = (22, 18, 28)
HOOD, HOOD_DARK = (176, 174, 186), (128, 126, 140)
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
    """One 24x32 frame: hoodie colours + messy hair (ahoge, tufts) + hood."""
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

    def put(x, y, col):
        if 0 <= x < 24 and 0 <= y < 32:
            px[x, y] = col

    # ahoge: a strand sticking out of the top of the head
    lean = 1 if direction != 3 else -1
    for dx, dy in ((0, -1), (lean, -2), (lean, -3), (2 * lean, -3)):
        put(cx + dx, top + dy, (8, 6, 10))
    # messy tufts on the sides of the head
    for x, y in ((x0 - 1, top + 4), (x0 - 1, top + 6), (x1 + 1, top + 5)):
        if px[min(max(x + (1 if x < cx else -1), 0), 23), y] != KEY:
            put(x, y, (8, 6, 10))
    # hood on the back (seen from behind and from the sides)
    if hoodie and direction == 0:
        for x in range(cx - 3, cx + 3):
            put(x, top + 8, HOOD)
        for x in range(cx - 2, cx + 2):
            put(x, top + 9, HOOD_DARK)
        put(cx - 4, top + 8, (8, 6, 10)); put(cx + 3, top + 8, (8, 6, 10))
    elif hoodie and direction in (1, 3):
        back = x0 if direction == 1 else x1                       # back of the head
        step = 1 if direction == 1 else -1
        for dy in (7, 8):
            put(back + step, top + dy, HOOD)
        put(back, top + 8, (8, 6, 10))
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


def make_pictures(game):
    for src, (dst, passes) in PICTURES.items():
        im, key = open_keyed(os.path.join(game, "Picture", src + ".png"))
        for box, headband in passes:
            im = neetify(im, key, box, headband)
        save_indexed(normalise_key(im, key), os.path.join(game, "Picture", dst + ".png"))


def main():
    game = sys.argv[1]
    make_faces(game)
    make_sprites(game)
    make_pictures(game)
    print("NEET assets written to", game)


if __name__ == "__main__":
    main()
