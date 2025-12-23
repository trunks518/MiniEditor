from PySide6.QtWidgets import QWidget, QVBoxLayout, QTextEdit, QPushButton, QHBoxLayout
from PySide6.QtGui import QTextCursor
from PySide6.QtCore import Qt
import re


class Console(QWidget):
    ANSI_COLOR_MAP = {
        "30": "#000000",  # black
        "31": "#CC0000",  # red
        "32": "#00CC00",  # green
        "33": "#CCCC00",  # yellow
        "34": "#3366FF",  # blue
        "35": "#CC00CC",  # magenta
        "36": "#00CCCC",  # cyan
        "37": "#EEEEEE",  # white
        "90": "#666666",  # bright black
        "91": "#FF4444",  # bright red
        "92": "#44FF44",  # bright green
        "93": "#FFFF66",  # bright yellow
        "94": "#6699FF",  # bright blue
        "95": "#FF66FF",  # bright magenta
        "96": "#66FFFF",  # bright cyan
        "97": "#FFFFFF",  # bright white
    }

    ANSI_RE = re.compile(r'\x1b\[(\d+)m')

    def __init__(self):
        super().__init__()

        outer = QVBoxLayout(self)

        # ---- Top Bar (Clear Button) ----
        top_bar = QHBoxLayout()
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setFixedWidth(60)
        self.clear_btn.clicked.connect(self.clear_console)
        top_bar.addWidget(self.clear_btn)
        top_bar.addStretch(1)
        outer.addLayout(top_bar)

        # ---- Text Box ----
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.text.setStyleSheet("""
            QTextEdit {
                background-color: #111;
                color: #EEE;
                font-family: Consolas, monospace;
                font-size: 11px;
            }
        """)
        outer.addWidget(self.text)

    # -------------------------------------------------
    #   CONSOLE WRITE (supports ANSI colors)
    # -------------------------------------------------
    def write(self, msg: str):
        html = self._ansi_to_html(msg)

        self.text.moveCursor(QTextCursor.End)
        self.text.insertHtml(html.replace("\n", "<br>"))
        self.text.moveCursor(QTextCursor.End)

    def flush(self):
        pass

    # -------------------------------------------------
    #   CLEAR BUTTON ACTION
    # -------------------------------------------------
    def clear_console(self):
        self.text.clear()

    # -------------------------------------------------
    #   ANSI → HTML Color Conversion
    # -------------------------------------------------
    def _ansi_to_html(self, msg: str) -> str:
        """Convert MiniEngine ANSI escape sequences into HTML <span> colors."""
        html = ""
        last_pos = 0
        current_color = "#EEE"  # default

        for match in self.ANSI_RE.finditer(msg):
            start, end = match.span()
            code = match.group(1)

            # append Previous segment
            if start > last_pos:
                segment = msg[last_pos:start]
                html += f'<span style="color:{current_color}">{self._escape_html(segment)}</span>'

            # update color
            if code == "0":  # reset
                current_color = "#EEE"
            else:
                current_color = self.ANSI_COLOR_MAP.get(code, "#EEE")

            last_pos = end

        # append remainder
        if last_pos < len(msg):
            segment = msg[last_pos:]
            html += f'<span style="color:{current_color}">{self._escape_html(segment)}</span>'

        return html

    def _escape_html(self, text: str):
        return (text.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;"))    
