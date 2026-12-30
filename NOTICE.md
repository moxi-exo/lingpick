# 圈译 Windows 版组件说明

此版本使用以下项目。许可文本随程序附在 `licenses`、源码 `notices` 及模型目录中。程序通过独立的动态库加载 Qt，使用者可替换兼容的 Qt 组件。

- [Qt 与 PySide6 6.8.3](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.8.3) 使用 LGPL v3，另见 [Qt 6.8.3 源码](https://download.qt.io/archive/qt/6.8/6.8.3/single/) 及随附的 LGPL-3.0-only 和 GPL-3.0-only 文本。
- [CTranslate2](https://github.com/OpenNMT/CTranslate2) 和 [SentencePiece](https://github.com/google/sentencepiece) 提供离线推理和分词。
- 中英双向模型由 [Argos Translate](https://github.com/argosopentech/argospm-index) 发布，源自 Jörg Tiedemann 与 Santhosh Thottingal 的 OPUS-MT，2020 年。原始模型按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 授权。此包保留原翻译权重和分词模型，省略了未使用的 Stanza 目录，模型自带说明位于 `_internal/models/en_zh` 和 `_internal/models/zh_en`。
- [Vosk](https://github.com/alphacep/vosk-api) 和 [Alpha Cephei 离线模型](https://alphacephei.com/vosk/models) 用于英语和简体中文转写，版本分别为 vosk-model-small-en-us-0.15 与 vosk-model-small-cn-0.22。
- [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch) 提供 Windows 系统音频回放接口。[PyWinRT](https://github.com/pywinrt/pywinrt) 提供 Windows OCR 接口。
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) 与 tesserocr 2.13.0 提供内置的俄语、英语离线取词，随附 `tessdata_best` 的整数化模型（经 tesseract.js-data 4.0.0 分发），模型位于 `_internal/models/ocr`。Tesseract 按 Apache License 2.0 授权，tesserocr 按 MIT 授权，相关许可文本随 `licenses` 分发。
- 构建使用 Python 3.11、NumPy、Pillow 和 PyInstaller。各第三方组件的版权归对应作者所有。
