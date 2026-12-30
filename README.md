# 圈译 LingPick · Windows PC 版

面向 Windows 11 x64 的本地屏幕翻译、悬停取词、音频字幕与可选 AI 翻译工具。本仓库是整理后的 **PC 端独立源码仓库**，不包含 Android 工程、历史打包产物或任何个人配置。

![翻译工作台](screenshots/workspace.png)

## 功能概览

- **屏幕翻译**：框选翻译、固定区域连续翻译；截图只在内存中处理，不写入历史文件。
- **悬停翻译**：所在行 / 单词优先；首次探测最多 `1200×240` 逻辑像素，根据实际字高对小字做最高 4 倍焦点放大重识别，大字和长行自动扩展到最多 `2400×520`。
- **AI 翻译**：支持任意兼容 OpenAI Chat Completions 的接口（OpenAI、DeepSeek 或本地服务）。原文语言选「自动检测」时由模型逐条判断语种，不依赖 Argos 语言包。手动输入、屏幕、悬停与音频字幕共用同一引擎开关。
- **离线翻译**：内置中英双向 Argos 模型；其余语言包可在程序内下载，非英语之间以英语为中枢。
- **屏幕 OCR**：内置俄语、英语 Tesseract 离线模型；中文、英文等继续使用 Windows OCR。支持在「语言包」页导入自定义 Tesseract `.traineddata`，可启用、停用、移除，模型保存在 `%LOCALAPPDATA%\LingPick\ocr`。
- **音频字幕**：读取默认播放设备的 WASAPI 回环，不占用麦克风、不保存录音；内置英语和简体中文 Vosk 语音识别。
- **外观自由度**：
  - 6 套整套界面主题：薄荷、海蓝、日落、玫瑰、午夜、石墨；可独立修改强调色、页面背景、面板底色、文字颜色并即时生效。
  - 7 套译文主题：雾白、深夜、暖纸、深海、森野、樱粉、高对比。
  - 矢量悬浮球：渐变、玻璃、霓虹、极简四种样式；8 种图标、可改 1–4 字符图标文字、主色/辅色/图标色独立设置、3 倍超采样高分辨率。
  - PNG 序列帧桌宠：选择透明 PNG 帧文件夹，自然顺序播放，1–30 fps、最大 480 px；惰性缓存和后台预热，改大小或帧率不再整套同步重解码。
- **自定义快捷键**：框选、悬停、结束当前任务、复制悬停译文均可录制新组合键；支持冲突检测、被占用回退与恢复默认。
- **界面语言**：跟随 Windows 系统语言、简体中文或 English，保存后重启生效。
- **隐私**：默认离线；启用 AI 后只发送识别出的文字，不发送截图或音频。API 密钥仅保存于当前电脑 `%LOCALAPPDATA%\LingPick\prefs.json`，不会打包进程序。

## 界面预览

| 悬停翻译 | 自定义外观 |
| --- | --- |
| ![悬停翻译](screenshots/hover.png) | ![外观设置](screenshots/appearance.png) |

| 语言包与 OCR | 音频字幕 |
| --- | --- |
| ![语言包](screenshots/languages.png) | ![音频字幕](screenshots/audio.png) |

## 下载与运行

Windows 便携版由维护者使用下方构建流程生成，并作为 GitHub Releases 附件发布（不提交进 Git 历史）：

1. 下载并解压 `LingPick-PC-<版本>-win64.zip`。
2. 双击 `LingPick.exe`，保留同目录的 `_internal` 文件夹。
3. 首次启动屏幕翻译会请求读屏确认；首次音频字幕会请求录音回放确认。

程序内「使用与隐私」页底部有赞赏入口，完全自愿，不影响任何功能。

## 配置 AI 翻译

1. 打开「AI 翻译」页，填写 API 地址、密钥和模型名称，例如：
   - OpenAI：`https://api.openai.com/v1` + `gpt-4o-mini`
   - DeepSeek：`https://api.deepseek.com/v1` + `deepseek-chat`
2. 点「测试连接」，通过后勾选「启用 AI 翻译」。
3. 原文语言推荐「自动检测」；也可手动指定九种内置语种之一。

> 换电脑后 API 配置不会随程序包迁移，新电脑默认关闭 AI 且密钥为空，需要重新填写。

## 从源码构建

环境：Windows 11 x64、Python 3.11、可访问 PyPI。首次构建 `prepare.py` 会下载并校验内置翻译/语音模型；两个 OCR 模型已随仓库提供。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
```

构建输出：`apps\1.21\LingPick\LingPick.exe`。

运行完整自测（不会抓取真实桌面或录制音频，AI 接口仅连接本机模拟服务）：

```powershell
.\apps\1.21\LingPick\LingPick.exe --self-test "$PWD\.verify\pcbincheck121"
```

归档便携包与源码包：

```powershell
.\.venv\Scripts\python.exe package_release.py
```

输出到 `archives\`。`build/`、`apps/`、`archives/`、`.venv/` 和下载的大型翻译/语音模型均已通过 `.gitignore` 排除。

## 目录结构

```text
.
├── ai.py / hotkeys.py / i18n.py / pet_frames.py   独立能力模块
├── app.py                                          程序入口、控制与事件
├── engines.py                                      OCR、离线翻译、语音转写
├── desktop.py / overlays.py / hover.py / quick.py  界面、浮层、悬停、快捷面板
├── design.py / win32.py                            绘制主题、全局热键原生接口
├── checks.py / check_engine.py                     打包与源码自测
├── build.py / prepare.py / package_release.py      构建与发布脚本
├── assets/appreciation.png                         内置静态赞赏码
├── models/ocr/*.traineddata                        内置俄语、英语 OCR 模型
├── notices/ + NOTICE.md                            第三方组件许可说明
├── screenshots/                                    界面预览
└── requirements.txt
```

## 第三方组件

CTranslate2、SentencePiece、Argos/OPUS-MT、Vosk、PySide6/Qt、Tesseract OCR、tesserocr、Pillow 等许可与来源见 [NOTICE.md](NOTICE.md) 以及 `notices/`、`licenses/`（打包后生成）。本仓库未额外声明开源许可证；发布到 GitHub 前请由仓库所有者确认仓库可见性与授权方式。
