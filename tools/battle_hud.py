#!/usr/bin/env python3
"""Party HUD for 7SU-R battles (plain RPG Maker 2000 v1.61, no patches).

Shows the portrait of every party member during battle (taken from the
actor's face in the database) with HP and SP bars. A portrait is knocked
back with a red tint when that member lost HP since the last update, and
turns grey when KO. The HUD refreshes at battle start and at the start of
every turn (RPG Maker 2000 runs each battle event page at most once a turn).

RPG Maker 2000 (RPG_RT.exe) cannot draw pictures during battle, so the HUD
needs EasyRPG Player with RPG2k3 event commands enabled; this script writes
that setting to EasyRPG.ini in the game folder. In RPG_RT.exe the HUD is
simply not drawn and the game plays as before. Because RM2000 cannot read "who is in party slot N",
the HUD fills its slots by walking a fixed list of actors and placing the
ones that are in the party, in that order.

What this script does:
  1. Generates pictures: Picture/hud_fNNNN.png (portrait of actor NNNN),
     Picture/hud_hNNNN.png / hud_sNNNN.png (HP / SP bar, NNNN = 0..20).
  2. Patches the database (via EasyRPG lcf2xml):
       * new variables and one new switch ("HUD visible"),
       * common event "HUD Update" (draws everything),
       * common event "HUD Cleanup" (parallel, on the map: erases the HUD
         after a battle and turns the switch off),
       * two pages in each selected troop: init (battle start) and every turn.

Usage:
  python3 tools/battle_hud.py GAME_DIR --lcf2xml path/to/lcf2xml (--troops 6,7 | --all-troops)

GAME_DIR is modified in place: work on a copy of the game.
"""
import argparse
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image

KEY = (1, 137, 255)
SLOTS = 4
SLOT_X = [30, 84, 236, 290]     # portrait centres; centre of screen left free
FACE_Y = 118
HP_Y = 147
SP_Y = 152
PIC_FACE, PIC_HP, PIC_SP = 38, 42, 46   # RM2000 allows pictures 1-50; game uses 1-13
BAR_STEPS = 20
BATTLE_LAYER = 3
KNOCK = 6                       # px a hit portrait is pushed outwards
FIELDS = ["hp", "mhp", "sp", "msp", "hpf", "spf", "prev", "used"]

# Actors that are not real characters (name/phrase holders, vehicles, etc.)
NOT_CHARACTERS = {7, 24, 26, 57, 58, 62, 66, 67, 68, 69, 70, 71, 72, 73, 80}
# Protagonist variants (one per Stand type) come first: they lead the party.
PROTAGONIST = list(range(27, 45)) + [82]   # 82 = Cream user (tools/cream_mod.py)
PRIORITY = PROTAGONIST
# The protagonist's face is chosen by the player (see CE 181 "Reset Actor Sprites").
PROTAG_SWITCH = 359        # "Male Player"
PROTAG_VAR = 28            # "Player Graphic", 1-4
PROTAG_FACES = {
    True: [("jojo-orichara", 0), ("jojo-F2", 0), ("jojo-orichara", 1), ("jojo-orichara2", 6)],
    False: [("jojo-orichara", 2), ("jojo-F2", 10), ("jojo-orichara", 3), ("jojo-orichara2", 7),
            ("neet-face", 0)],   # 5 = NEET girl (tools/neet_mod.py)
}


def protag_picture(male, i):
    return f"hud_p{(0 if male else 4) + i + 1:04d}"


# ---------------------------------------------------------------- pictures

def save_indexed(img_rgb, path):
    """Save RGB image as 8-bit PNG with the colour key at palette index 0."""
    data = img_rgb.get_flattened_data() if hasattr(img_rgb, "get_flattened_data") else img_rgb.getdata()
    colours = [KEY] + sorted({c for c in data if c != KEY})
    pal = [v for c in colours for v in c]
    out = Image.new("P", img_rgb.size, 0)
    out.putpalette(pal + [0] * (768 - len(pal)))
    index = {c: i for i, c in enumerate(colours)}
    src, dst = img_rgb.load(), out.load()
    for y in range(img_rgb.height):
        for x in range(img_rgb.width):
            dst[x, y] = index[src[x, y]]
    out.save(path)


def face_crop(game, name, idx):
    im = Image.open(os.path.join(game, "FaceSet", name + ".png"))
    key = tuple(im.getpalette()[:3]) if im.mode == "P" else KEY
    im = im.convert("RGB")
    x, y = (idx % 4) * 48, (idx // 4) * 48
    face = im.crop((x, y, x + 48, y + 48))
    px = face.load()
    for yy in range(48):
        for xx in range(48):
            if px[xx, yy] in (key, KEY):
                px[xx, yy] = (30, 25, 45)
    return face


def make_card(game, face_name, face_idx, path):
    card = Image.new("RGB", (52, 52), (10, 10, 10))
    card.paste(face_crop(game, face_name, face_idx), (2, 2))
    save_indexed(card, path)


def make_pictures(game, actors):
    pic = os.path.join(game, "Picture")
    for aid, (face_name, face_idx) in actors.items():
        make_card(game, face_name, face_idx, os.path.join(pic, f"hud_f{aid:04d}.png"))
    for male, faces in PROTAG_FACES.items():
        for i, (face_name, face_idx) in enumerate(faces):
            if os.path.exists(os.path.join(game, "FaceSet", face_name + ".png")):
                make_card(game, face_name, face_idx, os.path.join(pic, protag_picture(male, i) + ".png"))
    for i in range(BAR_STEPS + 1):
        for kind, full, low in (("h", (90, 220, 90), (230, 80, 60)), ("s", (90, 160, 255), (90, 160, 255))):
            bar = Image.new("RGB", (52, 4), (10, 10, 10))
            col = low if (kind == "h" and i <= BAR_STEPS * 3 // 10) else full
            for x in range(1, 1 + round(50 * i / BAR_STEPS)):
                for y in (1, 2):
                    bar.putpixel((x, y), col)
            save_indexed(bar, os.path.join(pic, f"hud_{kind}{i:04d}.png"))


# ---------------------------------------------------------------- events

class Cmds:
    def __init__(self):
        self.list = []
        self.indent = 0

    def add(self, code, params=(), string=""):
        self.list.append((code, self.indent, string, list(params)))

    def var(self, var, op, operand, a=0, b=0):
        # Control Variables: op 0 set 1 add 2 sub 3 mul 4 div;
        # operand 0 const, 1 variable, 5 hero (a=actor, b=field), 7 other
        self.add(10220, [0, var, var, op, operand, a, b])

    def switch(self, sw, on):
        self.add(10210, [0, sw, sw, 0 if on else 1])

    def _if(self, params, has_else):
        self.add(12010, params[:5] + [1 if has_else else 0])
        self.indent += 1

    def if_var(self, var, cmp, value, is_var=False, has_else=False):
        # cmp: 0 ==, 1 >=, 2 <=, 3 >, 4 <, 5 !=
        self._if([1, var, 1 if is_var else 0, value, cmp], has_else)

    def if_in_party(self, actor):
        self._if([5, actor, 0, 0, 0], False)

    def if_switch(self, sw, on=True, has_else=False):
        self._if([0, sw, 0 if on else 1, 0, 0], has_else)

    def else_(self):
        self.add(10)
        self.indent -= 1
        self.add(22010)
        self.indent += 1

    def end_if(self):
        self.add(10)
        self.indent -= 1
        self.add(22011)

    def show_pic(self, pic_id, name, x, y, rgb=(100, 100, 100), sat=100):
        # 14 classic RM2000 params + the RPG Maker 2003 v1.12 block, which sets
        # the battle layer (3 = above battlers/animations, below windows) and
        # flag 2 = erase on battle end. RM2000 cannot draw pictures in battle;
        # EasyRPG Player can when RPG2k3Commands is enabled (see EasyRPG.ini).
        self.add(11110, [pic_id, 0, x, y, 0, 100, 0, 1, rgb[0], rgb[1], rgb[2], sat, 0, 0,
                         0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, BATTLE_LAYER, 2], name)

    def move_pic(self, pic_id, x, y, tenths, rgb=(100, 100, 100), sat=100):
        self.add(11120, [pic_id, 0, x, y, 0, 100, 0, 0, rgb[0], rgb[1], rgb[2], sat, 0, 0, tenths, 0])

    def erase_pic(self, pic_id):
        self.add(11130, [pic_id])

    def call_ce(self, ce_id):
        self.add(12330, [0, ce_id, 0])

    def comment(self, text):
        self.add(12410, [], text)


def slot_vars(vbase, s):
    return {f: vbase + s * len(FIELDS) + i for i, f in enumerate(FIELDS)}


def hud_update_commands(vbase, v_slot, sw_visible, actor_order):
    c = Cmds()
    c.comment("Party HUD (tools/battle_hud.py): portraits + HP/SP bars")
    c.switch(sw_visible, True)
    for s in range(SLOTS):
        c.var(slot_vars(vbase, s)["used"], 0, 0, 0)
    c.var(v_slot, 0, 0, 0)
    def show_face(s, V, name):
        c.if_var(V["hp"], 0, 0, has_else=True)                         # KO: grey
        c.show_pic(PIC_FACE + s, name, SLOT_X[s], FACE_Y, rgb=(60, 60, 70), sat=0)
        c.else_()
        c.if_var(V["hp"], 4, V["prev"], is_var=True, has_else=True)    # lost HP: knocked, red
        c.show_pic(PIC_FACE + s, name, SLOT_X[s] + (KNOCK if s >= 2 else -KNOCK), FACE_Y, rgb=(200, 60, 60))
        c.else_()
        c.show_pic(PIC_FACE + s, name, SLOT_X[s], FACE_Y)
        c.end_if()
        c.end_if()

    def show_protagonist_face(s, V, fallback):
        # The player picks the protagonist's look: switch "Male Player" and
        # variable "Player Graphic" (1-4) select one of 8 faces (CE "Reset Actor Sprites").
        c.if_var(PROTAG_VAR, 1, 1, has_else=True)
        c.if_var(PROTAG_VAR, 2, max(len(f) for f in PROTAG_FACES.values()), has_else=True)
        c.if_switch(PROTAG_SWITCH, True, has_else=True)
        for male in (True, False):
            for i in range(len(PROTAG_FACES[male])):
                c.if_var(PROTAG_VAR, 0, i + 1)
                show_face(s, V, protag_picture(male, i))
                c.end_if()
            if male:
                c.else_()
        c.end_if()
        c.else_()
        show_face(s, V, fallback)
        c.end_if()
        c.else_()
        show_face(s, V, fallback)
        c.end_if()

    # 1) fill the slots with the party members, in actor_order
    for aid in actor_order:
        c.if_in_party(aid)
        for s in range(SLOTS):
            V = slot_vars(vbase, s)
            c.if_var(v_slot, 0, s)
            for f, field in (("hp", 2), ("mhp", 4), ("sp", 3), ("msp", 5)):
                c.var(V[f], 0, 5, aid, field)
            c.var(V["used"], 0, 0, 1)
            if aid in PROTAGONIST:
                show_protagonist_face(s, V, f"hud_f{aid:04d}")
            else:
                show_face(s, V, f"hud_f{aid:04d}")
            c.end_if()
        c.var(v_slot, 1, 0, 1)
        c.end_if()
    # 2) per slot: bars, KO, damage feedback
    for s in range(SLOTS):
        V = slot_vars(vbase, s)
        x = SLOT_X[s]
        c.comment(f"Slot {s + 1}")
        c.if_var(V["used"], 0, 1, has_else=True)
        for frac, cur, mx, kind, pic, y in (("hpf", "hp", "mhp", "h", PIC_HP, HP_Y),
                                            ("spf", "sp", "msp", "s", PIC_SP, SP_Y)):
            c.var(V[frac], 0, 0, 0)
            c.if_var(V[mx], 3, 0)
            c.var(V[frac], 0, 1, V[cur])
            c.var(V[frac], 3, 0, BAR_STEPS)
            c.var(V[frac], 4, 1, V[mx])
            c.if_var(V[cur], 3, 0)                     # alive: at least one notch
            c.if_var(V[frac], 0, 0)
            c.var(V[frac], 0, 0, 1)
            c.end_if()
            c.end_if()
            c.end_if()
            for i in range(BAR_STEPS + 1):
                c.if_var(V[frac], 0, i)
                c.show_pic(pic + s, f"hud_{kind}{i:04d}", x, y)
                c.end_if()
        c.if_var(V["hp"], 3, 0)                                      # alive and hit:
        c.if_var(V["hp"], 4, V["prev"], is_var=True)                # slide back, fade red
        c.move_pic(PIC_FACE + s, x, FACE_Y, 5)
        c.end_if()
        c.end_if()
        c.var(V["prev"], 0, 1, V["hp"])
        c.else_()
        for p in (PIC_FACE, PIC_HP, PIC_SP):
            c.erase_pic(p + s)
        c.end_if()
    return c.list


def hud_init_commands(vbase, ce_id):
    c = Cmds()
    c.comment("Party HUD init: no damage flash on the first draw")
    for s in range(SLOTS):
        c.var(slot_vars(vbase, s)["prev"], 0, 0, 0)
    c.call_ce(ce_id)
    return c.list


def hud_cleanup_commands(sw_visible):
    c = Cmds()
    c.comment("Back on the map: remove the battle HUD")
    for s in range(SLOTS):
        for p in (PIC_FACE, PIC_HP, PIC_SP):
            c.erase_pic(p + s)
    c.switch(sw_visible, False)
    return c.list


def cmd_xml(parent, cmds):
    ec = ET.SubElement(parent, "event_commands")
    for code, indent, string, params in cmds:
        e = ET.SubElement(ec, "EventCommand")
        ET.SubElement(e, "code").text = str(code)
        ET.SubElement(e, "indent").text = str(indent)
        ET.SubElement(e, "string").text = string or None
        ET.SubElement(e, "parameters").text = " ".join(map(str, params)) or None
    return ec


def troop_page(page_id, turn_a, turn_b, cmds):
    pg = ET.Element("TroopPage", id=f"{page_id:04d}")
    cond = ET.SubElement(ET.SubElement(pg, "condition"), "TroopPageCondition")
    flags = ET.SubElement(ET.SubElement(cond, "flags"), "TroopPageCondition_Flags")
    for f in ["switch_a", "switch_b", "variable", "turn", "fatigue", "enemy_hp", "actor_hp"]:
        ET.SubElement(flags, f).text = "T" if f == "turn" else "F"
    for k, v in [("switch_a_id", 1), ("switch_b_id", 1), ("variable_id", 1), ("variable_value", 0),
                 ("turn_a", turn_a), ("turn_b", turn_b), ("fatigue_min", 0), ("fatigue_max", 100),
                 ("enemy_id", 0), ("enemy_hp_min", 0), ("enemy_hp_max", 100), ("actor_id", 1),
                 ("actor_hp_min", 0), ("actor_hp_max", 100), ("turn_enemy_id", 0), ("turn_enemy_a", 0),
                 ("turn_enemy_b", 0), ("turn_actor_id", 1), ("turn_actor_a", 0), ("turn_actor_b", 0),
                 ("command_actor_id", 1), ("command_id", 1)]:
        ET.SubElement(cond, k).text = str(v)
    cmd_xml(pg, cmds)
    return pg


def add_common_event(ces, name, trigger, switch_id, cmds):
    ce_id = len(ces) + 1
    ce = ET.SubElement(ces, "CommonEvent", id=f"{ce_id:04d}")
    ET.SubElement(ce, "name").text = name
    ET.SubElement(ce, "trigger").text = str(trigger)
    ET.SubElement(ce, "switch_flag").text = "T" if switch_id else "F"
    ET.SubElement(ce, "switch_id").text = str(switch_id or 1)
    cmd_xml(ce, cmds)
    return ce_id


def patch_database(edb_path, game, troop_ids):
    tree = ET.parse(edb_path)
    db = tree.getroot()[0]

    actors = {}
    for a in db.find("actors"):
        aid, fn = int(a.get("id")), a.findtext("face_name")
        if aid in NOT_CHARACTERS or not fn or not os.path.exists(os.path.join(game, "FaceSet", fn + ".png")):
            continue
        actors[aid] = (fn, int(a.findtext("face_index") or 0))
    order = [a for a in PRIORITY if a in actors] + [a for a in sorted(actors) if a not in PRIORITY]

    vars_el = db.find("variables")
    vbase = len(vars_el) + 1
    names = [f"HUD s{s + 1} {f}" for s in range(SLOTS) for f in FIELDS] + ["HUD slot counter"]
    for i, n in enumerate(names):
        v = ET.SubElement(vars_el, "Variable", id=f"{vbase + i:04d}")
        ET.SubElement(v, "name").text = n
    v_slot = vbase + len(names) - 1

    sws = db.find("switches")
    sw_visible = len(sws) + 1
    ET.SubElement(ET.SubElement(sws, "Switch", id=f"{sw_visible:04d}"), "name").text = "HUD visible"

    ces = db.find("commonevents")
    ce_update = add_common_event(ces, "HUD Update", 5, None, hud_update_commands(vbase, v_slot, sw_visible, order))
    ce_cleanup = add_common_event(ces, "HUD Cleanup", 4, sw_visible, hud_cleanup_commands(sw_visible))

    n = 0
    for tr in db.find("troops"):
        if (troop_ids is not None and int(tr.get("id")) not in troop_ids) or not tr.findtext("name"):
            continue
        pages = tr.find("pages")
        nxt = len(pages) + 1
        # Turn condition is "turn_b + turn_a * X". The counter is 0 while the
        # first commands are chosen and goes up when each turn's actions start.
        pages.append(troop_page(nxt, 0, 0, hud_init_commands(vbase, ce_update)))        # turn 0
        pages.append(troop_page(nxt + 1, 1, 1, [(12330, 0, None, [0, ce_update, 0])]))  # 1, 2, 3...
        n += 1

    tree.write(edb_path, encoding="utf-8", xml_declaration=True)
    return actors, dict(variables=f"{vbase}-{v_slot}", switch=sw_visible, update=ce_update,
                        cleanup=ce_cleanup, troops=n, portraits=len(actors))


def write_easyrpg_ini(game):
    """Enable RPG2k3 event commands in EasyRPG Player (pictures in battle)."""
    path = os.path.join(game, "EasyRPG.ini")
    lines = open(path).read().splitlines() if os.path.exists(path) else []
    if any(l.strip().lower().startswith("rpg2k3commands") for l in lines):
        return
    if "[Patch]" not in lines:
        lines += ["[Patch]"]
    lines.insert(lines.index("[Patch]") + 1, "RPG2k3Commands=1")
    open(path, "w").write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game")
    ap.add_argument("--lcf2xml", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--troops", help="comma separated troop ids")
    g.add_argument("--all-troops", action="store_true")
    a = ap.parse_args()
    troop_ids = None if a.all_troops else {int(t) for t in a.troops.split(",")}

    ldb = os.path.join(a.game, "RPG_RT.ldb")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([a.lcf2xml, ldb], cwd=tmp, check=True, capture_output=True)
        edb = os.path.join(tmp, "RPG_RT.edb")
        actors, info = patch_database(edb, a.game, troop_ids)
        subprocess.run([a.lcf2xml, edb], cwd=tmp, check=True, capture_output=True)
        shutil.copy(os.path.join(tmp, "RPG_RT.ldb"), ldb)
    make_pictures(a.game, actors)
    write_easyrpg_ini(a.game)
    print(info)


if __name__ == "__main__":
    main()
