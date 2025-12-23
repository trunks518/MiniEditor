# font_adapter.py

class ScreenFrameBufferAdapter:
    """
    Adapts SimulatedScreen to the framebuffer API expected by FontDrawer.
    The screen is not bit-packed like SSD1306, so we ignore buffer packing
    and directly call SetPixel() for all pixel operations.
    """

    def __init__(self, screen):
        self.screen = screen
        self.width = screen.WIDTH
        self.height = screen.HEIGHT

        # Dummy buffer just to satisfy FontDrawer API
        self.buffer = bytearray((self.width * self.height) // 8)

    def pixel(self, x, y, c):
        self.screen.SetPixel(x, y, c)
    
    def rect(self, x, y, w, h, color=1):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.pixel(xx, yy, color)
