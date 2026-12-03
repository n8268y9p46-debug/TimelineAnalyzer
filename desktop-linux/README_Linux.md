Timeline Analyzer 1.0 · Linux 版
=========================================
与 Windows 版功能完全一致：六个页签、周期制统计、残缺行修复、三档 CSV 导出、
中/英/法界面、日志语言自动识别、双击看年表与原文。

源码是纯 Python + tkinter（标准库），Linux 上不需要额外 pip 包。

------------------------------------------------------------
一、依赖
------------------------------------------------------------
Debian / Ubuntu / Linux Mint（优先支持）
    sudo apt update
    sudo apt install python3 python3-tk fonts-noto-cjk

Arch Linux
    sudo pacman -S python tk noto-fonts-cjk
    # 或： sudo pacman -S python tk ttf-dejavu wqy-zenhei

（中文字体是界面显示的关键；没有 CJK 字体时中文会变方框。）

------------------------------------------------------------
二、五种用法，任选其一
------------------------------------------------------------
0) 完全免安装：Python + Tk 已经在 runtime/ 里（不用装 python3-tk）
       chmod +x run_portable.sh
       ./run_portable.sh 日志.txt

   内置 CPython 3.12.15 + Tcl/Tk 9.0（x86_64，glibc ≥ 2.17）。
   整个文件夹拷到任何 x86_64 Linux 都能直接跑，系统里连 python3 都不需要
   （桌面环境本身要有 X11/Wayland，这是 Tk 的前提，不属于本程序）。

   自检（不需要显示器）：
       ./run_portable.sh --selftest 日志.txt /tmp/out.txt

   想省空间可以删掉 runtime/，改用下面的方式；想恢复就再跑一次
   ./fetch_runtime.sh（会重新下载 ~33MB 的官方独立构建）。

1) 不安装，直接跑（依赖系统 Python，最快验证）
       chmod +x run.sh install.sh build_deb.sh build_binary.sh
       ./run.sh
   或直接：  python3 src/app_fast.py 日志.txt

2) 系统级安装（apt 系，最推荐）
       sudo ./install.sh
   安装到 /usr/local，之后命令行 `timeline-analyzer`，或从应用菜单打开。
   仅装给自己： PREFIX=$HOME/.local ./install.sh

3) 打成 .deb 再装
       ./build_deb.sh
       sudo apt install ./dist/timeline-analyzer_1.0_all.deb
   .deb 里已声明依赖（python3、python3-tk、fonts-noto-cjk），apt 会自动补装。

4) Arch / Manjaro（pacman + AUR 风格）
       makepkg -si
   PKGBUILD 已在本目录；`makepkg --printsrcinfo > .SRCINFO` 可生成 AUR 用的元数据。
   （AUR 官方提交需要把本目录打成 tar.gz 并填 source/sha256；本包按“本地构建”写的，
     自用或群里分发没问题。）

------------------------------------------------------------
三、装完先自检（10 秒）
------------------------------------------------------------
    timeline-analyzer --selftest /path/to/HistoryEvents_xxx.txt /tmp/out.txt
    cat /tmp/out.txt

正常输出形如：
    ok=True lines=42869 headers=406 events=41651 unknown=0 entities=177 ...

`unknown=0` 表示解析与识别都正常。GUI 打不开时才需要看图形环境，
`--selftest` 不需要显示器。

------------------------------------------------------------
四、与 Windows 版的差异（都是平台适配，功能无差别）
------------------------------------------------------------
· 图标：Windows 用 .ico，Linux 用 assets/icon.png（iconphoto）。
· 配置：语言选择存在 $XDG_CONFIG_HOME/timeline-analyzer/lang
        （默认 ~/.config/timeline-analyzer/lang）；Windows 在 %APPDATA%。
· 字体：启动时自动探测，依次尝试 Noto Sans CJK SC / Source Han Sans /
        文泉驿 / Droid Sans Fallback / DejaVu Sans；等宽字体用
        DejaVu Sans Mono 等。Windows 仍用微软雅黑 + Consolas。
· 单文件版：Linux 没有 .exe，可用 build_binary.sh 生成单文件 ELF（可选）。

------------------------------------------------------------
五、已知情况（请留意）
------------------------------------------------------------
本版是在 Windows 上编写、在 Windows 上打包的，**没有在真实 Linux 桌面上跑过**
（开发机没有可用的 Linux 环境，WSL 也没有安装发行版）。因此：

· Python 代码已逐个 py_compile 通过；两个入口（app.py / app_fast.py）
  的实体表、灭亡表、复国表哈希完全一致。
· 平台相关分支（字体探测、图标、配置路径）都加了 try/except 兜底，
  最坏情况是“用默认字体/没有图标”，不会崩。
· runtime/ 里的 Python 是官方独立构建（CPython 3.12.15 + Tcl/Tk 9.0，
  x86_64，glibc ≥ 2.17），文件齐全性已核对：
  bin/python3.12、lib/python3.12/lib-dynload/_tkinter*.so、lib/tk9.0、
  lib/libtcl9.0.so、lib/libtcl9tk9.0.so 都在。
  但它是 Windows 上解包的，`bin/python3` 这个符号链接会变成 0 字节，
  所以启动脚本直接用 bin/python3.12 —— 请不要改成 python3。
· 打包脚本（install.sh / build_deb.sh / PKGBUILD）按标准写法编写，
  但未在目标发行版上执行过。若报错，把终端输出发来即可。

建议先跑 `./run_portable.sh --selftest 日志.txt /tmp/out.txt`（不需要显示器），
确认能用之后再考虑 install。

------------------------------------------------------------
六、目录结构
------------------------------------------------------------
    src/                    程序本体（app.py / app_fast.py / core_patch.py /
                            i18n.py / langpacks.py / notice.py / notice_tool.py）
    runtime/python/         自带 Python 3.12 + Tcl/Tk 9.0（约 82MB）
    assets/icon.png         图标（256×256）
    fetch_runtime.sh        重新下载 runtime/（删掉后可用）
    run_portable.sh         用自带运行时的启动器
    run.sh                  免安装运行（用系统 Python）
    install.sh              安装到 /usr/local
    build_deb.sh            生成 .deb
    PKGBUILD                 Arch 构建脚本
    timeline-analyzer.install  Arch 的 post_install 钩子
    timeline-analyzer.desktop  桌面菜单项
    build_binary.sh         （可选）PyInstaller 单文件版
    README_Linux.md         本文件

------------------------------------------------------------
七、卸载
------------------------------------------------------------
· install.sh 安装的：
      sudo rm -rf /usr/local/lib/timeline-analyzer \
                  /usr/local/bin/timeline-analyzer \
                  /usr/local/share/applications/timeline-analyzer.desktop \
                  /usr/local/share/icons/hicolor/256x256/apps/timeline-analyzer.png
· .deb 安装的： sudo apt remove timeline-analyzer
· Arch：       sudo pacman -R timeline-analyzer
· 配置（语言记忆）：rm -rf ~/.config/timeline-analyzer
