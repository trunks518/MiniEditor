from PySide6.QtWidgets import (
    QDialog,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

class SceneOrderWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        from editor.project_manager import ProjectManager

        self.list = QListWidget()
        self.list.addItems(ProjectManager.project_data.get("scenes", []))

        btn_up = QPushButton("▲")
        btn_down = QPushButton("▼")
        btn_apply = QPushButton("Apply")

        btn_up.clicked.connect(self.move_up)
        btn_down.clicked.connect(self.move_down)
        btn_apply.clicked.connect(self.apply)

        layout = QVBoxLayout(self)
        layout.addWidget(self.list)
        layout.addWidget(btn_up)
        layout.addWidget(btn_down)
        layout.addWidget(btn_apply)

    def move_up(self):
        row = self.list.currentRow()
        if row > 0:
            item = self.list.takeItem(row)
            self.list.insertItem(row - 1, item)
            self.list.setCurrentRow(row - 1)

    def move_down(self):
        row = self.list.currentRow()
        if row < self.list.count() - 1:
            item = self.list.takeItem(row)
            self.list.insertItem(row + 1, item)
            self.list.setCurrentRow(row + 1)

    def apply(self):
        from editor.project_manager import ProjectManager
        scenes = []
        for i in range(self.list.count()):
            scenes.append(self.list.item(i).text())

        ProjectManager.project_data["scenes"] = scenes
        ProjectManager.save_project()
        self.accept()
