#!/usr/bin/env bash
# Adds PDF InstaSign to the right-click menu for PDFs (current user only).
# 1) An "Open With -> PDF InstaSign" entry (works on GNOME, KDE, XFCE, ...)
# 2) If GNOME Files (Nautilus) is present, a right-click Scripts entry too.
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$DIR/pdf_instasign.py"

mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/pdf-instasign.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=PDF InstaSign
Comment=Sign and date PDF documents
Exec=python3 "$APP" %f
Icon=$DIR/assets/logo.png
MimeType=application/pdf;
Terminal=false
Categories=Office;
EOF
command -v update-desktop-database >/dev/null 2>&1 && \
    update-desktop-database "$HOME/.local/share/applications" || true

if [ -d "$HOME/.local/share/nautilus" ]; then
    mkdir -p "$HOME/.local/share/nautilus/scripts"
    cat > "$HOME/.local/share/nautilus/scripts/Sign with PDF InstaSign" <<EOF
#!/bin/sh
exec python3 "$APP" "\$1"
EOF
    chmod +x "$HOME/.local/share/nautilus/scripts/Sign with PDF InstaSign"
    echo "Nautilus: right-click a PDF -> Scripts -> Sign with PDF InstaSign"
fi

echo "Installed. Right-click a PDF -> Open With -> PDF InstaSign."
echo "Uninstall: rm ~/.local/share/applications/pdf-instasign.desktop \\"
echo "              \"\$HOME/.local/share/nautilus/scripts/Sign with PDF InstaSign\""
