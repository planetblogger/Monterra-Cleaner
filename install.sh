#!/usr/bin/env bash
# Monterra Cleaner – installer (no root rights needed)
#   bash install.sh             graphical installer (falls back to the terminal)
#   bash install.sh --text      install in the terminal
#   bash install.sh --remove    remove, nothing stays behind
#   options: --lang=de|en|es
#   installing needs the Wayland session, removing works in every session
set -u

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/monterra-cleaner"
OWN="$HOME/.local/share/monterra-cleaner-log"
BIN="$HOME/.local/bin/monterra-cleaner"
DESKTOP="$HOME/.local/share/applications/monterra-cleaner.desktop"
ICON="$HOME/.local/share/icons/hicolor/scalable/apps/monterra-cleaner.svg"
MODE=install; TEXT=0; L="${LANG:-en}"

for a in "$@"; do
  case "$a" in
    --remove|--uninstall) MODE=remove ;;
    --text|--yes|-y) TEXT=1 ;;
    --lang=*) L="${a#*=}" ;;
    --help|-h) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "unknown option: $a"; exit 2 ;;
  esac
done

case "${L:0:2}" in
de)
  T_ROOT="Bitte ohne sudo starten – Monterra Cleaner wird nur für dein Benutzerkonto installiert."
  T_WAYLAND="Monterra Cleaner braucht die Wayland-Sitzung. Wähle auf dem Anmeldebildschirm „Cinnamon (Wayland)“."
  T_MISSING="Es fehlen Pakete. Bitte zuerst ausführen:"
  T_DONE="Fertig. Monterra Cleaner steht im Menü unter Systemverwaltung."
  T_REMOVED="Monterra Cleaner wurde vollständig entfernt."
  T_FAIL="Die Installation ist fehlgeschlagen." ;;
es)
  T_ROOT="Inícialo sin sudo: Monterra Cleaner se instala solo para tu usuario."
  T_WAYLAND="Monterra Cleaner necesita la sesión de Wayland. Elige «Cinnamon (Wayland)» en la pantalla de acceso."
  T_MISSING="Faltan paquetes. Ejecuta primero:"
  T_DONE="Listo. Monterra Cleaner está en el menú, en Administración."
  T_REMOVED="Monterra Cleaner se ha eliminado por completo."
  T_FAIL="La instalación ha fallado." ;;
*)
  T_ROOT="Please start without sudo – Monterra Cleaner is installed for your user account only."
  T_WAYLAND="Monterra Cleaner needs the Wayland session. Choose “Cinnamon (Wayland)” on the login screen."
  T_MISSING="Packages are missing. Please run first:"
  T_DONE="Done. You will find Monterra Cleaner in the menu under Administration."
  T_REMOVED="Monterra Cleaner has been removed completely."
  T_FAIL="The installation failed." ;;
esac

if [ "$(id -u)" -eq 0 ]; then echo "$T_ROOT"; exit 1; fi

refresh() {
  update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1
  gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1
}

if [ "$MODE" = remove ]; then
  rm -rf "$APP_DIR" "$APP_DIR.new" "$OWN"
  rm -f "$BIN" "$DESKTOP" "$ICON"
  refresh
  echo "✓ $T_REMOVED"
  exit 0
fi

if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${MONTERRA_SKIP_CHECK:-}" ]; then echo "$T_WAYLAND"; exit 1; fi

if ! /usr/bin/python3 -c "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk; gi.require_foreign('cairo')" >/dev/null 2>&1; then
  echo "$T_MISSING"
  echo "  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 librsvg2-common"
  exit 1
fi

if [ "$TEXT" = 0 ] && [ -n "${WAYLAND_DISPLAY:-}" ]; then
  exec /usr/bin/python3 "$SRC/installer.py"
fi

# build the new version next to the old one, then swap – a running program is not disturbed
NEW="$APP_DIR.new"
rm -rf "$NEW"
if ! { mkdir -p "$NEW" "$(dirname "$BIN")" "$(dirname "$DESKTOP")" "$(dirname "$ICON")" &&
       cp -r "$SRC/monterra_cleaner" "$SRC/icons" "$SRC/assets" "$SRC/monterra-cleaner.py" "$SRC/installer.py" \
             "$SRC/install.sh" "$SRC/LICENSE" "$NEW/"; }; then
  echo "✗ $T_FAIL"; rm -rf "$NEW"; exit 1
fi
rm -rf "$NEW/monterra_cleaner/__pycache__"
if [ "$SRC" != "$APP_DIR" ]; then
  rm -rf "$APP_DIR"
  mv "$NEW" "$APP_DIR" || { echo "✗ $T_FAIL"; exit 1; }
else
  rm -rf "$NEW"
fi
cp "$APP_DIR/icons/monterra-cleaner.svg" "$ICON"
cat > "$BIN" <<EOF
#!/bin/sh
exec /usr/bin/python3 "$APP_DIR/monterra-cleaner.py" "\$@"
EOF
chmod +x "$BIN"
cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Monterra Cleaner
GenericName=System Cleaner
GenericName[de]=Systemreinigung
GenericName[es]=Limpieza del sistema
Comment=Remove leftovers of programs without risk
Comment[de]=Rückstände von Programmen gefahrlos entfernen
Comment[es]=Elimina restos de programas sin riesgo
Exec="$BIN"
TryExec=$BIN
Icon=monterra-cleaner
Terminal=false
StartupNotify=true
StartupWMClass=monterra-cleaner
Categories=GTK;System;Settings;
Keywords=clean;cache;leftovers;trash;Bereinigen;Aufräumen;Reste;limpiar;restos;
EOF
refresh
echo "✓ $T_DONE"
exit 0
