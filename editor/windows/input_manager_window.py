from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem,
    QPushButton, QApplication
)
from PySide6.QtCore import Qt, QEvent
from editor.project_manager import ProjectManager


class InputManagerWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Input Manager")
        self.resize(350, 400)

        layout = QVBoxLayout(self)
        QApplication.instance().installEventFilter(self)

        # Table
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Button", "Key"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.cellDoubleClicked.connect(self._capture_key)
        layout.addWidget(self.table)

        # Buttons
        btn_row = QHBoxLayout()
        self.btn_add = QPushButton("+ Add")
        self.btn_remove = QPushButton("- Remove")

        self.btn_add.clicked.connect(self.add_row)
        self.btn_remove.clicked.connect(self.remove_row)

        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_remove)
        layout.addLayout(btn_row)

        self.load_from_project()

    # -----------------------------
    # Data
    # -----------------------------
    def load_from_project(self):
        self.table.setRowCount(0)
        bindings = ProjectManager.get_input_bindings()

        for b in bindings:
            self._add_row(b["button"], b["key"])

    def save_to_project(self):
        bindings = []
        for row in range(self.table.rowCount()):
            button = self.table.item(row, 0).text()
            key = self.table.item(row, 1).data(Qt.UserRole)
            bindings.append({
                "button": button,
                "key": key
            })
        ProjectManager.set_input_bindings(bindings)

    # -----------------------------
    # UI actions
    # -----------------------------
    def add_row(self):
        self._add_row("NewAction", None)
        self.save_to_project()

    def remove_row(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)
            self.save_to_project()

    def _add_row(self, button, key):
        row = self.table.rowCount()
        self.table.insertRow(row)

        btn_item = QTableWidgetItem(button)
        btn_item.setFlags(btn_item.flags() | Qt.ItemIsEditable)
        self.table.setItem(row, 0, btn_item)

        key_item = QTableWidgetItem(self._key_name(key))
        key_item.setData(Qt.UserRole, key)
        key_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
        self.table.setItem(row, 1, key_item)

    # -----------------------------
    # Key capture
    # -----------------------------
    def _capture_key(self, row, col):
        if col != 1:
            return
        self._listening_row = row
        self.table.item(row, 1).setText("Press key...")

    def eventFilter(self, obj, event):
        if not hasattr(self, "_listening_row"):
            return False

        if event.type() != QEvent.KeyPress:
            return False

        key = event.key()
        text = event.text()

        # Ignore pure modifier spam
        if key in (Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt):
            return True

        # Printable characters (A–Z, 0–9, symbols)
        if text and len(text) == 1:
            key = ord(text.upper())

        item = self.table.item(self._listening_row, 1)
        item.setText(self._key_name(key))
        item.setData(Qt.UserRole, key)

        del self._listening_row
        self.save_to_project()

        return True   # swallow event

    def _key_name(self, key):
        if key is None:
            return ""

        # ASCII printable
        if 32 <= key <= 126:
            return chr(key)

        try:
            return Qt.Key(key).name.replace("Key_", "")
        except Exception:
            return str(key)
