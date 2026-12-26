# -*- coding: utf-8 -*-
"""
================================================================================
[CROSS-PLATFORM / 可同步到移动端 (Windows / Linux / Android / iOS)]
================================================================================
跨平台外部大模型 API 直连接口模块（OpenAI Chat Completions 兼容协议）：
  - 核心网络与 Prompt 构造层仅依赖纯标准 HTTPS POST + JSON，不依赖任何桌面文件路径
    或本机监听端口，可直接同步到 Android / iOS / Linux 客户端！
  - 天然兼容：OpenAI / DeepSeek / 通义千问(DashScope) / 硅基流动 / 豆包 / 任何
    OpenAI 兼容中转站 / 本机 Ollama（/v1/chat/completions）。
  - 自动识别 `FILE_RECREATED` 续录元数据，避免大模型误将用户外部清理误判为程序丢数据。

说明：文件底部的 `open_ai_api_dialog` 仅为 Windows/Linux Tkinter 界面壳，
      移动端同步时只需移植上半部分纯协议核心（AiApiConfig / build_analysis_messages /
      call_chat_completions / test_api_connection）即可。
================================================================================
"""

from dataclasses import asdict, dataclass
import base64
import json
import os
from pathlib import Path
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_OBF_PREFIX = "obf1:"
_OBF_MASK = b"HullCityTimelineAnalyzer#2026!KeyMask"


def obfuscate_api_key(plain: str) -> str:
    """Lightweight local obfuscation so API keys are never stored in plaintext on disk."""
    raw = (plain or "").strip()
    if not raw:
        return ""
    if raw.startswith(_OBF_PREFIX):
        return raw
    data = raw.encode("utf-8")
    xored = bytes(b ^ _OBF_MASK[i % len(_OBF_MASK)] for i, b in enumerate(data))
    return _OBF_PREFIX + base64.b64encode(xored).decode("ascii")


def deobfuscate_api_key(stored: str) -> str:
    """Decode obfuscated API key (transparently supports legacy plaintext keys)."""
    raw = (stored or "").strip()
    if not raw:
        return ""
    if not raw.startswith(_OBF_PREFIX):
        return raw
    try:
        xored = base64.b64decode(raw[len(_OBF_PREFIX):].encode("ascii"))
        plain = bytes(b ^ _OBF_MASK[i % len(_OBF_MASK)] for i, b in enumerate(xored))
        return plain.decode("utf-8")
    except Exception:
        return ""


# [CROSS-PLATFORM / 可同步到移动端] 通用内置提示词预设
PRESET_PROMPTS = {
    "《史记》风卡拉迪亚通史": (
        "请根据提供的战史数据，用半文半白、类似《史记》/《资治通鉴》的史家笔法，"
        "撰写一篇结构严谨的编年史通史：分为「天下大势」「核心血战纪实」「名城兴替」「英烈与斩首录」「主角列传」五个章节，"
        "严禁编造数据中不存在的城池、人名或数字。"
    ),
    "当前战局深度战略推演": (
        "请作为军事参谋，深度分析当前正在进行的每一场战争：对比双方伤亡、攻城战绩、军力与多线作战压力，"
        "指出当前最危险的战线、最值得优先夺取的战略要地，以及给主角家族的下一步具体作战与外交建议。"
    ),
    "最惨烈战争与转折点复盘": (
        "请从数据中挑出伤亡最惨重、影响最深远的 2~3 场战争或关键战役，逐场复盘其起因、转折点、双方伤亡交换比、"
        "城池得失以及对后续大陆格局的连锁影响。"
    ),
    "列强兴衰与政治风波总结": (
        "请总结各大王国的兴衰轨迹（含已覆灭王国与豪门叛逃/城池叛乱），点评谁是当前卡拉迪亚真正霸主、"
        "谁已显露颓势，并梳理斩首/战死领主事件背后的派系恩怨。"
    ),
    "自由提问（在下方输入你的问题）": "",
}


@dataclass
class AiApiConfig:
    """[CROSS-PLATFORM / 可同步到移动端] OpenAI-compatible external AI API configuration."""
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    temperature: float = 0.6
    max_tokens: int = 2400
    timeout: int = 90

    def normalized_endpoint(self) -> str:
        url = (self.base_url or "").strip().rstrip("/")
        if not url:
            raise ValueError("API Base URL 不能为空")
        if url.endswith("/chat/completions"):
            return url
        if url.endswith("/v1") or url.endswith("/v1beta") or url.endswith("/openai"):
            return url + "/chat/completions"
        return url + "/v1/chat/completions"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AiApiConfig":
        if not isinstance(data, dict):
            return cls()
        return cls(
            base_url=str(data.get("base_url") or cls.base_url),
            api_key=deobfuscate_api_key(str(data.get("api_key") or "")),
            model=str(data.get("model") or cls.model),
            temperature=float(data.get("temperature", cls.temperature)),
            max_tokens=int(data.get("max_tokens", cls.max_tokens)),
            timeout=int(data.get("timeout", cls.timeout)),
        )


def _default_config_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home()) / "TimelineAnalyzer"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "timeline-analyzer"
    return base / "ai_api_config.json"


def load_api_config(path: Path = None) -> AiApiConfig:
    """[CROSS-PLATFORM / 可同步到移动端] Load persisted API config."""
    p = Path(path) if path else _default_config_path()
    try:
        if p.is_file():
            return AiApiConfig.from_dict(json.loads(p.read_text(encoding="utf-8")))
    except Exception:
        pass
    return AiApiConfig()


def save_api_config(cfg: AiApiConfig, path: Path = None):
    """[CROSS-PLATFORM / 可同步到移动端] Persist API config locally with obfuscated API key."""
    p = Path(path) if path else _default_config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = cfg.to_dict()
    payload["api_key"] = obfuscate_api_key(payload.get("api_key") or "")
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def build_analysis_messages(report_text: str, snapshot_dict: dict, game_mode: str, user_question: str) -> list:
    """
    [CROSS-PLATFORM / 可同步到移动端]
    Build structured chat messages feeding high-purity chronicle facts to any LLM.
    Automatically injects FILE_RECREATED continuity guidance if present.
    """
    mode_label = "《骑马与砍杀2：霸主》" if game_mode == "bannerlord" else "历史模拟类游戏"
    recreated_notices = []
    if isinstance(snapshot_dict, dict):
        recreated_notices = snapshot_dict.get("file_recreated_notices") or []

    continuity_note = ""
    if recreated_notices:
        last_dt = recreated_notices[-1].get("date") or "未知时间"
        continuity_note = (
            f"\n特别说明：数据中包含 FILE_RECREATED 元数据（续录时间：{last_dt}），"
            "表示此前外部日志文件被用户手动清理或移动，并非程序故障丢数据，请在综述中如实注明即可。"
        )

    sys_prompt = (
        f"你是一位精通{mode_label}的资深史官与军事战略分析师。"
        "下面提供的是由游戏 Mod 与分析工具直接提取的高精度结构化史料与战史摘要。"
        "要求：\n"
        "1. 严格忠实于给定数据，绝不凭空编造未出现的城池、人物、战役或伤亡数字；\n"
        "2. 重点突出具体战争进程、伤亡交换、攻城夺地、领主生死/处决与大国兴衰因果；若数据中包含阵前单挑、战前祭旗、威慑迫降/献城、城池公开处决、钦差奇袭克城或营啸兵变等特色史实，请自然融入叙述；\n"
        "3. 输出结构清晰、使用 Markdown 排版，兼顾可读性与数据准确度。"
        + continuity_note
    )

    # Keep context compact & high-signal for all model context sizes
    trimmed_report = (report_text or "").strip()
    if len(trimmed_report) > 18000:
        trimmed_report = trimmed_report[:18000] + "\n...（报告过长已自动截断）"

    compact_json = ""
    if isinstance(snapshot_dict, dict) and snapshot_dict.get("has_data"):
        slim = {
            "game": snapshot_dict.get("game"),
            "meta": snapshot_dict.get("meta"),
            "counts": snapshot_dict.get("counts"),
            "active_wars": (snapshot_dict.get("active_wars") or [])[:12],
            "top_battles": (snapshot_dict.get("top_battles") or [])[:15],
            "top_executioners": snapshot_dict.get("top_executioners"),
            "top_battle_killers": snapshot_dict.get("top_battle_killers"),
            "contested_settlements": (snapshot_dict.get("contested_settlements") or [])[:12],
            "mod_highlights": (snapshot_dict.get("mod_highlights") or [])[-20:],
        }
        compact_json = json.dumps(slim, ensure_ascii=False)
        if len(compact_json) > 12000:
            compact_json = compact_json[:12000] + "..."

    user_content = (
        f"【分析需求】\n{user_question.strip() or PRESET_PROMPTS['《史记》风卡拉迪亚通史']}\n\n"
        f"【工具提炼的战史摘要】\n{trimmed_report}\n"
    )
    if compact_json:
        user_content += f"\n【关键结构化 JSON 补充】\n```json\n{compact_json}\n```\n"

    return [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_content},
    ]


def call_chat_completions(cfg: AiApiConfig, messages: list) -> dict:
    """
    [CROSS-PLATFORM / 可同步到移动端]
    Invoke an OpenAI-compatible `/v1/chat/completions` endpoint using only Python stdlib.
    Returns dict: {ok, content, model, usage, elapsed_sec, error}.
    """
    t0 = time.time()
    endpoint = cfg.normalized_endpoint()
    payload = {
        "model": (cfg.model or "").strip() or "gpt-4o-mini",
        "messages": messages,
        "temperature": float(cfg.temperature),
        "max_tokens": int(cfg.max_tokens),
        "stream": False,
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if (cfg.api_key or "").strip():
        headers["Authorization"] = f"Bearer {cfg.api_key.strip()}"

    req = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urlopen(req, timeout=max(5, int(cfg.timeout))) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            choices = data.get("choices") or []
            if not choices:
                return {"ok": False, "error": f"接口返回为空：{raw[:300]}", "elapsed_sec": round(time.time() - t0, 2)}
            msg = choices[0].get("message") or {}
            content = msg.get("content") or ""
            return {
                "ok": True,
                "content": content,
                "model": data.get("model") or payload["model"],
                "usage": data.get("usage") or {},
                "elapsed_sec": round(time.time() - t0, 2),
            }
    except HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            pass
        return {
            "ok": False,
            "error": f"HTTP {exc.code} {exc.reason}: {err_body}",
            "elapsed_sec": round(time.time() - t0, 2),
        }
    except URLError as exc:
        return {"ok": False, "error": f"网络连接失败：{exc.reason}", "elapsed_sec": round(time.time() - t0, 2)}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "elapsed_sec": round(time.time() - t0, 2)}


def test_api_connection(cfg: AiApiConfig) -> dict:
    """[CROSS-PLATFORM / 可同步到移动端] Minimal health ping via chat completions."""
    ping_cfg = AiApiConfig(
        base_url=cfg.base_url,
        api_key=cfg.api_key,
        model=cfg.model,
        temperature=0.0,
        max_tokens=16,
        timeout=min(25, max(5, int(cfg.timeout))),
    )
    return call_chat_completions(ping_cfg, [{"role": "user", "content": "Reply with OK only."}])


# =====================================================================
# Desktop Tkinter UI Wrapper (UI shell only; mobile apps call core above directly)
# =====================================================================
def open_ai_api_dialog(parent, get_bundle_callable):
    """Desktop Tkinter dialog for configuring and invoking the cross-platform AI API client."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    ui_font = os.environ.get("TIMELINE_UI_FONT") or "Microsoft YaHei UI"
    cfg = load_api_config()

    w = tk.Toplevel(parent)
    w.title("AI 执笔与外部大模型 API（跨平台协议 · 可同步到移动端）")
    w.geometry("860x660")
    w.transient(parent)

    # 1. API Config Form
    frm_cfg = ttk.LabelFrame(w, text="外部大模型 API 配置（OpenAI Chat Completions 兼容接口）", padding=8)
    frm_cfg.pack(fill="x", padx=10, pady=(8, 4))

    v_url = tk.StringVar(value=cfg.base_url)
    v_key = tk.StringVar(value=cfg.api_key)
    v_model = tk.StringVar(value=cfg.model)
    v_temp = tk.StringVar(value=str(cfg.temperature))
    v_max = tk.StringVar(value=str(cfg.max_tokens))

    row1 = ttk.Frame(frm_cfg)
    row1.pack(fill="x", pady=2)
    ttk.Label(row1, text="Base URL:", width=10).pack(side="left")
    ttk.Entry(row1, textvariable=v_url, width=42).pack(side="left", padx=(0, 10))
    ttk.Label(row1, text="Model:", width=7).pack(side="left")
    ttk.Entry(row1, textvariable=v_model, width=22).pack(side="left")

    row2 = ttk.Frame(frm_cfg)
    row2.pack(fill="x", pady=2)
    ttk.Label(row2, text="API Key:", width=10).pack(side="left")
    ttk.Entry(row2, textvariable=v_key, show="*", width=42).pack(side="left", padx=(0, 10))
    ttk.Label(row2, text="Temp:", width=6).pack(side="left")
    ttk.Entry(row2, textvariable=v_temp, width=6).pack(side="left", padx=(0, 8))
    ttk.Label(row2, text="MaxTokens:", width=10).pack(side="left")
    ttk.Entry(row2, textvariable=v_max, width=8).pack(side="left")

    def collect_cfg():
        return AiApiConfig(
            base_url=v_url.get().strip(),
            api_key=v_key.get().strip(),
            model=v_model.get().strip() or "gpt-4o-mini",
            temperature=float(v_temp.get() or 0.6),
            max_tokens=int(v_max.get() or 2400),
            timeout=90,
        )

    row3 = ttk.Frame(frm_cfg)
    row3.pack(fill="x", pady=(4, 0))
    v_status = tk.StringVar(value="支持 OpenAI / DeepSeek / 通义千问 / 硅基流动 / 本机 Ollama 等兼容接口")
    ttk.Label(row3, textvariable=v_status, foreground="#555").pack(side="left")

    def do_save():
        try:
            save_api_config(collect_cfg())
            v_status.set("已保存 API 配置到本机配置文件")
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc), parent=w)

    def do_test():
        try:
            c = collect_cfg()
        except Exception as exc:
            messagebox.showerror("配置无效", str(exc), parent=w)
            return
        v_status.set("正在测试连通性…")

        def worker():
            res = test_api_connection(c)
            if res.get("ok"):
                w.after(0, lambda: v_status.set(f"连接成功！模型 {res.get('model')} ({res.get('elapsed_sec')}s)"))
            else:
                w.after(0, lambda: v_status.set(f"连接失败：{res.get('error')}"))

        threading.Thread(target=worker, daemon=True).start()

    ttk.Button(row3, text="保存配置", command=do_save).pack(side="right")
    ttk.Button(row3, text="测试连接", command=do_test).pack(side="right", padx=6)

    # 2. Prompt area
    frm_p = ttk.LabelFrame(w, text="提问 / 史书体裁指令", padding=8)
    frm_p.pack(fill="x", padx=10, pady=4)
    p_bar = ttk.Frame(frm_p)
    p_bar.pack(fill="x", pady=(0, 4))
    ttk.Label(p_bar, text="预设模板:").pack(side="left")
    v_preset = tk.StringVar(value="《史记》风卡拉迪亚通史")
    cb_preset = ttk.Combobox(p_bar, textvariable=v_preset, values=list(PRESET_PROMPTS.keys()), width=28, state="readonly")
    cb_preset.pack(side="left", padx=6)

    txt_prompt = tk.Text(frm_p, height=3, wrap="word", font=(ui_font, 10))
    txt_prompt.pack(fill="x")
    txt_prompt.insert("end", PRESET_PROMPTS["《史记》风卡拉迪亚通史"])

    def on_preset(_evt=None):
        p_txt = PRESET_PROMPTS.get(v_preset.get(), "")
        txt_prompt.delete("1.0", "end")
        if p_txt:
            txt_prompt.insert("end", p_txt)

    cb_preset.bind("<<ComboboxSelected>>", on_preset)

    # 3. Action bar & output viewer
    act = ttk.Frame(w, padding=(10, 4))
    act.pack(fill="x")
    btn_send = ttk.Button(act, text="发送给 AI 生成战史 / 分析")
    btn_send.pack(side="left")

    frm_out = ttk.LabelFrame(w, text="AI 输出结果", padding=6)
    frm_out.pack(fill="both", expand=True, padx=10, pady=(2, 10))
    txt_out = tk.Text(frm_out, wrap="word", font=(ui_font, 10), padx=8, pady=6)
    sb_out = ttk.Scrollbar(frm_out, command=txt_out.yview)
    txt_out.configure(yscrollcommand=sb_out.set)
    txt_out.pack(side="left", fill="both", expand=True)
    sb_out.pack(side="right", fill="y")

    def do_export_md():
        content = txt_out.get("1.0", "end-1c").strip()
        if not content:
            messagebox.showinfo("提示", "还没有可导出的 AI 生成内容", parent=w)
            return
        p = filedialog.asksaveasfilename(defaultextension=".md", filetypes=[("Markdown 文件", "*.md"), ("文本文件", "*.txt")])
        if p:
            Path(p).write_text(content, encoding="utf-8")
            messagebox.showinfo("完成", f"已保存至：\n{p}", parent=w)

    def do_copy_out():
        content = txt_out.get("1.0", "end-1c").strip()
        if content:
            w.clipboard_clear()
            w.clipboard_append(content)
            v_status.set("已复制 AI 输出到剪贴板")

    ttk.Button(act, text="保存为 Markdown", command=do_export_md).pack(side="right")
    ttk.Button(act, text="复制结果", command=do_copy_out).pack(side="right", padx=6)

    def do_send():
        try:
            c = collect_cfg()
            save_api_config(c)
        except Exception as exc:
            messagebox.showerror("配置无效", str(exc), parent=w)
            return

        mode, snap, report = get_bundle_callable()
        if not snap.get("has_data"):
            messagebox.showwarning("尚未分析文件", "请先在主界面分析一份历史日志或骑砍2编年史文件，再调用 AI 分析。", parent=w)
            return

        question = txt_prompt.get("1.0", "end-1c").strip()
        messages = build_analysis_messages(report, snap, mode, question)
        btn_send.configure(state="disabled")
        v_status.set(f"正在请求 {c.model} 生成战史分析，请稍候…")
        txt_out.delete("1.0", "end")
        txt_out.insert("end", "正在向外部大模型发送结构化战史并等待回复…\n")

        def worker():
            res = call_chat_completions(c, messages)

            def finish():
                btn_send.configure(state="normal")
                txt_out.delete("1.0", "end")
                if res.get("ok"):
                    txt_out.insert("end", res.get("content") or "")
                    usage = res.get("usage") or {}
                    tok = usage.get("total_tokens", "-")
                    v_status.set(f"生成完成！耗时 {res.get('elapsed_sec')}s | 模型 {res.get('model')} | Tokens: {tok}")
                else:
                    txt_out.insert("end", f"调用失败：\n{res.get('error')}")
                    v_status.set("AI 调用失败")

            w.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    btn_send.configure(command=do_send)
