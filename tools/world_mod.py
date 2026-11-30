#!/usr/bin/env python3
"""Things you can examine on the maps react to Cream and to the NEET girl.

The game already has hundreds of "examine" messages ("It's locked.", "It's a
fridge.", the mansion's wine cabinets, Joey's warehouse loot...). After each of
them this adds, when it applies:

  * a Cream moment (the protagonist is the Cream user): the Stand reacts to the
    object, and some objects offer a choice -- let Cream eat it (Void +) or
    hold it back (Void -), which feeds the Cream endings. A few give a small
    one-time reward.
  * a NEET moment (appearance "Shut-in"): her gross / creepy / shameless take
    on the object.

When the message is followed by a choice (e.g. "Read it?"), the scene goes
before the message instead, so the question stays attached to its choice.
Lines on very common messages (locked doors, empty rooms) only play 1 time in
3. Run after neet_mod.py and cream_mod.py (it uses their variables).

Usage: python3 tools/world_mod.py GAME_DIR --lcf2xml path/to/lcf2xml
"""
import argparse
import glob
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from neet_mod import (Story, cmd_tuple, make_cmd, shifted, VAR_LOOK, NEET,
                      F_BLUSH, F_TEARY, F_PANIC, F_CREEPY, F_PERV, F_DROOL, F_SHADED)
from cream_mod import void_add, GATE
from neet_mod import VAR_DAY

CREAM_COND = [1, GATE[0], 0, GATE[1], 0, 0]
NEET_COND = [1, VAR_LOOK, 0, NEET, 0, 0]
V = {}                       # filled in main(): void, roll, + one switch per reward


# =============================================================== helpers

def eat(c, *lines):
    c.se("Darkness1")
    c.add(11320, [0, 0, 0, 31, 4, 0])          # black flash
    c.narr(*lines)


def offer(c, question, yes, no, yes_scene, no_scene, void_yes=3, void_no=-2):
    """Choice: let Cream do it (Void +) / hold it back (Void -)."""
    c.narr(question)
    c.add(10140, [0], f"{yes}/{no}")
    c.add(20140, [0], yes)
    c.indent += 1
    yes_scene(c)
    void_add(c, V, void_yes)
    c.add(10); c.indent -= 1
    c.add(20140, [1], no)
    c.indent += 1
    no_scene(c)
    void_add(c, V, void_no)
    c.add(10); c.indent -= 1
    c.add(20141)


def once(c, key, scene, otherwise=None):
    """Run `scene` only the first time (a switch remembers it)."""
    c.if_sw(V[key], False, has_else=otherwise is not None)
    c.switch(V[key], True)
    scene(c)
    if otherwise:
        c.else_()
        otherwise(c)
    c.end_if()


def one_in(c, n, scene):
    c.rand(V["roll"], 0, n - 1)
    c.if_var(V["roll"], 0, 0)
    scene(c)
    c.end_if()


def pick(c, scenes):
    c.rand(V["roll"], 0, len(scenes) - 1)
    for i, fn in enumerate(scenes):
        c.if_var(V["roll"], 0, i)
        fn(c)
        c.end_if()


# =============================================================== Cream

def c_locked(c):
    def scene(c):
        offer(c, "Cream's mouth opened slowly toward the lock.",
              "Let it eat the lock", "Not here",
              lambda c: (eat(c, "A perfect round hole appeared where the lock", "used to be."),
                         c.narr("...The door was also bolted from the inside.",
                                "You wasted a perfectly good lock."),
                         c.me("\"(Cream looks proud of itself anyway.)\"")),
              lambda c: c.me("\"(No.\\| People get arrested for that.\\| ...Even",
                             "people with invisible Stands.)\""), 2, -1)
    one_in(c, 3, scene)


def c_nothing(c):
    one_in(c, 3, lambda c: pick(c, [
        lambda c: c.me("\"(Nothing interesting here.\\| Cream ate a corner of",
                       "the carpet to make it interesting.)\""),
        lambda c: c.narr("Cream sniffed the air where nothing was.",
                         "It seemed to like it. It felt like home."),
        lambda c: c.me("\"(Even 'nothing' looks crowded next to Cream.)\""),
    ]))


def c_fridge(c):
    offer(c, "Cream drifted toward the fridge, very interested.",
          "Let it have a snack", "Close the fridge",
          lambda c: (eat(c, "A whole watermelon disappeared. Rind and all."),
                     c.me("\"(Nobody will notice.\\| ...Probably.)\"")),
          lambda c: c.me("\"(Bad Cream.\\| That's someone's dinner.)\""), 1, -1)


def c_wine(c):
    def scene(c):
        offer(c, "One bottle of wine near the front looks very old",
              "Erase it", "Leave it",
              lambda c: (eat(c, "The bottle vanished, cork and all. Not even a", "drop fell."),
                         c.me("\"(Cream doesn't get drunk.\\| It doesn't get",
                              "anything.\\| It just takes.)\"")),
              lambda c: c.me("\"(Some old rich guy saved that for fifty years.\\|",
                             "...I'll let him keep it.)\""), 2, -1)
    one_in(c, 2, scene)


def c_dead(c):
    pick(c, [
        lambda c: (c.narr("Cream drifted over the body... and stopped.",
                          "It doesn't take what's already gone."),
                   c.me("\"(...Even you have rules, huh.)\"")),
        lambda c: c.me("\"(If Cream had found him first, there'd be",
                       "nothing left to find.\\| Is that kinder?)\""),
    ])


def c_bathroom(c):
    one_in(c, 2, lambda c: c.me("\"(Last time Cream went into a bathroom, there",
                                "was no bathroom afterwards.)\""))


def c_change_machine(c):
    def first(c):
        offer(c, "The change machine is full of coins...",
              "Cream, open wide", "Don't",
              lambda c: (eat(c, "Cream bit a clean sphere out of the coin slot."),
                         c.se("Item1"), c.add(10310, [0, 0, 300]),
                         c.narr("Coins rolled out of the hole.", "Got 300G!"),
                         c.me("\"(...That's a crime.\\| A profitable crime.)\"")),
              lambda c: c.me("\"(I'm not that broke.\\| ...Yet.)\""), 6, -2)
    once(c, "sw_change", first,
         lambda c: c.narr("There's a perfectly round hole in the coin slot.",
                          "The arcade staff is pretending not to see it."))


def c_tv(c):
    c.narr("Cream stared at the TV.\\| The TV stared back.",
           "The picture got snowy, then went black.")
    c.me("\"(...Sorry.\\| It doesn't like reruns.)\"")


def c_aquarium(c):
    c.narr("All the fish swam to the far side of the tank and",
           "stayed there, trembling.")


def c_plant(c):
    c.narr("Cream nibbled one leaf. The rest of the plant",
           "seemed to wilt in fear.")


def c_smell(c):
    c.narr("Cream opened its mouth wide...", "...and ate the smell. Somehow.")
    c.me("\"(Useful.\\| I'm keeping that in mind.)\"")


def c_blood(c):
    c.narr("Cream lowered itself over the blood, as if to",
           "erase it.")
    c.me("\"(No. Leave it.\\| Someone should remember what",
         "happened here.)\"")
    void_add(c, V, -1)


def c_wheel(c):
    offer(c, "The wheel keeps spinning on its own.",
          "Erase the wheel", "Don't touch it",
          lambda c: (eat(c, "Half of the wheel is gone.\\| ...The other half", "keeps spinning."),
                     c.me("\"(Of course.\\| This ship is a Stand.\\| You can't",
                          "erase a Stand by eating its furniture.)\"")),
          lambda c: c.me("\"(Eating the steering wheel of a ship in the",
                         "middle of the ocean.\\| Even I know that's dumb.)\""), 2, -1)


def c_broken(c):
    c.me("\"(Broken things don't interest Cream.\\| There's",
         "nothing left to take.)\"")


def c_jeep(c):
    def first(c):
        offer(c, "Cream circled the jeep, curious.",
              "Erase it", "Leave it",
              lambda c: (eat(c, "The jeep's back half disappeared in a perfect", "curve."),
                         c.narr("Something fell out of what was left of the",
                                "glove box."),
                         c.se("Item1"), c.add(10310, [0, 0, 500]),
                         c.narr("Got 500G!"),
                         c.me("\"(Smuggler money.\\| I'm sure they won't miss it.)\"")),
              lambda c: c.me("\"(Bullet holes, burned seats...\\| it's been through",
                             "enough.)\""), 4, -2)
    once(c, "sw_jeep", first)


def c_submarine(c):
    c.me("\"(If the hatch won't open, Cream could make a",
         "new one.\\| ...And then the sea comes in.\\| Pass.)\"")


def c_rock(c):
    c.me("\"(Cream could swallow this rock without any",
         "effort.)\"")
    c.me("\"(But it would also swallow the floor under",
         "it.\\| In ruins.\\| Over a pit.\\| ...Let's use SP.)\"")


def c_floor(c):
    c.me("\"(Cream can't fill holes.\\| Only make them.)\"")


def c_road(c):
    offer(c, "Cream could clear the rubble in a second.",
          "Do it", "There are cops",
          lambda c: (eat(c, "A clean tunnel opened through the rubble..."),
                     c.narr("...and a police officer saw it.", "You walked away very quickly."),
                     c.me("\"(The road's still closed.\\| Now it's closed AND",
                          "weird.)\"")),
          lambda c: c.me("\"(Yeah.\\| 'A girl erased the rubble' is not a news",
                         "story I want to be in.)\""), 2, -1)


def c_cat(c):
    c.narr("The cat arched its back and hissed at the empty",
           "air next to you.\\| ...Right where Cream is.")


def c_bubbles(c):
    c.narr("One bubble drifted toward you...",
           "and vanished before it could pop.")
    c.say("Child", "\"...Where did it go?\"")
    c.me("\"(Somewhere nobody comes back from.\\| ...Don't tell",
         "kids that.)\"")


def c_mirror(c):
    c.narr("In the mirror, there is nothing standing beside",
           "you.\\| There never is.")


def c_bloodstain(c):
    c.narr("Cream leaned toward the old bloodstain, and the",
           "air around it went silent.")


def c_display_case(c):
    c.me("\"(Keep Cream away from the glass case.\\| Mom would",
         "kill me.\\| Mom would kill me TWICE.)\"")


def c_vampires(c):
    c.me("\"(Vampires regenerate from anything...\\| From",
         "anything that's left.)\"")
    c.me("\"(Cream doesn't leave anything.)\"")


def c_dio_bio(c):
    c.narr("Cream's outline flickered, as if something",
           "had called its name from far away.")
    void_add(c, V, 1)


def c_security(c):
    c.me("\"(Or Cream could just eat every door in the",
         "mansion.)\"")
    c.me("\"(...And DIO would know exactly where we are.\\|",
         "Codes it is.)\"")


def c_occult_stone(c):
    c.narr("Cream hovered near the stone... and refused to",
           "touch it.")
    c.me("\"(Something even Cream won't eat.\\| That's not",
         "reassuring.)\"")


def c_computer(c):
    c.narr("Cream drifted a little too close to the PC.")
    c.me("\"NOT THE PC.\\| ANYTHING BUT THE PC.\"")
    c.narr("Cream backed off.\\| Even it knows some lines can't",
           "be crossed.")


def c_nes(c):
    one_in(c, 2, lambda c: c.me("\"(Cream ate a cartridge once.\\| My save file was",
                                "on it.\\| I haven't forgiven it.)\""))


def c_freight_hook(c):
    c.me("\"(Cream could eat the rope...\\| and then whatever",
         "it's holding drops on my head.\\| Next.)\"")


def c_corpse_message(c):
    c.narr("Cream circled the corpse once, slowly.", "Then it looked at the door.")


def c_house(c):
    c.me("\"(Cream wants to go in.\\| Cream always wants to go",
         "in.\\| That's the problem with Cream.)\"")


def c_bunker(c):
    c.narr("Cream sank a little into the floor, eager to go",
           "down.")


def c_strange_solution(c):
    c.me("\"(If I feed it to Cream, does it disappear, or",
         "does Cream get weirder?)\"")
    c.me("\"(...Not finding out.)\"")


def c_pink_dark_boy(c):
    c.me("\"(Cream erased the last page of my copy once.\\|",
         "I still don't know how it ends.)\"")


def c_faucet(c):
    c.narr("Cream drank the stream of water as it came out.",
           "None of it reached the sink.")


def c_lamp(c):
    c.me("\"(If I rub the lamp and a genie comes out, Cream",
         "eats the genie.\\| No wishes for me.)\"")


# =============================================================== NEET

def n_locked(c):
    one_in(c, 3, lambda c: pick(c, [
        lambda c: c.me("\"(Locked.\\| ...I put my ear on the door anyway.\\|",
                       "Fuhehe.)\"", face=F_CREEPY),
        lambda c: c.me("\"(A locked door.\\| My natural habitat. Just from",
                       "the other side.)\""),
    ]))


def n_nothing(c):
    one_in(c, 3, lambda c: pick(c, [
        lambda c: c.me("\"(Nothing interesting...\\| except the dust bunnies.\\|",
                       "I'll name this one Kevin.)\"", face=F_CREEPY),
        lambda c: c.me("\"(I licked my finger and touched it.\\| Why did I do",
                       "that.\\| Nobody saw.\\| ...Right?)\"", face=F_PANIC),
    ]))


def n_stranger_room(c):
    c.me("\"(I wasn't going to barge in.\\| I was going to",
         "listen at the keyhole.\\| Like a lady.)\"", face=F_CREEPY)


def n_fridge(c):
    c.me("\"(Fresh groceries...\\| gross.\\| Where are the frozen",
         "dumplings? The expired pudding? The SOUL?)\"")


def n_wine(c):
    c.me("\"(Wine sorted by date...\\| This is how I sort my",
         "body pillows.)\"", face=F_CREEPY)


def n_dead(c):
    pick(c, [
        lambda c: c.me("\"(...I've seen worse on the internet.\\| That's not",
                       "a flex.\\| That's a cry for help.)\"", face=F_SHADED),
        lambda c: c.me("\"(I'm going to throw up.\\| ...Okay, I didn't.\\| I",
                       "have a strong stomach.\\| I eat cold pizza from",
                       "under the bed.)\"", face=F_PANIC),
    ])


def n_bathroom(c):
    c.me("\"(A bathroom.\\| I've been meaning to shower",
         "since...\\| Tuesday?\\| Which Tuesday.)\"", face=F_CREEPY)


def n_pink_dark_boy(c):
    c.me("\"(Pink Dark Boy...\\| Rohan Kishibe draws hands like",
         "nobody else.\\| ...I've traced them.\\| Many times.)\"", face=F_PERV)


def n_bawdy(c):
    c.me("\"(...For research.\\| Anatomy research.\\| For my",
         "art.\\| I'm keeping it.\\| Fuhehe.)\"", face=F_DROOL)


def n_panties(c):
    c.me("\"(Why does this trip keep giving me underwear?\\|",
         "...Not complaining.\\| Free laundry.)\"", face=F_CREEPY)


def n_jockstrap(c):
    c.me("\"(I'm not going to ask whose this is.\\| I'm just",
         "going to put it in my souvenir bag.)\"", face=F_PERV)
    c.me("\"(...Wait, why would I do that.\\| What's wrong",
         "with me.)\"", face=F_PANIC)


def n_bunny(c):
    c.me("\"(If I wear this, will I become popular?\\| ...No.\\|",
         "I'll become a meme.)\"", face=F_BLUSH)


def n_love_letter(c):
    c.me("\"(Nobody ever wrote me a love letter.\\| ...I could",
         "read it and pretend.)\"", face=F_PERV)
    c.me("\"(...No.\\| I'm a creep, not a monster.)\"")


def n_locker_fell(c):
    c.me("\"(...I sniffed the locker.\\| Why did I sniff the",
         "locker.)\"", face=F_PANIC)


def n_computer(c):
    c.me("\"(My precious PC-9801...\\| You're the only one who",
         "knows all my search history.)\"", face=F_PERV)
    c.me("\"(...Take it to the grave, buddy.)\"")


def n_nes(c):
    c.me("\"(The controller is sticky.\\| It's MY stickiness,",
         "so it's fine.)\"", face=F_CREEPY)


def n_gameboy(c):
    c.me("\"(My Game Boy.\\| Four AA batteries of pure",
         "happiness.\\| I've licked one to see if it was",
         "dead.\\| It wasn't.)\"", face=F_CREEPY)


def n_uniform(c):
    c.me("\"(My uniform still has the price tag.\\| I wore it",
         "for three days of school, then gave up.)\"")


def n_cat(c):
    c.me("\"(Kitty...\\| let me smell the top of your head...)\"", face=F_DROOL)
    c.narr("You smelled the cat. The cat allowed it.",
           "It was the best moment of your week.")


def n_blood(c):
    c.me("\"(...Ketchup.\\| Please be ketchup.\\| It's not",
         "ketchup.)\"", face=F_PANIC)


def n_smell(c):
    c.me("\"(A strong odor?\\| Amateurs.\\| Come to my room after",
         "a three-day raid.)\"", face=F_CREEPY)


def n_tv(c):
    c.me("\"(I know this episode.\\| I could narrate the whole",
         "thing.)\"")
    c.me("\"(I won't.\\| People get weird when I do that.)\"", face=F_SHADED)


def n_house(c):
    c.me("\"(A normal family lives there.\\| With sunlight and",
         "vegetables.)\"")
    c.me("\"(...I could look through the window a little.\\|",
         "Just to study normal people.)\"", face=F_CREEPY)


def n_nurse_beds(c):
    c.me("\"(I'm always sick.\\| Sick of people.\\| That",
         "counts.)\"")


def n_cosmetics(c):
    c.me("\"(Mom's makeup.\\| The final boss of being a",
         "girl.\\| I never even reached the first level.)\"")


def n_seventeen(c):
    c.me("\"(Seventeen magazine.\\| Sis reads these.\\| She",
         "knows how to be a person.)\"", face=F_SHADED)


def n_textbooks(c):
    c.me("\"(Sis' textbooks...\\| I'll borrow one.\\| For the",
         "smell of a functioning human being.)\"", face=F_CREEPY)


def n_kakyoin_sleep(c):
    c.me("\"(He's asleep...\\| I'm just going to count his",
         "eyelashes.\\| For science.)\"", face=F_DROOL)
    c.narr("You got to forty-three before Holly walked in",
           "and gently escorted you out.")


def n_stuffed(c):
    c.me("\"(...I need to hide in a stuffed animal.\\| This is",
         "the most relatable thing in the whole game.)\"")


def n_faucet(c):
    c.me("\"(Tap water.\\| The drink of champions, and of",
         "people who forgot to buy cola.)\"")


def n_change_machine(c):
    c.me("\"(The coin return.\\| Always check the coin",
         "return.)\"")
    c.narr("You stuck your finger in. It came back",
           "sticky.\\| You licked it anyway.")


def n_corpse_message(c):
    c.me("\"(Written in blood...\\| that's so metal.\\| Wait,",
         "no.\\| That's horrible.\\| But also metal.)\"", face=F_CREEPY)


def n_sushi(c):
    c.me("\"(Raw fish.\\| I only eat fish if it comes in a",
         "stick shape.)\"")


def n_restaurant(c):
    c.me("\"(A restaurant.\\| With waiters.\\| Who TALK to",
         "you.\\| ...I'll wait outside.)\"", face=F_PANIC)


def n_bunker(c):
    c.me("\"(A secret room underground...\\| Dark, quiet, no",
         "people...\\| Finally, a place that gets me.)\"", face=F_PERV)


def n_diary(c):
    c.me("\"(Reading someone's diary.\\| Fuhehe...\\| This is",
         "the most fun I've had in this mansion.)\"", face=F_CREEPY)


def n_aquarium(c):
    c.me("\"(Fish just float around all day and people",
         "think they're beautiful.)\"")
    c.me("\"(I float around all day too.\\| Nobody calls me",
         "beautiful.)\"", face=F_TEARY)


def n_lamp(c):
    c.me("\"(If a genie comes out, my first wish is a",
         "fridge that refills itself.)\"")
    c.me("\"(My second wish is classified.\\| Fuhehe.)\"", face=F_PERV)


def n_freight_hook(c):
    c.me("\"(I could hang my hoodie on this...\\| and then",
         "I'd have to take it off.\\| Never.)\"")


def n_bubbles(c):
    c.me("\"(Kids are so pure.\\| I was like that too.\\| Then",
         "I found the internet.)\"", face=F_SHADED)


def n_mirror(c):
    c.me("\"(Ugh. A mirror.\\| ...Hey, my hair's covering my",
         "eyes so I can't even see myself.\\| Big brain.)\"", face=F_CREEPY)


# =============================================================== hooks

# (anchor, map ids or None for every map, Cream scene, NEET scene)
HOOKS = [
    ("It's locked.", None, c_locked, n_locked),
    ("The door won't open.", None, c_locked, n_locked),
    ("There is nothing interesting here.", None, c_nothing, n_nothing),
    ("Nothing really catches your eye...", None, c_nothing, n_nothing),
    ("You can't just barge into a stranger's room", None, None, n_stranger_room),
    ("It's a fridge.", None, c_fridge, n_fridge),
    ("It's a wine cabinet.", None, c_wine, n_wine),
    ("He's dead...", None, c_dead, n_dead),
    ("He's dead. His face has been cut off.", None, c_dead, n_dead),
    ("It's the bathroom.", None, c_bathroom, n_bathroom),
    ("Pink Dark Boy is on the shelf.", None, c_pink_dark_boy, n_pink_dark_boy),
    ("Got Bawdy Magazine!", None, None, n_bawdy),
    ("Got Panties!", None, None, n_panties),
    ("Got Jockstrap!", None, None, n_jockstrap),
    ("Got Bunny Suit!", None, None, n_bunny),
    ("There's a love letter inside.", None, None, n_love_letter),
    ("Something fell out of the locker...", None, None, n_locker_fell),
    ("You got this computer for your birthday.", None, c_computer, n_computer),
    ("It's an NES.", None, c_nes, n_nes),
    ("It's a Game Boy.", None, None, n_gameboy),
    ("Your school uniform is hanging here.", None, None, n_uniform),
    ("The cat is behaving nicely.", None, c_cat, n_cat),
    ("It's a change machine.", None, c_change_machine, n_change_machine),
    ("An old TV program is playing.", None, c_tv, n_tv),
    ("It's an aquarium.", None, c_aquarium, n_aquarium),
    ("It's a potted plant.", None, c_plant, None),
    ("...It has a strong odor.", None, c_smell, n_smell),
    ("There's a large amount of blood.", None, c_blood, n_blood),
    ("The wheel is moving on its own!", None, c_wheel, None),
    ("It's broken.", None, c_broken, None),
    ("It's an old Jeep!", None, c_jeep, None),
    ("It's a submarine!", None, c_submarine, None),
    ("This rock seems to have been moved by someone.", None, c_rock, None),
    ("The floor is broken and you can't pass!", None, c_floor, None),
    ("The road is blocked off because of the explosion.", None, c_road, None),
    ("The child is blowing bubbles.", None, c_bubbles, n_bubbles),
    ("There's a mirror on the wall.", None, c_mirror, n_mirror),
    ("There's a faint bloodstain at your feet.", None, c_bloodstain, None),
    ("It's a glass display case.", None, c_display_case, None),
    ("-Vampires-", None, c_vampires, None),
    ("Dio Brando,", None, c_dio_bio, None),
    ("This mansion has a security system in place.", None, c_security, None),
    ("This stone was brought in by a member of the", None, c_occult_stone, None),
    ("It's a freight hook.", None, c_freight_hook, n_freight_hook),
    ("It's the corpse of a terrorist!", None, c_corpse_message, n_corpse_message),
    ("It's a ghost...", None, c_corpse_message, n_corpse_message),
    ("This is a regular house.", None, c_house, n_house),
    ("There's a bunker underneath.", None, c_bunker, n_bunker),
    ("There's a strange solution inside...", None, c_strange_solution, None),
    ("There's a faucet...", None, c_faucet, n_faucet),
    ("It's a pretty Egyptian lamp", None, c_lamp, n_lamp),
    ("The beds in the nurse's office are for SICK PEOPLE", None, None, n_nurse_beds),
    ("It's full of Mom's cosmetics", None, None, n_cosmetics),
    ("There are a bunch of neatly-organized issues of", None, None, n_seventeen),
    ("It's some of Sis' textbooks.", None, None, n_textbooks),
    ("He's still woozy from the anaesthesia", None, None, n_kakyoin_sleep),
    ("It's a stuffed animal.", None, None, n_stuffed),
    ("Sushi Bar", None, None, n_sushi),
    ("Italian Restaurant", None, None, n_restaurant),
    ("Chinese Restaurant", None, None, n_restaurant),
    ("June 2nd", None, None, n_diary),
    ("May 25th", None, None, n_diary),
]
# =============================================================== overworld NPCs
# Townspeople react to Cream. Anchors starting with "=" match the speaker line
# exactly ("=Man:" does not match "Woman:").

def npc_man(c):
    one_in(c, 4, lambda c: pick(c, [
        lambda c: c.narr("He kept glancing at the empty air next to you,",
                         "sweating, and didn't know why."),
        lambda c: c.narr("His hat blew off in a wind nobody felt.",
                         "It never landed."),
        lambda c: c.me("\"(Cream is circling him.\\| ...Stop it.\\| He",
                       "hasn't done anything.\\| Yet.)\""),
        lambda c: c.narr("Cream leaned close to his neck.\\| He rubbed it,",
                         "shivering."),
    ]))


def npc_woman(c):
    one_in(c, 3, lambda c: pick(c, [
        lambda c: c.narr("One of her earrings is gone.\\| Just one.",
                         "Something next to you is chewing."),
        lambda c: c.narr("She stepped back from you without knowing why.",
                         "Animals do that too."),
    ]))


def npc_child(c):
    one_in(c, 2, lambda c: (
        c.say("Child", "\"Why is there a big skull behind you?\""),
        c.me("\"...You can see it?\""),
        c.narr("The child smiled and waved.\\| Cream didn't wave",
               "back.\\| It opened its mouth."),
        c.me("\"(NO.)\""),
        void_add(c, V, -1)))


def npc_rob(c):
    """Merchants: once a day, Cream can empty the cash box."""
    c.if_var(V["rob_day"], 0, VAR_DAY, is_var=True, has_else=True)
    one_in(c, 3, lambda c: c.narr("Cream is staring at the cash box again."))
    c.else_()
    offer(c, "The cash box is right there.\\| So are his hands.",
          "Let Cream eat it", "Just shop",
          lambda c: (eat(c, "The cash box was gone.\\| So were the two",
                         "fingers that were resting on it."),
                     c.se("Item1"), c.add(10310, [0, 0, 150]), c.narr("Got 150G!"),
                     c.var(V["rob_day"], 0, 1, VAR_DAY),
                     c.me("\"(He hasn't noticed yet.\\| Walk.\\| Don't run.)\"")),
          lambda c: c.var(V["rob_day"], 0, 1, VAR_DAY), 3, -1)
    c.end_if()


def npc_delinquent(c):
    c.narr("The delinquent's switchblade was in his hand.",
           "Then it wasn't.\\| Neither was the tip of his thumb.")
    c.say("Delinquent", "\"Wh-What the hell?!\\| ...F-Forget it, I didn't",
          "see you!\"")


def npc_beggar(c):
    c.me("\"(...Cream doesn't eat from people who have",
         "nothing.\\| That's the one rule it has.)\"")
    c.add(10310, [1, 0, 30])
    c.narr("You left 30G in his cup.")
    void_add(c, V, -2)


def npc_suspicious(c):
    c.narr("Cream ate the bag he was clutching.",
           "It was full of stolen wallets.\\| Was.")
    void_add(c, V, 1)


def npc_police(c):
    one_in(c, 2, lambda c: c.me("\"(Officer, my Stand ate a man's leg yesterday.",
                                "\\| ...I didn't say that out loud. Good.)\""))


def npc_taxi(c):
    c.narr("The driver checked his mirror twice.")
    c.say("Driver", "\"...Did somebody else get in?\"")


def npc_nurse(c):
    one_in(c, 2, lambda c: c.narr("The stethoscope found your heartbeat...",
                                  "and right next to it, a silence that",
                                  "shouldn't be there."))


def npc_patient(c):
    c.narr("Cream leaned over the sick man's bed, curious.",
           "You pulled it back before it got any closer.")
    void_add(c, V, -1)


def npc_bartender(c):
    one_in(c, 2, lambda c: c.narr("Cream drank the whiskey.\\| And the glass.",
                                  "The bartender is still looking for it."))


def npc_sunglasses(c):
    c.me("\"Cream doesn't kill cats.\\| It deletes them.\"")
    c.narr("He walked away very fast.")


def npc_terrorist(c):
    c.narr("His rifle was gone.\\| So was the hand on the",
           "trigger.\\| He stared at the stump, not even",
           "screaming yet.")
    void_add(c, V, 2)


def npc_concierge(c):
    c.say("Concierge", "\"...And, um, please don't make holes in the walls",
          "this time.\"")


def npc_clerk(c):
    one_in(c, 3, lambda c: c.narr("Cream ate a bag of chips off the shelf.",
                                  "The clerk blamed the kid in line."))


def npc_chef(c):
    one_in(c, 2, lambda c: c.say("Chef", "\"Hey! Where did my cleaver go?!\\| I just",
                                 "put it down!\""))


def npc_student(c):
    one_in(c, 3, lambda c: c.me("\"(They say a kid in Class 2 just vanished",
                                "last month.\\| ...That wasn't me.\\| Probably.)\""))


def npc_guard(c):
    c.say("Guard", "\"The Foundation has a file on your Stand.\\|",
          "...It's mostly blank pages.\\| Nobody who got close",
          "enough came back with notes.\"")


NPC_HOOKS = [
    ("=Man:", npc_man), ("=Tourist:", npc_man), ("=Worker:", npc_man), ("=Young Man:", npc_man),
    ("=Seaman:", npc_man), ("=Businessman:", npc_man), ("=Traveler:", npc_man),
    ("=Woman:", npc_woman), ("=Girl:", npc_woman), ("=Young Woman:", npc_woman),
    ("=Middle-Aged Woman:", npc_woman), ("=Young Lady:", npc_woman),
    ("=Child:", npc_child), ("=Boy:", npc_child), ("=Young Girl:", npc_child),
    ("=Merchant:", npc_rob), ("=Questionable Merchant:", npc_rob), ("=Shopkeep:", npc_rob),
    ("=Souvenir Seller:", npc_rob), ("=Old Lady:", npc_rob), ("=Old Man:", npc_rob),
    ("=Delinquent:", npc_delinquent), ("=Beggar:", npc_beggar),
    ("=Suspicious Man:", npc_suspicious), ("=Policeman:", npc_police), ("=Taxi:", npc_taxi),
    ("=Nurse:", npc_nurse), ("=Doctor:", npc_nurse), ("=Patient:", npc_patient),
    ("=Bartender:", npc_bartender), ("=Man With Sunglasses:", npc_sunglasses),
    ("=Terrorist:", npc_terrorist), ("=Concierge:", npc_concierge), ("=Clerk:", npc_clerk),
    ("=Chef:", npc_chef), ("=Schoolboy:", npc_student), ("=Schoolgirl:", npc_student),
    ("=Guard:", npc_guard),
]
HOOKS += [(a, None, fn, None) for a, fn in NPC_HOOKS]


REWARD_SWITCHES = {"sw_change": "Cream ate the change machine",
                   "sw_jeep": "Cream ate the jeep"}


def build(fn):
    c = Story()
    fn(c)
    return c.list


def hook_message(cmds, anchor, scenes):
    """After (or, when a choice follows, before) every message containing
    `anchor`, add each (condition, scene) pair."""
    out, i, n = [], 0, 0
    while i < len(cmds):
        if cmds[i][0] != 10110:
            out.append(cmds[i])
            i += 1
            continue
        j, text = i + 1, cmds[i][2]
        while j < len(cmds) and cmds[j][0] == 20110:
            text += " " + cmds[j][2]
            j += 1
        box = cmds[i:j]
        hit = cmds[i][2].strip() == anchor[1:] if anchor.startswith("=") else anchor in text
        if not hit:
            out += box
            i = j
            continue
        ind = cmds[i][1]
        extra = []
        for cond, scene in scenes:
            extra.append((12010, ind, "", list(cond)))
            extra += shifted(scene, ind + 1)
            extra += [(10, ind + 1, "", []), (22011, ind, "", [])]
        before = j < len(cmds) and cmds[j][0] in (10140, 10740)
        out += (extra + box) if before else (box + extra)
        n += 1
        i = j
    return out, n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game")
    ap.add_argument("--lcf2xml", required=True)
    a = ap.parse_args()
    stats = {"hooks": 0, "maps": 0}
    hit = set()
    with tempfile.TemporaryDirectory() as tmp:
        def conv(path):
            subprocess.run([a.lcf2xml, path], cwd=tmp, check=True, capture_output=True)
        conv(os.path.join(a.game, "RPG_RT.ldb"))
        edb = os.path.join(tmp, "RPG_RT.edb")
        tree = ET.parse(edb)
        db = tree.getroot()[0]
        names = {v.findtext("name"): int(v.get("id")) for v in db.find("variables")}
        V["void"] = names["Cream void"]
        vars_el, sws = db.find("variables"), db.find("switches")
        for k, name in (("roll", "World roll"), ("rob_day", "World robbed on day")):
            V[k] = len(vars_el) + 1
            ET.SubElement(ET.SubElement(vars_el, "Variable", id=f"{V[k]:04d}"), "name").text = name
        for key, name in REWARD_SWITCHES.items():
            V[key] = len(sws) + 1
            ET.SubElement(ET.SubElement(sws, "Switch", id=f"{V[key]:04d}"), "name").text = name
        tree.write(edb, encoding="utf-8", xml_declaration=True)
        conv(edb)
        shutil.copy(os.path.join(tmp, "RPG_RT.ldb"), os.path.join(a.game, "RPG_RT.ldb"))

        hooks = []
        for anchor, maps, cream, neet in HOOKS:
            scenes = []
            if cream:
                scenes.append((CREAM_COND, build(cream)))
            if neet:
                scenes.append((NEET_COND, build(neet)))
            hooks.append((anchor, maps, scenes))

        for lmu in sorted(glob.glob(os.path.join(a.game, "Map*.lmu"))):
            map_id = int(os.path.basename(lmu)[3:7])
            conv(lmu)
            emu = os.path.join(tmp, os.path.basename(lmu)[:-4] + ".emu")
            tree = ET.parse(emu)
            changed = False
            for lst in tree.getroot().iter("event_commands"):
                cmds = [cmd_tuple(e) for e in lst]
                total = 0
                for anchor, maps, scenes in hooks:
                    if maps and map_id not in maps:
                        continue
                    cmds, k = hook_message(cmds, anchor, scenes)
                    if k:
                        hit.add(anchor)
                    total += k
                if total:
                    for e in list(lst):
                        lst.remove(e)
                    for t in cmds:
                        lst.append(make_cmd(*t))
                    stats["hooks"] += total
                    changed = True
            if changed:
                tree.write(emu, encoding="utf-8", xml_declaration=True)
                conv(emu)
                shutil.copy(emu[:-4] + ".lmu", lmu)
                stats["maps"] += 1
            os.remove(emu)
    missing = [h[0] for h in HOOKS if h[0] not in hit]
    stats["objects"] = len(HOOKS) - len(missing)
    print(stats)
    if missing:
        print("anchors not found:", missing)


if __name__ == "__main__":
    main()
