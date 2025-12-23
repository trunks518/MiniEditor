import json
from pathlib import Path
from PySide6.QtGui import QPalette, QColor
from PySide6.QtCore import Qt, QEvent
from PySide6.QtWidgets import QApplication, QWidget

class ThemeManager:
    CONFIG_FILE = Path(__file__).resolve().parent.parent / "editor_config.json"
    THEMES = {
        "light": None, # Path(__file__).resolve().parent / "styles" / "light.qss",
        "dark": Path(__file__).resolve().parent / "styles" / "dark.qss"
    }

    @classmethod
    def load_config(cls) -> dict:
        if cls.CONFIG_FILE.exists():
            try:
                with open(cls.CONFIG_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    @classmethod
    def save_config(cls, data: dict):
        try:
            with open(cls.CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print("Failed to save config:", e)

    @classmethod
    def get_current_theme(cls) -> str:
        cfg = cls.load_config()
        return cfg.get("theme", "light")

    @classmethod
    def apply_theme(cls, window, theme_name: str):
        app = QApplication.instance()
    
        if app:
            app.setStyleSheet("")

        window.setStyleSheet("")

        if theme_name == "dark":
            palette = QPalette()
            palette.setColor(QPalette.Window, QColor("#2b2b2b"))
            palette.setColor(QPalette.WindowText, Qt.white)
            palette.setColor(QPalette.Base, QColor("#1e1e1e"))
            palette.setColor(QPalette.AlternateBase, QColor("#2b2b2b"))
            palette.setColor(QPalette.Text, Qt.white)
            palette.setColor(QPalette.Button, QColor("#2b2b2b"))
            palette.setColor(QPalette.ButtonText, Qt.white)
            palette.setColor(QPalette.Highlight, QColor("#3daee9"))
            palette.setColor(QPalette.HighlightedText, Qt.black)

            if app:
                app.setPalette(palette)

            # Optional dark QSS (NOW SAFE)
            path = cls.THEMES.get("dark")
            if path:
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        app.setStyleSheet(f.read())
                except Exception as e:
                    print("Dark theme load failed:", e)

        else:
            if app:
                style = app.style()
                app.setPalette(style.standardPalette())
                app.setStyle(style)
                for w in app.allWidgets():
                    w.setPalette(style.standardPalette())

        cfg = cls.load_config()
        cfg["theme"] = theme_name
        cls.save_config(cfg)
        cls.refresh_all_widgets()

    def refresh_all_widgets():
        app = QApplication.instance()
        if not app:
            return

        style = app.style()
        palette = app.palette()

        for w in app.allWidgets():
            if not isinstance(w, QWidget):
                continue

            w.setPalette(palette)

            style.unpolish(w)
            style.polish(w)

            w.event(QEvent(QEvent.StyleChange))
            w.event(QEvent(QEvent.PaletteChange))

            w.update()
            w.repaint()