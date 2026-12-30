"""Archive the already built and checked portable folder and a separate source bundle."""
from pathlib import Path
import zipfile
import hashlib
from shutil import copyfile

base = Path(__file__).resolve().parent
root = base
folder = root/"apps"/"1.21"/"LingPick"
out = root/"archives"
out.mkdir(parents=True,exist_ok=True)
tests = root/".verify"/"pcbincheck121"
if not tests.is_dir():
    tests = base/"test-output"
summary=(tests/"checks.txt").read_text("utf8")
assert "ALL CHECKS PASSED" in summary and "Traceback" not in summary
assert (tests/"checks.txt").stat().st_mtime >= (folder/"LingPick.exe").stat().st_mtime
assert (folder/"_internal"/"models"/"en_zh"/"model"/"model.bin").is_file()
assert (folder/"licenses"/"LGPL-3.0-only.txt").is_file()
preview=base/"screenshots"
preview.mkdir(exist_ok=True)
for img in ("workspace","hover","result","appearance","audio","inline","languages","ai","quick"):
    copyfile(tests/(img+".png"),preview/(img+".png"))
print("Tests",summary.count("PASS "))
for suffix, files, origin in [
    ("win64", sorted(folder.rglob("*")),folder.parent),
    ("source", sorted([*base.glob("*.py"),*base.glob("*.md"),base/"requirements.txt",
                       base/".gitignore",*preview.glob("*.png"),*(base/"notices").glob("*.txt"),
                       *(base/"models"/"ocr").glob("*.traineddata"),*(base/"assets").glob("*.png")]),root)]:
    output = out/("LingPick-PC-1.21-"+suffix+".zip")
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for f in files:
            if f.is_file():
                z.write(f,f.relative_to(origin).as_posix())
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        assert not any(x.endswith((".log","prefs.json",".wav",".apk",".keystore")) for x in z.namelist())
        if suffix=="win64":
            assert z.read("LingPick/LingPick.exe")== (folder/"LingPick.exe").read_bytes()
        else:
            assert all(z.read(f.name)==f.read_bytes() for f in base.glob("*.py"))
        with output.open("rb") as stream:
            print(output.name,len(z.namelist()),output.stat().st_size,hashlib.file_digest(stream,"sha256").hexdigest())
