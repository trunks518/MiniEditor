from PySide6.QtWidgets import (
    QWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QMenu
)
from PySide6.QtCore import Signal, Qt

class HierarchyTree(QTreeWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel

    def dragEnterEvent(self, event):
        md = event.mimeData()
        # Accept internal moves OR your prefab mime
        if event.source() is self or md.hasFormat("application/x-miniengine-entity"):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        md = event.mimeData()
        if event.source() is self or md.hasFormat("application/x-miniengine-entity"):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        md = event.mimeData()

        # -------------------------
        # (A) External prefab drop (asset window -> hierarchy)
        # -------------------------
        if md.hasFormat("application/x-miniengine-entity") and event.source() is not self:
            import json

            raw = bytes(md.data("application/x-miniengine-entity")).decode("utf-8")
            entity_data = json.loads(raw)

            # Where did we drop?
            pos = event.position().toPoint()
            target_item = self.itemAt(pos)

            # Drop ON an item -> becomes child, otherwise root
            if target_item:
                new_item = self.panel.add_child(target_item, entity_data.get("name", "GameObject"), entity_data)
                # also push into parent's data model
                target_item.entity_data.setdefault("children", []).append(entity_data)
                target_item.setExpanded(True)
            else:
                new_item = self.panel.add_root(entity_data.get("name", "GameObject"), entity_data)

            self.setCurrentItem(new_item)
            self.scrollToItem(new_item)
            self.panel.entity_selected.emit(entity_data)

            event.acceptProposedAction()
            return

        # -------------------------
        # (B) Internal hierarchy move (reorder / reparent)
        # -------------------------
        from PySide6.QtWidgets import QAbstractItemView
        pos = event.position().toPoint()
        target_item = self.itemAt(pos)
        indicator = self.dropIndicatorPosition()

        dragged_item = self.currentItem()

        if (
            indicator == QAbstractItemView.OnItem
            and dragged_item
            and target_item
            and dragged_item is not target_item
        ):
            old_parent = dragged_item.parent()

            # Remove from old parent visually
            if old_parent:
                old_parent.removeChild(dragged_item)
            else:
                self.takeTopLevelItem(self.indexOfTopLevelItem(dragged_item))

            # Add as child
            target_item.addChild(dragged_item)
            target_item.setExpanded(True)

            # Sync data
            self.panel._rebuild_entity_children_from_tree()

            event.acceptProposedAction()
            return

        # ---------- OTHERWISE: normal reorder ----------
        super().dropEvent(event)
        self.panel._rebuild_entity_children_from_tree()
        event.acceptProposedAction()

class HierarchyPanel(QWidget):
    entity_selected = Signal(dict)  # emits the JSON dictionary of the selected entity

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)

        self.tree = HierarchyTree(self)
        self.tree.startDrag = self._startDrag
        self.tree.setHeaderHidden(True)
        layout.addWidget(self.tree)
        self.clipboard = None

        self.tree.setFocusPolicy(Qt.StrongFocus)
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.setDragEnabled(True)
        self.tree.viewport().setAcceptDrops(True)
        self.tree.setDragDropMode(QTreeWidget.DragDrop)
        self.tree.setDropIndicatorShown(True)
        self.tree.setAutoExpandDelay(300)
        self.tree.setRootIsDecorated(True)

        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)
        self.tree.keyPressEvent = self._on_key_press

        self.tree.setEditTriggers(QTreeWidget.EditKeyPressed | QTreeWidget.SelectedClicked)
        self.tree.itemChanged.connect(self._on_item_renamed)

    def clear(self):
        self.tree.clear()

    def get_all_entities(self):
        """Return all root entities as dictionaries."""
        entities = []
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            entities.append(item.entity_data)
        return entities

    def add_root(self, name, entity_data) -> QTreeWidgetItem:
        item = QTreeWidgetItem([name])
        item.entity_data = entity_data
        item.setData(0, 32, entity_data)

        # allow rename + internal drag + accept drops (be a parent target)
        item.setFlags(
            item.flags()
            | Qt.ItemIsSelectable
            | Qt.ItemIsEnabled
            | Qt.ItemIsEditable
            | Qt.ItemIsDragEnabled
            | Qt.ItemIsDropEnabled
        )

        self.tree.addTopLevelItem(item)
        return item

    def add_child(self, parent_item, name, entity_data):
        item = QTreeWidgetItem([name])
        item.entity_data = entity_data
        item.setData(0, 32, entity_data)

        # allow rename + internal drag + accept drops
        item.setFlags(
            item.flags()
            | Qt.ItemIsSelectable
            | Qt.ItemIsEnabled
            | Qt.ItemIsEditable
            | Qt.ItemIsDragEnabled
            | Qt.ItemIsDropEnabled
        )

        parent_item.addChild(item)
        return item

    def add_child(self, parent_item, name, entity_data):
        item = QTreeWidgetItem([name])
        item.entity_data = entity_data
        item.setData(0, 32, entity_data)
        parent_item.addChild(item)
        return item

    def _on_key_press(self, event):
        item = self.tree.currentItem()

        # -----------------------------
        # DELETE
        # -----------------------------
        if event.key() == Qt.Key_Delete and item:
            self._delete_item(item)
            event.accept()
            return

        # -----------------------------
        # CTRL modifiers
        # -----------------------------
        if event.modifiers() & Qt.ControlModifier:

            # CTRL + C → Copy
            if event.key() == Qt.Key_C and item:
                self._copy_item(item)
                event.accept()
                return

            # CTRL + X → Cut
            if event.key() == Qt.Key_X and item:
                self._cut_item(item)
                event.accept()
                return

            # CTRL + V → Paste
            if event.key() == Qt.Key_V:
                if item:
                    self._paste_as_child(item)
                else:
                    self._paste_root()
                event.accept()
                return

            # CTRL + D → Duplicate
            if event.key() == Qt.Key_D and item:
                self._duplicate_item(item)
                event.accept()
                return

    def _on_item_clicked(self, item, column):
        self.tree.setFocus()
        entity = item.data(0, 32)
        if isinstance(entity, dict):
            self.entity_selected.emit(entity)

    def export_entities(self):
        def build_dict(item):
            data = item.entity_data.copy()
            children = []
            for i in range(item.childCount()):
                child_item = item.child(i)
                children.append(build_dict(child_item))
            data["children"] = children
            return data
    
        root_entities = []
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            root_entities.append(build_dict(item))
    
        return root_entities

    def _open_context_menu(self, position):
        item = self.tree.itemAt(position)
        menu = QMenu(self)

        # -------------------------
        # Clipboard-related actions
        # -------------------------
        cut_action = copy_action = paste_action = paste_as_child = None

        if item:
            cut_action = menu.addAction("Cut")
            copy_action = menu.addAction("Copy")

        if self.clipboard:
            paste_action = menu.addAction("Paste")
            if item:
                paste_as_child = menu.addAction("Paste As Child")

        menu.addSeparator()

        # -------------------------
        # Rename / Duplicate / Delete
        # -------------------------
        rename_action = None
        duplicate_action = None
        delete_action = None

        if item:
            rename_action = menu.addAction("Rename")
            duplicate_action = menu.addAction("Duplicate")
            delete_action = menu.addAction("Delete")

        menu.addSeparator()

        # -------------------------
        # Create new GameObject
        # -------------------------
        new_go_action = menu.addAction("New GameObject")

        action = menu.exec(self.tree.viewport().mapToGlobal(position))

        # -------------------------
        # Action Handlers
        # -------------------------
        if action == new_go_action:
            self.create_new_go()

        elif item and action == delete_action:
            self._delete_item(item)

        elif item and action == rename_action:
            self.tree.editItem(item, 0)

        elif item and action == duplicate_action:
            self._duplicate_item(item)

        elif item and action == cut_action:
            self._cut_item(item)

        elif item and action == copy_action:
            self._copy_item(item)

        elif action == paste_action:
            self._paste_root()

        elif item and action == paste_as_child:
            self._paste_as_child(item)

    def _on_item_renamed(self, item, column):
        new_name = item.text(0)

        if hasattr(item, "entity_data") and isinstance(item.entity_data, dict):
            item.entity_data["name"] = new_name

    def _delete_item(self, item: QTreeWidgetItem):
        parent = item.parent()

        # Remove from tree
        if parent:
            parent.removeChild(item)
        else:
            index = self.tree.indexOfTopLevelItem(item)
            self.tree.takeTopLevelItem(index)

        # Notify editor that selection is gone
        self.entity_selected.emit(None)

    def create_new_go(self):
        item = self.add_root("New GameObject", {
            "name":"New GameObject",
            "enabled": True,
            "children":[],
            "components":[
                {
                    "type": "Transform",
                    "position": {
                      "x": 0,
                      "y": 0
                    },
                    "size": {
                      "x": 1,
                      "y": 1
                    }
                }
            ]
        })

        item.setFlags(
            item.flags()
            | Qt.ItemIsSelectable
            | Qt.ItemIsEnabled
            | Qt.ItemIsEditable
        )
        self.tree.setCurrentItem(item)
        self.tree.scrollToItem(item)

    def _cut_item(self, item):
        import copy
        self.clipboard = copy.deepcopy(item.entity_data)
        self._delete_item(item)

    def _copy_item(self, item):
        import copy
        self.clipboard = copy.deepcopy(item.entity_data)

    def _paste_root(self):
        if not self.clipboard:
            return

        import copy
        new_data = copy.deepcopy(self.clipboard)
        new_data["name"] += " Copy"

        self.add_root(new_data["name"], new_data)
        self.entity_selected.emit(new_data)

    def _paste_as_child(self, parent_item):
        if not self.clipboard:
            return

        import copy
        new_data = copy.deepcopy(self.clipboard)
        new_data["name"] += " Copy"

        child = self.add_child(parent_item, new_data["name"], new_data)
        parent_data = parent_item.entity_data
        parent_data.setdefault("children", []).append(new_data)

        self.entity_selected.emit(new_data)

    def _duplicate_item(self, item):
        import copy
        original = item.entity_data
        new_data = copy.deepcopy(original)
        new_data["name"] += " Copy"

        if item.parent():
            parent = item.parent()
            self.add_child(parent, new_data["name"], new_data)
            parent.entity_data.setdefault("children", []).append(new_data)
        else:
            self.add_root(new_data["name"], new_data)

        self.entity_selected.emit(new_data)

    def _sanitize_entity(self, data: dict) -> dict:
        def clean(node):
            out = {}
    
            for k, v in node.items():
                # strip runtime/editor refs
                if k in ("parent", "_parent", "scene", "_scene"):
                    continue
                
                # recurse children
                if k == "children" and isinstance(v, list):
                    out["children"] = [clean(c) for c in v]
                    continue
                
                # primitives only
                if isinstance(v, (int, float, str, bool, type(None))):
                    out[k] = v
                elif isinstance(v, dict):
                    out[k] = clean(v)
                elif isinstance(v, list):
                    out[k] = [clean(i) for i in v if isinstance(i, dict)]
    
            return out
    
        return clean(data)

    def _startDrag(self, supportedActions):
        item = self.tree.currentItem()
        if not item:
            return

        entity = self._sanitize_entity(item.entity_data)
        if not isinstance(entity, dict):
            return

        import json
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QDrag

        mime = QMimeData()
        mime.setData(
            "application/x-miniengine-entity",
            json.dumps(entity).encode("utf-8")
        )

        drag = QDrag(self.tree)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)

    def _rebuild_entity_children_from_tree(self):
        def walk(item: QTreeWidgetItem):
            data = item.entity_data
            data["children"] = []
            for i in range(item.childCount()):
                child = item.child(i)
                data["children"].append(child.entity_data)
                walk(child)
    
        for i in range(self.tree.topLevelItemCount()):
            root = self.tree.topLevelItem(i)
            walk(root)