from editor.logger import Logger
import os, sys as sys
from editor.engine_link import EngineLink
from editor.project_manager import ProjectManager
from PySide6.QtWidgets import QApplication


class UniqueHashGenerator:
    counter:int = 0
    
    def __init__(self):
        self.counter = 0

    @classmethod
    def generate_hash(self):
        from time import time
        self.counter += 1
        return hash((time(), id(self), self.counter))

class EditorRuntime:
    _instance = None

    def __init__(self, viewport):
        from editor.viewport import Viewport
        self.viewport:Viewport = viewport
        self.running = False
        self.thread = None
        self.engine_loaded = False
        self.miniengine_module = None
        from editor.app import MiniEngineEditor
        self.hierarchy:MiniEngineEditor = None
        self._scene_ready = False

    @staticmethod
    def instance():
        return EditorRuntime._instance

    @staticmethod
    def init(viewport):
        EditorRuntime._instance = EditorRuntime(viewport)
        return EditorRuntime._instance

    def _unload_miniengine(self):
        to_remove = [m for m in list(sys.modules.keys()) if m.startswith("MiniEngine")]
        for m in to_remove:
            del sys.modules[m]

    def _load_engine(self):
        if self.engine_loaded:
            return

        engine_path = EngineLink.get_engine_path()
        os.chdir(engine_path)
        if engine_path not in sys.path:
            sys.path.insert(0, engine_path)

        # Patch MicroPython-only modules for desktop

        # 1) framebuf stub
        if "framebuf" not in sys.modules:
            from stubs import framebuf as fake_fb
            sys.modules["framebuf"] = fake_fb

        # 2) micropython stub
        if "micropython" not in sys.modules:
            import stubs.micropython as fake_mp
            sys.modules["micropython"] = fake_mp

        # 3) machine stub
        from stubs import machine as fake_machine
        sys.modules["machine"] = fake_machine

        # 4) ujson → fallback to json
        if "ujson" not in sys.modules:
            import json as ujson
            sys.modules["ujson"] = ujson

        # 5) time stub
        from stubs import time as fake_time
        sys.modules["time"] = fake_time

        # 6) gc stub (mem_free, mem_alloc)
        from stubs import gc as fake_gc
        sys.modules["gc"] = fake_gc

        # Load MiniEngine now that stubs are in place
        try:
            import MiniEngine
            self.miniengine_module = MiniEngine
            project_scenes = os.path.join(ProjectManager.current_project_path, "scenes")
            
            MiniEngine.SCENE_DIR = project_scenes
            MiniEngine.Engine.SCENE_DIR = project_scenes
            Engine = MiniEngine.Engine

            def _sync_from_engine():
                win = QApplication.activeWindow()
                if win:
                    win.viewport.update_scene(self.snapshot_active_scene())

            if not hasattr(Engine, "RENDERER"):
                Engine()  # initialize engine once
                self.viewport.sim_screen.Clear()
                Engine.RENDERER.SCREEN.fb = self.viewport.sim_screen.fb
                Engine.RENDERER.SCREEN.oled = None
                Engine.RENDERER.SCREEN.fd.fb = self.viewport.sim_screen.fb
                if not hasattr(Engine, "_EDITOR_SYNC_ATTACHED"):
                    Engine.ON_ENGINE_UPDATE.subscribe(_sync_from_engine)
                    Engine._EDITOR_SYNC_ATTACHED = True


            # Override Start() to prevent infinite loop
            def _editor_safe_start(*a, **k):
                Logger.Log("system", "Engine.Start() blocked (editor uses QTimer).")

            Engine.Start = _editor_safe_start

        except Exception as e:
            raise RuntimeError(f"Failed to import MiniEngine from {engine_path}: {e}")

        self.engine_loaded = True

    def patch_component(self, entity_id, comp_type, new_data):
        ent = self.find_entity_by_id(entity_id)
        if not ent:
            return
        for comp in ent.get("components", []):
            if comp.get("type") == comp_type:
                comp.update(new_data)
                return

    def find_entity_by_id(self, entity_id):
        def _search(e):
            if e.get("id") == entity_id:
                return e
            for c in e.get("children", []):
                r = _search(c)
                if r:
                    return r
            return None

        for root in self.viewport.entities:
            r = _search(root)
            if r:
                return r
        return None

    def _redirect_screen(self):
        Engine = self.miniengine_module.Engine

        # Replace screen framebuffer with the simulated framebuffer
        sim_fb = self.viewport.sim_screen.fb   # our MONO_VLSB framebuffer

        screen = Engine.RENDERER.SCREEN
        screen.fb = sim_fb

        # Disable real hardware OLED reference so no .show() tries to run
        screen.oled = None

        # Also ensure FontDrawer writes into simulated framebuffer
        screen.fd.fb = sim_fb

    def _snapshot_active_scene(self):
        if not self.engine_loaded:
            return []
        from MiniEngine import SceneManager

        scenes = list(SceneManager._scenes.values())
        if not scenes:
            return []

        active_scene = None
        for s in scenes:
            if s.ACTIVE:
                active_scene = s
                break
        if active_scene is None:
            active_scene = scenes[0]

        roots = active_scene._items
        json = [e.to_dict() for e in roots]
        return json

    def snapshot_active_scene(self):
        """
        Return a list of dicts describing the active scene's root entities.
        Safe to call from the editor to populate the hierarchy.
        """
        if not self.engine_loaded:
            return []

        from MiniEngine import SceneManager
        from MiniEngine.components.component import SpriteRenderer, TextRenderer, Transform

        active_scene = SceneManager.CurrentScene()
        roots = active_scene._items
            
        def build_entity_dict(e):
            ed = {
                "id": e._id,
                "name": e.NAME,
                "components": [],
                "children": []
            }

            t = e.TRANSFORM
            if t is not None:
                ed["components"].append({
                    "type": "Transform",
                    "position": {"x": t.POSITION.x, "y": t.POSITION.y},
                    "size": {"x": t.SIZE.x, "y": t.SIZE.y}
                })

            for comp in e.COMPONENTS:
                if isinstance(comp, Transform):
                    continue

                if isinstance(comp, SpriteRenderer):
                    if not comp.ENABLED:
                        continue
                    sr = {
                        "type": "SpriteRenderer",
                        "layer": comp.LAYER,
                        "width": getattr(comp, "WIDTH", 0),
                        "height": getattr(comp, "HEIGHT", 0),
                        "scale": getattr(comp, "SCALE", 1),
                    }
                    if getattr(comp, "FRAME_BUFFER", None) is not None:
                        sr["framebuffer"] = comp.FRAME_BUFFER
                    else:
                        sr["sprite_path"] = getattr(comp, "SPRITE_PATH", "")
                    ed["components"].append(sr)

                elif isinstance(comp, TextRenderer):
                    if not comp.ENABLED:
                        continue
                    ed["components"].append({
                        "type": "TextRenderer",
                        "text": comp.TEXT,
                        "layer": comp.LAYER,
                        "scale": getattr(comp, "SCALE", 1),
                    })

                else:
                    try:
                        data = comp.to_dict()

                        if data.get("type") == "Transform":
                            continue
                        ed["components"].append(data)
                    except Exception as ex:
                        print("[EDITOR] to_dict() failed for", comp, ":", ex)

            for child in e.CHILDREN:
                ed["children"].append(build_entity_dict(child))

            return ed

        return [build_entity_dict(e) for e in roots]

    def run_main_py(self, path):
        """Executes user's main.py with MiniEngine already imported."""
        from time import ticks_us
        self._last_tick = ticks_us()

        MiniEngine = self.miniengine_module
        InputManager = MiniEngine.inputClass.InputManager
        InputManager.BUTTONS.clear()

        ns = {
            "MiniEngine": MiniEngine,
            "__EDITOR__": True
        }

        with open(path, "r", encoding="utf-8") as f:
            code = f.read()
        exec(code, ns)    # runs user's game setup
        from MiniEngine import SceneManager
        if SceneManager._scenes:
            self._scene_ready = True          

    def start(self, main_path):
        if self.running:
            return
        from PySide6.QtCore import QTimer
        from editor.input.runtime_input_bootstrap import RuntimeInputBootstrap

        # Ensure engine loaded + UI framebuffer redirection
        self._load_engine()
        self._redirect_screen()
        # Run user's main.py (they can call Engine.Load etc.)
        self.run_main_py(main_path)

        editor = QApplication.activeWindow()
        if editor and hasattr(editor, "input_bindings"):
            bootstrap = RuntimeInputBootstrap(self.miniengine_module, editor.input_bindings)
            editor.runtime_input_provider = bootstrap.apply()

        # Drive the engine with Qt
        self.timer = QTimer()
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(16)   # ~60 FPS
    
        self.running = True

    def _on_tick(self):
        if not self.running or not self.engine_loaded:
            return
        if not self._scene_ready:
                return

        try:
            self.step_engine()
            self.viewport.redraw()
        except Exception as e:
            print("Engine tick error:", e)
            self.stop()

    def reset_engine(self):
        import sys
    
        # Stop ticking first
        if self.timer:
            self.timer.stop()
            self.timer.timeout.disconnect(self._on_tick)
            self.timer = None
    
        # Kill MiniEngine + project modules so we get a totally fresh import
        to_delete = []
        for name in list(sys.modules.keys()):
            if name.startswith("MiniEngine"):
                to_delete.append(name)
            elif name.startswith("scripts.") or name == "scripts":
                to_delete.append(name)
            elif name.startswith("db.") or name == "db":
                # optional, if you have db helper modules that cache globals
                to_delete.append(name)
    
        for name in to_delete:
            del sys.modules[name]
    
        self._unload_miniengine()
        # Reset our runtime state flags
        self.engine_loaded = False
        self.miniengine_module = None

    def pause(self):
        self.running = not self.running
        
    def stop(self):
        if not self.engine_loaded:
            return

        # Stop timer
        if hasattr(self, "timer"):
            self.timer.stop()
            self.timer = None

        # HARD RESET ENGINE STATE
        from MiniEngine import Engine
        Engine.Shutdown()
        
        # REMOVE INIT GUARD
        if hasattr(Engine, "_initialized"):
            del Engine._initialized

        self.reset_engine()

        self.engine_loaded = False
        self.miniengine_module = None
        self.running = False

    def step_engine(self):
        """
        Run one MiniEngine frame (what Engine._update() does on the Pico),
        but WITHOUT the while True loop.
        """
        if not self.engine_loaded:
            return

        MiniEngine = self.miniengine_module
        Engine     = MiniEngine.Engine
        Engine._manual_step()