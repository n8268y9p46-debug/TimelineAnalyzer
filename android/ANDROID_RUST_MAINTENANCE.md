# Android 端维护策略说明（Rust 单轨版 · 应用名变更与包名保留）

> 更新日期：2026-11-23

## 1. 为什么停止维护 Android Python 版？
- 本项目早期在 Android 端同时维护了两套构建：
  - **Python 版（Chaquopy）**：APK 体积约 `22 MB`，启动与大数据解析速度明显落后，且构建依赖额外的 Python 3.12 交叉打包链。
  - **Rust 版（`timeline_core` 原生共享内核）**：APK 体积仅约 `5.5 MB`，与 iOS 端共享同一套 `core/src/bannerlord.rs` 分析引擎，性能和维护一致性远优于 Python 版。
- 因此，**自 2026-11-23 起正式停止更新与维护 Android Python 版**，后续 Android 端只维护和发布 Rust 引擎版本。

## 2. 为什么修改了“安装后的应用名称”，却保留“包名”与“APK 文件名特征”？

| 配置项 | 变更前（Rust 版） | 变更后（Rust 版） | 原因说明 |
|---|---|---|---|
| **安卓桌面显示名（`timelineLabel`）** | `Timeline Analyzer Rust` | **`Timeline Analyzer`** | 既已停止维护 Python 版，用户手机桌面上不再需要靠 `Rust` 后缀区分两版，统一为正式名称更干净直观。 |
| **Android 包名（`applicationId`）** | `org.hullcity.timeline_analyzer.rust` | **`org.hullcity.timeline_analyzer.rust`（保持不变！）** | **严禁改为 `org.hullcity.timeline_analyzer`**：老用户手机上可能仍装有旧 Python 版（包名 `org.hullcity.timeline_analyzer`），保留 `.rust` 后缀可避免安装时发生签名/数据目录冲突或直接覆盖旧版，且老 Rust 版用户可无损平滑升级。 |
| **APK 产物文件名** | `TimelineAnalyzer-Android-Rust-<ver>.apk` | **`TimelineAnalyzer-Android-Rust-<ver>.apk`（保留 `Rust` 特征）** | 便于在网盘/本地归档目录里一眼区分这是原生 Rust 引擎构建包，与历史 Python 归档包不混淆。 |

## 3. 后续 Android 端标准构建命令
```powershell
$env:ANDROID_HOME = "<WorkspaceDir>\.quiz-android-sdk"
$env:ANDROID_SDK_ROOT = "<WorkspaceDir>\.quiz-android-sdk"
$env:PATH = "<WorkspaceDir>\新建文件夹\06_iOS_TimelineAnalyzer\build\cargo\bin;$env:PATH"
Set-Location "."
.\gradlew.bat -PtimelineRust=1 assembleDebug
Copy-Item "app\build-rust\outputs\apk\debug\app-debug.apk" "dist\TimelineAnalyzer-Android-Rust-1.1.2.apk" -Force
```
> 注：不再执行不带 `-PtimelineRust=1` 的 Python 版 Gradle 构建。
