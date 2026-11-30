#!/usr/bin/env python3
"""Graphics for Cream as a playable protagonist Stand.

Cream's map sprite already exists in the game (CharSet/jojo-stand4.png, slot 0).

Outputs (inside GAME_DIR):
  CharSet/cream-void.png    the void sphere (flying with Ride)
  Picture/Cream.png         Stand card shown when choosing the Stand
  Picture/Cream2ENG.png     move table (edited from Red Garland's)

Usage: python3 tools/cream_assets.py GAME_DIR
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

from neet_assets import KEY, normalise_key, open_keyed, save_indexed

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def make_void_sprite(game):
    """CharSet/cream-void.png slot 0: Cream curled up as a void sphere (the game's
    own sphere frames from jojo-stand4, slot 1, third row), for flying with Ride."""
    im, key = open_keyed(os.path.join(game, "CharSet", "jojo-stand4.png"))
    im = normalise_key(im, key)
    row = im.crop((72, 2 * 32, 144, 3 * 32))
    sheet = Image.new("RGB", (288, 256), KEY)
    for d in range(4):
        sheet.paste(row, (0, d * 32))
    save_indexed(sheet, os.path.join(game, "CharSet", "cream-void.png"))


def make_card(game):
    card, key = open_keyed(os.path.join(game, "Picture", "RedGarland.png"))
    card = normalise_key(card, KEY if key is None else key)
    art, akey = open_keyed(os.path.join(game, "Monster", "cream2.png"))
    art = normalise_key(art, akey)
    # grey backdrop inside the frame, then Cream on top
    grey = card.getpixel((30, 120))
    d = ImageDraw.Draw(card)
    d.rectangle((14, 38, 170, 138), fill=grey)
    art = art.crop(art.getbbox() if False else (0, 0, art.width, art.height))
    w, h = 150, int(150 * art.height / art.width)
    art = art.resize((w, h), Image.NEAREST)
    mask = Image.new("L", art.size, 0)
    ap, mp = art.load(), mask.load()
    for y in range(art.height):
        for x in range(art.width):
            if ap[x, y] != KEY:
                mp[x, y] = 255
    card.paste(art, (92 - w // 2, 138 - h), mask)
    # banner: erase the old name and write the new one
    d.rectangle((62, 148, 126, 157), fill=(255, 255, 255))   # old name on the banner
    font = ImageFont.truetype(FONT, 10)
    tw = d.textlength("Cream", font=font)
    d.text((93 - tw / 2, 146), "Cream", font=font, fill=(10, 10, 10))
    save_indexed(card, os.path.join(game, "Picture", "Cream.png"))


def make_table(game):
    tab, key = open_keyed(os.path.join(game, "Picture", "RedGarland2ENG.png"))
    tab = normalise_key(tab, key)
    d = ImageDraw.Draw(tab)
    font = ImageFont.truetype(FONT, 8)
    # rows 7 and 8 (Red Garland / R.G.R.) -> Cream moves
    rows = {
        7: ("Cream", "Erase: ignores DEF, DF down"),
        8: ("Void", "80% Stop & Erase all buffs"),
    }
    top = {7: 121, 8: 138}            # grid lines of the table (rows are 17 px)
    for r, (name, eff) in rows.items():
        y = top[r]
        d.rectangle((5, y + 1, 80, y + 16), fill=(255, 255, 255))
        d.text((8, y + 3), f"{r}. {name}", font=font, fill=(0, 0, 0))
        d.rectangle((158, y + 1, 313, y + 16), fill=(255, 255, 255))
        d.text((160, y + 3), eff, font=font, fill=(0, 0, 0))
    save_indexed(tab, os.path.join(game, "Picture", "Cream2ENG.png"))


def main():
    game = sys.argv[1]
    make_void_sprite(game)
    make_card(game)
    make_table(game)
    print("Cream assets written to", game)


if __name__ == "__main__":
    main()
