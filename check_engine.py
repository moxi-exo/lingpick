"""Run only on generated images and the optional Vosk example file."""
import os
import sys
import json
import wave
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter, QFont, QImage
from engines import Line, translate, read_screen, ocr_languages, transcriber

def run(app):
    installed=ocr_languages()
    print("OCR", installed)
    with ThreadPoolExecutor(max_workers=1) as pool:
        for src, dst, sample in [("en","zh","Welcome to the world of translation."),("zh","en","今天的天气很好。")]:
            if src in installed:
                image = QImage(830,110,QImage.Format_RGB32)
                image.fill(0xffffffff)
                p = QPainter(image)
                p.setFont(QFont("Microsoft YaHei UI",17))
                p.drawText(30,70,sample)
                p.end()
                for language in (src,"auto"):
                    lines=pool.submit(read_screen,image,language,(40,60,830,110)).result()
                    translated = pool.submit(translate,lines,language,dst).result()
                    print(src,language,lines,translated)
                    assert lines and translated and "▁" not in translated[0] and translated[0] != lines[0].text and lines[0].box[0]>40
            else:
                print("SKIP native OCR for",src,"(not installed on this machine)")
                translated=pool.submit(translate,[Line(sample)],src,dst).result()
                print(src,"offline translation",translated)
                assert translated and "▁" not in translated[0] and translated[0] != sample
            rec = transcriber(src)
            wav = Path("../.verify/vosk-test.wav")
            if src=="en" and wav.is_file():
                with wave.open(str(wav)) as f:
                    chunks=[]
                    while buf:=f.readframes(4000):
                        if rec.AcceptWaveform(buf):
                            chunks.append(json.loads(rec.Result())["text"])
                    chunks.append(json.loads(rec.FinalResult())["text"])
                    print(chunks)
                    assert any(chunks)
    print("OFFLINE OK")

if __name__=="__main__":
    os.chdir(Path(__file__).resolve().parent)
    run(QApplication([]))

