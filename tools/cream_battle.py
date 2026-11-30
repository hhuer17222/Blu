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
  * Battle/cream-fx.png: cells taken from the game's battle sheets (see
    draw_cells), plus peeking eyes, the erased path and debris.
  * Eleven battle animations built from the game's own art (darkness, skull,
    GAON, slash streaks, blood, a toothed maw), one per kind of Cream attack.
    The normal attack is Cream's karate chop: a knife-hand coming straight down.
  * Two skills that run battle events (switch skills):
      Scatter into Darkness (lv 10): executes every enemy at 25% HP or less;
        on bosses it only gnaws 15% of what they have left.
      Blood Offering (lv 25): Cream bites into its own user: -35% max HP,
        SP fully restored.
  * Situations: the fight's own conditions trigger what Cream would do there
    (the sphere chases snipers out of reach, drinks the sea around a drowning
    user, eats every mirror, two blind voids duel, time stop can't touch the
    void...), every few turns or once when the user is badly hurt.
  * Finishers: 20 secondary villains don't just faint. When the battle is won
    and the Cream user is in the party, Cream ends them -- split, swallowed or
    erased -- right after the fight (in the map event that started it).
None of this moves the Void: only the player's choices at key story moments
do (see cream_mod.py).

Usage: python3 tools/cream_battle.py GAME_DIR --lcf2xml path/to/lcf2xml
"""
import argparse
import glob
import math
import copy
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw

from neet_assets import KEY, save_indexed, open_keyed, normalise_key
from neet_mod import Story, make_cmd, troop_page, cmd_tuple, shifted
from cream_mod import GATE, CREAM, set_flags

FX = "cream-fx"
CELL = 96
ACT_JOSEPH, ACT_POLNAREFF, ACT_KAKYOIN, ACT_ABDUL = 2, 5, 4, 3


# =============================================================== graphic
# One sheet (Battle/cream-fx.png) built from the game's own battle art:
#   ankoku.png   purple darkness: orb, blobs, ring, bursts, tendrils, skull
#                (Cream has a skull face)
#   gaon.png     the "GAON" lettering (Cream's sound in the manga), + a red copy
#   blade2/bladed1.png  slash streaks: the vertical one is Cream's karate chop
#   wildbite.png red blood bursts and drops (Wildhearts' bite)
#   etc purple.png      a black maw lined with teeth
#   dageki.png   white impact star
# Only the peeking eyes, the erased-path streak and the debris are drawn here.

VOID = (16, 0, 24)
RIM = (96, 16, 128)
RIM2 = (176, 48, 200)
TEETH = (236, 232, 214)
BLOOD = (150, 6, 18)
BLOOD2 = (210, 24, 30)

C_GAON = 0                  # 0-2: GAON letterings
C_GAON_RED = 3
C_ORB, C_BLOB, C_BLOB2, C_RAGGED, C_RING = 4, 5, 6, 7, 8
C_SKULL, C_SKULL_OPEN, C_BURST, C_BURST_S, C_TENDRILS = 9, 10, 11, 12, 13
C_MAW, C_CHOP, C_CHOP_THIN, C_SLASH = 14, 15, 16, 17
C_BLOOD, C_BLOOD_S, C_DROP, C_STAR = 18, 19, 20, 21
C_EYES, C_STREAK, C_DEBRIS = 22, 23, 24
SOURCES = {C_ORB: ("ankoku", 13), C_BLOB: ("ankoku", 10), C_BLOB2: ("ankoku", 11),
           C_RAGGED: ("ankoku", 12), C_RING: ("ankoku", 6), C_SKULL: ("ankoku", 7),
           C_SKULL_OPEN: ("ankoku", 8), C_BURST: ("ankoku", 5), C_BURST_S: ("ankoku", 2),
           C_TENDRILS: ("ankoku", 9), C_MAW: ("etc purple", 12), C_CHOP: ("blade2", 9),
           C_CHOP_THIN: ("bladed1", 8), C_SLASH: ("bladed1", 2), C_BLOOD: ("wildbite", 7),
           C_BLOOD_S: ("wildbite", 6), C_DROP: ("wildbite", 2), C_STAR: ("dageki", 6)}


def cell_box(i):
    return (i % 5) * CELL, (i // 5) * CELL


def draw_cells(game):
    def sheet_of(name):
        im, key = open_keyed(os.path.join(game, "Battle", name + ".png"))
        return normalise_key(im, key)
    src = {n: sheet_of(n) for n in ("gaon", "ankoku", "dageki", "blade2", "bladed1", "wildbite", "etc purple")}
    out = Image.new("RGB", (480, 480), KEY)
    out.paste(src["gaon"].crop((0, 0, 288, 96)), (0, 0))
    for dst, (name, idx) in SOURCES.items():
        cols = src[name].width // CELL
        x, y = (idx % cols) * CELL, (idx // cols) * CELL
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
    return (cid, x, y, zoom, max(0, min(100, trans)))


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


BLACK, RED, PURPLE, WHITE = (0, 0, 0), (31, 0, 2), (12, 0, 18), (31, 31, 31)


def fade(cells_fn, n):
    return [cells_fn(k, lerp(0, 100, k, n)) for k in range(n)]


def chop(f, x=0, big=1.0, skull=True):
    """Cream's karate chop: the skull rears up, the knife-hand comes straight
    down in a white streak, impact, blood."""
    for k in range(3):
        cells = [cell(C_SKULL, x - 30, -70, 120 * big, lerp(70, 30, k, 3))] if skull else []
        cells.append(cell(C_CHOP_THIN, x, -90 + k * 10, 160 * big, lerp(60, 20, k, 3)))
        f.append(cells)
    for k in range(3):
        f.append(([cell(C_SKULL, x - 30, -70, 120 * big, 40)] if skull else []) +
                 [cell(C_CHOP, x, lerp(-60, 0, k, 3), 200 * big)])
    f.append([cell(C_CHOP, x, 0, 220 * big, 30), cell(C_STAR, x, 10, 160 * big), cell(C_BLOOD_S, x, 10, 140 * big)])
    f.append([cell(C_CHOP, x, 0, 220 * big, 70), cell(C_STAR, x, 10, 200 * big, 30), cell(C_BLOOD, x, 10, 160 * big)])
    return 7          # frame of the impact


def a_strike():
    """Normal attack: Cream's karate chop."""
    f = []
    hit = chop(f)
    f += fade(lambda k, t: [cell(C_BLOOD, 0, 10, 160, t), cell(C_DROP, 16, 14 + k * 6, 120, t),
                            cell(C_DROP, -14, 10 + k * 5, 90, t)], 5)
    return f, [(1, "Breath", 0, BLACK, 0, 0), (4, "Sword2", 0, BLACK, 0, 0),
               (hit, "Blow3", 1, RED, 24, 1)]


def a_bite():
    """The skull screams, the toothed maw snaps shut on the foe."""
    f = [[cell(C_SKULL_OPEN, 0, -40, lerp(100, 190, k, 3), lerp(60, 0, k, 3))] for k in range(3)]
    f += [[cell(C_MAW, 0, 0, lerp(60, 170, k, 4), lerp(40, 0, k, 4)), cell(C_SKULL_OPEN, 0, -60, 190, 40)]
          for k in range(4)]
    f += [[cell(C_MAW, 0, 0, 150), cell(C_BLOOD, 0, 0, 180), cell(C_STAR, 0, 0, 180)]]
    f += fade(lambda k, t: [cell(C_BLOOD, 0, 0, 190, t), cell(C_DROP, -24, 10 + k * 6, 120, t),
                            cell(C_DROP, 26, 4 + k * 7, 100, t), cell(C_GAON_RED, 36, -50, 110, t)], 8)
    return f, [(1, "Breath", 0, BLACK, 0, 0), (8, "Bite", 1, RED, 31, 1), (9, "gaon", 0, BLACK, 0, 0)]


def hole(f, x, y, size, gaon=C_GAON, blood=False):
    """One erasure: a void opens on the spot, chews outward, and leaves a
    perfectly round hole with debris drifting out of it."""
    for k in range(3):
        f.append([cell(C_ORB, x, y, lerp(30, 160, k, 3) * size)])
    f.append([cell(C_RAGGED, x, y, 140 * size), cell(C_ORB, x, y, 170 * size)])
    f.append([cell(C_RAGGED, x, y, 170 * size, 30), cell(C_ORB, x, y, 170 * size), cell(gaon, x + 20, y - 60, 120)])
    tail = [cell(C_RING, x, y, 150 * size, 40), cell(gaon, x + 20, y - 60, 120, 40)]
    if blood:
        tail.append(cell(C_BLOOD_S, x, y, 140 * size))
    f.append(tail)


def a_erase1():
    """Erasure: one bite of nothing, right on the foe."""
    f = []
    hole(f, 0, 0, 1.0)
    f += fade(lambda k, t: [cell(C_RING, 0, 0, lerp(150, 200, k, 6), lerp(40, 100, k, 6)),
                            cell(C_DEBRIS, lerp(0, 20, k, 6), lerp(0, -30, k, 6), lerp(100, 160, k, 6), t),
                            cell(C_GAON, 20, -60, 120, t)], 6)
    return f, [(1, "Darkness1", 0, BLACK, 0, 0), (5, "gaon", 1, PURPLE, 31, 0)]


def a_erase2():
    """Erasure II: three bites, one after the other, each deeper."""
    f = []
    for i, (x, y) in enumerate(((-40, -30), (40, 10), (0, 40))):
        hole(f, x, y, 0.8 + i * 0.15, gaon=C_GAON + i, blood=i == 2)
    f += fade(lambda k, t: [cell(C_RING, -40, -30, 120, lerp(40, 100, k, 6)), cell(C_RING, 40, 10, 130, lerp(40, 100, k, 6)),
                            cell(C_BLOOD, 0, 40, 160, t), cell(C_DEBRIS, 0, 0, lerp(120, 220, k, 6), t),
                            cell(C_DROP, 10, 50 + k * 6, 110, t)], 6)
    return f, [(1, "Darkness1", 0, BLACK, 0, 0), (5, "gaon", 1, PURPLE, 24, 0), (7, "Darkness1", 0, BLACK, 0, 0),
               (11, "gaon", 1, PURPLE, 28, 0), (13, "Darkness2", 0, BLACK, 0, 0),
               (17, "gaon", 1, RED, 31, 1), (18, "Bite", 0, BLACK, 0, 0)]


def a_erase3():
    """Total Erasure: the skull looms, the void swells over the whole foe,
    tendrils claw out of it, and three GAONs ring out."""
    f = [[cell(C_SKULL, 0, -80, lerp(80, 200, k, 4), lerp(80, 20, k, 4))] for k in range(4)]
    for k in range(6):
        f.append([cell(C_SKULL, 0, -80, 200, lerp(20, 90, k, 6)), cell(C_ORB, 0, 0, lerp(60, 380, k, 6))])
    for k in range(6):
        f.append([cell(C_BLOB2, 0, 0, 300), cell(C_ORB, 0, 0, 380),
                  cell(C_TENDRILS, -110, -40, 150, 30), cell(C_TENDRILS, 110, -40, 150, 30),
                  cell(C_GAON + (k // 2), (k // 2) * 50 - 50, -90, 130)])
    f.append([cell(C_RAGGED, 0, 0, 340), cell(C_BLOOD, 0, 0, 240), cell(C_STAR, 0, 0, 220), cell(C_GAON_RED, 0, -90, 170)])
    f += fade(lambda k, t: [cell(C_RING, 0, 0, lerp(250, 450, k, 7), t), cell(C_BLOOD, 0, 0, 240, t),
                            cell(C_DEBRIS, 0, 0, lerp(200, 320, k, 7), t), cell(C_GAON_RED, 0, -90, 170, t)], 7)
    return f, [(1, "Darkness5", 0, BLACK, 0, 0), (5, "Darkness6", 2, BLACK, 20, 0), (11, "gaon", 0, BLACK, 0, 1),
               (13, "gaon", 0, BLACK, 0, 1), (15, "gaon", 0, BLACK, 0, 1), (17, "Collapse2", 2, RED, 31, 2)]


def a_swallow():
    """Swallow Whole: the maw takes the foe in, then its life drips back
    down to the user."""
    f = [[cell(C_SKULL_OPEN, 0, -10, lerp(80, 260, k, 5), lerp(70, 0, k, 5))] for k in range(5)]
    f += [[cell(C_MAW, 0, 20, lerp(120, 240, k, 3)), cell(C_SKULL_OPEN, 0, -30, 260, 40)] for k in range(3)]
    f += [[cell(C_BLOB2, 0, 0, lerp(220, 0, k, 6)), cell(C_SKULL, 0, -10, lerp(240, 120, k, 6), lerp(0, 100, k, 6)),
           cell(C_BLOOD_S, 0, 0, 150, lerp(0, 100, k, 6))] for k in range(6)]
    for k in range(8):                       # life flowing down toward the party
        f.append([cell(C_DROP, -30 + 10 * (k % 3), lerp(0, 150, k, 8), 110),
                  cell(C_DROP, 20, lerp(-20, 130, k, 8), 90), cell(C_DROP, -5, lerp(-40, 110, k, 8), 100),
                  cell(C_GAON_RED, 0, -40, 140, lerp(0, 100, k, 8))])
    return f, [(1, "Absorb1", 0, BLACK, 0, 0), (6, "Bite", 2, PURPLE, 31, 1), (9, "gaon", 0, BLACK, 0, 0),
               (15, "Absorb2", 0, BLACK, 0, 0)]


def a_spit():
    """Spit Out: the skull spits a hail of debris and bone at the foe."""
    f = [[cell(C_SKULL_OPEN, -170, 0, lerp(60, 140, k, 3), lerp(60, 0, k, 3))] for k in range(3)]
    for k in range(10):
        x = lerp(-150, 0, k % 5, 5)
        wave = k // 5
        f.append([cell(C_SKULL_OPEN, -170, 0, 140, 30 + wave * 30),
                  cell(C_DEBRIS, x, -30 + wave * 40, 130), cell(C_BURST_S, x - 30, 20 - wave * 30, 180),
                  cell(C_DROP, x + 20, wave * 20, 120), cell(C_DEBRIS, x - 50, 30, 100)])
    f += fade(lambda k, t: [cell(C_BLOOD, 0, 0, 180, t), cell(C_BURST, 0, 0, lerp(160, 260, k, 6), t),
                            cell(C_DEBRIS, 0, 0, lerp(140, 240, k, 6), t), cell(C_STAR, 0, 0, 170, t)], 6)
    return f, [(1, "Breath", 0, BLACK, 0, 0), (4, "Blow3", 0, BLACK, 0, 0), (9, "Blow4", 0, BLACK, 0, 1),
               (14, "Blow6", 1, RED, 26, 1)]


def a_dark_space():
    """Dark Space: a doorway of nothing opens, the skull inside bites."""
    f = [[cell(C_ORB, 0, 0, lerp(40, 420, k, 8))] for k in range(8)]
    f += [[cell(C_RAGGED, 0, 0, lerp(200, 320, k, 4)), cell(C_SKULL_OPEN, 0, -20, 150, lerp(60, 0, k, 4))]
          for k in range(4)]
    f += [[cell(C_RAGGED, 0, 0, 320), cell(C_MAW, 0, 0, 220), cell(C_BLOOD, 0, 0, 220)]]
    f += fade(lambda k, t: [cell(C_RAGGED, 0, 0, 320, t), cell(C_RING, 0, 0, lerp(150, 400, k, 7), t),
                            cell(C_BLOOD, 0, 10, 200, t), cell(C_GAON_RED, 0, -70, 150, t)], 7)
    return f, [(1, "Darkness5", 0, BLACK, 0, 0), (9, "gaon", 2, PURPLE, 31, 2), (13, "Bite", 1, RED, 31, 0),
               (14, "Collapse2", 0, BLACK, 0, 0)]


def a_sphere():
    """Void Sphere: the user peeks out, aims, and the sphere rolls through,
    erasing a straight tunnel."""
    f = [[cell(C_EYES, -170, 0, 110, lerp(80, 0, k, 4))] for k in range(4)]
    f += [[cell(C_EYES, -170, 0, 110)]] * 2
    n = 9
    for k in range(n):
        x = lerp(-170, 170, k, n)
        f.append([cell(C_STREAK, x - 80, 0, 130, 30), cell(C_STREAK, x - 170, 0, 130, 50), cell(C_ORB, x, 0, 240)] +
                 ([cell(C_BLOOD, 0, 0, 180), cell(C_STAR, 0, 0, 160)] if abs(x) < 50 else []))
    f += fade(lambda k, t: [cell(C_STREAK, -80, 0, 200, lerp(30, 100, k, 6)), cell(C_STREAK, 80, 0, 200, lerp(30, 100, k, 6)),
                            cell(C_BLOOD_S, 0, 0, 170, t), cell(C_GAON, 0, -56, 130, t),
                            cell(C_DEBRIS, 0, 0, lerp(120, 220, k, 6), t)], 6)
    return f, [(1, "Breath", 0, BLACK, 0, 0), (7, "Darkness2", 0, BLACK, 0, 0), (11, "gaon", 1, PURPLE, 31, 2)]


def a_horizon():
    """Event Horizon: the void swallows the whole field; skulls drift in it."""
    f = []
    for k in range(14):
        cells = [cell(C_ORB, 0, 0, lerp(0, 420, k, 14))]
        if k > 4:
            cells += [cell(C_TENDRILS, -150, -60, 160, 20), cell(C_TENDRILS, 150, -60, 160, 20)]
        if k > 7:
            cells.append(cell(C_RING, 0, 0, lerp(200, 500, k - 8, 6), lerp(0, 80, k - 8, 6)))
            cells += [cell(C_SKULL, -110 + (k - 8) * 6, -10 - (k - 8) * 5, 90, 40),
                      cell(C_SKULL, 100 - (k - 8) * 5, 30 - (k - 8) * 6, 80, 50)]
        f.append(cells)
    f += fade(lambda k, t: [cell(C_BLOB2, -120, 0, 260, t), cell(C_BLOB2, 120, 0, 260, t),
                            cell(C_ORB, 0, 0, 420, t), cell(C_BLOOD, -80, 20, 200, t), cell(C_BLOOD, 90, -10, 180, t),
                            cell(C_GAON_RED, 0, 0, 220, t)], 7)
    return f, [(1, "Darkness6", 0, BLACK, 0, 0), (8, "gaon", 2, PURPLE, 31, 2), (15, "Collapse2", 2, RED, 24, 2)]


def a_black_hole():
    """Black Hole (all foes): a hole opens over the field and drags in."""
    f = []
    for k in range(10):
        f.append([cell(C_ORB, 0, -10, lerp(20, 300, k, 10)),
                  cell(C_RING, 0, -10, lerp(450, 200, k, 10), 40)])
    for k in range(6):
        f.append([cell(C_ORB, 0, -10, 300), cell(C_BLOB2, -120, 10, lerp(160, 60, k, 6), 20),
                  cell(C_BLOB2, 120, 10, lerp(160, 60, k, 6), 20), cell(C_DEBRIS, lerp(-140, 0, k, 6), 20, 120),
                  cell(C_DEBRIS, lerp(140, 0, k, 6), -20, 120), cell(C_GAON + k % 3, 0, -90, 130)])
    f += fade(lambda k, t: [cell(C_ORB, 0, -10, lerp(300, 0, k, 6)), cell(C_BLOOD_S, -100, 0, 150, t),
                            cell(C_BLOOD_S, 100, 10, 150, t)], 6)
    return f, [(1, "Darkness2", 0, BLACK, 0, 0), (8, "Absorb1", 0, BLACK, 0, 0), (11, "gaon", 2, PURPLE, 26, 1),
               (17, "Collapse1", 0, BLACK, 0, 0)]


def a_supernova():
    """Supernova (all foes): the void swells, then bursts outward; skulls
    and blood rain on everything."""
    f = [[cell(C_SKULL_OPEN, 0, -40, lerp(80, 240, k, 4), lerp(70, 10, k, 4))] for k in range(4)]
    for k in range(6):
        f.append([cell(C_ORB, 0, 0, lerp(80, 360, k, 6)), cell(C_SKULL_OPEN, 0, -40, 240, lerp(10, 80, k, 6))])
    for k in range(6):
        r = lerp(60, 200, k, 6)
        f.append([cell(C_RING, 0, 0, lerp(300, 600, k, 6), lerp(0, 70, k, 6)),
                  cell(C_RAGGED, -r, 0, 180), cell(C_RAGGED, r, 0, 180), cell(C_BLOB2, 0, -r * 0.5, 170),
                  cell(C_BLOOD, -r, 10, 170), cell(C_BLOOD, r, -10, 170), cell(C_GAON_RED, 0, -60, 200)])
    f += fade(lambda k, t: [cell(C_DEBRIS, -150, 0, 200, t), cell(C_DEBRIS, 150, 0, 200, t),
                            cell(C_SKULL, -80, -30, 90, max(t, 40)), cell(C_SKULL, 90, 20, 80, max(t, 50)),
                            cell(C_GAON_RED, 0, -60, 200, t)], 7)
    return f, [(1, "Darkness5", 0, BLACK, 0, 0), (5, "Darkness6", 2, BLACK, 24, 0), (11, "gaon", 2, RED, 31, 2),
               (12, "Collapse2", 0, BLACK, 0, 2), (14, "Explosion2", 0, BLACK, 0, 1)]


def a_into():
    f = [[cell(C_SKULL, 0, -10, lerp(160, 110, k, 4), lerp(60, 0, k, 4))] for k in range(4)]
    f += [[cell(C_MAW, 0, 0, lerp(200, 120, k, 2))] for k in range(2)]
    f += [[cell(C_ORB, 0, 0, lerp(220, 0, k, 8)), cell(C_SKULL, 0, -10, 110, lerp(0, 100, k, 8))] for k in range(8)]
    return f, [(1, "Absorb2", 0, BLACK, 0, 0), (5, "Bite", 0, BLACK, 0, 0), (7, "gaon", 2, PURPLE, 20, 0)]


ANIMS = [   # (key, name, builder, position, scope)
    ("strike", "Cream: Chop", a_strike, 1, 0),
    ("bite", "Cream: Bite", a_bite, 1, 0),
    ("erase1", "Cream: Erase", a_erase1, 1, 0),
    ("erase2", "Cream: Erase II", a_erase2, 1, 0),
    ("erase3", "Cream: Erase III", a_erase3, 1, 0),
    ("swallow", "Cream: Swallow", a_swallow, 1, 0),
    ("spit", "Cream: Spit", a_spit, 1, 0),
    ("dark", "Cream: Dark Space", a_dark_space, 1, 0),
    ("sphere", "Cream: Sphere", a_sphere, 1, 0),
    ("horizon", "Cream: Horizon", a_horizon, 1, 1),
    ("into", "Cream: Into", a_into, 1, 0),
    ("blackhole", "Cream: Black Hole", a_black_hole, 1, 1),
    ("supernova", "Cream: Supernova", a_supernova, 1, 1),
]


SKILL_ANIMS = {"Black Hole": "blackhole", "Supernova": "supernova","Void Bite": "bite", "Erasure": "erase1", "Erasure II": "erase2",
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


A = {}     # animation key -> id
V = {}     # Cream variables (void, tmp, tmp2, count)


# =============================================================== bosses
# Two kinds of battle events, both only when the Cream user is in the party:
#   * situations: the fight's own conditions (a sniper out of reach, a foe in
#     the water, in mirrors, in the fog, two blind voids...) trigger what
#     Cream would actually do there -- every few turns, or once when the user
#     is badly hurt.
#   * finishers: secondary villains don't just faint. Once the battle is won,
#     Cream ends them: split, swallowed, erased (a map scene after the fight).
# Lines must fit the battle message box (no faces): <= 50 chars.

def page(page_id, cmds, turn=None, enemy_hp=None, actor_hp=None):
    pg = troop_page(page_id, cmds, turn=turn or (0, 0))
    cond = pg.find("condition")[0]
    flags = cond.find("flags")[0]
    if turn is None:
        flags.find("turn").text = "F"
    if enemy_hp:
        flags.find("enemy_hp").text = "T"
        cond.find("enemy_id").text, cond.find("enemy_hp_min").text, cond.find("enemy_hp_max").text = \
            map(str, enemy_hp)
    if actor_hp:
        flags.find("actor_hp").text = "T"
        cond.find("actor_id").text, cond.find("actor_hp_min").text, cond.find("actor_hp_max").text = \
            map(str, actor_hp)
    return pg


def gated(fn, once=None):
    c = B()
    c.if_var(GATE[0], 0, GATE[1])
    c.if_in_party(CREAM)
    if once:
        c.if_var(V[once], 0, 0)
        c.var(V[once], 0, 0, 1)
    fn(c)
    if once:
        c.end_if()
    c.end_if()
    c.end_if()
    return c.list


# ---- situations ----------------------------------------------------------------

def s_far(who, idx, lines, anim="sphere", pct=12):
    """The foe keeps its distance: the void sphere rolls after it."""
    def fn(c):
        c.narr(*lines)
        c.anim(anim, idx)
        c.hurt(idx, pct)
    return fn


def s_hol_horse(c):
    c.narr("Hol Horse keeps shooting from behind the crowd,",
           "way out of reach.")
    c.narr("Cream swallowed itself and you.\\| The sphere rolled",
           "after him in a straight line, through a stall, a",
           "wall, and somebody's cart.")
    c.anim("sphere", 0)
    c.hurt(0, 12)


def s_geb_far(c):
    c.narr("N'Doul is kilometers away, listening.\\| The void",
           "makes no sound.\\| It follows the water claw home,",
           "erasing a line in the sand.")
    c.anim("sphere", 0)
    c.hurt(0, 10)


def s_geb_hide(c):
    c.narr("The water claw lunged for your throat...",
           "and closed on nothing.\\| You were inside the void.",
           "Water can't hurt what isn't there.")
    c.add(10460, [1, CREAM, 0, 0, 120, 0])


def s_pet_shop(c):
    c.narr("Pet Shop circles high above, out of reach.",
           "Cream ate the pillars of the colonnade.\\| The roof",
           "came down on the bird.")
    c.anim("dark", 0)
    c.hurt(0, 12)


def s_sun(c):
    c.narr("You can't bite the sun.\\| So Cream rolled across",
           "the desert erasing every rock, looking for the",
           "one that was hiding a man.")
    c.anim("erase2", 0)
    c.hurt(0, 12)


def s_wheel(c):
    c.narr("The car came at you again.\\| Cream opened in its",
           "path.\\| The bumper and the headlights were gone",
           "before it hit.")
    c.anim("bite", 0)
    c.hurt(0, 10)


def s_dark_blue_moon(c):
    c.narr("You're drowning.\\| Cream drank the sea around your",
           "head, leaving a perfect bubble of air.")
    c.add(10460, [1, CREAM, 0, 0, 80, 0])
    c.narr("Fish and scales were sucked into the void with it.")
    c.anim("swallow", 0)
    c.hurt(0, 10)


def s_j_geil(c):
    c.narr("Hanged Man lives in reflections.\\| Cream ate the",
           "puddle he was in.\\| Then every window on the street.")
    c.anim("dark", 2)
    c.hurt(2, 30)


def s_justice(c):
    c.narr("The fog is crawling into your wounds.\\| Cream",
           "swallowed the fog around you...\\| and the edges of",
           "the wounds with it.")
    c.anim("swallow", 1)
    c.hurt(1, 20)
    c.hurt_actor(CREAM, 8, V["tmp"])


def s_rubber_soul(c):
    c.narr("Yellow Temperance is eating you alive.\\| Cream",
           "ate it back, together with a layer of your skin.\\|",
           "You laughed.")
    c.anim("erase1", 0)
    c.hurt(0, 20)
    c.hurt_actor(CREAM, 10, V["tmp"])


def s_empress(c):
    c.narr("The Empress is growing out of Joseph's arm.",
           "Cream bit at it and took a mouthful of both.")
    c.anim("bite", 0)
    c.hurt(0, 25)
    c.hurt_actor(ACT_JOSEPH, 15, V["tmp"])
    c.say("Joseph", "\"AAARGH! Watch where that thing bites!\"")


def s_mariah(c):
    c.narr("Every piece of metal on you is pulling toward",
           "the pylons.\\| Cream ate the metal...\\| and the flesh",
           "it was pressing into.")
    c.anim("erase1", 0)
    c.hurt(0, 15)
    c.hurt_actor(CREAM, 8, V["tmp"])


def s_alessi(c):
    c.narr("Alessi is hiding behind a wall, his axe ready.",
           "Cream ate the wall.\\| Then the ground under his",
           "feet.")
    c.anim("erase2", 1)
    c.hurt(1, 15)


def s_ebony_devil(c):
    c.narr("The doll scuttled under the bed, giggling.",
           "Cream ate the bed.")
    c.anim("dark", 0)
    for i in range(3):
        c.hurt(i, 15)


def s_tower(c):
    c.narr("Tower of Gray is too fast to hit.\\| So you didn't",
           "aim.\\| Cream opened a hole in its flight path.")
    c.anim("swallow", 0)
    c.hurt(0, 30)
    c.hurt(1, 30)


def s_anubis(c):
    c.narr("The sword remembers every attack it has seen.",
           "...It has never seen nothing.")
    c.anim("erase2", 0)
    c.hurt(0, 12)


def s_vanilla(c):
    c.narr("Two voids rolling through the same hall.\\| Neither",
           "of you can see.\\| Whoever peeks out first...")
    c.rand(V["tmp"], 0, 1)
    c.if_var(V["tmp"], 0, 0, has_else=True)
    c.anim("sphere", 0)
    c.hurt(0, 15)
    c.narr("You peeked first.\\| Cream took a bite out of his",
           "side before he even turned around.")
    c.else_()
    c.flash(RED, 31, 6)
    c.hurt_actor(CREAM, 15, V["tmp2"])
    c.narr("He peeked first.\\| GAON.\\| Something of yours is",
           "in his dark space now.")
    c.end_if()


def s_vanilla_sun(c):
    c.narr("Cream ate the outer wall, the next wall, the",
           "shutters...\\| until a beam of daylight fell across",
           "the hall.")
    c.anim("horizon", 0)
    c.hurt(0, 25)
    c.say("Vanilla Ice", "\"GAAAH!\\| You'd tear down Lord DIO's house",
          "just to burn me?!\"")


def s_dio(c):
    c.narr("Time stopped.\\| ...But inside the void, there is",
           "no time to stop.\\| Cream kept rolling.")
    c.anim("dark", 0)
    c.hurt(0, 10)
    c.say("DIO", "\"...WHAT?!\\| You moved?!\"")


def s_death13(c):
    c.narr("In the dream... Cream isn't here.\\| For the first",
           "time in weeks, nothing is breathing behind you.")


def s_lovers(c):
    c.narr("Lovers is inside Joseph's brain.\\| Cream is too",
           "big to follow.\\| It waits outside his ear, jaws",
           "open.")


# (troops, page condition, scene, once-guard)
SITUATIONS = [
    ([162], dict(turn=(3, 1)), s_hol_horse, None),
    ([33], dict(turn=(2, 1)), s_geb_far, None),
    ([33], dict(actor_hp=(CREAM, 1, 40)), s_geb_hide, "once_a"),
    ([143], dict(turn=(3, 1)), s_pet_shop, None),
    ([136], dict(turn=(3, 2)), s_sun, None),
    ([132], dict(turn=(2, 2)), s_wheel, None),
    ([96], dict(actor_hp=(CREAM, 1, 50)), s_dark_blue_moon, "once_a"),
    ([117], dict(turn=(3, 2)), s_j_geil, None),
    ([134], dict(actor_hp=(CREAM, 1, 60)), s_justice, "once_a"),
    ([112], dict(actor_hp=(CREAM, 1, 60)), s_rubber_soul, "once_a"),
    ([131], dict(turn=(0, 2)), s_empress, None),
    ([141], dict(actor_hp=(CREAM, 1, 60)), s_mariah, "once_a"),
    ([142], dict(turn=(3, 2)), s_alessi, None),
    ([110], dict(turn=(3, 2)), s_ebony_devil, None),
    ([87], dict(turn=(0, 2)), s_tower, None),
    ([39, 40], dict(turn=(3, 2)), s_anubis, None),
    ([144, 212, 49, 54], dict(turn=(2, 2)), s_vanilla, None),
    ([144, 212], dict(enemy_hp=(0, 1, 40)), s_vanilla_sun, "once_b"),
    ([145, 147, 150], dict(enemy_hp=(0, 1, 50)), s_dio, "once_a"),
    ([138], dict(turn=(0, 1)), s_death13, None),
    ([135], dict(turn=(0, 1)), s_lovers, None),
]


# ---- finishers -----------------------------------------------------------------

def finisher(idx, anim, *lines, extra=(), say=None):
    """Map scene played right after the battle is won (see patch_maps)."""
    def fn(c):
        c.se("Darkness1")
        c.add(11040, [*BLACK, 31, 4, 1])
        c.narr(*lines[:4])
        if lines[4:]:
            c.narr(*lines[4:])
        c.se("gaon")
        c.flash(RED, 31, 6)
        c.shake(6, 6)
        if say:
            c.me(say)
    return fn


FINISHERS = [   # (troops, enemy index, scene)
    ([87], 0, finisher(0, "bite", "Tower of Gray buzzed past your face one time",
                       "too many.\\| Cream bit it out of the air.",
                       "A little wet crunch.\\| Then nothing.", extra=(1,))),
    ([96], 0, finisher(0, "swallow", "Dark Blue Moon tried to swim away.",
                       "Cream opened its mouth under the water and the",
                       "whole current went in.\\| So did he.",
                       say="\"Glub.\"")),
    ([110], 0, finisher(0, "bite", "The doll stopped giggling when Cream picked it",
                        "up.\\| It ate it slowly, from the feet.",
                        "In the hotel room below, a man screamed and",
                        "then went quiet.", extra=(1, 2))),
    ([112], 0, finisher(0, "erase3", "Rubber Soul's slime armor was gone.\\| Under it",
                        "was just a man.\\| Cream erased him from the",
                        "waist down, then waited.",
                        say="\"Still invincible?\"")),
    ([117], 0, finisher(0, "dark", "J. Geil ran.\\| The void rolled after him through",
                        "three walls and a parked car.",
                        "They found his hands.\\| Only his hands.", extra=(2,))),
    ([131], 0, finisher(0, "bite", "The Empress begged in Nena's voice.",
                        "Cream bit her off Joseph's arm in one mouthful",
                        "and chewed.\\| She was still talking.",
                        say="\"Shut up.\"")),
    ([132], 0, finisher(0, "sphere", "The car tried to back away.\\| The sphere rolled",
                        "through the engine, the seats, and the man",
                        "inside, in that order.\\| Only the wheels were",
                        "left, still spinning.")),
    ([134], 1, finisher(1, "horizon", "Cream swallowed the fog.\\| All of it.\\| With",
                        "nothing left to hide in, Enya's Stand died in",
                        "the void with a sound like wet paper.",
                        extra=(0, 2, 3, 4))),
    ([136], 0, finisher(0, "erase3", "The sun in the sky flickered and went out.",
                        "Behind the last mirror-rock, Arabia Fats sat",
                        "with no legs, staring at Cream's mouth.")),
    ([141], 0, finisher(0, "dark", "Mariah stuck to a pylon, pinned by her own",
                        "magnets.\\| Cream ate the pylon.\\| Then the",
                        "arm stuck to it.", extra=(1, 2, 3, 4))),
    ([142], 1, finisher(1, "erase2", "Alessi tried to crawl away on his elbows.",
                        "Cream let him crawl a little.\\| Then it ate",
                        "the ground in front of him, and him with it.", extra=(0,))),
    ([143], 0, finisher(0, "bite", "The falcon fell, one wing gone.\\| Cream caught",
                        "it before it hit the floor.\\| A few feathers",
                        "drifted down.\\| That was all.", extra=(1, 2, 3, 4, 5))),
    ([162], 0, finisher(0, "sphere", "Hol Horse ran for his horse.\\| The void got",
                        "there first.\\| The horse, then the hat, then",
                        "the man under the hat.")),
    ([33], 0, finisher(0, "sphere", "The sphere reached N'Doul at last.\\| He heard",
                        "nothing.\\| He only felt the ground under his",
                        "knees disappear.")),
    ([39, 40], 0, finisher(0, "bite", "Cream bit the sword in half.\\| Then the hand",
                           "holding it.\\| Then the arm, to be sure.",
                           say="\"Learn THAT.\"")),
    ([29], 0, finisher(0, "bite", "High Priestess bared her teeth.\\| Cream bared",
                       "more.\\| It spat her out in pieces, like",
                       "broken glass.")),
    ([27], 0, finisher(0, "erase2", "The fake Abdul smiled with Abdul's face.",
                       "Cream erased the face first.\\| On purpose.",
                       "The clay body crumbled after it.")),
    ([221], 0, finisher(0, "bite", "Steely Dan was still begging when Cream bit",
                        "his smile off.\\| The rest followed.",
                        say="\"You talk too much.\"")),
    ([104], 0, finisher(0, "dark", "The ship was the ape, and the ape was the ship.",
                        "Cream ate the hull out from under it.\\| The sea",
                        "took what was left.", extra=(1, 2))),
    ([144, 212], 0, finisher(0, "horizon", "Vanilla Ice crawled out of his void, smoking",
                             "in the sunlight.\\| He looked at you.\\| You",
                             "looked at him.\\| Two Creams.\\| One mouth",
                             "was faster.", say="\"There can only be one.\"")),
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
    return c.list


def dark_matter():
    """Like the boss' Dark Matter, which Vanilla Ice only uses below half HP:
    every enemy loses twice the HP its user is missing."""
    c = B()
    c.switch(SW["matter"], False)
    c.var(V["tmp"], 0, 5, CREAM, 4)            # max HP
    c.var(V["tmp2"], 0, 5, CREAM, 2)           # HP
    c.var(V["tmp"], 2, 1, V["tmp2"])
    c.var(V["tmp"], 3, 0, 2)
    c.if_var(V["tmp"], 4, 60, has_else=True)
    c.me("\"...Not empty enough yet.\"")
    c.narr("Cream stayed small.\\| It feeds on what you've lost,",
           "and you haven't lost enough.")
    c.else_()
    c.me("\"Everything I've lost...\\| Cream, eat it ALL.\"")
    c.anim("supernova", -1)
    for i in range(8):
        c.add(13110, [i, 1, 1, V["tmp"], 1])
    c.narr("Every enemy lost \\v[%d] HP." % V["tmp"])
    c.end_if()
    return c.list


SWITCH_SKILLS = [   # key, name, description, sp, level, message
    ("scatter", "Scatter into Darkness", "Executes every enemy at 25% HP or less.", 18, 10,
     "%S opened the dark space!"),
    ("offering", "Blood Offering", "Feeds Cream your flesh: -35% max HP, full SP.", 0, 25,
     "%S offered their flesh to Cream!"),
    ("matter", "Dark Matter", "All foes lose 2x the HP you are missing.", 30, 28,
     "%S let the void grow from their wounds!"),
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


# =============================================================== kit
# Modelled on Cream as a boss (Vanilla Ice: Dark damage, a chance of K.O.,
# Fear and Bleeding, and an area version of each hit - Black Hole/Supernova/
# Big Bang - that grows nastier as he is hurt) and on the other protagonist
# Stands (120-140 power single hits by lv 15-20, area attacks before lv 25,
# a K.O. skill, a signature finisher at lv 50).
ST_KO, ST_DIZZY = 1, 9
ATTR_SHORT, ATTR_MIDDLE, ATTR_LONG, ATTR_PHYS, ATTR_DARK = 1, 2, 3, 4, 12
ST_FEAR, ST_BLEED, ST_WEAK = 10, 36, 39
KIT = {   # name -> overrides (level, power, sp, states, attrs, ignore defense, description)
    "Void Bite": dict(power=28, sp=6, states={ST_BLEED}, attrs={ATTR_SHORT, ATTR_DARK},
                      desc="Cream's jaws rip a mouthful out of a foe. +Bleed (S)"),
    "Erasure": dict(power=32, sp=9, states={ST_WEAK}, attrs={ATTR_SHORT, ATTR_DARK}, ignore=True,
                    desc="Erases a round chunk of a foe. Ignores DEF. +Weak (S)"),
    "Swallow Whole": dict(power=60, sp=12, attrs={ATTR_SHORT, ATTR_DARK},
                          desc="Swallows the foe; you drink the HP it loses. (S)"),
    "Erasure II": dict(power=60, sp=15, states={ST_FEAR, ST_WEAK}, attrs={ATTR_SHORT, ATTR_DARK}, ignore=True,
                       desc="Three bites, each deeper. Ignores DEF. Fear/Weak (S)"),
    "Total Erasure": dict(power=125, sp=28, states={ST_KO, ST_FEAR, ST_BLEED, ST_WEAK},
                          attrs={ATTR_SHORT, ATTR_DARK}, ignore=True,
                          desc="Swallows the foe whole. Ignores DEF. May erase it (K.O.)"),
    "Spit Out": dict(power=90, sp=20, states={ST_DIZZY}, attrs={ATTR_MIDDLE, ATTR_PHYS},
                     desc="Spits back everything it swallowed. +Dizzy (M)"),
    "Dark Space": dict(power=160, sp=32, states={ST_KO, ST_BLEED}, attrs={ATTR_SHORT, ATTR_DARK}, ignore=True,
                       desc="Throws the foe into the dark space. May erase it (K.O.)"),
    "Void Sphere": dict(power=140, sp=24, states={ST_FEAR}, attrs={ATTR_LONG, ATTR_DARK}, ignore=True,
                        desc="Rolls through the foe from anywhere. Ignores DEF. (L)"),
    "Event Horizon": dict(power=200, sp=150, states={ST_KO, ST_FEAR, ST_BLEED, ST_WEAK},
                          attrs={ATTR_SHORT, ATTR_DARK}, ignore=True,
                          desc="The void eats the whole field. All foes. May erase them."),
}
NEW_SKILLS = [   # (name, level, scope, overrides) - area versions, like the boss
    ("Black Hole", 14, 1, dict(power=45, sp=18, states={ST_FEAR}, attrs={ATTR_MIDDLE, ATTR_DARK},
                               desc="A hole opens and drags all foes in. +Fear (M)")),
    ("Supernova", 22, 1, dict(power=115, sp=34, states={ST_FEAR, ST_BLEED}, attrs={ATTR_MIDDLE, ATTR_DARK},
                              desc="The void bursts over all foes. Fear/Bleed (M)")),
]


def apply_kit(s, k):
    s.find("power").text = str(k["power"])
    s.find("sp_cost").text = str(k["sp"])
    s.find("description").text = k["desc"]
    s.find("ignore_defense").text = "T" if k.get("ignore") else "F"
    set_flags(s, "state_effects", k.get("states", set()))
    set_flags(s, "attribute_effects", k["attrs"])


def rebalance(db, stats):
    actor = [a for a in db.find("actors") if a.get("id") == f"{CREAM:04d}"][0]
    lst = actor.find("skills")
    learned = {int(l.findtext("skill_id")) for l in lst}
    skills = db.find("skills")
    by_name = {}
    for sk in skills:
        if int(sk.get("id")) in learned:
            by_name[sk.findtext("name")] = sk
            if sk.findtext("name") in KIT:
                apply_kit(sk, KIT[sk.findtext("name")])
    items = list(lst)
    for name, level, scope, k in NEW_SKILLS:
        sk = copy.deepcopy(by_name["Erasure"])
        sid = len(skills) + 1
        sk.set("id", f"{sid:04d}")
        sk.find("name").text = name
        sk.find("scope").text = str(scope)
        apply_kit(sk, k)
        skills.append(sk)
        l = copy.deepcopy(items[0])
        l.find("level").text, l.find("skill_id").text = str(level), str(sid)
        items.append(l)
    items.sort(key=lambda l: int(l.findtext("level")))
    for e in list(lst):
        lst.remove(e)
    for n, l in enumerate(items, 1):
        l.set("id", f"{n:04d}")
        lst.append(l)
    stats["kit"] = f"{len(KIT)} reworked, {len(NEW_SKILLS)} new"


# =============================================================== the Stand item

# In this game a Stand is a weapon (items 156-173, Red Garland = 156): its name
# shows in the status/equip screens and its animation is the normal attack.
RG_ITEM = 156
SKILL_MESSAGES = {   # Cream skill -> (using message 1, using message 2)
    "Void Bite": ('%S : "Cream."', "Its jaws closed on the enemy!"),
    "Erasure": ('%S : "Cream!"', "A sliver of the enemy stopped existing!"),
    "Erasure II": ('%S : "Cream!"', "The void bit deeper!"),
    "Total Erasure": ('%S : "Erase it. All of it."', "GAON!"),
    "Swallow Whole": ("%S let Cream swallow the enemy!", ""),
    "Spit Out": ("%S's Stand spat out what it swallowed!", ""),
    "Dark Space": ('%S : "Into the dark space with you."', ""),
    "Void Sphere": ("%S vanished into the void sphere!", ""),
    "Into the Void": ("%S hid inside the void!", ""),
    "Event Horizon": ('%S : "Nothing comes back from here."', "Cream swallowed the whole world!"),
    "Black Hole": ('%S : "Come here. All of you."', "The air itself fell into the void!"),
    "Supernova": ('%S : "Scatter."', "The void burst open over everyone!"),
}


def add_stand_item(db, stats):
    items = db.find("items")
    src = [i for i in items if i.get("id") == f"{RG_ITEM:04d}"][0]
    it = copy.deepcopy(src)
    iid = len(items) + 1
    it.set("id", f"{iid:04d}")
    it.find("name").text = "Cream"
    it.find("description").text = "(S/Power) A void that erases whatever it bites."
    it.find("animation_id").text = str(A["strike"])
    items.append(it)
    actor = [a for a in db.find("actors") if a.get("id") == f"{CREAM:04d}"][0]
    actor.find("initial_equipment")[0].find("weapon_id").text = str(iid)
    # skill messages: no more "Red Garland!" and punches
    learned = {int(l.findtext("skill_id")) for l in actor.find("skills")}
    for sk in db.find("skills"):
        name = sk.findtext("name") or ""
        if name in SKILL_MESSAGES and int(sk.get("id")) in learned:
            sk.find("using_message1").text, sk.find("using_message2").text = SKILL_MESSAGES[name]
        elif int(sk.get("id")) in learned or name.startswith("Void "):
            for tag in ("using_message1", "using_message2"):
                t = sk.findtext(tag) or ""
                sk.find(tag).text = t.replace("Red Garland", "Cream").replace("both fists", "its jaws")
    stats["stand item"] = iid
    return iid


def equip_cream(cmds, iid):
    """Wherever Red Garland's user is (re)equipped with or given item 156,
    do the same for Cream with its own item."""
    out, n = [], 0
    for code, ind, st, p in cmds:
        out.append((code, ind, st, p))
        if code == 10450 and len(p) > 4 and p[3] == 0 and p[4] == RG_ITEM:
            if p[0] == 1 and p[1] == CREAM:
                out[-1] = (code, ind, st, p[:4] + [iid])
                n += 1
            elif p[0] == 1 and p[1] == 27:
                out.append((code, ind, st, [1, CREAM] + p[2:4] + [iid]))
                n += 1
        elif code == 10320 and len(p) > 2 and p[1] == 0 and p[2] == RG_ITEM:
            out.append((code, ind, st, p[:2] + [iid] + p[3:]))
            n += 1
    return out, n


def patch_equip_lists(root, iid, stats):
    changed = False
    for lst in root.iter("event_commands"):
        cmds = [cmd_tuple(e) for e in lst]
        new, n = equip_cream(cmds, iid)
        if n:
            for e in list(lst):
                lst.remove(e)
            for t in new:
                lst.append(make_cmd(*t))
            stats["equip fixes"] = stats.get("equip fixes", 0) + n
            changed = True
    return changed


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
    actor.find("unarmed_animation").text = str(A["strike"])      # Cream's karate chop
    rebalance(db, stats)
    learned = {int(l.findtext("skill_id")) for l in actor.find("skills")}
    for s in db.find("skills"):
        if int(s.get("id")) in learned and s.findtext("name") in SKILL_ANIMS:
            s.find("animation_id").text = str(A[SKILL_ANIMS[s.findtext("name")]])
            stats["skills animated"] = stats.get("skills animated", 0) + 1

    names = {v.findtext("name"): int(v.get("id")) for v in db.find("variables")}
    V["void"] = names["Cream void"]
    vars_el = db.find("variables")
    for k in ("tmp", "tmp2", "count", "once_a", "once_b"):
        V[k] = len(vars_el) + 1
        ET.SubElement(ET.SubElement(vars_el, "Variable", id=f"{V[k]:04d}"), "name").text = f"Cream battle {k}"
    stats["switch skills"] = add_switch_skills(db)

    bosses = {tid for ids, *_ in SITUATIONS + FINISHERS for tid in ids} | \
        {11, 46, 75, 78, 80, 86, 89, 94, 109, 155, 59, 157}
    for tr in db.find("troops"):
        if not tr.findtext("name"):
            continue
        tid = int(tr.get("id"))
        pages = tr.find("pages")

        def add(cmds, **cond):
            pages.append(page(len(pages) + 1, cmds, **cond))
        pages.append(switch_page(len(pages) + 1, SW["scatter"], scatter(tid in bosses)))
        pages.append(switch_page(len(pages) + 1, SW["offering"], offering()))
        pages.append(switch_page(len(pages) + 1, SW["matter"], dark_matter()))
        mine = [(cond, fn, once) for ids, cond, fn, once in SITUATIONS if tid in ids]
        if not mine:
            continue
        reset = B()
        for k in ("once_a", "once_b"):
            reset.var(V[k], 0, 0, 0)
        add(reset.list, turn=(0, 0))
        for cond, fn, once in mine:
            add(gated(fn, once), **cond)
            stats["situations"] = stats.get("situations", 0) + 1


def patch_maps(root, stats):
    """After every won battle against a FINISHERS troop: the finisher scene."""
    scenes = {tid: fn for ids, _, fn in FINISHERS for tid in ids}
    changed = False
    for lst in root.iter("event_commands"):
        cmds = [cmd_tuple(e) for e in lst]
        out, n = [], 0
        for i, (code, ind, st, p) in enumerate(cmds):
            out.append(cmds[i])
            where = None
            if code == 10710 and len(p) > 1 and p[0] == 0 and p[1] in scenes:
                branches = len(p) > 4 and (p[3] == 2 or p[4] == 1)
                if not branches:
                    where = (ind, p[1])
            elif code == 20710:
                k = i - 1
                while k >= 0 and not (cmds[k][0] == 10710 and cmds[k][1] == ind):
                    k -= 1
                if k >= 0 and cmds[k][3][0] == 0 and cmds[k][3][1] in scenes:
                    where = (ind + 1, cmds[k][3][1])
            if where:
                at, tid = where
                c = B()
                c.if_var(GATE[0], 0, GATE[1])
                c.if_in_party(CREAM)
                scenes[tid](c)
                c.end_if()
                c.end_if()
                out += shifted(c.list, at)
                n += 1
        if n:
            for e in list(lst):
                lst.remove(e)
            for t in out:
                lst.append(make_cmd(*t))
            stats["finishers"] = stats.get("finishers", 0) + n
            changed = True
    return changed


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
        iid = add_stand_item(tree.getroot()[0], stats)
        patch_equip_lists(tree.getroot()[0], iid, stats)
        tree.write(edb, encoding="utf-8", xml_declaration=True)
        conv(edb)
        shutil.copy(os.path.join(tmp, "RPG_RT.ldb"), os.path.join(a.game, "RPG_RT.ldb"))
        for lmu in sorted(glob.glob(os.path.join(a.game, "Map*.lmu"))):
            conv(lmu)
            emu = os.path.join(tmp, os.path.basename(lmu)[:-4] + ".emu")
            tree = ET.parse(emu)
            fin = patch_maps(tree.getroot(), stats)
            eq = patch_equip_lists(tree.getroot(), iid, stats)
            if fin or eq:
                tree.write(emu, encoding="utf-8", xml_declaration=True)
                conv(emu)
                shutil.copy(emu[:-4] + ".lmu", lmu)
            os.remove(emu)
    print(stats)


if __name__ == "__main__":
    main()
