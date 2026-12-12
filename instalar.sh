#!/usr/bin/env bash
# Liga o Kheiron ao usuário: links em ~/.local/bin e unidades do systemd --user.
# Pode rodar quantas vezes quiser. Arquivo que ele fosse sobrescrever vira *.antes-instalar.
# Quem usava o nome antigo (agenda) continua funcionando: o comando `agenda` vira atalho de `kheiron` e os timers antigos saem.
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

chmod +x "$R/bin/kheiron" "$R/bin/kheiron-google"
ligar "$R/bin/kheiron" "$BIN/kheiron"
ligar "$R/bin/kheiron-google" "$BIN/kheiron-google"
ligar "$R/bin/kheiron" "$BIN/agenda"                # nome antigo
ligar "$R/bin/kheiron-google" "$BIN/agenda-google"  # nome antigo
echo "links: $BIN/kheiron, $BIN/kheiron-google (e os nomes antigos agenda e agenda-google)"

[ "${1:-}" = "--sem-timers" ] && exit 0

for velho in agenda-cobranca agenda-google; do  # unidades do nome antigo
    systemctl --user disable --now "$velho.timer" 2>/dev/null
    rm -f "$UNI/$velho.timer" "$UNI/$velho.service"
done
for u in "$R"/systemd/*; do ligar "$u" "$UNI/$(basename "$u")"; done
systemctl --user daemon-reload
systemctl --user enable --now kheiron-cobranca.timer || echo "! cobrança do Kheiron não ativada"
systemctl --user enable --now kheiron-google.timer || echo "! sincronização com o Google não ativada"
echo "timers ativos. Google Agenda: kheiron-google --entrar ~/Downloads/client_secret_*.json (ver README)"
