# Timeline Analyzer iOS

iPhone 和 iPad 版使用 Rust 解析 UTF-8 历史事件日志，通过 UIKit 打开系统文件选择器和分享菜单。报告界面支持横竖屏和系统深色模式。内置识别规则从桌面源码生成，JavaScript 识别脚本由静态链接的 QuickJS-ng 执行。

从「选择 TXT」打开游戏导出的 HistoryEvents 文件，然后点「开始分析」。页脚功能整合至顶部「JS」和「···」。设置里可以查看原发布声明、第三方许可及 Debug。可在「关闭分析」时保留或清理报告缓存，强制结束应用会保留已写入的缓存。

## Windows 构建

准备 [KXBuild](https://www.kxbuild.net/guides/cli-quickstart.html) 的 iPhoneOS SDK 和 6.4.0 工具链、Rust 的 `aarch64-apple-ios` 目标，以及带 Pillow 的 Python 3.11 或更高版本。保持本项目与 `02_源码库_SimHistoryAnalyzer` 在同一父目录。

```powershell
rustup target add aarch64-apple-ios
./build-ios.ps1 -KxRoot D:/KXBuild -Python C:/path/to/python.exe
```

脚本通过 KXBuild 的 `xcrun` 获取 SDK，用 Rust 编译 ARM64 静态库，再用 KXBuild 的 Clang 和 ld64.lld 链接应用。产物位于 `dist/TimelineAnalyzer-iOS-1.1.2-arm64-unsigned.ipa`，部署目标为 iOS 15.0。打包脚本检验 Mach-O 平台、架构、部署目标、可执行权限及签名命令。包内包含 QuickJS-ng、Unicode 数据、Rust 依赖和 Rust 标准库的版权与许可文件。

未签名 IPA 用于后续签名。普通 iPhone 安装前需要签名。
