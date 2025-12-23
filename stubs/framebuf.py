# Desktop stub for MicroPython framebuf module

MONO_VLSB = 0      # vertical least significant bit
MONO_HLSB = 1      # horizontal least significant bit

class FrameBuffer:
    def __init__(self, buffer, width, height, format):
        self.buffer = buffer
        self.width = width
        self.height = height
        self.format = format

    def fill(self, *args, **kwargs):
        pass

    def pixel(self, *args, **kwargs):
        pass

    def hline(self, *args, **kwargs):
        pass

    def vline(self, *args, **kwargs):
        pass

    def blit(self, *args, **kwargs):
        pass

    def text(self, *args, **kwargs):
        pass
