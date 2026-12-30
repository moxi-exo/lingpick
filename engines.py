import asyncio
import audioop
import json
import os
import re
import shutil
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from packs import DATA, LANG, MODELS, Notice, location, ready, route


@dataclass(frozen=True)
class Line:
    text: str
    box: tuple = ()  # screen-local, logical pixels
    words: tuple = ()  # only collected for pointer hit-testing


def detect(text):
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\uac00-\ud7af]", text):
        return "ko"
    if re.search(r"[\u3400-\u9fff]", text):
        return "zh"
    return "en"


_CYRILLIC_LOOKALIKE = frozenset("АВЕКМНОРСТУХаевкмнорстух")
_TESSERACT_TRIM = ".,:;!?()[]{}<>\"'“”‘’…—–-/\\|«»„‚‹›"
_TESSERACT_WORD = re.compile(r"^[^\W_]+(?:['’\-][^\W_]+)*$")
_SINGLE_LETTER_WORDS = frozenset("a i а в и к о с у я ё".split())
BUILTIN_OCR = {"rus":"俄语", "eng":"英语"}
OCR_NAMES = {"ara":"阿拉伯语", "aze":"阿塞拜疆语", "bel":"白俄罗斯语", "ben":"孟加拉语",
    "bul":"保加利亚语", "ces":"捷克语", "chi_sim":"简体中文", "chi_tra":"繁体中文", "dan":"丹麦语",
    "deu":"德语", "ell":"希腊语", "est":"爱沙尼亚语", "fin":"芬兰语", "fra":"法语", "heb":"希伯来语",
    "hin":"印地语", "hrv":"克罗地亚语", "hun":"匈牙利语", "hye":"亚美尼亚语", "ita":"意大利语",
    "jpn":"日语", "kan":"卡纳达语", "kat":"格鲁吉亚语", "kaz":"哈萨克语", "kor":"韩语", "lat":"拉丁语",
    "lav":"拉脱维亚语", "lit":"立陶宛语", "mal":"马拉雅拉姆语", "mkd":"马其顿语", "nld":"荷兰语",
    "nor":"挪威语", "pol":"波兰语", "por":"葡萄牙语", "ron":"罗马尼亚语", "slk":"斯洛伐克语",
    "slv":"斯洛文尼亚语", "spa":"西班牙语", "srp":"塞尔维亚语", "swe":"瑞典语", "tam":"泰米尔语",
    "tel":"泰卢固语", "tha":"泰语", "tur":"土耳其语", "ukr":"乌克兰语", "vie":"越南语"}
_CUSTOM_OCR_FILE = re.compile(r"^([A-Za-z][A-Za-z0-9_]{1,31})\.traineddata$")
_CUSTOM_OCR_CODE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,31}$")
CUSTOM_OCR_DIR = DATA / "ocr"


def ocr_label(code):
    return OCR_NAMES.get(code, code)


def custom_ocr_entries():
    """Return imported models in the user data folder; *.off files are disabled."""
    if not CUSTOM_OCR_DIR.is_dir():
        return []
    entries = {}
    for path in sorted(CUSTOM_OCR_DIR.iterdir(), key=lambda p:p.name.lower()):
        name, enabled = (path.name[:-4], False) if path.name.endswith(".off") else (path.name, True)
        match = _CUSTOM_OCR_FILE.match(name)
        if not path.is_file() or not match:
            continue
        code = match.group(1)
        if code.lower() in BUILTIN_OCR or code.lower() == "osd":
            continue
        if code not in entries or enabled:
            entries[code] = {"code":code, "name":name, "enabled":enabled}
    return sorted(entries.values(), key=lambda item:(ocr_label(item["code"]).lower(), item["code"].lower()))


def _prepare_tessdata():
    folder = CUSTOM_OCR_DIR
    folder.mkdir(parents=True, exist_ok=True)
    for code in BUILTIN_OCR:
        source = MODELS / "ocr" / f"{code}.traineddata"
        if not source.is_file():
            raise FileNotFoundError(source)
        target = folder / source.name
        if not target.is_file() or target.stat().st_size != source.stat().st_size:
            temporary = folder / (source.name + ".tmp")
            shutil.copyfile(source, temporary)
            os.replace(temporary, target)
    return folder


@lru_cache(maxsize=1)
def tesseract_api():
    import tesserocr
    folder = _prepare_tessdata()
    languages = list(BUILTIN_OCR) + [entry["code"] for entry in custom_ocr_entries() if entry["enabled"]]
    return tesserocr.PyTessBaseAPI(path=str(folder), lang="+".join(languages),
                                  oem=tesserocr.OEM.LSTM_ONLY, psm=tesserocr.PSM.AUTO)


def install_ocr_model(source):
    """Validate and copy a Tesseract .traineddata into the user's OCR folder."""
    source = Path(source)
    match = _CUSTOM_OCR_FILE.match(source.name)
    if not match:
        raise Notice("文件名需为 xxx.traineddata，例如 deu.traineddata。")
    code = match.group(1)
    if code.lower() in BUILTIN_OCR:
        raise Notice(f"{ocr_label(code)}已内置，无需重复添加。")
    if code.lower() == "osd":
        raise Notice("osd.traineddata 不是文字识别模型，无法添加。")
    try:
        size = source.stat().st_size
        with source.open("rb") as stream:
            header = stream.read(8)
    except OSError:
        raise Notice("无法读取所选文件。") from None
    if size < 100_000 or size > 300 * 1024**2 or len(header) != 8 or not 1 <= int.from_bytes(header[:4], "little") <= 100:
        raise Notice("文件不是有效的 Tesseract traineddata 模型，或下载不完整。")
    folder = CUSTOM_OCR_DIR
    temporary = folder / (source.name + ".import")
    target, paused = folder / source.name, folder / (source.name + ".off")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if target.exists() or paused.exists():
            raise Notice("已存在同名 OCR 模型，请先移除后再添加。")
        shutil.copyfile(source, temporary)
        os.replace(temporary, target)
    except OSError:
        raise Notice("无法保存模型，请检查用户文件夹权限和剩余空间。") from None
    finally:
        temporary.unlink(missing_ok=True)
    tesseract_api.cache_clear()
    try:
        tesseract_api()
    except Exception:
        target.unlink(missing_ok=True)
        tesseract_api.cache_clear()
        raise Notice("无法加载该 OCR 模型，请确认文件完整且为 Tesseract LSTM 模型。") from None
    return code


def set_custom_ocr(code, enabled):
    if not _CUSTOM_OCR_CODE.match(code) or code.lower() in BUILTIN_OCR or code.lower() == "osd":
        raise Notice("只能管理用户添加的自定义 OCR 模型。")
    active, paused = CUSTOM_OCR_DIR / f"{code}.traineddata", CUSTOM_OCR_DIR / f"{code}.traineddata.off"
    if enabled:
        if active.is_file():
            return
        if not paused.is_file():
            raise Notice("找不到该自定义 OCR 模型。")
        paused.rename(active)
        tesseract_api.cache_clear()
        try:
            tesseract_api()
        except Exception:
            active.rename(paused)
            tesseract_api.cache_clear()
            raise Notice("无法启用该 OCR 模型，请移除后重新添加。") from None
    elif active.is_file():
        active.rename(paused)
        tesseract_api.cache_clear()


def remove_custom_ocr(code):
    if not _CUSTOM_OCR_CODE.match(code) or code.lower() in BUILTIN_OCR or code.lower() == "osd":
        raise Notice("只能移除用户添加的自定义 OCR 模型。")
    for path in (CUSTOM_OCR_DIR / f"{code}.traineddata", CUSTOM_OCR_DIR / f"{code}.traineddata.off"):
        path.unlink(missing_ok=True)
    tesseract_api.cache_clear()


def _pillow_rgb(image):
    import numpy as np
    from PIL import Image
    rgb = image.convertToFormat(QImage.Format_RGB888)
    w, h = rgb.width(), rgb.height()
    raw = np.frombuffer(rgb.constBits(), dtype=np.uint8, count=rgb.sizeInBytes())
    rows = raw.reshape(h, rgb.bytesPerLine())[:, :w*3].reshape(h, w, 3)
    return Image.fromarray(np.ascontiguousarray(rows), "RGB")


def tesseract_recognize(image, logical_rect, word_boxes=False):
    """Return Tesseract lines when Cyrillic or an enabled custom model is confident; otherwise []."""
    import tesserocr
    pil = _pillow_rgb(image)
    api = tesseract_api()
    api.SetImage(pil)
    api.GetUTF8Text()
    iterator = api.GetIterator()
    if iterator is None:
        return []
    levels = tesserocr.RIL
    accepted, line = [], -1
    while True:
        if not iterator.Empty(levels.WORD):
            if iterator.IsAtBeginningOf(levels.TEXTLINE):
                line += 1
            original = (iterator.GetUTF8Text(levels.WORD) or "").strip()
            raw = original.strip(_TESSERACT_TRIM)
            score = float(iterator.Confidence(levels.WORD))
            box = iterator.BoundingBox(levels.WORD)
            valid = bool(_TESSERACT_WORD.match(raw)) and any(ch.isalpha() for ch in raw)
            if len(raw) == 1:
                valid = valid and raw.lower() in _SINGLE_LETTER_WORDS and score >= 75
            if valid and score >= 40 and box:
                suffix = original[len(original.rstrip(_TESSERACT_TRIM)):]
                accepted.append((max(line, 0), raw + suffix, score, box))
        if not iterator.Next(levels.WORD):
            break
    if not accepted:
        return []
    text = " ".join(word for _, word, _, _ in accepted)
    cyrillic = [ch for ch in text if "\u0400" <= ch <= "\u04ff"]
    latin = [ch for ch in text if ch.isascii() and ch.isalpha()]
    distinct = sum(ch.upper() not in _CYRILLIC_LOOKALIKE for ch in cyrillic)
    ratio = len(cyrillic) / max(1, len(cyrillic) + len(latin))
    confidence = sum(score for _, _, score, _ in accepted) / len(accepted)
    cyrillic_result = len(cyrillic) >= 2 and distinct >= 1 and ratio >= .35 and confidence >= 60
    custom_enabled = any(entry["enabled"] for entry in custom_ocr_entries())
    custom_result = custom_enabled and confidence >= 70 and sum(ch.isalpha() for ch in text) >= 2
    if not (cyrillic_result or custom_result):
        return []
    x, y, width, height = logical_rect
    sx, sy = width / pil.width, height / pil.height
    def mapped(box):
        left, top, right, bottom = box
        return (round(x + left * sx), round(y + top * sy),
                max(1, round((right - left) * sx)), max(1, round((bottom - top) * sy)))
    grouped = {}
    for lid, token, score, box in accepted:
        grouped.setdefault(lid, []).append((token, box))
    lines = []
    for items in grouped.values():
        left, top = min(b[0] for _, b in items), min(b[1] for _, b in items)
        right, bottom = max(b[2] for _, b in items), max(b[3] for _, b in items)
        words = tuple(Line(token, mapped(box)) for token, box in items) if word_boxes else ()
        lines.append(Line(normal(" ".join(token for token, _ in items)),
                          mapped((left, top, right, bottom)), words))
    return lines


def swapped(src, dst, hint):
    orig = hint if src == "auto" else src
    if orig == dst or orig not in LANG or orig == "auto":
        orig = "zh" if dst == "en" else "en"
    return dst, orig


def normal(text):
    return re.sub(r"(?<=[\u3400-\u9fff、。！？，：；])\s+(?=[\u3400-\u9fff、。！？，：；])", "", text.strip())


@lru_cache(maxsize=3)
def model(pair):
    import ctranslate2
    import sentencepiece as sp
    folder = location(pair)
    if not ready(pair):
        lang = next(x for x in pair.split("_") if x != "en")
        raise Notice(f"请先到「语言包」下载{LANG[lang]}离线包。")
    tokenizer = sp.SentencePieceProcessor(model_proto=(folder / "sentencepiece.model").read_bytes())
    binary = folder / "model"
    # Loading from memory also handles non-ASCII Windows user paths.
    files = {p.name:p.read_bytes() for p in binary.iterdir() if p.is_file()}
    runtime = ctranslate2.Translator("model", files=files, device="cpu", compute_type="int8",
                                    intra_threads=min(4, os.cpu_count() or 2))
    return tokenizer, runtime


def chunks(text):
    for sentence in re.split(r"(?<=[。？！])|(?<=[.?！!])\s+", text):
        while len(sentence) > 170:
            cut = max(sentence.rfind(x, 80, 169) for x in " ，,；;")
            end = cut + 1 if cut != -1 else 166
            yield sentence[:end]
            sentence = sentence[end:]
        if sentence.strip():
            yield sentence


def translate(lines, source, target, active=lambda: True):
    """Batch equal directions, reuse duplicate lines, retain original coordinates."""
    result = [line.text for line in lines]
    groups = {}
    for i, line in enumerate(lines):
        src = detect(line.text) if source == "auto" else source
        if src != target and any(c.isalpha() for c in line.text):
            groups.setdefault(src, []).append(i)
    for src, indices in groups.items():
        for pair in route(src, target):
            if not active():
                return []
            tokenizer, engine = model(pair)
            segments = {i:list(chunks(result[i])) for i in indices}
            words = list(dict.fromkeys(part for group in segments.values() for part in group))
            mapping = {}
            for k in range(0, len(words), 8):
                if not active():
                    return []
                batch = words[k:k+8]
                outputs = engine.translate_batch(tokenizer.encode(batch, out_type=str),
                    beam_size=3, max_decoding_length=300, repetition_penalty=1.12, replace_unknowns=True)
                for text, out in zip(batch, outputs):
                    decoded = "".join(out.hypotheses[0]).replace("▁"," ").strip()
                    if pair.endswith("_zh") and detect(decoded) == "zh":
                        decoded = re.sub(r"(?<=[\u3400-\u9fff])\.$", "。", decoded)
                        decoded = decoded.translate(str.maketrans({",":"，","?":"？","!":"！"}))
                    mapping[text] = normal(decoded) or text
            for i, parts in segments.items():
                result[i] = (" " if not pair.endswith("_zh") else "").join(mapping[s] for s in parts)
    return result


def ocr_languages():
    from winrt.windows.media.ocr import OcrEngine
    return {x.language_tag.split("-")[0]:x.language_tag for x in OcrEngine.available_recognizer_languages}


async def recognize(image, source, logical_rect, word_boxes=False):
    if source == "auto":
        try:
            lines = tesseract_recognize(image, logical_rect, word_boxes)
        except (ImportError, OSError, RuntimeError, ValueError):
            lines = []
        if lines:
            return lines
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.globalization import Language
    from winrt.windows.storage.streams import DataWriter
    installed = ocr_languages()
    if not installed:
        raise Notice("请在 Windows 的语言选项中安装文字识别组件。")
    primary = source
    if source == "auto":
        primary = next((s for s in ("zh","en","ja","ko") if s in installed), next(iter(installed)))
    if primary not in installed and source in ("fr","de","es","it","pt"):
        primary = "en"
    if primary not in installed:
        raise Notice(f"缺少{LANG[source]} OCR，请在 Windows 语言选项中安装文字识别组件。")
    size = max(image.width(), image.height())
    scale = min(OcrEngine.max_image_dimension / size, 2.0 if size < 1450 else 1.0)
    if scale != 1:
        image = image.scaledToWidth(max(1,int(image.width()*scale)), Qt.SmoothTransformation)
    image = image.convertToFormat(QImage.Format_RGB32)
    writer = DataWriter()
    writer.write_bytes(image.constBits())
    buffer = writer.detach_buffer()
    writer.close()
    x,y,w,h = logical_rect
    sx = w/image.width()
    sy = h/image.height()
    with SoftwareBitmap.create_copy_from_buffer(buffer, BitmapPixelFormat.BGRA8, image.width(), image.height()) as bmp:
        async def read(code):
            engine = OcrEngine.try_create_from_language(Language(installed[code]))
            if not engine:
                raise Notice("Windows 无法启动当前语言的 OCR。")
            page = await engine.recognize_async(bmp)
            lines = []
            for line in page.lines:
                words = list(line.words)
                boxes = [word.bounding_rect for word in words]
                text = normal(line.text)
                if not text or not boxes:
                    continue
                left, top = min(b.x for b in boxes), min(b.y for b in boxes)
                right, bottom = max(b.x+b.width for b in boxes), max(b.y+b.height for b in boxes)
                box = (round(x+left*sx), round(y+top*sy), max(1,round((right-left)*sx)), max(1,round((bottom-top)*sy)))
                parts = ()
                if word_boxes:
                    parts = tuple(Line(normal(w.text), (round(x+b.x*sx), round(y+b.y*sy),
                                  max(1,round(b.width*sx)), max(1,round(b.height*sy))))
                                  for w,b in zip(words,boxes) if w.text.strip())
                lines.append(Line(text, box, parts))
            return lines
        lines = await read(primary)
        if source == "auto" and primary != "en" and "en" in installed and detect(" ".join(l.text for l in lines)) == "en":
            # English OCR preserves Latin word boundaries better.
            lines = await read("en") or lines
    if not lines and not word_boxes:
        raise Notice("没有识别到文字。请放大文字或重新框选，部分受保护的窗口无法读取。")
    return lines


def read_screen(image, src, rect, word_boxes=False):
    from winrt.runtime import init_apartment, uninit_apartment, ApartmentType
    init_apartment(ApartmentType.MULTI_THREADED)
    try:
        return asyncio.run(recognize(image, src, rect, word_boxes))
    finally:
        uninit_apartment()


@lru_cache(maxsize=1)
def voice(code):
    from vosk import Model, SetLogLevel
    SetLogLevel(-1)
    path = MODELS / "voice" / code
    if not path.exists():
        raise Notice("缺少离线语音包。")
    # Vosk's Windows native loader accepts relative paths, including installations under Chinese folders.
    return Model(os.path.relpath(path, Path.cwd()))


def transcriber(code):
    from vosk import KaldiRecognizer
    return KaldiRecognizer(voice(code), 16000)


def listen(code, stopped, status, heard):
    """Read the default playback loopback endpoint only. Never use a microphone."""
    import pyaudiowpatch as pa
    status("正在加载离线语音包…")
    rec = transcriber(code)
    if stopped.is_set():
        return
    with pa.PyAudio() as audio:
        device = audio.get_default_wasapi_loopback()
        if not device or not device.get("isLoopbackDevice"):
            raise Notice("没有可用的系统回放设备，请先连接扬声器或耳机。")
        rate = int(device["defaultSampleRate"])
        channels = min(int(device["maxInputChannels"]),2)
        if not channels:
            raise Notice("此设备没有回放通道。")
        status("正在听取系统音频")
        with audio.open(format=pa.paInt16, channels=channels, rate=rate, input=True,
                        input_device_index=device["index"], frames_per_buffer=2048) as stream:
            state = None
            last = ""
            sent = 0
            quiet = time.monotonic()
            while not stopped.wait(.025):
                if time.monotonic() - quiet > 6:
                    status("未听到清晰语音，请检查播放设备和音量")
                    quiet = time.monotonic()
                available = stream.get_read_available()
                if available < 1024:
                    continue
                buf = stream.read(min(8192,available), exception_on_overflow=False)
                if channels == 2:
                    buf = audioop.tomono(buf, 2, .5, .5)
                buf, state = audioop.ratecv(buf, 2, 1, rate, 16000, state)
                end = rec.AcceptWaveform(buf)
                raw = json.loads(rec.Result() if end else rec.PartialResult())
                text = normal(raw.get("text" if end else "partial",""))
                if text and (end or (text != last and time.monotonic()-sent >= .75)):
                    last = text
                    quiet = sent = time.monotonic()
                    heard(text, bool(end))
                if end:
                    last = ""

