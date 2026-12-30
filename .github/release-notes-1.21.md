# 圈译 LingPick v1.21 · Windows PC 便携版

面向 Windows 11 x64 的本地屏幕翻译与桌宠工具。

## 下载

- `LingPick-PC-1.21-win64.zip`：解压即用的 Windows 便携版。解压后双击 `LingPick.exe`，请保留同目录的 `_internal` 文件夹。
- `LingPick-PC-1.21-source.zip`：对应版本的 PC 源码包。

## 主要功能

- 框选翻译、固定区域连续翻译、自适应高分辨率悬停翻译。
- 音频字幕：本机 Vosk 转写，支持英语、简体中文原声。
- 可选 AI 翻译：兼容 OpenAI Chat Completions 的接口；自动语种检测交给模型，不依赖 Argos 语言包。
- 离线翻译与 OCR：内置中英翻译；内置俄语、英语 Tesseract OCR，可自定义导入 `.traineddata` 模型。
- 自由外观：6 套整套界面主题、7 套译文主题、自定义强调色/背景/面板/文字颜色。
- 悬浮球与桌宠：渐变、玻璃、霓虹、极简样式；PNG 序列帧桌宠支持 1–480 px、1–30 fps，3 倍超采样与惰性帧缓存。
- 自定义全局快捷键，以及简体中文、English、跟随 Windows 系统语言。
- 「使用与隐私」底部提供赞赏入口，点击后才显示赞赏码；完全自愿且不影响功能。

## 隐私

- 默认离线工作。启用 AI 后只发送识别出的文字，不发送截图或音频。
- API 设置仅保存在当前电脑 `%LOCALAPPDATA%\LingPick\prefs.json`，不会随便携包迁移到新电脑。
- 赞赏码为静态内置图片，查看时不联网、不读取或保存支付信息。

## 验证

该发布包由 GitHub Actions 在干净 Windows 运行器上重新构建，并运行打包程序的完整自测后生成。
