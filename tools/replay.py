#!/usr/bin/env python3
"""Drive EasyRPG Player with a deterministic input script and take a screenshot.

Arrow keys sent through a virtual X keyboard are unreliable, so this writes an
EasyRPG input log (one line per logical frame) and replays it.

Script syntax (one step per token, separated by spaces):
    title        press DECISION on the title screen (New Game)
    z            DECISION
    up/down/left/right/x   UP / DOWN / LEFT / RIGHT / CANCEL
    zN           N times DECISION (e.g. z5)
    wN           wait N frames (default gap between steps: --gap)
Each press is held 4 frames; steps are --gap frames apart.

Usage:
  python3 tools/replay.py GAME_DIR OUT.png "title z z up up z w60 z" [--gap 70] [--player PATH] [-- extra args]
"""
import argparse
import os
import subprocess
import tempfile
import time

BUTTONS = {"z": "DECISION", "x": "CANCEL", "up": "UP", "down": "DOWN", "left": "LEFT", "right": "RIGHT"}


def build_log(script, gap, title_frame=200):
    lines = []
    frame = 40                                   # frames counted from New Game
    title_done = False
    for tok in script.split():
        if tok == "title":
            lines.append(f"F {title_frame},DECISION")
            title_done = True
            continue
        if tok.startswith("w"):
            frame += int(tok[1:])
            continue
        name, count = tok, 1
        if tok[0] == "z" and tok[1:].isdigit():
            name, count = "z", int(tok[1:])
        for _ in range(count):
            for k in range(4):
                lines.append(f"F {frame + k},{BUTTONS[name]}")
            frame += gap
    # the counter restarts at New Game: the title press comes first in the file
    return (["H EasyRPG Player Recording", "V 2 replay.py"] +
            ([lines.pop(0)] if title_done else []) + lines + [f"F {frame + 100000},SHIFT"]), frame


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game")
    ap.add_argument("out")
    ap.add_argument("script")
    ap.add_argument("--gap", type=int, default=70)
    ap.add_argument("--player", default=os.environ.get("PLAYER", "easyrpg-player"))
    ap.add_argument("--fps", type=float, default=45.0, help="pessimistic frames per second")
    ap.add_argument("extra", nargs="*")
    a = ap.parse_args()
    lines, last = build_log(a.script, a.gap)
    with tempfile.TemporaryDirectory() as tmp:
        log = os.path.join(tmp, "in.log")
        open(log, "w").write("\n".join(lines) + "\n")
        disp = ":%d" % (90 + os.getpid() % 9)
        xvfb = subprocess.Popen(["Xvfb", disp, "-screen", "0", "640x480x24"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1)
        env = dict(os.environ, DISPLAY=disp, SDL_AUDIODRIVER="dummy")
        p = subprocess.Popen([a.player, "--project-path", a.game, "--window", "--scaling", "nearest",
                              "--replay-input", log] + a.extra, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(6 + last / a.fps)
        subprocess.run(["import", "-window", "root", a.out], env=env)
        p.kill()
        xvfb.kill()
    print("frames scripted:", last, "->", a.out)


if __name__ == "__main__":
    main()
