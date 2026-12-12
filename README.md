# WireGuard GUI for Linux

A Python desktop interface to import, create, edit, rename, and connect WireGuard tunnels. Tunnel configuration files and their names are editable while disconnected. The switch controls the selected tunnel.

## Requirements

Install Python 3, Tkinter, `wireguard-tools`, `pkexec`, and a graphical PolicyKit authentication agent. WireGuard support must be available in the system. Some configurations also require `resolvconf` for DNS.

On Debian or Ubuntu:

```bash
sudo apt install python3-tk wireguard-tools policykit-1
```

Run directly with `python3 app.py`, or install for the current user with:

```bash
python3 install.py
```

The installer copies the application and icon into the user's local data directory and adds a launcher to the desktop applications menu. Re-run it after updating the application. No administrator permissions are needed for installation.

Import a `.conf` file or use `+` to create a tunnel. Select a tunnel and use its switch to connect or disconnect. Select **Edit** to change the tunnel name and configuration; if it is active, the application offers to disconnect it first. The system may ask for administrator authentication for each operation. Closing the application does not disconnect active tunnels.

Configurations are stored in `~/.config/wireguard-gui/tunnels`, or under `XDG_CONFIG_HOME`, with restricted permissions. They contain private keys. The displayed status reflects the network interface's existence, not a successful handshake. Interface names must be at most 15 characters. Configurations managed by other programs are not automatically listed.

`wg-quick` can execute configuration hooks such as `PostUp` and `PreDown` with administrator privileges. Only use trusted configurations. Passwordless execution of arbitrary editable configurations would permit unrestricted administrator commands, so this application does not install such a policy.
