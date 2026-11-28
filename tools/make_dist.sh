#!/bin/sh
# Builds all four retro clients for one server into dist/, for handing to the players.
#
#   tools/make_dist.sh 10.0.0.5              for the server 10.0.0.5:6540: the address your players reach
#   tools/make_dist.sh 10.0.0.5 6541         another port
#
# dist/ is not in git: quest.po contains ProDOS, which has no licence statement - hand it to your
# players privately, never publish it. Each client needs its kit set up once (see the READMEs).
set -e
cd "$(dirname "$0")/.."
[ -n "$1" ] || { echo "usage: tools/make_dist.sh <server address> [port]" >&2; exit 2; }
SERVER=$1
PORT=${2:-6540}
mkdir -p dist
for c in atari c64 apple2 cpc; do
    make -C clients/$c SERVER="$SERVER" PORT="$PORT" > /dev/null
done
cp clients/atari/quest.xex clients/c64/quest.prg clients/c64/quest.d64 clients/apple2/quest.po \
   clients/cpc/QUEST.BIN clients/cpc/quest.dsk dist/
echo "$SERVER:$PORT" > dist/SERVER.txt
ls -l dist
