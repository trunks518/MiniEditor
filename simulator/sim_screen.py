from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QWidget

from stubs import framebuf as fake_fb   # our desktop stub


class SimulatedScreen(QWidget):
    WIDTH = 128
    HEIGHT = 64

    def __init__(self, scale=6):
        super().__init__()
        self.scale = scale

        self.setFixedSize(
            SimulatedScreen.WIDTH * scale,
            SimulatedScreen.HEIGHT * scale
        )

        # MONO_VLSB framebuffer, same layout as real SSD1306
        buf_size = (SimulatedScreen.WIDTH * SimulatedScreen.HEIGHT) // 8
        self.buffer = bytearray(buf_size)

        # FrameBuffer compatible with MiniEngine / FontDrawer
        self.fb = fake_fb.FrameBuffer(
            self.buffer,
            SimulatedScreen.WIDTH,
            SimulatedScreen.HEIGHT,
            fake_fb.MONO_VLSB
        )

    # ------------------------------------------------------------------
    # Helpers used by the editor (Clear, Blit, blit_framebuffer)
    # ------------------------------------------------------------------
    def Clear(self):
        """Clear screen (all pixels off)."""
        for i in range(len(self.buffer)):
            self.buffer[i] = 0
        self.update()

    def fill(self, c):
        """Fill entire screen with 0 or 1."""
        val = 0xFF if c else 0x00
        for i in range(len(self.buffer)):
            self.buffer[i] = val
        self.update()

    def SetPixel(self, x, y, value=1):
        """Set a single pixel in MONO_VLSB layout."""
        if not (0 <= x < self.WIDTH and 0 <= y < self.HEIGHT):
            return

        index = (y >> 3) * self.WIDTH + x
        bit = 1 << (y & 7)

        if value:
            self.buffer[index] |= bit
        else:
            self.buffer[index] &= ~bit

    def Blit(self, bitmap: bytes, x: int, y: int, w: int, h: int):
        """
        Blit a MONO_HLSB PBM bitmap into our MONO_VLSB framebuffer.
        Used by the editor's sprite preview.
        """
        row_bytes = (w + 7) // 8

        for yy in range(h):
            for xx in range(w):
                byte_idx = yy * row_bytes + (xx >> 3)
                bit = 7 - (xx & 7)
                if (bitmap[byte_idx] >> bit) & 1:
                    self.SetPixel(x + xx, y + yy, 1)

        self.update()
        
    def blit_framebuffer(self, fb, x, y):
        w = fb.width
        h = fb.height
        buf = fb.buffer
        fmt = fb.format

        if fmt == fake_fb.MONO_VLSB:
            # SSD1306-style (vertical pages)
            pages = (h + 7) // 8
            for page in range(pages):
                for xx in range(w):
                    idx = page * w + xx
                    if idx >= len(buf):
                        continue
                    byte = buf[idx]
                    if byte == 0:
                        continue
                    base_y = y + page * 8
                    if byte & 0x01: self.SetPixel(x + xx, base_y + 0, 1)
                    if byte & 0x02: self.SetPixel(x + xx, base_y + 1, 1)
                    if byte & 0x04: self.SetPixel(x + xx, base_y + 2, 1)
                    if byte & 0x08: self.SetPixel(x + xx, base_y + 3, 1)
                    if byte & 0x10: self.SetPixel(x + xx, base_y + 4, 1)
                    if byte & 0x20: self.SetPixel(x + xx, base_y + 5, 1)
                    if byte & 0x40: self.SetPixel(x + xx, base_y + 6, 1)
                    if byte & 0x80: self.SetPixel(x + xx, base_y + 7, 1)

        elif fmt == fake_fb.MONO_HLSB:
            # Bitmap-style (horizontal bits)
            row_bytes = (w + 7) // 8
            for yy in range(h):
                for xx in range(w):
                    byte_idx = yy * row_bytes + (xx >> 3)
                    if byte_idx >= len(buf):
                        continue
                    bit = 7 - (xx & 7)
                    if (buf[byte_idx] >> bit) & 1:
                        self.SetPixel(x + xx, y + yy, 1)

    # ------------------------------------------------------------------
    # Qt paint: decode MONO_VLSB buffer and draw white pixels
    # ------------------------------------------------------------------
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0))

        w = self.WIDTH
        h = self.HEIGHT
        buf = self.buffer
        scale = self.scale

        for y in range(h):
            page = y >> 3
            bit = 1 << (y & 7)
            row_start = page * w

            for x in range(w):
                byte = buf[row_start + x]
                if byte & bit:
                    painter.fillRect(
                        x * scale,
                        y * scale,
                        scale,
                        scale,
                        QColor(255, 255, 255)
                    )
