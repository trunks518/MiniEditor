from PySide6.QtWidgets import QWidget, QVBoxLayout
from editor.fdrawer import FontDrawer
from editor.font_adapter import ScreenFrameBufferAdapter
from simulator.sim_screen import SimulatedScreen

class Viewport(QWidget):
    def __init__(self, scale:int = 6):
        super().__init__()

        layout = QVBoxLayout(self)
        self.sim_screen:SimulatedScreen = SimulatedScreen(scale=scale)
        self.scale:int = scale
        layout.addWidget(self.sim_screen)

        self.entities = []
        self.fb_adapter = ScreenFrameBufferAdapter(self.sim_screen)
        self.sim_font:FontDrawer = FontDrawer(self.fb_adapter, "vera_m8")

    def show_entity(self, entity):
        self.entities = [entity]
        self.redraw()

    def update_scene(self, entities):
        self.entities = entities
        self._run_scripts_recursive(self.entities)
        self._assign_parents_recursive(self.entities, None)
        self.redraw()

    def _assign_parents_recursive(self, entities, parent):
        for e in entities:
            e["parent"] = parent
            # recursively apply to children
            for c in e.get("children", []):
                self._assign_parents_recursive([c], e)

    def _run_scripts_recursive(self, entities):
        for e in entities:
            self._run_scripts_recursive(e.get("children", []))

    def redraw(self):
        self.sim_screen.Clear()
        self.sim_font.fb = self.fb_adapter

        for entity in self.entities:
            self._draw_entity_recursive(entity)

        self.sim_screen.update()

    def _draw_entity_recursive(self, entity):
        """Draw this entity AND all its children."""
        if not entity.get("enabled", True):
            return

        x, y = self._resolve_world_position(entity)

        for comp in entity.get("components", []):
            if not comp.get("enabled", True):
                continue

            ctype = comp.get("type")
            # ---------------- SPRITE ----------------
            if ctype == "SpriteRenderer":
                
                # Prefer framebuffer IF IT IS VALID
                fb = comp.get("framebuffer")
                if fb is not None:
                    self.sim_screen.blit_framebuffer(fb, x, y)
                    continue
                
                # Fallback to raw graphic (PBM / editor-loaded)
                graphic = comp.get("graphic")
                if graphic is not None:
                    w = comp.get("width", 0)
                    h = comp.get("height", 0)
                    if w and h:
                        self.sim_screen.Blit(graphic, x, y, w, h)
                    continue
                
                # Fallback to sprite_path (legacy / disk)
                path = comp.get("sprite_path", "")
                if not path:
                    continue
                
                from editor.pbm_loader import load_pbm_bytes
                import os
                from editor.project_manager import ProjectManager

                if not os.path.isabs(path):
                    path = os.path.join(ProjectManager.current_project_path, path)

                try:
                    bmp, w, h = load_pbm_bytes(path)
                    self.sim_screen.Blit(bmp, x, y, w, h)
                except Exception as e:
                    print("Sprite preview error:", e)

                continue

            # ---------------- TEXT ----------------
            elif ctype == "TextRenderer":
                raw = comp.get("text", "")
                lines = raw.split(";") if ";" in raw else [raw]

                scale = comp.get("scale", 1)
                self.sim_font.scale = scale

                line_height = self.sim_font.font.height * scale + 1

                cy = y
                for line in lines:
                    baseline = getattr(self.sim_font.font, "baseline", 0)
                    self.sim_font.print_str(line, x, cy + baseline * self.sim_font.scale)
                    cy += line_height

        # Recursively draw children
        for child in entity.get("children", []):
            self._draw_entity_recursive(child)

    def _resolve_world_position(self, entity):
        t = self._get_transform(entity) or {}
        parent = entity.get("parent")

        # If transform has local_position → use MiniEngine's relative rules
        if "local_position" in t:
            lx = int(t["local_position"].get("x", 0))
            ly = int(t["local_position"].get("y", 0))

            if parent is None:
                return lx, ly

            px, py = self._resolve_world_position(parent)
            return px + lx, py + ly

        # If only 'position' exists → this is already world position
        if "position" in t:
            return int(t["position"].get("x", 0)), int(t["position"].get("y", 0))

        return 0, 0

    def _get_transform(self, entity):
        for comp in entity.get("components", []):
            if comp.get("type") == "Transform":
                return comp
        return None
