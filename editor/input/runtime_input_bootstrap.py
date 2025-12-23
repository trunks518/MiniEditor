from editor.input.virtual_button import VirtualButton
from editor.input.input_provider import KeyboardInputProvider
from editor.logger import Logger

class RuntimeInputBootstrap:
    def __init__(self, miniengine_module, bindings):
        self.MiniEngine = miniengine_module
        self.bindings = bindings
        self.provider = KeyboardInputProvider()

    def apply(self):
        InputManager = self.MiniEngine.inputClass.InputManager

        # Register provider so it runs every frame
        InputManager.RegisterProvider(self.provider)

        for b in self.bindings:
            btn = VirtualButton(b["button"])
            InputManager.AddButton(btn)
            self.provider.bind(b["key"], btn)
            Logger.Log("system", f'Bound button {b["button"]} to key {b["key"]}')

        return self.provider
