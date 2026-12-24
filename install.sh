#!/bin/bash
# Als normaler Benutzer ausführen: ./install.sh   (NICHT mit sudo —
# fm ist ein Benutzer-Tool, kein System-Daemon)
set -e
[ "$(id -u)" != 0 ] || { echo "Bitte NICHT als root ausführen." >&2; exit 1; }

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$REPO_DIR"

command -v python3 >/dev/null || { echo "python3 wird benötigt." >&2; exit 1; }
command -v git >/dev/null || echo "Hinweis: git fehlt — automatisches Update funktioniert dann nicht (sudo pacman -S git)" >&2

if [ ! -x venv/bin/python3 ]; then
    echo "Lege venv an …"
    python3 -m venv venv
fi
echo "Installiere/aktualisiere Abhängigkeiten …"
venv/bin/pip install -q -r requirements.txt

chmod +x "$REPO_DIR/fm" "$REPO_DIR/fm-update"

mkdir -p "$HOME/.local/bin"
ln -sf "$REPO_DIR/fm" "$HOME/.local/bin/fm"

mkdir -p "$HOME/.local/share/applications"
ICON=system-file-manager
[ -e /usr/share/icons/hicolor/48x48/apps/visualdeath-dateien.png ] && ICON=visualdeath-dateien
cat > "$HOME/.local/share/applications/fm.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Visual Death Dateien
GenericName=Dateimanager
Comment=Dateimanager im Dolphin-Look mit geteilter Ansicht, Terminal, Archiven und Projekt-Generator
Exec=$REPO_DIR/fm %f
Icon=$ICON
Terminal=false
Categories=System;FileTools;FileManager;
MimeType=inode/directory;
EOF

# Als Standard-Dateimanager einrichten (ersetzt z.B. Dolphin/Nautilus beim
# Öffnen von Ordnern) — nur interaktiv fragen, nicht bei automatisierten
# Läufen (kein Terminal an stdin) ungefragt umstellen.
if command -v xdg-mime >/dev/null && [ -t 0 ]; then
    CURRENT_DEFAULT=$(xdg-mime query default inode/directory 2>/dev/null || true)
    if [ "$CURRENT_DEFAULT" != "fm.desktop" ]; then
        read -r -p "fm als Standard-Dateimanager einrichten (ersetzt aktuell: ${CURRENT_DEFAULT:-keinen})? [j/N] " ANSWER
        case "$ANSWER" in
            [jJ]*)
                mkdir -p "$HOME/.config/fm"
                [ -n "$CURRENT_DEFAULT" ] && echo "$CURRENT_DEFAULT" > "$HOME/.config/fm/previous-default-filemanager"
                xdg-mime default fm.desktop inode/directory
                echo "fm ist jetzt Standard-Dateimanager (rückgängig: uninstall.sh oder xdg-mime default ${CURRENT_DEFAULT:-<altes .desktop>} inode/directory)."
                ;;
            *)
                echo "Standard-Dateimanager unverändert."
                ;;
        esac
    fi
fi

if command -v git >/dev/null; then
    mkdir -p "$HOME/.config/systemd/user"
    cat > "$HOME/.config/systemd/user/fm-update.service" <<EOF
[Unit]
Description=fm — Update auf neuesten Release

[Service]
Type=oneshot
ExecStart=$REPO_DIR/fm-update
EOF

    cat > "$HOME/.config/systemd/user/fm-update.timer" <<EOF
[Unit]
Description=Zeitplan für fm-Release-Update

[Timer]
OnCalendar=daily
Persistent=true

[Install]
WantedBy=timers.target
EOF

    systemctl --user daemon-reload
    systemctl --user enable --now fm-update.timer
    echo "Auto-Update-Timer aktiv (täglich: neuester Release, Git-Tag vX.Y.Z, in $REPO_DIR)."
fi

echo "Fertig."
echo "  Start:          fm   (oder aus dem Anwendungsmenü)"
echo "  Update jetzt:   systemctl --user start fm-update.service"
echo "  Update-Log:     journalctl --user -u fm-update"
