# Timeline Analyzer 安卓版

适用于 Android 8.0（API 26）及以上的 64 位 ARM 和 x86 设备。横屏沿用桌面版的工具栏、六个页签和页脚。竖屏把文件名和进度移到按钮下方，页签和宽表格可以横向滑动。轻触表头排序，轻触行查看年表或原文。

点「选择文件…」打开游戏导出的 HistoryEvents 日志（UTF-8 编码的 `.txt`），再点「开始分析」。右上可导出三种详细程度的国家实体 CSV。「未识别原文」页可以重新检查识别或导出原文。「!」显示发布声明，「?」打开语言支持说明和 Debug。自检失败时会弹出原版警告，页脚显示红色警告按钮，分析和导出前会再次提示。

## JavaScript 和缓存

点页脚的「JS」编写、试运行和保存脚本。保存后在下一次分析时生效。清空编辑器并保存可停用脚本。同一份脚本也适用于 Windows 版。

```javascript
function recognize(text, context) {
    if (text.startsWith("自定义：")) return {category: "自定义事件"};
    return null;
}
```

脚本只收到内置规则未识别的日志行，`text` 已去除日期前缀。`context` 提供 `year`、`month`、`day` 和 `language`。返回 `null` 跳过，返回 `{category: "分类名"}` 新增分类，返回一个字符串则交给内置规则再次识别。新增分类和重新识别都保留原文。只有成功匹配内置规则时才会更新国家统计。

「! → 第三方许可」可以查看 QuickJS-ng 及 Unicode 数据的版权与完整许可。退出时，能恢复分析结果和原文的缓存由用户选择清理或保留。取消或强制关闭会保留缓存，下次启动恢复最后一次分析。原始 TXT 文件、已导出的文件及已保存的脚本独立于缓存。

## 本地构建

需要支持 Gradle 9.5 的 JDK、Android SDK Platform 36、Android NDK 28.2.13676358 和 Python 3.12。请设置 `ANDROID_HOME` 指向 Android SDK。

```powershell
.\gradlew.bat :app:assembleDebug
```

如果 Python 命令未在 PATH 中，可以用 `-PtimelinePython=完整路径` 指定解释器。APK 输出到 `app/build/outputs/apk/debug/app-debug.apk`，使用 Android 调试签名。

构建会从同级 `02_源码库_SimHistoryAnalyzer` 提取解析、统计和文案，通过 Chaquopy 打包，并用 NDK Clang 为 ARM64 和 x86-64 编译固定版本的 QuickJS-ng 源码。分析结果和分类原文存放在应用专用 SQLite 缓存中，原文按页读取和筛选。

### 独立 Rust 版

Rust 版复用同级 iOS 工程的 Rust 解析、统计、导出与磁盘缓存，通过 JNI 接入同一套 Android 界面。它有独立包名 `org.hullcity.timeline_analyzer.rust` 和应用数据。

```powershell
rustup target add aarch64-linux-android x86_64-linux-android
.\gradlew.bat :app:assembleDebug -PtimelineRust
```

构建脚本会优先使用 iOS 项目的本地 Rust 工具链。可设置 `TIMELINE_CARGO` 指定其他 cargo，输出位于 `app/build-rust/outputs/apk/debug/app-debug.apk`。

三端统一使用报告对应的原日志名（去掉扩展名）+ `TimelineAnalyzer` + 导出分类及适用的详细程度。例如 `A.txt` 的简单国家实体表命名为 `ATimelineAnalyzer国家实体简单.csv`。
