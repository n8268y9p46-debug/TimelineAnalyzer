源码库 · 模拟历史事件文件分析器 V1.0
=========================================

文件说明
-----------------------------------------
Windows 提速版 1.1.0 新增「JS」编辑器、试运行与结果缓存。识别脚本的写法见
同级 05_Android版_TimelineAnalyzer/README.md。点击「! → 第三方许可」可以查看
QuickJS-ng 和 Unicode 数据的完整许可。退出时可选择清理或保留分析缓存。

app.py      主程序：解析核心 + tkinter 界面 + 统计（约 1200 行）
i18n.py     三语文案表（中文原文作键，English / Français 作值）
langpacks.py 英/法文日志的句式规则与国家名语法（中文规则在 app.py 内）
core_patch.py 统一补丁：周期统计/二次建国/残缺修复/实体表列/导出列/详情窗，两个入口共用
app_fast.py 提速版入口：只替换 run/ent 两个热点，其余复用 app.py（结果逐字段一致）
notice.py   发布声明（编码存放，运行时解码）与「?」语言支持提示
build.bat   一键重新打包成 exe（需先安装 Python 3.8+ 与 pyinstaller）
assets/     程序图标（icon.ico 多尺寸 + icon64.png）
version_info.txt  exe 的版本资源（1.0.0.0）
基础解析使用 Python 标准库。Windows 1.1.0 的脚本引擎使用随包编译的 QuickJS-ng。

结构
-----------------------------------------
1) 解析规则表 RULES：66 条正则，(关键词, 类别, 正则)。行匹配时先用「关键词 in 行」
   做预筛，只对命中的规则跑正则，41 MB 文件约 40–90 秒。
2) Analysis.run()：逐行读 → 识别年份区块 → 拆「月.日」前缀 → 归类 → 交给 _apply。
3) Entity / Analysis.lifecycle()：把「灭亡/复国」事件交替成在位区间与断档区间，
   得到国祚、断档次/年数、最长断档。
4) Analysis.entity_rows() / restoration_rows() / death_rows()：生成三张表。
5) Analysis.events：类别 -> 原文行列表，供「事件分类」双击查看与「未识别原文」页使用。
6) App：tkinter + ttk.Treeview，七页签 + 线程解析 + 表头排序 + 双击明细 + CSV/TXT 导出。

自己改的话
-----------------------------------------
· 想支持新的日志句式：在 rule(...) 那一段加一行，第一个参数是本句必含的关键词，
  第二个是类别名，第三个是整行正则（^...$）。不用改别的地方。
· 想加导出：照着 App.export() 复制一份，换 COLS_xxx 与行数据即可。
· 想改「国家」的判定：Analysis.ent() 里 `if e.type:` 这一行决定什么算实体。

重新打包
-----------------------------------------
准备带 Tcl/Tk 的 64 位 Python、CMake 3.22+ 和 Visual Studio 2022 C++ 工具链，
再运行 build.bat。脚本先编译 QuickJS-ng DLL，再通过 PyInstaller 打包，输出
dist\TimelineAnalyzer.exe。可用 TIMELINE_PYTHON 和 TIMELINE_CMAKE 指定工具路径。

命令行自检（不开界面，直接验解析对不对）
-----------------------------------------
    python app.py --selftest "C:\path\to\HistoryEvents.txt" result.txt
正常输出形如：
    ok=True lines=733718 headers=7849 events=710171 unknown=1162
    entities=766 deaths=4434 restores=3518
（这组数字与本次分析的 41 MB 样本完全一致，可作为回归基准。）

说明
-----------------------------------------
本次按「先写完、不调试」交付，界面只做了够用的程度；
使用中发现问题按 README 里的三样信息反馈，我再针对性修。



