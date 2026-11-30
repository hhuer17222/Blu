#!/usr/bin/env bash
# Build the Blu mod from an untouched copy of 7SU-R v1.2.23.
#
# Usage: tools/build_mod.sh "path/to/7SU-R v1.2.23" OUT_DIR [path/to/lcf2xml]
#
# Produces:
#   OUT_DIR/game/              full modded copy of the game (ready to play)
#   OUT_DIR/blu-mod-patch.zip  only the files the mod adds/changes, to extract
#                              over an existing 7SU-R v1.2.23 folder
set -euo pipefail
GAME="$1"; OUT="$2"; LCF2XML="${3:-lcf2xml}"
HERE="$(cd "$(dirname "$0")" && pwd)"

[[ -f "$GAME/RPG_RT.ldb" ]] || { echo "not a game folder: $GAME" >&2; exit 1; }
rm -rf "$OUT/game"; mkdir -p "$OUT"
cp -r "$GAME" "$OUT/game"

python3 "$HERE/neet_assets.py" "$OUT/game"
python3 "$HERE/neet_mod.py" "$OUT/game" --lcf2xml "$LCF2XML"
python3 "$HERE/cream_assets.py" "$OUT/game"
python3 "$HERE/cream_mod.py" "$OUT/game" --lcf2xml "$LCF2XML"
python3 "$HERE/cream_battle.py" "$OUT/game" --lcf2xml "$LCF2XML"
python3 "$HERE/battle_hud.py" "$OUT/game" --lcf2xml "$LCF2XML" --all-troops
python3 "$HERE/extras_mod.py" "$OUT/game" --lcf2xml "$LCF2XML"
python3 "$HERE/world_mod.py" "$OUT/game" --lcf2xml "$LCF2XML"

# Map sprites made with charset_builder.py
if compgen -G "$HERE/../sprites/CharSet/*.png" >/dev/null; then
  cp "$HERE"/../sprites/CharSet/*.png "$OUT/game/CharSet/"
fi

cd "$OUT/game"
rm -f "$OUT/blu-mod-patch.zip"
CHANGED_MAPS=$(for m in Map*.lmu; do cmp -s "$m" "$GAME/$m" || echo "$m"; done)
zip -q -X "$OUT/blu-mod-patch.zip" RPG_RT.ldb $CHANGED_MAPS EasyRPG.ini Picture/hud_*.png \
  Picture/lady-5.png Picture/shasin-neetshoujo.png FaceSet/neet-face.png \
  CharSet/neet.png CharSet/neet2.png Picture/Cream.png Picture/Cream2ENG.png CharSet/cream-void.png Battle/cream-fx.png \
  $(cd "$HERE/../sprites/CharSet" 2>/dev/null && ls *.png 2>/dev/null | sed 's|^|CharSet/|')
echo "built: $OUT/game and $OUT/blu-mod-patch.zip"
