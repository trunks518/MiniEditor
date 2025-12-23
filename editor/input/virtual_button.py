class VirtualButton:
    def __init__(self, name: str):
        from MiniEngine import Event
        self.NAME = name
        self.ON_PRESS_EVENT = Event()
        self._pressed = False
        self._last = False

    def set_state(self, pressed: bool):
        self._pressed = pressed

    def isPressed(self):
        return self._pressed

    def isHeld(self):
        return self._pressed and self._last

    def Update(self):
        if self._pressed != self._last:
            self._last = self._pressed
            self.ON_PRESS_EVENT.fire(self.NAME, self._pressed)
