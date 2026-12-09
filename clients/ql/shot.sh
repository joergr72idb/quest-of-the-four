#!/bin/sh
# Headless match for the QL client: the Quest server and 3 bots on this PC, then the network driver's test
# setup (FujiNet-PC on a virtual serial cable, the n1_ driver, sQLux) runs the client.
#   clients/ql/shot.sh            (make shot calls it) -> build/shot*.png, build/logs/
#   RUN=1 clients/ql/shot.sh      (make run): the same in a window, to play
# A server already listening on 6540 is used as it is (no bots then).
set -e
Q="$(cd "$(dirname "$0")/../.." && pwd)"
C="$Q/clients/ql"
mkdir -p "$C/build/logs"
pids=""
cleanup() { for p in $pids; do kill "$p" 2>/dev/null || true; done; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM

if ! python3 -c "import socket; socket.create_connection(('127.0.0.1', 6540), 1)" 2>/dev/null; then
    python3 "$Q/server/quest_server.py" --no-view --web 0 --log-input > "$C/build/logs/server.log" 2>&1 & pids="$pids $!"
    sleep 1
    python3 "$Q/tools/quest_bot.py" --bots 3 > "$C/build/logs/bots.log" 2>&1 & pids="$pids $!"
fi
TEST=quest QLDIR="$C/build/ql" FRAMES="${FRAMES:-3000}" QUEST_KEYS="${KEYS:-}" "${FNQL:?}/tools/test.sh"
[ -n "${RUN:-}" ] && exit 0
cp "$FNQL"/build/shot*.png "$C/build/"
cp "$FNQL"/build/logs/line.log "$C/build/logs/" 2>/dev/null || true
