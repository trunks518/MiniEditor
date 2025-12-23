from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton,
    QFileDialog, QHBoxLayout, QGroupBox, QRadioButton
)
from editor.engine_link import EngineLink
from editor.theme_manager import ThemeManager


class EditorSettingsWindow(QDialog):
    def __init__(self, editor):
        super().__init__()
        self.setWindowTitle("Editor Settings")
        self.resize(400, 220)

        self.editor = editor
        self._current_theme = ThemeManager.get_current_theme()

        layout = QVBoxLayout(self)

        # -------------------------------------------------
        # Engine Path Section
        # -------------------------------------------------
        engine_group = QGroupBox("Engine")
        engine_layout = QVBoxLayout(engine_group)

        row = QHBoxLayout()
        self.engine_path_edit = QLineEdit(EngineLink.get_engine_path())
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self.browse_engine_dir)

        row.addWidget(QLabel("Engine Folder:"))
        row.addWidget(self.engine_path_edit, 1)
        row.addWidget(browse_btn)

        engine_layout.addLayout(row)
        layout.addWidget(engine_group)

        # -------------------------------------------------
        # Appearance / Theme Section
        # -------------------------------------------------
        appearance_group = QGroupBox("Appearance")
        appearance_layout = QVBoxLayout(appearance_group)

        self.light_radio = QRadioButton("Light")
        self.dark_radio = QRadioButton("Dark")

        self.light_radio.toggled.connect(lambda checked: checked and self.set_theme("light"))
        self.dark_radio.toggled.connect(lambda checked: checked and self.set_theme("dark"))

        appearance_layout.addWidget(self.light_radio)
        appearance_layout.addWidget(self.dark_radio)

        layout.addWidget(appearance_group)

        # Sync UI with current theme
        self.update_theme_checks()

        layout.addStretch(1)

        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.save_settings)
        layout.addWidget(save_btn)

    # -------------------------------------------------
    # Actions
    # -------------------------------------------------
    def browse_engine_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Engine Folder")
        if folder:
            self.engine_path_edit.setText(folder)

    def save_settings(self):
        EngineLink.set_engine_path(self.engine_path_edit.text().strip())
        self.accept()

    def set_theme(self, theme_name: str):
        if theme_name == self._current_theme:
            return

        self._current_theme = theme_name
        ThemeManager.apply_theme(self.editor, theme_name)

    def update_theme_checks(self):
        self.light_radio.setChecked(self._current_theme == "light")
        self.dark_radio.setChecked(self._current_theme == "dark")
