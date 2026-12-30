"""Build on Windows x64 in the project venv. Models remain beside the application DLLs."""
import importlib.metadata
from pathlib import Path
import os
import shutil
import subprocess
import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon
from design import orb_pix

base = Path(__file__).resolve().parent
root = base
os.chdir(base)
subprocess.run([sys.executable, "prepare.py"],check=True)
app = QApplication([])
assert orb_pix(side=128).save("lingpick.ico","ICO")
build=base/"build"
build.mkdir(exist_ok=True)
out=root/"apps"/"1.21"
out.mkdir(parents=True,exist_ok=True)
import tesserocr
tess_libs=Path(tesserocr.__file__).resolve().parent.parent/"tesserocr.libs"
assert tess_libs.is_dir(), tess_libs
args = [sys.executable,"-m","PyInstaller","--noconfirm","--onedir","--windowed",
        "--noupx","--name","LingPick","--icon","../lingpick.ico","--distpath",str(out),
        "--workpath","build","--specpath","build","--collect-all","winrt",
        "--collect-binaries","ctranslate2","--collect-binaries","vosk",
        "--collect-all","tesserocr","--add-binary",f"{tess_libs};tesserocr.libs",
        "--add-data",f"{base/'assets'};assets",
        "--hidden-import","_cffi_backend","--hidden-import","winrt.windows.foundation.collections",
        "--hidden-import","winrt.windows.foundation","--hidden-import","winrt.windows.graphics",
        "--hidden-import","PySide6.QtSvg","--exclude-module","torch","--exclude-module","tkinter",
        "app.py"]
subprocess.run(args,check=True)
dest=out/"LingPick"
shutil.copytree("models",dest/"_internal/models",dirs_exist_ok=True)
notices=dest/"licenses"
notices.mkdir(exist_ok=True)
shutil.copytree("notices",notices,dirs_exist_ok=True)
for dist in importlib.metadata.distributions():
    name = dist.metadata["Name"]
    if name.lower() in {"pip","pyinstaller","pyinstaller-hooks-contrib","pefile","altgraph"}:
        continue
    for rel in dist.files or ():
        if not rel.name.lower().startswith(("copying","license","notice")):
            continue
        original=Path(dist.locate_file(rel))
        if original.is_file():
            destname=notices/name/Path(*rel.parts[1:])
            destname.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(original,destname)
license_path=Path(sys.base_prefix)/"LICENSE.txt"
if license_path.is_file():
    shutil.copyfile(license_path,notices/"Python.txt")
for name in ("README.md","NOTICE.md"):
    if Path(name).exists():
        shutil.copyfile(name,dest/name)
print("Built",dest)
