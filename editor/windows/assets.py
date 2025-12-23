from PySide6.QtWidgets import (
    QWidget, QListWidget, QVBoxLayout, QListWidgetItem, QMessageBox,
    QHBoxLayout, QPushButton, QLabel, QInputDialog, QMenu
)
from PySide6.QtCore import Signal, Qt, QUrl, QMimeData
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QStyle, QAbstractItemView
from PySide6.QtGui import QIcon
from pathlib import Path

from editor.logger import Logger

class AssetList(QListWidget):
    """QListWidget that supports file drags AND entity drops."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel

        self.viewport().setAcceptDrops(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)

    # ---- FILE DRAG OUT (unchanged behavior) ----
    def startDrag(self, supportedActions):
        item = self.currentItem()
        if not item:
            return

        path = item.data(32)
        if not path:
            return

        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(path)])

        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)

    # ---- ENTITY DROP IN ----
    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-miniengine-entity"):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-miniengine-entity"):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        mime = event.mimeData()

        if not mime.hasFormat("application/x-miniengine-entity"):
            event.ignore()
            return

        import json
        raw = mime.data("application/x-miniengine-entity")
        entity = json.loads(bytes(raw).decode("utf-8"))

        # Delegate to panel
        self.panel.create_prefab_from_entity(entity)

        event.acceptProposedAction()


class AssetPanel(QWidget):
    asset_double_clicked = Signal(str)  # Emits the file path

    def __init__(self):
        super().__init__()

        self.current_path: Path | None = None
        self.root_path: Path | None = None
        self.history: list[Path] = []

        EDITOR_DIR = Path(__file__).resolve().parent.parent
        ICON_DIR = EDITOR_DIR / "icons"
        print(ICON_DIR)

        self.scene_icon = QIcon(str(ICON_DIR / "scene.png"))
        self.prefab_icon = QIcon(str(ICON_DIR / "prefab.png"))

        # --- Layout ---
        main_layout = QVBoxLayout(self)

        # Top bar: Back / Up / Path label
        top_bar = QHBoxLayout()
        style = self.style()

        self.back_btn = QPushButton()
        self.back_btn.setIcon(style.standardIcon(QStyle.SP_ArrowBack))
        self.back_btn.setToolTip("Go Back")

        self.up_btn = QPushButton()
        self.up_btn.setIcon(style.standardIcon(QStyle.SP_ArrowUp))
        self.up_btn.setToolTip("Go Up")

        self.path_label = QLabel("")
        self.path_label.setMinimumHeight(18)

        top_bar.addWidget(self.back_btn)
        top_bar.addWidget(self.up_btn)
        top_bar.addWidget(self.path_label, 1)

        main_layout.addLayout(top_bar)

        # Asset list
        self.list = AssetList(self)
        self.list.setDragEnabled(True)
        self.list.setAcceptDrops(True)
        self.list.setDropIndicatorShown(True)
        self.list.setDragDropMode(QAbstractItemView.DropOnly)

        main_layout.addWidget(self.list)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._open_context_menu)

        # Icons
        self.folder_icon = style.standardIcon(QStyle.SP_DirIcon)
        self.file_icon = style.standardIcon(QStyle.SP_FileIcon)
        # Use a different standard icon for scripts so they stand out a bit
        self.script_icon = style.standardIcon(QStyle.SP_FileDialogDetailedView)

        # Signals
        self.list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.back_btn.clicked.connect(self.go_back)
        self.up_btn.clicked.connect(self.go_up)

    # -----------------------------------------------------
    # Loading and navigation
    # -----------------------------------------------------
    def load_assets(self, directory: str, push_history: bool = True):
        """Load contents of 'directory' into the list."""
        path = Path(directory)

        if not path.exists():
            return

        # First call: set project root
        if self.root_path is None:
            self.root_path = path

        # Update history
        if self.current_path is not None and push_history:
            self.history.append(self.current_path)

        self.current_path = path
        self.path_label.setText(str(path))

        self.list.clear()

        # Sort: folders first, then files, by name
        entries = sorted(
            path.iterdir(),
            key=lambda p: (p.is_file(), p.name.lower())
        )

        for entry in entries:
            item = QListWidgetItem(entry.name)
            item.setData(32, str(entry))

            if entry.is_dir():
                item.setData(33, "folder")
                item.setIcon(self.folder_icon)
            elif entry.suffix == ".pbm":
                try:
                    from editor.pbm_loader import pbm_to_icon
                    item.setIcon(pbm_to_icon(str(entry), 32))
                except Exception as e:
                    Logger.Log("error", e)
                    item.setIcon(self.file_icon)
            elif entry.suffix == ".scene":
                try:
                    from editor.pbm_loader import pbm_to_icon
                    item.setIcon(self.scene_icon)
                except Exception as e:
                    Logger.Log("error", e)
                    item.setIcon(self.file_icon)
            elif entry.suffix == ".prefab":
                try:
                    from editor.pbm_loader import pbm_to_icon
                    item.setIcon(self.prefab_icon)
                except Exception as e:
                    Logger.Log("error", e)
                    item.setIcon(self.file_icon)
            else:
                item.setData(33, "file")
                # Script icon for .py
                if entry.suffix == ".py":
                    item.setIcon(self.script_icon)
                else:
                    item.setIcon(self.file_icon)

            self.list.addItem(item)

    def go_back(self):
        """Go back to last visited folder."""
        if not self.history:
            return
        prev = self.history.pop()
        # When going back, don't re-push current on history
        self.load_assets(str(prev), push_history=False)

    def go_up(self):
        """Go up one folder, but not above project root."""
        if self.current_path is None:
            return

        parent = self.current_path.parent

        # Don't go above root_path
        if self.root_path is not None and parent < self.root_path:
            return

        if parent == self.current_path:
            return

        # Push current into history, then go up
        self.history.append(self.current_path)
        self.load_assets(str(parent), push_history=False)

    # -----------------------------------------------------
    # Double-click
    # -----------------------------------------------------
    def _on_item_double_clicked(self, item:QListWidgetItem):
        file_path = item.data(32)
        item_type = item.data(33)

        if item_type == "folder":
            # Navigate into folder
            self.load_assets(file_path)
            return

        # It's a file → send event to editor
        self.asset_double_clicked.emit(file_path)

    def _open_context_menu(self, position):
        menu = QMenu(self)

        new_folder_action = menu.addAction("New Folder")
        new_file_action = menu.addAction("New File")

        action = menu.exec(self.list.viewport().mapToGlobal(position))

        if action == new_folder_action:
            self._create_new_folder()
        elif action == new_file_action:
            self._create_new_file()

    def _create_new_file(self):
        name, ok = QInputDialog.getText(self, "New File", "Enter file name:")
        if not ok or not name.strip():
            return

        file_path = self.current_path / name

        if file_path.exists():
            QMessageBox.warning(self, "File Exists",
                                "A file with that name already exists.")
            return

        try:
            # Auto-template behavior based on extension
            ext = file_path.suffix.lower()

            if ext == ".json":
                default_content = "{\n\n}\n"
            elif ext == ".scene":
                default_content = '{\n\t"name":"new scene",\n\t"active":false,\n\t"entities":[]\n}\n'
            elif ext == ".py":
                class_name:str = name.split(".")[0]
                default_content = f'''# New Python Script component
from MiniEngine.components.component import Script
class {class_name}(Script):
    REQUIRES = () # required component types
    def Start(self):
        # called once one component start
        super().Start()

    def Update(self):
        # Update tick
        super().Update()

    def OnEnabled(self):
        # Called when component set enabled
        super().OnEnabled()

    def OnDisabled(self):
        # Called when component set disabled
        super().OnDisabled()

    def SetEnabled(self, enabled=True):
        #Used to enable / disable component
        super().SetEnabled(enabled)
'''
            elif ext == ".txt":
                default_content = ""
            else:
                # Generic file (empty)
                default_content = ""

            with open(file_path, "w", encoding="utf-8") as f:
                f.write(default_content)

            # Refresh assets after creation
            self.load_assets(str(self.current_path), push_history=False)

        except Exception as e:
            QMessageBox.critical(self, "Error Creating File", str(e))

    def _create_new_folder(self):
        name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
        if not ok or not name.strip():
            return
    
        folder_path = self.current_path / name
    
        if folder_path.exists():
            QMessageBox.warning(self, "Folder Exists",
                                "A folder with that name already exists.")
            return
    
        try:
            folder_path.mkdir()
            self.load_assets(str(self.current_path), push_history=False)
        except Exception as e:
            QMessageBox.critical(self, "Error Creating Folder", str(e))

    def create_prefab_from_entity(self, entity: dict):
        prefab = self._build_prefab(entity)
        self._save_prefab(prefab)

    def _build_prefab(self, entity: dict) -> dict:
        def strip_runtime(data):
            clean = {}

            for k, v in data.items():
                # remove editor/runtime-only references
                if k in ("parent", "_parent", "scene", "_scene"):
                    continue

                if k == "children" and isinstance(v, list):
                    clean["children"] = [strip_runtime(c) for c in v]
                    continue

                # primitives
                if isinstance(v, (int, float, str, bool, type(None))):
                    clean[k] = v

                # dicts (components, transform, etc.)
                elif isinstance(v, dict):
                    clean[k] = strip_runtime(v)

                # lists of dicts (components)
                elif isinstance(v, list):
                    clean[k] = [
                        strip_runtime(i) for i in v if isinstance(i, dict)
                    ]

            return clean

        return {
            "type": "prefab",
            "version": 1,
            "root": strip_runtime(entity)
        }
    
    def _save_prefab(self, prefab: dict):
        from PySide6.QtWidgets import QInputDialog, QMessageBox
        import json

        if not self.current_path:
            return False

        name, ok = QInputDialog.getText(
            self,
            "Create Prefab",
            "Prefab name:"
        )

        if not ok or not name.strip():
            return

        if not name.endswith(".prefab"):
            name += ".prefab"

        path = self.current_path / name

        if path.exists():
            QMessageBox.warning(
                self,
                "Prefab Exists",
                "A prefab with that name already exists."
            )
            return

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(prefab, f, indent=2)
            self.load_assets(str(self.current_path), push_history=False)
        except Exception as e:
            QMessageBox.critical(self, "Error Saving Prefab", str(e))

    def save_prefab_to_path(self, prefab_root: dict, path: str):
        import json
        from editor.logger import Logger
        version:int = 1
        with open(path, "r", encoding="utf-8") as f:
            d:dict = json.load(f)
            version = int(d.get("version", 1)) + 1

        prefab = {
            "type": "prefab",
            "version": version,
            "root": prefab_root
        }

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(prefab, f, indent=2)
            Logger.Log("system", f"Saved prefab: {path}")
        except Exception as e:
            Logger.Log("error", f"Failed to save prefab: {e}")

