# TimelineAnalyzer

Multi-platform chronicle / history timeline analyzer (Windows, Linux, Android, iOS).

- `desktop-windows/`: Windows desktop application (Python / Tkinter)
- `desktop-linux/`: Linux desktop application & packaging scripts
- `android/`: Android application
- `ios/`: iOS application

## License

[MIT](./LICENSE)


## 变更记录（2026-12-26）

- **`desktop-windows/app_fast.py`**：大正则索引改用前瞻重叠匹配 `(?=(...))`，修复中文部分重叠词（如 `攻占/占领`、`继承权内战/内战爆发`、`成功独立/独立建国`）漏检问题。
- **`desktop-windows/core_patch.py`**：`repair_unmatched()` 同步扣减 `self.unknown` 计数，并在写入 `【原文残缺】` 前保留实体既有的 `killer`。
- **`desktop-windows/em2026_mode.py` & `ai_api_client.py`**：CSV 导出接入 `export_guard._safe()` 防公式注入；修复裸域名 `base_url` 补全 `/v1/chat/completions` 分支。
- 移除仓库中误跟踪的 `desktop-windows/app.py.bak` 与 `desktop-windows/app_fast.py.bak`。
