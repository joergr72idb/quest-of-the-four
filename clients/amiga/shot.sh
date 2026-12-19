#!/bin/sh
# Headless match for the Amiga client: the Quest server and 3 bots on this PC, then the Amiga kit's
# make shot (FS-UAE with the AROS ROM, FujiNet-PC on a virtual serial cable) runs build/quest.
#   clients/amiga/shot.sh          (make shot calls it) -> build/shot.png, build/shot.txt, build/logs/
#   RUN=1 clients/amiga/shot.sh    (make run): the same in a window, to play
# A server already listening on 6540 is used as it is (no bots then).
set -e
Q="$(cd "$(dirname "$0")/../.." && pwd)"
C="$Q/clients/amiga"
mkdir -p "$C/build/logs"
pids=""
cleanup() { for p in $pids; do kill "$p" 2>/dev/null || true; done; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM

if ! python3 -c "import socket; socket.create_connection(('127.0.0.1', 6540), 1)" 2>/dev/null; then
    python3 "$Q/server/quest_server.py" --no-view --web 0 --log-input > "$C/build/logs/server.log" 2>&1 & pids="$pids $!"
    sleep 1
    python3 "$Q/tools/quest_bot.py" --bots 3 > "$C/build/logs/bots.log" 2>&1 & pids="$pids $!"
fi
if [ -n "${RUN:-}" ]; then
    make -C "${DEV:?}" run PROGRAM="$C/build/quest"
    exit 0
fi
make -C "${DEV:?}" shot PROGRAM="$C/build/quest" SHOT_MS="${SHOT_MS:-40000}" KEYS="${KEYS:-}"
cp "$DEV/build/shot.png" "$DEV/build/shot.txt" "$C/build/"
cp "$DEV/build/logs/line.log" "$C/build/logs/" 2>/dev/null || true
