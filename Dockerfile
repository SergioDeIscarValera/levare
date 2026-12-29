# syntax=docker/dockerfile:1

# Levare with its sampler and its ffmpeg, and nothing that only builds. The sounds, the synth and the
# takes are in the volume /levare. Nothing here waits for work: a command begins, ends and is gone.

ARG DEBIAN=debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979

FROM ${DEBIAN} AS tools
# How many compilers at once. Each may take 600 MB, and a builder does not say what it has.
ARG HANDS=4
RUN apt-get update -q && apt-get install -qy --no-install-recommends \
    ca-certificates curl g++ git libc6-dev libdav1d-dev libmp3lame-dev make nasm pkg-config \
    xz-utils zlib1g-dev


# It reads whatever people bring, and writes what Levare does. That of Debian comes with 400 MB of
# libraries that nothing here opens.
FROM tools AS ffmpeg
ARG FFMPEG=8.1.4
ARG FFMPEG_SHA=8155bdaf6640bfcec206d543a152832d1737a225eb64edf7d9e4f912f0f04bac
WORKDIR /ffmpeg
RUN curl -sSfL --retry 6 --retry-all-errors "https://ffmpeg.org/releases/ffmpeg-${FFMPEG}.tar.xz" -o /ffmpeg.tar.xz \
    && echo "${FFMPEG_SHA}  /ffmpeg.tar.xz" | sha256sum --check \
    && tar -xJf /ffmpeg.tar.xz --strip-components=1
RUN ./configure --prefix=/made --enable-shared --disable-static --disable-autodetect \
        --disable-debug --disable-doc \
        --disable-ffplay --disable-network --disable-avdevice --disable-hwaccels \
        --enable-zlib --enable-libdav1d --enable-libmp3lame \
        --disable-encoders \
        --enable-encoder=aac,alac,flac,libmp3lame,opus,vorbis,pcm_*,png,rawvideo,wrapped_avframe \
        --disable-muxers \
        --enable-muxer=flac,ipod,matroska,mov,mp3,mp4,null,ogg,opus,pcm_*,image2,rawvideo,tee,wav \
        --disable-filters \
        --enable-filter=aformat,anull,aresample,atrim,concat,crop,ebur128,format,fps,loudnorm,null \
        --enable-filter=pad,scale,trim,volume \
    && make -j "${HANDS}" && make install && strip /made/bin/* /made/lib/*.so \
    && rm -rf /made/include /made/share /made/lib/pkgconfig \
    && install -D COPYING.LGPLv2.1 /made/share/doc/levare/ffmpeg-COPYING.LGPLv2.1


# The same recipe that `levare setup` follows anywhere else.
FROM tools AS python
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
# The Python of uv: a sixth faster here than the one of the image that Docker has for Python.
ENV UV_PROJECT_ENVIRONMENT=/opt/levare UV_PYTHON_INSTALL_DIR=/opt/python UV_LINK_MODE=copy \
    UV_PYTHON=3.15.2 UV_PYTHON_PREFERENCE=only-managed
WORKDIR /source
RUN uv python install -q
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync -q --locked --no-dev --extra synths --no-install-project
COPY src src
COPY src/levare/data/basic-pitch-license.txt src/levare/data/
RUN uv sync -q --locked --no-dev --extra synths --no-editable

FROM python AS sampler
ENV LEVARE_BIN=/made
RUN PYTHON_CPU_COUNT="${HANDS}" /opt/levare/bin/python -u - <<'MAKE'
import shutil
from pathlib import Path
from levare import install, still
install.install_sfizz(print)
still.clock(Path("/made"))
# What it is made of asks to be named wherever the program goes.
for name in install.PARTS:
    install._bring(name, Path("/parts"))
    for said in Path("/parts", name).glob("[LC][IO][CP][EY][NI]*"):
        shutil.copy(said, Path("/made", f"{name}-{said.name}"))
MAKE
RUN strip /made/sfizz_render


# What nothing opens goes out, and what is left is compiled: a container is born each time without
# memory of the last one, and would read the source of Python and of numpy again at every command.
FROM ${DEBIAN} AS root
RUN apt-get update -q \
    && apt-get install -qy --no-install-recommends \
        ca-certificates libasound2t64 libatomic1 libdav1d7 libfreetype6 libmp3lame0 libstdc++6 \
        $(dpkg --print-architecture | sed -n 's/arm64/libfontconfig1/p') # for the synth there
COPY --from=python /opt/python /opt/python
COPY --from=python /opt/levare /opt/levare
COPY --from=ffmpeg /made /usr/local
COPY --from=sampler /made /opt/levare/players
COPY LICENSE THIRD_PARTY.md /usr/share/doc/levare/
RUN set -eu; ldconfig; cd "$(dirname "$(readlink -f /opt/levare/bin/python)")/.."; \
    find bin lib -mindepth 1 -maxdepth 1 ! -name 'python3.*[0-9]' -exec rm -rf {} +; \
    rm -rf include share; cd lib/python3.*; \
    rm -rf config-* ensurepip idlelib pydoc_data test tkinter turtledemo site-packages/*; \
    cd /opt/levare/lib/python3.*/site-packages; \
    rm -rf cmake cmake-* ninja ninja-* numpy/f2py/tests; \
    find . -type d -name tests -prune -exec rm -rf {} +; \
    find . \( -name '*.pyi' -o -name '*.a' -o -name '*.h' -o -name '*.pxd' \) -delete; \
    rm -f /opt/levare/bin/cmake /opt/levare/bin/ctest /opt/levare/bin/cpack /opt/levare/bin/ninja; \
    /opt/levare/bin/python -m compileall -q -j 4 /opt/python /opt/levare/lib; \
    find /usr/share/doc -type f ! -name copyright ! -path '*/levare/*' -delete; \
    rm -rf /usr/share/locale /usr/share/man /usr/share/info \
        /usr/share/perl* /usr/share/zoneinfo /usr/bin/perl* /usr/lib/*/perl* /usr/lib/apt \
        /usr/bin/apt* /usr/lib/*/libapt-* /etc/apt /var/lib/apt /var/cache /var/log; \
    install -d -m 0777 /levare

FROM scratch
COPY --from=root / /
ENV PATH=/opt/levare/bin:/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
    HOME=/levare LEVARE_HOME=/levare LEVARE_BIN=/opt/levare/players
LABEL org.opencontainers.image.source=https://github.com/SergioDeIscarValera/levare \
    org.opencontainers.image.description="Music written in code, played by real instruments" \
    org.opencontainers.image.licenses="MIT AND BSD-2-Clause AND LGPL-2.1-or-later AND GPL-3.0-only"
WORKDIR /work
ENTRYPOINT ["levare"]
