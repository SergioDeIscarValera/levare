#!/usr/bin/env bash
# Builds the studio on a fresh machine: no sudo, everything pinned. Safe to run again.
# Needs git, a C++ compiler, ffmpeg, curl and uv. About 20 GB of disk.
set -euo pipefail

SFIZZ=85a71de0a7a7751d2948815494adb8ab15e492d4
ACE=dea01b490beb0a58dfd6d4b8d37bfb8392236176
SURGE_URL=https://github.com/surge-synthesizer/releases-xt/releases/download/1.3.4/surge-xt-linux-x86_64-1.3.4.tar.gz
SURGE_SHA=fdd578eea384f5ec1b40cd26936b213dc75438a18a787b21227f941d2a680ecd
MODELS_URL=https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF/resolve/$(cut -d' ' -f1 src/levare/data/models.lock | head -1)

HERE=$(cd "$(dirname "$0")" && pwd)
HOME_=${LEVARE_HOME:-$HOME/.local/share/levare}
BUILD=$HOME/.cache/levare/build
cd "$HERE"
uv sync --frozen
export PATH=$HERE/.venv/bin:$PATH
mkdir -p "$HOME_/bin/acestep" "$HOME_/models" "$HOME_/surge" "$BUILD"

source_at() { # repository commit folder
    [ -d "$BUILD/$3" ] || git clone -q --filter=blob:none "$1" "$BUILD/$3"
    git -C "$BUILD/$3" checkout -q "$2"
    git -C "$BUILD/$3" submodule update -q --init --recursive --depth 1
}

if [ ! -x "$HOME_/bin/sfizz_render" ]; then
    source_at https://github.com/sfztools/sfizz.git $SFIZZ sfizz
    cmake -G Ninja -S "$BUILD/sfizz" -B "$BUILD/sfizz/build" -DCMAKE_BUILD_TYPE=Release \
        -DSFIZZ_JACK=OFF -DSFIZZ_SHARED=OFF -DSFIZZ_RENDER=ON -DSFIZZ_UNRANDOMIZE=OFF
    nice ninja -C "$BUILD/sfizz/build" -j6
    cp "$BUILD/sfizz/build/clients/sfizz_render" "$HOME_/bin/"
fi

if [ ! -x "$HOME_/bin/acestep/ace-synth" ]; then
    source_at https://github.com/ServeurpersoCom/acestep.cpp.git $ACE acestep.cpp
    cmake -G Ninja -S "$BUILD/acestep.cpp" -B "$BUILD/acestep.cpp/build" -DCMAKE_BUILD_TYPE=Release
    nice ninja -C "$BUILD/acestep.cpp/build" -j6 ace-lm ace-synth
    cp "$BUILD"/acestep.cpp/build/ace-{lm,synth} "$HOME_/bin/acestep/"
    cp -P "$BUILD"/acestep.cpp/build/libggml*.so* "$HOME_/bin/acestep/"
fi

if [ ! -d "$HOME_/surge/lib/vst3" ]; then
    curl -fL -o "$BUILD/surge.tgz" "$SURGE_URL"
    echo "$SURGE_SHA  $BUILD/surge.tgz" | sha256sum -c
    tar xzf "$BUILD/surge.tgz" -C "$HOME_/surge" --no-same-owner
fi
# Surge looks for its factory data here.
[ -e "$HOME/.local/share/surge-xt" ] || ln -s "$HOME_/surge/share/surge-xt" "$HOME/.local/share/surge-xt"

while read -r _ sum file; do
    [ -f "$HOME_/models/$file" ] && continue
    curl -fL --retry 3 -o "$HOME_/models/$file.part" "$MODELS_URL/$file"
    echo "$sum  $HOME_/models/$file.part" | sha256sum -c
    mv "$HOME_/models/$file.part" "$HOME_/models/$file"
done < src/levare/data/models.lock

levare-sounds core extended

mkdir -p "$HOME/.claude/skills"
[ -e "$HOME/.claude/skills/levare" ] || ln -s "$HERE/skills/levare" "$HOME/.claude/skills/levare"
echo "The studio is ready."
