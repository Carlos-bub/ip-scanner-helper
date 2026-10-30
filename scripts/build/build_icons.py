"""Convert assets/app.png into a Windows icon with multiple resolutions.

The PNG is the supplied application artwork and remains unchanged. This asset
conversion uses the project's Qt dependency without starting the application.
"""

from pathlib import Path
import struct

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage

ASSETS = Path(__file__).resolve().parents[2] / "src/ip_scanner_helper/presentation/assets"
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def png(image: QImage, size: int) -> bytes:
    scaled = image.scaled(
        size, size, Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    ).convertToFormat(QImage.Format.Format_RGBA8888)
    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise RuntimeError("Não foi possível preparar o ícone.")
    if not scaled.save(buffer, "PNG"):
        raise RuntimeError(f"Não foi possível converter o ícone de {size} pixels.")
    return bytes(buffer.data())


def main():
    image = QImage(str(ASSETS / "app.png"))
    if image.isNull() or image.width() != image.height():
        raise ValueError("assets/app.png precisa conter uma imagem PNG quadrada válida.")
    images = [png(image, size) for size in SIZES]
    offset = 6 + len(SIZES) * 16
    entries = []
    for size, data in zip(SIZES, images):
        entries.append(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    (ASSETS / "app.ico").write_bytes(struct.pack("<HHH", 0, 1, len(SIZES)) + b"".join(entries + images))
    print("app.ico convertido a partir de app.png (16–256 pixels).")


if __name__ == "__main__":
    main()
