# Desktop stub of MicroPython's `machine` module for MiniEngine

# ---------------- Pin ----------------

class Pin:
    # Common MicroPython constants
    IN        = 0
    OUT       = 1
    PULL_UP   = 2
    PULL_DOWN = 3

    def __init__(self, pin, mode=None, pull=None):
        self.id = pin
        self.mode = mode
        self.pull = pull
        self._value = 0

    def value(self, v=None):
        """Get or set the pin value (0/1)."""
        if v is None:
            return self._value
        self._value = 1 if v else 0
        return self._value


# ---------------- I2C ----------------

class I2C:
    def __init__(self, id, scl=None, sda=None, freq=400000, **kwargs):
        self.id = id
        self.scl = scl
        self.sda = sda
        self.freq = freq

    # MiniEngine's SSD1306 calls these; they can safely no-op on desktop
    def writeto(self, addr, buf):
        # addr: int, buf: bytes/bytearray
        pass

    def writevto(self, addr, bufs):
        # addr: int, bufs: [b"\x40", data]
        pass


# ---------------- freq() ----------------

def freq(hz):
    """Stub for machine.freq() – does nothing on desktop."""
    # On Pico this sets CPU frequency; here we just ignore it.
    return hz
