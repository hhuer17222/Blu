#!/usr/bin/env python3
"""Cream in battle: its own effects, its own tricks, its own cruelty.

Canon (Stardust Crusaders, ch. 236-244): Cream's mouth is a door to a "dark
space". It swallows itself and Vanilla Ice and becomes an invisible sphere
that erases whatever it rolls through -- walls, floors, Avdol (only his arms
were left), Iggy's leg, Polnareff's toes -- with the sound "GAON". Inside the
sphere the user is blind and has to peek out to aim. Vanilla Ice tore off his
own head with Cream as an offering of blood to DIO, and said he would scatter
the Crusaders into the dark space "one by one".

What this adds (run after cream_mod.py, it looks Cream's skills up by name):
  * Battle/cream-fx.png: the game's darkness blobs, rings, tendrils and skull
    (ankoku.png), its GAON lettering (gaon.png), red impact and blood drop,
    plus jaws, peeking eyes, the erased path and debris in the same palette.
  * Eleven battle animations built from the game's own dark/skull/GAON art,
    one per kind of Cream attack, including its normal attack (a skull lunge
    and jaw snap instead of the borrowed karate chop).
  * Two skills that run battle events (switch skills):
      Scatter into Darkness (lv 10): executes every enemy at 25% HP or less;
        on bosses it only gnaws 15% of what they have left.
      Blood Offering (lv 25): Cream bites into its own user: -35% max HP,
        SP fully restored, Void +5.
  * Boss tricks: on turn 1 of many boss fights, Cream "offers" a solution that
    fits its power -- functional, and usually horrible (erasing the Empress
    together with the flesh of Joseph's arm, eating the walls so the sunlight
    reaches Vanilla Ice, swallowing the bullets and Hol Horse's scalp...).
    Accepting feeds the Void; a few are exceptions (Death 13, Lovers).

Usage: python3 tools/cream_battle.py GAME_DIR --lcf2xml path/to/lcf2xml
"""
import argparse
import math
import copy
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw

from neet_assets import KEY, save_indexed, open_keyed, normalise_key
from neet_mod import Story, make_cmd, troop_page
from cream_mod import void_add, GATE, CREAM

FX = "cream-fx"
CELL = 96
ACT_JOSEPH, ACT_POLNAREFF, ACT_KAKYOIN, ACT_ABDUL = 2, 5, 4, 3


# =============================================================== graphic
# One sheet (Battle/cream-fx.png) built mostly from the game's own battle art:
# the purple "darkness" blobs, rings, tendrils and the skull (Cream has a
# skull face) from ankoku.png, the "GAON" lettering and sphere from gaon.png,
# the red impact from dageki.png and the blood drop from absord.png. Only the
# jaws, the peeking eyes, the erased-path streak and the debris are drawn here,
# in the same purple/black palette.

VOID = (16, 0, 24)
RIM = (96, 16, 128)
RIM2 = (176, 48, 200)
TEETH = (236, 232, 214)
BLOOD = (150, 6, 18)
BLOOD2 = (210, 24, 30)

# cell index in cream-fx.png -> (source sheet, source cell) or None = drawn here
C_GAON = 0             # 0-4: the five GAON letterings
C_ORB, C_BLOB, C_BLOB2, C_RAGGED, C_RING = 5, 6, 7, 8, 9
C_SKULL, C_SKULL_OPEN, C_BURST, C_BURST_S, C_TENDRILS = 10, 11, 12, 13, 14
C_GAON_RED, C_IMPACT, C_DROP, C_STAR = 15, 16, 17, 18
C_JAWS_OPEN, C_JAWS_SHUT, C_EYES, C_STREAK, C_DEBRIS, C_SPHERE = 19, 20, 21, 22, 23, 24
SOURCES = {C_ORB: ("ankoku", 13), C_BLOB: ("ankoku", 10), C_BLOB2: ("ankoku", 11),
           C_RAGGED: ("ankoku", 12), C_RING: ("ankoku", 6), C_SKULL: ("ankoku", 7),
           C_SKULL_OPEN: ("ankoku", 8), C_BURST: ("ankoku", 5), C_BURST_S: ("ankoku", 2),
           C_TENDRILS: ("ankoku", 9), C_IMPACT: ("dageki", 14), C_DROP: ("absord", 2),
           C_STAR: ("dageki", 6), C_SPHERE: ("gaon", 5)}


def cell_box(i):
    return (i % 5) * CELL, (i // 5) * CELL


def draw_cells(game):
    def sheet_of(name):
        im, key = open_keyed(os.path.join(game, "Battle", name + ".png"))
        return normalise_key(im, key)
    src = {n: sheet_of(n) for n in ("gaon", "ankoku", "dageki", "absord")}
    out = Image.new("RGB", (480, 480), KEY)
    out.paste(src["gaon"].crop((0, 0, 480, 96)), (0, 0))
    for dst, (name, idx) in SOURCES.items():
        x, y = cell_box(idx)
        out.paste(src[name].crop((x, y, x + CELL, y + CELL)), cell_box(dst))
    red = src["gaon"].crop((96, 0, 192, 96))
    px = red.load()
    for y in range(CELL):
        for x in range(CELL):
            c = px[x, y]
            if c != KEY:
                px[x, y] = BLOOD2 if sum(c) > 600 else (40, 0, 4) if sum(c) < 120 else c
    out.paste(red, cell_box(C_GAON_RED))
    d = ImageDraw.Draw(out)

    def at(i):
        x, y = cell_box(i)
        return x + 48, y + 48

    for i, gap in ((C_JAWS_OPEN, 24), (C_JAWS_SHUT, 2)):
        cx, cy = at(i)
        d.rectangle((cx - 42, cy - 8 - gap, cx + 42, cy + 8 + gap), fill=VOID)
        d.rectangle((cx - 42, cy - 28 - gap, cx + 42, cy - 8 - gap), fill=RIM)
        d.rectangle((cx - 42, cy + 8 + gap, cx + 42, cy + 28 + gap), fill=RIM)
        for k in range(8):
            x0 = cx - 42 + k * 10.5
            d.polygon([(x0, cy - 8 - gap), (x0 + 10, cy - 8 - gap), (x0 + 5, cy + 5 - gap)], fill=TEETH)
            d.polygon([(x0 + 5, cy + 8 + gap), (x0 + 15, cy + 8 + gap), (x0 + 10, cy - 5 + gap)], fill=TEETH)
        for yy in (cy - 28 - gap, cy + 28 + gap):
            d.line((cx - 42, yy, cx + 42, yy), fill=RIM2, width=2)
    cx, cy = at(C_EYES)
    d.ellipse((cx - 40, cy - 40, cx + 40, cy + 40), fill=RIM)
    d.ellipse((cx - 35, cy - 35, cx + 35, cy + 35), fill=VOID)
    d.rectangle((cx - 26, cy - 7, cx + 26, cy + 7), fill=(40, 10, 40))
    for ex in (-13, 13):
        d.ellipse((cx + ex - 9, cy - 5, cx + ex + 9, cy + 5), fill=TEETH)
        d.ellipse((cx + ex - 2, cy - 3, cx + ex + 2, cy + 3), fill=BLOOD)
    cx, cy = at(C_STREAK)
    d.rectangle((cx - 48, cy - 13, cx + 48, cy + 13), fill=VOID)
    for yy in (cy - 14, cy + 14):
        d.line((cx - 48, yy, cx + 48, yy), fill=RIM, width=3)
    cx, cy = at(C_DEBRIS)
    for k, (dx, dy, r) in enumerate([(-30, -20, 6), (-10, -34, 4), (12, -24, 7), (30, -6, 5), (-34, 12, 4),
                                     (-12, 8, 8), (16, 14, 5), (34, 28, 6), (-22, 32, 5), (4, 36, 4)]):
        d.rectangle((cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r), fill=(VOID, RIM, RIM2)[k % 3])
    save_indexed(out, os.path.join(game, "Battle", FX + ".png"))


# =============================================================== animations

def cell(cid, x=0, y=0, zoom=100, trans=0):
    return (cid, x, y, zoom, trans)


def lerp(a, b, k, n):
    return a + (b - a) * k / max(1, n - 1)


def anim_xml(aid, name, frames, timings, position=1, scope=0):
    a = ET.Element("Animation", id=f"{aid:04d}")
    ET.SubElement(a, "name").text = name
    ET.SubElement(a, "animation_name").text = FX
    ET.SubElement(a, "large").text = "F"
    tl = ET.SubElement(a, "timings")
    for k, (frame, se, flash, rgb, power, shake) in enumerate(timings, 1):
        t = ET.SubElement(tl, "AnimationTiming", id=f"{k:04d}")
        ET.SubElement(t, "frame").text = str(frame)
        s = ET.SubElement(ET.SubElement(t, "se"), "Sound")
        for tag, val in (("name", se or "(OFF)"), ("volume", 100), ("tempo", 100), ("balance", 50)):
            ET.SubElement(s, tag).text = str(val)
        ET.SubElement(t, "flash_scope").text = str(flash)
        for tag, val in zip(("flash_red", "flash_green", "flash_blue"), rgb):
            ET.SubElement(t, tag).text = str(val)
        ET.SubElement(t, "flash_power").text = str(power)
        ET.SubElement(t, "screen_shake").text = str(shake)
    ET.SubElement(a, "scope").text = str(scope)
    ET.SubElement(a, "position").text = str(position)
    fl = ET.SubElement(a, "frames")
    for k, cells in enumerate(frames, 1):
        f = ET.SubElement(ET.SubElement(fl, "AnimationFrame", id=f"{k:04d}"), "cells")
        for j, (cid, x, y, zoom, trans) in enumerate(cells, 1):
            c = ET.SubElement(f, "AnimationCellData", id=f"{j:04d}")
            for tag, val in (("valid", 1), ("cell_id", cid), ("x", int(x)), ("y", int(y)), ("zoom", int(zoom)),
                             ("tone_red", 100), ("tone_green", 100), ("tone_blue", 100), ("tone_gray", 100),
                             ("transparency", int(trans))):
                ET.SubElement(c, tag).text = str(val)
    return a


BLACK, RED, PURPLE = (0, 0, 0), (31, 0, 2), (12, 0, 18)


def fade(cells_fn, n):
    return [cells_fn(k, lerp(0, 100, k, n)) for k in range(n)]


def a_strike():
    """Normal attack: the skull lunges in and snaps its jaws."""
    f = [[cell(C_SKULL_OPEN, lerp(-70, 0, k, 3), -10, lerp(90, 170, k, 3), lerp(60, 0, k, 3))] for k in range(3)]
    f.append([cell(C_SKULL, 0, -10, 180), cell(C_BURST, 0, 4, 160)])
    f.append([cell(C_SKULL, 0, -10, 180, 40), cell(C_IMPACT, 0, 4, 120), cell(C_BURST, 0, 4, 200)])
    f += fade(lambda k, t: [cell(C_IMPACT, 0, 4, 130, t), cell(C_BURST_S, 0, 4, lerp(200, 320, k, 5), t),
                            cell(C_DROP, 18, 12 + k * 5, 110, t)], 5)
    return f, [(1, "Breath", 0, BLACK, 0, 0), (4, "Bite", 1, RED, 20, 0)]


def a_bite():
    f = [[cell(C_SKULL_OPEN, 0, -24, lerp(100, 200, k, 3), lerp(60, 0, k, 3))] for k in range(3)]
    f += [[cell(C_JAWS_OPEN, 0, 0, lerp(70, 120, k, 3), lerp(50, 0, k, 3)),
           cell(C_SKULL_OPEN, 0, -50, 200, 40)] for k in range(3)]
    f += [[cell(C_JAWS_SHUT, 0, 0, 120), cell(C_IMPACT, 0, 0, 90)]] * 2
    f += fade(lambda k, t: [cell(C_IMPACT, 0, 0, 100, t), cell(C_DROP, -20, 8 + k * 5, 80, t),
                            cell(C_DROP, 22, 4 + k * 6, 60, t), cell(C_GAON_RED, 34, -44, 90, t)], 8)
    return f, [(1, "Breath", 0, BLACK, 0, 0), (7, "Bite", 1, RED, 31, 0), (8, "gaon", 0, BLACK, 0, 0)]


def a_erase(scale):
    f = []
    n = 10
    for k in range(n):
        x = lerp(-170, 0, k, n)
        f.append([cell(C_STREAK, x - 70, 0, 120 * scale, 30), cell(C_ORB, x, 0, 260 * scale)])
    f.append([cell(C_RAGGED, 0, 0, 150 * scale), cell(C_ORB, 0, 0, 260 * scale)])
    f.append([cell(C_BLOB2, 0, 0, 160 * scale), cell(C_GAON + 2, 0, -50, 120)])
    f += fade(lambda k, t: [cell(C_BLOB2, 0, 0, 160 * scale, t), cell(C_DEBRIS, 0, 0, lerp(120, 200, k, 7) * scale, t),
                            cell(C_GAON + 2, 0, -50, 120, t)], 7)
    return f, [(1, "Darkness1", 0, BLACK, 0, 0), (11, "gaon", 1, PURPLE, 31, 0), (13, "Collapse1", 0, BLACK, 0, 0)]


def a_swallow():
    f = [[cell(C_SKULL_OPEN, 0, -10, lerp(80, 260, k, 5), lerp(70, 0, k, 5))] for k in range(5)]
    f += [[cell(C_BLOB2, 0, 0, 200), cell(C_SKULL_OPEN, 0, -10, 260, 50)]] * 2
    f += [[cell(C_BLOB2, 0, 0, lerp(200, 0, k, 7)), cell(C_SKULL, 0, -10, lerp(240, 120, k, 7), lerp(0, 100, k, 7))]
          for k in range(7)]
    f += fade(lambda k, t: [cell(C_GAON_RED, 0, -40, 120, t)], 4)
    return f, [(1, "Absorb1", 0, BLACK, 0, 0), (6, "Bite", 2, PURPLE, 31, 0), (9, "gaon", 0, BLACK, 0, 0)]


def a_spit():
    f = []
    for k in range(8):
        x = lerp(-180, 0, k, 8)
        f.append([cell(C_DEBRIS, x, -24, 130), cell(C_BURST_S, x - 30, 20, 220), cell(C_DROP, x + 20, 0, 140)])
    f += fade(lambda k, t: [cell(C_IMPACT, 0, 0, 140, t), cell(C_BURST, 0, 0, lerp(160, 260, k, 6), t),
                            cell(C_DEBRIS, 0, 0, lerp(140, 240, k, 6), t)], 6)
    return f, [(1, "Breath", 0, BLACK, 0, 0), (5, "Blow3", 0, BLACK, 0, 0), (9, "Blow6", 1, RED, 24, 0)]


def a_dark_space():
    f = [[cell(C_ORB, 0, 0, lerp(40, 420, k, 8))] for k in range(8)]
    f += [[cell(C_RAGGED, 0, 0, lerp(200, 320, k, 4)), cell(C_SKULL_OPEN, 0, -20, 140, lerp(60, 0, k, 4))]
          for k in range(4)]
    f += fade(lambda k, t: [cell(C_RAGGED, 0, 0, 320, t), cell(C_RING, 0, 0, lerp(150, 380, k, 7), t),
                            cell(C_IMPACT, 0, 10, 110, t), cell(C_GAON_RED, 0, -70, 140, t)], 7)
    return f, [(1, "Darkness5", 0, BLACK, 0, 0), (9, "gaon", 2, PURPLE, 31, 2), (12, "Collapse2", 1, RED, 26, 0)]


def a_sphere():
    f = [[cell(C_EYES, -170, 0, 110, lerp(80, 0, k, 4))] for k in range(4)]
    n = 9
    for k in range(n):
        x = lerp(-170, 0, k, n)
        f.append([cell(C_STREAK, x - 80, 0, 130, 40), cell(C_ORB, x, 0, 240)])
    f += fade(lambda k, t: [cell(C_STREAK, -60, 0, 130, min(100, lerp(40, 100, k, 3))), cell(C_BLOB, 0, 0, 180, t),
                            cell(C_GAON, 0, -50, 110, t)], 6)
    return f, [(1, "Breath", 0, BLACK, 0, 0), (5, "Darkness2", 0, BLACK, 0, 0), (13, "gaon", 1, PURPLE, 31, 0)]


def a_horizon():
    f = []
    for k in range(14):
        cells = [cell(C_ORB, 0, 0, lerp(0, 420, k, 14))]
        if k > 4:
            cells += [cell(C_TENDRILS, -150, -60, 150, 20), cell(C_TENDRILS, 150, -60, 150, 20)]
        if k > 7:
            cells.append(cell(C_RING, 0, 0, lerp(200, 500, k - 8, 6), lerp(0, 80, k - 8, 6)))
        f.append(cells)
    f += fade(lambda k, t: [cell(C_BLOB2, -120, 0, 260, t), cell(C_BLOB2, 120, 0, 260, t),
                            cell(C_ORB, 0, 0, 420, t), cell(C_GAON_RED, 0, 0, 200, t)], 6)
    return f, [(1, "Darkness6", 0, BLACK, 0, 0), (8, "gaon", 2, PURPLE, 31, 2), (14, "Collapse2", 2, BLACK, 20, 2)]


def a_into():
    f = [[cell(C_SKULL, 0, -10, lerp(160, 110, k, 4), lerp(60, 0, k, 4))] for k in range(4)]
    f += [[cell(C_ORB, 0, 0, lerp(200, 0, k, 8)), cell(C_SKULL, 0, -10, 110, lerp(0, 100, k, 8))] for k in range(8)]
    return f, [(1, "Absorb2", 0, BLACK, 0, 0), (5, "gaon", 2, PURPLE, 20, 0)]


ANIMS = [   # (key, name, builder, position, scope)
    ("strike", "Cream: Strike", a_strike, 1, 0),
    ("bite", "Cream: Bite", a_bite, 1, 0),
    ("erase1", "Cream: Erase", lambda: a_erase(0.8), 1, 0),
    ("erase2", "Cream: Erase II", lambda: a_erase(1.1), 1, 0),
    ("erase3", "Cream: Erase III", lambda: a_erase(1.5), 1, 0),
    ("swallow", "Cream: Swallow", a_swallow, 1, 0),
    ("spit", "Cream: Spit", a_spit, 1, 0),
    ("dark", "Cream: Dark Space", a_dark_space, 1, 0),
    ("sphere", "Cream: Sphere", a_sphere, 1, 0),
    ("horizon", "Cream: Horizon", a_horizon, 1, 1),
    ("into", "Cream: Into", a_into, 1, 0),
]
SKILL_ANIMS = {"Void Bite": "bite", "Erasure": "erase1", "Erasure II": "erase2",
               "Total Erasure": "erase3", "Swallow Whole": "swallow", "Spit Out": "spit",
               "Dark Space": "dark", "Void Sphere": "sphere", "Event Horizon": "horizon",
               "Into the Void": "into"}


# =============================================================== battle event DSL

class B(Story):
    def anim(self, key, target=-1):
        self.add(13260, [A[key], target, 1])

    def flash(self, rgb=BLACK, power=31, tenths=5):
        self.add(11040, [*rgb, power, tenths, 0])

    def shake(self, power=6, tenths=6):
        self.add(11050, [power, 6, tenths, 0])

    def hurt(self, idx, pct, lethal=False):
        """Enemy `idx` loses pct% of its current HP."""
        self.add(13110, [idx, 1, 2, pct, 1 if lethal else 0])

    def kill(self, idx):
        self.hurt(idx, 100, True)

    def hurt_actor(self, actor, pct, var):
        """Actor loses pct% of max HP (never below 1)."""
        self.if_in_party(actor)
        self.var(var, 0, 5, actor, 4)          # max HP
        self.var(var, 3, 0, pct)
        self.var(var, 4, 0, 100)
        self.add(10460, [1, actor, 1, 1, var, 0])
        self.end_if()

    def choose(self, yes, no, yes_fn, no_fn, void_yes=4, void_no=-2):
        self.add(10140, [0], f"{yes}/{no}")
        self.add(20140, [0], yes)
        self.indent += 1
        yes_fn(self)
        void_add(self, V, void_yes)
        self.add(10); self.indent -= 1
        self.add(20140, [1], no)
        self.indent += 1
        no_fn(self)
        void_add(self, V, void_no)
        self.add(10); self.indent -= 1
        self.add(20141)


A = {}     # animation key -> id
V = {}     # Cream variables (void, tmp, tmp2, count)


# =============================================================== boss tricks
# Each: (troop ids, scene). The scene runs on turn 1 if the Cream user is in
# the party. Lines must fit the battle message box (no faces): <= 50 chars.

def offer_line(c, *lines):
    c.narr(*lines)


def t_tower(c):
    offer_line(c, "Cream's jaws creaked open toward the cabin wall.",
               "If it eats a hole in the plane, the wind will",
               "suck the bug right out.\\| ...And the passengers?")

    def yes(c):
        c.anim("erase2", 0)
        c.narr("GAON.\\| A perfect circle of sky opened in the wall.")
        c.shake(8, 10)
        c.hurt(0, 70); c.hurt(1, 70)
        c.narr("Tower of Gray was dragged toward the hole...",
               "So was a sleeping man's arm.\\| He woke up",
               "screaming.\\| His arm didn't.")
        c.say("Joseph", "\"KID, ARE YOU INSANE?!\"")
        c.me("\"It worked, didn't it.\"")
    c.choose("Eat the wall", "Don't", yes, lambda c: c.me("\"(...Not at 30,000 feet.)\""), 5, -2)


def t_polnareff(c):
    c.narr("Cream sank into the void. Its sphere rolled",
           "silently toward Polnareff's sword arm.")

    def yes(c):
        c.anim("sphere", 0)
        c.hurt(0, 40)
        c.narr("GAON.\\| The rapier's tip was gone.\\| So was a",
               "strip of Polnareff's sleeve.\\| And the skin under it.")
        c.say("Polnareff", "\"M-Mon Dieu... what IS that thing?!\"")
    c.choose("Take his arm", "Just scare him", yes,
             lambda c: (c.anim("bite", 0), c.hurt(0, 15),
                        c.narr("Cream snapped its jaws an inch from his nose.")), 3, -1)


def t_dark_blue_moon(c):
    c.narr("Underwater, Cream opened its mouth.\\| The sea",
           "started pouring into the dark space.")

    def yes(c):
        c.anim("swallow", 0)
        c.hurt(0, 50)
        c.narr("A sphere of NOTHING opened in the water.",
               "Fish, scales, and half of Dark Blue Moon's arm",
               "were pulled in with the current.")
        c.me("\"(...Cream doesn't care what it drinks.)\"")
    c.choose("Drink the sea", "Too risky", yes, lambda c: None, 3, -1)


def t_ebony_devil(c):
    c.narr("The doll is giggling.\\| Cream is staring at it",
           "the way a dog stares at a bone.")

    def yes(c):
        c.anim("bite", 0)
        c.hurt(0, 55); c.hurt(1, 55); c.hurt(2, 55)
        c.narr("Cream ate the doll from the feet up.", "Slowly.\\| It let it keep screaming the whole time.")
        c.me("\"(...Why did I let it go slow?)\"")
    c.choose("Let it eat", "Not like that", yes, lambda c: None, 5, -2)


def t_rubber_soul(c):
    c.narr("Yellow Temperance is stuck to your skin.\\| Cream",
           "could erase it...\\| together with the skin.")

    def yes(c):
        c.anim("erase1", 0)
        c.hurt(0, 45)
        c.hurt_actor(CREAM, 25, V["tmp"])
        c.flash(RED, 31, 6)
        c.narr("GAON.\\| The slime came off.\\| A layer of you came off",
               "with it.\\| You didn't scream.\\| You laughed.")
        c.say("Rubber Soul", "\"Y-You're CRAZY!\"")
    c.choose("Erase it, skin and all", "No", yes, lambda c: None, 6, -2)


def t_j_geil(c):
    c.narr("Hanged Man lives in reflections.\\| Cream can't eat",
           "a reflection...\\| but it can eat every mirror.")

    def yes(c):
        c.anim("dark", 2)
        c.kill(2)
        c.hurt(0, 30)
        c.narr("Windows. Puddles. A beggar's glasses...\\| and",
               "the bridge of his nose behind them.",
               "Every surface that could reflect was GONE.")
        c.me("\"(Nowhere left to hide.\\| ...Nowhere left at all.)\"")
    c.choose("Erase every mirror", "There are people", yes, lambda c: None, 6, -2)


def t_empress(c):
    c.narr("The Empress is grown into Joseph's arm.",
           "Cream's mouth opened right next to it.")

    def yes(c):
        c.anim("bite", 0)
        c.hurt(0, 90)
        c.hurt_actor(ACT_JOSEPH, 50, V["tmp"])
        c.flash(RED, 31, 8)
        c.narr("GAON.\\| The Empress was erased...\\| along with a",
               "fist-sized hole of Joseph's forearm.")
        c.say("Joseph", "\"AAAARGH! MY ARM! OH MY GOD!\"")
        c.me("\"You still have most of it.\\| Stop complaining.\"")
    c.choose("Bite it out", "Find another way", yes, lambda c: None, 7, -2)


def t_wheel(c):
    c.narr("The car is chasing you.\\| It's just metal...",
           "and a man inside.")

    def yes(c):
        c.anim("sphere", 0)
        c.hurt(0, 50)
        c.narr("The void rolled straight through the hood.",
               "The engine, the steering wheel, and two of the",
               "driver's fingers were simply not there anymore.")
    c.choose("Roll through it", "Dodge", yes, lambda c: None, 4, -1)


def t_justice(c):
    c.narr("The fog is full of corpses on strings.\\| Cream",
           "isn't picky about what it eats.")

    def yes(c):
        for i in (2, 3, 4):
            c.anim("swallow", i)
            c.kill(i)
        c.hurt(1, 25)
        c.narr("Cream swallowed the corpses one by one.",
               "They didn't come back out.\\| Not even the bones.")
        c.say("Enya", "\"Y-You monster...!\\| You'll pay for this!\"")
        c.me("\"Says the old lady with the corpse puppets.\"")
    c.choose("Eat the dead", "Leave the dead alone", yes, lambda c: None, 6, -3)


def t_lovers(c):
    c.narr("Lovers is inside Joseph's brain.\\| Cream opened",
           "its mouth next to Joseph's ear.")

    def yes(c):
        c.narr("Hierophant's tentacle wrapped around your wrist",
               "a split second before the bite.")
        c.say("Kakyoin", "\"STOP!\\| That's his BRAIN!\"")
        c.me("\"...He'd have had most of it left.\"")
    c.choose("Bite it out", "...No", yes, lambda c: None, 8, -3)


def t_sun(c):
    c.narr("Somewhere behind a mirror-rock, a man is hiding",
           "from his own heat.")

    def yes(c):
        c.anim("erase3", 0)
        c.hurt(0, 55)
        c.narr("Cream ate the rock.\\| Then it ate the air",
               "conditioner.\\| Then Arabia Fats' left shoe, with the",
               "foot still in it.")
    c.choose("Eat the rock", "Wait", yes, lambda c: None, 4, -1)


def t_death13(c):
    c.narr("In the dream... Cream isn't here.\\| For the first",
           "time in weeks, nothing is breathing behind you.")
    c.me("\"(...It's quiet.\\| I hate how much I like it.)\"")


def t_mariah(c):
    c.narr("Every piece of metal on you is magnetized.",
           "Cream could erase all of it.\\| All of it.")

    def yes(c):
        c.anim("erase1", 0)
        for i in (1, 2, 3, 4):
            c.kill(i)
        c.hurt(0, 30)
        c.hurt_actor(CREAM, 20, V["tmp"])
        c.narr("Zippers, buttons, coins... and the flesh they",
               "were pressing into.\\| Clean round holes.",
               "The car and the drums went with them.")
        c.say("Mariah", "\"Wh-What kind of person does that to",
              "themselves?!\"")
    c.choose("Erase the metal", "No", yes, lambda c: None, 6, -2)


def t_alessi(c):
    c.narr("Alessi is standing on solid ground.\\| For now.")

    def yes(c):
        c.anim("erase2", 1)
        c.hurt(1, 50)
        c.narr("Cream ate the ground under him.\\| He fell into",
               "the hole up to his waist...\\| Then Cream ate the",
               "edge of the hole.")
        c.say("Alessi", "\"AAAAH! My legs! Where are my LEGS?!\"")
    c.choose("Eat the ground", "No", yes, lambda c: None, 5, -2)


def t_darby(c):
    c.narr("D'Arby keeps the souls he wins in poker chips.",
           "Cream could eat the table.\\| And the hand on it.")

    def yes(c):
        c.anim("bite", 0)
        c.hurt(0, 40)
        c.narr("The cards vanished. The table vanished.",
               "D'Arby's fingers went with them.")
        c.say("D'Arby", "\"...That is NOT how the game is played!\"")
        c.me("\"Then you shouldn't have played with me.\"")
    c.choose("Eat the game", "Play fair", yes, lambda c: None, 5, -2)


def t_pet_shop(c):
    c.narr("Ice missiles are coming.\\| Cream opened wide.")

    def yes(c):
        for i in (1, 2, 3, 4, 5):
            c.anim("swallow", i)
            c.kill(i)
        c.anim("bite", 0)
        c.hurt(0, 30)
        c.narr("It swallowed every missile...\\| then caught the",
               "falcon by one wing.\\| A few feathers drifted down.")
    c.choose("Eat everything", "Just defend", yes, lambda c: None, 4, -1)


def t_vanilla(c):
    c.narr("Two voids are rolling through the same mansion.",
           "Neither of you can see.\\| Both of you are hungry.")
    c.narr("...But only one of you is a vampire.")

    def yes(c):
        c.anim("horizon", 0)
        c.shake(9, 12)
        c.narr("GAON GAON GAON.\\| Cream ate the outer wall, the",
               "next wall, the shutters...\\| until a beam of",
               "daylight fell across the hall.")
        c.hurt(0, 60)
        c.say("Vanilla Ice", "\"GAAAAAAAH!!\\| THE SUN!\\| You eat a hole in",
              "Lord DIO's house to burn ME?!\"")
        c.me("\"Your Cream made the first holes.\\| I just",
             "finished the job.\"")
    c.choose("Eat a path to the sun", "Fight void to void", yes,
             lambda c: (c.anim("dark", 0), c.hurt(0, 25), c.hurt_actor(CREAM, 25, V["tmp"]),
                        c.narr("The two spheres grazed each other.",
                               "Both of you lost something you'll never get back.")), 5, 3)


def t_dio(c):
    c.narr("DIO is laughing.\\| Cream is shaking.\\| Not with",
           "fear... with appetite.")

    def yes(c):
        for i in (1, 2, 3, 4):
            c.kill(i)
        c.anim("bite", 0)
        c.hurt(0, 12)
        c.narr("Cream bit off DIO's arm at the shoulder.",
               "DIO grew it back, still laughing.")
        c.say("DIO", "\"WRYYY! Delicious, isn't it?\\| Come, then!\\|",
              "Eat me until one of us is empty!\"")
    c.choose("Eat DIO", "Hold it back", yes, lambda c: None, 6, -2)


def t_hol_horse(c):
    c.narr("Emperor's bullets curve in the air.\\| Cream",
           "opened its mouth in their path.")

    def yes(c):
        c.anim("swallow", 0)
        c.hurt(0, 40)
        c.narr("The bullets never came out.\\| The next thing Cream",
               "swallowed was Hol Horse's hat...\\| and a strip of",
               "scalp under it.")
        c.say("Hol Horse", "\"MY HAIR!\\| What's WRONG with you?!\"")
    c.choose("Swallow the bullets", "Dodge", yes, lambda c: None, 4, -1)


def t_geb(c):
    c.narr("N'Doul is listening for footsteps.\\| The void",
           "makes no sound at all.")

    def yes(c):
        c.anim("sphere", 0)
        c.hurt(0, 50)
        c.narr("The sphere rolled along the water claw back to",
               "its master, erasing the sand in a straight line.",
               "Then it reached his cane.\\| Then his hand.")
    c.choose("Follow the water", "Wait", yes, lambda c: None, 4, -1)


def t_anubis(c):
    c.narr("The sword is the Stand.\\| The man holding it",
           "is just a sheath.")

    def yes(c):
        c.anim("bite", 0)
        c.hurt(0, 70)
        c.narr("Cream bit the blade in half.\\| And the hand",
               "holding it.\\| The barber fell to his knees,",
               "staring at his wrist.")
        c.me("\"(He's free now.\\| Mostly.)\"")
    c.choose("Eat the sword", "Not the hand", yes, lambda c: None, 5, -2)


def t_midler(c):
    c.narr("High Priestess bares a mouthful of teeth.",
           "Cream bares a bigger one.")

    def yes(c):
        c.anim("bite", 0)
        c.hurt(0, 40)
        c.narr("Teeth against teeth.\\| Cream won.\\| It spat out",
               "a mouthful of Stand fragments like broken glass.")
    c.choose("Bite back", "No", yes, lambda c: None, 3, -1)


def t_cameo(c):
    c.narr("It looks like Abdul.\\| It speaks like Abdul.",
           "Cream doesn't care what it looks like.")

    def yes(c):
        c.anim("erase2", 0)
        c.hurt(0, 50)
        c.narr("Cream erased the fake Abdul's face first.",
               "On purpose.")
        c.me("\"(...Why did that feel good?)\"")
    c.choose("Erase his face", "No", yes, lambda c: None, 5, -2)


def t_fleshbud(c):
    c.narr("DIO's flesh bud is in Kakyoin's forehead.",
           "Cream could take it out.\\| With a spoonful of skull.")

    def yes(c):
        c.anim("bite", 0)
        c.hurt(0, 50)
        c.narr("GAON.\\| The flesh bud was gone...\\| along with a",
               "perfect circle of skin and bone.",
               "Kakyoin will have a dent there forever.")
        c.me("\"...You're welcome.\"")
    c.choose("Scoop it out", "Let Jotaro do it", yes, lambda c: None, 7, -3)


def t_fleshbud_pol(c):
    c.narr("Polnareff's flesh bud is twitching.\\| Cream",
           "is twitching too.")

    def yes(c):
        for i in range(7):
            c.kill(i)
        c.anim("bite", 7)
        c.hurt(7, 50)
        c.narr("Cream ate every afterimage of Silver Chariot...",
               "and a lock of Polnareff's tower of hair.")
        c.say("Polnareff", "\"...Mon...\\| ...cheveux...\"")
    c.choose("Eat the afterimages", "No", yes, lambda c: None, 3, -1)


def t_forever(c):
    c.narr("The ship IS the Stand.\\| Cream is starving.")

    def yes(c):
        c.kill(1); c.kill(2)
        c.anim("dark", 0)
        c.hurt(0, 40)
        c.narr("Cream ate pipes, the hydrant, a propeller...",
               "The ape screamed like the ship was its body.",
               "Because it was.")
    c.choose("Eat the ship", "We're on the ship", yes, lambda c: None, 4, -1)


def t_dan(c):
    c.narr("Steely Dan is smiling.\\| He thinks he's safe.")

    def yes(c):
        c.anim("bite", 0)
        c.hurt(0, 50)
        c.narr("Cream bit his smile off.\\| The rest of the",
               "face stayed, mostly.")
        c.say("Steely Dan", "\"Hhhfff... hhfff...!!\"")
    c.choose("Take the smile", "Let Jotaro handle it", yes, lambda c: None, 5, -1)


def t_joey(c):
    c.narr("The dolls are coming.\\| Cream loves dolls.")

    def yes(c):
        for i in (1, 2, 3):
            c.anim("bite", i)
            c.kill(i)
        c.narr("Cream ate the dolls head first.\\| You kept the",
               "rest...\\| no.\\| There was no rest.")
    c.choose("Eat the dolls", "No", yes, lambda c: None, 3, -1)


BOSS_TRICKS = [
    ([87], t_tower), ([89], t_polnareff), ([96], t_dark_blue_moon), ([110], t_ebony_devil),
    ([112], t_rubber_soul), ([117], t_j_geil), ([131], t_empress), ([132], t_wheel),
    ([134], t_justice), ([135], t_lovers), ([136], t_sun), ([138], t_death13),
    ([141], t_mariah), ([142], t_alessi), ([155, 59], t_darby), ([143], t_pet_shop),
    ([144, 212, 49, 54], t_vanilla), ([145, 147, 150], t_dio), ([162], t_hol_horse),
    ([33], t_geb), ([39, 40], t_anubis), ([29], t_midler), ([27], t_cameo),
    ([86], t_fleshbud), ([94], t_fleshbud_pol), ([104], t_forever), ([221], t_dan),
    ([109], t_joey),
]


# =============================================================== switch skills

def scatter(boss):
    c = B()
    c.switch(SW["scatter"], False)
    c.me("\"One by one...\\| I'll scatter you all into the",
         "dark space.\"")
    if boss:
        c.anim("horizon", -1)
        for i in range(8):
            c.hurt(i, 15)
        c.narr("The void gnawed at everything in front of you.",
               "...Something here is too big to swallow whole.")
        return c.list
    c.var(V["count"], 0, 0, 0)
    for i in range(8):
        c.var(V["tmp"], 0, 8, i, 0)            # HP
        c.var(V["tmp2"], 0, 8, i, 2)           # max HP
        c.var(V["tmp2"], 4, 0, 4)
        c.if_var(V["tmp"], 3, 0)
        c.if_var(V["tmp"], 2, V["tmp2"], is_var=True)
        c.anim("dark", i)
        c.kill(i)
        c.var(V["count"], 1, 0, 1)
        c.end_if()
        c.end_if()
    c.if_var(V["count"], 0, 0, has_else=True)
    c.narr("Nothing was weak enough yet.\\| Cream closed its",
           "mouth, disappointed.")
    c.else_()
    c.narr("GAON.\\| Whatever was weak is simply not here",
           "anymore.\\| Not a drop of blood was left.")
    void_add(c, V, 2)
    c.end_if()
    return c.list


def offering():
    c = B()
    c.switch(SW["offering"], False)
    c.me("\"Cream.\\| Eat.\"")
    c.se("Bite")
    c.flash(RED, 31, 8)
    c.shake(5, 6)
    c.hurt_actor(CREAM, 35, V["tmp"])
    c.add(10470, [1, CREAM, 0, 0, 999])
    c.narr("Cream bit into its own user.\\| You felt the",
           "piece of you go somewhere very far away...",
           "and the power came flooding back.")
    c.if_var(V["void"], 1, 60)
    c.me("\"Hahaha...\\| More.\\| I have more to give.\"")
    c.end_if()
    void_add(c, V, 5)
    return c.list


SWITCH_SKILLS = [   # key, name, description, sp, level, message
    ("scatter", "Scatter into Darkness", "Executes every enemy at 25% HP or less.", 18, 10,
     "%S opened the dark space!"),
    ("offering", "Blood Offering", "Feeds Cream your flesh: -35% max HP, full SP.", 0, 25,
     "%S offered their flesh to Cream!"),
]
SW = {}


def add_switch_skills(db):
    skills = db.find("skills")
    tmpl = [s for s in skills if s.get("id") == "0612"][0]          # Ride: a switch skill
    sws = db.find("switches")
    ids = {}
    for key, name, desc, sp, level, msg in SWITCH_SKILLS:
        SW[key] = len(sws) + 1
        ET.SubElement(ET.SubElement(sws, "Switch", id=f"{SW[key]:04d}"), "name").text = f"Cream {key}"
        s = copy.deepcopy(tmpl)
        sid = len(skills) + 1
        s.set("id", f"{sid:04d}")
        for tag, val in (("name", name), ("description", desc), ("using_message1", msg),
                         ("sp_cost", sp), ("switch_id", SW[key]), ("occasion_field", "F"),
                         ("occasion_battle", "T")):
            s.find(tag).text = str(val)
        skills.append(s)
        ids[key] = (sid, level)
    actor = [a for a in db.find("actors") if a.get("id") == f"{CREAM:04d}"][0]
    lst = actor.find("skills")
    items = list(lst)
    for key, (sid, level) in ids.items():
        l = copy.deepcopy(items[0])
        l.find("level").text = str(level)
        l.find("skill_id").text = str(sid)
        items.append(l)
    items.sort(key=lambda l: int(l.findtext("level")))
    for e in list(lst):
        lst.remove(e)
    for k, l in enumerate(items, 1):
        l.set("id", f"{k:04d}")
        lst.append(l)
    return ids


def switch_page(page_id, sw, cmds):
    pg = troop_page(page_id, cmds, turn=(0, 0))
    cond = pg.find("condition")[0]
    flags = cond.find("flags")[0]
    flags.find("turn").text = "F"
    flags.find("switch_a").text = "T"
    cond.find("switch_a_id").text = str(sw)
    return pg


# =============================================================== main

def patch_db(db, stats):
    anims = db.find("animations")
    for key, name, fn, pos, scope in ANIMS:
        aid = len(anims) + 1
        frames, timings = fn()
        anims.append(anim_xml(aid, name, frames, timings, pos, scope))
        A[key] = aid
    stats["animations"] = f"{min(A.values())}-{max(A.values())}"

    actor = [a for a in db.find("actors") if a.get("id") == f"{CREAM:04d}"][0]
    actor.find("unarmed_animation").text = str(A["strike"])      # no more karate chop
    learned = {int(l.findtext("skill_id")) for l in actor.find("skills")}
    for s in db.find("skills"):
        if int(s.get("id")) in learned and s.findtext("name") in SKILL_ANIMS:
            s.find("animation_id").text = str(A[SKILL_ANIMS[s.findtext("name")]])
            stats["skills animated"] = stats.get("skills animated", 0) + 1

    names = {v.findtext("name"): int(v.get("id")) for v in db.find("variables")}
    V["void"] = names["Cream void"]
    vars_el = db.find("variables")
    for k in ("tmp", "tmp2", "count"):
        V[k] = len(vars_el) + 1
        ET.SubElement(ET.SubElement(vars_el, "Variable", id=f"{V[k]:04d}"), "name").text = f"Cream battle {k}"
    stats["switch skills"] = add_switch_skills(db)

    bosses = {tid for ids, _ in BOSS_TRICKS for tid in ids} | {11, 46, 75, 78, 80, 157}
    tricks = {tid: fn for ids, fn in BOSS_TRICKS for tid in ids}
    for tr in db.find("troops"):
        if not tr.findtext("name"):
            continue
        tid = int(tr.get("id"))
        pages = tr.find("pages")
        pages.append(switch_page(len(pages) + 1, SW["scatter"], scatter(tid in bosses)))
        pages.append(switch_page(len(pages) + 1, SW["offering"], offering()))
        if tid in tricks:
            c = B()
            c.if_var(GATE[0], 0, GATE[1])
            c.if_in_party(CREAM)
            c.se("Darkness1")
            tricks[tid](c)
            c.end_if()
            c.end_if()
            pages.append(troop_page(len(pages) + 1, c.list, turn=(0, 1)))
            stats["boss tricks"] = stats.get("boss tricks", 0) + 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game")
    ap.add_argument("--lcf2xml", required=True)
    a = ap.parse_args()
    draw_cells(a.game)
    stats = {}
    with tempfile.TemporaryDirectory() as tmp:
        def conv(path):
            subprocess.run([a.lcf2xml, path], cwd=tmp, check=True, capture_output=True)
        conv(os.path.join(a.game, "RPG_RT.ldb"))
        edb = os.path.join(tmp, "RPG_RT.edb")
        tree = ET.parse(edb)
        patch_db(tree.getroot()[0], stats)
        tree.write(edb, encoding="utf-8", xml_declaration=True)
        conv(edb)
        shutil.copy(os.path.join(tmp, "RPG_RT.ldb"), os.path.join(a.game, "RPG_RT.ldb"))
    print(stats)


if __name__ == "__main__":
    main()
