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
CE_TALK = {86: "jotaro", 87: "kakyoin", 88: "joseph", 89: "abdul", 90: "polnareff", 91: "iggy"}
SW_ABDUL_DEAD = 216
ACT = {"jotaro": 1, "joseph": 2, "abdul": 3, "kakyoin": 4, "polnareff": 5, "iggy": 6}
ANIM_CREAM = 136
RG_ANIMS = {247, 293, 336, 348, 349, 392}
GRAPHICS = {("jojo-orisuta01", 0): ("jojo-stand4", 0)}   # the game's own Cream sprite
PICTURES = {"RedGarland": "Cream", "RedGarland2ENG": "Cream2ENG"}
TEXT = [
    ("Smash this 'destiny' to bits!", "Erase this 'destiny' from existence!"),
    ("Smash them to bits!", "Erase them from existence!"),
    ("Red Garland Requiem", "Cream: Event Horizon"),
    ("Red Garland", "Cream"),
    ("R.G.R.", "Void"),
]
SKILL_NAMES = [   # (part of Red Garland skill name, Cream name, description)
    ("Requiem", "Event Horizon", "Effects are unclear. (S)"),
    ("Red Garland 3", "Cream III", "Erases the enemy's guard completely. (S)"),
    ("Red Garland 2", "Cream II", "Erases part of the enemy. Lowers DEF. (S)"),
    ("Red Garland", "Cream", "Erases part of the enemy. Ignores defense. (S)"),
    ("Bombardment", "Void Bite", "Cream takes a bite out of one enemy. (S)"),
    ("Mach Rush", "Devour", "Drags the enemy into the void. (S)"),
    ("Berserk Rush", "Annihilate", "Erases the enemy without mercy. (S)"),
    ("Crusher Volley", "Spit Out", "Hurls what the void swallowed. (M)"),
    ("Rush Attack", "Void Charge", "Charges from inside the void. +Fear (M)"),
]
GATE = (VAR_PROTAG, CREAM)        # "the protagonist is the Cream user"


# =============================================================== cloning

class Mapper:
    def __init__(self, skill_map):
        self.skills = skill_map

    def text(self, s):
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
                e.find("description").text = desc
                break
        else:
            e.find("name").text = "Void " + name
        if e.find("animation_id") is not None:
            e.find("animation_id").text = str(ANIM_CREAM)
        skills.append(e)
        mapping[sid] = new_id
    return mapping


def add_actor(db, skill_map):
    actors = db.find("actors")
    src = [a for a in actors if int(a.get("id")) == TEMPLATE][0]
    while len(actors) < CREAM - 1:
        blank = copy.deepcopy(src); blank.set("id", f"{len(actors) + 1:04d}")
        blank.find("name").text = None
        actors.append(blank)
    a = copy.deepcopy(src)
    a.set("id", f"{CREAM:04d}")
    a.find("name").text = "Cream User"
    a.find("title").text = "(S)/Void"
    for l in a.find("skills"):
        sid = int(l.findtext("skill_id"))
        l.find("skill_id").text = str(skill_map.get(sid, sid))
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
    void_add(c, V, -8)
    c.add(10); c.indent -= 1
    c.add(20140, [1], "...Maybe I want it to.")
    c.indent += 1
    c.me("\"...Maybe I want it to.\"")
    c.say("Abdul", "\"......\"")
    void_add(c, V, 10)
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
    c.fp("polnareff")
    void_add(c, V, -5)


def whisper(c, V):
    c.me("\"(Cream is restless tonight.)\"")


# (scene, minimum Void, actor that must be in the party)
NIGHTS = [(night_1, 0, None), (night_2, 15, "abdul"), (night_3, 25, "kakyoin"),
          (night_4, 35, "jotaro"), (night_5, 50, None), (night_6, 60, "polnareff")]


def ce_night(V):
    c = Story()
    c.comment("Cream: the Void grows every night; one scene when its time comes")
    gate(c)
    void_add(c, V, 4)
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
    c.if_var(V["void"], 1, 70)
    whisper(c, V)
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
    void_add(c, V, -10)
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
    add_actor(db, skill_map)
    mapper = Mapper(skill_map)
    stats["skills"] = len(skill_map)

    vars_el = db.find("variables")
    def var(name):
        vid = len(vars_el) + 1
        ET.SubElement(ET.SubElement(vars_el, "Variable", id=f"{vid:04d}"), "name").text = name
        return vid
    V = {k: var(f"Cream {k}") for k in ("void", "stage", "done", "whisper", "roll", "battle")}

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

    ce_f = add_common_event(ces, "Cream Future", 5, None, ce_future(V))
    fut = [cmd_tuple(e) for e in by_id[CE_FUTURE].find("event_commands")]
    set_commands(by_id[CE_FUTURE], wrap_gate(fut, [(12330, 0, "", [0, ce_f, 0])]))

    for ce_id, who in CE_TALK.items():
        orig = [cmd_tuple(e) for e in by_id[ce_id].find("event_commands")]
        c = Story(); TALKS[who](c)
        set_commands(by_id[ce_id], wrap_gate(orig, c.list, V["roll"]))

    # every battle feeds the Void a little; Vanilla Ice and DIO react
    special = {144: (b_vanilla, m_vanilla), 212: (b_vanilla, m_vanilla), 49: (b_vanilla, None),
               54: (b_vanilla, None), 145: (b_dio, None), 147: (b_dio, None), 150: (b_dio, None)}
    for tr in db.find("troops"):
        if not tr.findtext("name"):
            continue
        tid = int(tr.get("id"))
        pages = tr.find("pages")
        c = Story()
        c.var(V["battle"], 0, 0, 0)
        gate(c)
        void_add(c, V, 1)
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
            no = next(j for j in range(yes, end) if out[j][0] == 20140 and out[j][1] == out[yes][1])
            yes_body = [mapper.cmd(*c) for c in out[yes + 1:no]]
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
            case += [(cc, dd - out[yes][1] + d + 1, ss, pp) for cc, dd, ss, pp in yes_body]
            case += [(20140, d, "No", [1]), (11130, d + 1, "", [pic[3][0]]), (10, d + 1, "", []),
                     (20141, d, "", []), (10, d, "", [])]
            out[i] = (code, ind, "Short/Middle/Long/???", p)
            out = out[:end] + case + out[end:]
            n += 1
        i += 1
    return out, n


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


def patch_map(root, mapper, stats):
    changed = False
    k = clone_pages(root, mapper)
    if k:
        stats["pages"] = stats.get("pages", 0) + k
        changed = True
    for lst in root.iter("event_commands"):
        cmds = [cmd_tuple(e) for e in lst]
        new, n = clone_template_blocks(cmds, mapper)
        new, d = duplicate_graphics(new, mapper)
        new, m = stand_choice(new, mapper)
        new, dflt = add_default_branch(new)
        stats["default sprites"] = stats.get("default sprites", 0) + dflt
        d += dflt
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
            if patch_map(tree.getroot(), mapper, stats):
                tree.write(emu, encoding="utf-8", xml_declaration=True)
                conv(emu)
                shutil.copy(emu[:-4] + ".lmu", lmu)
                stats["maps"] += 1
            os.remove(emu)
    print(stats)


if __name__ == "__main__":
    main()
