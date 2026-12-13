#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $(id -u) == 0 ]]; then echo "Run as a desktop user." >&2; exit 1; fi
python_bin=/usr/bin/python3
if [[ ! -x $python_bin ]]; then python_bin=$(command -v python3); fi
check_runtime() { "$python_bin" -c 'from PyQt5 import QtWidgets, QtGui, QtCore'; }
if ! check_runtime 2>/dev/null; then
  if command -v dnf >/dev/null; then
    sudo dnf install python3-qt5 qt5-qtimageformats
  elif command -v apt-get >/dev/null; then
    sudo apt-get install python3-pyqt5 qt5-image-formats-plugins
  elif command -v pacman >/dev/null; then
    sudo pacman -S --needed python-pyqt5 qt5-imageformats
  else
    echo 'Install Python 3, PyQt5 and Qt 5 image format plugins, then rerun this script.' >&2
    exit 1
  fi
fi
check_runtime
base="$HOME/.local"
dir="$base/share/lensnado"
install -d "$dir" "$base/bin" "$base/share/applications"
install -m644 lensnado.py lensnado.png "$dir/"
printf '#!/usr/bin/env bash\nexec %q %q "$@"\n' "$python_bin" "$dir/lensnado.py" > "$base/bin/lensnado"
chmod 755 "$base/bin/lensnado"
cat > "$base/share/applications/lensnado.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=LensNado
Comment=View images, check transparency and save edited copies
Exec="$base/bin/lensnado" %F
Icon=$dir/lensnado.png
Terminal=false
Categories=Graphics;Viewer;
MimeType=image/png;image/jpeg;image/webp;image/bmp;image/tiff;image/gif;
DESKTOP
if command -v update-desktop-database >/dev/null; then
  update-desktop-database "$base/share/applications" || true
fi
echo 'LensNado installed. Launch from the applications menu or ~/.local/bin/lensnado'
