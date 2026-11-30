#!/usr/bin/env python3
"""NEET girl: a 5th appearance option for the female protagonist, with her own
reactions, loser-flavoured banter and a romance route with Jotaro or Kakyoin
(whoever has more Friendship Points at each key moment).

Run tools/neet_assets.py on the game first (it creates the graphics).

What this does to the game (GAME_DIR is modified in place):
  * Appearance menus (Fortuneteller, Cinderella salon, debug/test copies):
    "Chubby" becomes "More...", which asks "Chubby / Shut-in".
    Shut-in sets "Player Graphic" (var 28) to 5.
  * Every "if Player Graphic == 3" block in the game (outfits, faces, photos,
    move routes, ...) gets a twin "== 5" block that uses the NEET graphics.
  * New common events with the scenes, hooked into existing ones:
      Hotel Stay Crusaders -> NEET Night (romance scenes / banter / confession)
      Pre-Decisive Battle  -> confession, if it did not happen yet
      Valentine Event      -> NEET Valentine (replaces it for her)
      Future (epilogue)    -> NEET Future (replaces it for her)
      Talk with X          -> 1 in 3 chance of a NEET-specific chat
      Got Hungry / Thirsty -> 1 in 3 chance of a NEET quip

Usage: python3 tools/neet_mod.py GAME_DIR --lcf2xml path/to/lcf2xml
"""
import argparse
import copy
import textwrap
import glob
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from battle_hud import Cmds, add_common_event, troop_page as _turn_page

NEET = 5                       # value of "Player Graphic" for the NEET girl
SRC_LOOK = 3                   # the "Short" look her graphics are based on
VAR_LOOK = 28                  # "Player Graphic"
SW_MALE, SW_FEMALE, SW_SHORT = 359, 360, 332
VAR_FP = {"jotaro": 194, "kakyoin": 195, "joseph": 196, "abdul": 197, "polnareff": 198, "iggy": 199}
VAR_DAY = 61
SW_FOUND_MANOR, SW_NEAR_MANOR = 194, 372
SW_KAKYOIN_DEAD = 215
ACT = {"jotaro": 1, "joseph": 2, "abdul": 3, "kakyoin": 4, "polnareff": 5, "iggy": 6, "iggy2": 52}
ITEM_CHOCOLATE = 417
CE_VALENTINE, CE_HOTEL, CE_PRE_FINAL, CE_FUTURE = 19, 164, 84, 39
CE_TALK = {86: "jotaro", 87: "kakyoin", 88: "joseph", 89: "abdul", 90: "polnareff", 91: "iggy"}
CE_HUNGRY, CE_THIRSTY = 60, 59
ME = "\\n[0]"

# Short girl resources -> NEET resources
CHARSETS = {
    ("jojo9", 2): ("neet", 0), ("shujinko5", 5): ("neet", 1), ("shujinko4", 5): ("neet", 2),
    ("jojo-bani", 5): ("neet", 3), ("bathing", 5): ("neet", 4), ("wasou", 5): ("neet", 5),
    ("jojo-mirai", 6): ("neet", 6), ("syujinko-neardeath", 5): ("neet", 7),
    ("shujinko-hidame", 5): ("neet2", 0), ("Ruber Soul Protag", 5): ("neet2", 1),
    ("Ruber Soul Protag", 6): ("neet2", 2), ("jojo-kids", 6): ("neet2", 3),
}
FACES = {("jojo-orichara", 3): ("neet-face", 0), ("jojo-orichara2", 15): ("neet-face", 1)}
PICTURES = {"lady-3": "lady-5", "shasin-kogarashoujo": "shasin-neetshoujo"}
TEXT = {"headband": "headphones"}
FACE_WIDTH = 34                # characters per line when a face is shown
F_NORMAL, F_SHADED, F_BLUSH, F_TEARY, F_PANIC, F_SMUG, F_PERV, F_DROOL = range(8)
F_CREEPY = F_SMUG                # the wide-eyed grin from the reference art


# =============================================================== event DSL

class Story(Cmds):
    """Cmds plus helpers to write dialogue the way the game does."""

    def box(self, first, lines):
        self.add(10110, [], first)
        for l in lines:
            self.add(20110, [], l)

    def say(self, who, *lines):
        lines = list(lines)
        while lines:
            chunk, lines = lines[:3], lines[3:]
            self.box(who + ":", chunk)

    def me(self, *lines, face=None):
        if face is not None:
            # the face takes ~14 columns of the message box: re-wrap the text
            self.face(face)
            lines = textwrap.wrap(" ".join(l.strip() for l in lines), FACE_WIDTH)
        self.say(ME, *lines)
        if face is not None:
            self.face(None)

    def narr(self, *lines):
        lines = list(lines)
        while lines:
            chunk, lines = lines[:4], lines[4:]
            self.box(chunk[0], chunk[1:])

    def face(self, idx):
        if idx is None:
            self.add(10130, [0, 0, 0], "")
        else:
            self.add(10130, [idx, 0, 0], "neet-face")

    def fp(self, who, n=1):
        self.var(VAR_FP[who], 1, 0, n)

    def rand(self, var, lo, hi):
        self.var(var, 0, 3, lo, hi)

    def wait(self, tenths):
        self.add(11410, [tenths])

    def se(self, name):
        self.add(11550, [100, 100, 50], name)

    def if_actor(self, actor, has_else=False):
        self._if([5, actor, 0, 0, 0], has_else)

    def if_sw(self, sw, on=True, has_else=False):
        self._if([0, sw, 0 if on else 1, 0, 0], has_else)


# =============================================================== scenes

def scene_appearance(c):
    c.say("Abdul", "\"...Hm. Hair down to your elbows, covering",
          "both eyes. Headphones. A hoodie that has",
          "clearly been slept in.\"")
    c.say("Abdul", "\"And... is that a ramen stain?\"")
    c.add(10140, [0], "...Yes./It's a lifestyle choice./Fuhehe...")
    c.add(20140, [0], "...Yes.")
    c.indent += 1
    c.me("\"...Yes. Please stop looking at me.\"")
    c.add(10)
    c.indent -= 1
    c.add(20140, [1], "It's a lifestyle choice.")
    c.indent += 1
    c.me("\"It's not a stain. It's a lifestyle.\"")
    c.add(10)
    c.indent -= 1
    c.add(20140, [2], "Fuhehe...")
    c.indent += 1
    c.me("\"Fuhehe... You noticed my stain... Nobody ever notices",
         "anything about me... You must really be looking...\"", face=F_PERV)
    c.say("Abdul", "\"I-I was not looking in THAT way!\"")
    c.add(10)
    c.indent -= 1
    c.add(20141)
    c.say("Abdul", "\"I see... Well. Every journey begins with a",
          "single step.\\| Even one out of the bedroom.\"")


# ---- banter (every other hotel night) ------------------------------------

def banter_joseph(c):
    c.say("Joseph", "\"So, kid. Before all this, when was the last",
          "time you actually went outside?\"")
    c.me("\"Does walking to the convenience store at",
         "3 AM count?\"")
    c.say("Joseph", "\"...No.\"")
    c.me("\"Then...\\. two years?\\. Give or take.\"")
    c.say("Joseph", "\"OH MY GOD!\"")
    c.fp("joseph")


def banter_polnareff(c):
    c.say("Polnareff", "\"Mademoiselle! In France, a lady always makes",
          "time for her appearance!\"")
    c.me("\"I brushed my hair this week.\"")
    c.say("Polnareff", "\"This WEEK?!\"")
    c.me("\"...It was a big week.\"")
    c.fp("polnareff")


def banter_abdul(c):
    c.say("Abdul", "\"Shall I read your fortune? The cards never",
          "lie.\"")
    c.narr("Abdul drew a card.")
    c.say("Abdul", "\"...The Hermit.\\| Solitude... isolation...\"")
    c.me("\"Yeah, that tracks.\"")
    c.say("Abdul", "\"B-But reversed, it means coming out of one's",
          "shell! See? It's upside down!\"")
    c.me("\"You just turned it around.\"")
    c.say("Abdul", "\"...The cards are a guide, not a law.\"")
    c.fp("abdul")


def banter_iggy(c):
    c.narr("Iggy is sitting on your emergency bag of chips.")
    c.me("\"Those are my emergency chips.\"")
    c.say("Iggy", "\"*Crunch crunch crunch*\"")
    c.me("\"...We're the same, you and me.\\| We just want",
         "snacks and to be left alone.\"")
    c.say("Iggy", "\"*Pffft*\"")
    c.me("\"......Never mind.\"")
    c.fp("iggy")


def banter_waiter(c):
    c.narr("At dinner, the waiter came to take your order.")
    c.say("Waiter", "\"And for the young lady?\"")
    c.me("\"I-I'll have the... um... the...\\. *hic*\"", face=F_PANIC)
    c.me("\"(Why is ordering food the hardest battle of",
         "this whole trip?)\"")
    c.say("Joseph", "\"She'll have what I'm having!\"")
    c.me("\"(Mr. Joestar... my hero...)\"")
    c.fp("joseph")


def banter_monologue(c):
    c.me("\"(Day \\v[61] of the journey.)\"")
    c.me("\"(I've talked to more people this month than",
         "in the last three years combined.)\"")
    c.me("\"(My social battery is at 2%.)\"")
    c.me("\"(...But it's kind of nice.\\| Don't tell anyone.)\"", face=F_BLUSH)


BANTER = [("joseph", banter_joseph), ("polnareff", banter_polnareff), ("abdul", banter_abdul),
          ("iggy", banter_iggy), ("joseph", banter_waiter), (None, banter_monologue)]


# ---- Jotaro route ----------------------------------------------------------

def jotaro_1(c):
    c.narr("You couldn't sleep. Your body is still on",
           "NEET time.")
    c.narr("You stepped out onto the balcony...", "someone was already there.")
    c.say("Jotaro", "\"......\"")
    c.me("\"Ah. S-sorry. I'll go back inside.\\| And die.\"", face=F_PANIC)
    c.say("Jotaro", "\"...You don't have to leave.\"")
    c.me("\"(He talked to me. What do I do.\\| Do I talk",
         "back. Is that how this works.)\"")
    c.me("\"S-So... you can't sleep either?\"")
    c.say("Jotaro", "\"...Something like that.\"")
    c.me("\"I usually go to bed at 7 AM.\\| ...Normal people",
         "don't do that, huh.\"")
    c.say("Jotaro", "\"Yare yare daze.\\| Don't ask me what normal",
          "people do.\"")
    c.narr("The two of you watched the city lights in silence.")
    c.narr("It was the least awkward silence you had",
           "experienced in years.")
    c.fp("jotaro")


def jotaro_2(c):
    c.narr("At a street stall, you had been staring at the",
           "menu for ten minutes.")
    c.say("Vendor", "\"Hey, girl! You gonna order or what?\"")
    c.me("\"I-I... uh...\\| (Abort. Abort mission.)\"", face=F_PANIC)
    c.say("Jotaro", "\"Two of those. And a cola.\"")
    c.me("\"......!\\| H-How did you know what I wanted?\"")
    c.say("Jotaro", "\"You were staring at it like it owed you money.\"")
    c.me("\"......Thanks, Jotaro.\"", face=F_BLUSH)
    c.say("Jotaro", "\"...Next time, order it yourself.\"")
    c.me("\"(He said 'next time'.)\"")
    c.fp("jotaro")


def jotaro_3(c):
    c.narr("You tried doing push-ups behind the hotel.")
    c.me("\"...O...ne......\"")
    c.me("\"(I'm going to lie here forever. This is my",
         "home now.)\"")
    c.say("Jotaro", "\"...What are you doing?\"")
    c.me("\"Training.\\| ...Don't look at me.\"", face=F_PANIC)
    c.say("Jotaro", "\"You managed one.\"")
    c.me("\"Half of one.\"")
    c.say("Jotaro", "\"Half is more than zero.\\| ...You came on this",
          "trip, didn't you? Most people would've stayed",
          "in their room.\"")
    c.me("\"......\"")
    c.me("\"(Why does that make me want to cry.)\"", face=F_TEARY)
    c.fp("jotaro")


def jotaro_4(c):
    c.narr("A gust of wind blew Jotaro's hat right into",
           "your hands.")
    c.me("\"Ah! Your hat!\"")
    c.me("\"(...It's warm.)\"", face=F_BLUSH)
    c.me("\"(Wait. Why did I think that.\\| Am I a creep.\\|",
         "I'm a creep.)\"")
    c.say("Jotaro", "\"...Give it back.\"")
    c.me("\"Y-Yeah! Sorry! I didn't sniff it or anything!\"", face=F_PANIC)
    c.say("Jotaro", "\"......\"")
    c.me("\"......\"")
    c.narr("Jotaro pulled his hat down over his eyes.")
    c.me("\"(...Wait.\\| Is he... embarrassed?)\"", face=F_SMUG)
    c.fp("jotaro")


def jotaro_confession(c):
    c.narr("The night before the final battle.")
    c.me("\"Jotaro. I...\\| have to say something.\\| And then",
         "probably throw up.\"", face=F_PANIC)
    c.say("Jotaro", "\"......\"")
    c.me("\"Before this trip, I hadn't left my room in two",
         "years. I thought I was a waste of space.\"")
    c.me("\"But you never treated me like one.\\| Not once.\"")
    c.me("\"So, um...\\| I like you.\\| A lot.\\| That's it.\\| You",
         "can laugh now.\"", face=F_BLUSH)
    c.say("Jotaro", "\"......\"")
    c.say("Jotaro", "\"...I'm not laughing.\"")
    c.say("Jotaro", "\"Don't die tomorrow.\\| ...We'll talk after.\"")
    c.narr("He pulled his hat down. You could still see",
           "that his ears were red.")
    c.me("\"(...I'm going to survive this.\\| I have a reason",
         "now.)\"", face=F_TEARY)
    c.fp("jotaro", 2)


# ---- Kakyoin route ---------------------------------------------------------

def kakyoin_1(c):
    c.narr("You were playing your handheld console under",
           "the blanket.")
    c.say("Kakyoin", "\"...Is that a Game Boy? What are you playing?\"")
    c.me("\"Ah! N-nothing! It's a dating sim!\\| No wait, it's",
         "not! It's an RPG!\"", face=F_PANIC)
    c.say("Kakyoin", "\"Heh. You don't need to hide it.\\| I'm a gamer",
          "too, you know.\"")
    c.me("\"......!\\| You?\"")
    c.say("Kakyoin", "\"I was never good at making friends.\\| Games were",
          "...easier.\"")
    c.me("\"(He's... just like me.)\"")
    c.say("Kakyoin", "\"Want to play a two-player game?\\| I won't go",
          "easy on you.\"")
    c.me("\"...Bring it on.\"", face=F_SMUG)
    c.narr("You lost twenty-three times in a row.")
    c.fp("kakyoin")


def kakyoin_2(c):
    c.narr("At dinner, Kakyoin was eating cherries.", "...Very strangely.")
    c.say("Kakyoin", "\"Rero rero rero rero rero...\"")
    c.me("\"(Okay. That's weird.\\| But I eat cereal with a",
         "fork, so who am I to judge.)\"")
    c.say("Kakyoin", "\"...Is something wrong?\"")
    c.me("\"N-No! I just think it's cool that you do your",
         "own thing.\"")
    c.say("Kakyoin", "\"...Really? Most people think it's disgusting.\"")
    c.me("\"Most people think I'm disgusting too.\\| We can",
         "be disgusting together.\"")
    c.say("Kakyoin", "\"...Pfft. Ahaha!\\| That's the nicest thing anyone",
          "has said to me in a long time.\"")
    c.fp("kakyoin")


def kakyoin_3(c):
    c.say("Kakyoin", "\"Can I tell you something?\\| Ever since I was",
          "little, nobody could see Hierophant Green.\"")
    c.say("Kakyoin", "\"I thought I'd never meet anyone who truly",
          "understood me.\"")
    c.me("\"...I stopped going outside because I was scared",
         "people would look at me and see...\\| nothing",
         "worth looking at.\"")
    c.say("Kakyoin", "\"......\"")
    c.say("Kakyoin", "\"Well, I see you.\\| Quite clearly, in fact.\"")
    c.me("\"......!!\"", face=F_BLUSH)
    c.me("\"(Critical hit.\\| It's super effective.)\"")
    c.fp("kakyoin")


def kakyoin_4(c):
    c.say("Kakyoin", "\"When this is all over...\\| let's finish that game",
          "together. The one we started in Singapore.\"")
    c.me("\"The one where you keep stealing my power-ups?\"", face=F_SMUG)
    c.say("Kakyoin", "\"That's called strategy.\"")
    c.me("\"...Okay. It's a promise.\\| You can't die before",
         "we beat the final boss.\"")
    c.say("Kakyoin", "\"Heh.\\| Neither can you.\"")
    c.fp("kakyoin")


def kakyoin_confession(c):
    c.narr("The night before the final battle.")
    c.me("\"Kakyoin. Before tomorrow...\\| I need to tell you",
         "something.\"", face=F_PANIC)
    c.me("\"I used to think the only place I could be",
         "happy was inside a game.\"")
    c.me("\"But these last few weeks... talking to you...",
         "it's been better than any game.\"")
    c.me("\"I like you.\\| ...A lot.\\| Not as a player two.\\| As...",
         "you know.\"", face=F_BLUSH)
    c.say("Kakyoin", "\"......\"")
    c.say("Kakyoin", "\"...You really don't know how to pick your",
          "moments, do you?\"")
    c.say("Kakyoin", "\"...I like you too.\"")
    c.say("Kakyoin", "\"So let's both make it back.\\| We still have a",
          "final boss to beat.\"")
    c.me("\"...Yeah.\"", face=F_TEARY)
    c.fp("kakyoin", 2)


def nobody_confession(c):
    c.narr("The night before the final battle.")
    c.me("\"(Two years ago, I couldn't open my own door.)\"")
    c.me("\"(Now I'm about to fight a vampire.)\"")
    c.me("\"(...Whatever happens tomorrow, I'm not going",
         "back to my room.\\| Not yet.)\"", face=F_SMUG)


ROUTES = {
    1: ("jotaro", [jotaro_1, jotaro_2, jotaro_3, jotaro_4], jotaro_confession),
    2: ("kakyoin", [kakyoin_1, kakyoin_2, kakyoin_3, kakyoin_4], kakyoin_confession),
}


# ---- talks, hunger -------------------------------------------------------

TALKS = {
    "jotaro": lambda c: (c.say("Jotaro", "\"...You're staring.\""),
                         c.me("\"I-I wasn't! I was looking at the wall behind",
                              "you! It's a very interesting wall!\"", face=F_PANIC),
                         c.say("Jotaro", "\"...Yare yare daze.\"")),
    "kakyoin": lambda c: (c.say("Kakyoin", "\"Have you played the new F-MEGA? The racing",
                                "game?\""),
                          c.me("\"I've 100%'d it.\\| Twice.\"", face=F_SMUG),
                          c.say("Kakyoin", "\"...Impressive.\\| You might actually be a",
                                "worthy rival.\"")),
    "joseph": lambda c: (c.say("Joseph", "\"Posture, kid! Stand up straight! You walk",
                               "like a shrimp!\""),
                         c.me("\"My spine has adapted to my gaming chair.\"")),
    "abdul": lambda c: (c.say("Abdul", "\"You've been getting more sun lately.\\| Your",
                              "skin is less... translucent.\""),
                        c.me("\"...Thanks?\\| I think?\"")),
    "polnareff": lambda c: (c.say("Polnareff", "\"Want me to teach you how to talk to boys?\""),
                            c.me("\"Please no.\""),
                            c.say("Polnareff", "\"Rule number one: Confidence!\""),
                            c.me("\"Rule number one: I'm leaving.\"")),
    "iggy": lambda c: (c.narr("Iggy is staring at you."),
                       c.me("\"...What? You want my coffee gum?\\| Get in line.",
                            "I owe everyone something.\"")),
}


def quip_hungry(c):
    c.me("\"(I'd give anything for a cup of instant ramen",
         "and my old mini-fridge right now...)\"")


def quip_thirsty(c):
    c.me("\"(Back home, I had forty energy drinks within",
         "arm's reach. I took them for granted.)\"")


# ---- enemies: lines when the battle starts (and once at half HP) ----------

def b_tower(c):
    c.say("Tower of Gray", "\"Kehehehe! I'll rip out every tongue on this",
          "plane!\"")
    c.me("\"(First plane ride. First Stand battle. First",
         "time a stranger yelled at me in two years.)\"")
    c.me("\"(...That's a lot of firsts for one day.)\"")


def b_polnareff(c):
    c.say("Polnareff", "\"Mademoiselle, step aside. I do not fight",
          "women.\"")
    c.me("\"Great.\\| Can I go back to the hotel, then?\"")
    c.say("Polnareff", "\"......Non. On second thought, en garde!\"")


def b_dark_blue_moon(c):
    c.me("\"(We're fighting... in the ocean.\\| I can't swim.)\"")
    c.me("\"(The deepest water I've been in is a bowl of",
         "instant ramen.)\"")


def b_wheel(c):
    c.narr("VROOOOOOM!!")
    c.me("\"I don't have a driver's license.\\| I don't even",
         "have a library card.\\| How do I fight a CAR?\"")


def b_ebony_devil(c):
    c.say("Devo", "\"I hide under beds...\\| and wait for my chance...\"")
    c.me("\"......Honestly?\\| Relatable.\"")


def b_rubber_soul(c):
    c.say("Rubber Soul", "\"Hehehe... I can become anyone I want!\"")
    c.me("\"Then why pick a face like that?\\| I wouldn't",
         "even pick MY face.\"")


def b_j_geil(c):
    c.say("J. Geil", "\"Hehehe... Hanged Man lives in the mirrors!\"")
    c.me("\"Mirrors?!\\| I've been avoiding those for two",
         "years!\"")


def b_empress(c):
    c.say("Empress", "\"Kyahahaha! Let's be friends, okay?\"")
    c.me("\"(A face growing out of my arm wants to be my",
         "friend. First offer I've had in years.)\"")
    c.me("\"(...No. I refuse to be this desperate.)\"")


def b_justice(c):
    c.say("Enya", "\"Hehehe... What a gloomy little girl.\\| Nobody",
          "would even miss you!\"")
    c.me("\"My mom would.\\| ...Probably.\\| She'd notice when",
         "the snacks stop disappearing.\"")


def b_lovers(c):
    c.say("Steely Dan", "\"Hit me and your friend feels the pain!",
          "Looks like you'll be my servant now!\"")
    c.me("\"Sorry. I already serve a higher power.\\| My",
         "sleep schedule.\"")


def b_sun(c):
    c.me("\"THE SUN.\\| My ancient enemy.\"")
    c.me("\"Two years behind blackout curtains... I'm not",
         "losing to you now!\"")


def m_sun(c):
    c.me("\"(Hot...\\| so hot...\\| Think of air conditioning...",
         "curtains... a dark room...)\"")
    c.me("\"(...Stay strong.\\| Then go home and lie on the",
         "floor for a week.)\"")


def b_death13(c):
    c.say("Death 13", "\"Lalalalala~!\\| Welcome to my dream world!\"")
    c.me("\"You attack people in their sleep?\\| I sleep",
         "fourteen hours a day.\\| Dreams are MY turf.\"")


def m_death13(c):
    c.say("Death 13", "\"Wh-why isn't she scared?!\"")
    c.me("\"I've had nightmares about job interviews.\\|",
         "You're nothing.\"")


def b_mariah(c):
    c.say("Mariah", "\"Everything will be pulled right to you!\"")
    c.me("\"The only thing I'm attracted to is my futon.\"")


def b_alessi(c):
    c.say("Alessi", "\"Ehehehe! I'll turn you into a crying little",
          "brat!\"")
    c.me("\"Joke's on you.\\| Mentally, I never grew up",
         "anyway.\"")


def b_atum(c):
    c.say("D'Arby", "\"Let's play a game.\\| If you lose, I take your",
          "soul.\"")
    c.me("\"A game?\\| ...What kind?\"")
    c.say("D'Arby", "\"A video game, of course.\"")
    c.me("\"......\"")
    c.me("\"Oh.\\| Oh, you've made a terrible mistake.\"")
    c.me("\"Two years.\\| Twelve hours a day.\\| Prepare yourself.\"")


def m_atum(c):
    c.say("D'Arby", "\"Impossible...!\\| Her soul isn't wavering at",
          "all!\"")
    c.me("\"That's because games are all I've got.\\| I can't",
         "lose the one thing I'm good at.\"")


def b_pet_shop(c):
    c.me("\"(A bird.\\| The only birds I know are from games.",
         "This one shoots ice.)\"")
    c.me("\"(...Why is everything in Egypt trying to kill",
         "me?)\"")


def b_vanilla_ice(c):
    c.say("Vanilla Ice", "\"Kneel before a servant of Lord DIO.\"")
    c.me("\"(Okay. Terrifying.\\| Breathe.\\| You've survived",
         "worse... like ordering food over the phone.)\"")


def b_hol_horse(c):
    c.say("Hol Horse", "\"Heh. I never shoot a lady...\\| but I'll make",
          "an exception.\"")
    c.me("\"That's fine.\\| People usually just ignore me.",
         "This is an upgrade.\"")


def b_dio(c):
    c.say("DIO", "\"Hm? A wretched little worm crawled out of its",
          "hole?\"")
    c.me("\"...I did crawl out of my hole.\\| It took me two",
         "years.\"")
    c.me("\"So I'm not crawling back in just because YOU",
         "said so!\"")


def b_dio_last(c):
    c.say("DIO", "\"WRYYYYY!\\| Insects! All of you, insects!\"")
    c.me("\"(Two years ago, I couldn't open my own door.)\"")
    c.me("\"(Now I'm fighting a vampire.)\\|",
         "Let's finish this!\"")


# troop id -> (battle start scene, (enemy index, mid-fight scene) or None)
BOSSES = {
    87: (b_tower, None), 89: (b_polnareff, None), 96: (b_dark_blue_moon, None),
    132: (b_wheel, None), 110: (b_ebony_devil, None), 112: (b_rubber_soul, None),
    117: (b_j_geil, None), 131: (b_empress, None), 134: (b_justice, None),
    135: (b_lovers, None), 136: (b_sun, (0, m_sun)), 138: (b_death13, (1, m_death13)),
    141: (b_mariah, None), 142: (b_alessi, None), 155: (b_atum, (0, m_atum)),
    59: (b_atum, (0, m_atum)), 143: (b_pet_shop, None), 144: (b_vanilla_ice, None),
    212: (b_vanilla_ice, None), 162: (b_hol_horse, None), 145: (b_dio, None),
    150: (b_dio_last, None),
}


# ---- cutscenes: extra lines after a given message ---------------------------

def a_plane(c):
    c.me("\"(My first time on a plane.\\| My ears hurt.\\|",
         "Everyone is breathing my air.)\"")
    c.me("\"(...Is it normal to want to hide in the",
         "bathroom for the whole flight?)\"")


def a_ship_plan(c):
    c.me("\"A ship...?\\| Like, with other people?\\| For",
         "DAYS?\"")
    c.say("Joseph", "\"Is that a problem?\"")
    c.me("\"...No.\\| I'll just stay in my cabin.\\| Forever.\"")


def a_sea(c):
    c.me("\"(Three days at sea. No TV. No internet.)\"")
    c.me("\"(...I packed my handheld and fourteen spare",
         "batteries.\\| I'm ready.)\"", face=F_SMUG)


def a_camels(c):
    c.me("\"I can't even ride a bike.\"")
    c.say("Joseph", "\"Then today's a good day to learn!\"")
    c.me("\"(Why is every day a good day to learn with",
         "this man?)\"")


def a_egypt(c):
    c.me("\"(Egypt.\\| Sand. Sun. Crowds.\\| It's literally the",
         "opposite of my room.)\"")


def a_video_games(c):
    c.me("\"...It's not a hobby.\\| It's a lifestyle.\"")


def a_uniform(c):
    c.me("\"(I haven't worn this in a year.\\| It still",
         "smells like the closet.)\"")
    c.me("\"(...I'll stick with the hoodie.)\"")


def a_slacking(c):
    c.me("\"(...Says the girl who slacked off for two",
         "straight years.)\"")


def a_bus(c):
    c.me("\"(A whole day on a crowded bus.\\| Strangers'",
         "elbows. Strangers' chickens.\\| I want to go home.)\"")


def a_languages(c):
    c.me("\"...I can barely manage one.\"")
    c.say("Kakyoin", "\"Heh. You're doing better than you think.\"")


# (map id, text that the message contains, scene)
ANCHORS = [
    (20, "INSIDE THE PLANE", a_plane),
    (32, "If I can charter out", a_ship_plan),
    (40, "3 days by sea from Hong Kong", a_sea),
    (141, "We'll use camels!", a_camels),
    (25, "He's in Egypt!!", a_egypt),
    (3, "You really like video games", a_video_games),
    (2, "Your school uniform is hanging here", a_uniform),
    (2, "I'll never make it to Egypt if I start slacking", a_slacking),
    (31, "bus bound for Varanasi", a_bus),
    (81, "India has 22 official languages", a_languages),
]


# ---- other common events: extra line (ce id, scene, 1 in N chance) ---------

def e_cherry(c):
    c.me("\"(Note to self: never get between Kakyoin and a",
         "cherry.)\"")


def e_cigarette(c):
    c.me("\"I-isn't smoking bad for you?\"")
    c.say("Jotaro", "\"...Yare yare daze.\"")


def e_tonio(c):
    c.me("\"(Real food. Not from a convenience store. Not",
         "from a cup.)\"")
    c.me("\"(...I think I'm crying.)\"", face=F_TEARY)


def e_sickly(c):
    c.me("\"(I think my body is rejecting all this fresh",
         "air.)\"")


def e_uniform(c):
    c.me("\"(I miss the hoodie already.)\"")


EXTRA_CES = [(106, e_cherry, 2), (63, e_cigarette, 2), (147, e_tonio, 2),
             (131, e_sickly, 1), (43, e_uniform, 2)]


# =============================================================== more dialogue

# ---- more bosses -------------------------------------------------------------

def b_delinquents(c):
    c.me("\"(Delinquents.\\| My natural predators.)\"")


def b_forever(c):
    c.say("Forever", "\"Uki! Uki uki!\"")
    c.me("\"(An orangutan that hijacked a whole ship.\\| He has",
         "better social skills than me.)\"")


def b_cameo(c):
    c.say("Cameo", "\"I'll grant you three wishes!\"")
    c.me("\"Wish one: everybody stops looking at me.\\| Wish",
         "two: a lifetime of instant ramen.\"")
    c.me("\"Wish three... um...\\| Can I save it for later?\"")


def b_midler(c):
    c.me("\"(A Stand that turns into anything...\\| Mine would",
         "turn into a blanket.\\| And stay there.)\"")


def b_geb(c):
    c.me("\"(A blind assassin who hears everything...)\"")
    c.me("\"(Okay. Don't breathe. Don't move.\\| Being",
         "unnoticed is the one thing I'm a pro at.)\"")


def b_anubis(c):
    c.say("Anubis", "\"My blade remembers every move it sees!\"")
    c.me("\"Mine would just remember me pressing 'Continue'",
         "for twelve hours.\"")


def b_fleshbud(c):
    c.me("\"(He's being controlled...\\| I know that look.\\| I've",
         "seen it in the mirror after a 30-hour game.)\"")


def b_polnareff_3(c):
    c.me("\"(He took off his armor to go faster...)\"")
    c.me("\"(I'd take off my hoodie too, but then I'd have",
         "to make eye contact with the world.)\"")


def b_dan_revenge(c):
    c.say("Steely Dan", "\"W-wait! Let's talk about this!\"")
    c.me("\"You made me carry your bags.\\| You made me buy",
         "you snacks.\\| I've been waiting for this.\"", face=F_SMUG)


def b_joey(c):
    c.say("Joey", "\"Come play with my dolls!\"")
    c.me("\"I... used to collect figurines.\\| ...This is",
         "making me reconsider my whole life.\"")


def b_vins(c):
    c.me("\"A vampire who hates the sun...\\| Finally, someone",
         "who understands my lifestyle.\"")
    c.me("\"...Still gonna punch you, though.\"")


def b_araki(c):
    c.me("\"Wait...\\| are you the guy who draws... everything?\"")
    c.me("\"Could you draw me... a little prettier?\\| Maybe",
         "with less eye bags?\"")
    c.say("???", "\"......\"")
    c.me("\"...That's a no, isn't it.\"")


def b_kira(c):
    c.say("Killer Queen", "\"...\"")
    c.me("\"(Its user just wants a quiet life, with no",
         "stress and plenty of sleep...)\"")
    c.me("\"(...Same, man.\\| Same.)\"")


def b_diavolo(c):
    c.me("\"(He skips time...\\| I do that too.\\| It's called",
         "a nap.)\"")


MORE_BOSSES = {
    11: (b_delinquents, None), 104: (b_forever, None), 27: (b_cameo, None),
    29: (b_midler, None), 33: (b_geb, None), 39: (b_anubis, None), 40: (b_anubis, None),
    86: (b_fleshbud, None), 94: (b_polnareff_3, None), 221: (b_dan_revenge, None),
    109: (b_joey, None), 157: (b_joey, None), 46: (b_vins, None), 78: (b_araki, None),
    80: (b_kira, None), 75: (b_diavolo, None),
}


# ---- more cutscenes ----------------------------------------------------------

def a_why_come(c):
    c.me("\"(Because if I go back to my room now...\\| I'll",
         "never come out again.)\"")


def a_stay_night(c):
    c.me("\"(A sleepover.\\| At a stranger's house.\\| ...My",
         "heart can't take this.)\"")


def a_morning(c):
    c.me("\"It's... 7 AM.\\| I usually go to bed around now.\"")


def a_iggy_people(c):
    c.me("\"...Finally.\\| Someone who gets me.\"")


def a_swimsuits(c):
    c.me("\"I'll be under the umbrella.\\| Fully clothed.",
         "Forever.\"")


def a_karachi_gift(c):
    c.me("\"F-for me?!\"", face=F_BLUSH)
    c.me("\"(Nobody's bought me a present since my grandma",
         "got me a Game Boy...)\"")


def a_submarine(c):
    c.me("\"(Dark. Cramped. Nobody can see me.)\"")
    c.me("\"(...I love it in here.)\"", face=F_SMUG)


def a_poker(c):
    c.me("\"Only the video game version.\\| ...I beat it on",
         "hard mode.\"")


def a_darby_cafe(c):
    c.me("\"(Betting your soul on a game...\\| That's just an",
         "arcade machine with extra steps.)\"")


def a_school_nurse(c):
    c.me("\"(School.\\| The place I swore I'd never set foot",
         "in again.\\| And now there's a Stand fight in it.)\"")


def a_mansions(c):
    c.me("\"(Imagine how many rooms you could hide in.)\"")


def a_holly_doctors(c):
    c.me("\"(Miss Holly smiled at me like I wasn't weird at",
         "all...)\"")
    c.me("\"(...I'm going to save her.\\| I have to.)\"")


def a_shopping(c):
    c.me("\"Shopping...\\| with people...\\| in public...\"")
    c.me("\"...Can I wait at the hotel?\"")


MORE_ANCHORS = [
    (25, "Why do you want to come with us?", a_why_come),
    (25, "It's gotten pretty late", a_stay_night),
    (25, "Oh, look who's up!", a_morning),
    (192, "not so much a fan of people", a_iggy_people),
    (40, "I bought some swimsuits just in case", a_swimsuits),
    (126, "Why don't I get you something to", a_karachi_gift),
    (179, "So this is how we're crossing the Red Sea?", a_submarine),
    (308, "Do you know how to play poker?", a_poker),
    (247, "I consider myself a pretty lucky", a_darby_cafe),
    (10, "I won't let you harm this nurse!", a_school_nurse),
    (141, "They're all mansions!", a_mansions),
    (29, "These doctors from the Speedwagon Foundation will tend", a_holly_doctors),
    (211, "Hey, you guys wanna do some shopping?", a_shopping),
]


# ---- more hotel nights ---------------------------------------------------------

def banter_abdul_cook(c):
    c.say("Abdul", "\"Magician's Red can grill a perfect steak.\"")
    c.me("\"Can it reheat convenience store bento?\"")
    c.say("Abdul", "\"...It can.\\| But I refuse.\"")
    c.fp("abdul")


def banter_polnareff_toilet(c):
    c.say("Polnareff", "\"Mademoiselle, whatever you do...\\| never trust",
          "a toilet in a foreign country.\"")
    c.me("\"(...I am now afraid of a brand new thing.)\"", face=F_PANIC)
    c.fp("polnareff")


def banter_joseph_photo(c):
    c.say("Joseph", "\"Smile for the photo, kid!\"")
    c.me("\"I don't do photos.\\| They steal your soul.\"")
    c.say("Joseph", "\"That's not how Hermit Purple works!\"")
    c.fp("joseph")


def banter_iggy_lap(c):
    c.narr("Iggy fell asleep on your lap.")
    c.me("\"(Don't move.\\| Don't breathe.\\| This is the closest",
         "thing to a friendship I've had in years.)\"", face=F_TEARY)
    c.fp("iggy")


def banter_karaoke(c):
    c.say("Joseph", "\"Kid! Karaoke night! You're up first!\"")
    c.me("\"I would rather fight DIO.\\| Alone.\\| Right now.\"", face=F_PANIC)
    c.fp("joseph")


def banter_call_home(c):
    c.me("\"(I called home from the front desk today.)\"")
    c.me("\"(Mom cried.\\| Then she asked if I was eating",
         "vegetables.)\"")
    c.me("\"(...I lied.\\| But I think she was happy.)\"")


MORE_BANTER = [("abdul", banter_abdul_cook), ("polnareff", banter_polnareff_toilet),
               ("joseph", banter_joseph_photo), ("iggy", banter_iggy_lap),
               ("joseph", banter_karaoke), (None, banter_call_home)]


# ---- more chats with each Crusader (one is picked at random) -----------------

TALK_VARIANTS = {
    "jotaro": [
        lambda c: (c.say("Jotaro", "\"...You're walking behind me again.\""),
                   c.me("\"It's the safest spot.\\| You're like a wall.\\| A",
                        "big, grumpy wall.\""),
                   c.say("Jotaro", "\"......\"")),
        lambda c: (c.me("\"Jotaro... what do you do for fun?\""),
                   c.say("Jotaro", "\"...Marine biology.\""),
                   c.me("\"...Oh.\\| That's actually really cool.\""),
                   c.say("Jotaro", "\"...Hn.\"")),
    ],
    "kakyoin": [
        lambda c: (c.say("Kakyoin", "\"Want to trade? My last cherry for your",
                         "last chip.\""),
                   c.me("\"...That's the nicest offer anyone's made me all",
                        "year.\"", face=F_BLUSH)),
        lambda c: (c.say("Kakyoin", "\"You talk a lot more than when we met.\""),
                   c.me("\"Don't tell anyone.\\| I have a reputation.\"")),
    ],
    "joseph": [
        lambda c: (c.say("Joseph", "\"Your next line is: 'Mr. Joestar, you're so",
                         "cool!'\""),
                   c.me("\"Mr. Joestar, you're so co-\\| ...Hey!\"")),
        lambda c: (c.say("Joseph", "\"At your age, I was fighting ancient",
                         "super-beings!\""),
                   c.me("\"At my age, I was fighting the final boss of",
                        "Dragon Quest III.\\| Same thing.\"")),
    ],
    "abdul": [
        lambda c: (c.say("Abdul", "\"Shall I teach you to meditate?\""),
                   c.me("\"I already lie perfectly still for fourteen hours",
                        "a day.\""),
                   c.say("Abdul", "\"...That is not the same thing.\"")),
        lambda c: (c.say("Abdul", "\"Fortune favors the bold.\""),
                   c.me("\"Then fortune and I aren't on speaking terms.\"")),
    ],
    "polnareff": [
        lambda c: (c.say("Polnareff", "\"Look at my hair! Magnifique, non?\""),
                   c.me("\"How long does it take?\""),
                   c.say("Polnareff", "\"Two hours every morning!\""),
                   c.me("\"(Two hours of sleep, wasted.\\| Unforgivable.)\"")),
        lambda c: (c.say("Polnareff", "\"Mademoiselle, you're as pale as a ghost!\""),
                   c.me("\"Thanks.\\| I worked hard on it.\"")),
    ],
    "iggy": [
        lambda c: (c.narr("Iggy sniffed your hoodie... and sneezed."),
                   c.me("\"...That's fair.\"")),
        lambda c: (c.me("\"Iggy... want to be friends?\""),
                   c.say("Iggy", "\"*Pfft*\""),
                   c.me("\"...I'll take that as a 'maybe'.\"")),
    ],
}


# ---- the weird, gross, shameless side of her (more nights, chats, quips) -------

def weird_shower(c):
    c.say("Polnareff", "\"Mademoiselle... when did you last shower?\"")
    c.me("\"Define 'shower'.\"")
    c.say("Polnareff", "\"Water! Soap! Falling from above!\"")
    c.me("\"Then...\\| Hong Kong.\\| It rained.\"", face=F_CREEPY)
    c.say("Polnareff", "\"That was TWO WEEKS AGO!\"")
    c.me("\"Fuhehe... my natural musk is a defense mechanism.\\|",
         "Stand users can't get close to me.\"")
    c.narr("That night, Polnareff locked you in the bathroom",
           "until you came out smelling like a flower.")
    c.fp("polnareff")


def weird_notebook(c):
    c.narr("You were drawing in your notebook under the",
           "covers, giggling.")
    c.say("Kakyoin", "\"...What are you drawing?\"")
    c.me("\"N-Nothing!\\| Just... a story!\\| About two tall",
         "boys who fight evil and are VERY close friends!\"", face=F_PANIC)
    c.say("Kakyoin", "\"...Is that me?\\| And... Jotaro?\"")
    c.me("\"No!\\| It's 'Kakeyoin' and 'Jotarou'.\\| Completely",
         "different people.\"", face=F_PERV)
    c.say("Kakyoin", "\"Why are we holding hands?\"")
    c.me("\"For... balance.\\| On a boat.\\| Fuhehe...\"", face=F_DROOL)
    c.say("Kakyoin", "\"......I'm going to bed.\"")
    c.fp("kakyoin")


def weird_collection(c):
    c.narr("Joseph found a small plastic bag in your",
           "backpack, carefully labeled.")
    c.say("Joseph", "\"'Hair, Polnareff, Day 12'...?\\| 'Cherry stem,",
          "Kakyoin, chewed'...?\\| OH MY GOD!\"")
    c.me("\"Those are souvenirs!\\| Everyone else buys",
         "keychains!\"", face=F_PANIC)
    c.say("Joseph", "\"Is there one with my name on it?!\"")
    c.me("\"...Fuhehe.\\| Don't check your hat.\"", face=F_CREEPY)
    c.say("Joseph", "\"WHAT DID YOU TAKE FROM MY HAT?!\"")
    c.fp("joseph")


def weird_abdul_arms(c):
    c.say("Abdul", "\"Is something wrong? You have been staring at",
          "me for quite some time.\"")
    c.me("\"Your arms are like...\\| sculpted fire.\\|",
         "Sorry. I'm sketching you.\\| Don't move.\"", face=F_PERV)
    c.say("Abdul", "\"I-I would prefer if you did not.\"")
    c.me("\"Too late.\\| I've already drawn you sixteen times.\\|",
         "You're my most popular character.\"", face=F_DROOL)
    c.say("Abdul", "\"...Popular with WHOM?\"")
    c.me("\"Me.\"")
    c.fp("abdul")


def weird_iggy_smell(c):
    c.narr("Iggy sniffed you, made a face, and rolled on",
           "his back.")
    c.me("\"...He's rolling in my scent.\\| That means he",
         "likes me, right?\"", face=F_CREEPY)
    c.say("Joseph", "\"Kid, that means you smell like something he",
          "found dead in an alley.\"")
    c.me("\"......Same thing.\"")
    c.fp("iggy")


def weird_night_noises(c):
    c.narr("At 3 AM, a strange noise woke up the whole",
           "floor.")
    c.narr("*Click click click click click click*")
    c.say("Jotaro", "\"......What are you doing.\"")
    c.me("\"Speedrunning.\\| Don't break my focus.\\| I haven't",
         "blinked in forty minutes.\"", face=F_CREEPY)
    c.say("Jotaro", "\"Your eyes are bleeding.\"")
    c.me("\"That's just how they look.\"")
    c.fp("jotaro")


def weird_food(c):
    c.narr("At breakfast, you mixed cereal, cola and the",
           "hotel's free honey packets in one bowl.")
    c.say("Polnareff", "\"...Mon Dieu. What IS that?\"")
    c.me("\"Breakfast of champions.\\| Want some? I licked",
         "the spoon only a little.\"", face=F_CREEPY)
    c.say("Polnareff", "\"NON!\"")
    c.me("\"(Fuhehe... more for me.)\"")


def weird_pillow(c):
    c.narr("You took a large pillow out of your bag and",
           "carefully set it on the bed.")
    c.say("Kakyoin", "\"...Is that a pillow with a face on it?\"")
    c.me("\"This is Takeshi.\\| He's been with me through",
         "everything.\\| Say hi, Takeshi.\"", face=F_CREEPY)
    c.say("Kakyoin", "\"......Hello, Takeshi.\"")
    c.me("\"He says you have a nice voice.\\| ...He also",
         "says other things. I won't repeat them.\"", face=F_PERV)
    c.fp("kakyoin")


def weird_photo(c):
    c.narr("Joseph was showing everyone his new camera.")
    c.say("Joseph", "\"Hey, kid! Smile for the photo!\"")
    c.me("\"Fuhehehehe...\"", face=F_CREEPY)
    c.narr("The photo came out.\\| Everyone looked away from",
           "it at the same time.")
    c.say("Joseph", "\"...Is that a smile or a threat?\"")
    c.me("\"Both.\"")
    c.fp("joseph")


def weird_monologue(c):
    c.me("\"(Things I've done on this trip:\\| Fought a",
         "Stand.\\| Got rescued by a hot delinquent.\\|",
         "Haven't changed socks.)\"")
    c.me("\"(...I'm living my best life.\\| Fuhehe.)\"", face=F_CREEPY)


WEIRD_BANTER = [("polnareff", weird_shower), ("kakyoin", weird_notebook),
                ("joseph", weird_collection), ("abdul", weird_abdul_arms),
                ("iggy", weird_iggy_smell), ("jotaro", weird_night_noises),
                ("polnareff", weird_food), ("kakyoin", weird_pillow),
                ("joseph", weird_photo), (None, weird_monologue)]


WEIRD_TALKS = {
    "jotaro": [
        lambda c: (c.me("\"Jotaro... can I smell your hat?\""),
                   c.say("Jotaro", "\"No.\""),
                   c.me("\"Just a little.\\| Like a sample.\"", face=F_PERV),
                   c.say("Jotaro", "\"...Yare yare daze.\\| Get away from me.\"")),
        lambda c: (c.say("Jotaro", "\"Why are you writing down everything I say?\""),
                   c.me("\"For the wiki.\\| Your fanbase deserves accuracy.\"", face=F_CREEPY),
                   c.say("Jotaro", "\"I don't have a fanbase.\""),
                   c.me("\"You have one.\\| Her name is me.\"")),
        lambda c: (c.narr("You were walking very close behind Jotaro,",
                          "breathing loudly."),
                   c.say("Jotaro", "\"...Stop breathing on my neck.\""),
                   c.me("\"I have a deviated septum!\\| It's medical!\"", face=F_PANIC)),
    ],
    "kakyoin": [
        lambda c: (c.say("Kakyoin", "\"Do you... want the last cherry?\""),
                   c.me("\"Only if you do the rero rero thing first.\\| I",
                        "want to record it.\"", face=F_DROOL),
                   c.say("Kakyoin", "\"...Why?\""),
                   c.me("\"ASMR.\\| For my channel.\\| It has three viewers.\"")),
        lambda c: (c.say("Kakyoin", "\"Your headphones are always on. What are you",
                         "listening to?\""),
                   c.me("\"Nothing.\\| They're not plugged in.\\| They're so",
                        "people don't talk to me.\"", face=F_CREEPY),
                   c.say("Kakyoin", "\"...But I'm talking to you.\""),
                   c.me("\"I know.\\| I left a little gap for you.\"", face=F_PERV)),
        lambda c: (c.say("Kakyoin", "\"You ship me with Jotaro, don't you.\""),
                   c.me("\"I ship you with everyone.\\| I don't",
                        "discriminate.\"", face=F_PERV),
                   c.say("Kakyoin", "\"...Even Polnareff?\""),
                   c.me("\"ESPECIALLY Polnareff.\\| The hair is a",
                        "metaphor.\"", face=F_DROOL),
                   c.say("Kakyoin", "\"For WHAT?\"")),
    ],
    "joseph": [
        lambda c: (c.say("Joseph", "\"Kid, did you just eat gum off the bottom of",
                         "the table?\""),
                   c.me("\"It was still sweet.\\| Waste not, want not.\"", face=F_CREEPY),
                   c.say("Joseph", "\"OH... MY... GOD!\"")),
        lambda c: (c.say("Joseph", "\"Why do you keep calling me 'Grandpa Senpai'?\""),
                   c.me("\"It's a term of respect where I come from.\""),
                   c.say("Joseph", "\"Where you come from is JAPAN, and nobody",
                         "says that!\""),
                   c.me("\"My room is its own country.\"")),
    ],
    "abdul": [
        lambda c: (c.say("Abdul", "\"Your aura... is a strange color today.\""),
                   c.me("\"That's not my aura.\\| That's the curry I ate",
                        "yesterday.\"", face=F_CREEPY),
                   c.say("Abdul", "\"......\"")),
        lambda c: (c.me("\"Mr. Abdul, can you read my fortune again?\\| The",
                        "romance part.\\| In detail.\"", face=F_PERV),
                   c.say("Abdul", "\"The cards say...\\| 'Please take a bath",
                         "first.'\""),
                   c.me("\"The cards are mean.\"", face=F_TEARY)),
    ],
    "polnareff": [
        lambda c: (c.say("Polnareff", "\"Hey! Why are you staring at my hair like that?\""),
                   c.me("\"I'm wondering what it tastes like.\"", face=F_DROOL),
                   c.say("Polnareff", "\"...Pourquoi?!\""),
                   c.me("\"Hair spray has notes.\\| Like wine.\"")),
        lambda c: (c.say("Polnareff", "\"Mademoiselle, your socks are... sticking to",
                         "the floor.\""),
                   c.me("\"They do that.\\| They're loyal.\"", face=F_CREEPY)),
    ],
    "iggy": [
        lambda c: (c.narr("You offered Iggy a bite of something you found",
                          "in your hoodie pocket."),
                   c.narr("Iggy, a dog who eats garbage, refused."),
                   c.me("\"...Rude.\"")),
        lambda c: (c.me("\"Iggy... you and me... we're both gremlins.\""),
                   c.say("Iggy", "\"*Grrr...*\""),
                   c.me("\"Fuhehe... he agrees.\"", face=F_CREEPY)),
    ],
}


HUNGRY_QUIPS = [
    quip_hungry,
    lambda c: c.me("\"(I could eat the crumbs in my hoodie pocket.\\|",
                   "There's a whole ecosystem in there.)\"", face=F_CREEPY),
    lambda c: c.me("\"(Hunger... my old friend.\\| Back home I'd lick",
                   "the ramen lid first.\\| It's the best part.)\"", face=F_DROOL),
    lambda c: c.me("\"(If Kakyoin drops another cherry, I'm not",
                   "letting it hit the ground.)\"", face=F_PERV),
]
THIRSTY_QUIPS = [
    quip_thirsty,
    lambda c: c.me("\"(Jotaro left half a cola over there...\\| It's",
                   "basically an indirect kiss.\\| Fuhehe...)\"", face=F_DROOL),
    lambda c: c.me("\"(I'm so thirsty I could drink the sink water.\\|",
                   "...Again.)\"", face=F_CREEPY),
]


def random_quip(quips):
    def scene(c):
        c.rand(QUIP_VAR[0], 0, len(quips) - 1)
        for i, fn in enumerate(quips):
            c.if_var(QUIP_VAR[0], 0, i)
            fn(c)
            c.end_if()
    return scene


QUIP_VAR = [None]               # set in patch_db


# =============================================================== common events

class Ids:
    """New variables / switches, allocated after the last existing ones."""

    def __init__(self, db):
        self.db = db
        self.vars = db.find("variables")
        self.sws = db.find("switches")

    def var(self, name):
        vid = len(self.vars) + 1
        ET.SubElement(ET.SubElement(self.vars, "Variable", id=f"{vid:04d}"), "name").text = name
        return vid


def ce_confession(V):
    c = Story()
    c.comment("NEET: confession to whoever has more Friendship Points")
    pick_target(c, V)
    for tgt, (who, _, scene) in ROUTES.items():
        c.if_var(V["target"], 0, tgt)
        scene(c)
        c.var(V["confessed"], 0, 0, tgt)
        c.end_if()
    c.if_var(V["target"], 0, 0)
    nobody_confession(c)
    c.var(V["confessed"], 0, 0, 3)
    c.end_if()
    return c.list


def troop_page(page_id, cmds, turn=None, enemy_hp=None):
    """Troop page on a turn condition (turn_b + turn_a * X) or an enemy HP range."""
    pg = _turn_page(page_id, *(turn or (0, 0)), cmds)
    if enemy_hp:
        cond = pg.find("condition")[0]
        flags = cond.find("flags")[0]
        flags.find("turn").text = "F"
        flags.find("enemy_hp").text = "T"
        idx, lo, hi = enemy_hp
        cond.find("enemy_id").text = str(idx)
        cond.find("enemy_hp_min").text = str(lo)
        cond.find("enemy_hp_max").text = str(hi)
    return pg


def pick_target(c, V):
    """target = 1 Jotaro / 2 Kakyoin (in party, more FP) / 0 none."""
    c.var(V["target"], 0, 0, 0)
    c.if_actor(ACT["jotaro"])
    c.var(V["target"], 0, 0, 1)
    c.end_if()
    c.if_actor(ACT["kakyoin"])
    c.if_var(V["target"], 0, 1, has_else=True)
    c.if_var(VAR_FP["kakyoin"], 3, VAR_FP["jotaro"], is_var=True)
    c.var(V["target"], 0, 0, 2)
    c.end_if()
    c.else_()
    c.var(V["target"], 0, 0, 2)
    c.end_if()
    c.end_if()


def ce_night(V, ce_confess):
    c = Story()
    c.comment("NEET: one scene per hotel night (romance on odd nights)")
    c.if_var(VAR_LOOK, 0, NEET)
    c.var(V["nights"], 1, 0, 1)
    c.var(V["done"], 0, 0, 0)
    # final night: confession
    c.var(V["tmp"], 0, 0, 0)
    c.if_sw(SW_FOUND_MANOR)
    c.var(V["tmp"], 0, 0, 1)
    c.end_if()
    c.if_sw(SW_NEAR_MANOR)
    c.var(V["tmp"], 0, 0, 1)
    c.end_if()
    c.if_var(V["tmp"], 0, 1)
    c.if_var(V["confessed"], 0, 0)
    c.call_ce(ce_confess)
    c.var(V["done"], 0, 0, 1)
    c.end_if()
    c.end_if()
    # romance on odd nights
    c.if_var(V["done"], 0, 0)
    c.var(V["tmp"], 0, 1, V["nights"])
    c.var(V["tmp"], 5, 0, 2)
    c.if_var(V["tmp"], 0, 1)
    pick_target(c, V)
    for tgt, (who, scenes, _) in ROUTES.items():
        stage = V[f"{who}_stage"]
        c.if_var(V["target"], 0, tgt)
        for i, scene in enumerate(scenes):
            c.if_var(stage, 0, i)
            c.if_var(V["done"], 0, 0)
            scene(c)
            c.var(stage, 1, 0, 1)
            c.var(V["done"], 0, 0, 1)
            c.end_if()
            c.end_if()
        c.end_if()
    c.end_if()
    c.end_if()
    # otherwise: banter, cycling through the list
    c.if_var(V["done"], 0, 0)
    for i, (who, scene) in enumerate(BANTER + MORE_BANTER + WEIRD_BANTER):
        c.if_var(V["banter"], 0, i)
        if who:
            c.if_actor(ACT[who], has_else=True)
            scene(c)
            c.else_()
            banter_monologue(c)
            c.end_if()
        else:
            scene(c)
        c.end_if()
    c.var(V["banter"], 1, 0, 1)
    c.var(V["banter"], 5, 0, len(BANTER + MORE_BANTER + WEIRD_BANTER))
    c.end_if()
    c.end_if()
    return c.list


def ce_valentine(V, item_iggy, head, tail):
    c = Story()
    c.comment("NEET: Valentine (replaces the original for her)")
    for code, params, string in head:
        c.add(code, params, string)
    pick_target(c, V)

    def hand_over(who, item=ITEM_CHOCOLATE, name="Chocolate"):
        c.add(10320, [1, 0, item, 0, 1])
        c.se("Item1")
        c.narr(f"Handed over the {name}!")

    for who, act, lines in (
        ("joseph", ACT["joseph"], [("me", "\"H-Here. It's store-bought. Obligation",
                                    "chocolate. Don't read into it.\""),
                                   ("Joseph", "\"Ho ho! Nobody's given me one of these",
                                    "in years! Thank you, kid!\"")]),
        ("abdul", ACT["abdul"], [("me", "\"Mr. Abdul... thanks for not reading my",
                                  "fortune again.\""),
                                 ("Abdul", "\"Ha!\\| The cards and I are grateful too.\"")]),
        ("polnareff", ACT["polnareff"], [("me", "\"Obligation chocolate.\""),
                                         ("Polnareff", "\"Mon dieu! Is this... a love",
                                          "confession?!\""),
                                         ("me", "\"It says OBLIGATION on the box.\""),
                                         ("Polnareff", "\"...Merci anyway.\"")]),
    ):
        c.if_actor(act)
        c.me(*lines[0][1:])
        hand_over(who)
        for spk, *ls in lines[1:]:
            c.me(*ls) if spk == "me" else c.say(spk, *ls)
        c.fp(who)
        c.end_if()

    # Jotaro / Kakyoin: special one for the target, obligation for the other
    for tgt, who, special, plain in (
        (1, "jotaro",
         [("me", "\"Jotaro... t-this one's different.\\| It's not",
           "obligation chocolate.\""),
          ("me", "\"I made it myself.\\| It's shaped like a potato.\\|",
           "It might BE a potato.\""),
          ("narr", "Jotaro ate it in one bite."),
          ("Jotaro", "\"...It's not bad.\""),
          ("me", "\"(NOT BAD. He said NOT BAD.\\| I'm framing this",
           "moment.)\"")],
         [("me", "\"H-Here. Obligation chocolate.\""), ("Jotaro", "\"...Thanks.\"")]),
        (2, "kakyoin",
         [("me", "\"Kakyoin...\\| this one is... um, not obligation",
           "chocolate.\""),
          ("me", "\"I followed a video.\\| It still came out looking",
           "like a cursed object.\""),
          ("Kakyoin", "\"...It's shaped like a cherry.\""),
          ("me", "\"You noticed!\""),
          ("Kakyoin", "\"Rero rero...\\| Just kidding.\\| Thank you. I'll",
           "treasure it.\"")],
         [("me", "\"H-Here. Obligation chocolate.\""), ("Kakyoin", "\"Oh! Thank you!\"")]),
    ):
        c.if_actor(ACT[who])
        c.if_var(V["target"], 0, tgt, has_else=True)
        for k, (spk, *ls) in enumerate(special):
            if k == 0:
                c.me(*ls, face=F_BLUSH)
                hand_over(who)
            elif spk == "me":
                c.me(*ls)
            elif spk == "narr":
                c.narr(*ls)
            else:
                c.say(spk, *ls)
        c.fp(who, 2)
        c.else_()
        c.me(*plain[0][1:])
        hand_over(who)
        c.say(plain[1][0], *plain[1][1:])
        c.fp(who)
        c.end_if()
        c.end_if()

    for act in (ACT["iggy"], ACT["iggy2"]):
        c.if_actor(act)
        c.me("\"Iggy. Here. Coffee gum. We losers have to stick",
             "together.\"")
        hand_over("iggy", item_iggy, "Coffee Gum")
        c.say("Iggy", "\" *Chomp!\\. Munch munch munch* \"")
        c.fp("iggy")
        c.end_if()
    for code, params, string in tail:
        c.add(code, params, string)
    return c.list


def ce_future(V):
    c = Story()
    c.comment("NEET: epilogue (replaces the protagonist's 'Future' lines)")
    c.narr("As for me...\\|", "I started going outside.\\| Most days, anyway.")
    c.narr("I even got a part-time job at a game shop.",
           "I only hide in the stockroom twice a shift now.")
    c.if_var(V["confessed"], 0, 1)
    c.narr("And sometimes, a tall guy in a school cap comes",
           "by right before closing. He never buys anything.",
           "He just walks me home.")
    c.end_if()
    c.if_var(V["confessed"], 0, 2)
    c.if_sw(SW_KAKYOIN_DEAD, True, has_else=True)
    c.narr("...I finished our game.\\| I beat the final boss on",
           "my own. I think he'd have been proud...",
           "even though I used all the power-ups.")
    c.else_()
    c.narr("And every Saturday, Kakyoin comes over.\\| We still",
           "haven't beaten that final boss.",
           "...I don't think either of us is in a hurry.")
    c.end_if()
    c.end_if()
    c.if_var(V["confessed"], 4, 1)
    c.narr("I still don't have many friends.\\| But I have five",
           "of them now, and a dog who hates me.",
           "That's more than enough.")
    c.end_if()
    return c.list


# =============================================================== patch helpers

def cmd_tuple(e):
    return (int(e.findtext("code")), int(e.findtext("indent")), e.findtext("string") or "",
            [int(x) for x in (e.findtext("parameters") or "").split()])


def make_cmd(code, indent, string, params):
    e = ET.Element("EventCommand")
    ET.SubElement(e, "code").text = str(code)
    ET.SubElement(e, "indent").text = str(indent)
    ET.SubElement(e, "string").text = string or None
    ET.SubElement(e, "parameters").text = " ".join(map(str, params)) or None
    return e


def set_commands(parent, tuples):
    ec = parent.find("event_commands")
    for e in list(ec):
        ec.remove(e)
    for t in tuples:
        ec.append(make_cmd(*t))


def shifted(cmds, by):
    return [(c, i + by, s, p) for c, i, s, p in cmds]


def map_move_route(params):
    """Rewrite 'change graphic' (34) in a Set Move Route parameter list."""
    out, i = params[:4], 4
    changed = False
    try:
        while i < len(params):
            code = params[i]
            if code in (32, 33):
                out += params[i:i + 2]; i += 2
            elif code == 34:
                n = params[i + 1]
                name = "".join(chr(x) for x in params[i + 2:i + 2 + n])
                idx = params[i + 2 + n]
                new = CHARSETS.get((name, idx))
                if new:
                    name, idx = new
                    changed = True
                out += [34, len(name)] + [ord(ch) for ch in name] + [idx]
                i += 3 + n
            elif code == 35:
                n = params[i + 1]
                out += params[i:i + 2 + n + 3]; i += 5 + n
            else:
                out.append(code); i += 1
    except IndexError:
        return params, False
    return out, changed


def map_command(code, indent, string, params):
    """Swap Short-girl resources for NEET ones in one command."""
    if code == 10630 and (string, params[1]) in CHARSETS:
        string, params[1] = CHARSETS[(string, params[1])]
    elif code == 10640 and (string, params[1]) in FACES:
        string, params[1] = FACES[(string, params[1])]
    elif code == 10130 and (string, params[0]) in FACES:
        string, params[0] = FACES[(string, params[0])]
    elif code == 11110 and string in PICTURES:
        string = PICTURES[string]
    elif code == 11330:
        params, _ = map_move_route(params)
    elif code == 10220 and params[1] <= VAR_LOOK <= params[2] and params[4] == 0 and params[5] == SRC_LOOK:
        params[5] = NEET
    elif code in (10110, 20110):
        for a, b in TEXT.items():
            string = string.replace(a, b)
    return (code, indent, string, params)


def clone_look_blocks(cmds):
    """After every 'if var28 == 3' block (no else), add the same block for 5."""
    out, i, n = [], 0, 0
    while i < len(cmds):
        code, ind, s, p = cmds[i]
        out.append(cmds[i])
        if code == 12010 and p[:4] == [1, VAR_LOOK, 0, SRC_LOOK] and len(p) > 5 and p[5] == 0:
            j = i + 1
            while not (cmds[j][0] == 22011 and cmds[j][1] == ind):
                j += 1
            body = cmds[i + 1:j]
            out += body + [cmds[j]]
            out.append((12010, ind, "", [1, VAR_LOOK, 0, NEET, 0, 0]))
            out += [map_command(c, d, st, list(pp)) for c, d, st, pp in body]
            out.append((22011, ind, "", []))
            i = j + 1
            n += 1
            continue
        i += 1
    return out, n


def patch_selection(cmds):
    """Girl branch: Average/Distinctive/Short/More... -> Chubby/Shut-in."""
    out, i, n = list(cmds), 0, 0
    while i < len(out):
        code, ind, s, p = out[i]
        if code == 10140 and s == "Average/Distinctive/Short/Chubby" and is_girl_branch(out, i):
            # locate cases at this indent
            cases, j = {}, i + 1
            while not (out[j][0] == 20141 and out[j][1] == ind):
                if out[j][0] == 20140 and out[j][1] == ind:
                    cases[out[j][3][0]] = j
                j += 1
            end = j
            short = out[cases[2] + 1:cases[3]]
            chubby = out[cases[3] + 1:end]                       # ends with "10"
            body = [t for t in short[:-1] if not (t[0] == 10210 and t[3][1] == SW_SHORT)]
            neet = [map_command(c, d, st, list(pp)) for c, d, st, pp in body]
            # Abdul reacts right after her picture shows; the protagonist's
            # message face is cleared for his lines and restored afterwards.
            pic = next((k for k, t in enumerate(neet) if t[0] == 11110), len(neet) - 1)
            d = neet[pic][1]
            faces = [t for t in neet if t[0] == 10130]
            sc = Story()
            sc.face(None)
            scene_appearance(sc)
            if faces:
                sc.add(10130, faces[-1][3], faces[-1][2])
            neet = neet[:pic + 1] + shifted(sc.list, d) + neet[pic + 1:]
            new_case = [
                (20140, ind, "More...", [3]),
                (10140, ind + 1, "Chubby/Shut-in", [0]),
                (20140, ind + 1, "Chubby", [0]),
            ] + shifted(chubby[:-1], 1) + [
                (10, ind + 2, "", []),
                (20140, ind + 1, "Shut-in", [1]),
            ] + shifted(neet, 1) + [
                (10, ind + 2, "", []),
                (20141, ind + 1, "", []),
                (10, ind + 1, "", []),
            ]
            out[i] = (code, ind, "Average/Distinctive/Short/More...", p)
            out = out[:cases[3]] + new_case + out[end:]
            n += 1
        i += 1
    return out, n


def is_girl_branch(cmds, i):
    for k in range(i - 1, -1, -1):
        c, _, _, p = cmds[k]
        if c == 10210 and p[1] == SW_FEMALE:
            return p[3] == 0
    return False


def wrap_for_neet(cmds, new_cmds, roll_var=None):
    """if (NEET [and roll == 0]) { new } else { original }"""
    pre = []
    if roll_var:
        pre = [(10220, 0, "", [0, roll_var, roll_var, 0, 0, 1, 0]),
               (12010, 0, "", [1, VAR_LOOK, 0, NEET, 0, 0]),
               (10220, 1, "", [0, roll_var, roll_var, 0, 3, 0, 2]),
               (10, 1, "", []), (22011, 0, "", []),
               (12010, 0, "", [1, roll_var, 0, 0, 0, 1])]
    else:
        pre = [(12010, 0, "", [1, VAR_LOOK, 0, NEET, 0, 1])]
    return pre + shifted(new_cmds, 1) + [(10, 1, "", []), (22010, 0, "", [])] + \
        shifted(cmds, 1) + [(10, 1, "", []), (22011, 0, "", [])]


def append_neet(cmds, new_cmds, roll_var, chance=3):
    """After the event: if NEET, 1 in `chance` runs the extra commands."""
    c = Story()
    c.if_var(VAR_LOOK, 0, NEET)
    c.rand(roll_var, 0, chance - 1)
    c.if_var(roll_var, 0, 0)
    base = c.indent
    c.list += shifted(new_cmds, base)
    c.end_if()
    c.end_if()
    return cmds + c.list


def talk_cmds(who, V):
    """One of the chats for this Crusader, picked at random."""
    options = [TALKS[who]] + TALK_VARIANTS.get(who, []) + WEIRD_TALKS.get(who, [])
    c = Story()
    c.rand(V["roll2"], 0, len(options) - 1)
    for i, fn in enumerate(options):
        c.if_var(V["roll2"], 0, i)
        fn(c)
        c.end_if()
    return c.list


def story_cmds(fn):
    c = Story()
    fn(c)
    return c.list


# =============================================================== main patch

def patch_db(db, stats):
    ids = Ids(db)
    V = {k: ids.var(f"NEET {k}") for k in
         ("nights", "done", "tmp", "target", "confessed", "banter", "roll", "roll2", "battle",
          "jotaro_stage", "kakyoin_stage")}
    ces = db.find("commonevents")
    by_id = {int(c.get("id")): c for c in ces}

    ce_conf = add_common_event(ces, "NEET Confession", 5, None, ce_confession(V))
    ce_n = add_common_event(ces, "NEET Night", 5, None, ce_night(V, ce_conf))

    # hotel stay: run before the "Experience" part (first Play BGM "Inn1")
    hotel = [cmd_tuple(e) for e in by_id[CE_HOTEL].find("event_commands")]
    k = next(i for i, c in enumerate(hotel) if c[0] == 11510 and c[1] == 0)
    hotel = hotel[:k] + [(12330, 0, "", [0, ce_n, 0])] + hotel[k:]
    set_commands(by_id[CE_HOTEL], hotel)

    # final battle menu: confession if it never happened
    pre = [cmd_tuple(e) for e in by_id[CE_PRE_FINAL].find("event_commands")]
    c = Story()
    c.if_var(VAR_LOOK, 0, NEET)
    c.if_var(V["confessed"], 0, 0)
    c.call_ce(ce_conf)
    c.end_if()
    c.end_if()
    set_commands(by_id[CE_PRE_FINAL], c.list + pre)

    # valentine
    val = [cmd_tuple(e) for e in by_id[CE_VALENTINE].find("event_commands")]
    head = [(c[0], c[3], c[2]) for c in val[:3]]
    tail = [(c[0], c[3], c[2]) for c in val[-3:]]
    gum = next(int(i.get("id")) for i in db.find("items") if i.findtext("name") == "Coffee Gum")
    neet_val = add_common_event(ces, "NEET Valentine", 5, None, ce_valentine(V, gum, head, tail))
    set_commands(by_id[CE_VALENTINE], wrap_for_neet(val, [(12330, 0, "", [0, neet_val, 0])]))

    # epilogue
    fut = [cmd_tuple(e) for e in by_id[CE_FUTURE].find("event_commands")]
    neet_fut = add_common_event(ces, "NEET Future", 5, None, ce_future(V))
    set_commands(by_id[CE_FUTURE], wrap_for_neet(fut, [(12330, 0, "", [0, neet_fut, 0])]))

    # talks: 1 in 3 chance of a NEET chat instead
    for ce_id, who in CE_TALK.items():
        orig = [cmd_tuple(e) for e in by_id[ce_id].find("event_commands")]
        set_commands(by_id[ce_id], wrap_for_neet(orig, talk_cmds(who, V), V["roll"]))

    QUIP_VAR[0] = V["roll2"]
    for ce_id, quip in ((CE_HUNGRY, random_quip(HUNGRY_QUIPS)), (CE_THIRSTY, random_quip(THIRSTY_QUIPS))):
        orig = [cmd_tuple(e) for e in by_id[ce_id].find("event_commands")]
        set_commands(by_id[ce_id], append_neet(orig, story_cmds(quip), V["roll"]))

    for ce_id, scene, chance in EXTRA_CES:
        orig = [cmd_tuple(e) for e in by_id[ce_id].find("event_commands")]
        set_commands(by_id[ce_id], append_neet(orig, story_cmds(scene), V["roll"], chance))

    # bosses: a page at battle start, and one once below half HP
    troops = {int(t.get("id")): t for t in db.find("troops")}
    for tid, (start, mid) in {**BOSSES, **MORE_BOSSES}.items():
        pages = troops[tid].find("pages")
        c = Story()
        c.var(V["battle"], 0, 0, 0)
        c.if_var(VAR_LOOK, 0, NEET)
        start(c)
        c.end_if()
        pages.append(troop_page(len(pages) + 1, c.list, turn=(0, 0)))
        if mid:
            idx, scene = mid
            c = Story()
            c.if_var(VAR_LOOK, 0, NEET)
            c.if_var(V["battle"], 0, 0)
            c.var(V["battle"], 0, 0, 1)
            scene(c)
            c.end_if()
            c.end_if()
            pages.append(troop_page(len(pages) + 1, c.list, enemy_hp=(idx, 1, 50)))
        stats["bosses"] = stats.get("bosses", 0) + 1

    # look blocks inside the database (common events, troops)
    for lst in db.iter("event_commands"):
        parent_cmds = [cmd_tuple(e) for e in lst]
        new, n = clone_look_blocks(parent_cmds)
        if n:
            for e in list(lst):
                lst.remove(e)
            for t in new:
                lst.append(make_cmd(*t))
            stats["blocks"] += n
    stats["vars"] = f"{min(V.values())}-{max(V.values())}"
    stats["common events"] = f"{ce_conf}-{neet_fut}"


def insert_after_message(cmds, anchor, scene_cmds, cond=None):
    """After every message box whose text contains `anchor`, add the scene,
    guarded by `cond` (12010 parameters; default: the NEET look).
    Returns (new list, count)."""
    cond = cond or [1, VAR_LOOK, 0, NEET, 0, 0]
    out, i, n = [], 0, 0
    while i < len(cmds):
        out.append(cmds[i])
        if cmds[i][0] == 10110:
            j, text = i + 1, cmds[i][2]
            while j < len(cmds) and cmds[j][0] == 20110:
                text += " " + cmds[j][2]
                out.append(cmds[j])
                j += 1
            if anchor in text:
                ind = cmds[i][1]
                out.append((12010, ind, "", list(cond)))
                out += shifted(scene_cmds, ind + 1)
                out += [(10, ind + 1, "", []), (22011, ind, "", [])]
                n += 1
            i = j
            continue
        i += 1
    return out, n


def patch_map(root, stats, map_id=None):
    changed = False
    anchors = [(a, story_cmds(fn)) for m, a, fn in ANCHORS + MORE_ANCHORS if m == map_id]
    for lst in root.iter("event_commands"):
        cmds = [cmd_tuple(e) for e in lst]
        new, n1 = clone_look_blocks(cmds)
        new, n2 = patch_selection(new)
        n3 = 0
        for anchor, scene in anchors:
            new, k = insert_after_message(new, anchor, scene)
            n3 += k
        stats["cutscene lines"] = stats.get("cutscene lines", 0) + n3
        if n1 or n2 or n3:
            for e in list(lst):
                lst.remove(e)
            for t in new:
                lst.append(make_cmd(*t))
            stats["blocks"] += n1
            stats["menus"] += n2
            changed = True
    return changed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game")
    ap.add_argument("--lcf2xml", required=True)
    a = ap.parse_args()
    stats = {"blocks": 0, "menus": 0, "maps": 0}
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

        for lmu in sorted(glob.glob(os.path.join(a.game, "Map*.lmu"))):
            conv(lmu)
            emu = os.path.join(tmp, os.path.basename(lmu)[:-4] + ".emu")
            tree = ET.parse(emu)
            if patch_map(tree.getroot(), stats, int(os.path.basename(lmu)[3:7])):
                tree.write(emu, encoding="utf-8", xml_declaration=True)
                conv(emu)
                shutil.copy(emu[:-4] + ".lmu", lmu)
                stats["maps"] += 1
            os.remove(emu)
    print(stats)


if __name__ == "__main__":
    main()
