from PySide6.QtWidgets import QWidget, QVBoxLayout, QToolButton, QFrame, QHBoxLayout
from PySide6.QtCore import Qt

class CollapsibleSection(QWidget):
    def __init__(self, title="", parent=None):
        super().__init__(parent)

        # ----- HEADER BAR -----
        self.header = QWidget()
        self.header_layout = QHBoxLayout(self.header)
        self.header_layout.setContentsMargins(0, 0, 0, 0)

        self.toggle = QToolButton(text=title, checkable=True, checked=True)
        self.toggle.setStyleSheet("QToolButton { border: none; font-weight: bold; }")
        self.toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.toggle.setArrowType(Qt.DownArrow)
        self.toggle.clicked.connect(self._toggle)

        # Add toggle to header layout
        self.header_layout.addWidget(self.toggle)
        self.header_layout.addStretch(1)   # space for extra buttons (like Remove)

        # ----- CONTENT -----
        self.content = QFrame()
        self.content.setFrameShape(QFrame.StyledPanel)
        # ----- OUTER LAYOUT -----
        self.vbox = QVBoxLayout(self)
        self.vbox.addWidget(self.header)
        self.vbox.addWidget(self.content)

        self.inner_layout = QVBoxLayout(self.content)
        self.inner_layout.setContentsMargins(5, 2, 2, 2)

    def _toggle(self):
        if self.toggle.isChecked():
            self.toggle.setArrowType(Qt.DownArrow)
            self.content.show()
        else:
            self.toggle.setArrowType(Qt.RightArrow)
            self.content.hide()

    def add_header_widget(self, widget):
        """Allow inspector to add custom header buttons."""
        self.header_layout.addWidget(widget)

    def addRow(self, label, widget):
        """API matching QFormLayout-like row adding."""
        from PySide6.QtWidgets import QHBoxLayout, QLabel
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addWidget(widget)
        self.inner_layout.addLayout(row)
