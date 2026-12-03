# -*- coding: utf-8 -*-
"""
================================================================================
[DESKTOP-ONLY / 不可同步到移动端 (Android / iOS)]
================================================================================
本模块参照 BannerlordLiveMonitor.exe 实现桌面端本地 AI 接入与遥测探针能力：
  1. 本地自动原子刷新 AI 遥测快照文件（latest_snapshot.json / latest_report.md），
     供 Antigravity / 本地 Agent / MCP / 脚本免导出直接读取；
  2. 本机只读 HTTP JSON API（默认关闭，用户主动勾选开启，仅监听 127.0.0.1:18766，
     禁用跨域 CORS 防止网页脚本窥探，并自带 /api/openapi.json 供外部 AI 客户端接入）；
  3. 一键复制去噪后的 AI 简报到剪贴板。

注意：由于移动端（Android / iOS）存在应用沙盒路径隔离与后台监听本地端口限制，
      本模块【不可同步到移动端】！移动端如需调用 AI，请同步 ai_api_client.py。
================================================================================
"""

from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from urllib.parse import parse_qs, urlparse


BRIDGE_VERSION = "1.0"
DEFAULT_API_PORT = 18766
UI_FONT = os.environ.get("TIMELINE_UI_FONT") or "Microsoft YaHei UI"
MONO_FONT = os.environ.get("TIMELINE_MONO_FONT") or "Consolas"


def get_telemetry_dir():
    """[DESKTOP-ONLY / 不可同步到移动端] Return local telemetry export directory."""
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "TimelineAnalyzer" / "ai_bridge"
    return base


def _atomic_write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def build_default_mode_snapshot(app_instance):
    """Build structured JSON snapshot & Markdown report from default TimelineAnalyzer mode."""
    an = getattr(app_instance, "an", None)
    if an is None:
        return (
            {
                "schema_version": BRIDGE_VERSION,
                "game": "default",
                "has_data": False,
                "updated_at": datetime.now().isoformat(timespec="seconds"),
            },
            "# TimelineAnalyzer 默认模式\n\n（尚未分析日志文件）\n",
        )

    ents = list(an.ents.values())
    alive = sum(1 for e in ents if an.lifecycle(e)["alive"])
    top_dur = sorted(an.entities_dur(), key=lambda x: -x[1])[:15] if hasattr(an, "entities_dur") else []
    snap = {
        "schema_version": BRIDGE_VERSION,
        "game": "default",
        "has_data": True,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": os.path.basename(getattr(app_instance, "cur_path", "") or ""),
        "stats": {
            "log_lang": getattr(an, "log_lang", "zh"),
            "lines": an.lines,
            "headers": an.headers,
            "min_year": an.min_year,
            "max_year": an.max_year,
            "total_events": an.total,
            "unknown_events": an.unknown,
            "entities_total": len(ents),
            "entities_alive": alive,
            "deaths_total": sum(len(e.deaths) for e in ents),
            "restorations_total": len(getattr(app_instance, "rows_rest", []) or []),
        },
        "top_categories": sorted(an.cat_count.items(), key=lambda kv: -kv[1])[:25],
        "longest_lived_entities": [{"name": n, "years": d} for n, d in top_dur],
    }

    report_txt = ""
    try:
        report_txt = app_instance.txt.get("1.0", "end-1c")
    except Exception:
        report_txt = ""
    if not report_txt.strip():
        report_txt = f"# TimelineAnalyzer 默认模式快照\n- 事件总数：{an.total}\n- 实体总数：{len(ents)}\n"
    return snap, report_txt


class DesktopAiBridge:
    """
    [DESKTOP-ONLY / 不可同步到移动端]
    Manages local file telemetry snapshots + opt-in localhost-only HTTP JSON API
    (mirroring BannerlordLiveMonitor.exe's AI Bridge architecture).
    """

    def __init__(self, app_instance, port=DEFAULT_API_PORT):
        self._app = app_instance
        self._port = port
        self._lock = threading.Lock()
        self._telemetry_dir = get_telemetry_dir()
        self.snapshot_path = self._telemetry_dir / "latest_snapshot.json"
        self.report_path = self._telemetry_dir / "latest_report.md"

        self._cached_mode = "default"
        self._cached_snapshot = {
            "schema_version": BRIDGE_VERSION,
            "game": "default",
            "has_data": False,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }
        self._cached_report = "# TimelineAnalyzer AI Bridge\n\n尚未加载任何分析结果。\n"

        self._server = None
        self._thread = None
        self._http_running = False
        self._http_status = "已关闭（默认安全模式：如需外部工具调用，可点击开启本机 HTTP API）"

    @property
    def http_running(self):
        return self._http_running

    @property
    def http_status(self):
        return self._http_status

    @property
    def port(self):
        return self._port

    def publish_current_state(self):
        """Refresh cached snapshot/report from active mode and atomically write telemetry files."""
        mode = getattr(self._app, "_game_mode", "default")
        if mode == "bannerlord":
            panel = getattr(self._app, "_bl_panel", None)
            an = getattr(panel, "an", None) if panel is not None else None
            if an is not None:
                snap = an.to_ai_snapshot()
                snap["schema_version"] = BRIDGE_VERSION
                snap["has_data"] = True
                snap["updated_at"] = datetime.now().isoformat(timespec="seconds")
                report = an.build_summary_report()
            else:
                snap = {
                    "schema_version": BRIDGE_VERSION,
                    "game": "bannerlord",
                    "has_data": False,
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                }
                report = "# 骑马与砍杀二模式\n\n（尚未分析编年史文件）\n"
        else:
            snap, report = build_default_mode_snapshot(self._app)

        snap_json = json.dumps(snap, ensure_ascii=False, indent=2)
        with self._lock:
            self._cached_mode = mode
            self._cached_snapshot = snap
            self._cached_report = report

        try:
            _atomic_write_text(self.snapshot_path, snap_json)
            _atomic_write_text(self.report_path, report)
        except Exception:
            pass
        return snap, report

    def get_cached_bundle(self):
        with self._lock:
            return self._cached_mode, dict(self._cached_snapshot), self._cached_report

    def start_http_api(self):
        """[DESKTOP-ONLY / 不可同步到移动端] Start read-only loopback HTTP API on 127.0.0.1."""
        if self._http_running:
            return True, self._http_status

        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def _send(self, code, body_bytes, content_type="application/json; charset=utf-8"):
                # Intentionally NO Access-Control-Allow-Origin: * header (matches BannerlordLiveMonitor security policy)
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body_bytes)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body_bytes)

            def do_GET(self):
                parsed = urlparse(self.path)
                route = parsed.path.rstrip("/") or "/api/health"
                qs = parse_qs(parsed.query)
                try:
                    code, ctype, payload = bridge._handle_route(route, qs)
                    if isinstance(payload, (dict, list)):
                        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                    else:
                        data = str(payload).encode("utf-8")
                    self._send(code, data, ctype)
                except Exception as exc:
                    err = json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8")
                    self._send(500, err)

        try:
            self._server = ThreadingHTTPServer(("127.0.0.1", self._port), Handler)
            self._http_running = True
            self._http_status = f"运行中：http://127.0.0.1:{self._port}/ （仅本机只读，已禁用跨域 CORS）"
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True, name="TimelineAnalyzer.AiHttpApi")
            self._thread.start()
            return True, self._http_status
        except Exception as exc:
            self._http_running = False
            self._server = None
            self._http_status = f"启动失败（端口 {self._port} 不可用：{exc}；本地遥测文件仍正常工作）"
            return False, self._http_status

    def stop_http_api(self):
        self._http_running = False
        srv = self._server
        self._server = None
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        self._http_status = "已关闭（默认安全模式：如需外部工具调用，可勾选开启本机 HTTP API）"

    def _get_bl_analysis(self):
        panel = getattr(self._app, "_bl_panel", None)
        return getattr(panel, "an", None) if panel is not None else None

    def _handle_route(self, route, qs):
        mode, snap, report = self.get_cached_bundle()
        endpoints = [
            "/api/health",
            "/api/snapshot",
            "/api/report",
            "/api/wars",
            "/api/battles",
            "/api/settlements",
            "/api/kingdoms",
            "/api/events",
            "/api/openapi.json",
        ]
        if route in ("", "/api/health"):
            return 200, "application/json; charset=utf-8", {
                "ok": True,
                "version": BRIDGE_VERSION,
                "mode": mode,
                "has_data": bool(snap.get("has_data")),
                "telemetry_json": str(self.snapshot_path),
                "telemetry_md": str(self.report_path),
                "endpoints": endpoints,
            }
        if route == "/api/snapshot":
            return 200, "application/json; charset=utf-8", snap
        if route == "/api/report":
            return 200, "text/markdown; charset=utf-8", report
        if route == "/api/openapi.json":
            return 200, "application/json; charset=utf-8", self._build_openapi_spec()

        # Bannerlord structured query endpoints
        bl = self._get_bl_analysis()
        if route in ("/api/wars", "/api/battles", "/api/settlements", "/api/kingdoms", "/api/events"):
            if bl is None:
                return 200, "application/json; charset=utf-8", {
                    "ok": False,
                    "error": "尚未在「骑马与砍杀二」模式下分析编年史文件",
                }
            limit = int((qs.get("limit") or ["100"])[0])
            limit = max(1, min(1000, limit))
            if route == "/api/wars":
                only_active = (qs.get("active") or ["0"])[0] in ("1", "true", "yes")
                fac = (qs.get("faction") or [""])[0].strip().lower()
                items = [
                    w for w in bl._war_meta
                    if (not only_active or w["at_war"])
                    and (not fac or fac in (w["f1"] + " " + w["f2"]).lower())
                ]
                return 200, "application/json; charset=utf-8", {"ok": True, "count": len(items), "wars": items[:limit]}

            if route == "/api/battles":
                fac = (qs.get("faction") or [""])[0].strip().lower()
                siege_only = (qs.get("siege") or ["0"])[0] in ("1", "true", "yes")
                items = [
                    b for b in bl.battles
                    if (not siege_only or "siege" in (b.get("type") or ""))
                    and (not fac or fac in ((b.get("atk_faction") or "") + " " + (b.get("def_faction") or "") + " " + (b.get("settlement") or "")).lower())
                ]
                items.sort(key=lambda b: (-((b.get("atk_cas") or 0) + (b.get("def_cas") or 0)), -(b.get("day") or 0)))
                return 200, "application/json; charset=utf-8", {"ok": True, "count": len(items), "battles": items[:limit]}

            if route == "/api/settlements":
                name = (qs.get("name") or [""])[0].strip()
                if name:
                    return 200, "application/json; charset=utf-8", {
                        "ok": True,
                        "settlement": name,
                        "timeline": bl.get_settlement_timeline(name),
                    }
                return 200, "application/json; charset=utf-8", {"ok": True, "count": len(bl.settlements), "settlements": bl.settlements[:limit]}

            if route == "/api/kingdoms":
                name = (qs.get("name") or [""])[0].strip()
                if name:
                    return 200, "application/json; charset=utf-8", {
                        "ok": True,
                        "kingdom": name,
                        "timeline": bl.get_kingdom_timeline(name),
                    }
                return 200, "application/json; charset=utf-8", {"ok": True, "count": len(bl.kingdoms), "kingdoms": bl.kingdoms[:limit]}

            if route == "/api/events":
                cat = (qs.get("cat") or [""])[0].strip().upper()
                q = (qs.get("q") or [""])[0].strip().lower()
                items = [
                    e for e in reversed(bl.events)
                    if (not cat or (e.get("cat") or "").upper() == cat)
                    and (not q or q in json.dumps(e, ensure_ascii=False).lower())
                ]
                return 200, "application/json; charset=utf-8", {"ok": True, "count": len(items), "events": items[:limit]}

        return 404, "application/json; charset=utf-8", {"ok": False, "error": "Not Found", "endpoints": endpoints}

    def _build_openapi_spec(self):
        return {
            "openapi": "3.0.1",
            "info": {"title": "TimelineAnalyzer / Bannerlord Chronicle AI Bridge API", "version": BRIDGE_VERSION},
            "servers": [{"url": f"http://127.0.0.1:{self._port}"}],
            "paths": {
                "/api/health": {"get": {"operationId": "getHealth", "summary": "Bridge health, active game mode, telemetry paths", "responses": {"200": {"description": "OK"}}}},
                "/api/snapshot": {"get": {"operationId": "getSnapshot", "summary": "Full structured JSON snapshot of current analysis (default or Bannerlord)", "responses": {"200": {"description": "JSON snapshot"}}}},
                "/api/report": {"get": {"operationId": "getReport", "summary": "Clean Markdown chronicle summary ready for LLM ingestion", "responses": {"200": {"description": "Markdown text"}}}},
                "/api/wars": {"get": {"operationId": "getBannerlordWars", "summary": "Query Bannerlord war ledgers (?active=1&faction=...)", "responses": {"200": {"description": "Wars list"}}}},
                "/api/battles": {"get": {"operationId": "getBannerlordBattles", "summary": "Query Bannerlord key battles (?siege=1&faction=...&limit=50)", "responses": {"200": {"description": "Battles list"}}}},
                "/api/settlements": {"get": {"operationId": "getBannerlordSettlements", "summary": "Query settlements or a settlement's capture history (?name=...)", "responses": {"200": {"description": "Settlements"}}}},
                "/api/kingdoms": {"get": {"operationId": "getBannerlordKingdoms", "summary": "Query kingdoms or a kingdom's timeline (?name=...)", "responses": {"200": {"description": "Kingdoms"}}}},
                "/api/events": {"get": {"operationId": "getBannerlordEvents", "summary": "Query structured chronicle events (?cat=FIEF_CAPTURE&q=...&limit=100)", "responses": {"200": {"description": "Events"}}}},
            },
        }

    def copy_ai_bundle_to_clipboard(self, parent):
        self.publish_current_state()
        _, _, report = self.get_cached_bundle()
        parent.clipboard_clear()
        parent.clipboard_append(report)
        messagebox.showinfo(
            "已复制到剪贴板",
            "已将去噪后的结构化战史/分析简报复制到剪贴板！\n\n"
            f"同时本地 AI（如 Antigravity）可直接读取：\n{self.report_path}\n{self.snapshot_path}",
            parent=parent,
        )

    def open_bridge_dialog(self, parent):
        """[DESKTOP-ONLY / 不可同步到移动端] Show local AI telemetry & HTTP API control panel."""
        self.publish_current_state()
        w = tk.Toplevel(parent)
        w.title("AI 接入接口 · 本机遥测与 HTTP API（仅桌面端）")
        w.geometry("760x500")
        w.transient(parent)

        top = ttk.Frame(w, padding=(12, 10))
        top.pack(fill="x")

        http_var = tk.BooleanVar(value=self._http_running)

        def toggle_http():
            if http_var.get():
                ok, _ = self.start_http_api()
                if not ok:
                    http_var.set(False)
            else:
                self.stop_http_api()
            refresh_text()

        ttk.Checkbutton(
            top,
            text=f"开启本机只读 HTTP API（http://127.0.0.1:{self._port}/，默认关闭）",
            variable=http_var,
            command=toggle_http,
        ).pack(side="left")

        ttk.Button(top, text="一键复制 AI 简报", command=lambda: self.copy_ai_bundle_to_clipboard(w)).pack(side="right")
        ttk.Button(top, text="打开遥测目录", command=lambda: self._open_telemetry_folder(w)).pack(side="right", padx=6)

        tx = tk.Text(w, wrap="word", font=(MONO_FONT, 10), padx=12, pady=10, bg="#14171c", fg="#dce3ec", relief="flat")
        sb = ttk.Scrollbar(w, command=tx.yview)
        tx.configure(yscrollcommand=sb.set)
        tx.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=(0, 12))
        sb.pack(side="right", fill="y", padx=(0, 12), pady=(0, 12))

        def refresh_text():
            mode, snap, _ = self.get_cached_bundle()
            lines = [
                "========== AI 接入接口总览（桌面端专属 / 不可同步到移动端） ==========",
                f"当前识别模式：{mode}    数据状态：{'已加载' if snap.get('has_data') else '尚未分析文件'}",
                "",
                "1. 【本地自动遥测文件】（推荐给 Antigravity / 本地 Agent / 脚本免导出直接读取）",
                f"   • 结构化 JSON ：{self.snapshot_path}",
                f"   • 精简 MD 报告：{self.report_path}",
                "   每次分析完成后自动原子更新，零阻塞、不产生半截文件。",
                "",
                "2. 【本机只读 HTTP JSON API】（预留给 MCP / ChatGPT Custom Action / 自动化脚本）",
                f"   • 服务状态：{self._http_status}",
                f"   • 健康检查：GET http://127.0.0.1:{self._port}/api/health",
                f"   • 完整JSON：GET http://127.0.0.1:{self._port}/api/snapshot",
                f"   • 战史报告：GET http://127.0.0.1:{self._port}/api/report",
                f"   • 战争查询：GET http://127.0.0.1:{self._port}/api/wars?active=1",
                f"   • 战役查询：GET http://127.0.0.1:{self._port}/api/battles?siege=1&limit=50",
                f"   • 城池历史：GET http://127.0.0.1:{self._port}/api/settlements?name=奥尼拉",
                f"   • 王国年表：GET http://127.0.0.1:{self._port}/api/kingdoms?name=南帝国",
                f"   • 事件检索：GET http://127.0.0.1:{self._port}/api/events?cat=HERO_EXECUTED&limit=50",
                f"   • OpenAPI ：GET http://127.0.0.1:{self._port}/api/openapi.json",
                "",
                "3. 【跨平台外部大模型 API 直连】（见主界面「AI 执笔 / API」按钮）",
                "   • ai_api_client.py 采用纯标准 OpenAI Chat Completions 协议，已标记【可同步到移动端】。",
            ]
            tx.configure(state="normal")
            tx.delete("1.0", "end")
            tx.insert("end", "\n".join(lines))
            tx.configure(state="disabled")

        refresh_text()

    def _open_telemetry_folder(self, parent):
        self._telemetry_dir.mkdir(parents=True, exist_ok=True)
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(self._telemetry_dir))
            else:
                import subprocess, sys as _sys
                subprocess.Popen(["open" if _sys.platform == "darwin" else "xdg-open", str(self._telemetry_dir)])
        except Exception as exc:
            messagebox.showinfo("遥测目录", f"{self._telemetry_dir}\n({exc})", parent=parent)
