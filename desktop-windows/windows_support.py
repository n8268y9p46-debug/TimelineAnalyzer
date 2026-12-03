"""Windows editor and analysis-cache lifecycle for the desktop UI."""

from contextlib import nullcontext
from pathlib import Path
import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter import font as tkfont

from analysis_cache import Cache
from filename_tools import middle_ellipsis
import script_rules


class WindowsFeatures:
    def __init__(self):
        self._running = False
        self._exit_prompt = None
        self._editor = None
        data = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "TimelineAnalyzer"
        self._script_file = Path(os.environ.get("APPDATA") or data) / "TimelineAnalyzer.js"
        try:
            self._script_source = self._script_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            self._script_source = ""
        self._cache = Cache(data / "cache")
        self._report_path = ""
        super().__init__()
        self.protocol("WM_DELETE_WINDOW", self._request_exit)
        restored = self._cache.restore()
        if restored:
            self.an, self._report_path = restored
            self.cur_path = self._report_path
            self.path_var.set(self._report_path)
            if Path(self._report_path).is_file():
                self.btn_run.configure(state="normal")
            self.status.set(self.tr("已恢复上次分析"))
            self.pb["value"] = 100
            self.render_all()

    def _build(self):
        super()._build()
        ttk.Button(self.btn_help.master, text="JS", width=4, command=self._edit_script).pack(side="right", padx=4)

    def tr(self, text):
        return script_rules.ui_text(self.lang, text, super().tr(text))

    def show_notice(self):
        window = super().show_notice()
        ttk.Button(window, text=self.tr("第三方许可"), command=lambda: self._show_license(window)).pack(
            side="bottom", pady=(0, 8))

    def _show_license(self, parent):
        window = tk.Toplevel(parent)
        window.title(self.tr("第三方许可"))
        window.geometry("700x520")
        from tkinter.scrolledtext import ScrolledText
        text = ScrolledText(window, wrap="word", padx=8, pady=8)
        text.pack(fill="both", expand=True, padx=10, pady=10)
        text.insert("end", script_rules.license_text())
        text.configure(state="disabled")
        ttk.Button(window, text=self.tr("关闭"), command=window.destroy).pack(pady=(0, 10))

    def _edit_script(self):
        if self._editor is not None and self._editor.winfo_exists():
            self._editor.lift()
            return
        window = self._editor = tk.Toplevel(self)
        window.title(self.tr("JavaScript 识别脚本"))
        window.geometry("740x480")
        window.transient(self)
        body = ttk.Frame(window, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=self.tr(script_rules.HELP), wraplength=670).pack(anchor="w")
        from tkinter.scrolledtext import ScrolledText
        code = ScrolledText(body, wrap="none", height=12, font=("Consolas", 11))
        code.pack(fill="both", expand=True, pady=8)
        code.insert("end", self._script_source)
        sample = ttk.Entry(body)
        ttk.Label(body, text=self.tr("试运行原文")).pack(anchor="w")
        sample.pack(fill="x")
        output = tk.StringVar()
        ttk.Label(body, textvariable=output, wraplength=670).pack(fill="x", pady=6)
        buttons = ttk.Frame(body)
        buttons.pack(fill="x")

        def example():
            if code.get("1.0", "end-1c").strip() and not messagebox.askyesno(
                    self.tr("填入示例"), self.tr("用示例替换编辑器中的内容？"), parent=window):
                return
            code.delete("1.0", "end")
            code.insert("end", script_rules.EXAMPLE)
            sample.delete(0, "end")
            sample.insert(0, "自定义：边境节庆")

        def run(save=False):
            source = code.get("1.0", "end-1c")
            try:
                if source.strip():
                    if save:
                        with script_rules.Recognizer(source):
                            pass
                    else:
                        output.set(script_rules.test(source, sample.get()))
                if save:
                    self._script_file.parent.mkdir(parents=True, exist_ok=True)
                    temporary = self._script_file.with_suffix(".js.tmp")
                    temporary.write_text(source, encoding="utf-8")
                    temporary.replace(self._script_file)
                    self._script_source = source
                    window.destroy()
                elif not source.strip():
                    output.set("null")
            except (OSError, script_rules.ScriptError) as exc:
                output.set(str(exc))

        ttk.Button(buttons, text=self.tr("填入示例"), command=example).pack(side="left")
        ttk.Button(buttons, text=self.tr("试运行"), command=run).pack(side="left", padx=6)
        ttk.Button(buttons, text=self.tr("保存"), command=lambda: run(True)).pack(side="right")
        ttk.Button(buttons, text=self.tr("关闭"), command=window.destroy).pack(side="right", padx=6)

    def start(self):
        if self._running:
            return
        path = self.path_var.get()
        if not Path(path).is_file():
            messagebox.showwarning(self.tr("提示"), self.tr("请先选择有效的 txt 文件"), parent=self)
            return
        source = self._script_source
        cache = self._cache
        messages = queue.SimpleQueue()
        self._running = True
        self.btn_run.configure(state="disabled")
        self.status.set(self.tr("正在解析…"))
        self.pb["value"] = 0

        def worker():
            candidate = None
            try:
                candidate = cache.new()
                engine = script_rules.Recognizer(source) if source.strip() else nullcontext()
                with engine as recognize:
                    candidate.run(path, progress=lambda lines: messages.put(("progress", lines)),
                                  recognizer=recognize)
                candidate.events.save(candidate, path)
                messages.put(("done", candidate))
            except Exception as exc:
                if candidate:
                    candidate.events.close(delete=True)
                messages.put(("error", str(exc)))

        def poll():
            try:
                while True:
                    event, payload = messages.get_nowait()
                    if event == "progress":
                        self.pb["value"] = min(95, payload / 9000)
                        self.status.set(self.tr("已读 %s 行…") % format(payload, ","))
                        continue
                    self._running = False
                    self.btn_run.configure(state="normal")
                    if event == "error":
                        self.pb["value"] = 100 if self.an else 0
                        self.status.set(self.tr("解析失败"))
                        messagebox.showerror(self.tr("解析失败"), payload, parent=self)
                        return
                    if self.an and hasattr(self.an.events, "close"):
                        for dialog in self.winfo_children():
                            if getattr(dialog, "_timeline_raw_view", False):
                                dialog.destroy()
                        self.an.events.close()
                    self.an = payload
                    self._report_path = path
                    self._done(True)
                    return
            except queue.Empty:
                self.after(75, poll)

        threading.Thread(target=worker, daemon=True).start()
        self.after(75, poll)

    def summary(self):
        displayed = self.path_var.get()
        basename = Path(self._report_path or displayed).name
        measure = tkfont.nametofont("TkDefaultFont").measure
        self.path_var.set(middle_ellipsis(basename, max(200, self.txt.winfo_width() - 80), measure))
        try:
            return super().summary()
        finally:
            self.path_var.set(displayed)

    def _request_exit(self):
        if self._running:
            messagebox.showinfo(self.tr("退出"), self.tr("正在处理，请稍候。"), parent=self)
            return
        if self._exit_prompt is not None and self._exit_prompt.winfo_exists():
            self._exit_prompt.lift()
            return
        if not self._cache.has_reports():
            self._finish_exit(False)
            return
        window = self._exit_prompt = tk.Toplevel(self)
        window.title(self.tr("退出"))
        window.transient(self)
        window.resizable(False, False)
        ttk.Label(window, text=self.tr("清理缓存后，下次打开需要重新分析才能查看结果和原文。"),
                  wraplength=400, padding=16).pack()
        bar = ttk.Frame(window, padding=(12, 0, 12, 12))
        bar.pack(fill="x")
        ttk.Button(bar, text=self.tr("取消"), command=window.destroy).pack(side="left")
        ttk.Button(bar, text=self.tr("清理并退出"), command=lambda: self._finish_exit(True)).pack(side="right")
        ttk.Button(bar, text=self.tr("保留并退出"), command=lambda: self._finish_exit(None)).pack(side="right", padx=6)
        window.grab_set()

    def _finish_exit(self, cleanup):
        if self.an and hasattr(self.an.events, "close"):
            self.an.events.close()
            self.an = None
        if cleanup is not None:
            try:
                self._cache.cleanup(cleanup)
            except OSError as exc:
                self.status.set(self.tr("无法完整清理缓存"))
                messagebox.showwarning(self.tr("无法完整清理缓存"), str(exc), parent=self)
        self.destroy()
