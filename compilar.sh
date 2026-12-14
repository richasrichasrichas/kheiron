#!/bin/sh
# Compila o Kheiron em um só executável: dist/kheiron.
set -eu
cd "$(dirname "$0")"
[ -x .venv-compilar/bin/python ] || python3 -m venv --system-site-packages .venv-compilar
.venv-compilar/bin/python -m pip install -q nuitka patchelf
mkdir -p build
cp bin/kheiron build/kheiron.py # o Nuitka quer a extensão
PATH="$PWD/.venv-compilar/bin:$PATH" .venv-compilar/bin/python -m nuitka \
    --mode=onefile --assume-yes-for-downloads \
    --output-dir=build --output-filename=kheiron \
    --include-module=copy --gi-version=Gtk=3.0 --gi-version=Gdk=3.0 \
    --include-data-files=bin/kheiron-roadmaps.json=kheiron-roadmaps.json \
    --include-data-dir=dados=dados --include-data-dir=icones=icones \
    --include-raw-dir=web=web --include-raw-dir=modulos=modulos \
    build/kheiron.py
mkdir -p dist
cp build/kheiron dist/kheiron
echo "pronto: dist/kheiron"
