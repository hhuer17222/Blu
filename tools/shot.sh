#!/usr/bin/env bash
# Run EasyRPG Player headless (Xvfb) and take screenshots.
# Usage: tools/shot.sh GAME_DIR OUT_PREFIX "SECS[:KEYS] SECS[:KEYS] ..." [player args...]
#   Each step waits SECS seconds, optionally sends xdotool KEYS (comma separated),
#   then saves OUT_PREFIX_<n>.png.
# Env: PLAYER=path to easyrpg-player binary.
set -u
GAME="$1"; OUT="$2"; STEPS="$3"; shift 3
PLAYER="${PLAYER:-easyrpg-player}"
DISP=":$((90 + RANDOM % 9))"
Xvfb "$DISP" -screen 0 640x480x24 >/dev/null 2>&1 &
XPID=$!
sleep 1
export DISPLAY="$DISP" SDL_AUDIODRIVER=dummy
"$PLAYER" --project-path "$GAME" --window --scaling nearest "$@" >"${OUT}_log.txt" 2>&1 &
PPID_=$!
n=0
for step in $STEPS; do
  secs="${step%%:*}"; keys=""
  [[ "$step" == *:* ]] && keys="${step#*:}"
  sleep "$secs"
  if [[ -n "$keys" ]]; then
    IFS=',' read -ra ks <<<"$keys"
    for k in "${ks[@]}"; do xdotool search --sync --onlyvisible --class "" windowactivate --sync >/dev/null 2>&1; xdotool keydown "$k"; sleep 0.12; xdotool keyup "$k"; sleep 0.2; done
  fi
  n=$((n + 1))
  import -window root "${OUT}_${n}.png"
done
kill "$PPID_" 2>/dev/null; sleep 0.5; kill "$XPID" 2>/dev/null
wait 2>/dev/null
echo "shots: $n"
