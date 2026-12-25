#!/usr/bin/python3
"""WowType 首次安装：只给还没有用过 WowType 的用户设置默认输入法和主题。"""

import os
import pwd
import re
import shutil
import stat
import subprocess
import sys
import time


def user_name():
    try:
        return pwd.getpwuid(os.getuid()).pw_name
    except Exception:
        return os.environ.get("USER", "")


def home_dir():
    return os.environ.get("HOME") or os.path.expanduser("~")


def xdg_dir(name, fallback):
    value = os.environ.get(name)
    if value:
        return value
    return os.path.join(home_dir(), fallback)


def config_paths():
    config_home = xdg_dir("XDG_CONFIG_HOME", ".config")
    data_home = xdg_dir("XDG_DATA_HOME", ".local/share")
    fcitx = os.path.join(config_home, "fcitx5")
    return {
        "data": os.path.join(data_home, "wowtype"),
        "profile": os.path.join(fcitx, "profile"),
        "classicui": os.path.join(fcitx, "conf", "classicui.conf"),
        "wowtype_conf": os.path.join(fcitx, "conf", "wowtype.conf"),
    }


def backup(path):
    if not os.path.exists(path):
        return
    try:
        shutil.copy2(path, path + ".bak-wowtype")
    except OSError:
        pass


def write_text(path, text):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    mode = None
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except OSError:
        pass
    tmp = path + ".tmp-wowtype"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    if mode is not None:
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass
    os.replace(tmp, path)


def default_layout():
    try:
        out = subprocess.run(
            ["localectl", "status"],
            capture_output=True, text=True, timeout=5,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    layout = ""
    variant = ""
    for line in out.splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key = key.strip()
        value = value.strip().split(",")[0].strip()
        if key == "X11 Layout":
            layout = value
        elif key == "X11 Variant":
            variant = value
    layout = layout or "us"
    return f"{layout}-{variant}" if variant else layout


def parse_sections(text):
    preamble = []
    sections = []
    current = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            current = s[1:-1]
            sections.append((current, []))
        elif current is None:
            preamble.append(line)
        else:
            sections[-1][1].append(line)
    return preamble, sections


def values_of(lines):
    out = {}
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#") or s.startswith(";") or "=" not in s:
            continue
        key, _, value = s.partition("=")
        out[key.strip()] = value.strip()
    return out


def render_sections(preamble, sections):
    parts = []
    if any(line.strip() for line in preamble):
        parts.extend(preamble)
        parts.append("")
    for name, lines in sections:
        parts.append(f"[{name}]")
        body = list(lines)
        while body and not body[-1].strip():
            body.pop()
        parts.extend(body)
        parts.append("")
    return "\n".join(parts).rstrip("\n") + "\n"


def add_profile_wowtype(path):
    if not os.path.exists(path):
        layout = default_layout()
        keyboard = f"keyboard-{layout}"
        text = (
            "[Groups/0]\n"
            "Name=Default\n"
            f"Default Layout={layout}\n"
            f"DefaultIM={keyboard}\n\n"
            "[Groups/0/Items/0]\n"
            "Name=wowtype\n"
            "Layout=\n\n"
            "[Groups/0/Items/1]\n"
            f"Name={keyboard}\n"
            "Layout=\n\n"
            "[GroupOrder]\n"
            "0=Default\n"
        )
        write_text(path, text)
        return True
    with open(path, encoding="utf-8") as f:
        original = f.read()
    preamble, sections = parse_sections(original)
    order = None
    for name, lines in sections:
        if name == "GroupOrder":
            order = values_of(lines).get("0")
            break
    target = None
    target_index = None
    if order:
        for name, lines in sections:
            m = re.fullmatch(r"Groups/(\d+)", name)
            if m and values_of(lines).get("Name") == order:
                target = name
                target_index = m.group(1)
                break
    if target is None:
        for name, lines in sections:
            m = re.fullmatch(r"Groups/(\d+)", name)
            if m:
                target = name
                target_index = m.group(1)
                break
    if target is None:
        return False
    prefix = f"Groups/{target_index}/Items/"
    items = []
    for name, lines in sections:
        if name.startswith(prefix):
            suffix = name[len(prefix):]
            if suffix.isdigit():
                items.append((int(suffix), lines, values_of(lines)))
    items.sort(key=lambda item: item[0])
    if any(item[2].get("Name") == "wowtype" for item in items):
        return False
    backup(path)
    new_items = [(f"{prefix}0", ["Name=wowtype", "Layout="])]
    for pos, (_, old_lines, old_values) in enumerate(items, start=1):
        lines = list(old_lines)
        if "Layout" not in old_values:
            lines.append("Layout=")
        new_items.append((f"{prefix}{pos}", lines))
    out_sections = []
    inserted = False
    for name, lines in sections:
        if name.startswith(prefix) and name[len(prefix):].isdigit():
            continue
        out_sections.append((name, lines))
        if name == target:
            out_sections.extend(new_items)
            inserted = True
    if not inserted:
        out_sections.extend(new_items)
    write_text(path, render_sections(preamble, out_sections))
    return True


def set_classicui_theme(path):
    wanted = {
        "Theme": "wowtype",
        "DarkTheme": "wowtype-dark",
        "UseDarkTheme": "True",
    }
    try:
        with open(path, encoding="utf-8") as f:
            original = f.read()
    except FileNotFoundError:
        original = ""
    lines = original.splitlines()
    section_at = len(lines)
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            section_at = i
            break
    root = lines[:section_at]
    rest = lines[section_at:]
    seen = set()
    out_root = []
    for line in root:
        s = line.strip()
        if s and not s.startswith("#") and not s.startswith(";") and "=" in s:
            key = s.partition("=")[0].strip()
            if key in wanted:
                if key in seen:
                    continue
                out_root.append(f"{key}={wanted[key]}")
                seen.add(key)
                continue
        out_root.append(line)
    for key, value in wanted.items():
        if key not in seen:
            out_root.append(f"{key}={value}")
    new_text = "\n".join(out_root + rest).rstrip("\n") + "\n"
    if new_text == original:
        return False
    backup(path)
    write_text(path, new_text)
    return True


class Fcitx:
    def __init__(self):
        self.bus = None
        self.Gio = None
        self.GLib = None
        try:
            import gi
            gi.require_version("Gio", "2.0")
            from gi.repository import Gio, GLib
        except Exception:
            return
        self.Gio = Gio
        self.GLib = GLib
        if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
            runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
            bus_path = os.path.join(runtime, "bus")
            if not os.path.exists(bus_path):
                return
            os.environ["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={bus_path}"
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except Exception:
            self.bus = None

    def call(self, method, params=None, reply=None):
        if self.bus is None:
            return None, False
        try:
            value = self.bus.call_sync(
                "org.fcitx.Fcitx5",
                "/controller",
                "org.fcitx.Fcitx.Controller1",
                method,
                params,
                self.GLib.VariantType(reply) if reply else None,
                self.Gio.DBusCallFlags.NO_AUTO_START,
                3000,
                None,
            )
            return value, True
        except Exception:
            return None, False

    def alive(self):
        value, ok = self.call("CurrentInputMethodGroup", None, "(s)")
        return ok and value is not None

    def wowtype_available(self):
        value, ok = self.call("AvailableInputMethods", None, "(a(ssssssb))")
        if not ok or value is None:
            return False
        try:
            entries = value.unpack()[0]
        except Exception:
            return False
        return any(item[0] == "wowtype" for item in entries)

    def apply_group(self):
        value, ok = self.call("CurrentInputMethodGroup", None, "(s)")
        if not ok or value is None:
            return False
        group = value.unpack()[0]
        info, ok = self.call("InputMethodGroupInfo", self.GLib.Variant("(s)", (group,)), "(sa(ss))")
        if not ok or info is None:
            return False
        layout, items = info.unpack()
        entries = [tuple(item) for item in items]
        if any(name == "wowtype" for name, _ in entries):
            return True
        entries.insert(0, ("wowtype", ""))
        _, ok = self.call(
            "SetInputMethodGroupInfo",
            self.GLib.Variant("(ssa(ss))", (group, layout, entries)),
        )
        return ok

    def set_theme(self):
        raw = self.GLib.Variant("a{sv}", {
            "Theme": self.GLib.Variant("s", "wowtype"),
            "DarkTheme": self.GLib.Variant("s", "wowtype-dark"),
            "UseDarkTheme": self.GLib.Variant("s", "True"),
        })
        params = self.GLib.Variant("(sv)", ("fcitx://config/addon/classicui", raw))
        _, ok = self.call("SetConfig", params)
        return ok

    def refresh_and_wait(self):
        self.call("Refresh")
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            if self.wowtype_available():
                return True
            time.sleep(0.1)
        return False

    def save(self):
        self.call("Save")


def main():
    paths = config_paths()
    if os.path.exists(paths["data"]) or os.path.exists(paths["wowtype_conf"]):
        print(f"WowType: {user_name()} 已有用户数据或配置，保留原设置")
        return 0
    profile_changed = False
    theme_changed = False
    fcitx = Fcitx()
    if fcitx.alive() and fcitx.refresh_and_wait():
        if fcitx.apply_group():
            profile_changed = True
        else:
            profile_changed = add_profile_wowtype(paths["profile"])
        if fcitx.set_theme():
            theme_changed = True
        else:
            theme_changed = set_classicui_theme(paths["classicui"])
        fcitx.save()
    else:
        profile_changed = add_profile_wowtype(paths["profile"])
        theme_changed = set_classicui_theme(paths["classicui"])
    if profile_changed or theme_changed:
        print(f"WowType: 已为 {user_name()} 启用默认输入法和主题")
    else:
        print(f"WowType: {user_name()} 的设置无需修改")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"WowType: 首次默认设置失败：{exc}", file=sys.stderr)
        sys.exit(0)
