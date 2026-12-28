Name:           wowtype
Version:        0.7.18
Release:        6%{?dist}
Summary:        WeChat-style pinyin input method for fcitx5

License:        (MIT OR Apache-2.0) AND Apache-2.0 AND Unicode-3.0 AND GPL-3.0-only AND CC-BY-SA-4.0 AND LGPL-3.0-only
URL:            https://github.com/LFRon/WowType-Enhanced
Source0:        https://github.com/LFRon/WowType-Enhanced/archive/refs/heads/main.tar.gz
Source1:        https://github.com/Gloridust/WowType/releases/download/v0.7.18/wowtype-data-rime-ice-2026.12.04.8.tar.gz
Source2:        https://raw.githubusercontent.com/LFRon/WowType-SPEC/main/wowtype-first-install.py
# Upstream fix: commit composing pinyin immediately on Shift tap (#399, #482).
Patch0:         https://raw.githubusercontent.com/LFRon/WowType-SPEC/main/wowtype-shift-commit-immediate.patch
ExclusiveArch:  x86_64 aarch64

BuildRequires:  cargo
BuildRequires:  rust
BuildRequires:  cmake
BuildRequires:  extra-cmake-modules
BuildRequires:  gcc-c++
BuildRequires:  pkgconf-pkg-config
BuildRequires:  fcitx5-devel
BuildRequires:  alsa-lib-devel
BuildRequires:  wayland-devel
BuildRequires:  cairo-devel
BuildRequires:  pango-devel
BuildRequires:  glib2-devel

Requires:       fcitx5
# The settings window and the first-install helper run with system Python 3.
Requires:       python3
# Settings window / first-install helper need PyGObject (Gio/GLib/Gtk/Adw);
# the addon also runs wowtype-config --startup/--page in the background.
Requires:       python3-gobject
Requires:       python3-gobject-base
Requires:       gtk4
Requires:       libadwaita
# PyGObject loads Gtk/cairo typelibs from these packages.
Requires:       gobject-introspection
# Voice input captures the microphone through ALSA (cpal). On Fedora the
# default ALSA device is routed to PipeWire by pipewire-alsa; PipeWire itself
# and WirePlumber (which manages the audio devices) are needed for capture.
Requires:       pipewire
Requires:       pipewire-alsa
Requires:       wireplumber
# HTTPS downloads (voice model, updates, translation) verify certificates.
Requires:       ca-certificates
# Emoji candidates need a color emoji font.
Recommends:     google-noto-color-emoji-fonts
# Copying text to the system clipboard (voice "copy" / cross-device paste)
# uses wl-copy on Wayland and xclip/xsel on X11.
Recommends:     wl-clipboard
Recommends:     xclip
# Translation and relay sync shell out to curl. Library dependencies of the
# plugin (wayland-client, cairo, pango, glib/gio, libasound) are added
# automatically from ELF sonames by rpmbuild.
Recommends:     curl

%description
WowType is a WeChat-style pinyin input method plugin for fcitx5.
It ships a pinyin/Shuangpin/Wubi engine with bundled dictionaries, a word
language model, an optional neural sentence model, a GTK 4 settings app,
voice input, translation, and in-process Treeland (DDE Wayland) rendering
for the voice pill and expanded candidate grid.

%prep
%autosetup -n WowType-Enhanced-main -p1
mkdir -p dist/data
tar -xzf %{SOURCE1} -C dist/data
printf '2026.12.04.8\n' > dist/data/VERSION

%build
cargo build --release --locked -j%{_smp_build_ncpus} -p wowtype-core
cmake -S fcitx5-addon -B build \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=%{_prefix} \
  -DCMAKE_INSTALL_LIBDIR=%{_lib} \
  -DWOWTYPE_VERSION=%{version}
cmake --build build -j%{_smp_build_ncpus}

%install
DESTDIR=%{buildroot} cmake --install build
rm -rf %{buildroot}%{_includedir}

# 首次安装的默认输入法/主题初始化脚本（只由 %post 调用，不加入用户 PATH）
install -Dm755 %{SOURCE2} %{buildroot}%{_libexecdir}/wowtype-first-install.py

for bin in wowtype-check wowtype-show wowtype-sync; do
  install -Dm755 target/release/$bin %{buildroot}%{_bindir}/$bin
done

install -Dm644 README.md %{buildroot}%{_docdir}/wowtype/README.md
install -Dm644 dist/data/SOURCE.txt %{buildroot}%{_docdir}/wowtype/DATA-SOURCE.txt
install -Dm644 dist/data/WUBI-SOURCE.txt %{buildroot}%{_docdir}/wowtype/WUBI-SOURCE.txt
install -Dm644 dist/data/WUBI-AUTHORS %{buildroot}%{_docdir}/wowtype/WUBI-AUTHORS
install -Dm644 dist/data/VERSION %{buildroot}%{_docdir}/wowtype/DATA-VERSION

install -Dm644 dist/data/LICENSE %{buildroot}%{_licensedir}/wowtype/LICENSE.rime-ice
install -Dm644 dist/data/WUBI-LICENSE %{buildroot}%{_licensedir}/wowtype/LICENSE.rime-wubi
install -d %{buildroot}%{_licensedir}/wowtype
cat > %{buildroot}%{_licensedir}/wowtype/COPYRIGHT <<'EOF'
WowType — https://github.com/Gloridust/WowType

程序（fcitx5 插件、设置界面、wowtype-check、wowtype-show、wowtype-sync、主题、图标）：
  MIT 或 Apache-2.0，二选一。

/usr/share/wowtype/s2t.tsv：
  由 OpenCC 的字符表和词组表（STCharacters、STPhrases）生成（tools/opencc2tsv.py），
  版本见文件头，Apache-2.0，https://github.com/BYVoid/OpenCC。

插件里编进去的 emoji 关键词（core/src/emoji/cldr.tsv）：
  来自 Unicode CLDR 和 emoji-test.txt，Copyright 1991-2026 Unicode, Inc.，
  Unicode-3.0（https://www.unicode.org/license.txt）。

/usr/share/wowtype/lexicon.tsv、/usr/share/wowtype/english.txt：
  转换自雾凇拼音 rime-ice（https://github.com/iDvel/rime-ice），GPL-3.0，
  全文见同目录 LICENSE.rime-ice，来源见 /usr/share/doc/wowtype/DATA-SOURCE.txt。

/usr/share/wowtype/words.lm：
  WowType 的词级语言模型，由 wowtype-lmbuild 从 LCCC 语料（thu-coai，MIT，
  https://huggingface.co/datasets/thu-coai/lccc）和中文维基百科（Wikipedia
  contributors，CC BY-SA 4.0，https://zh.wikipedia.org/）统计得到。
  按知识共享 署名-相同方式共享 4.0 国际许可协议授权：
  https://creativecommons.org/licenses/by-sa/4.0/legalcode

/usr/share/wowtype/wubi86.tsv：
  五笔 86 码表，转换自 Rime 五笔字型 rime-wubi（https://github.com/rime/rime-wubi），LGPL-3.0，
  全文见同目录 LICENSE.rime-wubi（LGPL-3.0 是 GPL-3.0 的附加许可，GPL-3.0 全文见 LICENSE.rime-ice），
  作者见 /usr/share/doc/wowtype/WUBI-AUTHORS，来源和钉死的提交见 /usr/share/doc/wowtype/WUBI-SOURCE.txt。

/usr/share/wowtype/nnlm.bin：
  WowType 的整句增强模型（字级神经语言模型，WTNN 格式），由 WowType 的 tools/nnlm/train.py
  从 LCCC 语料（thu-coai，MIT，https://huggingface.co/datasets/thu-coai/lccc）和中文维基百科
  （Wikipedia contributors，CC BY-SA 4.0，https://zh.wikipedia.org/）训练得到。
  按知识共享 署名-相同方式共享 4.0 国际许可协议授权：
  https://creativecommons.org/licenses/by-sa/4.0/legalcode
EOF

%files
%license %{_licensedir}/wowtype/COPYRIGHT
%license %{_licensedir}/wowtype/LICENSE.rime-ice
%license %{_licensedir}/wowtype/LICENSE.rime-wubi
%doc %{_docdir}/wowtype

%{_bindir}/wowtype-config
%{_bindir}/wowtype-check
%{_bindir}/wowtype-show
%{_bindir}/wowtype-sync

%{_libexecdir}/wowtype-first-install.py
%{_libdir}/fcitx5/libwowtype.so
%{_datadir}/fcitx5/addon/wowtype.conf
%{_datadir}/fcitx5/inputmethod/wowtype.conf
%{_datadir}/fcitx5/themes/wowtype/
%{_datadir}/fcitx5/themes/wowtype-dark/
%{_datadir}/gnome-shell/extensions/wowtype-theme@gloridust.github.io/
%{_datadir}/applications/io.github.Gloridust.WowType.Config.desktop
%{_datadir}/icons/hicolor/*/apps/wowtype.*
%{_datadir}/icons/hicolor/scalable/status/wowtype-stats-symbolic.svg
%{_datadir}/wowtype/

%post
install_count="${1:-0}"
if [ "$install_count" != "1" ] && [ "$install_count" -lt 2 ]; then
    exit 0
fi
if command -v loginctl >/dev/null 2>&1 && command -v runuser >/dev/null 2>&1; then
    seen=" "
    for session in $(loginctl list-sessions --no-legend 2>/dev/null | awk '{print $1}'); do
        session_type=$(loginctl show-session "$session" -p Type --value 2>/dev/null || true)
        case "$session_type" in
            x11|wayland) ;;
            *) continue ;;
        esac
        uid=$(loginctl show-session "$session" -p User --value 2>/dev/null || true)
        case "$uid" in
            ''|0|*[!0-9]*) continue ;;
        esac
        case "$seen" in
            *" $uid "*) continue ;;
        esac
        seen="$seen$uid "
        user=$(getent passwd "$uid" 2>/dev/null | cut -d: -f1)
        home=$(getent passwd "$uid" 2>/dev/null | cut -d: -f6)
        [ -n "$user" ] && [ -n "$home" ] && [ -d "$home" ] || continue
        if [ "$install_count" = "1" ]; then
            runuser -u "$user" -- env HOME="$home" XDG_RUNTIME_DIR="/run/user/$uid" \
                DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
                %{_libexecdir}/wowtype-first-install.py || true
            continue
        fi
        # 升级：重启正在运行的 fcitx5，让新装的 libwowtype.so 立即生效。
        fcitx_pid=$(pgrep -u "$uid" -x fcitx5 2>/dev/null | head -n 1 || true)
        [ -n "$fcitx_pid" ] || continue
        session_env=""
        if [ -r "/proc/$fcitx_pid/environ" ]; then
            session_env=$(tr '\0' '\n' < "/proc/$fcitx_pid/environ" 2>/dev/null |
                grep -E '^(WAYLAND_DISPLAY|XDG_CURRENT_DESKTOP)=' || true)
        fi
        runuser -u "$user" -- env HOME="$home" XDG_RUNTIME_DIR="/run/user/$uid" \
            DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" $session_env \
            %{_bindir}/wowtype-config --restart-fcitx >/dev/null 2>&1 || true
    done
fi
exit 0

%changelog
* Mon Dec 28 2026 WowType <gloridust@users.noreply.github.com> - 0.7.18-6
- Rebuild for COPR with the completed Treeland overlay support
* Mon Dec 28 2026 WowType <gloridust@users.noreply.github.com> - 0.7.18-5
- Follow only the Treeland accent color and keep overlay panels opaque with fixed fonts and corner radius
* Mon Dec 28 2026 WowType <gloridust@users.noreply.github.com> - 0.7.18-4
- Complete Treeland (DDE Wayland) overlay support: layer-shell placement for XWayland/XIM/DBus/fcitx4, Treeland appearance settings, touch/wheel input, scaling fallback, long-text/grid fitting and live smoke tests
* Sat Dec 26 2026 WowType <gloridust@users.noreply.github.com> - 0.7.18-3
- Restart running fcitx5 on package upgrades so the new plugin loads immediately
* Fri Dec 25 2026 WowType <gloridust@users.noreply.github.com> - 0.7.18-2
- Commit composing pinyin immediately on Shift tap to remove the typing lag (upstream #399, #482)
* Thu Dec 24 2026 WowType <gloridust@users.noreply.github.com> - 0.7.18-1
- Add in-process Treeland (DDE Wayland) overlay rendering for voice pill and candidate grid
- Package pinyin input method, dictionaries, settings app and themes
