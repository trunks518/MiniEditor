class KeyboardInputProvider:
    def __init__(self):
        self.key_map = {}      # key → VirtualButton
        self.key_state = {}    # key → bool

    def bind(self, key, button):
        self.key_map[key] = button
        self.key_state[key] = False

    def on_key_down(self, key):
        self.key_state[key] = True

    def on_key_up(self, key):
        self.key_state[key] = False

    def update(self):
        # Called every Engine frame
        for key, pressed in self.key_state.items():
            btn = self.key_map.get(key)
            if btn:
                btn.set_state(pressed)