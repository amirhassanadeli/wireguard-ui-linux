#!/usr/bin/env python3
import os
import shutil
from pathlib import Path


source = Path(__file__).resolve().parent
data_dir = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
app_dir = data_dir / "wireguard-gui"
applications_dir = data_dir / "applications"
app_dir.mkdir(parents=True, exist_ok=True)
applications_dir.mkdir(parents=True, exist_ok=True)
for filename in ("app.py", "logo.png"):
    shutil.copy2(source / filename, app_dir / filename)


def desktop_quote(value):
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$").replace("%", "%%") + '"'


desktop = applications_dir / "wireguard-gui.desktop"
desktop.write_text(
    "[Desktop Entry]\n"
    "Type=Application\n"
    "Name=WireGuard GUI\n"
    "Comment=Manage WireGuard tunnels\n"
    f"Exec=python3 {desktop_quote(app_dir / 'app.py')}\n"
    f"Icon={app_dir / 'logo.png'}\n"
    "Terminal=false\n"
    "Categories=Network;\n",
    encoding="utf-8",
)
print(f"Installed WireGuard GUI. Launcher: {desktop}")
