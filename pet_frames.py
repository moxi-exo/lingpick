"""PNG frame-sequence desktop-pet assets rendered at supersampled resolution."""
import re
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

MAX_FRAMES = 600
RENDER_SCALE = 3


def frame_files(folder):
    if not isinstance(folder,(str,Path)):
        return []
    path=Path(folder)
    if not path.is_dir():
        return []
    def natural(name):
        return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)",name.name)]
    try:
        files=[p for p in path.iterdir() if p.is_file() and p.suffix.lower()==".png"]
        return sorted(files,key=natural)[:MAX_FRAMES]
    except OSError:
        return []


def frame_pixmap(path, side, scale=RENDER_SCALE):
    pix=QPixmap(str(path))
    if pix.isNull():
        return None
    side=max(16,int(side))
    if pix.hasAlphaChannel():
        pix=pix.scaled(side*scale,side*scale,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    else:
        pix=pix.scaled(side*scale,side*scale,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    pix.setDevicePixelRatio(float(scale))
    return pix
