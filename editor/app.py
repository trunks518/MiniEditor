from pathlib import Path
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QDockWidget, QFileDialog, QStyle,
    QFileDialog, QMessageBox, QLabel, QHBoxLayout, QToolButton,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon
from editor.windows.console import Console
from editor.windows.input_manager_window import InputManagerWindow
from editor.logger import Logger
from editor.scene_order import SceneOrderWindow
from editor.viewport import Viewport
from editor.windows.hierarchy import HierarchyPanel
from editor.windows.inspector import InspectorPanel
from editor.windows.assets import AssetPanel
from editor.theme_manager import ThemeManager
from editor.project_manager import ProjectManager
from editor.runtime import EditorRuntime, UniqueHashGenerator
import os, json, sys, subprocess

EDITOR_VERSION = "1.0.0"
ENGINE_VERSION = "v2.1.0"

class MiniEngineEditor(QMainWindow):
    def __init__(self):
        super().__init__()

        self._play_mode = False
        self._pre_play_scene_snapshot = None
        self.loaded_prefab: dict | None = None
        self.input_bindings = []
        self.runtime_input_provider = None

        style = self.style()
        self.setWindowTitle(f"MiniEngine Editor {EDITOR_VERSION}")
        self.resize(1400, 900)
        self._current_theme = ThemeManager.get_current_theme()
        ThemeManager.apply_theme(self, self._current_theme)
        self.create_menu_bar()
        self.current_scene_path: str | None = None
        self.current_scene_json: str | None = None

        # Center Viewport
        self.viewport = Viewport()
        self.setCentralWidget(self.viewport)

        EditorRuntime.init(self.viewport)
        toolbar = self.addToolBar("Runtime")
        toolbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

        self.btn_run = QAction(style.standardIcon(QStyle.SP_MediaPlay), "Run", self)
        self.btn_pause = QAction(style.standardIcon(QStyle.SP_MediaPause), "Pause", self)
        self.btn_stop = QAction(style.standardIcon(QStyle.SP_MediaStop), "Stop", self)
        self.btn_step = QAction(style.standardIcon(QStyle.SP_MediaSkipForward), "Step", self)

        self.btn_run.triggered.connect(self._runtime_run)
        self.btn_pause.triggered.connect(self._runtime_pause)
        self.btn_step.triggered.connect(self._runtime_step)
        self.btn_stop.triggered.connect(self._runtime_stop)

        toolbar.addAction(self.btn_run)
        toolbar.addAction(self.btn_pause)
        toolbar.addAction(self.btn_step)
        toolbar.addAction(self.btn_stop)
        self.btn_step.setVisible(False)

        # Console Panel
        self.consoleDock = QDockWidget("Console")
        self.consolePanel = Console()
        self.consoleDock.setWidget(self.consolePanel)
        self._customize_dock_titlebar(self.consoleDock, "Console")

        # Hierarchy Panel
        self.hierarchyDock:QDockWidget = QDockWidget("Hierarchy")
        self.hierarchyDock.setWidget(HierarchyPanel())
        self.hierarchyDock.widget().entity_selected.connect(self.update_inspector)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.hierarchyDock)
        self._customize_dock_titlebar(self.hierarchyDock, "Hierarchy")

        # Inspector Panel
        self.inspectorDock:QDockWidget = QDockWidget("Inspector")
        self.inspectorDock.setWidget(InspectorPanel())
        self.addDockWidget(Qt.RightDockWidgetArea, self.inspectorDock)
        self._customize_dock_titlebar(self.inspectorDock, "Inspector")

        # Assets Panel
        self.assetDock = QDockWidget("Assets")
        self.assetPanel = AssetPanel()
        self.assetDock.setWidget(self.assetPanel)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.assetDock)
        self._customize_dock_titlebar(self.assetDock, "Assets")
        # add console aftyer asset panel
        self.addDockWidget(Qt.BottomDockWidgetArea, self.consoleDock)

        # Input Panel
        self.inputDock = QDockWidget("Input Manager")
        self.inputDock.setWidget(InputManagerWindow())
        self.addDockWidget(Qt.RightDockWidgetArea, self.inputDock)
        self._customize_dock_titlebar(self.inputDock, "Input Manager")
        self.inputDock.setVisible(False)

        # Correct signal connection
        self.assetPanel.asset_double_clicked.connect(self.on_asset_double_clicked)

        # Redirect Python output → console panel
        sys.stdout = self.consolePanel
        sys.stderr = self.consolePanel

    # ------------------------------------------------------------------
    # MENU BAR
    # ------------------------------------------------------------------
    def create_menu_bar(self):
        menu_bar = self.menuBar()

        # ---------------- File ----------------
        file_menu = menu_bar.addMenu("File")

        new_project = file_menu.addAction("New Project...")
        new_project.triggered.connect(self.action_new_project)

        open_project = file_menu.addAction("Open Project...")
        open_project.triggered.connect(self.action_open_project)

        save_project = file_menu.addAction("Save Project")
        save_project.triggered.connect(self.action_save_project)

        file_menu.addSeparator()
        new_scene = file_menu.addAction("New Scene")
        new_scene.triggered.connect(self.action_new_scene)

        open_scene = file_menu.addAction("Open Scene...")
        open_scene.triggered.connect(self.action_open_scene)

        save_scene = file_menu.addAction("Save Scene")
        save_scene.triggered.connect(self.action_save_scene)

        save_scene_as = file_menu.addAction("Save Scene As...")
        save_scene_as.triggered.connect(self.action_save_scene_as)

        edit_scene_order = file_menu.addAction("Scene Order...")
        edit_scene_order.triggered.connect(self.open_scene_order_window)


        file_menu.addSeparator()

        exit_action = file_menu.addAction("Exit")
        exit_action.triggered.connect(self.close)
        
        # ---------------- Project ----------------
        project_menu = menu_bar.addMenu("Project")

        project_clean = project_menu.addAction("Clean")
        project_clean.triggered.connect(self.purge_pycache)

        project_clean = project_menu.addAction("Build")
        project_clean.triggered.connect(self.action_build_project)

        # ---------------- Options ----------------
        options_menu = menu_bar.addMenu("Options")

        code_editor_action = options_menu.addAction("Open Code Editor")
        code_editor_action.triggered.connect(self.open_code_editor)

        settings_action = options_menu.addAction("Editor Settings...")
        settings_action.triggered.connect(self.open_editor_settings)

        # ---------------- View ----------------
        view_menu = menu_bar.addMenu("View")

        # Create toggle actions for each dock
        self.action_hierarchy = view_menu.addAction("Hierarchy")
        self.action_hierarchy.setCheckable(True)
        self.action_hierarchy.setChecked(True)
        self.action_hierarchy.triggered.connect(
            lambda checked: self.hierarchyDock.setVisible(checked)
        )

        self.action_inspector = view_menu.addAction("Inspector")
        self.action_inspector.setCheckable(True)
        self.action_inspector.setChecked(True)
        self.action_inspector.triggered.connect(
            lambda checked: self.inspectorDock.setVisible(checked)
        )

        self.action_assets = view_menu.addAction("Assets")
        self.action_assets.setCheckable(True)
        self.action_assets.setChecked(True)
        self.action_assets.triggered.connect(
            lambda checked: self.assetDock.setVisible(checked)
        )

        self.action_input = view_menu.addAction("Input")
        self.action_input.setCheckable(True)
        self.action_input.setChecked(False)
        self.action_input.triggered.connect(
            lambda checked: self.inputDock.setVisible(checked)
        )

        # ---------------- Help ----------------
        help_menu = menu_bar.addMenu("Help")

        about_action = help_menu.addAction("About")
        about_action.triggered.connect(self.show_about_dialog)

    # ------------------------------------------------------------------
    # INPUT ACTIONS
    # ------------------------------------------------------------------
    def keyPressEvent(self, event):
        self._on_key_press(event)
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if self._play_mode and hasattr(self, "runtime_input_provider") and self.runtime_input_provider:
            self.runtime_input_provider.on_key_up(event.key())

        super().keyReleaseEvent(event)

    def _on_key_press(self, event):
        if event.modifiers() & Qt.ControlModifier:

            # CTRL + C → Copy
            if event.key() == Qt.Key_S:
                self.action_save_project()

        if hasattr(self, "runtime_input_provider") and self.runtime_input_provider:
            self.runtime_input_provider.on_key_down(event.key())

    # -----------------------------------------------------------------
    # MENU ACTIONS
    # -------------------------------------------------------------------
    def action_new_project(self):
        from editor.project_manager import ProjectManager
        folder = QFileDialog.getExistingDirectory(self, "Select Folder For New Project")
    
        if not folder:
            return
    
        project_path = Path(folder)
    
        # If folder isn't empty, ask user if they want to continue
        if any(project_path.iterdir()):
            resp = QMessageBox.question(
                self,
                "Folder Not Empty",
                "This folder is not empty.\nCreate a MiniEngine project here anyway?",
                QMessageBox.Yes | QMessageBox.No
            )
            if resp != QMessageBox.Yes:
                return
    
        try:
            # Create folders
            (project_path / "images").mkdir(exist_ok=True)
            (project_path / "scenes").mkdir(exist_ok=True)
            (project_path / "prefabs").mkdir(exist_ok=True)
    
            # Create default project.json
            ProjectManager.current_project_path = project_path
            ProjectManager.project_data = {
                "name": project_path.name,
                "engine_version": ENGINE_VERSION,
                "editor_version": EDITOR_VERSION,
                "created_with": "MiniEngine Editor",
                "scenes":[]
            }
            ProjectManager.save_project()
    
            QMessageBox.information(self, "New Project Created",
                                    f"Created new project: {project_path}")
    
            # Now open it
            info = ProjectManager.open_project(project_path)
            self.refresh_assets()
    
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def action_open_project(self):
        folder = QFileDialog.getExistingDirectory(self, "Open MiniEngine Project")

        if folder:
            try:
                info = ProjectManager.open_project(folder)
                Logger.Log("info", f"Loaded project: {info.get('name', 'Unknown')}")
                self.refresh_assets()
                # Provide the project root to the inspector for script imports
                self.inspectorDock.widget().project_root = str(ProjectManager.current_project_path)
                # Also give it to the hierarchy panel if needed later
                self.hierarchyDock.widget().project_root = str(ProjectManager.current_project_path)
                project_name = ProjectManager.current_project_path.name
                self.setWindowTitle(f"{project_name} :: MiniEngine Editor {EDITOR_VERSION}")
            except Exception as e:
                QMessageBox.critical(self, "Error Loading Project", str(e))

    def action_build_project(self):
        if self.purge_pycache():
            self.action_save_project()

    def action_save_project(self):
        # Save the project metadata
        try:
            if self.loaded_prefab:
                self.assetPanel.save_prefab_to_path(self.loaded_prefab, self.current_scene_path)
            elif self.current_scene_json:
                ProjectManager.save_project()
                try:
                    self.action_save_scene()  # reuse existing save code
                except Exception as e:
                    QMessageBox.critical(self, "Scene Save Error", str(e))
                    return

                QMessageBox.information(self,
                                        "Project Saved",
                                        "Project and current scene saved successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Project Save Error", str(e))
            return

    def action_new_scene(self):
        print("TODO: New Scene")
        # clear the current scene (later)

    def action_open_scene(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Open Scene", "assets/scenes", "scene Files (*.scene)"
        )
        if file_path:
            self.load_scene_into_editor(file_path)

    def action_save_scene(self):
        if not hasattr(self, "current_scene_path"):
            QMessageBox.warning(self, "No Scene Loaded", "Load a scene first.")
            return

        # Gather entities from hierarchy
        hierarchy = self.hierarchyDock.widget()
        entities = hierarchy.export_entities()   # we implement this next

        scene_data = {
            "name": Path(self.current_scene_path).stem,
            "entities": entities
        }

        try:
            with open(self.current_scene_path, "w", encoding="utf-8") as f:
                json.dump(scene_data, f, indent=4)
            QMessageBox.information(self, "Scene Saved", "Scene saved successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Save Error", str(e))

    def action_save_scene_as(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Scene As", "assets/scenes", "scene Files (*.scene)"
        )
        if file_path:
            print("TODO: Save Scene As:", file_path)

    # ------------------------------------------------------------------
    # HELPER ACTIONS
    # ------------------------------------------------------------------
    def on_asset_double_clicked(self, file_path):
        ext = Path(file_path).suffix.lower()

        if ext == ".scene":
            # Scene file → load into editor
            self.load_scene_into_editor(file_path)
        elif ext == ".py":
            # Python script → open in external editor
            self.open_script_in_editor(file_path)
        elif ext == ".pbm":
            from editor.pbm_loader import load_pbm_bytes
            self.viewport.sim_screen.Clear()
            bitmap, w, h = load_pbm_bytes(file_path)
            self.viewport.sim_screen.Blit(bitmap, 0, 0, w, h)
        elif ext == ".prefab":
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.current_scene_path = file_path
            hierarchy:HierarchyPanel = self.hierarchyDock.widget()
            hierarchy.clear()
            root:dict = data.get("root", {})
            root["id"] = UniqueHashGenerator.generate_hash()
            self.loaded_prefab = root

            def add_entity_recursive(entity_data, parent_item=None):
                name = entity_data.get("name", "Unnamed Entity")
                entity_data["id"] = UniqueHashGenerator.generate_hash()
                if parent_item is None:
                    item = hierarchy.add_root(name, entity_data)
                else:
                    item = hierarchy.add_child(parent_item, name, entity_data)

                # If there are children, recurse
                for child in entity_data.get("children", []):
                    add_entity_recursive(child, item)
            add_entity_recursive(root)
            
            self.update_inspector(root)
            self.current_scene_json = None
            self.current_scene_path = file_path
            self.setWindowTitle(f"MiniEngine Editor — prefab ({root.get('name')})")
        else:
            # Other types: handle later (images, sounds, etc.)
            pass

    def open_script_in_editor(self, script_path: str):
        """Open a Python script in the external editor (system default)."""
        self._open_with_system(script_path)

    def open_scene_order_window(self):
        if ProjectManager.current_project_path is None:
            QMessageBox.warning(self, "No Project Loaded",
                                "Open or create a project first.")
            return
    
        dlg = SceneOrderWindow(self)
        dlg.exec()

    def load_scene_into_editor(self, scene_path):
        try:
            with open(scene_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            entities = data.get("entities", [])
            self.current_scene_json = data
            self.current_scene_path = scene_path
            hierarchy = self.hierarchyDock.widget()
            hierarchy.clear()

            # Recursive function to populate QTreeWidget
            def add_entity_recursive(entity_data, parent_item=None):
                name = entity_data.get("name", "Unnamed Entity")
                entity_data["id"] = UniqueHashGenerator.generate_hash()

                if parent_item is None:
                    item = hierarchy.add_root(name, entity_data)
                else:
                    item = hierarchy.add_child(parent_item, name, entity_data)

                # If there are children, recurse
                for child in entity_data.get("children", []):
                    add_entity_recursive(child, item)

            # Add each root entity
            for entity in entities:
                add_entity_recursive(entity)
                
            project_name = ProjectManager.current_project_path.name
            scene_name = data.get("name", "Unnamed Scene")
            self.setWindowTitle(f"MiniEngine Editor — {project_name} ({scene_name})")
            self.loaded_prefab = None
            self.refresh_viewport_scene()

        except Exception as e:
            QMessageBox.critical(self, "Scene Load Error", str(e))

    def update_inspector(self, entity):
        inspector:InspectorPanel = self.inspectorDock.widget()
        if entity:
            inspector.show_entity(entity)
            self.refresh_viewport_scene()
        else:
            Logger.Log("error", "Did not refresh because there is nothing to refresh")
        
    def refresh_viewport_scene(self):
        if self.current_scene_json:
            root_entities = self.current_scene_json["entities"]
            self.viewport.update_scene(root_entities)
        elif self.loaded_prefab:
            self.viewport.update_scene([self.loaded_prefab])
        else:
            Logger.Log("error", "No scene or prefab selected")

    def refresh_assets(self):
        assets_path = ProjectManager.get_assets_path()
        if assets_path:
            self.assetPanel.load_assets(str(assets_path))

    def open_code_editor(self):
        """Open the current project folder in the external editor / file manager."""
        if ProjectManager.current_project_path is None:
            QMessageBox.warning(self, "No Project Loaded",
                                "Open or create a project first.")
            return

        self._open_with_system(str(ProjectManager.current_project_path))

    def _customize_dock_titlebar(self, dock: QDockWidget, title: str):
        """Replace the default dark dock icons with bright text buttons."""
        from PySide6.QtWidgets import QWidget

        bar = QWidget()
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(8, 0, 4, 0)
        layout.setSpacing(4)

        # Title label
        label = QLabel(title)
        label.setObjectName("DockTitleLabel")
        layout.addWidget(label)
        layout.addStretch(1)

        # Float / dock toggle button
        btn_float = QToolButton()
        btn_float.setText("⬈")        # simple bright glyph
        btn_float.setToolTip("Float / Dock")
        btn_float.setAutoRaise(True)

        # Close / hide button
        btn_close = QToolButton()
        btn_close.setText("✕")
        btn_close.setToolTip("Hide")
        btn_close.setAutoRaise(True)

        for b in (btn_float, btn_close):
            b.setFixedSize(18, 18)

        btn_float.clicked.connect(lambda: dock.setFloating(not dock.isFloating()))
        btn_close.clicked.connect(dock.hide)

        layout.addWidget(btn_float)
        layout.addWidget(btn_close)

        dock.setTitleBarWidget(bar)

    def open_editor_settings(self):
        from editor.settings_window import EditorSettingsWindow
        dlg = EditorSettingsWindow(self)
        dlg.exec()

    def show_about_dialog(self):
        QMessageBox.information(
            self,
            "About MiniEngine Editor",
            f"""
<b>MiniEngine Editor</b><br>
Version: {EDITOR_VERSION}<br><br>

<b>MiniEngine Runtime</b><br>
Version: {ENGINE_VERSION}<br><br>

Copyright (c) Justin Howell
"""
        )

    def _open_with_system(self, target: str):
        """Open a file or folder with the system's default application."""
        try:
            if sys.platform.startswith("win"):
                os.startfile(target)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", target])
            else:
                subprocess.Popen(["xdg-open", target])
        except Exception as e:
            QMessageBox.critical(self, "Open in Editor Failed", str(e))

    def purge_pycache(self) -> bool:
        
        from editor.project_manager import ProjectManager

        if ProjectManager.current_project_path is None:
            QMessageBox.warning(self, "No Project Loaded",
                                "You must open a project first.")
            return False
        
        root:Path = ProjectManager.current_project_path

        import shutil
        """Recursively delete ALL __pycache__ folders and .pyc files."""
        if not ProjectManager.current_project_path or not root.exists():
            return False

        for path in root.rglob("*"):
            # Delete folder named __pycache__
            if path.is_dir() and path.name == "__pycache__":
                shutil.rmtree(path, ignore_errors=True)
                continue
            
            # Delete *.pyc files
            if path.is_file() and path.suffix == ".pyc":
                try:
                    path.unlink()
                except:
                    pass
        print("Cleaned temp files")
        return True

    # ------------------------------------------------------------------
    # RUNTIME ACTIONS
    # ------------------------------------------------------------------
    def _runtime_run(self):
        print(f"Starting")
        rt:EditorRuntime = EditorRuntime.instance()
        project:str = ProjectManager.current_project_path
        main_path:str = ""
        try:
            main_path = os.path.join(project, "main.py")
        except:
            print("[EDITOR] Invalid project or missing main.py file")
            return
        self.viewport.sim_screen.Clear()

        if hasattr(self, "current_scene_json"):
            import copy
            self._pre_play_scene_snapshot = copy.deepcopy(self.current_scene_json)
        else:
            self._pre_play_scene_snapshot = None

        self._play_mode = True
        self.input_bindings = ProjectManager.get_input_bindings()
        rt.start(main_path)

        try:
            roots = rt.snapshot_active_scene()
            if not roots:
                print("[EDITOR] No active scene entities to sync into hierarchy.")
                return

            hierarchy = self.hierarchyDock.widget()
            hierarchy.clear()

            def add_entity_recursive(entity_data, parent_item=None):
                name = entity_data.get("name", "Unnamed Entity")
                entity_data["id"] = UniqueHashGenerator.generate_hash()
                if parent_item is None:
                    item = hierarchy.add_root(name, entity_data)
                else:
                    item = hierarchy.add_child(parent_item, name, entity_data)

                for child in entity_data.get("children", []):
                    add_entity_recursive(child, item)

            for root in roots:
                add_entity_recursive(root)

        except Exception as e:
            print("[EDITOR] Failed to sync hierarchy from engine:", e)

    def _runtime_pause(self):
        if EditorRuntime.instance() and EditorRuntime.instance().running:
            EditorRuntime.instance().pause()
            self.btn_pause.setText("Resume")
            self.btn_step.setVisible(True)
            print(f"Paused")
        else:
            EditorRuntime.instance().pause()
            self.btn_pause.setText("Pause")
            self.btn_step.setVisible(False)
            print(f"Resuming")

    def _runtime_stop(self):
        rt = EditorRuntime.instance()

        if rt and rt.running:
            print("Stopping")
            rt.stop()

        self._play_mode = False

        # ---------------------------------------
        # Restore scene to PRE-PLAY state
        # ---------------------------------------
        if self._pre_play_scene_snapshot:
            self.current_scene_json = self._pre_play_scene_snapshot
            self._pre_play_scene_snapshot = None

            hierarchy = self.hierarchyDock.widget()
            hierarchy.clear()

            def add_entity_recursive(entity_data, parent_item=None):
                name = entity_data.get("name", "Unnamed Entity")
                if parent_item is None:
                    item = hierarchy.add_root(name, entity_data)
                else:
                    item = hierarchy.add_child(parent_item, name, entity_data)

                for child in entity_data.get("children", []):
                    add_entity_recursive(child, item)

            for root in self.current_scene_json.get("entities", []):
                add_entity_recursive(root)

            self.refresh_viewport_scene()
        else:
            # No scene loaded → just clear everything
            self.viewport.sim_screen.Clear()
            self.hierarchyDock.widget().clear()
        self.purge_pycache()

    def _runtime_step(self):
        if EditorRuntime.instance():
            EditorRuntime.instance().step_engine()

def run_editor():
    app = QApplication([])
    app.setWindowIcon(QIcon("editor/icons/icon.ico"))
    win = MiniEngineEditor()
    win.show()
    app.exec()
