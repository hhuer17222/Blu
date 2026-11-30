#!/usr/bin/env python3
"""Build RPG Maker 2003 CharSets in the style of 7SU-R.

A new character is made from:
  * a *base body* taken from one of the game's own CharSets (so proportions,
    walk cycle and outline style match the game exactly);
  * a *recolor* map that changes the base body's clothes/shoes colours;
  * a *head* drawn in ASCII for three directions (up, right, down). The left
    head is the mirror of the right one. The head is drawn in the coordinates
    of the base's standing frame; for the walking frames the builder detects
    how far the base head moved (bobbing) and moves the new head with it.

Usage:
  python3 tools/charset_builder.py SPEC.json [SPEC2.json ...] \
      --game "path/to/7SU-R v1.2.23" --out sprites/CharSet/Name.png

Up to 8 specs fill the 8 character slots of one CharSet sheet (288x256).
"""
import argparse
import json
import os
import sys

from PIL import Image

CELL_W, CELL_H = 24, 32
BLOCK_W, BLOCK_H = CELL_W * 3, CELL_H * 4
TRANSPARENT = (1, 137, 255)          # colour key used by the game (index 0)
DIRS = ["up", "right", "down", "left"]  # RPG Maker 2003 row order
MATCH_ROWS = range(15, 22)           # rows that hold only head pixels


def hex_rgb(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def load_frames(game, sheet, slot):
    """Return frames[dir][step] as 2D lists of RGB tuples (None = transparent)."""
    im = Image.open(os.path.join(game, "CharSet", sheet))
    key = tuple(im.getpalette()[:3]) if im.mode == "P" else None
    rgb = im.convert("RGB")
    px = rgb.load()
    bx, by = (slot % 4) * BLOCK_W, (slot // 4) * BLOCK_H
    frames = []
    for d in range(4):
        row = []
        for s in range(3):
            x0, y0 = bx + s * CELL_W, by + d * CELL_H
            cell = []
            for y in range(CELL_H):
                line = []
                for x in range(CELL_W):
                    c = px[x0 + x, y0 + y]
                    is_key = c == key or abs(c[0] - 1) <= 1 and abs(c[1] - 137) <= 1 and c[2] == 255
                    line.append(None if is_key else c)
                cell.append(line)
            row.append(cell)
        frames.append(row)
    return frames


def mirror(cell):
    return [list(reversed(r)) for r in cell]


def best_shift(ref, frame, rng=3):
    """Find (dx, dy) that best aligns the head of `ref` onto `frame`."""
    best, best_score = (0, 0), None
    for dy in range(-rng, rng + 1):
        for dx in range(-rng, rng + 1):
            score = 0
            for y in MATCH_ROWS:
                for x in range(CELL_W):
                    a = ref[y][x]
                    if a is None:
                        continue
                    ty, tx = y + dy, x + dx
                    if 0 <= ty < CELL_H and 0 <= tx < CELL_W:
                        score += 1 if frame[ty][tx] == a else -1
                    else:
                        score -= 1
            if best_score is None or score > best_score:
                best, best_score = (dx, dy), score
    return best


def parse_head(lines, colors):
    """ASCII -> dict {(x, y): rgb or None}. '.' = keep base, '_' = erase."""
    out = {}
    for y, line in enumerate(lines):
        if len(line) != CELL_W:
            raise ValueError(f"head row {y} has {len(line)} chars, expected {CELL_W}: {line!r}")
        for x, ch in enumerate(line):
            if ch == ".":
                continue
            out[(x, y)] = None if ch == "_" else colors[ch]
    return out


def mirror_head(head):
    return {(CELL_W - 1 - x, y): c for (x, y), c in head.items()}


def build_character(spec, game):
    base = spec["base"]
    frames = load_frames(game, base["sheet"], base["slot"])
    colors = {k: hex_rgb(v) for k, v in spec["colors"].items()}
    recolor = {hex_rgb(k): hex_rgb(v) for k, v in spec.get("recolor", {}).items()}

    heads = {d: parse_head(spec["head"][d], colors) for d in ("up", "right", "down")}
    # Left head: mirror of the right head, re-aligned to the base's left pose.
    ref_right = frames[1][1]
    lx, ly = best_shift(mirror(ref_right), frames[3][1])
    heads["left"] = {(x + lx, y + ly): c for (x, y), c in mirror_head(heads["right"]).items()}
    # Standing frames are the references used to detect head bobbing.
    refs = {name: frames[d][1] for d, name in enumerate(DIRS)}

    result = []
    for d, name in enumerate(DIRS):
        row = []
        for s in range(3):
            cell = [[recolor.get(c, c) if c is not None else None for c in line]
                    for line in frames[d][s]]
            dx, dy = (0, 0) if s == 1 else best_shift(refs[name], frames[d][s])
            for (x, y), c in heads[name].items():
                tx, ty = x + dx, y + dy
                if 0 <= tx < CELL_W and 0 <= ty < CELL_H:
                    cell[ty][tx] = c
            row.append(cell)
        result.append(row)
    return result


def compose(chars):
    sheet = Image.new("RGB", (BLOCK_W * 4, BLOCK_H * 2), TRANSPARENT)
    px = sheet.load()
    for slot, ch in enumerate(chars):
        bx, by = (slot % 4) * BLOCK_W, (slot // 4) * BLOCK_H
        for d in range(4):
            for s in range(3):
                for y in range(CELL_H):
                    for x in range(CELL_W):
                        c = ch[d][s][y][x]
                        if c is not None:
                            px[bx + s * CELL_W + x, by + d * CELL_H + y] = c
    # Indexed PNG with the colour key at index 0, as RPG Maker 2003 expects.
    pixels = sheet.get_flattened_data() if hasattr(sheet, "get_flattened_data") else sheet.getdata()
    colours = [TRANSPARENT] + sorted({c for c in pixels if c != TRANSPARENT})
    if len(colours) > 256:
        raise ValueError("more than 256 colours")
    pal = Image.new("P", (1, 1))
    flat = [v for c in colours for v in c]
    pal.putpalette(flat + [0] * (768 - len(flat)))
    index = {c: i for i, c in enumerate(colours)}
    out = Image.new("P", sheet.size, 0)
    out.putpalette(pal.getpalette())
    opx = out.load()
    for y in range(sheet.height):
        for x in range(sheet.width):
            opx[x, y] = index[px[x, y]]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--game", required=True, help="game folder (contains CharSet/)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview", help="also write an enlarged RGB preview here")
    ap.add_argument("--scale", type=int, default=4)
    a = ap.parse_args()
    if len(a.specs) > 8:
        sys.exit("a CharSet holds at most 8 characters")
    chars = []
    for path in a.specs:
        with open(path) as f:
            chars.append(build_character(json.load(f), a.game))
    out = compose(chars)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    out.save(a.out)
    print("wrote", a.out)
    if a.preview:
        os.makedirs(os.path.dirname(os.path.abspath(a.preview)), exist_ok=True)
        out.convert("RGB").resize((out.width * a.scale, out.height * a.scale), Image.NEAREST).save(a.preview)
        print("wrote", a.preview)


if __name__ == "__main__":
    main()
