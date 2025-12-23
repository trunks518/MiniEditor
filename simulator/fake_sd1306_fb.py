from stubs import framebuf


class FakeSSD1306FB(framebuf.FrameBuffer):
    """
    A monochrome VLSB framebuffer matching the real SSD1306 memory layout.
    Used so FontDrawer writes the same bits as on real hardware.
    """

    def __init__(self, width=128, height=64):
        self.width  = width
        self.height = height
        self.buffer = bytearray((width * height) // 8)
        super().__init__(self.buffer, width, height, framebuf.MONO_VLSB)

    def fill(self, c):
        """Override stub fill(): set all bits to 0 or 1."""
        val = 0xFF if c else 0x00
        for i in range(len(self.buffer)):
            self.buffer[i] = val

    def clear(self):
        self.fill(0)
