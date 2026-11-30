import sys
from PIL import Image, ImageDraw, ImageFont

G = sys.argv[1]
OUT = sys.argv[2]
KEY = (1, 137, 255)


def keyed(path):
    im = Image.open(path).convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if abs(r - 1) <= 1 and abs(g - 137) <= 1 and b == 255 or (r, g, b) == (0, 136, 255):
                px[x, y] = (0, 0, 0, 0)
    return im


sysimg = Image.open(G + "/System/system.png").convert("RGBA")
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 9)


def window(canvas, x, y, w, h):
    bg = sysimg.crop((0, 0, 32, 32)).resize((w - 4, h - 4))
    canvas.alpha_composite(bg, (x + 2, y + 2))
    fr = sysimg.crop((32, 0, 64, 32))
    # corners
    for (sx, sy, dx, dy) in [(0, 0, 0, 0), (24, 0, w - 8, 0), (0, 24, 0, h - 8), (24, 24, w - 8, h - 8)]:
        canvas.alpha_composite(fr.crop((sx, sy, sx + 8, sy + 8)), (x + dx, y + dy))
    top = fr.crop((8, 0, 24, 8)); bot = fr.crop((8, 24, 24, 32))
    left = fr.crop((0, 8, 8, 24)); right = fr.crop((24, 8, 32, 24))
    canvas.alpha_composite(top.resize((w - 16, 8)), (x + 8, y))
    canvas.alpha_composite(bot.resize((w - 16, 8)), (x + 8, y + h - 8))
    canvas.alpha_composite(left.resize((8, h - 16)), (x, y + 8))
    canvas.alpha_composite(right.resize((8, h - 16)), (x + w - 8, y + 8))


def text(d, xy, s, fill=(255, 255, 255)):
    d.text((xy[0] + 1, xy[1] + 1), s, font=font, fill=(0, 0, 0))
    d.text(xy, s, font=font, fill=fill)


def bar(d, x, y, w, frac, col):
    d.rectangle((x, y, x + w, y + 3), fill=(0, 0, 0))
    d.rectangle((x + 1, y + 1, x + 1 + int((w - 2) * frac), y + 2), fill=col)


scr = Image.new("RGBA", (320, 240), (0, 0, 0, 255))
scr.alpha_composite(Image.open(G + "/Backdrop/Desert.png").convert("RGBA"), (0, 0))

enemy = keyed(G + "/Monster/atum.png")
scr.alpha_composite(enemy, (160 - enemy.width // 2, 2))

faces = keyed(G + "/FaceSet/jojo-F.png")
party = [("Jotaro", 0, 0.82, 0.60), ("Joseph", 1, 0.45, 0.90), ("Kakyoin", 2, 0.95, 0.70), ("Abdul", 4, 0.0, 0.40)]
d = ImageDraw.Draw(scr)
for i, (name, fi, hp, sp) in enumerate(party):
    face = faces.crop(((fi % 4) * 48, (fi // 4) * 48, (fi % 4) * 48 + 48, (fi // 4) * 48 + 48))
    x = [6, 60, 212, 266][i]
    y = 96
    state = {0: "acting", 3: "ko", 1: "hit"}.get(i)
    if state == "acting":
        y -= 6
    if state == "hit":
        x += 2
    if state == "ko":
        g = face.convert("LA").convert("RGBA")
        face = Image.blend(g, Image.new("RGBA", g.size, (40, 40, 60, 255)), 0.35)
        face.putalpha(255)
    # frame
    col = (255, 214, 64) if state == "acting" else (20, 20, 20)
    d.rectangle((x - 2, y - 2, x + 49, y + 49), fill=col)
    d.rectangle((x - 1, y - 1, x + 48, y + 48), fill=(30, 25, 45))
    scr.alpha_composite(face, (x, y))
    if state == "hit":
        tint = Image.new("RGBA", (48, 48), (255, 40, 40, 90))
        scr.alpha_composite(tint, (x, y))
        text(d, (x + 26, y - 10), "-38", (255, 90, 90))
    bar(d, x, y + 50, 48, hp, (90, 220, 90) if hp > 0.3 else (230, 80, 60))
    bar(d, x, y + 55, 48, sp, (90, 160, 255))
    if state == "acting":
        text(d, (x + 4, y - 11), "▶ AÇÃO", (255, 230, 90))

# Default RPG Maker 2000 battle windows (they stay as they are)
window(scr, 0, 160, 80, 80)
for j, c in enumerate(["Fight", "Skill", "Defend", "Item"]):
    text(d, (14, 168 + j * 16), c, (255, 255, 255) if j else (255, 230, 120))
window(scr, 80, 160, 240, 80)
stats = [("Jotaro", "82/100", "18/30"), ("Joseph", "45/100", "27/30"), ("Kakyoin", "95/100", "21/30"), ("Abdul", "0/96", "12/30")]
for j, (n, h, s) in enumerate(stats):
    text(d, (92, 168 + j * 16), n)
    text(d, (170, 168 + j * 16), "HP " + h)
    text(d, (250, 168 + j * 16), "SP " + s)

scr.convert("RGB").resize((960, 720), Image.NEAREST).save(OUT)
print("ok")
