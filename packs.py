"""Local resources. Only explicitly requested language downloads use the network."""
from pathlib import Path
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
DATA = Path(os.environ["LOCALAPPDATA"]) / "LingPick"
LANG = dict(auto="自动检测", zh="简体中文", en="英语", ja="日语", ko="韩语",
            fr="法语", de="德语", es="西班牙语", it="意大利语", pt="葡萄牙语")
VERSIONS = dict(zh=("1_9","1_9"), ja=("1_1","1_1"), ko=("1_1","1_1"),
                fr=("1_9","1_9"), de=("1_3","1_3"), es=("1_0","1_9"),
                it=("1_0","1_0"), pt=("1_9","1_9"))


class Notice(Exception):
    """Recoverable error shown in the current window."""


def location(pair):
    base = MODELS / pair
    return base if base.is_dir() else DATA / "models" / pair


def route(src, dst):
    if src == dst:
        return []
    if "en" in (src, dst):
        return [src + "_" + dst]
    return [src + "_en", "en_" + dst]


def url(pair):
    a, b = pair.split("_")
    version = VERSIONS[b][0] if a == "en" else VERSIONS[a][1]
    return f"https://argos-net.com/v1/translate-{pair}-{version}.argosmodel"


def ready(pair):
    folder = location(pair)
    return (folder / "model/model.bin").is_file() and (folder / "sentencepiece.model").is_file()


def unpack(archive, destination, pair=None):
    """Accept only data files, into a fresh directory. Never use paths supplied by the archive directly."""
    with zipfile.ZipFile(archive) as z:
        if sum(i.file_size for i in z.infolist()) > 800 * 1024**2:
            raise Notice("模型解压后过大")
        if pair:
            meta = json.loads(z.read(next(i for i in z.namelist() if i.endswith("/metadata.json"))))
            if meta["from_code"] + "_" + meta["to_code"] != pair:
                raise Notice("语言包方向不匹配")
        for item in z.infolist():
            if item.is_dir():
                continue
            parts = item.filename.split("/")[1:]
            if not parts or any(not p or p in (".", "..") or ":" in p or "\\" in p for p in parts):
                raise Notice("包内文件名无效")
            if pair and not (parts[0] == "model" or parts[0] in ("metadata.json","sentencepiece.model","README.md","LICENSE")):
                continue
            target = destination.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as source, target.open("xb") as out:
                shutil.copyfileobj(source, out)
    required = ["model/model.bin", "sentencepiece.model"] if pair else ["am/final.mdl"]
    if not all((destination / name).is_file() for name in required):
        raise Notice("模型不完整，请重试")


def install_pair(code, status):
    directory = DATA / "models"
    directory.mkdir(parents=True, exist_ok=True)
    for pair in ["en_" + code, code + "_en"]:
        if ready(pair):
            continue
        with tempfile.TemporaryDirectory(dir=directory) as td:
            archive = Path(td) / "pack.zip"
            with urllib.request.urlopen(url(pair), timeout=35) as response, archive.open("wb") as out:
                size = 0
                while chunk := response.read(512 * 1024):
                    size += len(chunk)
                    if size > 300 * 1024**2:
                        raise Notice("模型超出预期大小")
                    out.write(chunk)
                    status(f"{pair.replace('_', ' → ')}   {size // 1048576} MB")
            unpack(archive, Path(td) / "model", pair)
            (Path(td) / "model").rename(directory / pair)

