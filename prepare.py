"""Build step. Fetch and verify the four bundled models once."""
from pathlib import Path
import hashlib
import tempfile
import urllib.request
import shutil
from packs import MODELS, ROOT, url, unpack

files = {
    "en_zh": ("en_zh.argosmodel", url("en_zh"), "433e7c4f034d87fbe2353161e05f18646d7999452f801a4e1f0378522b9850ab"),
    "zh_en": ("zh_en.argosmodel", url("zh_en"), "62e7af5a3a48b530e47b7b3e5c78c2de79073ecd815750d2bf3ab35b4a67da2d"),
    "voice/en": ("english.zip", "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
                 "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"),
    "voice/zh": ("voskzh.zip", "https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip",
                 "3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba")
}
for name, (filename, address, expected) in files.items():
    dest = MODELS / name
    if dest.is_dir():
        continue
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=MODELS) as folder:
        source = ROOT.parent / ".verify" / filename
        if name == "voice/en":
            source = ROOT.parent / "app/src/main/assets/voice/english.zip"
        if not source.exists():
            source = Path(folder) / filename
            request = urllib.request.Request(address, headers={"User-Agent":"Mozilla/5.0 LingPick-build"})
            with urllib.request.urlopen(request, timeout=120) as response, source.open("wb") as out:
                shutil.copyfileobj(response, out, length=1024 * 1024)
        with source.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise RuntimeError("Unexpected download: " + name)
        unpack(source, Path(folder) / "out", None if "/" in name else name)
        (Path(folder) / "out").rename(dest)
        print("Ready:", name)

