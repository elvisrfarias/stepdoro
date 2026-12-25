#!/bin/sh
# Coloca o Stepdoro no menu de aplicativos deste usuário (sem sudo).
# O GNOME só mostra notificações de apps que têm esse atalho.
# Para desfazer: ./instalar.sh --remover
set -e
dir=$(cd "$(dirname "$0")" && pwd)
base=${XDG_DATA_HOME:-$HOME/.local/share}
id=io.github.stepdoro.Stepdoro
desktop=$base/applications/$id.desktop
# Ao mudar o desenho, mude este nome: o GNOME guarda o ícone antigo em memória.
icon_name=$id-vivo
icons=$base/icons/hicolor/scalable/apps
icon=$icons/$icon_name.svg
auto=${XDG_CONFIG_HOME:-$HOME/.config}/autostart/$id.desktop  # ligado em Ajustes
units=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
reminder=$id.lembrete  # ligado em Ajustes
if [ "$1" = "--remover" ]; then
    if [ -f "$units/$reminder.timer" ]; then
        systemctl --user disable --now "$reminder.timer" || true
        rm -f "$units/$reminder.timer" "$units/$reminder.service"
        systemctl --user daemon-reload || true
    fi
    rm -f "$desktop" "$auto" "$icon" "$icons/$id.svg" "$icons/$id-tomate.svg"
    echo "Atalho removido. Seus dados continuam em $base/stepdoro."
    exit
fi
mkdir -p "$(dirname "$desktop")" "$(dirname "$icon")"
cp "$dir/data/$id.svg" "$icon"
rm -f "$icons/$id.svg" "$icons/$id-tomate.svg"  # nomes de versões anteriores
cat > "$desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Stepdoro
Comment=Daily focus goals
Comment[pt_BR]=Metas diárias de foco
Exec=python3 -m stepdoro
Path=$dir
Icon=$icon_name
Categories=Utility;
StartupNotify=true
EOF
if [ -f "$auto" ]; then cp "$desktop" "$auto"; fi  # acompanha a pasta nova
echo "Pronto: procure por Stepdoro no menu de aplicativos."
