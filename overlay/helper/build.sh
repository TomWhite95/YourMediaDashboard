#!/bin/bash
# Builds the borderless helper into overlay/src/helper. Needs MinGW-w64 for 32 and 64 bit (Debian/Ubuntu: gcc-mingw-w64).
# The same compiler gives the same files, byte for byte, so anyone can check the ones that are shipped.
set -e; cd "$(dirname "$0")"; out=../src/helper; mkdir -p $out; t=$(mktemp -d)
F="-O2 -s -shared -std=gnu11 -Wall -Wno-incompatible-pointer-types -Wno-misleading-indentation -static-libgcc -Wl,--kill-at -Wl,--no-insert-timestamp"
make() { $1-w64-mingw32-windres helper.rc "$t/$2.o"; $1-w64-mingw32-gcc $F $3 -o "$out/$2.dll" helper.c "$t/$2.o" -luser32 -lgdi32; }
make i686 d3d9-32; make i686 d3d8-32 -DYDX8; make x86_64 d3d9-64
(cd $out && sha256sum *.dll)
