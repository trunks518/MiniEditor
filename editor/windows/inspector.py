from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout,
    QScrollArea, QLineEdit, QSpinBox, QDoubleSpinBox, QCheckBox,
    QPushButton, QMenu, QSizePolicy, QMessageBox, QInputDialog
)
from editor.collapsible_section import CollapsibleSection
from editor.component_reflector import load_engine_components
import os

from editor.logger import Logger
from editor.runtime import EditorRuntime

class InspectorPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumWidth(260)
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        self.current_entity = None

        # Scroll area for large inspectors
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAcceptDrops(True)
        layout.addWidget(self.scroll)

        viewport = self.scroll.viewport()
        viewport.setAcceptDrops(True)
        viewport.dragEnterEvent = self.dragEnterEvent
        viewport.dropEvent = self.dropEvent

        # Inner content container
        self.inner = QWidget()
        self.inner.setObjectName("InspectorInner")
        self.inner.setAcceptDrops(True)
        self.inner_layout = QVBoxLayout(self.inner)
        self.inner.dragEnterEvent = self.dragEnterEvent
        self.inner.dropEvent = self.dropEvent
        self.scroll.setWidget(self.inner)
        self.scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.inner.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


        self.inner.setMinimumWidth(240)
        self.inner_layout.setContentsMargins(8, 8, 8, 8)
        self.inner_layout.setSpacing(10)

        # Reference to currently selected entity
        self.current_entity = None
        
        self.add_button = QPushButton("Add Component")
        self.add_button.setObjectName("AddComponentButton")
        self.add_button.clicked.connect(self._open_add_component_menu)
        self.inner_layout.addWidget(self.add_button)
        self.add_button.setVisible(False)

    def clear(self):
        # Remove EVERYTHING except the add button
        for i in reversed(range(self.inner_layout.count())):
            item = self.inner_layout.itemAt(i)
            widget = item.widget()
            if widget is None:
                continue
            
            if widget is self.add_button:
                self.add_button.setVisible(False)
                continue

            self.inner_layout.removeWidget(widget)
            widget.deleteLater()

    def show_entity(self, entity:dict):
        """Display entity properties & components."""
        self.clear()

        if entity is None:
            self.current_entity = None
            return
        self.current_entity = entity
        self.add_button.setVisible(True)

        # Entity Name Header
        name_edit = QLineEdit(entity.get("name", "Unnamed"))
        name_edit.editingFinished.connect(
            lambda: self._update_entity_value(entity, "name", name_edit.text())
        )
        self.inner_layout.addWidget(name_edit)

        components = entity.get("components", [])

        for comp in components:
            if not comp:
                continue
            comp_type = comp.get("type", "Component")
            group = CollapsibleSection(comp_type)
            group.setAcceptDrops(True)
            group.content.setAcceptDrops(True)
            group.dragEnterEvent = self.dragEnterEvent
            group.dropEvent = self.dropEvent
            group.content.dragEnterEvent = self.dragEnterEvent
            group.content.dropEvent = self.dropEvent
            
            box = QCheckBox()
            box.setChecked(comp.get("enabled", True))
            box.stateChanged.connect(lambda state: self._update_component_value(comp, "enabled", bool(state)))
            group.add_header_widget(box)

            for key, value in comp.items():
                if key != "type":
                    widget = self._create_editor_widget(comp, key, value)
                    group.addRow(key, widget)

            # ---- Add Remove Button ----
            remove_btn = QPushButton("Remove")
            remove_btn.setFixedWidth(70)
            remove_btn.clicked.connect(lambda checked=False, c=comp: self._remove_component(c))
            group.add_header_widget(remove_btn)

            self.inner_layout.addWidget(group)

        # ADD BUTTON MUST BE ADDED LAST
        self.inner_layout.addWidget(self.add_button)

        self.inner.adjustSize()
        self.scroll.setMinimumHeight(0)
        self.scroll.updateGeometry()
        self.scroll.repaint()

    def _remove_component(self, comp):
        if not self.current_entity:
            return

        comps = self.current_entity.get("components", [])
        if comp in comps:
            comps.remove(comp)

        print(f"[Inspector] Removed component: {comp.get('type')}")
        self.show_entity(self.current_entity)

    # ------------------------------------------------------------
    # Widget factory
    # ------------------------------------------------------------
    def _create_editor_widget(self, comp, key, value):
        """Return the correct editor widget depending on the value type."""

        # Case 1: number
        if isinstance(value, int):
            spin = QSpinBox()
            spin.setRange(-99999, 99999)
            spin.setValue(value)
            spin.valueChanged.connect(lambda v: self._update_component_value(comp, key, v))
            return spin

        # Case 2: float
        if isinstance(value, float):
            spin = QDoubleSpinBox()
            spin.setRange(-99999.0, 99999.0)
            spin.setValue(value)
            spin.valueChanged.connect(lambda v: self._update_component_value(comp, key, v))
            return spin

        # Case 3: boolean
        if isinstance(value, bool):
            box = QCheckBox()
            box.setChecked(value)
            box.stateChanged.connect(lambda state: self._update_component_value(comp, key, bool(state)))
            return box

        # Case 4: dictionary (Transform.position, size, etc.)
        if isinstance(value, dict):
            container = QWidget()
            form = QFormLayout()
            container.setLayout(form)

            for subkey, subval in value.items():
                if isinstance(subval, (int, float)):
                    spin = QSpinBox() if isinstance(subval, int) else QDoubleSpinBox()
                    spin.setRange(-99999, 99999)
                    spin.setValue(subval)
                    spin.valueChanged.connect(
                        lambda v, sk=subkey: self._update_dict_value(comp, key, sk, v)
                    )
                    form.addRow(subkey, spin)
                else:
                    text = QLineEdit(str(subval))
                    text.editingFinished.connect(
                        lambda sk=subkey, w=text: self._update_dict_value(comp, key, sk, w.text())
                    )
                    form.addRow(subkey, text)

            return container

        # Case 5: fallback to text input
        text = QLineEdit(str(value))
        text.editingFinished.connect(lambda w=text: self._update_component_value(comp, key, w.text()))
        return text

    # ------------------------------------------------------------
    # Update functions
    # ------------------------------------------------------------
    def _update_entity_value(self, entity, key, value):
        entity[key] = value
        EditorRuntime.instance().patch_component( entity.get("id", ""), entity.get("type", ""), { key: value } )
        EditorRuntime.instance().viewport.redraw()

    def _update_component_value(self, comp, key, value):
        comp[key] = value
        print(comp)
        if not self.current_entity:
            return
        EditorRuntime.instance().patch_component( self.current_entity.get("id", ""), comp.get("type", ""), { key: value } )
        EditorRuntime.instance().viewport.redraw()

    def _update_dict_value(self, comp, key, subkey, value):
        comp[key][subkey] = value
        print(f"[Inspector] Updated {comp['type']}.{key}[{subkey}] = {value}")

    # ------------------------------------------------------------
    # Add component
    # ------------------------------------------------------------
    def _open_add_component_menu(self):
        comps = load_engine_components()
        menu = QMenu()

        if not comps:
            menu.addAction("⚠ No components found")
        else:
            for comp_name, cls in comps.items():
                if comp_name == "Script":
                    # create-new-script workflow
                    menu.addAction("New Script...", lambda checked=False: self._prompt_new_script())
                else:
                    menu.addAction(
                        comp_name,
                        lambda checked=False, n=comp_name: self._add_component(n)
                    )

        pos = self.add_button.mapToGlobal(self.add_button.rect().bottomRight())
        menu.exec(pos)

    def _add_component(self, comp_type):
        import sys, os, importlib
        from editor.component_reflector import load_engine_components
        from editor.engine_link import EngineLink

        data = {"type": comp_type, "enabled": True}
        inst = None

        # -------------------------------------------------
        # 1) Built-in engine component?
        # -------------------------------------------------
        engine_components = load_engine_components()
        comp_class = engine_components.get(comp_type)

        if comp_class:
            inst = comp_class()
            d = inst.to_dict()
            for k, v in d.items():
                if k != "type":
                    data[k] = v

        # -------------------------------------------------
        # 2) Script component
        # -------------------------------------------------
        if inst is None:

            search_dirs = []

            # A) The exact folder the script came from (dragged)
            if getattr(self, "last_script_dir", None):
                search_dirs.append(self.last_script_dir)

            # B) Optional: engine scripts folder
            engine_scripts = os.path.join(EngineLink.get_engine_path(), "scripts")
            search_dirs.append(engine_scripts)

            print("Searching in:", search_dirs)

            # ---------------- PROJECT PATH PATCH ----------------
            try:
                project_root = getattr(self, "project_root", None)

                if project_root and os.path.isdir(project_root):
                
                    if project_root not in sys.path:
                        sys.path.insert(0, project_root)

                    scripts_dir = os.path.join(project_root, "scripts")
                    if os.path.isdir(scripts_dir) and scripts_dir not in sys.path:
                        sys.path.insert(0, scripts_dir)

                    images_dir = os.path.join(project_root, "images")
                    if os.path.isdir(images_dir) and images_dir not in sys.path:
                        sys.path.insert(0, images_dir)

            except Exception as e:
                print("Failed adding project paths:", e)

            for folder in search_dirs:
                if not os.path.isdir(folder):
                    continue
                if folder not in sys.path:
                    sys.path.insert(0, folder)

                try:
                    module = importlib.import_module(comp_type.lower())
                except ModuleNotFoundError:
                    continue

                # Try "card" and "Card"
                candidates = [comp_type, comp_type.capitalize()]

                for cname in candidates:
                    if hasattr(module, cname):
                        cls = getattr(module, cname)
                        try:
                            inst = cls()
                            print("Instantiated script:", cls)
                        except Exception as e:
                            print("Failed instantiating:", e)
                        break

                if inst:
                    break

        # -------------------------------------------------
        # 3) Extract script fields via to_dict()
        # -------------------------------------------------
        if inst:
            try:
                fields = inst.to_dict()
                for k, v in fields.items():
                    if k != "type":
                        data[k] = v
            except Exception as e:
                print("Failed extracting fields:", e)
        else:
            print("WARNING: Script component NOT instantiated:", comp_type)

        # -------------------------------------------------
        # 4) Add component + refresh
        # -------------------------------------------------
        self.current_entity.setdefault("components", []).append(data)
        self.show_entity(self.current_entity)

        print("Added component:", data)

    def _prompt_new_script(self):
        name, ok = QInputDialog.getText(self, "New Script", "Script class name:")
        if not ok or not name.strip():
            return

        name = name.strip()
        filename = f"{name}.py"

        # Scripts folder relative to engine
        from editor.engine_link import EngineLink
        engine_path = EngineLink.get_engine_path()
        scripts_dir = os.path.join(engine_path, "scripts")

        if not os.path.isdir(scripts_dir):
            os.makedirs(scripts_dir)

        script_path = os.path.join(scripts_dir, filename)

        if os.path.exists(script_path):
            QMessageBox.warning(self, "Exists", "A script with this name already exists.")
            return

        # Standard template
        template = f"""from MiniEngine.components.component import Script

    class {name}(Script):
        def __init__(self):
            super().__init__()
            # Add custom fields here
    """

        with open(script_path, "w") as f:
            f.write(template)

        # Add to entity
        self._add_component(name)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            # Only accept .py scripts
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".py"):
                    event.acceptProposedAction()
                    return
        event.ignore()
    
    def dropEvent(self, event):
        import os
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".py"):
                script_name = os.path.splitext(os.path.basename(path))[0]
                script_dir = os.path.dirname(path)

                print("Dropped script:", script_name, "from", script_dir)

                self.last_script_dir = script_dir
                self._add_component(script_name)

    def load_prefab(self, prefab:dict):
        self.clear()
        Logger.Log("system", prefab)
        self.show_entity(prefab)
