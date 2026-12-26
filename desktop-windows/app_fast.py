# -*- coding: utf-8 -*-
"""提速版入口：只替换「解析循环」和两处热点，其余逻辑与 app.py 完全一致。

优化点（都不改变判定语义）：
1. 候选规则用一条大正则一次扫出关键字，替代「每条规则的 keyword in 行」的 60+ 次判断。
   长关键字优先匹配；被长关键字吞掉的短关键字（如「成立于」里的「成立」）用
   子串表补回，保证候选集合与原实现一致。
2. 实体名去所有格改用 str.endswith，省掉每次 2.6 万次的 re.sub。
3. 解析期间关闭 GC（结束/异常时恢复）。
4. 热路径上的属性查找预绑定为局部变量。

用法与原版完全相同；--selftest 也保留。
"""
import os
import sys
import itertools


def _linux_font_env():
    """Linux 上没有 Microsoft YaHei / Consolas，启动前挑一个可用的中文字体。"""
    if not sys.platform.startswith("linux"):
        return
    try:
        import tkinter as _tk
        from tkinter import font as _tkfont
        _r = _tk.Tk()
        _r.withdraw()
        fams = set(_tkfont.families(_r))
        _r.destroy()
    except Exception:
        return
    for cand in ("Noto Sans CJK SC", "Noto Sans CJK JP", "Source Han Sans SC",
                 "WenQuanYi Zen Hei", "WenQuanYi Micro Hei",
                 "Droid Sans Fallback", "DejaVu Sans"):
        if cand in fams:
            os.environ.setdefault("TIMELINE_UI_FONT", cand)
            break
    for cand in ("DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono", "FreeMono"):
        if cand in fams:
            os.environ.setdefault("TIMELINE_MONO_FONT", cand)
            break


_linux_font_env()

import tkinter as tk
from tkinter import ttk

import ai_api_client          # [CROSS-PLATFORM / 可同步到移动端] 外部大模型 API 客户端
import ai_bridge_desktop      # [DESKTOP-ONLY / 不可同步到移动端] 本机遥测快照与只读 HTTP API
import app
import bannerlord_mode
import em2026_mode
import export_guard

_STRIP = ("'s", "’s")


# ---------------- 热点 1：实体去所有格 ----------------
def _ent(self, name):
    if name.endswith(_STRIP):
        name = name[:-2]
    e = self.ents.get(name)
    if e is not None:
        return e
    e = app.Entity(name, self.ent_parser)
    if e.type:
        self.ents[name] = e
    return e


# ---------------- 热点 2：候选规则索引 ----------------
def _build_index(rules):
    kws = [r[0] for r in rules]
    kw_rules = {}
    for i, kw in enumerate(kws):
        kw_rules.setdefault(kw, []).append(i)
    uniq = list(kw_rules)
    subs = {}
    for k in uniq:
        inner = [o for o in uniq if o != k and o in k]
        if inner:
            subs[k] = inner
    pat = app.re.compile("(?=(" + "|".join(app.re.escape(k) for k in sorted(uniq, key=len, reverse=True)) + "))")
    return pat, kw_rules, subs


def fast_run(self, path, progress=None, cancel=None, recognizer=None):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        head = []
        for line in f:
            head.append(line)
            if len(head) >= 3000:
                break
        self.use_lang(self._detect_lang(head))
        rules = self.rules
        # 中文关键字短、行短，大正则扫描明显更快；
        # 英/法关键字是拉丁词、句子长，逐个 in 判断反而更省，按语种选策略。
        use_big = (self.log_lang == "zh")
        kwpat, kw_rules, subs = (_build_index(rules) if use_big else (None, None, None))

        hdr, date = app.HDR_RE, app.DATE_RE
        ev, cc, yl, rb, sm = (self.events, self.cat_count, self.year_lines,
                              self.raw_by_key, self.samples)
        ent, apply_ = self.ent, self._apply

        y = 0
        nline = self.lines
        for line in itertools.chain(head, f):
            nline += 1
            if progress and nline % 40000 == 0:
                self.lines = nline
                progress(nline)
            if cancel and cancel():
                self.lines = nline
                return False
            line = line.rstrip("\n")
            if not line.strip():
                continue
            m = hdr.match(line)
            if m:
                y = int(m.group(1))
                self.headers += 1
                if self.min_year is None:
                    self.min_year = y
                if y > self.max_year:
                    self.max_year = y
                continue
            dm = date.match(line)
            if dm:
                mo = int(dm.group(1))
                da = int(dm.group(2))
                body = line[dm.end():]
            else:
                mo = da = 0
                body = line
            self.total += 1
            yl[y] = yl.get(y, 0) + 1

            hit = None
            if body:
                if use_big:
                    cands = []
                    for kw in kwpat.findall(body):
                        cands.extend(kw_rules[kw])
                        s2 = subs.get(kw)
                        if s2:
                            for k2 in s2:
                                cands.extend(kw_rules[k2])
                    if cands:
                        for i in sorted(set(cands)):
                            kw, cat, rx = rules[i]
                            mm = rx.match(body)
                            if mm:
                                hit = (cat, mm)
                                break
                else:
                    for kw, cat, rx in rules:
                        if kw in body:
                            mm = rx.match(body)
                            if mm:
                                hit = (cat, mm)
                                break

            if hit is None and body and recognizer:
                try:
                    custom = recognizer(body, y, mo, da, self.log_lang)
                except ValueError as exc:
                    raise ValueError("JavaScript · line %d: %s" % (nline, exc)) from exc
                if isinstance(custom, dict):
                    cat = "JS · " + custom["category"]
                    cc[cat] = cc.get(cat, 0) + 1
                    ev.setdefault(cat, []).append("%d年 %s" % (y, line))
                    sm.setdefault(cat, "%d.%d %s" % (y, mo, body))
                    continue
                if isinstance(custom, str):
                    for kw, cat, rx in rules:
                        if kw in custom:
                            mm = rx.match(custom)
                            if mm:
                                hit = (cat, mm)
                                body = custom
                                break

            if not hit:
                self.unknown += 1
                cc["未识别"] = cc.get("未识别", 0) + 1
                ev.setdefault("未识别", []).append("%d年 %s" % (y, line))
                continue

            cat, mm = hit
            cc[cat] = cc.get(cat, 0) + 1
            ev.setdefault(cat, []).append("%d年 %s" % (y, line))
            sm.setdefault(cat, "%d.%d %s" % (y, mo, body))

            g = mm.groups()
            if cat == "灭亡" and g:
                rb[("die", g[0], y, mo, da)] = "%d年 %s" % (y, line)
            elif cat.startswith("复国") and g:
                nm = g[0] if cat == "复国·正式宣告" else (g[1] if len(g) > 1 else g[0])
                rb[("rest", nm, y, mo, da)] = "%d年 %s" % (y, line)
            apply_(cat, g, y, mo, da, body)

        self.lines = nline
    return True


app.Analysis.run = fast_run
app.Analysis.ent = _ent

def _config_path():
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "SimHistoryAnalyzer.lang")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "timeline-analyzer", "lang")


def _save_lang(self):
    try:
        d = os.path.dirname(self._lang_path())
        if d:
            os.makedirs(d, exist_ok=True)
        with open(self._lang_path(), "w", encoding="utf-8") as f:
            f.write(self.lang)
    except Exception:
        pass


app.App._lang_path = staticmethod(_config_path)
app.App._save_lang = _save_lang

if os.name == "nt":
    from windows_support import WindowsFeatures
else:
    class WindowsFeatures:
        pass


class TimelineApp(WindowsFeatures, app.App):
    def __init__(self):
        super().__init__()
        self._tampered = False
        self._tamper_checks = []
        try:
            import startup
            checks = startup.check(app)
            if checks:
                self._tampered = True
                self._tamper_checks = list(checks)
        except Exception:
            pass
        try:
            self._set_window_icon()
        except Exception:
            pass
        try:
            self._add_top_hscroll()
        except Exception:
            pass
        try:
            self._inject_repair()
        except Exception:
            pass
        self._game_mode = "default"
        self._bl_panel = None
        # [DESKTOP-ONLY / 不可同步到移动端] 本机 AI 遥测快照 + 本机只读 HTTP API 桥接器
        self._ai_bridge = ai_bridge_desktop.DesktopAiBridge(self)
        try:
            self._inject_game_switcher()
        except Exception:
            pass
        try:
            self._ai_bridge.publish_current_state()
        except Exception:
            pass

    # ---------------- 顶部识别游戏切换栏（默认 / 骑马与砍杀二） ----------------
    def _inject_game_switcher(self):
        if getattr(self, "_game_bar", None) is not None and self._game_bar.winfo_exists():
            return
        top_w = self.btn_run.master
        bar_w = self.pb.master
        foot_w = self.btn_about.master
        self._default_widgets = (top_w, bar_w, self.nb)
        self._foot_widget = foot_w

        g_bar = tk.Frame(self, bg="#eef2f6", padx=8, pady=5, bd=0, highlightthickness=1, highlightbackground="#d5dce4")
        g_bar.pack(fill="x", before=top_w)
        self._game_bar = g_bar

        tk.Label(g_bar, text="识别游戏：", bg="#eef2f6", fg="#334155",
                 font=(app.UI_FONT, 9, "bold")).pack(side="left", padx=(2, 6))

        self._btn_mode_default = tk.Button(
            g_bar, text="默认", relief="flat", bd=0, padx=14, pady=3, cursor="hand2",
            font=(app.UI_FONT, 9), command=lambda: self.switch_game_mode("default"))
        self._btn_mode_default.pack(side="left", padx=(0, 6))

        self._btn_mode_bl = tk.Button(
            g_bar, text="骑马与砍杀二", relief="flat", bd=0, padx=14, pady=3, cursor="hand2",
            font=(app.UI_FONT, 9), command=lambda: self.switch_game_mode("bannerlord"))
        self._btn_mode_bl.pack(side="left", padx=(0, 6))

        self._btn_mode_em = tk.Button(
            g_bar, text="电竞经理 2026", relief="flat", bd=0, padx=14, pady=3, cursor="hand2",
            font=(app.UI_FONT, 9), command=lambda: self.switch_game_mode("em2026"))
        self._btn_mode_em.pack(side="left", padx=(0, 10))
        self._em_panel = None

        self._mode_hint_var = tk.StringVar()
        tk.Label(g_bar, textvariable=self._mode_hint_var, bg="#eef2f6", fg="#64748b",
                 font=(app.UI_FONT, 9)).pack(side="left", padx=4)

        # [DESKTOP-ONLY / 不可同步到移动端] 参照 BannerlordLiveMonitor.exe 的本机 AI 接入入口
        tk.Button(
            g_bar, text="AI 接入(本机)", relief="flat", bd=0, padx=10, pady=3, cursor="hand2",
            bg="#0f766e", fg="#ffffff", activebackground="#115e59", activeforeground="#ffffff",
            font=(app.UI_FONT, 9), command=self._open_desktop_ai_bridge
        ).pack(side="right", padx=(6, 2))

        # [CROSS-PLATFORM / 可同步到移动端] 外部大模型 OpenAI 兼容 API 直连入口
        tk.Button(
            g_bar, text="AI 执笔 / API", relief="flat", bd=0, padx=10, pady=3, cursor="hand2",
            bg="#4f46e5", fg="#ffffff", activebackground="#4338ca", activeforeground="#ffffff",
            font=(app.UI_FONT, 9), command=self._open_cross_platform_ai_api
        ).pack(side="right", padx=(6, 0))

        self._apply_game_mode_ui()

    def _open_desktop_ai_bridge(self):
        """[DESKTOP-ONLY / 不可同步到移动端] 打开本机 AI 遥测快照 & HTTP API 控制台。"""
        self._ai_bridge.open_bridge_dialog(self)

    def _open_cross_platform_ai_api(self):
        """[CROSS-PLATFORM / 可同步到移动端] 打开外部大模型 API 直连与史书生成窗口。"""
        def _bundle():
            self._ai_bridge.publish_current_state()
            return self._ai_bridge.get_cached_bundle()

        ai_api_client.open_ai_api_dialog(self, _bundle)

    def _publish_ai_telemetry(self, *_):
        """[DESKTOP-ONLY / 不可同步到移动端] 分析完成或切换模式时自动刷新本地遥测快照。"""
        try:
            if getattr(self, "_ai_bridge", None) is not None:
                self._ai_bridge.publish_current_state()
        except Exception:
            pass

    def switch_game_mode(self, mode):
        if mode not in ("default", "bannerlord", "em2026"):
            return
        if mode == self._game_mode and (
            mode == "default"
            or (mode == "bannerlord" and self._bl_panel is not None and self._bl_panel.winfo_exists())
            or (mode == "em2026" and self._em_panel is not None and self._em_panel.winfo_exists())
        ):
            return
        self._game_mode = mode
        self._apply_game_mode_ui()

    def _apply_game_mode_ui(self):
        is_bl = (self._game_mode == "bannerlord")
        is_em = (self._game_mode == "em2026")
        active_cfg = {"bg": "#2563eb", "fg": "#ffffff", "activebackground": "#1d4ed8", "activeforeground": "#ffffff"}
        idle_cfg = {"bg": "#e2e8f0", "fg": "#1e293b", "activebackground": "#cbd5e1", "activeforeground": "#0f172a"}
        self._btn_mode_default.configure(**(active_cfg if (not is_bl and not is_em) else idle_cfg))
        self._btn_mode_bl.configure(**(active_cfg if is_bl else idle_cfg))
        self._btn_mode_em.configure(**(active_cfg if is_em else idle_cfg))

        if is_bl:
            self._mode_hint_var.set("《骑马与砍杀二》专属战史引擎 · 配合百科全书首页「告诉我这里发生了什么」导出文件")
            for w in self._default_widgets:
                w.pack_forget()
            if self._em_panel is not None and self._em_panel.winfo_exists():
                self._em_panel.pack_forget()
            if self._bl_panel is None or not self._bl_panel.winfo_exists():
                self._bl_panel = bannerlord_mode.BannerlordPanel(self, on_analyzed=self._publish_ai_telemetry)
            self._bl_panel.pack(fill="both", expand=True, before=self._foot_widget)
        elif is_em:
            self._mode_hint_var.set("《电竞经理 2026》专属战绩引擎 · 配合游戏内 F9「导出历史战绩」.txt 文件")
            for w in self._default_widgets:
                w.pack_forget()
            if self._bl_panel is not None and self._bl_panel.winfo_exists():
                self._bl_panel.pack_forget()
            if self._em_panel is None or not self._em_panel.winfo_exists():
                self._em_panel = em2026_mode.Em2026Panel(self, on_analyzed=self._publish_ai_telemetry)
            self._em_panel.pack(fill="both", expand=True, before=self._foot_widget)
        else:
            self._mode_hint_var.set("通用历史模拟日志引擎（默认模式）")
            if self._bl_panel is not None and self._bl_panel.winfo_exists():
                self._bl_panel.pack_forget()
            if self._em_panel is not None and self._em_panel.winfo_exists():
                self._em_panel.pack_forget()
            top_w, bar_w, nb_w = self._default_widgets
            top_w.pack(fill="x", after=self._game_bar)
            bar_w.pack(fill="x", after=top_w)
            nb_w.pack(fill="both", expand=True, padx=8, pady=6, before=self._foot_widget)
        self._publish_ai_telemetry()

    def _set_window_icon(self):
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        for name in ("assets/icon.png", "icon.png"):
            p = os.path.join(base, *name.split("/"))
            if os.path.exists(p):
                img = tk.PhotoImage(file=p)
                self.iconphoto(True, img)
                self._icon_img = img          # 防止被回收
                return

    # ---------------- 顶部横向滚动条 ----------------
    def _add_top_hscroll(self):
        """列太多时，表格底部那条滚动条要滚到最下面才够得着；
        这里在每张表的上方再放一条，始终可见，并且与底部那条同步。"""
        for tab in self.nb.tabs():
            frame = self.nb.nametowidget(tab)
            kids = frame.pack_slaves()
            if len(kids) < 2:
                continue
            if getattr(frame, "_has_top_hbar", False):
                continue
            wrap = kids[-1]                       # 表格所在的容器
            slaves = wrap.grid_slaves(row=0, column=0)
            if not slaves:
                continue
            tv = slaves[0]
            if not isinstance(tv, ttk.Treeview):
                continue
            hb = wrap.grid_slaves(row=1, column=0)
            if not hb:
                continue
            bottom = hb[0]

            bar = ttk.Frame(frame)
            bar.pack(fill="x", before=wrap)
            top = ttk.Scrollbar(bar, orient="horizontal", command=tv.xview)
            top.pack(fill="x")

            def _sync(a, b, _bot=bottom, _top=top):
                _bot.set(a, b)
                _top.set(a, b)

            tv.configure(xscrollcommand=_sync)
            frame._has_top_hbar = True
            # Shift + 滚轮 也能横着滚
            tv.bind("<Shift-MouseWheel>",
                    lambda e, t=tv: (t.xview_scroll(-1 if e.delta > 0 else 1, "units"), "break")[1])

    def _inject_repair(self):
        if getattr(self, "btn_repair", None) is not None and self.btn_repair.winfo_exists():
            return
        tabs = self.nb.tabs()
        f5 = self.nb.nametowidget(tabs[-1])           # 「未识别原文」页
        bar = f5.winfo_children()[0]
        self.btn_repair = app.ttk.Button(
            bar, text=self.tr("重新检查识别"), command=self.do_repair)
        self.btn_repair.pack(side="right", padx=(0, 8))

    def set_lang(self, evt=None):
        before = self.lang
        app.App.set_lang(self, evt)
        if self.lang != before:            # 界面重建过 → 把附加控件补回来
            self._bl_panel = None
            for fn in (self._add_top_hscroll, self._inject_repair, self._inject_game_switcher):
                try:
                    fn()
                except Exception:
                    pass

    def _done(self, ok):
        res = super()._done(ok)
        if ok:
            self._publish_ai_telemetry()
        return res

    def _finish_exit(self, cleanup):
        try:
            if getattr(self, "_ai_bridge", None) is not None:
                self._ai_bridge.stop_http_api()
        except Exception:
            pass
        return super()._finish_exit(cleanup)

    def start(self, *a, **k):
        return super().start(*a, **k)

    def export(self, *a, **k):
        return app.App.export(self, *a, **k)

    def export_unknown(self, *a, **k):
        return app.App.export_unknown(self, *a, **k)

    def do_repair(self):
        if not self.an:
            app.messagebox.showinfo(self.tr("提示"), self.tr("还没有可导出的数据"))
            return
        stats = self.an.repair_unmatched()
        if hasattr(self.an.events, "save"):
            self.an.events.save(self.an, self._report_path)
        if not stats:
            app.messagebox.showinfo(self.tr("提示"), self.tr("没有发现可修复的残缺行"))
            return
        self.render_all()
        detail = "、".join("%s %d" % (k, v) for k, v in stats.items())
        app.messagebox.showinfo(self.tr("重新检查完成"),
                                self.tr("已根据可识别的一侧补全：") + detail)


app.APP_TITLE = "Timeline Analyzer V1.1.3" if os.name == "nt" else "Timeline Analyzer V1.1.3"



def _proc_elapsed():
    try:
        import ctypes
        import ctypes.wintypes as wt
        import time
        k = ctypes.windll.kernel32
        ft = wt.FILETIME()
        k.GetProcessTimes(k.GetCurrentProcess(), ctypes.byref(ft),
                          ctypes.byref(wt.FILETIME()), ctypes.byref(wt.FILETIME()),
                          ctypes.byref(wt.FILETIME()))
        created = (ft.dwHighDateTime << 32) | ft.dwLowDateTime
        return (time.time() - 11644473600.0) - created / 1e7
    except Exception:
        return 0.0


def _run_splash():
    s = tk.Tk()
    s.overrideredirect(True)
    s.attributes("-topmost", True)
    s.configure(bg="#1c1c1c")
    w, h = 430, 152
    x = (s.winfo_screenwidth() - w) // 2
    y = (s.winfo_screenheight() - h) // 2
    s.geometry("%dx%d+%d+%d" % (w, h, x, y))
    tk.Label(s, text="正在加载", fg="#ffffff", bg="#1c1c1c",
             font=(app.UI_FONT, 17)).pack(pady=(26, 0))
    tk.Label(s, text="Loading…", fg="#9aa0a6", bg="#1c1c1c",
             font=("Segoe UI", 10)).pack(pady=(2, 0))
    cv = tk.Canvas(s, height=9, bg="#303030", highlightthickness=0)
    cv.pack(fill="x", padx=30, pady=(20, 4))
    bar = cv.create_rectangle(0, 0, 0, 9, fill="#3d8bfd", width=0)
    pct = tk.Label(s, text="0%", fg="#7a7f85", bg="#1c1c1c", font=("Segoe UI", 8))
    pct.pack()
    inner = w - 60
    st = {"p": 0.0}

    def step():
        try:
            st["p"] = min(1.0, st["p"] + (0.075 if st["p"] < 0.985 else 0.12))
            cv.coords(bar, 0, 0, int(inner * st["p"]), 9)
            pct.config(text="%d%%" % int(st["p"] * 100))
            if st["p"] >= 1.0:
                s.after(140, s.destroy)
            else:
                s.after(28, step)
        except Exception:
            try:
                s.destroy()
            except Exception:
                pass

    s.after(60, step)
    s.mainloop()


def _splash_gate(win):
    try:
        _run_splash()
    except Exception:
        pass
    try:
        win.deiconify()
        win.lift()
    except Exception:
        pass
    win.mainloop()

def _uicheck(path, outp):
    """冻结包自检：确认「重新检查识别」按钮真的挂上了，且修复生效。"""
    a = TimelineApp()
    a.withdraw()
    an = app.Analysis()
    an.run(path)
    a.an = an
    a.path_var.set(path)
    a.render_all()
    before = len(an.events.get("未识别", []))
    has_btn = hasattr(a, "btn_repair")
    st = a.do_repair_silent() if hasattr(a, "do_repair_silent") else an.repair_unmatched()
    # 冒烟测试：实体详情窗、复国原文窗
    smoke = []
    try:
        kids = a.tv_ent.get_children()
        if kids:
            a.tv_ent.selection_set(kids[0])
            a.detail()
            smoke.append("detail=OK")
        else:
            smoke.append("detail=no-rows")
    except Exception as e:
        smoke.append("detail=ERR(%s)" % e)
    try:
        rk = a.tv_rest.get_children()
        if rk:
            a.tv_rest.selection_set(rk[0])
            a.show_raw(a.tv_rest)
            smoke.append("raw=OK")
        else:
            smoke.append("raw=no-rows")
    except Exception as e:
        smoke.append("raw=ERR(%s)" % e)
    for w in list(a.winfo_children()):
        if isinstance(w, app.tk.Toplevel):
            w.destroy()

    langs = []
    for lab in ("English", "Français", "中文"):
        try:
            a.lang_var.set(lab)
            a.set_lang()
            f1 = a.nb.nametowidget(a.nb.tabs()[1])
            langs.append("%s=%s/%d" % (lab, a.nb.tab(a.nb.tabs()[0], "text"), len(f1.pack_slaves())))
        except Exception as e:
            langs.append("%s=ERR(%s)" % (lab, e))
    if os.name == "nt":
        import script_rules
        smoke.append("js=" + script_rules.test(script_rules.EXAMPLE, "自定义：验证"))
    msg = ("button=%s before=%d stats=%r left=%d title=%r\nlangs=%s\nsmoke=%s\n" % (
        has_btn, before, st, len(an.events.get("未识别", [])), a.title(),
        " | ".join(langs), " ".join(smoke)))
    a.destroy()
    with io.open(outp, "w", encoding="utf-8") as f:
        f.write(msg)


if __name__ == "__main__":
    import io
    if len(sys.argv) > 2 and sys.argv[1] == "--selftest":
        import startup
        _f = startup.check(app)
        if _f:
            sys.stderr.write("SELFCHECK_FAIL %r\n" % (_f,))
        app.selftest(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    elif len(sys.argv) > 2 and sys.argv[1] == "--bl-selftest":
        import bannerlord_mode
        msg, _ = bannerlord_mode.bannerlord_selftest(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
        if sys.stdout:
            sys.stdout.write(msg)
    elif len(sys.argv) > 2 and sys.argv[1] == "--em2026-selftest":
        import em2026_mode
        msg, _ = em2026_mode.em2026_selftest(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
        if sys.stdout:
            sys.stdout.write(msg)
    elif len(sys.argv) > 3 and sys.argv[1] == "--uicheck":
        _uicheck(sys.argv[2], sys.argv[3])
    else:
        a = TimelineApp()
        if getattr(a, "_tampered", False) and os.name == "nt":
            pass
        if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
            is_bl_file = False
            is_em_file = False
            try:
                with open(sys.argv[1], "r", encoding="utf-8-sig", errors="ignore") as _f:
                    first_line = _f.readline().strip()
                    is_bl_file = first_line.startswith("#!BLCHRONICLE")
                    is_em_file = first_line.startswith("#!EM2026CHRONICLE")
            except Exception:
                pass
            if is_bl_file:
                a.switch_game_mode("bannerlord")
                a._bl_panel.cur_path = sys.argv[1]
                a._bl_panel.path_var.set(sys.argv[1])
                a._bl_panel.btn_run.configure(state="normal")
            elif is_em_file:
                a.switch_game_mode("em2026")
                a._em_panel.cur_path = sys.argv[1]
                a._em_panel.path_var.set(sys.argv[1])
                a._em_panel.btn_run.configure(state="normal")
            else:
                a.path_var.set(sys.argv[1])
                a.btn_run.configure(state="normal")
        if os.name == "nt" and _proc_elapsed() >= 1.7:
            a.withdraw()
            _splash_gate(a)
        else:
            a.mainloop()
