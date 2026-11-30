#!/usr/bin/env python3
"""Cream (Vanilla Ice's Stand) as a playable protagonist Stand.

Run tools/cream_assets.py on the game first (Stand card), then this.
Cream's map sprite is the game's own (CharSet/jojo-stand4.png, slot 0).

How it works
  * A new hero (actor 82) is the protagonist with Cream. It is built from the
    Red Garland protagonist (actor 27: short range, aloof personality):
    every place in the game that checks "is actor 27 in the party" or
    "Protag No. == 27" gets a twin block for actor 82, with Red Garland's
    name, Stand sprite, skills, animations and cards swapped for Cream's.
    So all the cutscenes where the protagonist's Stand appears (the first
    manifestation, Dark Blue Moon, Lovers, ...) show Cream.
  * Cream's skills are copies of Red Garland's own skills, renamed and using
    the game's "Cream" battle animation.
  * Stand selection: "Please select a Stand range" gets a 4th option, "???".
  * The Void: a meter (0-100) that grows every night and every battle and is
    moved by the player's choices. It drives six night scenes (whispers,
    Abdul's warning, Kakyoin, Jotaro, DIO's dream, Polnareff), the reactions
    of Vanilla Ice and DIO in battle, and the epilogue.
  * Crusader chats: 1 in 3 is about Cream.

Usage: python3 tools/cream_mod.py GAME_DIR --lcf2xml path/to/lcf2xml
"""
import argparse
import copy
import glob
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from neet_mod import (Story, cmd_tuple, make_cmd, set_commands, shifted, troop_page,
                      add_common_event, insert_after_message, ME)

TEMPLATE = 27                     # Red Garland protagonist
GENERIC_USERS = 6                 # a skill known by this many heroes is generic
CREAM = 82                        # new actor id
ACTOR_VARS = (18, 408, 1043)      # variables that hold an actor id
VAR_PROTAG = 18
CE_HOTEL, CE_FUTURE, CE_PRE_FINAL = 164, 39, 84
VAR_CLEARED = 37                  # 'times cleared'
CE_TALK = {86: "jotaro", 87: "kakyoin", 88: "joseph", 89: "abdul", 90: "polnareff", 91: "iggy"}
SW_ABDUL_DEAD = 216
ACT = {"jotaro": 1, "joseph": 2, "abdul": 3, "kakyoin": 4, "polnareff": 5, "iggy": 6}
ANIM_CREAM = 136
ANIM_ERASE = 276                  # 'erasepresence'
RG_ANIMS = {247, 293, 336, 348, 349, 392}
GRAPHICS = {("jojo-orisuta01", 0): ("jojo-stand4", 0)}   # the game's own Cream sprite
PICTURES = {"RedGarland": "Cream", "RedGarland2ENG": "Cream2ENG"}
TEXT = [
    ("Red Garland extended its arms and held down the ", "Cream opened its maw and swallowed the "),
    ("slime with its entire body!", "slime whole into the void!"),
    ("punch to the face from my Red Garland!", "bite out of his face from my Cream!"),
    ("Red Garland's hands", "Cream's maw"),
    ("Red Burst", "Void Burst"), ("Red Gleam", "Void Gleam"), ("Red Gale", "Void Gale"),
    ("Smash this 'destiny' to bits!", "Erase this 'destiny' from existence!"),
    ("Smash them to bits!", "Erase them from existence!"),
    ("Red Garland Requiem", "Cream: Event Horizon"),
    ("Red Garland", "Cream"),
    ("R.G.R.", "Void"),
    ("My Garland", "My Cream"),
]
SKILL_NAMES = [   # (part of Red Garland skill name, Cream name, description or None = keep)
    ("Red Burst", "Void Burst", None),
    ("Red Gleam", "Void Gleam", None),
    ("Red Gale", "Void Gale", "Erases the air around one enemy. (M)"),
    ("Requiem", "Event Horizon", "Effects are unclear. (S)"),
    ("Red Garland 3", "Total Erasure", "Erases a body part. Ignores DEF. Fear/Weak/Bleed (S)"),
    ("Red Garland 2", "Erasure II", "Erases a deeper chunk. Ignores DEF. +Fear (S)"),
    ("Red Garland", "Erasure", "Erases a sliver of the enemy. Ignores DEF. (S)"),
    ("Bombardment", "Void Bite", "Cream's jaws rip a mouthful out of a foe. +Bleed (S)"),
    ("Mach Rush", "Swallow Whole", "Swallows the foe and feeds you its life. (S)"),
    ("Berserk Rush", "Dark Space", "Drags the foe into Cream's dark space. (S)"),
    ("Crusher Volley", "Spit Out", "Spits the shredded remains it swallowed. (M)"),
    ("Rush Attack", "Void Sphere", "Rolls through the foe inside the void. +Fear (L)"),
]
GATE = (VAR_PROTAG, CREAM)        # "the protagonist is the Cream user"

# Battle design. In this game a skill's range is its attribute: Short (1),
# Middle (2) or Long (3); every enemy resists each range differently. Punches
# add "Blowback" (state 27). Cream erases instead of punching, so its moves
# ignore defense, devour HP, and can strike from inside the void (Long).
ATTR_SHORT, ATTR_MIDDLE, ATTR_LONG, ATTR_PHYSICAL = 1, 2, 3, 4
ST_BERSERK, ST_FEAR, ST_BLEED, ST_WEAK = 5, 10, 36, 39
TUNING = {   # Cream skill name -> overrides
    "Void Bite": dict(states={ST_BLEED}, attrs={ATTR_SHORT}),
    "Erasure": dict(ignore_defense=True, states={ST_WEAK}, attrs={ATTR_SHORT}),
    "Erasure II": dict(ignore_defense=True, states={ST_FEAR, ST_WEAK}, attrs={ATTR_SHORT}),
    "Total Erasure": dict(ignore_defense=True, states={ST_FEAR, ST_WEAK, ST_BLEED}, attrs={ATTR_SHORT}),
    "Swallow Whole": dict(absorb=True, power=55, states=set(), attrs={ATTR_SHORT}),
    "Dark Space": dict(ignore_defense=True, power=130, states={ST_BLEED}, attrs={ATTR_SHORT}),
    "Spit Out": dict(attrs={ATTR_MIDDLE, ATTR_PHYSICAL}),
    "Void Sphere": dict(attrs={ATTR_LONG}, states={ST_FEAR}),
    # the other Requiems hit one enemy; Cream's erases every enemy, so no K.O.
    "Event Horizon": dict(scope=1, power=60, states={ST_FEAR, ST_WEAK, ST_BLEED}),
}
INTO_VOID_LEVEL = 12
INTO_VOID_CURES = {2, 9, 10, 36, 39}   # Poison, Dizzy, Fear, Bleeding, Weak
RIDE_SKILL, RIDE_LEVEL = 612, 5   # the game's "Ride" (Howlin' Wolf, Wildhearts)
STAT_BLEND = 36                   # Hino, short-range Special: Cream = Power + Special
DEF_FACTOR = 0.85                 # erasing everything leaves the user exposed
DEFAULT_NAME = "Utsuro"           # "hollow"


# =============================================================== cloning

class Mapper:
    def __init__(self, skill_map):
        self.skills = skill_map

    def text(self, s):
        if s.startswith('"WOOOO'):                    # the Stand's battle cry: Cream is silent
            return '".........."'
        for a, b in TEXT:
            s = s.replace(a, b)
        return s

    def move_route(self, p):
        out, i = p[:4], 4
        try:
            while i < len(p):
                c = p[i]
                if c in (32, 33):
                    out += p[i:i + 2]; i += 2
                elif c == 34:
                    n = p[i + 1]
                    name = "".join(chr(x) for x in p[i + 2:i + 2 + n]); idx = p[i + 2 + n]
                    name, idx = GRAPHICS.get((name, idx), (name, idx))
                    out += [34, len(name)] + [ord(ch) for ch in name] + [idx]; i += 3 + n
                elif c == 35:
                    n = p[i + 1]; out += p[i:i + 5 + n]; i += 5 + n
                else:
                    out.append(c); i += 1
        except IndexError:
            return p
        return out

    def cmd(self, code, ind, s, p):
        p = list(p)
        A, B = TEMPLATE, CREAM
        if code == 12010 and p and p[0] == 5 and p[1] == A:
            p[1] = B
            if p[2] == 4:
                p[3] = self.skills.get(p[3], p[3])
        elif code == 12010 and p and p[0] == 1 and p[1] in ACTOR_VARS and p[2] == 0 and p[3] == A:
            p[3] = B
        elif code in (10630, 10640, 10650, 10610, 10620, 10740) and p and p[0] == A:
            p[0] = B
            if code == 10630 and (s, p[1]) in GRAPHICS:
                s, p[1] = GRAPHICS[(s, p[1])]
        elif code == 10440 and len(p) > 4 and p[0] == 1 and p[1] == A:
            p[1] = B
            p[4] = self.skills.get(p[4], p[4])
        elif code in (10410, 10420, 10430, 10450, 10460, 10470, 10480, 10490, 10500) and len(p) > 1 \
                and p[0] == 1 and p[1] == A:
            p[1] = B
        elif code == 10330 and len(p) > 2 and p[1] == 0 and p[2] == A:
            p[2] = B
        elif code == 10220 and len(p) > 5:
            if p[4] == 5 and p[5] == A:
                p[5] = B
            elif p[4] == 0 and p[5] == A and p[1] in ACTOR_VARS:
                p[5] = B
        elif code == 11330:
            p = self.move_route(p)
        elif code in (11210, 13260) and p and p[0] in RG_ANIMS:
            p[0] = ANIM_CREAM
        elif code == 11110:
            s = PICTURES.get(s, s)
        if code in (10110, 20110, 10140, 20140):
            s = self.text(s)
        return (code, ind, s, p)


def is_template_cond(p):
    if not p:
        return False
    if p[0] == 5 and p[1] == TEMPLATE:
        return True
    return p[0] == 1 and p[1] in ACTOR_VARS and p[2] == 0 and p[3] == TEMPLATE and p[4] == 0


def clone_template_blocks(cmds, mapper):
    """if T {A} -> if T {A} ; if C {A'}
       if T {A} else {B} -> if T {A} else { if C {A'} else {B} }"""
    out, i, n = [], 0, 0
    while i < len(cmds):
        code, ind, s, p = cmds[i]
        if code == 12010 and is_template_cond(p):
            has_else = len(p) > 5 and p[5] == 1
            j = i + 1
            while not (cmds[j][0] in (22010, 22011) and cmds[j][1] == ind):
                j += 1
            body = cmds[i + 1:j]
            inner, k = clone_template_blocks(body, mapper)
            n += k + 1
            twin_cond = mapper.cmd(code, ind, s, p)
            twin_body = [mapper.cmd(*c) for c in inner]
            if not has_else:
                out.append(cmds[i]); out += inner; out.append(cmds[j])
                twin = list(twin_cond); twin[3] = list(twin[3]); twin[3][5] = 0
                out.append(tuple(twin)); out += twin_body; out.append((22011, ind, "", []))
                i = j + 1
                continue
            # else-branch: nest the twin inside it
            e = j + 1
            while not (cmds[e][0] == 22011 and cmds[e][1] == ind):
                e += 1
            else_body, k = clone_template_blocks(cmds[j + 1:e], mapper)
            n += k
            out.append(cmds[i]); out += inner
            out.append(cmds[j])                                   # 22010 else
            twin = list(twin_cond); twin[1] = ind + 1; twin[3] = list(twin[3]); twin[3][5] = 1
            out.append(tuple(twin))
            out += shifted(twin_body, 1)
            out.append((10, ind + 2, "", [])) if not twin_body or twin_body[-1][0] != 10 else None
            out.append((22010, ind + 1, "", []))
            out += shifted(else_body[:-1] if else_body and else_body[-1][0] == 10 else else_body, 1)
            out.append((10, ind + 2, "", []))
            out.append((22011, ind + 1, "", []))
            out.append((10, ind + 1, "", []))
            out.append(cmds[e])
            i = e + 1
            continue
        out.append(cmds[i])
        i += 1
    return out, n


def duplicate_graphics(cmds, mapper):
    """Lists that set the look of every protagonist (27..44) also set 82."""
    out, n = [], 0
    for c in cmds:
        out.append(c)
        code, ind, s, p = c
        if code in (10630, 10640) and p and p[0] == TEMPLATE:
            out.append((code, ind, s, [CREAM] + list(p[1:])))
            n += 1
    return out, n


# =============================================================== database

def add_skills(db):
    skills = db.find("skills")
    by_id = {int(s.get("id")): s for s in skills}
    actors = {int(a.get("id")): a for a in db.find("actors")}
    def skill_ids(a):
        return [int(l.findtext("skill_id")) for l in a.find("skills")]
    # skills many heroes share (Cardiac Massage, Stone Toss, ...) stay as they
    # are; Red Garland's attacks get a Cream copy
    users = {}
    for aid, a in actors.items():
        for sid in set(skill_ids(a)):
            users[sid] = users.get(sid, 0) + 1
    generic = {sid for sid, n in users.items() if n >= GENERIC_USERS}
    others = generic
    own = [s for s in skill_ids(actors[TEMPLATE]) if s not in generic]
    # Red Garland variants swapped in/out in battle (e.g. 136 <-> 667)
    for lst in db.iter("event_commands"):
        for e in lst:
            p = [int(x) for x in (e.findtext("parameters") or "").split()]
            if e.findtext("code") == "10440" and len(p) > 4 and p[1] == TEMPLATE and p[4] not in others:
                if p[4] not in own:
                    own.append(p[4])
    mapping = {}
    for sid in own:
        src = by_id[sid]
        new_id = len(skills) + 1
        e = copy.deepcopy(src)
        e.set("id", f"{new_id:04d}")
        name = src.findtext("name") or ""
        for part, new, desc in SKILL_NAMES:
            if part in name:
                e.find("name").text = new + name.split(part, 1)[1]
                if desc:
                    e.find("description").text = desc
                else:
                    e.find("description").text = Mapper({}).text(src.findtext("description") or "")
                break
        else:
            e.find("name").text = "Void " + name
        if e.find("animation_id") is not None:
            e.find("animation_id").text = str(ANIM_CREAM)
        tune(e, TUNING.get((e.findtext("name") or "").strip(), {}))
        skills.append(e)
        mapping[sid] = new_id
    return mapping


def set_flags(e, tag, ids):
    """state_effects / attribute_effects are T/F lists (index = id - 1)."""
    el = e.find(tag)
    n = max([len((el.text or "").split())] + list(ids))   # lists may be stored truncated
    el.text = " ".join("T" if (i + 1) in ids else "F" for i in range(n)) or None


def tune(e, t):
    if t.get("ignore_defense"):
        e.find("ignore_defense").text = "T"
    if t.get("absorb"):
        e.find("absorb_damage").text = "T"
    if "power" in t:
        e.find("power").text = str(t["power"])
    if "scope" in t:
        e.find("scope").text = str(t["scope"])
    if "states" in t:
        set_flags(e, "state_effects", t["states"])
    if "attrs" in t:
        set_flags(e, "attribute_effects", t["attrs"])


def add_void_state(db):
    """State 'Void': hidden in the void, recovers 15% HP per turn for 3 turns."""
    states = db.find("states")
    src = [x for x in states if x.get("id") == "0051"][0]
    e = copy.deepcopy(src)
    sid = len(states) + 1
    e.set("id", f"{sid:04d}")
    # RPG Maker 2000 states cannot grant evasion or raise stats; they can heal
    # every turn, so hiding in the void regenerates the user.
    vals = dict(name="Void", color="5", restriction="0", hold_turn="3", auto_release_prob="100",
                release_by_damage="0", restrict_skill="F", restrict_magic="F",
                hp_change_type="1", hp_change_max="15", hp_change_val="0",
                message_actor="%S vanished into the void!", message_enemy="%S vanished into the void!",
                message_already="%S is already inside the void!",
                message_affected="%S is hiding inside the void...",
                message_recovery="%S came back out of the void!")
    for k, v in vals.items():
        if e.find(k) is not None:
            e.find(k).text = v
    states.append(e)          # per-state T/F lists are stored truncated: nothing to resize
    return sid


def add_into_void(db, state_id):
    skills = db.find("skills")
    src = [x for x in skills if x.get("id") == "0393"][0]       # a self-targeted skill
    e = copy.deepcopy(src)
    new_id = len(skills) + 1
    e.set("id", f"{new_id:04d}")
    # RPG Maker 2000 cannot make a self-targeted skill *inflict* a state (that
    # flag is RPG2003-only): on yourself, listed states are *removed*. So Into
    # the Void heals (scales with Spirit) and shakes off Cream-like ailments.
    for k, v in dict(name="Into the Void", type="0", sp_cost="20", scope="2", power="60",
                     physical_rate="0", magical_rate="6", variance="2", hit="100",
                     affect_hp="T", affect_sp="F", affect_attack="F", affect_defense="F",
                     affect_spirit="F", affect_agility="F", absorb_damage="F",
                     ignore_defense="F", animation_id=str(ANIM_ERASE)).items():
        if e.find(k) is not None:
            e.find(k).text = v
    e.find("description").text = "Hides in the void: heals, cures Fear/Weak/Bleeding/Poison."
    e.find("using_message1").text = " hid inside the void!"
    e.find("using_message2").text = None
    set_flags(e, "state_effects", INTO_VOID_CURES)
    set_flags(e, "attribute_effects", set())
    skills.append(e)
    return new_id


def add_actor(db, skill_map, into_void=None):
    actors = db.find("actors")
    src = [a for a in actors if int(a.get("id")) == TEMPLATE][0]
    while len(actors) < CREAM - 1:
        blank = copy.deepcopy(src); blank.set("id", f"{len(actors) + 1:04d}")
        blank.find("name").text = None
        actors.append(blank)
    a = copy.deepcopy(src)
    a.set("id", f"{CREAM:04d}")
    a.find("name").text = DEFAULT_NAME
    a.find("title").text = "(S)/Void"
    blend = [x for x in actors if int(x.get("id")) == STAT_BLEND][0]
    pa, pb = a.find("parameters")[0], blend.find("parameters")[0]
    for tag in ("maxsp", "attack", "spirit", "agility", "defense"):
        va = [int(v) for v in (pa.findtext(tag) or "").split()]
        vb = [int(v) for v in (pb.findtext(tag) or "").split()]
        if va and len(va) == len(vb):
            mixed = [(x + y) // 2 for x, y in zip(va, vb)]
            if tag == "defense":
                mixed = [max(1, int(v * DEF_FACTOR)) for v in mixed]
            pa.find(tag).text = " ".join(map(str, mixed))
    for l in a.find("skills"):
        sid = int(l.findtext("skill_id"))
        l.find("skill_id").text = str(skill_map.get(sid, sid))
    if into_void:
        lst = a.find("skills")
        learn = copy.deepcopy(lst[0])
        learn.find("level").text = str(INTO_VOID_LEVEL)
        learn.find("skill_id").text = str(into_void)
        ride = copy.deepcopy(lst[0])
        ride.find("level").text = str(RIDE_LEVEL)
        ride.find("skill_id").text = str(RIDE_SKILL)
        items = sorted(list(lst) + [learn, ride], key=lambda l: int(l.findtext("level")))
        for l in list(lst):
            lst.remove(l)
        for k, l in enumerate(items, 1):
            l.set("id", f"{k:04d}")
            lst.append(l)
    actors.append(a)


# =============================================================== story

def gate(c):
    c.if_var(GATE[0], 0, GATE[1])


def void_add(c, V, n):
    c.var(V["void"], 1 if n > 0 else 2, 0, abs(n))
    c.if_var(V["void"], 3, 100)
    c.var(V["void"], 0, 0, 100)
    c.end_if()
    c.if_var(V["void"], 4, 0)
    c.var(V["void"], 0, 0, 0)
    c.end_if()


def key_choice(c, V, a, b, fa, fb, va, vb):
    """A key moment: the player's answer is the only thing that moves the Void."""
    c.add(10140, [0], f"{a}/{b}")
    c.add(20140, [0], a)
    c.indent += 1
    fa(c)
    void_add(c, V, va)
    c.add(10); c.indent -= 1
    c.add(20140, [1], b)
    c.indent += 1
    fb(c)
    void_add(c, V, vb)
    c.add(10); c.indent -= 1
    c.add(20141)


def choice(c, a, b):
    """Two-option choice; returns after both branches were written by callers."""
    c.add(10140, [0], f"{a}/{b}")


def night_1(c, V):
    c.narr("You woke up in the middle of the night.",
           "Something in the dark corner of the room was",
           "breathing.")
    c.me("\"(...It's hungry.\\| I can feel it even in my",
         "sleep.)\"")
    c.me("\"(It doesn't talk. It doesn't think.\\| It just...",
         "wants.)\"")


def night_2(c, V):
    c.say("Abdul", "\"Your Stand... When it appears, the air itself",
          "disappears.\\| I have never sensed anything like it.\"")
    c.say("Abdul", "\"Be careful.\\| A Stand like that could swallow",
          "its own user.\"")
    c.add(10140, [0], "I can control it./...Maybe I want it to.")
    c.add(20140, [0], "I can control it.")
    c.indent += 1
    c.me("\"I can control it.\\| I have to.\"")
    c.say("Abdul", "\"...Good. Hold on to that.\"")
    void_add(c, V, -12)
    c.add(10); c.indent -= 1
    c.add(20140, [1], "...Maybe I want it to.")
    c.indent += 1
    c.me("\"...Maybe I want it to.\"")
    c.say("Abdul", "\"......\"")
    void_add(c, V, 12)
    c.add(10); c.indent -= 1
    c.add(20141)


def night_3(c, V):
    c.say("Kakyoin", "\"Hierophant can't sense anything where your",
          "Stand passes.\\| It's like a hole in the world.\"")
    c.me("\"...Sorry.\"")
    c.say("Kakyoin", "\"Don't apologize.\\| Just...\\| don't disappear into",
          "it too, all right?\"")
    c.fp("kakyoin")


def night_4(c, V):
    c.say("Jotaro", "\"...Your Stand ate the bathroom door.\"")
    c.me("\"It was hungry.\\| I mean...\\| IT was hungry. Not me.\"")
    c.say("Jotaro", "\"Yare yare daze.\\| Keep it on a leash.\"")
    c.fp("jotaro")


def night_5(c, V):
    c.narr("That night, you dreamed of a golden voice.")
    c.say("???", "\"You and I are alike.\\| Your Stand does not",
          "create... It only erases.\"")
    c.say("???", "\"Come to Egypt.\\| Come to ME.\\| I will give your",
          "void a purpose.\"")
    c.add(10140, [0], "Never./...I'll think about it.")
    c.add(20140, [0], "Never.")
    c.indent += 1
    c.me("\"Never.\"")
    c.narr("You woke up drenched in sweat.", "Cream was curled up at the foot of the bed.")
    void_add(c, V, -15)
    c.add(10); c.indent -= 1
    c.add(20140, [1], "...I'll think about it.")
    c.indent += 1
    c.me("\"...I'll think about it.\"")
    c.say("???", "\"Fufufu...\\| Good.\"")
    c.var(V["whisper"], 0, 0, 1)
    void_add(c, V, 15)
    c.add(10); c.indent -= 1
    c.add(20141)


def night_6(c, V):
    c.say("Polnareff", "\"Mon ami... you look so far away lately.\\| Like",
          "you're not really here.\"")
    c.me("\"(...Am I?)\"")
    c.say("Polnareff", "\"Hey! Whatever's going on in that head of yours,",
          "you've got us. Got it?\"")
    key_choice(c, V, "Tell him the truth", "\"I'm fine.\"",
               lambda c: (c.me("\"...Sometimes I want to let it eat everything.\\|",
                               "Even me.\""),
                          c.say("Polnareff", "\"Then you tell me every time.\\| And I'll",
                                "drag you back.\\| Promise.\""),
                          c.fp("polnareff")),
               lambda c: (c.me("\"I'm fine.\""),
                          c.narr("Polnareff didn't believe you.\\| He let it go",
                                 "anyway.")),
               -12, 8)


def whisper(c, V):
    c.me("\"(Cream is restless tonight.)\"")


# (scene, minimum Void, actor that must be in the party)
NIGHTS = [(night_1, 0, None), (night_2, 0, "abdul"), (night_3, 0, "kakyoin"),
          (night_4, 0, "jotaro"), (night_5, 0, None), (night_6, 0, "polnareff")]


# =============================================================== more Cream

# ---- bosses that react to Cream ------------------------------------------------

def cb_tower(c, V):
    c.me("\"(A Stand that rips out tongues...\\| Cream rips",
         "out everything.)\"")


def cb_polnareff(c, V):
    c.say("Polnareff", "\"Hm? Your Stand...\\| It has no presence at all!\"")
    c.me("\"That's the point.\"")


def cb_dark_blue_moon(c, V):
    c.narr("Cream drank a hole into the water around you.")
    c.me("\"(The sea can't drown something that's already",
         "nothing.)\"")


def cb_wheel(c, V):
    c.me("\"Cream.\\| Eat the tires.\"")


def cb_lovers(c, V):
    c.me("\"(A Stand hiding inside a brain...\\| If Cream goes",
         "in there, it takes the brain with it.)\"")
    c.me("\"(...I'll have to be careful for once.)\"")


def cb_sun(c, V):
    c.me("\"(Cream can erase anything it touches...\\| except",
         "the sky.)\"")


def cb_death13(c, V):
    c.say("Death 13", "\"Lalalala~!\\| No Stands allowed in dreams!\"")
    c.me("\"(Cream isn't here.\\| For the first time in weeks,",
         "it's quiet...)\"")
    c.me("\"(...I hate it.)\"")


def cb_hol_horse(c, V):
    c.say("Hol Horse", "\"Heh. My bullets never miss!\"")
    c.me("\"They will now.\\| Cream eats bullets.\"")


def cb_rubber_soul(c, V):
    c.say("Rubber Soul", "\"Yellow Temperance eats anything it touches!\"")
    c.me("\"So does Cream.\\| Let's see who's hungrier.\"")


def cb_geb(c, V):
    c.me("\"(He can only hear us...\\| and Cream makes no sound",
         "at all.)\"")


def cb_pet_shop(c, V):
    c.me("\"(Ice missiles...\\| Cream doesn't even need to",
         "dodge. It just takes them.)\"")


def cb_darby(c, V):
    c.say("D'Arby", "\"I collect souls, you know.\"")
    c.me("\"And my Stand collects everything else.\"")


def cb_alessi(c, V):
    c.me("\"(If he turns me into a kid...\\| will Cream shrink",
         "too?)\"")
    c.narr("Cream peered out of the void, uneasy.")


MORE_SPECIAL = {87: cb_tower, 89: cb_polnareff, 96: cb_dark_blue_moon, 132: cb_wheel,
                135: cb_lovers, 136: cb_sun, 138: cb_death13, 162: cb_hol_horse,
                112: cb_rubber_soul, 33: cb_geb, 143: cb_pet_shop, 155: cb_darby, 59: cb_darby,
                142: cb_alessi}


# ---- story moments (only for the Cream user) -------------------------------------

def ca_abdul_flame(c, V):
    c.say("Abdul", "\"...Strange. The flames won't go anywhere near",
          "you, \\n[0].\"")
    c.say("Abdul", "\"It's as if your Stand leaves a hole in Magician's",
          "Red's sight.\"")
    c.me("\"(Then if something else like Cream shows up...\\|",
         "the flames won't see it either.)\"")


def ca_recognize(c, V):
    c.me("\"That's...\\| Cream.\"")
    c.me("\"(The same nothing as mine.\\| The exact same",
         "hunger.)\"")
    key_choice(c, V, "That's what I could become", "...It's beautiful",
               lambda c: c.me("\"(That's me, if I stop holding the leash.)\""),
               lambda c: c.me("\"(...How can something so empty be so",
                              "beautiful?)\""),
               -10, 15)
    c.me("\"ABDUL!\\| It's a void!\\| Your flames can't see it!\"")


def ca_vow(c, V):
    c.me("\"(Abdul...\\| Cream did that.\\| Not mine... but it",
         "was still Cream.)\"")
    key_choice(c, V, "With the same nothing", "As a Crusader",
               lambda c: c.me("\"(Then I'll pay him back with the same nothing he",
                              "used.\\| Piece by piece.)\""),
               lambda c: c.me("\"(Not like him.\\| I'll beat him the way Abdul",
                              "would have wanted.)\""),
               12, -12)


def ca_two_creams(c, V):
    c.me("\"(He doesn't know.\\| He doesn't know there are two",
         "of them in this mansion.)\"")
    key_choice(c, V, "Hunt him alone", "Stay with Polnareff",
               lambda c: c.me("\"(I could slip into the void and find him",
                              "first.\\| Two blind hunters.\\| Only one",
                              "comes out.)\""),
               lambda c: c.me("\"(No.\\| Polnareff needs eyes.\\| Cream can",
                              "wait.)\""),
               10, -10)


def ca_hold_back(c, V):
    c.me("\"(Cream wants to jump out.\\| ...Not yet. If we",
         "move now, he'll hear us.)\"")


def ca_dio_stairs(c, V):
    c.say("DIO", "\"And you...\\| vessel of the void.\\| Cream was never",
          "meant to stand beside these fools.\"")
    c.if_var(V["void"], 1, 60, has_else=True)
    c.narr("Cream leaned toward DIO, like a moth toward a", "flame.")
    c.me("\"(...Part of me wants to walk down those stairs.)\"")
    c.else_()
    c.me("\"(Cream doesn't belong to anyone.\\| Least of all",
         "you.)\"")
    c.end_if()


def ca_dio_room(c, V):
    c.say("DIO", "\"Vanilla Ice wielded that very Stand in my name.",
          "It would only be natural for you to do the same.\"")
    c.if_var(V["void"], 1, 60, has_else=True)
    c.me("\"(For a moment, Cream bowed its head to him.)\"")
    c.me("\"(...I pulled it back.)\"")
    c.else_()
    c.me("\"(Cream doesn't kneel.\\| Neither do I.)\"")
    c.end_if()


def ca_betrayal(c, V):
    c.me("\"(Cream has never been this quiet.\\| It's...",
         "content here.)\"")
    c.me("\"(That scares me more than DIO does.)\"")


def ca_stir(c, V):
    c.narr("Somewhere in the mansion, a Stand twitched in the",
           "dark... as if it had heard its own name.")


def ca_polnareff_explain(c, V):
    c.me("\"Mine doesn't have a power to explain.\\| It just",
         "erases.\"")


def ca_why_come(c, V):
    key_choice(c, V, "To keep it away from people", "So it can eat DIO's men",
               lambda c: c.me("\"(...Because if I stay home, Cream will eat",
                              "something it shouldn't.\\| Better somewhere",
                              "I can watch it.)\""),
               lambda c: c.me("\"(...Because it's hungry.\\| And DIO's men",
                              "look delicious.)\""),
               -8, 10)


def ca_steel_lore(c, V):
    c.say("Steel", "\"...How curious.\\| Your Stand is a mirror of",
          "another.\\| Somewhere, a man who serves DIO wields",
          "the very same void.\"")
    c.say("Steel", "\"Two Creams cannot share one world forever.",
          "Remember that.\"")
    c.say("Steel", "\"Tell me.\\| When you look into its mouth, what do",
          "you feel?\"")
    key_choice(c, V, "Fear", "...Home",
               lambda c: c.me("\"...Fear.\\| Good.\\| Fear keeps it on a leash.\""),
               lambda c: c.me("\"...Like I'm finally home.\""),
               -5, 10)


MAP_ANCHORS = [
    (2, "You can see it, I presume?", ca_steel_lore),
    (266, "These flames can detect life.", ca_abdul_flame),
    (267, "Neither my flame nor Iggy's nose could", ca_recognize),
    (268, "Killing Abdul has only made my Chariot faster", ca_vow),
    (269, "You're all powerless before me, Vanilla Ice", ca_two_creams),
    (270, "Iggy's losing blood", ca_hold_back),
    (273, "If you wish to join me, step down", ca_dio_stairs),
    (299, "Won't you serve under me, DIO?", ca_dio_room),
    (342, "Come back to me", ca_betrayal),
    (264, "Come in... Vanilla Ice.", ca_stir),
    (23, "It wouldn't be very knightly of me", ca_polnareff_explain),
    (25, "Why do you want to come with us?", ca_why_come),
]


# ---- quiet nights (when no Void scene is due) -------------------------------------

def q_key(c, V):
    c.narr("Cream ate the hotel room key.\\| Again.")
    c.say("Joseph", "\"That's coming out of your allowance, kid!\"")


def q_pillow(c, V):
    c.narr("You fed Cream a pillow so it would let you sleep.")
    c.me("\"(...We're out of pillows.)\"")


def q_cherries(c, V):
    c.say("Kakyoin", "\"...Where did my cherries go?\"")
    c.me("\"......\"")
    c.say("Kakyoin", "\"......\"")
    c.me("\"I'll buy you more.\"")


def q_iggy(c, V):
    c.narr("Iggy, of all creatures, fell asleep right next to",
           "the void.")
    c.me("\"(Maybe he likes Cream because it never asks him",
         "for anything.)\"")


def q_hair_gel(c, V):
    c.say("Polnareff", "\"Your Stand ate my hair gel!\\| Do you have ANY",
          "idea how hard that is to find in this country?!\"")


def q_staring(c, V):
    c.say("Jotaro", "\"...Your Stand is staring at me.\"")
    c.me("\"Its eyes don't work like that.\"")
    c.say("Jotaro", "\"It's still staring.\"")


def q_pickpocket(c, V):
    c.narr("A pickpocket put his hand in your bag at the",
           "market today.")
    c.narr("He pulled it back out.\\| Most of it.")
    c.me("\"(I watched him look at his wrist for a long time.\\|",
         "I didn't feel anything.\\| That's the part that",
         "scares me.)\"")


def q_dog(c, V):
    c.say("Joseph", "\"Kid... the stray dog that kept biting Iggy.\\|",
          "Where did it go?\"")
    c.me("\"It left.\"")
    c.say("Joseph", "\"...Left WHERE?\"")
    c.me("\"Somewhere it can't come back from.\"")
    c.say("Joseph", "\"......OH MY GOD.\"")


def q_mirror(c, V):
    c.narr("You stared at the mirror in the hotel bathroom",
           "for an hour.")
    c.me("\"(If Cream ate me starting from the feet, how far",
         "up would it go before I stopped it?)\"")
    c.me("\"(...Would I stop it?)\"")


def q_waiter(c, V):
    c.narr("At dinner, a waiter spat in Polnareff's soup",
           "when he thought no one was looking.")
    c.narr("Ten minutes later, the waiter's tray, the soup,",
           "and two of his fingers were gone.")
    c.say("Polnareff", "\"...Mon ami.\\| I appreciate it.\\| I really do.\\|",
          "Please never do that again.\"")


def q_sound(c, V):
    c.say("Kakyoin", "\"You were humming in your sleep.\\| 'Gaon...",
          "gaon...' over and over.\"")
    c.me("\"It's the sound it makes.\\| When something stops",
         "existing.\"")
    c.say("Kakyoin", "\"......And you HUM it?\"")


def q_holes(c, V):
    c.narr("In the morning, the hotel wall had six perfectly",
           "round holes in it, in a straight line.")
    c.narr("The last one ended right above Jotaro's pillow.")
    c.say("Jotaro", "\"......Explain.\"")
    c.me("\"It sleepwalks.\\| ...I think.\"")
    c.say("Jotaro", "\"Then sleep in the bathtub.\"")


QUIET = [(q_key, "joseph"), (q_pillow, None), (q_cherries, "kakyoin"), (q_iggy, "iggy"),
         (q_hair_gel, "polnareff"), (q_staring, "jotaro"), (q_pickpocket, None),
         (q_dog, "joseph"), (q_mirror, None), (q_waiter, "polnareff"), (q_sound, "kakyoin"),
         (q_holes, "jotaro")]


def quiet_night(c, V):
    for i, (scene, who) in enumerate(QUIET):
        c.if_var(V["quiet"], 0, i)
        if who:
            c._if([5, ACT[who], 0, 0, 0], True)
            scene(c, V)
            c.else_()
            q_pillow(c, V)
            c.end_if()
        else:
            scene(c, V)
        c.end_if()
    c.var(V["quiet"], 1, 0, 1)
    c.var(V["quiet"], 5, 0, len(QUIET))


# ---- more chats -----------------------------------------------------------------------

TALK_MORE = {
    "jotaro": [lambda c: (c.say("Jotaro", "\"How strong is it, really?\""),
                          c.me("\"Strong enough that I never let it touch",
                               "anything I care about.\""),
                          c.say("Jotaro", "\"...Good answer.\"")),
               lambda c: (c.say("Jotaro", "\"That guy at the dock.\\| His leg.\\| Was that",
                                "you?\""),
                          c.me("\"He pushed the old lady.\""),
                          c.say("Jotaro", "\"...So you took his LEG?\""),
                          c.me("\"Only the part below the knee.\\| I'm not a",
                               "monster.\""))],
    "kakyoin": [lambda c: (c.say("Kakyoin", "\"Hierophant and your Stand... I think they're",
                                 "afraid of each other.\""),
                           c.me("\"Cream isn't afraid of anything.\""),
                           c.say("Kakyoin", "\"That's exactly what scares Hierophant.\"")),
                lambda c: (c.say("Kakyoin", "\"When it erases someone...\\| where do they go?\""),
                           c.me("\"Into the dark space.\\| In pieces.\\| Forever.\""),
                           c.me("\"...Sometimes I think I can hear them in there.\""),
                           c.say("Kakyoin", "\"......Please stop smiling when you say that.\""))],
    "joseph": [lambda c: (c.say("Joseph", "\"In my day, Stands didn't EAT things!\""),
                          c.me("\"In your day, there were no Stands.\""),
                          c.say("Joseph", "\"...Touche.\""))],
    "abdul": [lambda c: (c.say("Abdul", "\"Whatever happens, never let that void decide",
                               "for you.\""),
                         c.me("\"...I'll try.\"")),
              lambda c: (c.say("Abdul", "\"The man who attacked us yesterday... the",
                               "police found only his shoes.\""),
                         c.me("\"His feet were in them, right?\""),
                         c.say("Abdul", "\"......\""),
                         c.me("\"Then they found more than I left.\""))],
    "polnareff": [lambda c: (c.say("Polnareff", "\"Can it eat my laundry? Asking for a friend.\""),
                             c.me("\"It can.\\| It won't give it back, though.\""))],
    "iggy": [lambda c: (c.narr("Iggy dropped a coffee gum wrapper into the void.",
                               "...Then looked at you, expectantly."),
                        c.me("\"It's not a trash can.\""))],
}


def ce_night(V):
    c = Story()
    c.comment("Cream: one night scene in order (the Void only moves by choices)")
    gate(c)
    c.var(V["done"], 0, 0, 0)
    for i, (scene, need, who) in enumerate(NIGHTS):
        c.if_var(V["stage"], 0, i)
        c.if_var(V["void"], 1, need)
        if who:
            c._if([5, ACT[who], 0, 0, 0], False)
        scene(c, V)
        c.var(V["stage"], 1, 0, 1)
        c.var(V["done"], 0, 0, 1)
        if who:
            c.end_if()
        c.end_if()
        c.end_if()
    c.if_var(V["done"], 0, 0)
    c.if_var(V["void"], 1, 70, has_else=True)
    whisper(c, V)
    c.else_()
    quiet_night(c, V)
    c.end_if()
    c.end_if()
    c.end_if()
    return c.list


def b_vanilla(c, V):
    c.say("Vanilla Ice", "\"That Stand...\\| CREAM?!\\| Impossible!\"")
    c.say("Vanilla Ice", "\"Lord DIO's gift belongs to me alone!\\| You",
          "stole it! You FILTHY thief!\"")
    c.me("\"It doesn't belong to anyone.\\| It just eats.\"")
    c.if_sw(SW_ABDUL_DEAD)
    c.me("\"...Abdul.\"")
    c.me("\"(Cream knows what you did.\\| For the first time,",
         "it and I want exactly the same thing.)\"")
    key_choice(c, V, "For Abdul", "For Cream",
               lambda c: c.me("\"This is for Abdul.\\| Not for my Stand.\""),
               lambda c: c.me("\"Cream wants its other half back.\\| Let's give",
                              "it to it.\""),
               -10, 10)
    c.end_if()
    c.say("Vanilla Ice", "\"I'll erase you, and take back what's MINE!\"")


def m_vanilla(c, V):
    c.say("Vanilla Ice", "\"Why...\\| Why does your void obey you?!\"")
    c.me("\"It doesn't obey.\\| We just agree.\"")


def b_dio(c, V):
    c.say("DIO", "\"So...\\| the void has chosen you as well.\\| Vanilla",
          "Ice's power, in another vessel.\"")
    c.if_var(V["void"], 1, 60)
    c.say("DIO", "\"I can smell it on you.\\| Kneel, and I will give",
          "you a place at my side.\"")
    c.if_var(V["whisper"], 0, 1, has_else=True)
    c.me("\"I said I'd think about it.\\| ...I did.\\| The",
         "answer is no.\"")
    c.else_()
    c.me("\"No.\"")
    c.end_if()
    c.end_if()
    c.say("DIO", "\"Then be erased by your own kind!\"")


def frenzy(c, V):
    """High Void: Cream sometimes lunges out on its own (Berserk)."""
    c.if_var(V["void"], 1, 70)
    c.rand(V["roll"], 0, 3)
    c.if_var(V["roll"], 0, 0)
    c.narr("Cream lunged out of the void on its own!")
    c.add(10480, [1, CREAM, 0, ST_BERSERK])
    c.end_if()
    c.end_if()


# ---- Ride: the user climbs inside Cream's void and flies (the airship) ----------

CE_RIDE, CE_RIDING = 56, 57
SW_RIDING, SW_RADIO, SW_RIDE = 354, 524, 355
VAR_RIDE_MAP, VAR_RIDE_X, VAR_RIDE_Y, VAR_KEYS = 126, 127, 128, 130
AIRSHIP = 2
VOID_SPRITE = ("cream-void", 0)        # made by cream_assets.py from the game's void spheres


def ride_board(V):
    """Inserted in 'Ride Stand' right after the party position is stored."""
    c = Story()
    c._if([5, CREAM, 0, 0, 0], False)
    c.add(10650, [AIRSHIP, VOID_SPRITE[1]], VOID_SPRITE[0])
    c.add(10850, [AIRSHIP, 1, VAR_RIDE_MAP, VAR_RIDE_X, VAR_RIDE_Y])
    c.se("Darkness1")
    c.narr("You climbed inside Cream's void.",
           "The world outside went silent.")
    c.add(10840)
    c.add(11960, [0])
    c.switch(SW_RIDING, True)
    c.switch(SW_RADIO, False)
    c.switch(SW_RIDE, False)
    c.add(12310)                                  # done: skip the ground-mount code
    c.end_if()
    return c.list


def ride_fly():
    """'Riding' for the airship: action key asks to come out of the void."""
    c = Story()
    c.add(11610, [VAR_KEYS, 1, 0, 1, 1, 1, 1, 1])
    c.if_var(VAR_KEYS, 0, 5)
    c.narr("Come out of the void here?")
    c.add(10140, [2], "Yes/No")
    c.add(20140, [0], "Yes")
    c.indent += 1
    c.add(10840)
    c.add(10)
    c.indent -= 1
    c.add(20140, [1], "No")
    c.indent += 1
    c.add(10)
    c.indent -= 1
    c.add(20141)
    c.end_if()
    return c.list


def ride_landed():
    """After landing: hide the void sphere and stop riding."""
    c = Story()
    c.add(11960, [1])
    c.switch(SW_RADIO, True)
    c.add(10850, [AIRSHIP, 0, 8, 2, 5])
    c.switch(SW_RIDING, False)
    return c.list


def patch_ride(by_id, V):
    ride = [cmd_tuple(e) for e in by_id[CE_RIDE].find("event_commands")]
    k = next(i for i, c in enumerate(ride) if c[0] == 10820) + 1      # after "store party position"
    set_commands(by_id[CE_RIDE], ride[:k] + ride_board(V) + ride[k:])
    riding = [cmd_tuple(e) for e in by_id[CE_RIDING].find("event_commands")]
    # in the airship -> fly; else, if Cream's void was being ridden -> landed; else original
    c = Story()
    c._if([7, AIRSHIP, 0, 0, 0], True)
    c.list += shifted(ride_fly(), 1)
    c.add(10)
    c.indent = 0
    c.add(22010)
    c.indent = 1
    c._if([5, CREAM, 0, 0, 0], True)
    c.list += shifted(ride_landed(), 2)
    c.add(10)
    c.indent = 1
    c.add(22010)
    c.list += shifted(riding, 2)
    c.list.append((10, 2, "", []))
    c.list.append((22011, 1, "", []))
    c.list.append((10, 1, "", []))
    c.list.append((22011, 0, "", []))
    set_commands(by_id[CE_RIDING], c.list)


# ---- endings ------------------------------------------------------------------------

SW_ALLIED_DIO, SW_KAKYOIN_DEAD = 1065, 215


def ending_lines(c, V):
    """Cream's part of the epilogue (no 'As for me' header)."""
    c.if_sw(SW_ALLIED_DIO, True, has_else=True)
    # walked down DIO's stairs
    c.narr("In the end, I walked down the stairs.",
           "DIO gave Cream a purpose, and Cream gave him",
           "whatever he pointed at.")
    c.narr("The Joestars never found my body.\\| There was",
           "nothing left to find.")
    c.else_()
    c.if_var(V["void"], 1, 80, has_else=True)
    c.if_var(V["whisper"], 0, 1, has_else=True)
    # Event Horizon: she goes into the void and does not come back
    c.narr("One night, I climbed inside Cream...\\| and I",
           "didn't come back out.")
    c.narr("Jotaro still walks past the empty lot behind the",
           "school sometimes.\\| There's a hole there, shaped",
           "like a perfect sphere.")
    c.narr("He says it's just a hole.\\| He still stops to look.")
    c.else_()
    c.narr("Some nights I still hear that golden voice.",
           "I don't answer.\\| Cream doesn't either.\\|",
           "...Not yet.")
    c.end_if()
    c.else_()
    c.if_var(V["void"], 1, 40, has_else=True)
    # Night Shift
    c.narr("I work nights now, for the Speedwagon Foundation,",
           "making certain things disappear for good.",
           "Nobody asks where they go.")
    c.else_()
    # Hollow Peace
    c.narr("I never let Cream eat anything again.",
           "Most days it sleeps in the dark corner of my room.",
           "When I dream, I dream in color again.")
    c.end_if()
    c.end_if()
    # what happened to the people Cream took from her
    c.if_sw(SW_ABDUL_DEAD, False)
    c.narr("Abdul visits once a year.\\| He still flinches when",
           "Cream shows up.\\| ...Then he laughs.")
    c.end_if()
    c.if_sw(SW_KAKYOIN_DEAD, True)
    c.narr("I asked Cream once if it could give back what it",
           "erases.\\| It can't.\\| Nothing can.")
    c.end_if()
    c.end_if()


def ce_endings(V, ce_neet_future):
    c = Story()
    c.comment("Cream endings: Allied with DIO / Event Horizon / Golden voice /")
    c.comment("Night Shift / Hollow Peace, plus Abdul and Kakyoin codas")
    if ce_neet_future:
        c.if_var(28, 0, 5, has_else=True)       # NEET look: her own epilogue first
        c.call_ce(ce_neet_future)
        ending_lines(c, V)
        c.else_()
    c.narr("As for me...\\|")
    ending_lines(c, V)
    if ce_neet_future:
        c.end_if()
    return c.list


def ce_future(V):
    c = Story()
    c.comment("Cream: epilogue, depends on the Void")
    c.narr("As for me...\\|")
    c.if_var(V["void"], 4, 40)
    c.narr("I never let Cream eat anything again.",
           "Most days it sleeps in the dark corner of my",
           "room.\\| ...So do I, sometimes.")
    c.end_if()
    c.if_var(V["void"], 1, 40)
    c.if_var(V["void"], 4, 80)
    c.narr("I work nights now, for the Speedwagon Foundation,",
           "making certain things disappear for good.",
           "Nobody asks where they go.")
    c.end_if()
    c.end_if()
    c.if_var(V["void"], 1, 80)
    c.narr("Some nights, I still hear that golden voice.",
           "I don't answer.\\| Cream doesn't either.",
           "...Not yet.")
    c.end_if()
    return c.list


TALKS = {
    "jotaro": lambda c: (c.say("Jotaro", "\"...Your Stand doesn't have a voice?\""),
                         c.me("\"It has a mouth.\\| That's enough.\"")),
    "kakyoin": lambda c: (c.say("Kakyoin", "\"Does it ever... spit things back out?\""),
                          c.me("\"Sometimes.\\| You don't want to know what.\"")),
    "joseph": lambda c: (c.say("Joseph", "\"Hermit Purple can't even photograph that",
                               "thing of yours! The film comes out all black!\""),),
    "abdul": lambda c: (c.say("Abdul", "\"When your Stand appears, Magician's Red's",
                              "flames lean toward it...\\| As if it were breathing",
                              "them in.\""),),
    "polnareff": lambda c: (c.say("Polnareff", "\"Keep that thing away from my hair!\""),
                            c.me("\"...It's not interested in your hair.\""),
                            c.say("Polnareff", "\"How do you know?!\"")),
    "iggy": lambda c: (c.narr("Iggy is growling at the empty air next to you.",
                              "...Right where Cream is."),),
}

INSERTS = [   # extra lines after messages inside the Cream blocks
    ("\"Cream!\"", lambda c: c.narr("Where Cream appeared, the air simply... stopped",
                                    "existing.")),
]


def wrap_gate(cmds, new_cmds, roll_var=None):
    c = Story()
    if roll_var:
        c.var(roll_var, 0, 0, 1)
        gate(c)
        c.rand(roll_var, 0, 2)
        c.end_if()
        c._if([1, roll_var, 0, 0, 0], True)
    else:
        c._if([1, GATE[0], 0, GATE[1], 0], True)
    head = c.list
    return head + shifted(new_cmds, 1) + [(10, 1, "", []), (22010, 0, "", [])] + \
        shifted(cmds, 1) + [(10, 1, "", []), (22011, 0, "", [])]


def story(fn, *a):
    c = Story()
    fn(c, *a)
    return c.list


def patch_db(db, stats):
    skill_map = add_skills(db)
    void_state = add_void_state(db)
    into_void = add_into_void(db, void_state)
    add_actor(db, skill_map, into_void)
    stats["void state"] = void_state
    stats["into the void"] = into_void
    mapper = Mapper(skill_map)
    stats["skills"] = len(skill_map)

    vars_el = db.find("variables")
    def var(name):
        vid = len(vars_el) + 1
        ET.SubElement(ET.SubElement(vars_el, "Variable", id=f"{vid:04d}"), "name").text = name
        return vid
    V = {k: var(f"Cream {k}") for k in ("void", "stage", "done", "whisper", "roll", "roll2", "battle", "quiet")}
    mapper.V = V
    sws = db.find("switches")
    mapper.sw_start = len(sws) + 1
    ET.SubElement(ET.SubElement(sws, "Switch", id=f"{mapper.sw_start:04d}"), "name").text = "Cream Start"
    stats["switch"] = mapper.sw_start

    # clone Red Garland blocks first (so the new events below are not cloned)
    for lst in db.iter("event_commands"):
        cmds = [cmd_tuple(e) for e in lst]
        new, n = clone_template_blocks(cmds, mapper)
        new, d = duplicate_graphics(new, mapper)
        if n or d:
            for e in list(lst):
                lst.remove(e)
            for t in new:
                lst.append(make_cmd(*t))
            stats["blocks"] += n
            stats["graphics"] += d

    ces = db.find("commonevents")
    by_id = {int(c.get("id")): c for c in ces}
    ce_n = add_common_event(ces, "Cream Night", 5, None, ce_night(V))
    hotel = [cmd_tuple(e) for e in by_id[CE_HOTEL].find("event_commands")]
    k = next(i for i, c in enumerate(hotel) if c[0] == 11510 and c[1] == 0)
    set_commands(by_id[CE_HOTEL], hotel[:k] + [(12330, 0, "", [0, ce_n, 0])] + hotel[k:])

    neet_future = next((int(c.get("id")) for c in ces if c.findtext("name") == "NEET Future"), None)
    ce_f = add_common_event(ces, "Cream Endings", 5, None, ce_endings(V, neet_future))
    patch_ride(by_id, V)
    fut = [cmd_tuple(e) for e in by_id[CE_FUTURE].find("event_commands")]
    set_commands(by_id[CE_FUTURE], wrap_gate(fut, [(12330, 0, "", [0, ce_f, 0])]))

    for ce_id, who in CE_TALK.items():
        orig = [cmd_tuple(e) for e in by_id[ce_id].find("event_commands")]
        options = [TALKS[who]] + TALK_MORE.get(who, [])
        c = Story()
        c.rand(V["roll2"], 0, len(options) - 1)
        for k, fn in enumerate(options):
            c.if_var(V["roll2"], 0, k)
            fn(c)
            c.end_if()
        set_commands(by_id[ce_id], wrap_gate(orig, c.list, V["roll"]))

    # every battle feeds the Void a little; Vanilla Ice and DIO react
    special = {144: (b_vanilla, m_vanilla), 212: (b_vanilla, m_vanilla), 49: (b_vanilla, None),
               54: (b_vanilla, None), 145: (b_dio, None), 147: (b_dio, None), 150: (b_dio, None)}
    for tid, fn in MORE_SPECIAL.items():
        special.setdefault(tid, (fn, None))
    for tr in db.find("troops"):
        if not tr.findtext("name"):
            continue
        tid = int(tr.get("id"))
        pages = tr.find("pages")
        c = Story()
        c.var(V["battle"], 0, 0, 0)
        gate(c)
        frenzy(c, V)
        if tid in special:
            special[tid][0](c, V)
        c.end_if()
        pages.append(troop_page(len(pages) + 1, c.list, turn=(0, 0)))
        if tid in special and special[tid][1]:
            c = Story()
            gate(c)
            c.if_var(V["battle"], 0, 0)
            c.var(V["battle"], 0, 0, 1)
            special[tid][1](c, V)
            c.end_if()
            c.end_if()
            pages.append(troop_page(len(pages) + 1, c.list, enemy_hp=(0, 1, 50)))
        stats["troops"] += 1
    stats["vars"] = f"{min(V.values())}-{max(V.values())}"
    stats["common events"] = f"{ce_n}-{ce_f}"
    return mapper


# =============================================================== maps

def stand_choice(cmds, mapper):
    """Add '???' (Cream) to 'Please select a Stand range'."""
    out, i, n = list(cmds), 0, 0
    while i < len(out):
        code, ind, s, p = out[i]
        if code == 10140 and s == "Short/Middle/Long":
            end = i + 1
            while not (out[end][0] == 20141 and out[end][1] == ind):
                end += 1
            # Red Garland's offer: picture ... Yes/No; take its "Yes" body
            k = next((j for j in range(i, end) if out[j][0] == 11110 and out[j][2] == "RedGarland"), None)
            if k is None:                       # a menu without the Stand cards: leave it
                i += 1
                continue
            yes = next(j for j in range(k, end) if out[j][0] == 20140 and out[j][2] == "Yes")
            no = next(j for j in range(yes + 1, end) if out[j][0] == 20140 and out[j][1] == out[yes][1])
            yes_body = [mapper.cmd(*c) for c in out[yes + 1:no]]
            assert yes_body, "empty Yes body"
            pic = mapper.cmd(*out[k])
            d = ind + 1
            c = Story()
            c.add(10110, [], "How about...")
            c.add(20110, [], "A Stand that devours everything it touches?")
            c.say("Abdul", "\"...No range. No shape.\\| Only an appetite.\\|",
                  "Are you certain?\"")
            c.add(10140, [2], "Yes/No")
            c.add(20140, [0], "Yes")
            case = [(20140, ind, "???", [3]), (pic[0], d, pic[2], pic[3])] + shifted(c.list, d)
            case += [(cc, dd - out[yes][1] + d, ss, pp) for cc, dd, ss, pp in yes_body]
            case += [(20140, d, "No", [1]), (11130, d + 1, "", [pic[3][0]]), (10, d + 1, "", []),
                     (20141, d, "", []), (10, d, "", [])]
            out[i] = (code, ind, "Short/Middle/Long/???", p)
            out = out[:end] + case + out[end:]
            # 'Start with Cream' chosen: skip the menu and hand Cream over
            top = max(k for k in range(i) if out[k][0] == 10110 and out[k][1] == ind)
            c = Story()
            c.add(10110, [], "...Your Stand found you before I could.")
            c.add(20110, [], "A Stand that devours everything it touches.")
            c.say("Abdul", "\"...No range. No shape.\\| Only an appetite.\\|",
                  "Take care of it... and of yourself.\"")
            direct = [(12010, ind, "", [0, mapper.sw_start, 0, 0, 0, 0]),
                      (pic[0], ind + 1, pic[2], pic[3])] + shifted(c.list, ind + 1)
            direct += [(cc, dd - out[yes][1] + ind, ss, pp) for cc, dd, ss, pp in yes_body]
            direct += [(10, ind + 1, "", []), (22011, ind, "", [])]
            out = out[:top] + direct + out[top:]
            n += 1
        i += 1
    return out, n


def start_offer(cmds, sw_start):
    """Right after New Game (before Steel's explanation): 'Start with Cream?'.
    Yes takes the 'skip personality evaluation' path (difficulty, then Abdul),
    and Abdul hands over Cream directly (see stand_choice)."""
    for i, (code, ind, s, p) in enumerate(cmds):
        if code == 12010 and p[:5] == [1, VAR_CLEARED, 0, 2, 1]:
            end = i + 1
            while not (cmds[end][0] == 22011 and cmds[end][1] == ind):
                end += 1
            if not any("skip personality evaluation" in cmds[j][2] for j in range(i, end)):
                continue
            yes = next(j for j in range(i, end) if cmds[j][0] == 20140 and cmds[j][2] == "Yes")
            no = next(j for j in range(yes + 1, end) if cmds[j][0] == 20140 and cmds[j][1] == cmds[yes][1])
            body = cmds[yes + 1:no]                       # difficulty, skip switch, go to Abdul
            # insert before the call to Steel's explanation that precedes this block
            at = max((k for k in range(i) if cmds[k][0] == 12330 and cmds[k][3][:2] == [1, 5]), default=i)
            c = Story()
            c.narr("Start the game with Cream,", "the Stand of Vanilla Ice?")
            c.narr("(This skips the personality test, so you miss",
                   "some of its stat bonuses.)")
            c.add(10140, [2], "Yes, start with Cream/No")
            c.add(20140, [0], "Yes, start with Cream")
            c.indent += 1
            c.switch(sw_start, True)
            c.indent -= 1
            c.list += [(cc, dd - body[0][1] + c.indent + 1, ss, pp) for cc, dd, ss, pp in body]
            c.add(20140, [1], "No")
            c.indent += 1
            c.add(10)
            c.indent -= 1
            c.add(20141)
            block = shifted(c.list, cmds[at][1])
            return cmds[:at] + block + cmds[at:], 1
    return cmds, 0


SW_SKIP_EVALUATION = 680


def start_offer_first_run(cmds, sw_start):
    """First playthrough (the opening page with no 'skip evaluation' offer):
    ask right after 'Start the game', before the difficulty question. Yes turns
    on 'skip evaluation' + 'Cream Start'; the normal flow (difficulty, then
    Abdul) continues and Abdul hands Cream over."""
    for i, (code, ind, s, p) in enumerate(cmds):
        if code == 10110 and "it looks like this is your first time" in s:
            c = Story()
            c.narr("Start the game with Cream,", "the Stand of Vanilla Ice?")
            c.narr("(This skips the personality test, so you miss",
                   "some of its stat bonuses.)")
            c.add(10140, [2], "Yes, start with Cream/No")
            c.add(20140, [0], "Yes, start with Cream")
            c.indent += 1
            c.switch(sw_start, True)
            c.switch(SW_SKIP_EVALUATION, True)
            c.add(10)
            c.indent -= 1
            c.add(20140, [1], "No")
            c.indent += 1
            c.add(10)
            c.indent -= 1
            c.add(20141)
            return cmds[:i] + shifted(c.list, ind) + cmds[i:], 1
    return cmds, 0


def other_stand_branches(cmds):
    """Index of the first 'if actor 28..44 in party' that sets a Stand sprite,
    if the list has no branch for the template (Red Garland is the default)."""
    first = None
    for i, (code, ind, s, p) in enumerate(cmds):
        if code == 12010 and p and p[0] == 5 and p[1] in (TEMPLATE, CREAM):
            return None, None
        if first is None and code == 12010 and p and p[0] == 5 and 28 <= p[1] <= 44 and p[2] == 0:
            j = i + 1
            while j < len(cmds) and not (cmds[j][0] in (22010, 22011) and cmds[j][1] == ind):
                if cmds[j][0] == 11330 and any(n.startswith(("jojo-orisuta", "jojo-stand"))
                                               for n, _ in decode_route(cmds[j][3])):
                    first = (i, cmds[j][3][:4])
                    break
                j += 1
    return first if first else (None, None)


def decode_route(p):
    out, i = [], 4
    try:
        while i < len(p):
            c = p[i]
            if c in (32, 33):
                i += 2
            elif c == 34:
                n = p[i + 1]; out.append(("".join(chr(x) for x in p[i + 2:i + 2 + n]), p[i + 2 + n])); i += 3 + n
            elif c == 35:
                n = p[i + 1]; i += 5 + n
            else:
                i += 1
    except IndexError:
        pass
    return out


def add_default_branch(cmds):
    """Red Garland is the default look of this Stand event: give Cream its own branch."""
    i, header = other_stand_branches(cmds)
    if i is None:
        return cmds, 0
    ind = cmds[i][1]
    name, idx = GRAPHICS[("jojo-orisuta01", 0)]
    route = list(header) + [34, len(name)] + [ord(ch) for ch in name] + [idx]
    block = [(12010, ind, "", [5, CREAM, 0, 0, 0, 0]), (11330, ind + 1, "", route),
             (10, ind + 1, "", []), (22011, ind, "", [])]
    return cmds[:i] + block + cmds[i:], 1


def clone_pages(root, mapper):
    """Event pages shown only when actor 27 is in the party get a twin for 82."""
    n = 0
    for ev in root.iter("Event"):
        pages = ev.find("pages")
        if pages is None:
            continue
        new_pages = []
        for pg in list(pages):
            new_pages.append(pg)
            cond = pg.find("condition")[0]
            if cond.find("flags")[0].findtext("actor") == "T" and cond.findtext("actor_id") == str(TEMPLATE):
                twin = copy.deepcopy(pg)
                twin.find("condition")[0].find("actor_id").text = str(CREAM)
                key = (twin.findtext("character_name") or "", int(twin.findtext("character_index") or 0))
                if key in GRAPHICS:
                    twin.find("character_name").text, idx = GRAPHICS[key]
                    twin.find("character_index").text = str(idx)
                lst = twin.find("event_commands")
                cmds, _ = clone_template_blocks([cmd_tuple(e) for e in lst], mapper)
                cmds = [mapper.cmd(*c) for c in cmds]
                for e in list(lst):
                    lst.remove(e)
                for t in cmds:
                    lst.append(make_cmd(*t))
                new_pages.append(twin)
                n += 1
        if len(new_pages) != len(pages):
            for pg in list(pages):
                pages.remove(pg)
            for k, pg in enumerate(new_pages, 1):
                pg.set("id", f"{k:04d}")
                pages.append(pg)
    return n


def patch_map(root, mapper, stats, map_id=None):
    changed = False
    anchors = [(a, story(fn, mapper.V)) for m, a, fn in MAP_ANCHORS if m == map_id]
    k = clone_pages(root, mapper)
    if k:
        stats["pages"] = stats.get("pages", 0) + k
        changed = True
    for lst in root.iter("event_commands"):
        cmds = [cmd_tuple(e) for e in lst]
        new, n = clone_template_blocks(cmds, mapper)
        new, d = duplicate_graphics(new, mapper)
        new, m = stand_choice(new, mapper)
        new, offer = start_offer(new, mapper.sw_start)
        if not offer:
            new, offer = start_offer_first_run(new, mapper.sw_start)
        stats["first-run offer"] = stats.get("first-run offer", 0) + offer
        m += offer
        new, dflt = add_default_branch(new)
        stats["default sprites"] = stats.get("default sprites", 0) + dflt
        d += dflt
        for anchor, scene in anchors:
            new, k = insert_after_message(new, anchor, scene, cond=[1, GATE[0], 0, GATE[1], 0, 0])
            stats["story moments"] = stats.get("story moments", 0) + k
            m += k
        if n:
            for anchor, fn in INSERTS:
                c = Story(); fn(c)
                new, k = insert_after_message(new, anchor, c.list)
                stats["inserts"] += k
        if n or d or m:
            for e in list(lst):
                lst.remove(e)
            for t in new:
                lst.append(make_cmd(*t))
            stats["blocks"] += n
            stats["graphics"] += d
            stats["menus"] += m
            changed = True
    return changed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game")
    ap.add_argument("--lcf2xml", required=True)
    a = ap.parse_args()
    stats = {"blocks": 0, "graphics": 0, "menus": 0, "inserts": 0, "troops": 0, "maps": 0}
    with tempfile.TemporaryDirectory() as tmp:
        def conv(path):
            subprocess.run([a.lcf2xml, path], cwd=tmp, check=True, capture_output=True)
        conv(os.path.join(a.game, "RPG_RT.ldb"))
        edb = os.path.join(tmp, "RPG_RT.edb")
        tree = ET.parse(edb)
        mapper = patch_db(tree.getroot()[0], stats)
        tree.write(edb, encoding="utf-8", xml_declaration=True)
        conv(edb)
        shutil.copy(os.path.join(tmp, "RPG_RT.ldb"), os.path.join(a.game, "RPG_RT.ldb"))
        for lmu in sorted(glob.glob(os.path.join(a.game, "Map*.lmu"))):
            conv(lmu)
            emu = os.path.join(tmp, os.path.basename(lmu)[:-4] + ".emu")
            tree = ET.parse(emu)
            if patch_map(tree.getroot(), mapper, stats, int(os.path.basename(lmu)[3:7])):
                tree.write(emu, encoding="utf-8", xml_declaration=True)
                conv(emu)
                shutil.copy(emu[:-4] + ".lmu", lmu)
                stats["maps"] += 1
            os.remove(emu)
    print(stats)


if __name__ == "__main__":
    main()
