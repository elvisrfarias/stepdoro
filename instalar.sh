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
icon_name=$id-tomate
icons=$base/icons/hicolor/scalable/apps
icon=$icons/$icon_name.svg
if [ "$1" = "--remover" ]; then
    rm -f "$desktop" "$icon" "$icons/$id.svg"
    echo "Atalho removido. Suas tarefas continuam em $base/stepdoro."
    exit
fi
mkdir -p "$(dirname "$desktop")" "$(dirname "$icon")"
cp "$dir/data/$id.svg" "$icon"
rm -f "$icons/$id.svg"  # nome usado até a versão roxa
cat > "$desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Stepdoro
Comment=Foco em passos pequenos
Exec=python3 -m stepdoro
Path=$dir
Icon=$icon_name
Categories=Utility;
StartupNotify=true
EOF
echo "Pronto: procure por Stepdoro no menu de aplicativos."
