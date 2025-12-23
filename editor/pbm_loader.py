from PySide6.QtGui import QImage, QPixmap
from PySide6.QtCore import Qt

def load_pbm_bytes(filepath):
    with open(filepath, "rb") as f:
        header = f.readline().strip()
        if header != b"P4":
            raise ValueError("Not PBM P4")

        # Skip comments
        while True:
            pos = f.tell()
            line = f.readline()
            if not line.startswith(b"#"):
                f.seek(pos)
                break

        # Get width/height
        dims = f.readline().strip().split()
        w, h = map(int, dims)

        bitmap = bytearray(f.read())

    return bitmap, w, h

def pbm_to_icon(path: str, thumb_size=32) -> QPixmap:
    bitmap, w, h = load_pbm_bytes(path)

    img = QImage(w, h, QImage.Format_Mono)
    img.fill(0)

    row_bytes = (w + 7) // 8

    for y in range(h):
        for x in range(w):
            byte = bitmap[y * row_bytes + (x >> 3)]
            bit = (byte >> (7 - (x & 7))) & 1
            img.setPixel(x, y, 1 if bit else 0)

    return QPixmap.fromImage(img).scaled(
        thumb_size,
        thumb_size,
        Qt.KeepAspectRatio,
        Qt.SmoothTransformation
    )
