#!/usr/bin/env bash
# Liga o Kheiron ao usuário: links em ~/.local/bin, ícone e entrada no menu, a fonte Fraunces (se faltar) e unidades do
# systemd --user.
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

# Fraunces (títulos do tema Caderno), licença OFL, do repositório oficial das Google Fonts. Sem ela os títulos caem na serifada do sistema.
FONTES="$HOME/.local/share/fonts"
FRAUNCES="https://raw.githubusercontent.com/google/fonts/main/ofl/fraunces"
if command -v fc-list >/dev/null && ! fc-list : family | grep -i fraunces >/dev/null; then  # sem -q: com pipefail o -q quebraria o cano
    mkdir -p "$FONTES"
    if curl -fsSL --max-time 60 -o "$FONTES/Fraunces[SOFT,WONK,opsz,wght].ttf.parcial" "$FRAUNCES/Fraunces%5BSOFT,WONK,opsz,wght%5D.ttf" \
        && mv "$FONTES/Fraunces[SOFT,WONK,opsz,wght].ttf.parcial" "$FONTES/Fraunces[SOFT,WONK,opsz,wght].ttf"; then
        curl -fsSL --max-time 30 -o "$FONTES/Fraunces-OFL.txt" "$FRAUNCES/OFL.txt" || true
        fc-cache -f "$FONTES" >/dev/null 2>&1
        echo "fonte: Fraunces instalada em $FONTES"
    else
        rm -f "$FONTES/Fraunces[SOFT,WONK,opsz,wght].ttf.parcial"
        echo "! não consegui baixar a Fraunces; os títulos usam a serifada do sistema (rode de novo com internet)"
    fi
fi

# Títulos dos temas Constelação e Vaso grego (licença OFL), já no repositório.
mkdir -p "$FONTES"
cp "$R/web/fontes/Cinzel-variavel.ttf" "$R/web/fontes/SpaceGrotesk-variavel.ttf" "$FONTES/"
command -v fc-cache >/dev/null && fc-cache -f "$FONTES" >/dev/null 2>&1

# Ícone (o selo de lacre) e a entrada no menu de aplicativos. O Exec aponta para o link instalado acima; StartupWMClass casa
# com o nome do programa (br.local.kheiron), para o painel agrupar a janela com o ícone.
ligar "$R/icones/app/kheiron.svg" "$HOME/.local/share/icons/hicolor/scalable/apps/kheiron.svg"
APLICATIVOS="$HOME/.local/share/applications"
mkdir -p "$APLICATIVOS"
sed "s|^Exec=.*|Exec=$BIN/kheiron|" "$R/icones/app/br.local.kheiron.desktop" > "$APLICATIVOS/br.local.kheiron.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database -q "$APLICATIVOS" 2>/dev/null
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null
echo "menu: $APLICATIVOS/br.local.kheiron.desktop (ícone kheiron)"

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
