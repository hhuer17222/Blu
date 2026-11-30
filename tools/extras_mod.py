#!/usr/bin/env python3
"""Small extras.

  * A chest in the starting room (Your Room, Map0002) with 99 Badges of Honor
    (item 154: using one teaches a random extra Stand technique). It opens
    once; a new switch "Badge Chest Opened" remembers it.

Usage: python3 tools/extras_mod.py GAME_DIR --lcf2xml path/to/lcf2xml
"""
import argparse
import copy
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from neet_mod import make_cmd

ROOM_MAP = 2
TEMPLATE_EVENT = "0007"          # the room's existing chest (opens the same way)
CHEST_POS = (10, 7)
CHEST_GRAPHIC = ("chest", 4)     # red and gold chest
ITEM_BADGE, AMOUNT = 154, 99


def add_switch(db, name):
    sws = db.find("switches")
    sid = len(sws) + 1
    ET.SubElement(ET.SubElement(sws, "Switch", id=f"{sid:04d}"), "name").text = name
    return sid


def set_commands(page, cmds):
    ec = page.find("event_commands")
    for e in list(ec):
        ec.remove(e)
    for t in cmds:
        ec.append(make_cmd(*t))


def add_chest(root, switch_id):
    events = root.find("events")
    src = [e for e in events if e.get("id") == TEMPLATE_EVENT][0]
    ev = copy.deepcopy(src)
    new_id = max(int(e.get("id")) for e in events) + 1
    ev.set("id", f"{new_id:04d}")
    ev.find("name").text = "Badge Chest"
    ev.find("x").text, ev.find("y").text = map(str, CHEST_POS)
    closed, opened = list(ev.iter("EventPage"))[:2]
    for pg in (closed, opened):
        pg.find("character_name").text, idx = CHEST_GRAPHIC
        pg.find("character_index").text = str(idx)
    opened.find("condition")[0].find("switch_a_id").text = str(switch_id)
    set_commands(closed, [
        (11550, 0, "Item1", [100, 100, 50]),
        (10320, 0, "", [0, 0, ITEM_BADGE, 0, AMOUNT]),
        (10210, 0, "", [0, switch_id, switch_id, 0]),
        (10110, 0, f"Got {AMOUNT} Badges of Honor!", []),
        (20110, 0, "Use them from the Items menu to learn new Stand", []),
        (20110, 0, "techniques.", []),
    ])
    set_commands(opened, [])
    events.append(ev)
    return new_id


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game")
    ap.add_argument("--lcf2xml", required=True)
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        def conv(path):
            subprocess.run([a.lcf2xml, path], cwd=tmp, check=True, capture_output=True)
        conv(os.path.join(a.game, "RPG_RT.ldb"))
        edb = os.path.join(tmp, "RPG_RT.edb")
        tree = ET.parse(edb)
        sw = add_switch(tree.getroot()[0], "Badge Chest Opened")
        tree.write(edb, encoding="utf-8", xml_declaration=True)
        conv(edb)
        shutil.copy(os.path.join(tmp, "RPG_RT.ldb"), os.path.join(a.game, "RPG_RT.ldb"))

        lmu = os.path.join(a.game, f"Map{ROOM_MAP:04d}.lmu")
        conv(lmu)
        emu = os.path.join(tmp, f"Map{ROOM_MAP:04d}.emu")
        tree = ET.parse(emu)
        ev = add_chest(tree.getroot()[0], sw)
        tree.write(emu, encoding="utf-8", xml_declaration=True)
        conv(emu)
        shutil.copy(emu[:-4] + ".lmu", lmu)
    print({"switch": sw, "chest event": ev, "position": CHEST_POS})


if __name__ == "__main__":
    main()
