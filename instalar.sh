#!/usr/bin/env bash
# Liga a agenda ao usuário: links em ~/.local/bin e unidades do systemd --user.
# Pode rodar quantas vezes quiser. Arquivo que ele fosse sobrescrever vira *.antes-instalar.
#
#   ./instalar.sh              links e timers
#   ./instalar.sh --sem-timers só os links
set -uo pipefail
R="$(cd "$(dirname "$(realpath "${BASH_SOURCE[0]}")")" && pwd)"
BIN="$HOME/.local/bin"
UNI="$HOME/.config/systemd/user"

ligar() {  # ligar <origem> <destino>
    mkdir -p "$(dirname "$2")"
    [ -e "$2" ] && [ ! -L "$2" ] && mv "$2" "$2.antes-instalar"
    ln -sfn "$1" "$2"
}

chmod +x "$R/bin/agenda" "$R/bin/agenda-google"
ligar "$R/bin/agenda" "$BIN/agenda"
ligar "$R/bin/agenda-google" "$BIN/agenda-google"
echo "links: $BIN/agenda, $BIN/agenda-google"

[ "${1:-}" = "--sem-timers" ] && exit 0

for u in "$R"/systemd/*; do ligar "$u" "$UNI/$(basename "$u")"; done
systemctl --user daemon-reload
systemctl --user enable --now agenda-cobranca.timer || echo "! cobrança da agenda não ativada"
systemctl --user enable --now agenda-google.timer || echo "! sincronização com o Google não ativada"
echo "timers ativos. Google Agenda: agenda-google --entrar ~/Downloads/client_secret_*.json (ver README)"
