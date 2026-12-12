#!/usr/bin/env python3
import os
import re
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk


CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "wireguard-gui" / "tunnels"
NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_=+.-]{1,15}$")
BACKGROUND = "#202124"
SURFACE = "#2c2e33"
FOREGROUND = "#eceff4"


def save_config(name, contents):
    if not NAME_PATTERN.fullmatch(name) or name in (".", ".."):
        raise ValueError("Name must contain 1–15 letters, numbers, or _ = + . - .")
    if not re.search(r"^\s*\[Interface\]\s*$", contents, re.IGNORECASE | re.MULTILINE):
        raise ValueError("The configuration must contain an [Interface] section.")
    CONFIG_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(CONFIG_DIR, 0o700)
    path = CONFIG_DIR / (name + ".conf")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        os.fchmod(file.fileno(), 0o600)
        file.write(contents)


class WireGuardApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("WireGuard")
        try:
            self.icon_image = tk.PhotoImage(file=str(Path(__file__).resolve().parent / "logo.png"))
            self.iconphoto(True, self.icon_image)
        except tk.TclError:
            pass
        self.geometry("900x570")
        self.minsize(700, 450)
        self.busy = False
        self.selected_name = None
        self.configure(bg=BACKGROUND)
        self.option_add("*Dialog.background", BACKGROUND)
        self.option_add("*Dialog.msg.foreground", FOREGROUND)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TButton", padding=(12, 8), background="#3a3d43", foreground=FOREGROUND, borderwidth=0)
        style.map("TButton", background=[("active", "#4b4f57"), ("disabled", "#292b2f")],
                  foreground=[("disabled", "#858a93")])
        style.configure("Accent.TButton", padding=(18, 9), background="#1669c1", foreground="white")
        style.map("Accent.TButton", background=[("active", "#11549b"), ("disabled", "#aab6c3")])
        style.configure("TFrame", background=BACKGROUND)
        style.configure("TLabel", background=BACKGROUND, foreground=FOREGROUND, font=("TkDefaultFont", 10))
        style.configure("TEntry", fieldbackground=SURFACE, foreground=FOREGROUND, insertcolor=FOREGROUND)
        style.configure("TSeparator", background="#4a4d53")
        style.configure("Title.TLabel", font=("TkDefaultFont", 19, "bold"))
        style.configure("Header.TLabel", font=("TkDefaultFont", 15, "bold"))
        style.configure("Status.TLabel", foreground="#aeb6c2")
        self.build_ui()
        self.refresh_list()
        self.refresh_status()

    def build_ui(self):
        root = ttk.Frame(self, padding=20)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="WireGuard", style="Title.TLabel").pack(anchor="w", pady=(0, 16))
        body = ttk.Frame(root)
        body.pack(fill="both", expand=True)
        sidebar = ttk.Frame(body, width=260)
        sidebar.pack(side="left", fill="y", padx=(0, 20))
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="Tunnels", style="Header.TLabel").pack(anchor="w", pady=(0, 8))
        self.tunnels = tk.Listbox(sidebar, font=("TkDefaultFont", 11), relief="flat", borderwidth=0,
                                  background=SURFACE, foreground=FOREGROUND, selectforeground="white",
                                  selectbackground="#1669c1", activestyle="none", exportselection=False)
        self.tunnels.pack(fill="both", expand=True)
        self.tunnels.bind("<<ListboxSelect>>", self.selection_changed)
        actions = ttk.Frame(sidebar)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(actions, text="Import file", command=self.import_config).pack(side="left", fill="x", expand=True)
        ttk.Button(actions, text="+", width=3, command=self.create_config).pack(side="left", padx=(6, 0))
        details = ttk.Frame(body, padding=20)
        details.pack(side="left", fill="both", expand=True)
        self.name_label = ttk.Label(details, text="Select a tunnel", style="Header.TLabel")
        self.name_label.pack(anchor="w")
        self.status_label = ttk.Label(details, text="", style="Status.TLabel")
        self.status_label.pack(anchor="w", pady=(6, 16))
        self.toggle_button = tk.Canvas(details, width=52, height=28, highlightthickness=0, bg=BACKGROUND, cursor="hand2")
        self.toggle_button.pack(anchor="w")
        self.toggle_button.bind("<Button-1>", lambda event: self.toggle())
        self.toggle_button.bind("<space>", lambda event: self.toggle())
        self.toggle_button.configure(takefocus=True)
        ttk.Separator(details).pack(fill="x", pady=20)
        buttons = ttk.Frame(details)
        buttons.pack(side="bottom", fill="x", pady=(12, 0))
        self.edit_button = ttk.Button(buttons, text="Edit", command=self.edit_config)
        self.edit_button.pack(side="left")
        self.delete_button = ttk.Button(buttons, text="Delete", command=self.delete_config)
        self.delete_button.pack(side="left", padx=8)
        self.details = tk.Text(details, wrap="word", relief="flat", background=SURFACE, foreground=FOREGROUND,
                               selectbackground="#49688c", padx=12, pady=12,
                               font=("TkFixedFont", 10), state="disabled")
        self.details.pack(fill="both", expand=True)
        self.footer = ttk.Label(root, text="", style="Status.TLabel")
        self.footer.pack(anchor="w", pady=(10, 0))

    def selected(self):
        selection = self.tunnels.curselection()
        return self.tunnels.get(selection[0]) if selection else None

    def active(self, name):
        return bool(name and (Path("/sys/class/net") / name).exists())

    def refresh_list(self, select=None):
        select = select or self.selected()
        self.tunnels.delete(0, "end")
        if CONFIG_DIR.exists():
            for path in sorted(CONFIG_DIR.glob("*.conf")):
                if NAME_PATTERN.fullmatch(path.stem):
                    self.tunnels.insert("end", path.stem)
        names = self.tunnels.get(0, "end")
        if select in names:
            self.tunnels.selection_set(names.index(select))
        elif names:
            self.tunnels.selection_set(0)
        self.selection_changed()

    def selection_changed(self, event=None):
        name = self.selected()
        self.selected_name = name
        self.name_label.config(text=name or "Select a tunnel")
        self.details.config(state="normal")
        self.details.delete("1.0", "end")
        if name:
            try:
                content = (CONFIG_DIR / (name + ".conf")).read_text(encoding="utf-8")
                content = re.sub(r"(?im)^(\s*(?:PrivateKey|PresharedKey)\s*=).*$", r"\1 ••••••••", content)
                self.details.insert("1.0", content)
            except (OSError, UnicodeError) as error:
                self.details.insert("1.0", str(error))
        self.details.config(state="disabled")
        self.update_controls()

    def update_controls(self):
        name = self.selected()
        active = self.active(name)
        self.status_label.config(text=("● Active" if active else "○ Inactive") if name else "")
        enabled = bool(name and not self.busy)
        self.toggle_button.delete("all")
        color = ("#d74412" if active else "#8b9299") if enabled else "#c4c8cc"
        self.toggle_button.create_oval(2, 2, 26, 26, fill=color, outline=color)
        self.toggle_button.create_oval(26, 2, 50, 26, fill=color, outline=color)
        self.toggle_button.create_rectangle(14, 2, 38, 26, fill=color, outline=color)
        left = 27 if active else 3
        self.toggle_button.create_oval(left, 4, left + 20, 24, fill="white", outline="white")
        self.edit_button.config(state="normal" if name and not self.busy else "disabled")
        self.delete_button.config(state="normal" if name and not active and not self.busy else "disabled")

    def refresh_status(self):
        self.update_controls()
        self.after(3000, self.refresh_status)

    def import_config(self):
        path = filedialog.askopenfilename(title="Select a WireGuard configuration", filetypes=[("WireGuard", "*.conf"), ("All files", "*")])
        if not path:
            return
        name = simpledialog.askstring("Tunnel name", "Interface name (up to 15 characters):", initialvalue=Path(path).stem, parent=self)
        if name is None:
            return
        try:
            if (CONFIG_DIR / (name + ".conf")).exists():
                raise ValueError("A tunnel with this name already exists.")
            save_config(name, Path(path).read_text(encoding="utf-8"))
            self.refresh_list(name)
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror("Error", str(error), parent=self)

    def create_config(self):
        name = simpledialog.askstring("New tunnel", "Interface name (up to 15 characters):", parent=self)
        if name is None:
            return
        if not NAME_PATTERN.fullmatch(name) or name in (".", ".."):
            messagebox.showerror("Error", "Invalid interface name.", parent=self)
        elif (CONFIG_DIR / (name + ".conf")).exists():
            messagebox.showerror("Error", "A tunnel with this name already exists.", parent=self)
        else:
            self.open_editor(name, "[Interface]\nPrivateKey = \nAddress = \n\n[Peer]\nPublicKey = \nAllowedIPs = 0.0.0.0/0, ::/0\nEndpoint = \n")

    def edit_config(self):
        name = self.selected()
        if not name or self.busy:
            return
        if self.active(name):
            if messagebox.askyesno("Disconnect tunnel", "Disconnect this tunnel before editing it?", parent=self):
                self.toggle(after_success=lambda: self.open_config_editor(name))
            return
        self.open_config_editor(name)

    def open_config_editor(self, name):
        try:
            self.open_editor(name, (CONFIG_DIR / (name + ".conf")).read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as error:
            messagebox.showerror("Error", str(error), parent=self)

    def open_editor(self, name, content):
        window = tk.Toplevel(self)
        window.title("Edit " + name)
        window.geometry("650x500")
        window.configure(bg=BACKGROUND)
        name_frame = ttk.Frame(window, padding=(12, 12, 12, 0))
        name_frame.pack(fill="x")
        ttk.Label(name_frame, text="Name:").pack(side="left", padx=(0, 8))
        name_entry = ttk.Entry(name_frame)
        name_entry.insert(0, name)
        name_entry.pack(side="left", fill="x", expand=True)
        editor = tk.Text(window, wrap="none", font=("TkFixedFont", 11), undo=True,
                         background=SURFACE, foreground=FOREGROUND, insertbackground=FOREGROUND,
                         selectbackground="#49688c", relief="flat")
        editor.insert("1.0", content)
        def save():
            if self.active(name):
                messagebox.showerror("Error", "Disconnect the tunnel first.", parent=window)
                return
            new_name = name_entry.get().strip()
            try:
                if not NAME_PATTERN.fullmatch(new_name) or new_name in (".", ".."):
                    raise ValueError("Invalid interface name.")
                if new_name != name and (CONFIG_DIR / (new_name + ".conf")).exists():
                    raise ValueError("A tunnel with this name already exists.")
                if self.active(new_name):
                    raise ValueError("An interface with this name is already active.")
                save_config(new_name, editor.get("1.0", "end-1c"))
                if new_name != name and (CONFIG_DIR / (name + ".conf")).exists():
                    (CONFIG_DIR / (name + ".conf")).unlink()
            except (OSError, ValueError) as error:
                messagebox.showerror("Error", str(error), parent=window)
                return
            window.destroy()
            self.refresh_list(new_name)
        ttk.Button(window, text="Save", command=save).pack(side="bottom", pady=(0, 12))
        editor.pack(fill="both", expand=True, padx=12, pady=12)

    def delete_config(self):
        name = self.selected()
        if name and not self.active(name) and messagebox.askyesno("Delete tunnel", f"Delete tunnel {name}?", parent=self):
            try:
                (CONFIG_DIR / (name + ".conf")).unlink()
                self.refresh_list()
            except OSError as error:
                messagebox.showerror("Error", str(error), parent=self)

    def toggle(self, after_success=None):
        name = self.selected()
        if not name or self.busy:
            return
        for command in ("pkexec", "wg-quick"):
            if not shutil.which(command):
                messagebox.showerror("Missing tool", f"{command} is not installed.", parent=self)
                return
        action = "down" if self.active(name) else "up"
        if action == "up" and not messagebox.askyesno("Connect", "Only use trusted configurations. Commands in the configuration run as administrator. Continue?", parent=self):
            return
        self.busy = True
        self.update_controls()
        self.footer.config(text="Working; administrator authentication may be required…")
        def run():
            try:
                content = (CONFIG_DIR / (name + ".conf")).read_text(encoding="utf-8")
                script = '''umask 077
mkdir -p -m 700 /etc/wireguard || exit 1
directory=$(mktemp -d /etc/wireguard/.wireguard-gui-XXXXXXXX) || exit 1
config="$directory/$3.conf"
trap 'rm -f -- "$config" "$config.tmp"; rmdir -- "$directory"' EXIT
cat > "$config" || exit 1
"$1" "$2" "$config"
result=$?
if [ "$result" -eq 0 ] && [ "$2" = down ]; then cat -- "$config" || exit 1; fi
exit "$result"'''
                result = subprocess.run(["pkexec", "/bin/bash", "-c", script, "wireguard-gui",
                                         shutil.which("wg-quick"), action, name], input=content,
                                        capture_output=True, text=True, errors="replace")
                error = (result.stderr or "Operation failed.").strip() if result.returncode else None
                if not error and action == "down":
                    save_config(name, result.stdout)
            except OSError as exception:
                error = str(exception)
            except ValueError as exception:
                error = str(exception)
            self.after(0, lambda: self.operation_finished(error, after_success))
        threading.Thread(target=run, daemon=True).start()

    def operation_finished(self, error, after_success=None):
        self.busy = False
        self.footer.config(text="")
        self.update_controls()
        if error:
            messagebox.showerror("WireGuard error", error, parent=self)
        elif after_success:
            after_success()


if __name__ == "__main__":
    WireGuardApp().mainloop()
