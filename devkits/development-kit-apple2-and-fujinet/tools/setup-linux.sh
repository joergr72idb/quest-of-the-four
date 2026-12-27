#!/bin/sh
# Builds the toolchain into opt/ (sources in src/). Linux (Debian/Ubuntu with apt, Ubuntu 26.04 x86_64 tested; macOS: setup-macos.sh).
#   tools/setup-linux.sh               build everything that is missing
#   tools/setup-linux.sh fngo ...      (re)build only the named parts: cc65 fujinet-lib cadius prodos fngo
set -e
# not as root (or with sudo): everything made here would belong to root, and every later run as
# your own user fails with "Permission denied". RETRO_ALLOW_ROOT=1: a container with only root.
if [ "$(id -u)" = 0 ] && [ "${RETRO_ALLOW_ROOT:-}" != 1 ]; then
    echo "Please run this as your normal user, not as root or with sudo: files made as root block" >&2
    echo "every later run. Only the sudo lines this script prints (packages) need sudo." >&2
    echo "(A container that only has root: RETRO_ALLOW_ROOT=1.)" >&2
    exit 1
fi

K="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$K/src"; OPT="$K/opt"; LOG="$K/build/logs"
JOBS="$(nproc)"

# pinned versions (as tested 2026-11-14)
CC65_REF=eebf54af5             # cc65 has no recent releases: V2.19-3959 from git (2026-11-08), the same in all cc65 kits
FNLIB_TAG=v5.1.1
CADIUS_TAG=1.4.5
FNGO_TAG=v0.10.0                # FujiNet Go Apple II (AppleWin core + FujiNet built in)
PRODOS_URL=https://raw.githubusercontent.com/ProDOS-8/ProDOS8-Releases/HEAD/ProDOS_2_4_3.po

mkdir -p "$SRC" "$OPT" "$LOG"

# Windows: WSL2 (not tested yet) - only hints, nothing is changed
if grep -qi microsoft /proc/version 2>/dev/null; then
    echo "==> WSL detected (Windows) - not tested yet, please report problems (see README, Windows)"
    case "$K" in /mnt/*)
        echo "    The kit is on a Windows drive ($K): that is slow and breaks file permissions."
        echo "    Clone it into the Linux home (~/) instead. (WSL_MNT_OK=1 to try anyway)"
        [ -n "${WSL_MNT_OK:-}" ] || exit 1 ;;
    esac
    [ -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ] || \
        echo "    No WSLg display: emulator windows will not open (wsl --update; make shot works without)."
    echo "    Connections from other machines into WSL need networkingMode=mirrored (see README)."
fi
# check the Debian/Ubuntu packages (no sudo from here - print the apt line and stop)
apt_need() {
    missing=""
    for p in "$@"; do
        dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q 'ok installed' || missing="$missing $p"
    done
    [ -z "$missing" ] || { echo "missing packages:$missing"; echo "  sudo apt install$missing"; exit 1; }
}
step() { echo "==> $1 (log: build/logs/$2.log)"; }

clone() {  # clone <github repo> <dir> <ref>
    [ -d "$SRC/$2" ] || git clone -q "https://github.com/$1.git" "$SRC/$2"
    git -C "$SRC/$2" fetch -q --tags --force
    git -C "$SRC/$2" checkout -q "$3"
    [ "$3" != master ] || git -C "$SRC/$2" pull -q
}

prereqs() {
    apt_need build-essential git cmake ninja-build python3 libsdl3-dev libboost-dev zlib1g-dev libgtk-4-dev libadwaita-1-dev libssl-dev unzip curl
}

build_cc65() {
    step cc65 cc65
    clone cc65/cc65 cc65 "$CC65_REF"
    ( cd "$SRC/cc65" && make -j"$JOBS" && make install PREFIX="$OPT/cc65" ) >"$LOG/cc65.log" 2>&1
    "$OPT/cc65/bin/cl65" --version
}

build_fujinet_lib() {
    step fujinet-lib fujinet-lib
    rm -rf "$OPT/fujinet-lib" && mkdir -p "$OPT/fujinet-lib"
    ( cd "$OPT/fujinet-lib" && curl -fsSLO "https://github.com/FujiNetWIFI/fujinet-lib/releases/download/$FNLIB_TAG/fujinet-lib-apple2-${FNLIB_TAG#v}.zip" \
        && unzip -oq fujinet-lib-apple2-*.zip ) >"$LOG/fujinet-lib.log" 2>&1
    ls "$OPT"/fujinet-lib/fujinet-apple2-*.lib
}

build_cadius() {
    step cadius cadius
    clone mach-kernel/cadius cadius "$CADIUS_TAG"
    ( cd "$SRC/cadius" && make ) >"$LOG/cadius.log" 2>&1
    mkdir -p "$OPT/cadius" && cp -L "$SRC/cadius/cadius" "$OPT/cadius/"
}

# ProDOS 2.4.3 for boot disks: the PRODOS file and the boot blocks (no licence stated - keep it out of git)
get_prodos() {
    step ProDOS prodos
    rm -rf "$OPT/prodos" && mkdir -p "$OPT/prodos/x"
    ( cd "$OPT/prodos" && curl -s -f -L -o ProDOS_2_4_3.po "$PRODOS_URL" \
        && head -c 1024 ProDOS_2_4_3.po > bootblocks.bin \
        && cd x && "$OPT/cadius/cadius" EXTRACTFILE ../ProDOS_2_4_3.po /PRODOS.2.4.3/PRODOS . --quiet ) \
        >"$LOG/prodos.log" 2>&1
    # cadius adds the type to the name and mirrors absolute paths: take the file, drop the rest
    mv "$(find "$OPT/prodos/x" -type f -name 'PRODOS#*' | head -1)" "$OPT/prodos/PRODOS"
    rm -rf "$OPT/prodos/x"
    touch "$OPT/prodos/PRODOS"          # cadius sets a 1924 date, which confuses make
    ls -l "$OPT/prodos/PRODOS"
}

build_fngo() {
    step "FujiNet Go Apple II" fngo
    [ -d "$SRC/fujinet-go-apple2-desktop" ] || \
        git clone -q https://github.com/FujiNetWIFI/fujinet-go-apple2-desktop.git "$SRC/fujinet-go-apple2-desktop"
    git -C "$SRC/fujinet-go-apple2-desktop" fetch -q --tags --force
    git -C "$SRC/fujinet-go-apple2-desktop" checkout -q "$FNGO_TAG"
    ( cd "$SRC/fujinet-go-apple2-desktop" && cmake -B "$K/build/fngo" -G Ninja -DFRONTEND=gnome \
        -DCMAKE_BUILD_TYPE=Release && cmake --build "$K/build/fngo" ) >"$LOG/fngo.log" 2>&1
    rm -rf "$OPT/fngo" && mkdir -p "$OPT/fngo"
    cp "$K/build/fngo/frontends/gnome/fujinet-go-apple2-gnome" "$OPT/fngo/"
    ls "$OPT/fngo/fujinet-go-apple2-gnome"
}

if [ $# -eq 0 ]; then
    prereqs
    [ -x "$OPT/cc65/bin/cl65" ]                              || build_cc65
    ls "$OPT"/fujinet-lib/fujinet-apple2-*.lib >/dev/null 2>&1 || build_fujinet_lib
    [ -x "$OPT/cadius/cadius" ]                              || build_cadius
    [ -f "$OPT/prodos/PRODOS" ]                              || get_prodos
    [ -x "$OPT/fngo/fujinet-go-apple2-gnome" ]               || build_fngo
else
    for part in "$@"; do
        case "$part" in
            cc65) build_cc65 ;; fujinet-lib) build_fujinet_lib ;; cadius) build_cadius ;;
            prodos) get_prodos ;; fngo) build_fngo ;;
            *) echo "unknown part: $part"; exit 1 ;;
        esac
    done
fi
echo "Toolchain ready in opt/"
